from audit34 import *
a=read(q/'phonetic_whisper.csv')
def ok(x,m):return x[m+'_ties']=='1' and float(x[m+'_cost'])<=0.17 and x['text'].strip()!=''
result=[]
for x in a:
 c=ok(x,'char');s=ok(x,'sound')
 method='char' if c else ('sound' if s else '')
 if c and s and truth(x['char'])!=truth(x['sound']):method=''
 result.append(dict(pcm=x['pcm'],group=x['group'],char=int(c),sound=int(s),method=method,proposed=x[method] if method else '',correct=int(x[method+'_hit']) if method else 0))
dump('gate.csv',result)
for group in sorted({x['group'] for x in result}):
 b=[x for x in result if x['group']==group]
 print(group,len(b),sum(x['char'] for x in b),sum(x['sound'] for x in b),sum(bool(x['method']) for x in b),sum(x['correct'] for x in b))
