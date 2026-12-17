from pathlib import Path as P
import json,hashlib,collections,os,csv
q=P(__file__).resolve().parent
os.chdir(q.parent)
b={x['sha256'] for x in map(json.loads,open('013/ZCode-C/admission/BLOCKED.jsonl',encoding='utf8'))}
e={x['sha'] for x in csv.DictReader(open('015_总控验收/exclusions.csv')) if x['reason']=='pending'}
cache={}
with (q/'conflict.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['model','id','sha','pending'])
 for k in [1401,1402]:
  c=collections.Counter()
  for x in map(json.loads,open(f'016/ZCode-A/logs/m{k}.jsonl',encoding='utf8')):
   for r in x.get('ordered_samples',[]):
    if r['kind']!='synth':continue
    p=r['path']
    if p not in cache:cache[p]=hashlib.sha256(P(p).read_bytes()).hexdigest()
    h=cache[p]
    if h in b:c[h]+=1;w.writerow([k,r['id'],h,h in e])
  print(k,len(c),sum(c.values()),len(set(c)-e))
