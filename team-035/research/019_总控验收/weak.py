from pathlib import Path as P
import csv,collections
q=P(__file__).resolve().parent
folder=q.parent/'018/ZCode-B/weak/results'
def protect(r,untrim):
 peak,noise=float(r['peak']),float(r['noise'])
 return peak<.06 and noise<.005 and (float(r['trimmed_s'])<.5*float(untrim['trimmed_s']) or peak<=.02)
with (q/'weak_probe.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['dataset','id','speaker','trigger','base','fixed_low_branch','proposed'])
 for p in folder.glob('*.csv'):
  data=list(csv.DictReader(p.open(encoding='utf-8-sig')))
  for group in sorted(set(x.get('set','weak115') for x in data)):
   arms=[[x for x in data if x.get('set','weak115')==group and x['arm']==arm] for arm in ['fixed02','notrim','weak']]
   c=collections.Counter()
   for r,n,y in zip(*arms):
    assert r['id']==n['id']==y['id']
    use=protect(r,n);z=y if use else r
    w.writerow([group,r['id'],r['speaker'],int(use),r['equiv'],y['equiv'],z['equiv']])
    c['trigger']+=use;c['base']+=int(r['equiv']);c['weak']+=int(y['equiv']);c['result']+=int(z['equiv'])
    c['loss']+=int(z['equiv'])<int(r['equiv']);c['accepted']+=int(z['auto_accept'])
   print(group,c)
