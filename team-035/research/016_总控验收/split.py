from pathlib import Path as P
import json,csv,collections,os
out=P(__file__).resolve().parent
os.chdir(out.parent)
v={r['target_id']:r['text_split'] for r in csv.DictReader(open('012-output/ZCode-C/texts.csv',encoding='utf-8-sig'))}
rows=list(map(json.loads,open('013/ZCode-C/admission/LOCAL_ONLY.jsonl',encoding='utf-8-sig')))
print(collections.Counter(v.get(r['V'],'other') for r in rows))
t=[r for r in rows if v.get(r['V'])=='train']
print(len(set(x['V'] for x in t)),len(set(x['speaker'] for x in t)))
with (out/'local_train.jsonl').open('w',encoding='utf8') as f:
 for x in t:print(json.dumps(x,ensure_ascii=False),file=f)
for k in [1401,1402]:
 a=list(map(json.loads,open(f'016/ZCode-A/logs/m{k}.jsonl',encoding='utf8')))
 steps=[x for x in a if x['event']=='step']
 s=[y for x in steps for y in x['ordered_samples']]
 print(k,len(steps),collections.Counter(y['kind'] for y in s),collections.Counter(collections.Counter(y['id'] for y in s if y['kind']=='pair_new').values()),collections.Counter(v.get(y['id']) for y in s if y['kind']=='synth'))
 print(collections.Counter(v.get(y['id']) for y in s if y['kind']=='old'))
