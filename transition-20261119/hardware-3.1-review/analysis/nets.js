
const fs = require('fs');
function parse(file){
  const lines = fs.readFileSync(file,'utf8').split('\n').filter(l=>l.trim());
  const comps = new Map(), byParent = new Map(), pads = [];
  for (const l of lines){
    const i = l.indexOf('||'); if (i<0) continue;
    let h; try { h = JSON.parse(l.slice(0,i)); } catch { continue; }
    let body = l.slice(i+2).trim(); if (body.endsWith('|')) body = body.slice(0,-1);
    let b = null; if (body) { try { b = JSON.parse(body); } catch { b = null; } }
    if (h.type==='COMPONENT' && b) comps.set(h.id,b);
    else if (h.type==='ATTR' && b && b.parentId){ if(!byParent.has(b.parentId)) byParent.set(b.parentId,{}); byParent.get(b.parentId)[b.key]=b.value; }
    else if (h.type==='PAD_NET'){ let a; try{ a=JSON.parse(h.id);}catch{continue;} if(a&&a.length>=4) pads.push({comp:a[1], pad:a[2], net:(b&&b.padNet)||''}); }
  }
  const des2id = new Map();
  for (const [id,a] of byParent){ if(a.Designator) des2id.set(a.Designator,id); }
  const byDes = new Map();
  for (const [des,id] of des2id){ byDes.set(des, pads.filter(p=>p.comp===id).sort((x,y)=>Number(x.pad)-Number(y.pad))); }
  // net -> list of "des.pad"
  const nets = new Map();
  for (const [des,ps] of byDes) for (const p of ps) if(p.net){ if(!nets.has(p.net)) nets.set(p.net,[]); nets.get(p.net).push(des+'.'+p.pad); }
  return { byDes, nets };
}
const which = process.argv[5];
const A = parse(process.argv[2]), B = parse(process.argv[3]);
const want = process.argv[4].split(',');
if (which==='pads'){
  for (const d of want){
    const a=(A.byDes.get(d)||[]).map(p=>p.pad+':'+(p.net||'-')).join(' ');
    const b=(B.byDes.get(d)||[]).map(p=>p.pad+':'+(p.net||'-')).join(' ');
    console.log('## '+d+'\n  3.0  '+a+'\n  3.1  '+b);
  }
} else {
  for (const n of want){
    const a=(A.nets.get(n)||[]).join(' ');
    const b=(B.nets.get(n)||[]).join(' ');
    console.log('## '+n+'\n  3.0  '+a+'\n  3.1  '+b);
  }
}
