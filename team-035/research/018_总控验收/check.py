from pathlib import Path as P
import json,csv,collections,hashlib,os
files=[P(f) for f in ['018/Harness-A/DONE.json','018/Harness-B/DONE.json','018/Harness-C/DONE.json','017/Harness-D/DONE.json','018/ZCode-A/DONE.json','018/ZCode-B/DONE.json','018/ZCode-C/DONE.json','013/ZCode-D/DONE.json']]
import wave
q=P(__file__).resolve().parent
os.chdir(q.parent)
rd=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
jl=lambda p:list(map(json.loads,p.read_text(encoding='utf-8-sig').splitlines()))
sha=lambda b:hashlib.sha256(b).hexdigest()
for i,f in enumerate(files):
 d=rd(f);a=d.get('outputs',d.get('artifacts',[]))
 if i==0:a=list(rd(f.parent/'READY.json')['outputs'].values())
 if i in [2,3]:a=[dict(path=x[66:],sha256=x[:64]) for x in (f.parent/('HASHES.sha256' if i==2 else 'CHECKSUMS.sha256')).read_text(encoding='utf-8-sig').splitlines() if x]
 bad=[x['path'] for x in a if not (f.parent/x['path']).is_file() or sha((f.parent/x['path']).read_bytes())!=x['sha256']]
 print(f,len(a),len(bad),bad[:4],flush=True)
A=P('018/ZCode-A')
blocked={r['sha256'] for r in jl(P('013/ZCode-C/admission/BLOCKED.jsonl'))}
passed={r['pcm_sha256']:r for r in jl(P('018/Harness-A/PASS.jsonl'))}
cache={}
for seed in ['1401','1402']:
 for arm in ['k','p']:
  tag='final2_'+arm+seed
  ev=list(csv.DictReader((A/('EVAL18_'+tag+'.csv')).open(encoding='utf-8-sig')))
  dev={x['pcm_sha256'] for x in ev}
  logs=jl(A/'logs'/(tag+'.jsonl'))
  assert sha((A/logs[0]['plan']).read_bytes())==logs[0]['plan_sha256']
  steps=[x for x in logs if x['event']=='step']
  assert [x['step'] for x in steps]==list(range(1,201))
  if arm=='k':ref=steps
  c=collections.Counter();ids=set();vis=collections.Counter()
  for x,y in zip(steps,ref):
   assert len(x['ordered_samples'])==21
   for a,b in zip(x['ordered_samples'],y['ordered_samples']):
    assert a['kind']==b['kind'] and a['id'].split('__')[0]==b['id'].split('__')[0]
    if a['kind']!='pair':assert a['pcm_sha256']==b['pcm_sha256']
    if a['kind']=='pair':
     ids.add(a['id'].split('__')[0])
     if arm=='p':
      p=passed[a['pcm_sha256']];assert a['id']==p['id'];vis[p['speaker']]+=1
    path=A/a['path']
    if path not in cache:
     with wave.open(str(path)) as w:pcm=sha(w.readframes(w.getnframes()))
     cache[path]=(sha(path.read_bytes()),pcm)
    h,pc=cache[path]
    assert pc==a['pcm_sha256']
    if h in blocked:c['blocked']+=1
    if pc in dev:c['eval_overlap']+=1
    c[a['kind']]+=1
  print(tag,len(dev),len(ids),vis,c,len(cache),flush=True)
