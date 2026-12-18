"""Check actual trained weights on held-out public PCM with an irregular streaming schedule."""
from pathlib import Path
import os,sys,json,hashlib,itertools,csv
O=Path(__file__).resolve().parent
D=O.parents[1]
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
os.environ.update(TEMP=str(O),TMP=str(O),CUDA_VISIBLE_DEVICES='')
sys.path[:0]=[str(D/'032_总控验收/public33'),str(D/'039/gpu/libs'),str(O.parent/'gpu')]
import numpy as np,torch,frontend as fe,soundfile as sf
from encoder import Causal43
from adapter import Online
torch.set_num_threads(1)
model=Causal43()
ck=torch.load(O/'online_pilot.pt',map_location='cpu',weights_only=True)
assert ck['steps']==1200
model.load_state_dict(ck['model']);model.eval()
stats=torch.from_numpy(np.fromfile(O.parent/'gpu/stats.f32',dtype='<f4').reshape(2,40))
pool=json.loads((D/'040/gpu/hold.json').read_bytes())
out=[]
with torch.inference_mode():
    for s in sorted({r['speaker'] for r in pool}):
        r=min((r for r in pool if r['speaker']==s),key=lambda r:r['pcm'])
        pcm,sr=sf.read(D/'039/gpu/audio'/(r['id']+'.flac'),dtype='int16')
        assert hashlib.sha256(pcm.tobytes()).hexdigest()==r['pcm'] and sr==16000
        z=torch.stft(torch.from_numpy(pcm).float()/32768,512,160,400,fe._WIN,center=True,pad_mode='constant',return_complex=True)
        x=(torch.log(fe._FB@(z.real.square()+z.imag.square())+1e-6).T-stats[0])/(stats[1]+1e-5)
        ref=model(x.T[None])[0]
        online=Online(fe,stats,model)
        seq=[];p=0
        for w in itertools.cycle((113,160,511,256,1024)):
            q=min(p+w,len(pcm))
            for i,t,y in online.push(pcm[p:q]):
                assert i==len(seq) and t==i*320 and t+256<=q
                seq.append(y)
            p=q
            if p==len(pcm):break
        pre=len(seq)
        for i,t,y in online.push(pcm[:0],True):
            assert i==len(seq);seq.append(y)
        assert len(seq)==len(ref)
        a=torch.stack(seq)
        delta=(a-ref).abs().max().item()
        differences=int((a.argmax(-1)!=ref.argmax(-1)).sum())
        def greedy(scores):
            return [i for i in scores.argmax(-1).unique_consecutive().tolist() if i]
        out.append(dict(id=r['id'],frames=len(seq),before_end=pre,max_delta=delta,argmax_diff=differences,same=int(greedy(a)==greedy(ref))))
assert len(out)==90
with (O/'online_check.csv').open('w',newline='') as f:
    wr=csv.DictWriter(f,fieldnames=list(out[0]));wr.writeheader();wr.writerows(out)
print(len(out),max(r['max_delta'] for r in out),[sum(r[k] for r in out) for k in ['frames','before_end','argmax_diff','same']])
