from audit29 import *
rows=read(q/'diagnostics.csv')
assert len(rows)==len({(x['speaker'],x['seed'],x['group'],x['pcm']) for x in rows})==3312
out=[]
for group in ['all4','S01','S02','S03','S04','user_orig','user_para','oos50','public100']:
 b=[x for x in rows if (x['group'].startswith('S') if group=='all4' else x['group']==group)]
 t=dict(group=group,n=len(b),pcm=len({x['pcm'] for x in b}))
 for i in '01':
  t['hit'+i]=sum(int(x['hit'+i]) for x in b)
  for h,key in [('1','correct_confirm'),('0','wrong_confirm')]:
   t[key+i]=sum(x['act'+i]=='confirm' and x['hit'+i]==h for x in b)
 for k in [1,2,3,5,8,16,32]:
  t['rank'+str(k)]=sum(0<int(x['answer_rank'])<=k for x in b)
 out.append(t)
dump('coverage.csv',out)
print((q/'coverage.csv').read_text(encoding='utf-8-sig'))
b=[x for x in rows if x['group'].startswith('S')]
print(len(set(x['id'] for x in b)),collections.Counter((x['act0'],x['act1']) for x in b))
print(collections.Counter((x['hit0'],x['hit1']) for x in b if x['act1']=='confirm' and x['act0']!='confirm'))
