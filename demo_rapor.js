// Demo hesabın gerçek veriyle sonucunu Actions kaydına yazar (uygulamadaki kuralların aynısı).
const fs=require('fs'),s=fs.readFileSync('sablon.html','utf8'),DV=JSON.parse(fs.readFileSync('d/demo.json','utf8'));
const bol=(a,b)=>s.slice(s.indexOf(a),s.indexOf(b));
const benzet=new Function('DV',bol('const AZAMI=','let demo=null')+bol('function benzet(','function demoBaslaForm(')+'return benzet')(DV);
const son=DV.gun.length-1;
for(const n of[21,63,126,250]){const b=Math.max(0,son-n),S=benzet(100000,b);
 console.log(`DEMO ${n} gün (${DV.gun[b]}): %${((S.deger/1e5-1)*100).toFixed(1)} | BIST100 %${((DV.endeks[son]/DV.endeks[b]-1)*100).toFixed(1)} | işlem ${S.islemler.length}, kârlı satış ${S.karli}/${S.kapanan}, en büyük düşüş %${S.dusus.toFixed(1)}`)}
