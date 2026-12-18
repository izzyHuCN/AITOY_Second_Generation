from audit import *
import ctypes as ct,sys,time,numpy as np,torch
sys.path.insert(0,str(r/'ZCode-A'))
import bench26 as b
core=b.E23.core
torch.set_num_threads(1)
lib=core.lib;assert lib==rd(r/'ZCode-A/026out/META_026.json')['library']
enc=[core.ctcscore.encode(x) for x in lib]
ids=np.array(sum(enc,[]),np.int32);off=np.array([0]+list(np.cumsum(list(map(len,enc)))),np.uint32)
rep=np.array([core.ctcscore.label_repeats(x) for x in enc],np.uint16)
keys=sorted({x['意图'] for x in core.v.values()})
tid=[core.lookup[x] for x in lib]
it=np.array([keys.index(core.v[k]['意图']) for k in tid],np.uint8)
dll=ct.CDLL(str(q/'bridge.dll'))
ptr=lambda x:ct.c_void_p(x.ctypes.data)
assert dll.setup(ptr(ids),ptr(off),ptr(it),ptr(rep),len(lib),int(max(core.lens)))==0
oldscore=core.ctcscore.batch_scores
rank=np.empty(3,dtype=np.int32)
hybrid='--hybrid' in sys.argv
rescored=0
def fast(lp,words,dev):
 global rescored
 if words is not lib:return oldscore(lp,words,dev)
 arr=lp.contiguous().numpy();assert arr.dtype==np.float32 and arr.shape[1]==29
 raw=np.empty(1000,dtype=np.float32)
 rc=dll.run(ptr(arr),len(arr),ptr(raw),ptr(rank))
 if rc:raise RuntimeError(rc)
 rescored=0
 if hybrid:
  normalized=raw/core.lens
  boundary=normalized[rank[2]]
  shortlist=np.flatnonzero(normalized>=boundary-.003)
  if len(shortlist)>16:shortlist=np.arange(len(lib))
  raw[shortlist]=oldscore(lp,[lib[k] for k in shortlist],dev)[0]
  rescored=len(shortlist)
 return (raw,)
core.ctcscore.batch_scores=fast
def run(m,pcm):
 t=[time.perf_counter_ns()]
 cfg,info=b.E23.recommend(pcm,core.cfg,core.P7)
 if not (info.get('trigger') and info['peak']<.04):cfg=core.cfg
 feat=core.P7.process(pcm,cfg)['feat']
 lp=b.staged_forward(m,feat,t)
 ans=b.score_staged(lp,{'id':tid[0]},t) # dummy truth ignored, real labels attached after decision
 return ans,lp,(t[3]-t[0])/1e6,(t[4]-t[3])/1e6,(t[-1]-t[0])/1e6
sample=np.load(r/'ZCode-A/026out/LOGP_026.npz')
full='--full' in sys.argv
rows=[]
with torch.inference_mode():
 for sp in ['S01','S02','S03','S04']:
  for seed in ['1401','1402']:
   for arch,path in zip(['X1','C250'],b.model_paths(sp,seed)):
    m,_=b.E24.strict_load(path)
    ref={(x['pcm_sha256'],x['kind']):x for x in read(b.orig_eval_csv(sp,seed,arch))}
    cold=True
    for x in b.speaker_items(sp):
     h=x['pcm_sha256'];key=f'{arch}_{sp}_{seed}|{h}'
     if not full and key not in sample:continue
     pcm=b.read_pcm(sp,x['file']);assert hashlib.sha256(pcm.tobytes()).hexdigest()==h
     if cold:run(m,pcm);cold=False
     pred,lp,ac,ms,total=run(m,pcm)
     same=int(np.array_equal(lp.numpy(),sample[key])) if key in sample else -1
     orig=ref.get((h,'peak04_wide'),ref[h,'orig'])
     changed=[int(pred['cand'+str(i)]!=orig['cand'+str(i)]) for i in [1,2,3]]
     rows.append(dict(arch=arch,sp=sp,seed=seed,id=x['id'],pcm=h,same_lp=same,acoustic=ac,ctc=ms,total=total,top1=changed[0],top3=max(changed),native_rank=int(any(tid[j]!=pred['cand'+str(i+1)] for i,j in enumerate(rank))),action=int(pred['new']!=orig['new']),before=orig['new'],after=pred['new'],margin_diff=abs(pred['margin']-float(orig['margin']))))
     rows[-1]['rescored']=rescored
    print(sp,seed,arch,len(rows),flush=True)
    dump(('hybrid_' if hybrid else '')+('full.csv' if full else 'sample.csv'),rows)
for a in ['X1','C250']:
 sub=[x for x in rows if x['arch']==a]
 print(a,[stat(sub,k) for k in ['acoustic','ctc','total']],collections.Counter(x['same_lp'] for x in sub),[sum(x[k] for x in sub) for k in ['top1','top3','native_rank','action']])
