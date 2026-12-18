"""Frozen scoring. Only gold() and summarize() access the labels."""
from pathlib import Path
import math,struct,json,csv,collections
import numpy as np
O=Path(__file__).resolve().parent
D=O.parents[1]
M=D/'040/matcher'
def load(f):
    with f.open(encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h))
def write(name,a):
    with (O/name).open('w',encoding='utf-8-sig',newline='') as h:
        w=csv.DictWriter(h,fieldnames=list(a[0]));w.writeheader();w.writerows(a)
q={x['id']:x for x in json.loads((D/'040/board/map.json').read_bytes())['questions']}
g={i:r['intent'] for i,r in q.items()}
assert len(g)==1000 and len(set(g.values()))==61
size=collections.Counter(g.values())
with (D/'013/ZCode-B/inputs/labels.bin').open('rb') as f:
    assert f.read(8)==b'CLB1'+struct.pack('<I',1000)
    length={}
    for i in range(1,1001):
        n=int.from_bytes(f.read(4),'little')
        assert len(f.read(4*n))==4*n and 0<n<=64
        length['V%04d'%i]=n
def group(ids,values,adjust=False):
    a=collections.defaultdict(float)
    b=max(values)
    for j in np.argsort(-values):
        key=g[ids[j]]
        a[key]+=math.exp(values[j]-b)
    return max(a,key=lambda k:a[k]/(size[k] if adjust else 1))
def decision(r,lp):
    ids=r['ids']; raw=np.array(r['scores'])
    L=np.array([length[i] for i in ids])
    v=raw/L
    seq=np.argsort(-v)
    i,j=seq[:2];u=ids[i];a=g[u]
    z=next((k for k in seq if g[ids[k]]!=a),None)
    gap=float(v[i]-v[z]) if z is not None else 0.
    margin=float(v[i]-v[j]);spf=float(raw[i]/len(lp))
    assert abs(margin-r['margin'])<1e-5 and abs(spf-r['spf'])<1e-5
    base=margin>=.5 and spf>=-1.1
    same=(a==g[ids[j]])
    lower=(lp.max(1).astype(float).sum()-raw[i])/L[i]
    assert lower<r['regret']+.001
    alt=ids[np.argmax(raw/np.sqrt(L))]
    pair=not base and len(ids)==32 and same and gap>=.5 and spf>=-1.1
    guarded=pair and spf>=-.9 and lower<=1.5
    dual=guarded and a==g[alt]
    ready=dual and not q[u]['context'] and not a.startswith('EM-')
    state='offer' if base or ready else ('topic' if dual and q[u]['context'] else 'neutral' if dual else 'retry')
    out=dict(winner=u,orig=a,same=int(same),pair_gap=gap,margin=margin,spf=spf,bound=lower,other=alt,state=state,
        base=int(base),pair=int(base or pair),guarded=int(base or guarded),dual=int(base or dual),safe=int(base or ready),
        grouped=group(ids,v/.2),raw_total=group(ids,raw),length_temp=group(ids,v*L[i]),balanced=group(ids,v*L[i],True))
    return out
def gold():
    labels={x['编号']:x['意图'] for x in load(D.parent/'新版1000句审阅稿.csv')}
    assert g==labels
    user={r['pcm_sha256']:r['intent'] for r in map(json.loads,(D/'034/Harness-A/items214_REF.jsonl').read_bytes().splitlines())}
    rows=[]
    for arm in ['parent','A400']:
        a={r['pcm']:r for r in load(D/f'039/specialist/{arm}.csv')}
        v={r['pcm']:r for r in load(M/(arm+'_variant.csv'))}
        native={r['pcm']:r for r in load(M/'native.csv') if r['model']==arm}
        logp=np.load(M/(arm+'.npy'),mmap_mode='r')
        n=0
        for r in map(json.loads,(M/(arm+'.jsonl')).read_bytes().splitlines()):
            pcm=r['pcm'];f=r['frames']
            x=decision(r,logp[n:n+f]);n+=f
            t=a.pop(pcm)
            actual=g[t['id']] if t['group'].startswith('S') else user.get(pcm)
            assert x['winner']==t['cand1'] and int(t['equiv'])==(x['orig']==actual)
            assert x['base']==int(native[pcm]['base'])
            if f<=801:assert g[v[pcm]['grouped']]==x['grouped']
            x.update(model=arm,pcm=pcm,split=t['group'],gold=actual,hit=int(x['orig']==actual),prior=int(native[pcm]['route']=='1'),prior_pc=int(t['new']=='confirm'))
            rows.append(x)
        assert not a and n==len(logp)
    return rows
def summarize(rows):
    table=[];rank=[]
    for arm in ['parent','A400']:
        data=[r for r in rows if r['model']==arm]
        for key in ['four','S01','S02','S03','S04','user_orig','user_para','oos50','public100','dev146']:
            s=[r for r in data if (r['split'].startswith('S') if key=='four' else r['split']==key)]
            t=dict(model=arm,split=key,n=len(s))
            for method in ['base','prior','prior_pc','pair','guarded','dual','safe']:
                for ok in [1,0]:
                    t[method+str(ok)]=sum(r[method] and r['hit']==ok for r in s)
            t['blocked_correct']=sum(r['hit'] and not r['base'] for r in s)
            t['same_blocked']=sum(r['hit'] and not r['base'] and r['same'] for r in s)
            t['topic']=sum(r['state']=='topic' for r in s)
            t['neutral']=sum(r['state']=='neutral' for r in s)
            table.append(t)
            if key in ['four','user_orig','user_para']:
                for m in ['orig','grouped','raw_total','length_temp','balanced']:
                    rank.append(dict(model=arm,split=key,method=m,n=len(s),correct=sum(r[m]==r['gold'] for r in s),
                        gain=sum(not r['hit'] and r[m]==r['gold'] for r in s),loss=sum(r['hit'] and r[m]!=r['gold'] for r in s)))
    write('gates.csv',table);write('ranking.csv',rank);write('rows.csv',rows)
if __name__=='__main__':summarize(gold())
