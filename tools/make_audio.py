#!/usr/bin/env python3
"""escuta A1 の音声を Microsoft の声 (edge-tts) で作る。

使い方（リポジトリのフォルダで）:
    python3 -m pip install edge-tts
    python3 tools/make_audio.py
声を変えるとき:  python3 tools/make_audio.py --voice pt-BR-AntonioNeural

audio/script.json の文と単語を1つずつ読み上げさせ、
文章ごとに1つの MP3 (audio/c_xxx.mp3) と単語用の audio/words.mp3 にまとめ、
各文・各単語がどこから始まりどこで終わるかを audio/manifest.json に書く。
途中で止まっても、もう一度実行すれば続きから作る（.audio-cache フォルダに一時保存）。
"""
import argparse, asyncio, hashlib, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUD = os.path.join(ROOT, 'audio')

BR = {  # kbps
    1: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320],
    2: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
}
SR = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000]}


def frames(data):
    """MP3 のフレームを (開始位置, 長さ, 秒数) で返す。ID3 と Xing/Info フレームは除く。"""
    i, out = 0, []
    if data[:3] == b'ID3':
        i = 10 + ((data[6] & 127) << 21 | (data[7] & 127) << 14 | (data[8] & 127) << 7 | (data[9] & 127))
    while i + 4 <= len(data):
        b1, b2, b3 = data[i + 1], data[i + 2], data[i + 3]
        if data[i] != 0xFF or (b1 & 0xE0) != 0xE0:
            i += 1
            continue
        ver, layer, bri, sri, pad = (b1 >> 3) & 3, (b1 >> 1) & 3, b2 >> 4, (b2 >> 2) & 3, (b2 >> 1) & 1
        if ver == 1 or layer != 1 or bri in (0, 15) or sri == 3:
            i += 1
            continue
        sr = SR[ver][sri]
        kbps = BR[1 if ver == 3 else 2][bri]
        spf = 1152 if ver == 3 else 576
        ln = (144 if ver == 3 else 72) * kbps * 1000 // sr + pad
        if ln < 4 or i + ln > len(data):
            break
        body = data[i:i + ln]
        if not (b'Xing' in body[:64] or b'Info' in body[:64]):
            out.append((i, ln, spf / sr))
        i += ln
    return out


def strip(data):
    fs = frames(data)
    return b''.join(data[a:a + n] for a, n, _ in fs), sum(d for _, _, d in fs)


async def tts(text, voice, rate, path, sem):
    import edge_tts
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return
    async with sem:
        for k in range(5):
            try:
                buf = b''
                async for ch in edge_tts.Communicate(text, voice, rate=rate).stream():
                    if ch['type'] == 'audio':
                        buf += ch['data']
                if not buf:
                    raise RuntimeError('音声が空でした')
                with open(path + '.part', 'wb') as f:
                    f.write(buf)
                os.replace(path + '.part', path)
                return
            except Exception as e:  # 通信エラーは少し待ってやり直す
                if k == 4:
                    raise
                print('  やり直し:', text[:30], '…', type(e).__name__, file=sys.stderr)
                await asyncio.sleep(3 * (k + 1))


def key(voice, rate, text):
    return hashlib.sha1(f'{voice}|{rate}|{text}'.encode()).hexdigest()[:16]


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--voice', default='pt-BR-FranciscaNeural')
    ap.add_argument('--rate', default='-10%', help='話す速さ（例 -10%%）')
    ap.add_argument('--jobs', type=int, default=4)
    a = ap.parse_args()
    sc = json.load(open(os.path.join(AUD, 'script.json'), encoding='utf-8'))
    cache = os.path.join(ROOT, '.audio-cache')
    os.makedirs(cache, exist_ok=True)
    groups = [(t['id'], 'c_' + t['id'].split(':', 1)[-1] + '.mp3', t['sents']) for t in sc['texts']]
    groups.append(('words', 'words.mp3', sc['words']))
    items = {s for _, _, ss in groups for s in ss}
    print(f'{len(items)} 個の音声を {a.voice} で作ります…')
    sem = asyncio.Semaphore(a.jobs)
    jobs = [tts(s, a.voice, a.rate, os.path.join(cache, key(a.voice, a.rate, s) + '.mp3'), sem) for s in items]
    done = 0
    for f in asyncio.as_completed(jobs):
        await f
        done += 1
        if done % 50 == 0 or done == len(jobs):
            print(f'  {done}/{len(jobs)}')
    man = {'v': 1, 'voice': a.voice, 'rate': a.rate, 'files': {}, 'seg': {}}
    for gid, fname, ss in groups:
        out, t = b'', 0.0
        for s in ss:
            raw = open(os.path.join(cache, key(a.voice, a.rate, s) + '.mp3'), 'rb').read()
            body, d = strip(raw)
            man['seg'].setdefault(s, [gid, round(t, 3), round(t + d, 3)])
            out += body
            t += d
        with open(os.path.join(AUD, fname), 'wb') as f:
            f.write(out)
        man['files'][gid] = fname
    with open(os.path.join(AUD, 'manifest.json'), 'w', encoding='utf-8') as f:
        json.dump(man, f, ensure_ascii=False, separators=(',', ':'))
    print('できました。audio フォルダの mp3 と manifest.json をアップロードしてください。')


if __name__ == '__main__':
    asyncio.run(main())
