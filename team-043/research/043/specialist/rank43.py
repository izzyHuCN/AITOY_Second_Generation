"""仅接受按粗排顺序给出的声学候选、长度和小模型贪心串。"""
import numpy as np
def distance(a,b):
    # Myers bit vector, candidate string a. Thousand-sentence maximum length <=64.
    if not a:return len(b)
    mask={}
    for j,c in enumerate(a):mask[c]=mask.get(c,0)|(1<<j)
    pv=-1;mv=0;high=1<<(len(a)-1);cost=len(a)
    for c in b:
        eq=mask.get(c,0)
        x=eq|mv
        d=(((eq&pv)+pv)^pv)|eq
        hp=mv|~(d|pv);hn=pv&d
        cost+=bool(hp&high)-bool(hn&high)
        hp=(hp<<1)|1;hn<<=1
        pv=hn|~(x|hp);mv=hp&x
    return cost
def dist(a,b):return distance(a,b)/max(len(a),len(b),1)
def features(labels,raw,n,greedy,peak):
    assert len(labels)==len(raw)==32
    gl=greedy[:64]
    raw=np.asarray(raw,dtype=np.float64)
    length=np.array(list(map(len,labels)))
    s=raw/length
    rel=(peak-raw)/length
    err=np.array([dist(q,gl) for q in labels])
    x=np.column_stack([s+2,raw/n+1,rel-1,length/24-1,length/n*4-1,
        abs(length-len(gl))/np.maximum(length,len(gl)),err,err**2,
        np.arange(32)/31,np.array([abs(q.count(' ')-gl.count(' ')) for q in labels])/5,
        np.full(32,peak/n),np.full(32,n/100-1)])
    return s,np.clip(x,-4,4).astype(np.float32)
def rank(s,x,theta):
    width=x.shape[1]
    out=s+.25*np.tanh(x@theta[:width])
    null=float(x[s.argmax()]@theta[width:-1]+theta[-1])
    return out,null
