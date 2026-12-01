# 音声ファイルの作り方（Microsoftの声 / edge-tts）

ネットにつながったMacで、このリポジトリのフォルダから次を実行します。

```
python3 -m pip install edge-tts
python3 tools/make_audio.py
```

数分で `audio/` に文章ごとのmp3（28個）、`words.mp3`、`manifest.json` ができます。
これをGitHubに上げると、アプリの読み上げが自動で「Microsoftの声」に切り替わります。

- 文章を書き足したら、先に `node tools/build_script.js` で `audio/script.json` を作り直します。
- 男性の声にするとき：`python3 tools/make_audio.py --voice pt-BR-AntonioNeural`
