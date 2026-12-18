"""Equal 1200-step feasibility pilot, public reads exclusively. No private evaluation or threshold tuning."""
import os,sys,random,csv,json,hashlib,time
from pathlib import Path
O=Path(__file__).resolve().parent
D=O.parents[1]
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
tag=sys.argv[1]
assert tag in ('f','look','online')
tmp=O/('tmp_'+tag)
tmp.mkdir(exist_ok=True)
os.environ.update(TMP=str(tmp),TEMP=str(tmp),TORCH_HOME=str(tmp),CUDA_VISIBLE_DEVICES='')
sys.path[:0]=[str(D/'032_总控验收/public33'),str(D/'039/gpu/libs')]
import torch,model_x1,frontend as fe,soundfile as sf
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
from torch.nn import functional as F
import numpy as np
sys.path.insert(0,str(D/'043/gpu'))
from encoder import Causal43
sys.path.insert(0,str(O))
from look import Look
assert (D/'042_总控验收/rank/causal43.py').read_text(encoding='utf8').split('class Causal43')[1].split('if __name__')[0].strip()==(D/'043/gpu/encoder.py').read_text(encoding='utf8').split('class Causal43')[1].strip()
stats=torch.from_numpy(np.fromfile(D/'043/gpu/stats.f32',dtype='<f4').reshape(2,40))
cfg=json.loads((D/'032_总控验收/public33/pipeline.json').read_bytes())
assert cfg['param_hash']=='06ba6c1b4ce7c054'
sha=lambda b:hashlib.sha256(b).hexdigest()
p=D/'042_night/data/T.csv'
assert sha(p.read_bytes())=='dd7e2ed57e5d055658833a99c2e734ecef175cdc2b12cbfbb3fdeba9f1bc88f5'
train=[r for r in csv.DictReader(p.open(encoding='utf-8-sig')) if r['source']=='LibriSpeech360']
pool=json.loads((D/'040/gpu/hold.json').read_bytes())
speakers=sorted({r['speaker'] for r in pool})
assert len({r['pcm'] for r in train})==2000 and len(speakers)==90
assert not {r['speaker'].split(':')[-1] for r in train}&set(speakers)
assert not {r['pcm'] for r in train}&{r['pcm'] for r in pool}
dev=[r for s in speakers for r in sorted([r for r in pool if r['speaker']==s],key=lambda r:r['pcm'])[:3]]
def features(r):
    f=D/'039/gpu/audio'/(r['id']+'.flac')
    assert sha(f.read_bytes())==r['file']
    pcm,sr=sf.read(f,dtype='int16')
    assert sr==16000 and pcm.ndim==1 and sha(pcm.tobytes())==r['pcm']
    if tag!='f':
        z=torch.stft(torch.from_numpy(pcm).float()/32768,512,160,400,fe._WIN,center=True,pad_mode='constant',return_complex=True)
        x=(torch.log(fe._FB@(z.real.square()+z.imag.square())+1e-6).T-stats[0])/(stats[1]+1e-5)
    else:
        x=fe.process(pcm,cfg)['feat']
    y=fe.encode(r.get('text',r.get('transcript')))
    assert len(y)>0 and len(y)+fe.label_repeats(y)<=fe.conv_len(len(x))
    return x,y
def edit(a,b):
    p=list(range(len(b)+1))
    for i,x in enumerate(a):
        z=[i+1]
        for j,y in enumerate(b):z.append(min(z[-1]+1,p[j+1]+1,p[j]+(x!=y)))
        p=z
    return p[-1]
torch.manual_seed(143)
model=model_x1.CTCNet() if tag=='f' else Look() if tag=='look' else Causal43()
assert sha(stats.numpy().tobytes())=='4ebd4448b0cf0c2a70758d148c0fa45b4f593a104c8eaf19eae8bf335cc1a712'
init=sha(b''.join(v.numpy().tobytes() for v in model.state_dict().values()))
opt=torch.optim.AdamW(model.parameters(),lr=.001)
def batch(data):
    fs,ys=zip(*data)
    lens=[len(x) for x in fs]
    t=torch.tensor([fe.conv_len(n) for n in lens])
    x=torch.nn.utils.rnn.pad_sequence(fs,batch_first=True).transpose(1,2)
    lp=(model(x,lengths=lens) if tag!='online' else model(x)).log_softmax(-1)
    return lp,t,ys,F.ctc_loss(lp.transpose(0,1),torch.tensor(sum(ys,[])),t,torch.tensor([len(y) for y in ys]),reduction='sum')
@torch.inference_mode()
def check():
    model.eval()
    errors=chars=cost=0
    for j in range(0,len(val),10):
        lp,t,ys,loss=batch(val[j:j+10])
        cost+=float(loss)
        for a,b,c in zip(lp,t,ys):
            pred=[i for i in a[:b].argmax(-1).unique_consecutive().tolist() if i]
            errors+=edit(c,pred);chars+=len(c)
    model.train()
    return dict(errors=errors,chars=chars,cer=errors/chars,nll=cost/chars)
val=list(map(features,dev))
data=list(map(features,train))
rng=random.Random(143)
order=list(range(len(data)))
progress=[]
feed=hashlib.sha256()
start=time.monotonic()
for epoch in range(1,7):
    rng.shuffle(order)
    frames=0
    for j in range(0,2000,10):
        idx=order[j:j+10]
        feed.update(''.join(train[i]['pcm'] for i in idx).encode())
        lp,t,ys,loss=batch([data[i] for i in idx])
        frames+=int(t.sum())
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),5.,error_if_nonfinite=True)
        opt.step()
    r=dict(init=init,steps=epoch*200,frames=frames,stream=feed.hexdigest(),dev_sha=sha(''.join(r['pcm'] for r in dev).encode()),dev_n=len(dev),params=sum(p.numel() for p in model.parameters()),wall=time.monotonic()-start,**check())
    progress.append(r)
    print(tag,r['steps'],r['cer'],r['nll'],flush=True)
    (O/(tag+'_pilot.json')).write_text(json.dumps(progress,indent=2))
torch.save({'model':model.state_dict(),'steps':1200,'seed':143,'stream':feed.hexdigest()},O/(tag+'_pilot.pt'))

