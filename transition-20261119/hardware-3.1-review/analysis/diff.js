
const fs = require('fs');
function parse(file){
  const lines = fs.readFileSync(file,'utf8').split('\n').filter(l=>l.trim());
  const comps = new Map(); const byParent = new Map(); const padNets = [];
  for (const l of lines){
    const i = l.indexOf('||'); if (i<0) continue;
    let h; try { h = JSON.parse(l.slice(0,i)); } catch { continue; }
    let body = l.slice(i+2).trim(); if (body.endsWith('|')) body = body.slice(0,-1);
    let b = null; if (body) { try { b = JSON.parse(body); } catch { b = null; } }
    if (h.type === 'COMPONENT' && b) comps.set(h.id, b);
    else if (h.type === 'ATTR' && b && b.parentId) {
      if (!byParent.has(b.parentId)) byParent.set(b.parentId, {});
      byParent.get(b.parentId)[b.key] = b.value;
    } else if (h.type === 'PAD_NET' && b && b.padNet) {
      let arr; try { arr = JSON.parse(h.id); } catch { continue; }
      if (arr && arr.length >= 4) padNets.push({ comp: arr[1], pad: arr[2], net: b.padNet });
    }
  }
  const byDes = new Map();
  for (const [id, a] of byParent) {
    const d = a.Designator;
    if (!d || !/^[A-Z]+\d+$/.test(d)) continue;
    const c = comps.get(id);
    const rec = byDes.get(d) || { des: d, device: null, footprint: null, lcsc: null, mfr: null, name: null, pads: [] };
    if (a.Device) rec.device = a.Device;
    if (a.Footprint) rec.footprint = a.Footprint;
    if (a['Supplier Part']) rec.lcsc = a['Supplier Part'];
    if (a['Manufacturer Part']) rec.mfr = a['Manufacturer Part'];
    if (a['LCSC Part Name']) rec.name = a['LCSC Part Name'];
    const pn = padNets.filter(p => p.comp === id);
    if (pn.length) rec.pads = pn.map(p => p.pad + '=' + p.net);
    byDes.set(d, rec);
  }
  // fill lcsc via device uuid
  const devLcsc = new Map();
  for (const r of byDes.values()) if (r.device && r.lcsc) devLcsc.set(r.device, {lcsc:r.lcsc, mfr:r.mfr, name:r.name});
  for (const r of byDes.values()) if (!r.lcsc && devLcsc.has(r.device)) { const v = devLcsc.get(r.device); r.lcsc=v.lcsc; r.mfr=v.mfr; r.name=v.name; }
  return byDes;
}
const a = parse(process.argv[2]);
const b = parse(process.argv[3]);
const des = [...new Set([...a.keys(), ...b.keys()])].sort((x,y)=>x.localeCompare(y,'en',{numeric:true}));
const rows = des.map(d => {
  const A = a.get(d), B = b.get(d);
  return { d, devA: A&&A.device, devB: B&&B.device, fpA: A&&A.footprint, fpB: B&&B.footprint, lcscA: A&&A.lcsc, lcscB: B&&B.lcsc, padsA: A&&A.pads.join(' '), padsB: B&&B.pads.join(' ') };
});
fs.writeFileSync(process.argv[4] + '/diff-30-31.tsv', 'Des\tDev30\tDev31\tFp30\tFp31\tLCSC30\tLCSC31\tPads30\tPads31\n' + rows.map(r=>[r.d,r.devA||'',r.devB||'',r.fpA||'',r.fpB||'',r.lcscA||'',r.lcscB||'',r.padsA||'',r.padsB||''].join('\t')).join('\n'));
const added = rows.filter(r=>!r.devA), removed = rows.filter(r=>!r.devB);
const partChanged = rows.filter(r=>r.devA&&r.devB&&r.devA!==r.devB);
const fpChanged = rows.filter(r=>r.devA&&r.devB&&r.fpA!==r.fpB);
const padChanged = rows.filter(r=>r.devA&&r.devB&&r.padsA!==r.padsB);
console.log('designators 3.0:', a.size, '3.1:', b.size);
console.log('added:', added.map(r=>r.d).join(' ') || '(none)');
console.log('removed:', removed.map(r=>r.d).join(' ') || '(none)');
console.log('part changed (' + partChanged.length + '):', partChanged.map(r=>r.d).join(' '));
console.log('footprint changed (' + fpChanged.length + '):', fpChanged.map(r=>r.d).join(' '));
console.log('wiring changed (' + padChanged.length + '):', padChanged.map(r=>r.d).join(' '));
