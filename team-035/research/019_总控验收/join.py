from pathlib import Path as P
import csv,json,collections,hashlib,sys,math
q=P(__file__).resolve().parent;d=q.parent;a=d/'019/ZCode-A';b=d/'018/ZCode-A'
sys.path.insert(0,str(a))
import eval19 as e
read=e.csvrows
base=e.eval5.load_sets()
mapping={'dev200':e.E18.dev200(),**e.user_sets(),**{k:base[k] for k in ['diag40','hist98','f011','oos50']}}
keys=[]
for name,items in mapping.items():
 for r in items:
  pcm=e.P7.read_wav(r['wav']) if 'wav' in r else r['pcm']
  sha=hashlib.sha256(pcm.tobytes()).hexdigest()
  assert (a/'data/eval_feat32'/(sha+'__06ba6c1b4ce7c054.npz')).exists()
  keys.append((name,r['id'],sha))
assert len(keys)==572 and len(set(h for k,i,h in keys))==552
with (q/'pcm_key.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['set','id','pcm_sha256']);w.writerows(keys)
for seed in ('1401','1402'):
 for arm in ('k','p'):
  m=arm+seed
  prior={x['pcm_sha256']:x for x in read(b/f'EVAL18_final2_{m}.csv')}
  for tag in ['final2_'+m,('w19b_' if arm=='k' else 'w19_')+m]:
   raw=read(a/f'EVAL19_{tag}.csv');assert len(raw)==len(keys)
   data={}
   for r,(k,i,h) in zip(raw,keys):
    assert (r['set'],r['id'])==(k,i) and prior[h]['id']==i
    if h in data:
     assert all(data[h][j]==r[j] for j in ('top1_tid','decision','equiv','margin'))
     continue
    r['pcm_sha256']=h;data[h]=r
   assert set(data)==set(prior)
   print(tag,'diff vs 018 fp16',[(j,sum(data[h][j]!=prior[h][j] for h in data)) for j in ['top1_tid','decision','equiv']])
   with (q/(tag+'.csv')).open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.DictWriter(f,fieldnames=list(raw[0]));w.writeheader();w.writerows(data.values())
