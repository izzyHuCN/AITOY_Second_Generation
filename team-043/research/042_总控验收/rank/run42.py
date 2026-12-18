from eval42 import *
import torch.nn.functional as F
def train():
    stream=read(H/'A.csv')
    assert digest(H/'A.csv')=='f35ddaef2446660bb5585a1b15ef06eb8d990d4a8acd3e25f9e841ceff9b9d05'
    assert len({r['pcm'] for r in stream})==4000 and not {r['pcm'] for r in stream}&set.union(*exclusion()[0].values())
    ref=list(map(json.loads,(X/'X.jsonl').read_bytes().splitlines()))
    assert digest(X/'X.jsonl')=='4d19a52f08d033df55c09751d9a5c32ee95bbcf646caf63d711e5529f5229c83'
    targets_by_id=targets()
    assert sum(r['source']=='user' for r in stream)==200
    torch.manual_seed(1401)
    m=start().train()
    opt=torch.optim.AdamW(m.parameters(),lr=1e-5)
    recs=[]
    for step in range(1,401):
        batch=stream[step*10-10:step*10]
        fs,ys=zip(*(feature(r) for r in batch))
        lens=list(map(len,fs))
        tt=torch.tensor(list(map(fe.conv_len,lens)))
        key=sha(''.join(r['pcm'] for r in batch).encode())
        assert key==ref[step-1]['batch'] and tt.tolist()==ref[step-1]['frames']
        lp=m(torch.nn.utils.rnn.pad_sequence(fs,batch_first=True).transpose(1,2),lengths=lens).log_softmax(-1)
        losses=F.ctc_loss(lp.transpose(0,1),torch.tensor(sum(ys,[])),tt,torch.tensor(list(map(len,ys))),reduction='none')
        penalty=lp.new_zeros(())
        used=0
        for i,r in enumerate(batch):
            if r['source']!='user': continue
            assert fe.encode(targets_by_id[r['id']])==ys[i]
            x=lp[i,:tt[i]]
            with torch.no_grad():
                keep=coarse(x.detach().numpy())[0][:32]
                cand=[j for j in keep if groups[j]!=truth(r['id']) and len(c.lib[j])+fe.label_repeats(c.lib[j])<=len(x)]
                if not cand:continue
                scores=c.ctcscore.batch_scores(x.detach(),[c.lib[j] for j in cand],'cpu')[0].astype(float)/c.lens[cand]
                rival=cand[int(np.argmax(scores))]
            y=torch.tensor(fe.encode(targets_by_id[names[rival]]),dtype=torch.long)
            assert len(y)==c.lens[rival]
            neg=F.ctc_loss(x[:,None,:],y,tt[i:i+1],torch.tensor([len(y)]),reduction='sum')
            gap=neg/len(y)-losses[i]/len(ys[i])
            penalty=penalty+len(ys[i])*.1*F.softplus((.5-gap)/.1)
            used+=1
        loss=losses.sum()+penalty
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(),5,error_if_nonfinite=True)
        opt.step()
        recs.append(dict(step=step,batch=key,used=used,ctc=float(losses.sum().detach()),penalty=float(penalty.detach()),state=state(m)))
        if step%100==0:print(step,sum(r['used'] for r in recs),flush=True)
    write('trace.csv',recs)
    torch.save(dict(model=m.state_dict(),weight_sha256=state(m),steps=400,parent=psha,cfg=m.config(),vocab=fe.VOCAB),O/'R400.pt')
    return m.eval()
if __name__=='__main__':
    model=train()
    assert len(xblob(model))==438532
    items=cases()
    rows=[]
    for it,p in zip(items,evaluate(model,items,'none','R400'),strict=True):
        p['ref']=it.get('ref_v') or ''
        rows.append(p)
    write('R400.csv',rows)
    print(len(rows),sum(x['equiv'] for x in rows[:800]))
