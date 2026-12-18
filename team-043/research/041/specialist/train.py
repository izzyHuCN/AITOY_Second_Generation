from base41 import *
kind=sys.argv[1]
arm='F90000-'+kind+'-A'
assert digest(H/'A.csv')=='f35ddaef2446660bb5585a1b15ef06eb8d990d4a8acd3e25f9e841ceff9b9d05'
rows=read(H/'A.csv')
ref=list(map(json.loads,(H/'A.jsonl').read_bytes().splitlines()))
assert len(rows)==4000 and len(ref)==400 and not {r['pcm'] for r in rows}&set.union(*exclusion()[0].values())
psha=digest(parent_path(kind))
torch.manual_seed(1401)
m=start(kind)
opt=torch.optim.AdamW(m.parameters(),lr=1e-5)
assert len(opt.state)==0
t=time.monotonic()
with (O/(arm+'.jsonl')).open('x') as log:
    for i in range(1,401):
        batch=rows[i*10-10:i*10]
        fs,ys=zip(*(feature(r) for r in batch))
        lens=list(map(len,fs))
        tt=torch.tensor(list(map(fe.conv_len,lens)))
        assert tt.tolist()==[int(r['frames']) for r in batch]
        lp=m(torch.nn.utils.rnn.pad_sequence(fs,batch_first=True).transpose(1,2),lengths=lens).log_softmax(-1)
        loss=torch.nn.functional.ctc_loss(lp.transpose(0,1),torch.tensor(sum(ys,[])),tt,torch.tensor(list(map(len,ys))),reduction='sum')
        opt.zero_grad(set_to_none=True);loss.backward()
        grad=float(torch.nn.utils.clip_grad_norm_(m.parameters(),5,error_if_nonfinite=True))
        opt.step()
        rec=dict(step=i,batch=sha(''.join(r['pcm'] for r in batch).encode()),frames=tt.tolist(),loss=float(loss.detach()),pre_clip=grad,state=state(m))
        assert all(rec[k]==ref[i-1][k] for k in ('step','batch','frames'))
        print(json.dumps(rec,allow_nan=False),file=log,flush=True)
        if i%50==0:print(arm,i,round(time.monotonic()-t,1))
        if i in (100,400):
            name=arm+str(i)
            torch.save(dict(model=m.state_dict(),weight_sha256=state(m),steps=i,parent=psha,cfg=m.config(),vocab=fe.VOCAB),O/(name+'.pt'))
            (O/(name+'.bin')).write_bytes(blob(m))