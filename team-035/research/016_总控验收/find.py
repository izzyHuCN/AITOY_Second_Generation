import bz2,re,csv,collections
from pathlib import Path
p=Path(__file__).resolve().parent
norm=lambda s:" ".join(re.findall("[a-z0-9]+",s.lower().replace("'","").replace("’","")))
v={norm(r['英文说法']):r['编号'] for r in csv.DictReader((p/'../../新版1000句审阅稿.csv').open(encoding='utf-8-sig'))}
d={}
for x in bz2.open(p/'sentences.bz2','rt',encoding='utf8'):
 i,l,t=x.rstrip('\n').split('\t',2)
 if norm(t) in v:d[i]=(v[norm(t)],t)
rows=[]
for x in bz2.open(p/'sentences_with_audio.bz2','rt',encoding='utf8'):
 i,a,u,l,url=x.rstrip('\n').split('\t')
 if i in d:rows.append([*d[i],i,a,u,l,url])
print(len(d),len(rows),len(set(x[0] for x in rows)),collections.Counter(x[5] for x in rows),collections.Counter(x[4] for x in rows).most_common(8))
with (p/'tatoeba.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow('V,text,sid,aid,user,license,url'.split(','));w.writerows(rows)
