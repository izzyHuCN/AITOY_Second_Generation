from pathlib import Path
import sys,numpy as np,csv
q=Path(__file__).resolve().parent;d=q.parent
sys.path[:0]=[str(d/'027_总控验收'),str(d/'027/ZCode-A')]
from screen27 import names,read
import eval27 as e
c=e.E23.core
p=d/'030/ZCode-B/results'
a=np.load(p/'CACHE_3312.npz');k=a['keep'];L=c.lens[k]
s=a['raw']/L
rows=read(p/'META_3312.csv')
base={(x['speaker'],x['seed'],x['pcm']):x for x in read(d/'029_总控验收/diagnostics.csv')}
out=[]
for n,row in enumerate(rows):
 b=base[row['speaker'],row['seed'],row['pcm']]
 order=np.argsort(-s[n]);i,j=order[:2]
 ids=[names[x] for x in k[n,order]]
 assert ids[0]==b['base']
 first=c.v[ids[0]]
 pos=next(t for t,v in enumerate(ids) if c.v[v]['意图']!=first['意图'])
 gap=s[n,i]-s[n,order[pos]]
 spf=float(a['raw'][n,i])/a['T'][n]
 regret=(a['free'][n]-float(a['raw'][n,i]))/L[n,i]
 proposal=c.decide(first,c.v[ids[1]],float(gap),spf,regret)
 x=dict(group=b['group'],seed=b['seed'],pcm=b['pcm'],hit=b['hit0'],action=b['act0'],prefix=pos,gap=round(gap,5),regret=round(regret,5),spf=round(spf,5))
 for m,g in [(2,.4),(3,.4),(3,.6),(3,.8),(4,.4)]:
  x[f'n{m}g{g}']=int(b['act0']=='retry' and pos>=m and gap>=g and proposal=='confirm')
 out.append(x)
with (q/'shadow.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=out[0]);w.writeheader();w.writerows(out)
for name in list(out[0])[-5:]:
 print(name,[(group,sum(x[name] for x in out if x['group']==group and x['hit']=='1'),sum(x[name] for x in out if x['group']==group and x['hit']=='0')) for group in sorted(set(x['group'] for x in out))])
