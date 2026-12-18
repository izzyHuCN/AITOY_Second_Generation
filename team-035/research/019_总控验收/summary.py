import collections,csv,math
from pathlib import Path as P
q=P(__file__).resolve().parent
read=lambda s:list(csv.DictReader((q/(s+'.csv')).open(encoding='utf-8-sig')))
with (q/'summary.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow('arm,set,n,exact,top1,top3,top10,gate_right,gate_wrong,accept,gained_vs_k,lost_vs_k'.split(','))
 v={x['编号']:(x['意图'],x['英文回答']) for x in csv.DictReader((q.parent.parent/'新版1000句审阅稿.csv').open(encoding='utf-8-sig'))}
 for seed in ['1401','1402']:
  c={'p':{},'k':{}}
  for name in ['w19b_k'+seed,'final2_p'+seed,'w19_p'+seed]:
   a=read(name)
   if 'w19b' in name:baseline={r['pcm_sha256']:r['equiv'] for r in a}
   for g in ['dev200','user_orig','user_para','hist98','diag40','f011','oos50','all_in']:
    t=[x for x in a if x['set']==g or (g=='all_in' and x['set']!='oos50')]
    gate=[x for x in t if x['decision']=='accept' and float(x['margin'])>=.5]
    ok=lambda t:sum(int(x['equiv']) for x in t)
    wins=sum(r['equiv']>baseline[r['pcm_sha256']] for r in t)
    lost=sum(r['equiv']<baseline[r['pcm_sha256']] for r in t)
    ten=sum(any(v.get(r[f'cand{i}'])==(r['ref_intent'],r['ref_answer']) for i in range(1,11)) for r in t)
    vals=[name,g,len(t),sum(int(r['exact']) for r in t) if all(r['exact'] in ['0','1'] for r in t) else 'NA',ok(t),sum(int(r['top3']) for r in t),ten,ok(gate),len(gate)-ok(gate),sum(x['decision']=='accept' for x in t),wins,lost]
    w.writerow(vals)
    if g in ['dev200','all_in','oos50']:print(*vals)
