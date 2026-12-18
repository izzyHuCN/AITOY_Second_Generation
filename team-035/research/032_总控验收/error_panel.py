from audit32 import *
lib={x['编号']:x for x in read(d.parent/'新版1000句审阅稿.csv')}
a=[x for x in read(r/'ZCode-A/UNIFIED032.csv') if x['group'].startswith('S')]
rows=[]
for x in a:
 hit=sum(int(x[m+'_equiv']) for m in 'ABCD')
 top3=sum(int(x[m+'_top3']) for m in 'ABCD')
 votes=collections.Counter(lib[x[m+'_cand1']]['意图'] for m in 'ABCD')
 pred,n=votes.most_common(1)[0]
 rows.append(dict(speaker=x['fold'],id=x['id'],pcm=x['pcm'],topic=x['topic'],followup=x['followup'],words=len(x['text'].split()),hits=hit,within3=top3,agreement=n,truth=lib[x['id']]['意图'],plurality=pred if n>2 else '',c_correct=x['C_equiv']))
bad=[x for x in rows if x['hits']==0];dump('persistent295.csv',bad)
print('all wrong',len(bad),collections.Counter(x['topic'] for x in bad),collections.Counter(x['agreement'] for x in bad),collections.Counter(x['within3'] for x in bad))
for lo,hi in [(1,3),(4,5),(6,7),(8,99)]:
 ls=[x for x in rows if lo<=x['words']<=hi]
 print(lo,hi,len(ls),sum(int(x['c_correct']) for x in ls))
print('followup',collections.Counter((x['followup'],x['c_correct']) for x in rows))
print('allhit',sum(x['hits']==4 for x in rows))
