from verify import *
v={x['编号']:x for x in read(d.parent/'新版1000句审阅稿.csv')}
strata={x['id']:x for x in read(d/'022/Harness-A/STRATA_BY_CASE.csv')}
events={(x['arm'],x['pcm']):x for x in read(prev/'events.csv')}
rows=[];summary=[]
for seed in [1401,1402]:
 for sp in ['S01','S02','S03','S04']:
  for role in ['K','F']:
   arm=('k' if role=='K' else 'p')+str(seed)
   if sp=='S04':
    data=[dict(x,cand1=x['top1_tid'],new=events.get((arm,x['pcm_sha256']),{}).get('new','NA'),kind='orig',peak04='0') for x in read(c/(arm+'_400.csv')) if x['set']=='dev200']
   else:
    tag=f'F_{sp}_{seed}_400' if role=='F' else f'K_{seed}_400_{sp}'
    data=read(z/f'EVAL22_{tag}.csv')
   orig={x['pcm_sha256']:x for x in data if x['kind']=='orig'}
   wide={x['pcm_sha256']:x for x in data if x['kind']=='peak04_wide'}
   assert set(orig)=={k for k,a in idx.items() if a['speaker']==sp} and set(wide)=={k for k,x in orig.items() if x['peak04']=='1'}
   for h,x in orig.items():
    y=wide.get(h,x);t=idx[h]['id'];u=y['cand1']
    assert int(y['exact'])==int(t==u) and int(y['equiv'])==int(all(v[t][k].strip()==v[u][k].strip() for k in ['意图','英文回答']))
    rows.append(dict(seed=seed,sp=sp,role=role,id=t,pcm=h,topic=v[t]['主题'],stratum=strata[t]['stratum'],follow=strata[t]['followup'],orig=int(x['equiv']),exact=int(y['exact']),hit=int(y['equiv']),top3=int(y['top3']),action=y['new'],pred=u,ok=int(y['new']=='confirm' and y['equiv']=='1'),err=int(y['new']=='confirm' and y['equiv']=='0')))
  f,k=([x for x in rows if x['sp']==sp and x['seed']==seed and x['role']==role] for role in ['F','K'])
  dic={x['id']:x['hit'] for x in k}
  summary.append(dict(seed=seed,sp=sp,K=sum(dic.values()),**{key:sum(x[key] for x in f) for key in ['orig','exact','hit','top3','ok','err']},gain=sum(x['hit']>dic[x['id']] for x in f),loss=sum(x['hit']<dic[x['id']] for x in f)))
dump('rows.csv',rows);dump('summary.csv',summary)
for x in summary:print(*x.values())
for key in ['stratum','follow','topic']:
 for value in set(x[key] for x in rows):
  b=[x for x in rows if x['role']=='F' and x[key]==value]
  print(value,len(b),*[sum(x[k] for x in b) for k in ['hit','ok','err']])
hard=[]
for t in sorted(strata):
 a,b=[x for x in rows if x['id']==t and x['role']=='F']
 if not a['hit'] and not b['hit']:hard.append(dict(id=t,sp=a['sp'],stratum=a['stratum'],text=v[t]['英文说法'],a=a['pred'],b=b['pred'],both_wrong_confirm=a['err']*b['err'],both_out3=int(not(a['top3'] or b['top3']))))
dump('hard.csv',hard);print(len(hard),sum(x['both_wrong_confirm'] for x in hard),sum(x['both_out3'] for x in hard))
