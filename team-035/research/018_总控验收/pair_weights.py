"""Freeze paired-group frame weights from training inputs only. No test labels."""
from pathlib import Path
import csv,json,hashlib
q=Path(__file__).resolve().parent
a=q.parent/'018/ZCode-A'
def steps(arm):
 return [r for r in map(json.loads,(a/'logs'/f'final2_{arm}.jsonl').open(encoding='utf8')) if r['event']=='step']
with (q/'weights.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['seed','step','synth_frames','real_frames','k_weight','p_weight','k_pcm','p_pcm'])
 for seed in ['1401','1402']:
  k,p=steps('k'+seed),steps('p'+seed)
  assert len(k)==len(p)==200
  for i,(x,y) in enumerate(zip(k,p),1):
   assert x['step']==y['step']==i
   pair=lambda r:[t for t in r['ordered_samples'] if t['kind']=='pair']
   assert [t['id'].split('__')[0] for t in pair(x)]==[t['id'] for t in pair(y)]
   n=x['frames_by_source']['pair'];m=y['frames_by_source']['pair']
   h=lambda r:'|'.join(t['pcm_sha256'] for t in pair(r))
   assert n>0 and m>0
   w.writerow([seed,i,n,m,min(n,m)/n,min(n,m)/m,h(x),h(y)])
print(hashlib.sha256((q/'weights.csv').read_bytes()).hexdigest())
