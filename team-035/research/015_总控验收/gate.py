import csv,collections,os
from pathlib import Path as P
os.chdir(P(__file__).resolve().parents[1])
read=lambda p:list(csv.DictReader(open(p,encoding='utf-8-sig')))
a={x['wav_sha256']:x['category'] for x in read('013/Harness-A/data/iso158_reverify.csv')}
with open('015_总控验收/exclusions.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['sha','reason'])
 for r in read('015_总控验收/gpu.csv'):
  if r['list']!='proven':w.writerow([r['sha'],a.get(r['sha'],r['list'])])
with open('015_总控验收/gate.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['model','margin_floor','selected','nominated','correct','wrong','oos'])
 for m in ['t1401_v5','t1402_v5','c1401_v5','c1402_v5','x1']:
  ev=read('015/ZCode-A/trainpkg_v5/EVAL5_'+m+'.csv')
  for t in [0,.2,.3,.4,.5,.6,.8,1]:
   z=[r for r in ev if r['decision']=='accept' and float(r['margin'])>=t and r['set']!='train160']
   i=[x for x in z if x['set']!='oos50']
   c=sum(int(x['equiv']) for x in i)
   w.writerow([m,t,238,len(i),c,len(i)-c,len(z)-len(i)])
