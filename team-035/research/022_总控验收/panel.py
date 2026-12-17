from verify import *
import re,random
lib=read(d.parent/'新版1000句审阅稿.csv')
assert len(lib)==1000
def tokens(row):return re.findall("[a-z]+(?:'[a-z]+)?",row['英文说法'].lower())
freq=collections.Counter(w for x in lib for w in set(tokens(x)))
by={}
for x in lib:by.setdefault(x['意图'],[]).append(x)
def rank(x):
 t=tokens(x)
 return (not bool(x['上文意图']),x['说法状态']=='原型已有说法',-abs(len(t)-4),sum(freq[w] for w in t)/len(t))
def make(intent,x):
 parent=x['上文意图']
 return dict(intent=intent,id=x['编号'],topic=x['主题'],mode='follow' if parent else 'standalone',context_intent=parent,context_display_only=by[parent][0]['英文回答'] if parent in by else '',read_aloud=x['英文说法'])
rows=[make(k,max(b,key=rank)) for k,b in by.items()]
assert len(rows)==61
random.Random(23).shuffle(rows)
dump('panel61.csv',rows)
print(collections.Counter(x['mode'] for x in rows))
for x in rows:
 if x['mode']=='follow':print(x['context_display_only'][:35],x['read_aloud'])
