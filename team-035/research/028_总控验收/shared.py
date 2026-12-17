from audit28 import *
import numpy as np,struct,ctypes as ct,time
src=d/'013/ZCode-B/inputs'
with (src/'labels.bin').open('rb') as f:
 assert f.read(4)==b'CLB1' and int.from_bytes(f.read(4),'little')==1000
 seq=[np.frombuffer(f.read(4*int.from_bytes(f.read(4),'little')),dtype='<i4') for _ in range(1000)]
def schedule(words):
 tree={}
 for i,w in enumerate(words):
  u=tree
  for k in w:u=u.setdefault(int(k),{})
  assert 0 not in u
  u[0]=i
 ops=[]
 def visit(u,parent,depth):
  children=sorted((k for k in u if k),key=lambda k:len(u[k]))
  dist=0 if 0 in u else 99
  for j,k in enumerate(children):
   dest=parent+int(j+1<len(children))
   slot=len(ops);ops.append(None)
   tail=visit(u[k],dest,depth+1)
   ops[slot]=(k,parent,dest,depth+1,tail,0,u[k].get(0,-1))
   dist=min(dist,1+tail)
  return dist
 visit(tree,0,0)
 buf=b''.join(struct.pack('<6Bh',*x) for x in ops)
 return np.frombuffer(buf,dtype=np.uint8),max(x[2] for x in ops)+1
plan,rows=schedule(seq)
old=ct.CDLL(str(d/'027_总控验收/fast.dll')).shortlist
new=ct.CDLL(str(q/'shared.dll')).run
labels=np.concatenate(seq).astype('u1')
off=np.array([0]+list(np.cumsum(list(map(len,seq)))),np.int32)
ptr=lambda x:ct.c_void_p(x.ctypes.data)
def check(id,lp,j):
 T=len(lp);assert lp.shape==(T,29) and np.isfinite(lp).all()
 pack=lambda arr:np.ascontiguousarray(np.rint(arr*256).clip(-32767,0),np.int16)
 x=pack(lp);s=pack(np.logaddexp(lp,lp[:,:1]));a=np.empty(1000,np.int32);b=np.full(1000,777,np.int32)
 work=np.empty((rows,T+1),np.int32)
 times=[0,0]
 for k in [j%2,1-j%2]:
  t=time.perf_counter_ns()
  if k==0:rc=old(ptr(x),ptr(s),T,ptr(labels),ptr(off),1000,ptr(a))
  else:
   xt=x.T.copy();st=s.T.copy()
   rc=new(ptr(xt),ptr(st),T,ptr(plan),len(plan)//8,ptr(work),rows,ptr(b),1000)
  times[k]=(time.perf_counter_ns()-t)/1e6
  assert rc==0
 assert np.array_equal(a,b),(id,T,np.sum(a!=b))
 return dict(id=id,T=T,baseline_ms=times[0],shared_ms=times[1],mismatches=int(np.sum(a!=b)),workspace=work.nbytes)
if __name__=='__main__':
 print('edges',len(plan)//8,'bytes',len(plan),'rows',rows)
 plan.tofile(q/'schedule.bin')
 rng=np.random.default_rng(28)
 for t in [1,2,8,25,52,53,150,300,801]:
  check('edge',rng.uniform(-30,0,(t,29)).astype('f4'),0)
 result=[]
 for x in read(src/'meta.csv'):
  data=np.fromfile(src/x['logp_file'],dtype='<f4',offset=8).reshape(-1,29)
  result.append(check(x['item_id'],data,len(result)))
 npz=np.load(d/'026/ZCode-A/026out/LOGP_026.npz')
 for k in npz.files:result.append(check(k,npz[k],len(result)))
 dump('shared.csv',result)
 print(len(result),[statistics.median(x[k] for x in result) for k in ['baseline_ms','shared_ms']],sum(x['mismatches'] for x in result))
