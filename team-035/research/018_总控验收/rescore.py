import csv,collections,math,re
from pathlib import Path as P
q=P(__file__).resolve().parent
D=q.parent
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
v={x['编号']:x for x in read(D.parent/'新版1000句审阅稿.csv')}
norm=lambda x:re.sub(r"[^a-z' ]+",' ',x.lower().replace('’',"'")).strip()
length={k:len(' '.join(norm(x['英文说法']).split())) for k,x in v.items()}
orig={x['item']:x['expected'] for x in read(D/'018_录音预审/first.csv') if x['kind']=='first'}
def eq(k,x):
 return v[k]['意图']==x['ref_intent'] and v[k]['英文回答'].strip()==x['ref_answer'].strip()
with (q/'metrics.csv').open('w',newline='',encoding='utf-8-sig') as f,(q/'fix.csv').open('w',newline='',encoding='utf-8-sig') as g:
 w=csv.writer(f);fix=csv.writer(g)
 w.writerow('arm,set,n,strict,equiv,top3,top10,gate_right,gate_wrong,lp075,lp05,raw,agree_right,agree_wrong'.split(','))
 fix.writerow(['arm','item','expected','top','exact'])
 for m in ['k1401','p1401','k1402','p1402']:
  a=read(D/f'018/ZCode-A/EVAL18_final2_{m}.csv')
  assert len(a)==len(set(r['pcm_sha256'] for r in a))==552
  for key in dict.fromkeys(x['set'] for x in a):
   b=[x for x in a if x['set']==key]
   c=collections.Counter()
   for x in b:
    ref=orig[x['id']] if key.startswith('user') else x['ref_v']
    top=x['top1_tid']
    t=[(x[f'cand{i}'],float(x[f'cand{i}_score'])) for i in range(1,11) if x[f'cand{i}'] and math.isfinite(float(x[f'cand{i}_score']))]
    if key.startswith('user'):fix.writerow([m,x['id'],ref,top,int(top==ref) if ref else 'NA'])
    ok=eq(top,x)
    assert int(ok)==int(x['equiv'])
    c['strict']+=int(top==ref);c['ok']+=ok;c['top3']+=int(x['top3']);c['top10']+=any(eq(k,x) for k,s in t)
    for p in [.75,.5,0]:
     cand=max(t,key=lambda y:y[1]*length[y[0]]**(1-p))[0] if t else top
     c[p]+=eq(cand,x)
     if p==.5:agree=v[cand]['意图']==v[top]['意图']
    if x['decision']=='accept' and float(x['margin'])>=.5:
     c['hit' if ok else 'wrong']+=1
     if agree:c['ahit' if ok else 'awrong']+=1
   w.writerow([m,key,len(b),c['strict'] if key not in ['oos50','user64_para'] else 'NA']+[c[k] for k in ['ok','top3','top10','hit','wrong',.75,.5,0,'ahit','awrong']])
