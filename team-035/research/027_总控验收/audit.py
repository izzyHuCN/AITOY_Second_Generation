from pathlib import Path as P
import csv,json,hashlib,collections,wave,statistics
q=P(__file__).resolve().parent;d=q.parent;r=d/'027';z=r/'ZCode-A'
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
rd=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def dump(file,rows):
 with (q/file).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def verify():
 for role in ['Harness-A','Harness-C','Harness-D','ZCode-A','ZCode-B','ZCode-D']:
  root=r/role;x=rd(root/'DONE.json')
  if role in ('Harness-A','Harness-C'):
   items={l[66:]:l[:64] for l in (root/('SHA256SUMS' if role=='Harness-A' else 'HASHES.sha256')).read_text(encoding='utf-8-sig').splitlines() if l}
  else:items=x.get('outputs_sha256') or {i['path']:i['sha256'] for i in x['outputs']}
  bad=[k for k,h in items.items() if not (root/k).is_file() or sha(root/k)!=h]
  print(role,len(items),len(bad),bad[:3])
 b=P('<SG>/build027_zd_ascii')
 report=rd(r/'ZCode-D/results/board_run2_summary.json')
 assert sha(b/'board_run2/console.txt')==report['console']['sha256']
 assert sha(P(report['firmware']['bin']['path']))==report['firmware']['bin']['sha256']
 assert sha(b/'board_run/app_backup_0x10000_1MB.bin')=='73f73bf3d4e09eec683f4ecfd9e3e7e97e35c04042869eff1f780df0473e2b54'
 board=[]
 for t,m in report['q12_timing'].items():
  seconds=int(t)*.02
  board.append(dict(frames=t,equivalent_s=seconds,score_ms=m['score_us']/1000,score_rtf=m['score_us']/1e6/seconds))
 dump('board.csv',board)
 a=read(r/'Harness-D/out/ANSWER_CACHE_ITEMS.csv');assert len(a)==61
 assert collections.Counter(x['英文回答'] for x in lib)=={x['answer_text']:int(x['occurrence_count']) for x in a}
 for x in a:
  p=r/'Harness-D'/x['wav_file'];assert sha(p)==x['wav_sha256']
  with wave.open(str(p)) as f:
   assert (f.getnchannels(),f.getframerate(),f.getsampwidth())==(1,24000,2)
   assert hashlib.sha256(f.readframes(f.getnframes())).hexdigest()==x['pcm_sha256']
 lat=sorted(float(x['first_valid_ms']) for x in a)
 print('cache',sum(int(x['wav_bytes']) for x in a),lat[30],lat[57],lat[-1])
lib=read(d.parent/'新版1000句审阅稿.csv')
v={x['编号']:(x['意图'],x['英文回答'].strip()) for x in lib}
def train():
 import torch
 rows=[]
 for sp in ['S02','S04']:
  for seed in [1401,1402]:
   prev=[]
   for arm in 'AB':
    tag=f'{arm}_{sp}_{seed}'
    log=list(map(json.loads,(z/f'logs/{tag}.jsonl').open(encoding='utf8')))
    assert len(log)==401 and log[0]['init_sha256']==sha(d/'zcode-training-010/runs/ctc9_X1.pt')
    ck=z/f'runs/{tag}_s400.pt';sd=torch.load(ck,weights_only=True,map_location='cpu')['model'];h=hashlib.sha256()
    for k in sorted(sd):h.update(k.encode());h.update(sd[k].numpy().tobytes())
    assert log[-1]['weight_sha256']==h.hexdigest()
    filehash=sha(ck)
    a=[x for x in read(z/f'EVAL27_{tag}.csv') if x['kind']=='chosen']
    held={x['pcm_sha256'] for x in a};assert len(a)==len(held)==200
    for x in a:
     assert x['model_file_sha256']==filehash and x['model_weight_sha256']==h.hexdigest()
     assert int(x['equiv'])==int(v[x['id']]==v[x['cand1']]) and int(x['exact'])==int(x['id']==x['cand1'])
     assert int(x['top3'])==int(any(v[x['id']]==v[x['cand'+str(i)]] for i in range(1,4)))
     assert float(x['config_floor'])==(.005 if x['peak04']=='1' else .02)
    for i,l in enumerate(log[1:]):
     hh=[s['pcm_sha256'] for s in l['ordered_samples']]
     assert len(hh)==21 and not held.intersection(hh)
     pair=(hh,l['pair_weight'])
     if arm=='A':prev.append(pair)
     else:
      assert prev[i]==pair and len(l['aug_map'])==13
      assert all(u['group'] in ['old','new'] and (not u['masked'] or 2<=u['end']-u['start']<=4) for u in l['aug_map'])
    reg=[x for x in read(z/f'EVAL27_{tag}_reg.csv') if x['kind']=='chosen']
    assert len({(x['set'],x['pcm_sha256']) for x in reg})==len(reg)==214
    rows.append(dict(arm=arm,sp=sp,seed=seed,**{k:sum(int(x[k]) for x in a) for k in ['exact','equiv','top3']},ok=sum(x['new']=='confirm' and x['equiv']=='1' for x in a),wrong=sum(x['new']=='confirm' and x['equiv']=='0' for x in a),oos=sum(x['new']=='confirm' and x['set'] in ['oos50','public100'] for x in reg)))
 dump('scores.csv',rows)
 for arm in 'AB':print(arm,[sum(x[k] for x in rows if x['arm']==arm) for k in list(rows[0])[3:]])
if __name__=='__main__':verify();train()
