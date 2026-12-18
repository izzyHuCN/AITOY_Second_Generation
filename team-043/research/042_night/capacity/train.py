from capacity_base import *
import copy
def grow(src,h):
    dest=model_x1.CTCNet(h=h)
    dest.conv1.load_state_dict(src.conv1.state_dict())
    dest.conv2.load_state_dict(src.conv2.state_dict())
    with torch.no_grad():
        for suffix in ('','_reverse'):
            for typ in ['weight_ih','weight_hh','bias_ih','bias_hh']:
                key=typ+'_l0'+suffix
                a=getattr(src.gru,key);b=getattr(dest.gru,key)
                for i in range(3):
                    x=a[i*64:(i+1)*64];y=b[i*h:i*h+64]
                    if typ=='weight_hh':
                        y[:,:64].copy_(x);y[:,64:].zero_()
                    else:y.copy_(x)
                    assert b[i*h+64:(i+1)*h].norm()>0
        dest.fc.weight.zero_()
        for j in range(2):dest.fc.weight[:,j*h:j*h+64].copy_(src.fc.weight[:,j*64:(j+1)*64])
        dest.fc.bias.copy_(src.fc.bias)
    return dest
def grads(net):
    h=net.h
    report={}
    for j,suf in enumerate(('','_reverse')):
        report['fc'+suf]=float(net.fc.weight.grad[:,j*h+64:(j+1)*h].norm())
        for g,gate in enumerate(['reset','update','new']):
            hh=getattr(net.gru,'weight_hh_l0'+suf).grad[g*h:(g+1)*h]
            ih=getattr(net.gru,'weight_ih_l0'+suf).grad[g*h:(g+1)*h]
            report['bridge_'+gate+suf]=float(hh[:64,64:].norm())
            report['unit_'+gate+suf]=float(ih[64:].norm())
    return report
def preflight(src,m,rows,arm):
    from evaluate import predict
    fs,ys=zip(*(feature(r) for r in rows))
    lens=list(map(len,fs));tt=torch.tensor(list(map(fe.conv_len,lens)))
    z=torch.nn.utils.rnn.pad_sequence(fs,batch_first=True).transpose(1,2)
    def loss(v):
        return torch.nn.functional.ctc_loss(v.log_softmax(-1).transpose(0,1),torch.tensor(sum(ys,[])),tt,torch.tensor(list(map(len,ys))),reduction='sum')
    checks=[]
    with torch.no_grad():
        a=src(z,lengths=lens);b=m(z,lengths=lens)
        before=float(loss(a));after=float(loss(b))
        assert abs(after-before)<=1e-5*before
        for j,r in enumerate(rows):
            l=tt[j]
            err=float((a[j,:l]-b[j,:l]).abs().max())
            assert err<=1e-4 and torch.equal(a[j,:l].argmax(1),b[j,:l].argmax(1))
            pcm=fe.read_wav(D/r['path'])
            p,k=predict(src,pcm);q,w=predict(m,pcm)
            assert p['cand1']==q['cand1'] and p['new']==q['new'] and p['base']==q['base']
            checks.append(dict(pcm=r['pcm'],frames=int(l),logit_max=err,greedy_equal=True,top_src=p['cand1'],top_wide=q['cand1'],same32=np.array_equal(k,w).item() if isinstance(np.array_equal(k,w),np.bool_) else bool(np.array_equal(k,w)),pc=p['new'],base=p['base']))
    probe=copy.deepcopy(m)
    opt=torch.optim.AdamW(probe.parameters(),lr=1e-5)
    tests=[]
    for step in (1,2):
        opt.zero_grad(set_to_none=True)
        loss(probe(z,lengths=lens)).backward()
        g=grads(probe)
        assert all(np.isfinite(x) and (x==0 if step==1 and k.startswith('unit') else x>0) for k,x in g.items()),g
        tests.append(g)
        torch.nn.utils.clip_grad_norm_(probe.parameters(),5.,error_if_nonfinite=True)
        opt.step()
    write(arm+'_init.csv',checks)
    save(arm+'_init.json',dict(source=psha,design=digest(O/'DESIGN.md'),loss_source=before,loss_wide=after,gradients=tests,initial_state=state(m),params=m.config()['params']))
    print('PASS',arm,before,after,max(x['logit_max'] for x in checks),flush=True)
h=int(sys.argv[1]);assert h in (80,96)
arm='H'+str(h)
assert digest(H/'A.csv')=='f35ddaef2446660bb5585a1b15ef06eb8d990d4a8acd3e25f9e841ceff9b9d05'
rows=read(H/'A.csv')
assert len(rows)==len({r['pcm'] for r in rows})==4000 and not {r['pcm'] for r in rows}&set.union(*exclusion()[0].values())
assert digest(X/'X.jsonl')=='4d19a52f08d033df55c09751d9a5c32ee95bbcf646caf63d711e5529f5229c83'
ref=list(map(json.loads,(X/'X.jsonl').read_bytes().splitlines()))
torch.manual_seed(1401)
src=start();m=grow(src,h)
preflight(src,m,rows[:10],arm)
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
        rec['gradients']=grads(m)
        print(json.dumps(rec,allow_nan=False),file=log,flush=True)
        if i%50==0:print(arm,i,round(time.monotonic()-t,1))
        if i in (100,400):
            name=arm+'_'+str(i)
            torch.save(dict(model=m.state_dict(),weight_sha256=state(m),steps=i,parent=psha,cfg=m.config(),vocab=fe.VOCAB),O/(name+'.pt'))
            (O/(name+'.bin')).write_bytes(blob(m))
