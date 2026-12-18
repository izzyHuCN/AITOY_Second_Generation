from pathlib import Path as P
import csv,collections,json
q=P(__file__).resolve().parent
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
a=read(q/'audit.csv')
assert len(a)==952
sets=dict(dev40='diag40',dev98='hist98',first011='f011')
for m in ['k1401','p1401','k1402','p1402']:
 r=[x for x in a if x['model']==m]
 b={(x['set'],x['id']):x for x in read(q.parent/f'017/ZCode-A/EVAL7_{m}_s200.csv')}
 assert all(x['top']==b[sets[x['set']],x['id']]['top1_tid'] for x in r)
 print(m, [sum(int(x[k]) for x in r) for k in ['exact','equiv','top3']], [sum(int(x['equiv']) for x in r if x['set']==s) for s in sets])
 print('gate',collections.Counter((x['set']=='oos50',x['equiv']) for x in read(q.parent/f'017/ZCode-A/EVAL7_{m}_s200.csv') if x['set'] in [*sets.values(),'oos50'] and x['decision']=='accept' and float(x['margin'])>=.5))
for k in ['1401','1402']:
 x,y=({(z['set'],z['id']):int(z['equiv']) for z in a if z['model']==arm+k} for arm in 'kp')
 print(k,collections.Counter(y[i]-x[i] for i in x))

