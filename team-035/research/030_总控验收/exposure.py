from audit import *
import json
out=[]
norm=lambda text:re.sub("[^a-z]","",text.lower())
lib={x['编号']:norm(x['英文说法']) for x in read(d.parent/'新版1000句审阅稿.csv')}
for p in sorted((r/'ZCode-A/logs').glob('B_S*.jsonl')):
 samples=[z for line in p.open(encoding='utf8') for z in json.loads(line).get('ordered_samples',[])]
 assert len(samples)==8400
 _,s,t=p.stem.split('_')
 a=read(r/f'ZCode-A/EVAL30_{p.stem}_{s}.csv')
 assert not {x['pcm_sha256'] for x in a}&{z['pcm_sha256'] for z in samples}
 for x in a:
  y=dict(fold=p.stem,id=x['id'],hit=int(x['equiv']),exact=int(x['exact']))
  for k in ['old','new','pair','synth']:
   y[k]=len({z['pcm_sha256'] for z in samples if z['kind']==k and norm(z['text'])==lib[x['id']]})
  y['total']=sum(y[k] for k in ['old','new','pair','synth'])
  out.append(y)
 print(p.stem,{k:len({z['text'] for z in samples if z['kind']==k}) for k in ['old','new','pair','synth']})
dump('exposure.csv',out)
for k in ['old','new','synth','pair','total']:
 for present in (True,False):
  sub=[x for x in out if bool(x[k])==present]
  print(k,present,len(sub),sum(x['hit'] for x in sub),sum(x['exact'] for x in sub))
