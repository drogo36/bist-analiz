const fs=require('fs'),s=fs.readFileSync('sablon.html','utf8'),DV=JSON.parse(fs.readFileSync('eski/d/demo.json','utf8'));
const bol=(a,b)=>s.slice(s.indexOf(a),s.indexOf(b));
const benzet=new Function('DV',bol('const AZAMI=','let demo=null')+bol('function benzet(','function demoBaslaForm(')+'return benzet')(DV);
const son=DV.gun.length-1,b=son-126,S=benzet(100000,b),al={};
console.log('gunler',DV.gun.length,DV.gun.slice(-8));
for(const i of S.islemler){if(i.al)al[i.kod]=i;else{const a=al[i.kod];console.log(i.kod,DV.gun[a.t],a.f,'->',DV.gun[i.t],i.f,((i.f/a.f-1)*100).toFixed(1),i.neden.slice(0,12))}}
for(const k of [...new Set(S.islemler.slice(0,12).map(i=>i.kod))].slice(0,4)){const i=S.islemler.find(x=>x.kod===k),H=DV.h[k];
 for(let t=i.t-3;t<i.t+6;t++)console.log(' ',k,DV.gun[t],'o',H.o[t],'c',H.c[t],H.s[t])}
// tüm AL sinyallerinin 10 gün sonraki ortalaması (açılıştan kapanışa) ve açılış/kapanış tutarlılığı
let n=0,t10=0,g=0,gn=0,d=0;for(const H of Object.values(DV.h))for(let t=1;t<=son;t++){if(H.o[t]==null||H.c[t-1]==null)continue;const x=H.o[t]/H.c[t-1]-1;g+=x;gn++;if(Math.abs(x)>.11)d++;if(H.s[t-1]==='A'&&H.c[t+10]!=null){n++;t10+=H.c[t+10]/H.o[t]-1}}
console.log('AL sonrasi 10g ort %',(100*t10/n).toFixed(2),n,'| gece boslugu ort %',(100*g/gn).toFixed(2),'| >%11 bosluk',d,'/',gn);
