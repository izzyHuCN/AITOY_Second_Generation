"""Exploratory after live test. No changes to old gates or live image."""
from compare_gate import *
import sys
sys.path.insert(0,str(D/'042/board'))
import compare,screen
base=O.parent/'live/runs/local-example'
events=list(map(json.loads,(base/'events.jsonl').read_bytes().splitlines()))
lines=[e['value'] for e in events if e['event']=='rx']
tr=compare.traces(lines)
res=[]
for line in lines:
    if not line.startswith('[ES043] REC RESULT'):continue
    r=screen.parse(line)
    idx=int(r['idx'])
    z=tr[idx]
    ids=[screen.book['questions'][int(r['refined_g'+str(i)])]['id'] for i in (1,2,3)]
    groups=[g[i] for i in ids]
    act=[i for i,v in enumerate(z['rows']) if v[9]]
    assert act and act[0]>=5 and act[-1]<295
    assert int(r['trim_b'])==(act[-1]+6)*320
    a=dict(turn=idx,labels='|'.join(ids),intents='|'.join(groups),first_ms=act[0]*20,last_ms=(act[-1]+1)*20,
           longest_pause_ms=max(y-x-1 for x,y in zip(act,act[1:]))*20,margin=float(r['margin']),spf=float(r['spf']),
           fixed_silence_after_last_ms=6000-(act[-1]+1)*20)
    for wait in [800,1100]:
        end=min([x+1+wait//20 for x,y in zip(act,act[1:]+[300]) if (y-x-1)*20>=wait]+[300])
        a['stop_'+str(wait)]=20*end
        a['cut_'+str(wait)]=int(end<=act[-1])
        a['saved_'+str(wait)]=6000-end*20
    res.append(a)
write('live_trace.csv',res)
reference={(r['model'],r['pcm']):r for r in load(O/'rows.csv')}
table=[]
for arm in ['parent','A400']:
    arr=[]
    for x in load(D/f'039/specialist/{arm}.csv'):
        s=reference[arm,x['pcm']]
        if s['safe']=='1' or int(x['frames'])>801:continue
        k=x['cand1']
        if q[k]['context'] or g[k].startswith('EM-'):continue
        if not (g[k]==g[x['cand2']]==g[x['cand3']] and float(s['margin'])>=.2 and float(s['spf'])>=-.90):continue
        arr.append(dict(split=x['group'],ok=int(s['hit']),support=float(s['bound'])<=1.5,consensus=g[s['other']]==g[k]))
    for mode in ['three','three_bound','three_consensus','both']:
        for key in ['four','user_orig','user_para','oos50','public100','dev146']:
            ls=[x for x in arr if (x['split'].startswith('S') if key=='four' else x['split']==key)]
            if mode in ('three_bound','both'):ls=[x for x in ls if x['support']]
            if mode in ('three_consensus','both'):ls=[x for x in ls if x['consensus']]
            n=sum(x['ok'] for x in ls)
            table.append(dict(model=arm,mode=mode,split=key,new_good=n,new_bad=len(ls)-n))
write('additional.csv',table)
