from audit import *
import numpy as np,ctypes as ct,time
src=d/'013/ZCode-B/inputs'
lib=list(csv.DictReader((src/'labels.tsv').open(encoding='utf-8-sig'),delimiter='\t'))
names=[x['v_id'] for x in lib]
with (src/'labels.bin').open('rb') as f:
 assert f.read(4)==b'CLB1' and int.from_bytes(f.read(4),'little')==1000
 seq=[np.frombuffer(f.read(4*int.from_bytes(f.read(4),'little')),dtype='<i4') for _ in range(1000)]
length=np.array(list(map(len,seq)));labels=np.concatenate(seq).astype('u1');off=np.array([0]+list(np.cumsum(length)),np.int32)
rep=np.array([sum(a[1:]==a[:-1]) for a in seq])
fn=ct.CDLL(str(q/'fast.dll')).shortlist
ptr=lambda a:ct.c_void_p(a.ctypes.data)
def coarse(lp):
 assert lp.shape[1]==29 and np.isfinite(lp).all()
 start=time.perf_counter_ns()
 pack=lambda x:np.ascontiguousarray(np.rint(x*256).clip(-32767,0),np.int16)
 x=pack(lp);stay=pack(np.logaddexp(lp,lp[:,:1]))
 scores=np.empty(1000,np.int32)
 assert fn(ptr(x),ptr(stay),len(x),ptr(labels),ptr(off),1000,ptr(scores))==0
 s=scores/length;s[length+rep>len(x)]=-np.inf
 order=np.argsort(-s,kind='stable')
 return order,(time.perf_counter_ns()-start)/1e6
def check():
 meta=read(src/'meta.csv')
 npz=np.load(d/'026/ZCode-A/026out/LOGP_026.npz')
 cases=read(r/'ZCode-B/results/PER_ITEM.csv')
 result=[]
 for i,x in enumerate(cases):
  if i<200:
   assert x['id']==meta[i]['item_id']
   data=np.fromfile(src/meta[i]['logp_file'],dtype='<f4',offset=8).reshape(-1,29)
  else:data=npz[x['id']]
  assert len(data)==int(x['T'])
  order,ms=coarse(data)
  ranks=np.argsort(order)+1
  a,b,c=[ranks[int(x[k])] for k in ('top1','top2','top3')]
  result.append(dict(dataset=x['dataset'],item=x['id'],top1_rank=a,top2_max=max(a,b),top3_max=max(a,b,c),ms=ms))
 dump('probe.csv',result)
 for sub in [result[:200],result[200:],result]:
  print(len(sub),statistics.median(x['ms'] for x in sub),[(k,[sum(x[f]<=k for x in sub) for f in ('top1_rank','top2_max','top3_max')]) for k in [8,16,32,64]])
if __name__=='__main__':check()
