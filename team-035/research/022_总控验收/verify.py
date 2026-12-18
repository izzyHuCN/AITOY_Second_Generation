from pathlib import Path as P
import csv,json,hashlib,sys,collections
q=P(__file__).resolve().parent;d=q.parent;z=d/'022/ZCode-A';c=d/'020/Codex';prev=d/'021_总控验收'
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
logs=lambda p:list(map(json.loads,p.open(encoding='utf-8-sig')))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def dump(name,rows):
 with (q/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
pool=read(d/'018_录音预审/train_candidate.csv')+read(d/'018_录音预审/dev.csv')
idx={x['pcm_sha256']:x for x in pool};assert len(idx)==800
if __name__=='__main__':
 for role,file in [('Harness-A','SHA256SUMS'),('Harness-C','HASHES.sha256'),('ZCode-B','MANIFEST.json')]:
  root=d/'022'/role;src=(root/file).read_text(encoding='utf-8-sig')
  items=json.loads(src)['files'] if file.endswith('json') else [dict(path=l[66:],sha256=l[:64]) for l in src.splitlines() if l.strip()]
  bad=[x['path'] for x in items if not (root/x['path']).is_file() or sha(root/x['path'])!=x['sha256']]
  print(role,len(items),bad[:5],len(bad))
 sys.path.insert(0,str(d/'zcode-analysis-011'))
 from adapter11 import P7
 out=[]
 for seed in [1401,1402]:
  old=logs(c/f'cached/redo/p{seed}.jsonl')
  for sp in ['S01','S02','S03']:
   key=f'{sp}_{seed}';log=logs(z/f'logs/{key}.jsonl');assert len(log)==401
   assert sha(P(log[0]['init']))==log[0]['init_sha256']==old[0]['init_sha256']
   plan={(int(x['step']),int(x['slot_0based'])):x['pcm_sha256'] for x in read(prev/(key+'.csv'))}
   assert len(plan)==800
   for i,x in enumerate(log[1:],1):
    assert x['step']==i and len(x['ordered_samples'])==21
    for j,s in enumerate(x['ordered_samples']):
     h=s['pcm_sha256']
     assert h==plan.get((i,j),old[i]['ordered_samples'][j]['pcm_sha256'])
     assert h not in idx or idx[h]['speaker']!=sp
   for kind in ['F','K']:
    tag='F_'+key+'_400' if kind=='F' else f'K_{seed}_400_{sp}'
    meta=json.loads((z/f'EVAL22_{tag}.json').read_text(encoding='utf-8-sig'))
    ck=z/meta['ckpt'];m=P7.load_ctc(ck,'cpu')[0];sd=m.state_dict();h=hashlib.sha256()
    for k in sorted(sd):h.update(k.encode());h.update(sd[k].detach().cpu().numpy().tobytes())
    assert h.hexdigest()==meta['weight_sha256']
    if kind=='F':assert h.hexdigest()==log[-1]['weight_sha256']
    out.append(dict(tag=tag,weights=h.hexdigest(),model_file=sha(ck),csv=sha(z/f'EVAL22_{tag}.csv')))
 dump('verified.csv',out);print('verified',len(out))
