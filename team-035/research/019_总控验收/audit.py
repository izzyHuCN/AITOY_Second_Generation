from pathlib import Path as P
import json,csv,collections,hashlib,os
files=[P(f) for f in ['018/Harness-A/DONE_019.json','019/Harness-B/DONE.json','019/Harness-C/DONE.json','018/Harness-D/DONE.json','019/ZCode-A/DONE.json','018/ZCode-B/weak/DONE.json','018/ZCode-C/TRAIN_CONTROL_DONE.json','013/ZCode-D/DONE.json']]
q=P(__file__).resolve().parent
os.chdir(q.parent)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
jl=lambda p:list(map(json.loads,p.read_text(encoding='utf-8-sig').splitlines()))
for i,f in enumerate(files):
 d=json.loads(f.read_text(encoding='utf-8-sig'));a=d.get('outputs',d.get('artifacts',[]))
 if i in (0,2,3):a=[dict(path=l[66:],sha256=l[:64]) for l in (f.parent/{0:'SHA256SUMS_019',2:'HASHES.sha256',3:'CHECKSUMS.sha256'}[i]).read_text(encoding='utf-8-sig').splitlines() if l]
 bad=[x['path'] for x in a if not (f.parent/x['path']).is_file() or sha(f.parent/x['path'])!=x['sha256']]
 print(f,len(a),len(bad),bad[:3])
a=P('019/ZCode-A');b=P('018/ZCode-A')
weights=P('018_总控验收/weights.csv')
w={(r['seed'],int(r['step'])):r for r in read(weights)}
for s in ['1401','1402']:
 for arm in ['k','p']:
  name=('w19b_' if arm=='k' else 'w19_')+arm+s
  logs=jl(a/'logs'/(name+'.jsonl'));old=jl(b/'logs'/('final2_'+arm+s+'.jsonl'))
  assert logs[0]['weights_sha256']==sha(weights) and logs[0]['plan_sha256']==old[0]['plan_sha256']==sha(a/logs[0]['plan'])
  steps=lambda rows:[x for x in rows if x['event']=='step']
  assert len(steps(logs))==len(steps(old))==200
  for j,(x,y) in enumerate(zip(steps(logs),steps(old)),1):
   z=w[s,j];wt=float(z[arm+'_weight'])
   assert x['step']==y['step']==j and [r['pcm_sha256'] for r in x['ordered_samples']]==[r['pcm_sha256'] for r in y['ordered_samples']]
   assert x['ordered_pair_pcm']==z[arm+'_pcm'].split('|') and x['frames_by_source']['pair']==int(z[('synth' if arm=='k' else 'real')+'_frames'])
   assert abs(wt-x['pair_weight'])<1e-6 and abs(wt*x['pair_loss_unscaled']-x['pair_loss_scaled'])<.001
   assert x['clip_before']>5 and abs(x['clip_after']-5)<.001
   if arm=='k':assert x['weight_sha256']==y['weight_sha256']
  print(name,'ok',sum(x['grad_norm_by_source']['pair'] for x in steps(logs))/200)
