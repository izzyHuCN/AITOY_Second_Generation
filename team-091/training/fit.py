"""V2A 16/64 CTC + optional frozen teacher. Training-only features. No source recordings or evaluation data."""
from pathlib import Path
import os, sys, hashlib, argparse, csv, json, io, contextlib, tempfile, random
P=Path(__file__).resolve().parent
os.chdir(P);U=P;B=Path(".")
os.environ.update(TEMP=str(P),TMP=str(P),TMPDIR=str(P),TORCHINDUCTOR_CACHE_DIR=str(P/'torch_cache'),OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
tempfile.tempdir=str(P)
import torch, numpy as np, sentencepiece as spm
from train_nemo_stream import BatchPre,SModel,ctc_greedy
from tnm_read import read_tnm
from quant_ops import fq_weight
import export_nemo
from torch.nn import functional as F
torch.set_num_threads(1)
torch.backends.cuda.matmul.allow_tf32=False
torch.backends.cudnn.allow_tf32=False
def sha(f):
    with f.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def dump(f,x):f.write_text(json.dumps(x,indent=2),'utf8')
source=U/'oido_v2a.tnm'
assert __debug__ and sha(source)=='401db1f5e7789cef76c2953c108778539eb668aef9524e82bff7ea3e265c07ef'
assert sha(B/'tokenizer.model')=='d9b04033136c5d0413047fe94d2f0ab6cb088d292014bb076ee1700bdac545a9'
sp=spm.SentencePieceProcessor(model_file=str(B/'tokenizer.model'))
def model():
    m,h,mu,std,pieces=read_tnm(source)
    assert [h[k]for k in ['bits','flags','chunk','left','stack','vocab','layers','conv_ch']]==[4,3,8,64,2,1024,16,64]
    assert pieces==['' if sp.is_unknown(i) or sp.is_control(i) else sp.id_to_piece(i).replace('▁',' ')for i in range(sp.get_piece_size())]
    assert mu.shape==std.shape==(80,) and torch.isfinite(mu).all() and torch.isfinite(std).all() and std.min()>0
    return m,h,mu,std,pieces
def emit(m,mu,std,out,step):
    # A CTC-only exporter needs no external NVIDIA weights when a full V2 checkpoint is given.
    folder=out/'ctc_only';folder.mkdir(exist_ok=True)
    torch.save({},folder/'state_dict_plain.pt')
    f=out/'train.pt'
    torch.save(dict(cfg=m.cfg,model=m.state_dict(),norm_mean=mu,norm_std=std,step=step,stream=True,chunk=16,left=64),f)
    with contextlib.redirect_stdout(io.StringIO()):
        export_nemo.export(str(folder),str(out/'emit.tnm'),4,str(f),str(B/'tokenizer.model'),8,64)
    return np.fromfile(out/'emit.tnm','u1')
def dataset():
    info=json.loads((P/'dataset.json').read_bytes())
    assert info['source']==sha(source) and info['features']==sha(P/'features.f16') and info['labels']==sha(P/'labels.json')
    xs=json.loads((P/'labels.json').read_bytes())
    frames=np.memmap(P/'features.f16',dtype='<f2',mode='r').reshape(-1,80)
    assert len(xs)==info['clips']==14795
    offset=0
    for t,w,clean,aug in xs:
        assert w in (1,2,3) and min(t)>0 and max(t)<1024
        for i,n in (clean,aug):
            assert i==offset and not frames[i+n-1].any()
            assert (n+7)//8>=len(t)+sum(a==b for a,b in zip(t,t[1:]))
            offset+=n
    assert offset==len(frames)
    return xs,frames,info
def run(a):
    out=P/a.name
    assert out.resolve().parent==P and a.steps>0 and a.batch>0
    out.mkdir(exist_ok=False)
    rng=random.Random(a.seed);torch.manual_seed(a.seed)
    m,h,mu,std,pieces=model()
    stock=np.fromfile(source,'u1');rt=emit(m,mu,std,out,0)
    assert len(stock)==len(rt) and np.array_equal(stock[:64],rt[:64])
    reread,*_=read_tnm(out/'emit.tnm')
    err=max(float((v-reread.state_dict()[k]).abs().max())for k,v in m.state_dict().items())
    assert err<1e-5
    print('repack',int((rt!=stock).sum()),err,flush=True)
    xs,frames,trace=dataset()
    m.requires_grad_(False)
    m.head.requires_grad_(True)
    for layer in m.layers[-2:]:
        for n,p in layer.named_parameters():
            if n.startswith('norm_')or n.startswith('dw.'):p.requires_grad_(True)
    net=SModel(m,4).to(a.device).train()
    tt=SModel(model()[0].requires_grad_(False),4).to(a.device).eval()if a.kd else None
    trainable={k:v for k,v in m.named_parameters() if v.requires_grad}
    opt=torch.optim.AdamW([dict(params=[p for k,p in trainable.items()if k!="head.weight"]),dict(params=[m.head.weight],lr=a.head_lr)],lr=a.lr,weight_decay=0.,foreach=False)
    meta=dict(header=h,source=sha(source),repacked_changed=int((rt!=stock).sum()),max_repack_delta=err,trainable=list(trainable),parameters=sum(p.numel()for p in trainable.values()),total=sum(p.numel()for p in m.parameters()),run=vars(a),stream=[16,64],inputs=trace,torch=torch.__version__,log=[])
    wt=[v[1]for v in xs]
    aug_rng=random.Random(a.seed+1)
    for i in range(a.steps):
        batch=rng.choices(range(len(xs)),weights=wt,k=a.batch)
        ts=[];feat=[];augment=[]
        for j in batch:
            t,_,clean,aug=xs[j]
            augmented=a.arm=='aug' and aug_rng.random()<.5
            offset,n=aug if augmented else clean
            feat.append(torch.from_numpy(frames[offset:offset+n].astype(np.float32)).to(a.device))
            ts.append(t);augment.append(augmented)
        x=torch.nn.utils.rnn.pad_sequence(feat,batch_first=True)
        lengths=torch.tensor([len(f)for f in feat],device=a.device)
        targets=torch.tensor([k for t in ts for k in t],device=a.device)
        tl=torch.tensor(list(map(len,ts)),device=a.device)
        opt.zero_grad(set_to_none=True)
        z,n=net(x,lengths,16,64)
        assert torch.equal(n,(lengths+7)//8)
        loss=ctc=F.ctc_loss(z.log_softmax(-1).transpose(0,1),targets,n.cpu(),tl.cpu(),blank=1024,reduction='sum')/tl.sum()
        kd=torch.zeros((),device=a.device)
        if tt:
            with torch.no_grad():zz,_=tt(x,lengths,16,64)
            mask=torch.arange(z.shape[1],device=a.device)[None]<n[:,None]
            kd=F.kl_div((z[mask]/2).log_softmax(-1),(zz[mask]/2).softmax(-1),reduction='batchmean')*4
            loss=ctc+a.kd*kd
        assert torch.isfinite(loss)
        loss.backward();gn=torch.nn.utils.clip_grad_norm_(list(trainable.values()),1.,error_if_nonfinite=True);opt.step()
        meta['log'].append(dict(step=i+1,ctc=ctc.item(),kd=kd.item(),grad=gn.item(),indices=batch,augment=augment,greedy=[sp.decode(ctc_greedy(v,int(k),1024))for v,k in zip(z.detach(),n)]))
        if (i+1)%20==0 or i<3:print(i+1,ctc.item(),kd.item(),gn.item(),flush=True)
    m.cpu()
    q1=emit(m,mu.cpu(),std.cpu(),out,a.steps)
    mask=rt!=q1
    assert mask.any()and not mask[:64].any()
    path=out/'trial.tnm';np.where(mask,q1,stock).tofile(path)
    check,h2,a2,b2,p2=read_tnm(path)
    assert h2==h and torch.equal(a2,mu.cpu()) and torch.equal(b2,std.cpu())and pieces==p2
    before=model()[0].state_dict();after=check.state_dict()
    changed=[k for k,v in before.items()if not torch.equal(v,after[k])]
    assert set(changed)<=set(trainable)and 'head.bias'in changed and any(k.startswith('layers.')for k in changed)
    for k,v in trainable.items():
        want=fq_weight(v.detach(),8)if k=='head.weight'else v.detach()
        assert torch.allclose(after[k],want,atol=1e-6,rtol=1e-5),k
    meta.update(head_weight_prequant_changed=int((before['head.weight']!=m.head.weight.detach()).sum()),head_weight_quant_changed=int((before['head.weight']!=after['head.weight']).sum()),changed=changed,trial=sha(path),bytes_changed=int((stock!=np.fromfile(path,'u1')).sum()),checkpoint=sha(out/'train.pt'))
    dump(out/'receipt.json',meta)
    print('passed',meta['parameters'],meta['bytes_changed'],meta['trial'])
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--device',choices=['cpu','cuda'],default='cpu');ap.add_argument('--steps',type=int,default=3)
    ap.add_argument('--batch',type=int,default=4);ap.add_argument('--lr',type=float,default=7e-5);ap.add_argument('--kd',type=float,default=.6)
    ap.add_argument('--arm',choices=['clean','aug'],required=True);ap.add_argument('--head-lr',type=float,default=.0012)
    ap.add_argument('--name',required=True);ap.add_argument('--seed',type=int,default=9101)
    run(ap.parse_args())

