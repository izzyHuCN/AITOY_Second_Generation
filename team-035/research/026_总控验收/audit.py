from pathlib import Path as P
import csv,json,hashlib,collections,statistics,math
q=P(__file__).resolve().parent;d=q.parent;r=d/'026'
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
rd=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def dump(file,rows):
 with (q/file).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def stat(rows,k):
 a=sorted(float(x[k]) for x in rows);return round(statistics.median(a),3),round(a[math.ceil(.95*len(a))-1],3)
if __name__=='__main__':
 for role,file in zip(['Harness-A','Harness-C','Harness-D','ZCode-A','ZCode-B','ZCode-D'],['SHA256SUMS','HASHES.sha256','DONE.json','DONE.json','MANIFEST.json','DONE.json']):
  root=r/role;p=root/file
  if file.endswith('.json'):
   x=rd(p);items=x.get('outputs_sha256') or {i['path']:i['sha256'] for i in (x.get('outputs') or x['files'])}
  else:items={l[66:]:l[:64] for l in p.read_text(encoding='utf-8-sig').splitlines() if l}
  bad=[k for k,h in items.items() if not (root/k).is_file() or sha(root/k)!=h]
  print(role,len(items),len(bad),bad[:4])
 a=read(r/'ZCode-A/026out/TIMING_026.csv')
 for m in ['X1','C250']:
  b=[x for x in a if x['arch']==m and x['phase']=='warm']
  assert len(b)==288 and len({x['pcm_sha256'] for x in b})==48
  print(m,[(k,stat(b,k)) for k in ['acoustic_ms','ctc_scores_ms','total_ms']])
 b=read(r/'ZCode-B/results/PER_INPUT.csv')
 print(len(b),sum(int(x['any_change']) for x in b),[stat(b,k) for k in ['exact_ms_med','lut_ms_med','fix_total_ms_med']])
 for name in ['results','regression']:
  data=read(d/f'025_总控验收/{name}.csv');new=read(r/f'Harness-C/{name.upper()}_REPRO.csv')
  pack=lambda rows:sorted(tuple(x[k] for k in data[0]) for x in rows)
  assert pack(data)==pack(new)
  print(name,len(new),'matched')
