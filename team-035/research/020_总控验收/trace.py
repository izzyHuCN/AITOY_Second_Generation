from gate import *
rows=read(d/'018_录音预审/train_candidate.csv')
idx={x['id']:x for x in rows}
assert len(idx)==len(rows)
seen={}
for arm in ['p1401','p1402']:
 for stage,log in [('019',d/f'019/ZCode-A/logs/w19_{arm}.jsonl'),('020',c/f'cached/redo/{arm}.jsonl')]:
  samples=[z for l in log.open(encoding='utf8') for z in json.loads(l).get('ordered_samples',[])]
  seen[stage+arm]={z['pcm_sha256'] for z in samples}
  assert len(samples)>0
out=[]
for x in read(r/'extra.csv')+read(q/'frame12.csv'):
 u=idx[x['id']];k=u['pcm_sha256']
 assert x['speaker']==u['speaker'] and x.get('sha256',u['sha256'])==u['sha256']
 if 'arm' in x:assert int(x['seen'])==int(k in seen['019'+x['arm']])
 if 'arm' in x and u['id'] in [t['id'] for t in out]:continue
 out.append(dict(id=u['id'],speaker=u['speaker'],kind='extra' if 'arm' in x else 'listen',pcm=k,matching_pcm=sum(z['pcm_sha256']==k for z in rows),**{a:int(k in z) for a,z in seen.items()}))
with (q/'trace.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=out[0]);w.writeheader();w.writerows(out)
print(collections.Counter((x['kind'],x['matching_pcm'],*(x[k] for k in seen)) for x in out))
print([x['id'] for x in out if x['kind']=='listen' and any(x[k] for k in seen)])
