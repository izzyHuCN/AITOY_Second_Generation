from audit import *
g=read(r/'Harness-B/GAPFILL_030.csv')
for x in g:
 assert hashlib.sha256((d/x['audio_path']).read_bytes()).hexdigest()==x['sha256']
 assert (x['training_eligible']=='1')==(x['text_split']=='train')
for name,sub in [('pilot135',[x for x in g if x['training_eligible']=='1' and x['qc_status']=='pass']),('review420',[x for x in g if x['qc_status']=='review'])]:
 print(name,len(sub),len(set(x['target_id'] for x in sub)));dump(name+'.csv',sub)
a=read(q/'shadow.csv')
b=read(r/'ZCode-B/results/META_3312.csv')
assert len(a)==len(b)==3312 and all(x['pcm']==y['pcm'] for x,y in zip(a,b))
print(collections.Counter((y['id'],y['ref_top1']) for x,y in zip(a,b) if x['group']=='oos50' and x['n3g0.6']=='1'))
print('unique',len(set(x['pcm'] for x in a if x['group'].startswith('S') and x['n3g0.6']=='1')))
print('wrong',sum(x['hit']=='0' and x['n3g0.6']=='1' for x in a if x['group'].startswith('S')))
