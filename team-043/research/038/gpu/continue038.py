"""Public-only X1 verification and continuation. Run with python -IB."""
import csv, hashlib, itertools, json, math, random, sys, time, zipfile
from pathlib import Path
import torch
from torch.nn import functional as F
if not __debug__:
    raise RuntimeError("checks must be enabled")
torch.set_num_threads(1)
HERE = Path(__file__).resolve().parent
CLOUD = sys.argv[1:] == ["--run-public-038"]
assert CLOUD or sys.argv[1:] == ["--cpu"]
if CLOUD:
    pub = Path("/workspace/036_zcode_b/public36")
    assert HERE == Path("/workspace/038_gpu") and torch.cuda.is_available()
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
parent = old/"f60000.pt"
pins = {
    parent:"8c0466557428c909d2fcb3006cc846c8a0c91ca77f07c8f6c2bbd5839b05c818",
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
def grad_stats(log,step,rng=None):
    norms=[]
    with log.open(encoding="utf8") as f:
        head=json.loads(next(f))
        assert head["parent_step"]==step-10000 and head["lr"]==1e-4 and head["manifest_sha256"]==pins[train]
        for i,l in enumerate(f,step-9999):
            rec=json.loads(l)
            assert rec["step"]==i and rec["used"]==4 and not rec["skipped"] and math.isfinite(rec["loss"])
            if rng:
                ids=[tr[j]["sample_id"] for j in rng.sample(range(len(tr)),4)]
                assert ids==rec["sample_ids"]==rec["sampled_ids"] and rec["rng_digest"]==T.rng_digest(rng)
            norms.append(rec["grad_norm"])
    assert len(norms)==10000 and all(math.isfinite(x) and x>=0 for x in norms)
    scales=sorted(min(1,5/(x+1e-6)) for x in norms)
    stats=dict(n=len(norms),clip_fraction=sum(x>5 for x in norms)/len(norms),lr=head["lr"],
               scale_p05_p50_p95=[scales[i] for i in (499,4999,9499)],elapsed=rec["elapsed_s"])
    dump(f"grad{step}.json",stats)
    print(step,stats,flush=True)
    return rec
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
    if step==60000:
        assert abs(total["edits"]-11817)<=5 and abs(total["loss_char"]-1.430487)<.001
def flat(net):
    return torch.nn.utils.parameters_to_vector(net.parameters()).detach()
def synthetic(net,opt,rng):
    # Disposable in-memory update. No training or evaluation audio used.
    net.train()
    x=torch.randn(4,40,83,generator=torch.Generator().manual_seed(38))
    before=flat(net)
    lp=net(x,lengths=[83]*4).log_softmax(-1).transpose(0,1)
    loss=F.ctc_loss(lp,torch.tensor([[3,4,5,6]]*4),torch.tensor([42]*4),torch.tensor([4]*4),reduction="sum")
    loss.backward()
    pre=float(torch.nn.utils.clip_grad_norm_(net.parameters(),5,error_if_nonfinite=True))
    opt.step()
    delta=flat(net)-before
    assert torch.isfinite(delta).all() and delta.norm()>0 and all(st["step"].item()==60001 for st in opt.state.values())
    dump("synthetic.json",dict(discarded=True,loss=loss.item(),preclip_norm=pre,lr=opt.param_groups[0]["lr"],
        update_rms=delta.square().mean().sqrt().item(),relative_update=(delta.norm()/before.norm()).item(),
        next_indices=rng.sample(range(23551),4)))
def main():
    net,opt,rng=restore(parent,60000,pins[parent],"20b319f5b0479791262f28b41329f11aaab47906aa61d5c47263ec815c062756",
                        "533aa515234e9b348cf13b88769455446651e14e3040b41824572ba4e3d378e2")
    grad_stats(old/"f60000.jsonl",60000)
    validate(net,60000)
    if not CLOUD:
        synthetic(net,opt,rng)
        return
    start=time.monotonic()
    prev=parent
    for step in (70000,80000):
        ck=out/f"f{step}.pt"
        log=ck.with_suffix(".jsonl")
        sys.argv=["public_train_036.py","--device","cuda","--resume",str(prev),"--resume-sha256",sha(prev),
                  "--steps",str(step),"--out",str(ck),"--log",str(log),"--timeout-seconds",str(1800-(time.monotonic()-start))]
        assert T.main()==0
        rec=grad_stats(log,step,rng)
        net,opt,rng=restore(ck,step,sha(ck),rec["rng_digest"],rec["weight_sha256"])
        validate(net,step)
        prev=ck
    files=sorted(out.iterdir())
    dump("hashes.json",{p.name:sha(p) for p in files})
    bundle=HERE/"result038.zip"
    with zipfile.ZipFile(bundle,"x",compression=zipfile.ZIP_DEFLATED) as archive:
        for p in sorted(out.iterdir()):
            archive.write(p,p.name)
    print("RETURN",sha(bundle),bundle.stat().st_size,flush=True)
if __name__=="__main__":
    main()
