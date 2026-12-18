from base43 import *
from rank43 import *
import re
manifest=read(O/'train_manifest.csv')
records=list(map(json.loads,(O/'train_k32.jsonl').read_bytes().splitlines()))
lib={r['v_id']:r for r in map(json.loads,(D/'harness-desktop-005/corpus/v_index.jsonl').read_bytes().splitlines())}
texts=targets()
assert max(map(len,texts.values()))<=64
def key(q):return lib[q]['intent'],lib[q]['answer'].strip()
meta=[];teachers=[];data=[]
for row,r in zip(manifest,records,strict=True):
    assert row['pcm']==r['pcm']
    if row['source']=='other_read' and re.search(r"\b(i|my|you|your|me|i'm|mine|cry|cried|heart|love|lucky|virgin|happy|sad)\b",row['label']):continue
    ids=r['ids'];strings=[texts[q] for q in ids]
    raw=np.array(r['scores'])
    gold=row['ref']
    hit=np.array([bool(gold) and key(q)==key(gold) and raw[j]>-1e5 for j,q in enumerate(ids)])
    s,x=features(strings,raw,r['frames'],r['greedy'],r['peak'])
    assert np.isfinite(s).all() and np.isfinite(x).all()
    y=np.r_[hit,not hit.any()]
    alpha=0.;soft=np.zeros(33);weight=1.
    if row['probe']:
        tr=fe.normalize(row['teacher'])
        ds=np.array([dist(q,tr) for q in strings]+[.35])
        ds[:32][raw<=-1e5]=1e5
        soft=np.exp(-ds/.08);soft/=soft.sum()
        nearest=np.flatnonzero(ds==ds.min())
        agree=bool(hit.any() and all(y[j] and j!=32 for j in nearest))
        weight=4.;alpha=.25 if agree else .05
        teachers.append(dict(pcm=r['pcm'],probe=row['probe'],gold=gold,label=row['label'],training_transcript=row['teacher'],nearest='|'.join(ids[j] if j<32 else 'reject' for j in nearest),agree=int(agree),exact_text=int(tr==texts[gold]),distance=dist(texts[gold],tr),alpha=alpha,positive_mass=soft[y].sum(),reject=soft[-1]))
    meta.append(dict(pcm=r['pcm'],source=row['source'],speaker=row['speaker'],ref=gold,k32_hit=int(hit.any()),num_positive=int(hit.sum()),probe=row['probe'],target='answer' if hit.any() else 'reject',weight=weight))
    data.append((s,x,y,alpha,soft,weight))
write('used.csv',meta);write('teacher_check.csv',teachers)
assert len(teachers)==60 and len({r['pcm'] for r in meta})==len(data)
s,x,y,alpha,soft,w=[torch.tensor(np.stack(q),dtype=torch.float32) for q in zip(*data)]
ix=torch.arange(len(data));b=x[ix,s.argmax(1)];k=x.shape[2]
def forward(theta):
    z=s+.25*torch.tanh(x@theta[:k])
    o=b@theta[k:-1]+theta[-1]
    return torch.cat([z,o[:,None]],dim=1)/.20
logs=[]
for arm in ('hard','teacher'):
    theta=torch.zeros(2*k+1)
    theta[-1]=-2.5;theta.requires_grad_()
    opt=torch.optim.Adam([theta],lr=.02)
    a=alpha if arm=='teacher' else torch.zeros_like(alpha)
    for i in range(1,161):
        scores=forward(theta)
        lp=scores.log_softmax(1)
        hard=-torch.logsumexp(lp.masked_fill(~y.bool(),-torch.inf),1)
        teacher=-(lp*soft).sum(1)
        loss=(w*((1-a)*hard+a*teacher)).sum()/w.sum()+.002*theta.square().sum()
        assert loss.isfinite()
        opt.zero_grad();loss.backward();opt.step()
        logs.append(dict(arm=arm,step=i,objective=loss.item(),norm=theta.detach().norm().item()))
    coeff=theta.detach().numpy()
    assert np.isfinite(coeff).all()
    (O/(arm+'.f32')).write_bytes(coeff.astype('<f4').tobytes())
    for j,(u,f,*_) in enumerate(data):
        v,null=rank(u,f,coeff)
        assert np.allclose(np.r_[v,null],forward(theta).detach().numpy()[j]*.2,rtol=1e-5,atol=2e-5)
    print(arm,logs[-1])
write('loss.csv',logs)
audit=dict(rows=len(data),sources=collections.Counter(m['source'] for m in meta),speakers=len({m['speaker'] for m in meta}),positive_speakers=len({m['speaker'] for m in meta if m['ref']}),unique_questions=len({m['ref'] for m in meta if m['ref']}),answers=len({key(m['ref']) for m in meta if m['ref']}),recall=int(y[:,:32].any(1).sum()),teacher=len(teachers),agree=sum(t['agree'] for t in teachers),exact=sum(t['exact_text'] for t in teachers),files={n:digest(O/n) for n in ['DESIGN.md','base43.py','extract.py','rank43.py','train.py','train_manifest.csv','train_k32.jsonl','used.csv','hard.f32','teacher.f32']})
save('freeze.json',audit);print(audit)
