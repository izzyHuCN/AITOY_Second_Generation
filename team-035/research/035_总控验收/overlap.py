from audit35 import *
pub=d/'032_总控验收/public33'
ids={x['pcm']:x['id'] for x in read(r/'ZCode-B/results/REPLAY_035_ROWS.csv') if x['group']=='public100'}
assert len(ids)==100
train={x['pcm_sha256']:x['sample_id'] for x in read(pub/'train.csv')}
pool={x['pcm_sha256']:x['sample_id'] for x in read(pub/'manifest.csv')}
sets={k:'train' if k in train else 'val' if k in pool else 'outside' for k in ids}
print(collections.Counter(sets.values()))
used=set()
for n,step in [(33,500),(33,2000),(33,5000),(34,10000),(34,20000),(35,30000),(35,40000)]:
 logs=d/f'0{n}/ZCode-B/results/cloud/run/f{step}.jsonl'
 for l in logs.open(encoding='utf8'):used.update(json.loads(l).get('sample_ids',[]))
 print(step,len(used),len([k for k in ids if train.get(k) in used]))
extra={x['pcm_sha256'] for l in (r/'ZCode-A/logs/F20P_S01_1401.jsonl').open(encoding='utf8') for x in json.loads(l).get('public_samples',[])}
dump('overlap.csv',[dict(id=ids[k],pcm=k,source=sets[k],seen_by_f40=int(train.get(k) in used),extra_replay=int(k in extra)) for k in ids])
for f in [r/'ZCode-B/results/REPLAY_035_ROWS.csv',r/'ZCode-A/EVAL35_ROWS.csv',r/'ZCode-A/PUBREPLAY_035_ROWS.csv',q/'blend.csv']:
 b=read(f)
 for model in sorted(set(x.get('model','mix') for x in b)):
  rows=[x for x in b if x.get('model','mix')==model and x['group']=='public100' and x.get('step','400') not in ('50','100','200')]
  print(model,collections.Counter(sets[x['pcm']] for x in rows if (x.get('new') or x.get('act') or x.get('action'))=='confirm'))
