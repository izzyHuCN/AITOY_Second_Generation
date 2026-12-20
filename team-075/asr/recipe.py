"""Training loss and feature augmentation. Importable without the private project runtime."""
import random, collections, torch
from torch.nn import functional as F
VOC="# 'abcdefghijklmnopqrstuvwxyz"
WORDS=set("happy mad sad worried angry afraid scared glad not don't didn't won't can't isn't christmas halloween sky blue wind water cloud rain stars moon sun snow why what how".split())
AFFECT=set("happy mad sad worried angry afraid scared glad christmas halloween sky blue wind rain".split())
def text(c):return ''.join(VOC[i] for i in c)
def plan(records,seed,nsteps,bs):
    pool=collections.defaultdict(list)
    for q in records:pool[q[1]].append(q)
    assert len(pool)==2405 and len(records)==3005
    def priority(q):
        w=set(text(q[3]).split())
        return 2 if w&AFFECT else 1 if w&WORDS else 0
    rnd=random.Random(75100+seed);batches=[]
    while len(batches)<nsteps:
        count=min((nsteps-len(batches))*bs,(len(pool)//bs)*bs)
        opts=[max(r,key=lambda q:(priority(q),rnd.random())) for r in pool.values()]
        rnd.shuffle(opts);opts.sort(key=priority,reverse=True)
        take=opts[:count];assert len({q[1] for q in take})==count
        rnd.shuffle(take);take.sort(key=lambda z:len(z[2])//32)
        b=[take[j:j+bs]for j in range(0,count,bs)]
        rnd.shuffle(b);batches.extend(b)
    return batches
def perturb(x,seed):
    rnd=random.Random(seed)
    if rnd.random()<.25:return x
    # Normalized log-mel perturbation, no waveform/speaker or label input.
    bias=rnd.uniform(-.45,.18);slope=rnd.uniform(-.28,.28)
    z=x+bias+torch.linspace(-slope,slope,40)[None]
    floor=torch.quantile(x,.08,dim=0)+rnd.uniform(-.5,.24)
    z=torch.logaddexp(z*3.5,floor[None]*3.5)/3.5
    return z+.035*torch.randn(z.shape,generator=torch.Generator().manual_seed(seed))
def objective(m,t,b,device,aug):
    xx=[q[2].float()for q in b]
    def pad(x):return torch.nn.utils.rnn.pad_sequence(x,batch_first=True).transpose(1,2).to(device)
    lens=torch.tensor([(len(x)+1)//2 for x in xx])
    clean=pad(xx);x=clean if not aug else pad([perturb(s,aug+j)for j,s in enumerate(xx)])
    with torch.no_grad():ref=t(clean,lens)
    y=m(x,lens)
    mask=torch.arange(int(lens.max()),device=device)[None,:]<lens.to(device)[:,None]
    loss=0;terms=[]
    for i,(u,v)in enumerate(zip(y,ref)):
        labels=[z[3+i]for z in b];l=torch.tensor(list(map(len,labels)))
        lp=u.log_softmax(-1)
        ctc=F.ctc_loss(lp.transpose(0,1).contiguous(),torch.tensor(sum(labels,[]),device=device),lens,l,reduction='none')
        ctc=(ctc/l.to(device)).mean()
        q=v.softmax(-1);weight=(.15+1.-q[:,:,0]+q[:,:,1])*mask
        dist=4.*(F.kl_div((u/2).log_softmax(-1),(v/2).softmax(-1),reduction='none').sum(-1)*weight).sum()/weight.sum()
        loss+=ctc*(.25 if i==0 else .33)+.12*dist
        terms.extend([ctc.item(),dist.item()])
    return loss,terms
