import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from shared import *
from stream import Stream
import itertools
old=D/'043/control'
def save(n,rows):
 with (O/n).open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def load(a):return json.loads(a.read_bytes())
def state(m):return sha(b''.join(v.numpy().tobytes() for v in m.state_dict().values()))
def greedy(x):return [i for i in x.argmax(-1).unique_consecutive().tolist() if i]
def delta(x,y):
 assert x.shape==y.shape
 return float((x-y).abs().max())
def ck(path):
 a=torch.load(path,map_location='cpu',weights_only=True)
 assert a['steps']==1200 and a['seed']==143 and a['stream']==epochs[-1]['stream']
 return a['model']
epochs=load(O/'look_pilot.json')
assert len(epochs)==6 and len(dev)==263 and len(set(r['speaker'] for r in train))==726
for m in ['f','online','look']:
 p=(old if m=='f' else O)
 log=load(p/(m+'_pilot.json'))
 assert len(log)==6
 for x,y in zip(log,epochs):
    assert all(x[k]==y[k] for k in ['steps','stream','dev_sha','dev_n','chars'])
    if m!='f':assert x['init']==init and x['frames']==330750
    if m=='online':
        z=load(old/'online_pilot.json')[x['steps']//200-1]
        assert all(z[k]==x[k] for k in z if k!='wall')
a=ck(old/'online_pilot.pt');b=ck(O/'online_pilot.pt')
assert all(torch.equal(a[k],b[k]) for k in a)
model.load_state_dict(ck(O/'look_pilot.pt'));model.eval()
def masks():
 rows=[]
 for n in [1,2,3,4,5,7,8,9,10,11,16,17,31,32,33,100,101,321]:
    x=torch.randn(2,40,n+23,requires_grad=True)
    y=model(x,[n,n+23])[0,:(n+1)//2]
    z=model(x[:1,:,:n])[0]
    gap=delta(y,z)
    y.square().sum().backward()
    leak=float(x.grad[0,:,n:].abs().max())
    assert leak==0 and gap<1e-4
    with torch.no_grad():
        st=None;seq=[]
        for t in x[:1,:,:n].split(1,dim=2):
            q,st=model.chunk(t,st);seq.append(q)
        q,st=model.chunk(x[:1,:,:0],st,True)
        diff=delta(torch.cat(seq+[q],1)[0],z)
        assert diff<1e-4
        rows.append(dict(length=n,pad_delta=gap,pad_gradient=leak,one_frame_delta=diff,flush=q.shape[1]))
 save('masks.csv',rows)
masks()
@torch.inference_mode()
def run():
 checks=[];scores=[];timeline=[];idx=list(range(2000));rng=random.Random(143);h=hashlib.sha256()
 for epoch in epochs:
    rng.shuffle(idx)
    for j in range(0,2000,10):
        blob=''.join(train[i]['pcm'] for i in idx[j:j+10]).encode()
        h.update(blob);timeline.append(dict(step=len(timeline)+1,batch=sha(blob),stream=h.hexdigest()))
    assert h.hexdigest()==epoch['stream']
 save('batches.csv',timeline)
 assert sha(''.join(r['pcm'] for r in dev).encode())==epochs[-1]['dev_sha']
 for i,r in enumerate(dev):
    pcm,sr=sf.read(D/'039/gpu/audio'/(r['id']+'.flac'),dtype='int16')
    assert sr==16000 and sha(pcm.tobytes())==r['pcm']
    x,y=features(r);ref=model(x.T[None])[0]
    stream=Stream(fe,stats);state=None;seq=[];pos=0;count=0;cache=0
    for w in itertools.cycle((113,160,511,256,1024,2048,4096)):
        end=min(len(pcm),pos+w);eos=pos==len(pcm)
        frames=list(stream.push(pcm[pos:end],eos))
        z=torch.stack([v for _,v in frames]).T[None] if frames else x.T[None,:,:0]
        out,state=model.chunk(z,state,eos)
        cache=max(cache,sum(v.untyped_storage().nbytes() for v in state[:4]))
        seq.append(out[0]);count+=out.size(1)
        if eos:break
        assert count==max(0,(end-1536)//320+1)
        pre=count;pos=end
    full=torch.cat(seq)
    err=delta(full,ref)
    assert err<.001 and cache==5120,(i,err,cache)
    split=len(pcm)//2
    other=pcm.copy();other[split:]=0
    def prefix(p):
        z=torch.stft(torch.from_numpy(p).float()/32768,512,160,400,fe._WIN,center=True,pad_mode='constant',return_complex=True)
        return model(((torch.log(fe._FB@(z.real.square()+z.imag.square())+1e-6).T-stats[0])/(stats[1]+1e-5)).T[None])[0]
    stable=(split-1536)//320+1
    assert stable>0
    # Same shape, different suffix. Only outputs whose last required sample precedes split.
    future=delta(ref[:stable],prefix(other)[:stable])
    assert future==0
    checks.append(dict(id=r['id'],speaker=r['speaker'],pcm=r['pcm'],samples=len(pcm),frames=len(ref),before_end=pre,flush=count-pre,cache=cache,max_delta=err,argmax_diff=int((ref.argmax(-1)!=full.argmax(-1)).sum()),same=int(greedy(full)==greedy(ref)),prefix=stable,future_delta=future,stream_edits=edit(y,greedy(full))))
    if i%50==0:print(i,flush=True)
 save('checks.csv',checks)
 print(len(checks),max(r['max_delta'] for r in checks),[sum(r[k] for r in checks) for k in ['frames','before_end','argmax_diff','same','stream_edits']])
run()


