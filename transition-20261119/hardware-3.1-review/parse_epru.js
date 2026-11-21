
const fs = require('fs');
const path = process.argv[2];
const outDir = process.argv[3];
const txt = fs.readFileSync(path, 'utf8');
const lines = txt.split('\n').filter(l => l.trim());
function parseLine(l){
  const i = l.indexOf('||');
  if (i < 0) return null;
  let h; try { h = JSON.parse(l.slice(0, i)); } catch { return null; }
  let body = l.slice(i + 2).trim();
  if (body.endsWith('|')) body = body.slice(0, -1);
  let b = null;
  if (body) { try { b = JSON.parse(body); } catch { b = null; } }
  return { h, b };
}
const comps = new Map();
const attrsByParent = new Map();
const padNets = [];
for (const l of lines) {
  const o = parseLine(l); if (!o) continue;
  const { h, b } = o;
  if (h.type === 'COMPONENT' && b) comps.set(h.id, b);
  else if (h.type === 'ATTR' && b && b.parentId) {
    if (!attrsByParent.has(b.parentId)) attrsByParent.set(b.parentId, {});
    attrsByParent.get(b.parentId)[b.key] = b.value;
  } else if (h.type === 'PAD_NET' && b) {
    let arr; try { arr = JSON.parse(h.id); } catch { continue; }
    if (arr && arr.length >= 4 && b.padNet) padNets.push({ comp: arr[1], pad: arr[2], net: b.padNet });
  }
}
const rows = [];
for (const [id, c] of comps) {
  const a = attrsByParent.get(id) || {};
  if (!a.Designator) continue;
  if (!/^[A-Z]+\d+$/.test(a.Designator)) continue;
  const pads = padNets.filter(p => p.comp === id).map(p => p.pad + '=' + p.net);
  rows.push({ id, des: a.Designator, device: a.Device || '', footprint: a.Footprint || '', lcsc: a['Supplier Part'] || '', mfr: a['Manufacturer Part'] || '', name: a['LCSC Part Name'] || a.Name || '', x: c.x, y: c.y, pads: pads.join(' ') });
}
rows.sort((a, b) => a.des.localeCompare(b.des, 'en', { numeric: true }));
fs.writeFileSync(outDir + '/components.tsv', 'Designator\tDevice\tFootprint\tLCSC\tMfrPart\tName\tX\tY\tPads\n' +
  rows.map(r => [r.des, r.device, r.footprint, r.lcsc, r.mfr, r.name, r.x, r.y, r.pads].join('\t')).join('\n'));
const byNet = new Map();
for (const p of padNets) {
  const r = rows.find(x => x.id === p.comp); if (!r) continue;
  if (!byNet.has(p.net)) byNet.set(p.net, []);
  byNet.get(p.net).push(r.des + '.' + p.pad);
}
const nets = [...byNet.entries()].sort((a, b) => a[0].localeCompare(b[0]));
fs.writeFileSync(outDir + '/netlist-by-net.tsv', 'Net\tPads\n' + nets.map(([n, v]) => n + ' (' + v.length + ')\t' + v.sort().join(' ')).join('\n'));
fs.writeFileSync(outDir + '/counts.json', JSON.stringify({ components: comps.size, designators: rows.length, nets: nets.size, padnets: padNets.length, connectedDes: rows.filter(r => r.pads).length }));
console.log('OK', rows.length, 'designators', nets.size, 'nets');
