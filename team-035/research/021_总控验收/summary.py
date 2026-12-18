from audit import *
from collections import Counter
out=[]
def add(arm,group,rule,rows):
 out.append([arm,group,rule,len(rows),sum(t for t,hit,gate in rows),sum(hit for t,hit,gate in rows),sum(hit*gate for t,hit,gate in rows),sum((1-hit)*gate for t,hit,gate in rows)])
events={(x['arm'],x['pcm']):x for x in read(q/'events.csv')}
for arm in ['p1401','p1402']:
 base=read(d/f'020/Codex/{arm}_400.csv')
 for group in ['dev200','user_orig','user_para','in','oos50']:
  rows=[x for x in base if (x['set']!='oos50' if group=='in' else x['set']==group)]
  for k in ['old','new']:
   add(arm,group,k,[(int(x['exact'] or 0),int(x['equiv']),int(events[arm,x['pcm_sha256']][k]=='confirm')) for x in rows])
 for k in ['base','old','new']:
  add(arm,'public100',k,[(0,0,int(x[k]=='1' if k=='base' else x[k]=='confirm')) for x in read(q/'public.csv') if x['arm']==arm])
 bad={x['id'] for x in read(d/'021/Harness-A/QUARANTINE_LIST.csv')}
 assert len(bad)==4
 weak=[x for x in read(q/'weak.csv') if x['arm']==arm and x['id'] not in bad]
 for s in ['S01','S02']:
  rows={(x['id'],x['kind']):x for x in weak if x['speaker']==s}
  for k in ['original','wide','short40','peak04']:
   def choose(x):
    if k=='short40':return 'wide' if int(x['frames'])<40 else 'original'
    if k=='peak04':return 'wide' if float(x['peak'])<.04 else 'original'
    return k
   b=[rows[i,choose(x)] for (i,t),x in rows.items() if t=='original']
   add(arm,s,k,[(int(x['t']==x['id']),int(x['hit']),int(x['new']=='confirm')) for x in b])
with (q/'summary.csv').open('w',newline='',encoding='utf8') as f:
 w=csv.writer(f);w.writerow(['arm','group','rule','n','exact_if_defined','same_answer','confirm_ok','confirm_wrong']);w.writerows(out)
for x in out:
 if x[2]!='old':print(*x)
