from verify31 import *
a=read(q/'pairs.csv');m=read(q/'mix.csv')
assert len(a)==len(m)==1656 and all((x['pcm'],x['fold'],x['id'])==(y['pcm'],y['fold'],y['id']) for x,y in zip(a,m))
lib={x['编号']:x for x in read(d.parent/'新版1000句审阅稿.csv')}
out=[]
for x,y in zip(a,m):
 x.update(mix=int(y['hit']),mixok=int(y['hit']=='1' and y['action']=='confirm'),mixerr=int(y['hit']=='0' and y['action']=='confirm'))
for tag in ['all','情绪','节日','科普','首问','追问','S01','S02','S03','S04','user_orig','user_para','oos50','public100']:
 sub=[x for x in a if x['group']==tag or x['group'].startswith('S') and tag in ('all',lib[x['id']]['主题'],'追问' if lib[x['id']]['上文意图'] else '首问')]
 out.append(dict(tag=tag,n=len(sub),**{k:sum(int(x[k]) for x in sub) for k in ['A','B','mix','mixok','mixerr']}))
dump('breakdown.csv',out);print((q/'breakdown.csv').read_text(encoding='utf-8-sig'))
synth=read(q/'no_tail.csv')
assert len(set(x['target_id'] for x in synth))==1000
assert all(x['qc_status']=='pass' or x['qc_notes'].startswith('high_risk_word') for x in synth)
print('min voice',min(collections.Counter(x['target_id'] for x in synth).values()))
print('topic-by-speaker')
for s in ['S01','S02','S03','S04']:
 print(s, {k:sum(int(x['B'])-int(x['A']) for x in a if x['group']==s and lib[x['id']]['主题']==k) for k in ['情绪','节日','科普']})
