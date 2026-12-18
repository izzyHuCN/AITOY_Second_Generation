from audit import *
def clean(t):return re.sub('[^a-z]','',t.lower())
def dist(x,y):
 if not x:return len(y)
 eq={}
 for i,c in enumerate(x):eq[c]=eq.get(c,0)|(1<<i)
 hi=1<<(len(x)-1);n=len(x);p=-1;m=0
 for c in y:
  u=eq.get(c,0)|m;t=(((u&p)+p)^p)|u
  a=m|~(t|p);b=p&t
  n+=int(bool(a&hi))-int(bool(b&hi))
  a=1|(a<<1);p=(b<<1)|~(a|t);m=a&t
 return n
assert dist('kitten','sitting')==3 and dist('','toy')==3 and dist('book','book')==0
v={k:clean(x['英文说法']) for k,x in lib.items()}
rows=[]
for x in read(q/'same_match.csv'):
 if x['system']!='whisper':continue
 a=clean(x['text'])
 rank=sorted(((dist(b,a)/max(len(a),len(b)),k) for k,b in v.items()))
 score,top=rank[0]
 gap=next(val for val,key in rank if truth(top)!=truth(key))-score
 rows.append(dict(pcm=x['pcm'],speaker=x['fold'],id=x['id'],original=x['hit'],prediction=top,cost=score,gap=gap,same=int(truth(top)==truth(x['id'])),exact=int(top==x['id'])))
dump('edit.csv',rows)
for s in ['all','S01','S02','S03','S04']:
 b=[x for x in rows if s=='all' or x['speaker']==s]
 print(s,len(b),sum(x['same'] for x in b),sum(x['exact'] for x in b),collections.Counter((x['original'],x['same']) for x in b))
