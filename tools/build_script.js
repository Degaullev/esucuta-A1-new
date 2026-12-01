// texts.js から音声にする文と単語の一覧 (audio/script.json) を作る
global.window={};require('../texts.js');
const WRE=/[A-Za-zÀ-ÖØ-öø-ÿ]+(?:[-'’][A-Za-zÀ-ÖØ-öø-ÿ]+)*/g;
const norm=w=>w.toLowerCase().replace(/’/g,"'");
const texts=[],ws=new Set();
for(const t of window.PT_TEXTS){texts.push({id:t.id,title:t.title,sents:t.sent.map(s=>s.pt)});
  for(const s of t.sent)(s.pt.match(WRE)||[]).forEach(w=>ws.add(norm(w)));
  for(const [k,v] of Object.entries(t.gl||{})){ws.add(norm(k));if(Array.isArray(v)&&v[1])ws.add(norm(v[1]))}}
require('fs').writeFileSync(__dirname+'/../audio/script.json',JSON.stringify({texts,words:[...ws].sort()},null,1));
console.log(texts.length,'texts',texts.reduce((a,t)=>a+t.sents.length,0),'sentences',ws.size,'words');
