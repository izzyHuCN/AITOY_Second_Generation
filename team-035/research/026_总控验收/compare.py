from audit import *
def parse(file):
 rows=read(q/file)
 data={(x['arch'],x['seed'],x['pcm']):x for x in rows}
 assert len(data)==len(rows)==3200 and len({k[2] for k in data})==800
 assert sum(x['same_lp']=='1' for x in rows)==192
 return data
a=parse('full.csv');b=parse('hybrid_full.csv');assert a.keys()==b.keys()
out=[]
for key in a:
 x=a[key];y=b[key]
 assert x['before']==y['before'] and x['id']==y['id']
 if any(int(t[k]) for t in [x,y] for k in ['top1','top3','action']):
  out.append({**{k:x[k] for k in ['arch','seed','sp','id','before','after','top1','top3']},'hybrid_action':y['after'],'hybrid_top1':y['top1'],'hybrid_top3':y['top3']})
if out:dump('differences.csv',out)
for data in [a,b]:
 for arch in ['X1','C250']:
  z=[x for x in data.values() if x['arch']==arch]
  print(arch, len(z),{k:sum(int(x[k]) for x in z) for k in ('top1','top3','action')},collections.Counter(x.get('rescored') for x in z),stat(z,'total'))
print('logp192 match and paired keys OK')
