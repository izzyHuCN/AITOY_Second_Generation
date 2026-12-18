"""Public-only X1 verification and continuation. Run with python -IB."""
import csv, hashlib, itertools, json, math, random, sys, time, zipfile
from pathlib import Path
import torch
from torch.nn import functional as F
if not __debug__:
    raise RuntimeError("checks must be enabled")
torch.set_num_threads(1)
HERE = Path(__file__).resolve().parent
CLOUD = sys.argv[1:] == ["--run-public-040"]
assert CLOUD or sys.argv[1:] == ["--cpu"]
if CLOUD:
    pub = Path("/workspace/036_zcode_b/public36")
    assert HERE == Path("/workspace/040_gpu") and torch.cuda.is_available()
    trainer, train, old = pub, pub/"train.csv", pub/"run"
else:
    d = HERE.parents[1]
    pub = d/"032_总控验收/public33"
    z = d/"036/ZCode-B"
    trainer, train, old = z/"scripts", z/"results/cloud/package/train.csv", z/"results/cloud/run"
out = HERE/("run" if CLOUD else "cpu")
device = "cuda" if CLOUD else "cpu"
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(name, obj):
    (out/name).write_text(json.dumps(obj, indent=2, allow_nan=False), encoding="utf8")
def rows(p):
    with p.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))
parent = (Path("/workspace/038_gpu/run") if CLOUD else d/"038/gpu/returned")/"f80000.pt"
pins = {
    parent:"0fe6b25f94e7dffc5f7a1ed15910995e1db19b92d1e93f93764bad117f5307ec",
    train:"b519a797f7ca18aebd51ff0a5c694374fddd20e157ea8b800892edf38e197961",
    trainer/"public_train_036.py":"bd8a52f24b3dc4b3b9140e8e3d8cb245a2a76d0eba48e85527e2d7fc12c34a98",
    pub/"frontend.py":"8132a2c0bc03800683779aa26f4431594754ceaf113091c7af470149f5ed1922",
    pub/"model_x1.py":"ccd5592493c8ddd6ae377ba5e933f70933d7cbd672f2dc2073424c1cce09f096",
    pub/"pipeline.json":"0407736ae715498f37aafc7008d5b9dfde8ababdeaf1df4b6263b53d9db8a640",
    pub/"manifest.csv":"5d263d94a42ac6c0dd4c3573ecfb769ca0319c5477028163c323a64b07dfb8ba",
    pub/"split.json":"d85fe4631ea25e14785df22bc2f1a1a69322ae89c91e1f72443966b04112905f",
    pub/"eval33.py":"103163bc7fe110cb0874b621bd8582a3b9fa9ac128b55dc3a99a04caba5f7dcb"}
for path, h in pins.items():
    assert sha(path)==h, path.name
sys.path.extend([str(pub),str(trainer)])
import frontend as fe, model_x1, eval33, public_train_036 as T
tr = rows(train)
val_ids = set(json.loads((pub/"split.json").read_bytes())["val_sample_ids"])
val = [r for r in rows(pub/"manifest.csv") if r["sample_id"] in val_ids]
assert len(tr)==23551 and len(val)==440
for key in ("sample_id","pcm_sha256","speaker"):
    a,b = ({r[key] for r in group} for group in (tr,val))
    assert not a & b and (len(a),len(b))==((256,39) if key=="speaker" else (23551,440))
assert all(r["source_id"]=="LIBRISPEECH" and r["cloud_permission"]=="proven_cc_by" and
           r["license_name"]=="CC BY 4.0" for r in tr+val)
out.mkdir(exist_ok=not CLOUD)
dump("inputs.json",dict(pins={p.name:h for p,h in pins.items()},train=len(tr),val=len(val),
    torch=torch.__version__,device=torch.cuda.get_device_name() if CLOUD else "cpu",script=sha(Path(__file__))))
meta=dict(manifest_sha256=pins[train],seed=20261215,batch_size=4,pipeline_hash="06ba6c1b4ce7c054",device="cuda",lr=.0001)
def restore(path,step,expected,rd,wh):
    net=model_x1.CTCNet().to(device)
    opt=torch.optim.AdamW(net.parameters(),lr=1e-4)
    rng=random.Random(0)
    actual,_=T.load_ckpt(path,net,opt,rng,meta,expected_sha=expected)
    assert actual==step and T.state_sha(net)==wh and T.rng_digest(rng)==rd
    assert len(opt.param_groups)==1 and len(opt.state)==len(list(net.parameters()))
    group=opt.param_groups[0]
    assert (group["lr"],group["betas"],group["eps"],group["weight_decay"])==(.0001,(.9,.999),1e-8,.01)
    for p in net.parameters():
        st=opt.state[p]
        assert st["step"].item()==step
        for k in ("exp_avg","exp_avg_sq"):
            assert st[k].shape==p.shape and torch.isfinite(st[k]).all()
        assert (st["exp_avg_sq"]>=0).all()
    dump(f"state{step}.json",dict(step=step,adam_states=len(opt.state),lr=group["lr"],rng=rd,weight=wh,checkpoint=expected))
    return net,opt,rng
@torch.no_grad()
def validate(net,step):
    net.eval()
    cfg=json.loads((pub/"pipeline.json").read_bytes())
    samples=[]
    for r in val:
        path=pub/r["audio_relpath"]
        assert sha(path)==r["file_sha256"]
        pcm=fe.read_wav(path)
        assert hashlib.sha256(pcm.tobytes()).hexdigest()==r["pcm_sha256"]
        samples.append((fe.process(pcm,cfg)["feat"],r))
    samples.sort(key=lambda x:len(x[0]))
    details=[]
    for i in range(0,len(samples),8):
        batch=samples[i:i+8]
        lens=[len(f) for f,_ in batch]
        x=torch.nn.utils.rnn.pad_sequence([f for f,_ in batch],batch_first=True).transpose(1,2).contiguous()
        logits=net(x.to(device),lengths=lens)
        for j,(feat,r) in enumerate(batch):
            n=net.conv_len(len(feat))
            lp=logits[j,:n].log_softmax(-1)
            ref=fe.normalize(r["text"])
            lab=fe.encode(ref)
            assert n>=len(lab)+fe.label_repeats(lab)
            loss=float(F.ctc_loss(lp.unsqueeze(1),torch.tensor([lab],device=device),torch.tensor([n],device=device),
                                  torch.tensor([len(lab)],device=device),reduction="sum"))
            assert math.isfinite(loss)
            hyp="".join(fe.VOCAB[k] for k,_ in itertools.groupby(lp.argmax(-1).tolist()) if k).strip()
            details.append(dict(speaker=r["speaker"],sample_id=r["sample_id"],chars=len(ref),frames=n,
                                edits=eval33.edit_distance(hyp,ref),loss=loss))
    def agg(rs):
        sums={k:sum(z[k] for z in rs) for k in ("chars","frames","edits","loss")}
        return dict(n=len(rs),**sums,cer=sums["edits"]/sums["chars"],loss_char=sums["loss"]/sums["chars"],
                    loss_frame=sums["loss"]/sums["frames"])
    total=agg(details)
    assert (total["chars"],total["frames"])==(27521,93066)
    by={s:agg([r for r in details if r["speaker"]==s]) for s in sorted({r["speaker"] for r in details})}
    dump(f"eval{step}.json",dict(total=total,speakers=by,rows=details))
    print(step,total,flush=True)
    if step==80000:
        assert abs(total["edits"]-11228)<=5 and abs(total["loss_char"]-1.360615)<.001
import io, subprocess, collections, numpy as np, shutil
from concurrent.futures import ThreadPoolExecutor
pack=HERE/'public040.zip'
packhash='5803bceacd8a8b4fc28e0ba3c0f0f7fd8c9d0e1a1d85dc346a3d709dc1f3b0fb'
seed=20261217040
def initial():
    return restore(parent,80000,pins[parent],"9edc0e18a37ff29a0f8b748593f5cec18010169282459e07ede2f0263e4b92b5","54438d955bfea3770a660a015c8dee0a066ce56d409eccc6b7cfae567e6c4c86")
def schedule(new):
    groups=collections.defaultdict(list)
    for i,r in enumerate(new):groups[r['speaker']].append(i)
    assert len(groups)==816
    gen=random.Random(seed)
    pool=[]
    for _ in range(25):
        line=sorted(groups)
        gen.shuffle(line)
        if pool and pool[-1]==line[0]:line.reverse()
        pool.extend(line)
    bins={}
    for sp in pool[:20000]:
        if not bins.get(sp):
            bins[sp]=groups[sp].copy()
            gen.shuffle(bins[sp])
        yield bins[sp].pop()
def new_data():
    while CLOUD and (not pack.exists() or pack.stat().st_size<1164690992):
        if time.monotonic()-started>2600:raise TimeoutError('upload')
        time.sleep(5)
    assert T.sha_file(pack)==packhash
    if not CLOUD:sys.path.insert(0,str(d/'039/gpu/libs'))
    try:import soundfile as sf
    except ImportError:sf=None
    with zipfile.ZipFile(pack) as z:
        new=json.loads(z.read('new.json'))
        assert len(new)==11724
        def decode(r):
            data=z.read(r['id']+'.flac')
            assert hashlib.sha256(data).hexdigest()==r['file']
            if sf:
                a,sr=sf.read(io.BytesIO(data),dtype='int16')
                assert sr==16000
            else:
                a=np.frombuffer(subprocess.run(['ffmpeg','-loglevel','error','-threads','1','-i','pipe:0','-f','s16le','pipe:1'],input=data,stdout=subprocess.PIPE,check=True).stdout,dtype='<i2')
            assert hashlib.sha256(a.tobytes()).hexdigest()==r['pcm']
            return a
        with ThreadPoolExecutor(6) as workers:
            samples=list(workers.map(decode,new))
    print('decoded',len(new),flush=True)
    return new,samples
def stage(label,new=None,samples=None):
    net,opt,rng=initial()
    net.train()
    mix=new is not None
    seq=iter(schedule(new)) if mix else None
    cfg=json.loads((pub/'pipeline.json').read_bytes())
    cache={}
    start=time.monotonic()
    path=out/(label+'.pt')
    nsteps=10000 if CLOUD else 2
    meta2=dict(meta,arm=label,new_pack=packhash if mix else None,new_seed=seed if mix else None,new_slots=nsteps*2 if mix else 0)
    if not CLOUD:meta2['device']='cpu'
    with (out/(label+'.jsonl')).open('w') as log:
        for k in range(1,nsteps+1):
            if time.monotonic()-started>3800:raise TimeoutError('time budget')
            idx=rng.sample(range(len(tr)),4)
            if mix:idx=idx[:2]+[len(tr)+next(seq) for _ in range(2)]
            items=[]
            for i in idx:
                if i not in cache:
                    if i<len(tr):
                        r=tr[i]
                        a=fe.read_wav(pub/r['audio_relpath'])
                        text=r['text']
                    else:
                        a=samples[i-len(tr)];text=new[i-len(tr)]['transcript']
                    feat=fe.process(a,cfg)['feat']
                    lab=fe.encode(text)
                    assert lab and net.conv_len(len(feat))>=len(lab)+fe.label_repeats(lab)
                    cache[i]=feat,lab
                items.append(cache[i])
            lens=[len(x) for x,y in items]
            x=torch.nn.utils.rnn.pad_sequence([f for f,l in items],batch_first=True).transpose(1,2).contiguous()
            logits=net(x.to(device),lengths=lens)
            total=0.
            for j,(f,l) in enumerate(items):
                L=net.conv_len(len(f))
                total=total+F.ctc_loss(logits[j,:L].log_softmax(-1).unsqueeze(1),torch.tensor([l],device=device),torch.tensor([L]),torch.tensor([len(l)]),reduction='sum')
            opt.zero_grad(set_to_none=True)
            total.backward()
            gn=float(torch.nn.utils.clip_grad_norm_(net.parameters(),5,error_if_nonfinite=True))
            opt.step()
            log.write(json.dumps(dict(step=k+80000,idx=idx,frames=lens,loss=float(total.detach()),grad=gn,seconds=round(time.monotonic()-start,3)),allow_nan=False)+'\n')
            if k%500==0 or k==nsteps:
                log.flush()
                tmp=path.with_suffix('.part')
                T.save_ckpt(tmp,net,opt,rng,80000+k,meta2)
                tmp.replace(path)
                print(label,k,round(time.monotonic()-start),flush=True)
    dump(label+'.json',dict(checkpoint=sha(path),weight=T.state_sha(net),rng=T.rng_digest(rng),arm=label))
    if CLOUD:validate(net,label)
def bundle(name):
    with zipfile.ZipFile(HERE/name,'x',compression=zipfile.ZIP_DEFLATED) as z:
        files=sorted(out.iterdir())
        z.writestr('hashes.json',json.dumps({p.name:sha(p) for p in files}))
        for p in files:z.write(p,p.name)
    print(name,sha(HERE/name),(HERE/name).stat().st_size,flush=True)
if __name__=='__main__':
    started=time.monotonic()
    if CLOUD:
        assert shutil.disk_usage(HERE).free>5*2**30
        print('free',shutil.disk_usage(HERE).free,flush=True)
    validate(initial()[0],80000)
    if CLOUD:
        assert len(T.load_manifest(train))==23551
        stage('old90')
        bundle('old040.zip')
    if not CLOUD:tr[:]=rows(pub/'train.csv');stage('cpu_old_probe')
    stage('mix90' if CLOUD else 'cpu_mix_probe',*new_data())
    if CLOUD:bundle('result040.zip')


