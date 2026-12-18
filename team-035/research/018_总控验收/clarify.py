"""Offline proposal only. Candidate generation sees scores and frozen library only."""
import csv,math,collections,re
from pathlib import Path
q=Path(__file__).resolve().parent
d=q.parent
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
v={r['编号']:r for r in read(d.parent/'新版1000句审阅稿.csv')}
def intent(k):return v[k]['意图']
def textlen(k):
 return len(' '.join(re.sub("[^a-z' ]+",' ',v[k]['英文说法'].lower().replace('’',"'")).split()))
def propose(cands):
 a=cands[0][0]
 b=max(cands,key=lambda z:z[1]*math.sqrt(textlen(z[0])))[0]
 return a,b if intent(b)!=intent(a) else ''
with (q/'alternates.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['model','set','id','pcm','primary','alternate','primary_correct','alternate_correct','already_top3','would_gate'])
 for model in ['k1401','p1401','k1402','p1402']:
  counts=collections.defaultdict(collections.Counter)
  for r in read(d/f'018/ZCode-A/EVAL18_final2_{model}.csv'):
   cand=[(r[f'cand{i}'],float(r[f'cand{i}_score'])) for i in range(1,11) if r[f'cand{i}'] and math.isfinite(float(r[f'cand{i}_score']))]
   a,b=propose(cand)
   if not b:continue
   ok=lambda k:int(intent(k)==r['ref_intent'] and v[k]['英文回答'].strip()==r['ref_answer'].strip())
   gated=int(r['decision']=='accept' and float(r['margin'])>=.5)
   w.writerow([model,r['set'],r['id'],r['pcm_sha256'],a,b,ok(a),ok(b),r['top3'],gated])
   c=counts[r['set']];c['asked']+=1;c['first']+=ok(a);c['second']+=ok(b);c['neither']+=1-ok(a)-ok(b);c['extra3']+=ok(b)*(1-int(r['top3']))
  if model.startswith('p'):
   for k,c in counts.items():print(model,k,*[c[x] for x in ['asked','first','second','neither','extra3']])
