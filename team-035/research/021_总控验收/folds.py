from audit import *
from collections import Counter
people=['S01','S02','S03','S04']
pool=read(d/'018_录音预审/train_candidate.csv')+read(d/'018_录音预审/dev.csv')
idx={x['pcm_sha256']:x for x in pool}
assert len(pool)==len(idx)==len({x['id'] for x in pool})==800
assert Counter(x['speaker'] for x in pool)==Counter({s:200 for s in people})
for seed in [1401,1402]:
 def steps(file):
  rows=[x['ordered_samples'] for x in map(json.loads,(d/f'020/Codex/cached/{file}{seed}.jsonl').open(encoding='utf8')) if x.get('event')=='step']
  assert len(rows)==400 and all(len(x)==21 for x in rows)
  return rows
 Psteps,Ksteps=steps('redo/p'),steps('logs/k')
 assert not any(x['pcm_sha256'] in idx for row in Ksteps for x in row)
 for speaker in people:
  counts=Counter();seen=set()
  with (q/f'{speaker}_{seed}.csv').open('w',newline='',encoding='utf8') as f:
   w=csv.writer(f);w.writerow(['step','slot_0based','V','use','pcm_sha256'])
   for step,(pr,kr) in enumerate(zip(Psteps,Ksteps),1):
    for pos,(p,k) in enumerate(zip(pr,kr)):
     if p['kind']!='pair':
      assert p['pcm_sha256']==k['pcm_sha256'] and p['pcm_sha256'] not in idx
      continue
     rec=idx[p['pcm_sha256']]
     assert rec['id']==p['id']==k['id'].split('__')[0] and rec['speaker']!='S04'
     use='K' if rec['speaker']==speaker else 'P'
     pcm=(p if use=='P' else k)['pcm_sha256']
     assert pcm not in idx or idx[pcm]['speaker']!=speaker
     w.writerow([step,pos,p['id'],use,pcm]);counts[use]+=1
     if use=='P':seen.add(pcm)
  assert sum(counts.values())==800
  print(seed,speaker,counts,len(seen))
