import sys,json,csv,hashlib,collections
from pathlib import Path as P
q=P(__file__).resolve().parent;d=q.parent;r=d/'023';z=r/'ZCode-A'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
logs=lambda p:list(map(json.loads,p.open(encoding='utf-8-sig')))
def check():
 for role,name in [('Harness-A','SHA256SUMS'),('Harness-C','HASHES.sha256'),('Harness-D','DONE.json'),('ZCode-B','MANIFEST.json'),('ZCode-A','022_DONE.json'),('ZCode-A','DONE.json')]:
  root=r/role;s=(root/name).read_text(encoding='utf-8-sig')
  if name.endswith('.json'):
   u=json.loads(s)
   items=u.get('outputs_sha256') or {x['path']:x['sha256'] for x in (u.get('outputs') or u['files'])}
  else:items={l[66:]:l[:64] for l in s.splitlines() if l}
  bad=[k for k,h in items.items() if not (root/k).is_file() or sha(root/k)!=h]
  print(role,name,len(items),len(bad),bad[:3])
  assert not bad
def run():
 import torch
 ref={(a['sp'],a['seed'],a['pcm']):a for a in read(d/'022_总控验收/rows.csv') if a['role']=='F'}
 v={x['编号']:(x['意图'],x['英文回答'].strip()) for x in read(d.parent/'新版1000句审阅稿.csv')}
 out=[]
 for seed in ['1401','1402']:
  for sp in ['S01','S02','S03','S04']:
   tag=sp+'_'+seed
   f=logs(d/('020/Codex/cached/redo/p'+seed+'.jsonl' if sp=='S04' else '022/ZCode-A/logs/'+tag+'.jsonl'))
   w=logs(z/f'logs/W_{tag}.jsonl')
   assert len(f)==len(w)==401 and f[0]['init_sha256']==w[0]['init_sha256']==sha(P(w[0]['init']))
   held={h for s,n,h in ref if s==sp}
   for i,(a,b) in enumerate(zip(f[1:],w[1:]),1):
    h=[x['pcm_sha256'] for x in b['ordered_samples']]
    assert len(h)==21 and not held.intersection(h) and h==[x['pcm_sha256'] for x in a['ordered_samples']]
    assert b['step']==i and b['new4_scale']==.25 and abs(.25*b['new_loss_unscaled']-b['new_loss_scaled'])<.001
    assert abs(a['pair_weight']-b['pair_weight'])<.00001
   sd=torch.load(z/f'runs/W_{tag}_s400.pt',map_location='cpu',weights_only=True)['model']
   dig=hashlib.sha256()
   for k in sorted(sd):dig.update(k.encode());dig.update(sd[k].numpy().tobytes())
   assert dig.hexdigest()==w[-1]['weight_sha256']
   for model in ['022F','W']:
    base=z/f'EVAL23_{model}_{tag}'
    data=read(base.with_suffix('.csv'))
    orig={x['pcm_sha256']:x for x in data if x['kind']=='orig'}
    wide={x['pcm_sha256']:x for x in data if x['kind']=='peak04_wide'}
    assert set(orig)==held and len(held)==200 and set(wide)=={h for h,x in orig.items() if x['peak04']=='1'}
    rows=[wide.get(h,x) for h,x in orig.items()]
    for x in rows:
     old=ref[sp,seed,x['pcm_sha256']]
     assert x['id']==old['id'] and int(x['equiv'])==int(v[x['id']]==v[x['cand1']]) and int(x['top3'])==int(any(v[x['id']]==v[x['cand'+str(i)]] for i in range(1,4)))
     if model=='022F':assert x['cand1']==old['pred'] and x['new']==old['action']
    reg=read(P(str(base)+'_reg.csv'))
    oos=[x for x in reg if x['set']=='oos50'];assert len(oos)==50
    out.append(dict(seed=seed,sp=sp,model=model,**{k:sum(int(x[k]) for x in rows) for k in ['exact','equiv','top3']},ok=sum(x['new']=='confirm' and x['equiv']=='1' for x in rows),err=sum(x['new']=='confirm' and x['equiv']=='0' for x in rows),oos=sum(x['new']=='confirm' for x in oos)))
 with (q/'paired.csv').open('w',newline='',encoding='utf8') as f:
  wr=csv.DictWriter(f,fieldnames=out[0]);wr.writeheader();wr.writerows(out)
 for seed in ['1401','1402']:
  for m in ['022F','W']:
   print(seed,m,[sum(x[k] for x in out if x['seed']==seed and x['model']==m) for k in list(out[0])[3:]])
if __name__=='__main__':check();run()
