"""Offline research only. Input is the recognizer output, without ground truth."""
import re,math
def decide(first,second,margin,spf,regret):
 if not all(math.isfinite(t) for t in (margin,spf,regret)) or spf<-.90:return 'retry'
 same=first['意图']==second['意图'] and first['英文回答'].strip()==second['英文回答'].strip()
 if not ((margin>=.40 and regret<=1.8) or (same and margin>=.20 and regret<=1.5)):return 'retry'
 if first['意图'].startswith('EM-') and re.match(r"^i(?:['’]m| am| feel| was| get)\b",first['英文说法'].strip(),re.I):
  return 'neutral_check'
 return 'confirm'
if __name__=='__main__':
 from policy import *
 events=[];metrics=[]
 for name,a in data():
  for x in a:
   x['action']=decide(v[x['top1_tid']],v[x['cand2']],float(x['margin']),float(x['spf']),x['regret'])
   events.append(dict(arm=name,pcm=x['pcm_sha256'],action=x['action'],candidate=x['top1_tid'] if x['action']=='confirm' else ''))
  for subset in ['all',*sorted({x['set'] for x in a})]:
   b=[x for x in a if subset=='all' or x['set']==subset]
   for tag,fn in [('base',lambda x:x['base_gate']),('shadow',lambda x:x['action']=='confirm')]:
    right,wrong,out=evaluate(b,fn)
    m=dict(arm=name,subset=subset,n=len(b),policy=tag,correct=right,wrong=wrong,oos=out,neutral=sum(x['action']=='neutral_check' for x in b) if tag=='shadow' else 0,
     gained=sum(fn(x) and not x['base_gate'] and int(x['equiv']) for x in b),lost=sum(not fn(x) and x['base_gate'] and int(x['equiv']) for x in b))
    metrics.append(m)
    if subset in ['all','dev200','user_orig','user_para'] and tag=='shadow' and ('400' in name or subset=='all'):print(*m.values())
 from csv import DictWriter
 for file,rows in [('metrics',metrics),('events',events)]:
  with (q/(file+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
   w=DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
