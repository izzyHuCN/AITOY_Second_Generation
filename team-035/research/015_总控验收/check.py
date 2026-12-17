from pathlib import Path as P
import json
files=list(P('015').glob('*/DONE.json'))+[P(x) for x in ['013/Harness-A/DONE_GPU_PUBLIC_20261213.json','013/ZCode-B/core/DONE.json','013/ZCode-C/XC_DONE.json','013/ZCode-D/DONE.json','014/Harness-D/replay-20261213/DONE.json']]
import hashlib,csv,wave,collections,re
D=P(__file__).resolve().parents[1]
import os
os.chdir(D)
out=P(__file__).parent
sha=lambda x:hashlib.sha256(x).hexdigest()
for f in files:
 d=json.loads(f.read_text(encoding='utf-8-sig')); rows=d.get('files',d.get('outputs'))
 if isinstance(rows,dict):rows=[dict(path=k,**v) for k,v in rows.items()]
 bad=[r['path'] for r in rows if not (f.parent/r['path']).is_file() or sha((f.parent/r['path']).read_bytes())!=r.get('sha256')]
 print(f,len(rows),len(bad),bad[:4])
def read(p):return [json.loads(x) for x in p.read_text(encoding='utf-8-sig').splitlines()]
z=P('013/ZCode-C/crosscheck')
a,b=[{r['actual_sha256']:r for r in read(z/('GPU_CLOUD_'+k+'.jsonl'))} for k in ['PROVEN','PENDING']]
h=P('015/ZCode-A/trainpkg_v5/pubgpu5')
m=read(h/'manifest.jsonl')
norm=lambda x:re.sub('[^a-z]','',x.lower())
v={norm(r['英文说法']):r['编号'] for r in csv.DictReader(P('../新版1000句审阅稿.csv').open(encoding='utf-8-sig'))}
print(sha((h/'manifest.jsonl').read_bytes()),len(m),len(set(r['sha256'] for r in m)),len(set(r['pcm_sha256'] for r in m)))
res=[]
for r in m:
 p=h/r['wav'];k=r['sha256']
 with wave.open(str(p)) as w: pcm=w.readframes(w.getnframes())
 x=a.get(k,b.get(k,{}))
 res.append([k,r['source'],'proven' if k in a else 'pending' if k in b else 'unknown',v.get(norm(r['text']),''),int(sha(p.read_bytes())==k),int(sha(pcm)==r['pcm_sha256']),int('\\' in r['wav']),x.get('source_id',''),int(r['text']==x.get('text'))])
with (out/'gpu.csv').open('w',newline='') as f:
 c=csv.writer(f);c.writerow('sha,source,list,V,file_ok,pcm_ok,backslash,origin,text_ok'.split(','));c.writerows(res)
print(collections.Counter((x[1],x[2],x[7]) for x in res),[sum(x[i] for x in res) for i in [4,5,6,8]])
for s in set(x[1] for x in res):
 t=[x[3] for x in res if x[1]==s and x[3]];print(s,len(t),len(set(t)))
