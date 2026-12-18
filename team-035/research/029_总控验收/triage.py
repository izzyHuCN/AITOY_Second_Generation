from audit29 import *
a=collections.defaultdict(list)
for x in read(q/'diagnostics.csv'):
 if x['group'].startswith('S'):a[x['pcm']].append(x)
out=[]
for pcm,pair in a.items():
 x,y=sorted(pair,key=lambda x:x['seed'])
 assert x['id']==y['id'] and x['seed']!=y['seed']
 ranks=[int(z['answer_rank']) for z in (x,y)]
 stage='both_missing' if max(ranks)==0 else 'both_correct' if ranks==[1,1] else 'one_correct' if 1 in ranks else 'both_present_wrong' if min(ranks)>1 else 'one_missing_wrong'
 out.append(dict(pcm=pcm,id=x['id'],speaker=x['speaker'],stage=stage,r1401=ranks[0],r1402=ranks[1]))
dump('dev_error_map.csv',out)
print(collections.Counter(x['stage'] for x in out))
for s in ['1401','1402']:
 b=[x for pair in a.values() for x in pair if x['seed']==s];print(s,sum(int(x['hit0']) for x in b),sum(int(x['hit1']) for x in b))
print('correct retry etc',collections.Counter(x['act0'] for pair in a.values() for x in pair if x['hit0']=='1'))
