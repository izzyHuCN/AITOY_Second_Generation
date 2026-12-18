from pathlib import Path as P
import csv,re,math,collections,json
q=P(__file__).resolve().parent
d=q.parent
c=d/'020/Codex';r=d/'019_总控验收'
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
v={x['编号']:x for x in read(d.parent/'新版1000句审阅稿.csv')}
ref={x['pcm_sha256']:x for x in read(r/'w19_p1401.csv')}
def compact(s):return re.sub('[^a-z]','',s.lower())
def sim(a,b):
 a,b=compact(a),compact(b)
 if not a or not b:return 0.
 row=list(range(len(b)+1))
 for i,x in enumerate(a):
  new=[i+1]
  for j,y in enumerate(b):new.append(min(row[j+1]+1,new[-1]+1,row[j]+int(x!=y)))
  row=new
 return 1-row[-1]/max(len(a),len(b))
def features(row):
 t=row['top1_tid'];greedy=row['greedy']
 s=sim(greedy,v[t]['英文说法'])
 same=v[t]['意图']==v[row['cand2']]['意图']
 return s,same,float(row['margin']),float(row['spf'])
def gate(f):
 s,same,m,spf=f
 return spf>=-.90 and ((m>=.5 and s>=.45) or (s>=.75 and m>=.2) or (same and s>=.60 and m>=.25))
def evaluate(rows,rule):
 sel=[x for x in rows if rule(x)];return (sum(int(x['equiv'])for x in sel),sum(x['equiv']=='0' and x['set']!='oos50' for x in sel),sum(x['set']=='oos50' for x in sel))
def arms():
 for name in ['p1401_400','p1402_400','p1401_200','p1402_200','k1401_400','k1402_400']:
  a=read(c/(name+'.csv'))
  for x in a:x['features']=features(x)
  yield name,a
if __name__=='__main__':
 for m,a in arms():
  print(m,evaluate(a,lambda x:x['gate']=='1'),evaluate(a,lambda x:gate(x['features'])))
  if 'p14' in m and '400' in m:print([(x['id'],round(x['features'][0],2),x['features'][1],round(x['features'][2],2)) for x in a if gate(x['features']) and x['equiv']=='0'])
