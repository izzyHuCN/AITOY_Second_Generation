from pathlib import Path as P
import json,csv,hashlib,collections,torch
q=P(__file__).resolve().parent;d=q.parent
rd=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
logs=lambda p:list(map(json.loads,p.open(encoding='utf-8-sig')))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for role,name in [('Harness-A','SHA256SUMS'),('Harness-C','HASHES.sha256'),('ZCode-A','DONE.json')]:
 root=d/'025'/role
 p=root/name
 items={x['path']:x['sha256'] for x in rd(p)['outputs']} if name=='DONE.json' else {l[66:]:l[:64] for l in p.read_text(encoding='utf-8-sig').splitlines() if l}
 bad=[k for k,h in items.items() if not (root/k).is_file() or sha(root/k)!=h]
 print(role,len(items),len(bad),bad[:5],flush=True)
v={x['编号']:(x['意图'],x['英文回答'].strip()) for x in read(d.parent/'新版1000句审阅稿.csv')}
def merge(file):
 a=read(file);orig={x['pcm_sha256']:x for x in a if x['kind']=='orig'};wide={x['pcm_sha256']:x for x in a if x['kind']=='peak04_wide'}
 assert len(orig)==200 and len(orig)+len(wide)==len(a) and set(wide)=={k for k,x in orig.items() if x['peak04']=='1'}
 orig.update(wide)
 for x in orig.values():
  assert int(x['exact'])==int(x['id']==x['cand1']) and int(x['equiv'])==int(v[x['id']]==v[x['cand1']]) and int(x['top3'])==int(any(v[x['id']]==v[x['cand'+str(i)]] for i in range(1,4)))
 return orig
out=[];reg=[];diff=collections.Counter()
for seed in [1401,1402]:
 for sp in ['S01','S02','S03','S04']:
  t=f'{sp}_{seed}';tag='C250_'+t;first=t=='S04_1401'
  z=d/('024' if first else '025')/'ZCode-A';prefix=('EVAL24_' if first else 'EVAL23_')+tag
  a=logs(z/f'logs/{tag}.jsonl');b=logs(d/(f'020/Codex/cached/redo/p{seed}.jsonl' if sp=='S04' else f'022/ZCode-A/logs/{t}.jsonl'))
  assert len(a)==len(b)==401 and a[0]['init_sha256']==b[0]['init_sha256']==sha(P(a[0]['init']))
  f=merge(d/f'023/ZCode-A/EVAL23_022F_{t}.csv')
  for i,(x,y) in enumerate(zip(a[1:],b[1:]),1):
   ids=[s['pcm_sha256'] for s in x['ordered_samples']]
   assert len(ids)==21 and ids==[s['pcm_sha256'] for s in y['ordered_samples']] and not set(f).intersection(ids) and x['step']==i
  for step in [200,400]:
   ck=z/f'runs/{tag}_s{step}.pt'
   sd=torch.load(ck,map_location='cpu',weights_only=True)['model'];h=hashlib.sha256()
   for k in sorted(sd):h.update(k.encode());h.update(sd[k].numpy().tobytes())
   base=z/(prefix+('_200' if step==200 else ''))
   assert h.hexdigest()==a[step]['weight_sha256']==rd(base.with_suffix('.json'))['weight_sha256']
   c=merge(base.with_suffix('.csv'))
   assert set(c)==set(f) and all(c[k]['id']==f[k]['id'] for k in f)
  for arm,m in [('X1',f),('C250',c)]:
   out.append(dict(seed=seed,sp=sp,arm=arm,**{k:sum(int(x[k]) for x in m.values()) for k in ['exact','equiv','top3']},ok=sum(x['new']=='confirm' and x['equiv']=='1' for x in m.values()),wrong=sum(x['new']=='confirm' and x['equiv']=='0' for x in m.values())))
   path=z/(prefix+'_r24.csv') if arm=='C250' else d/f'024/ZCode-A/EVAL24_022F_{t}_r24.csv'
   rows=read(path)
   assert len(rows)==len({(x['set'],x['pcm_sha256'],x['kind']) for x in rows})==214
   for group,n in [('user_orig',23),('user_para',41),('public100',100),('oos50',50)]:
    g=[x for x in rows if x['set']==group and x['kind']=='orig'];assert len(g)==n
    yes=[x for x in g if x['new']=='confirm']
    reg.append(dict(arm=arm,seed=seed,sp=sp,group=group,confirm=len(yes),wrong=sum(x['equiv']!='1' for x in yes)))
  for k in f:diff[f[k]['id']]+=int(c[k]['equiv'])-int(f[k]['equiv'])
for file,rows in [('results',out),('regression',reg)]:
 with (q/(file+'.csv')).open('w',encoding='utf8',newline='') as p:
  w=csv.DictWriter(p,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
for arm in ['X1','C250']:
 for seed in [1401,1402]:
  print(arm,seed,[sum(x[k] for x in out if x['arm']==arm and x['seed']==seed) for k in list(out[0])[3:]])
 print([(g,sum(x['wrong'] for x in reg if x['group']==g and x['arm']==arm)) for g in ['user_orig','user_para','public100','oos50']])
print(collections.Counter(diff.values()))
