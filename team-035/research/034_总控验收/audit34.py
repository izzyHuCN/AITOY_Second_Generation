from pathlib import Path
import hashlib,json,csv,statistics,collections,re,math
q=Path(__file__).resolve().parent;d=q.parent;r=d/'034'
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(n,rows):
 with (q/n).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
lib={x['编号']:x for x in read(d.parent/'新版1000句审阅稿.csv')}
def truth(k):
 x=lib[k];return (x['意图'],x['英文回答'].strip())
def audit():
 hashes=[]
 for p in sorted(r.iterdir()):
  if not p.is_dir():continue
  for l in (p/'SHA256SUMS').read_text(encoding='utf-8-sig').splitlines():
   if not l:continue
   dig,n=l.split(maxsplit=1);path=p/n.lstrip('*')
   assert path.resolve().is_relative_to(p)
   hashes.append(dict(role=p.name,item=n,ok=int(path.is_file() and sha(path)==dig)))
 print(len(hashes),collections.Counter(x['role'] for x in hashes),[x for x in hashes if not x['ok']][:5]);dump('hashes.csv',hashes)
 ref={x['pcm']:x for x in read(d/'033_总控验收/paired.csv')}
 out={k:dict(pcm=k,id=x['id'],speaker=x['speaker'],topic=x['topic'],old=int(x['C'])) for k,x in ref.items()}
 a=read(r/'ZCode-A/EVAL34_ROWS.csv')
 for x in a:
  if x['group']!=x['fold'] or x['model']!='F5adapt' or x['step']!='400':continue
  y=out[x['pcm']];assert x['id']==y['id'] and int(x['equiv'])==int(truth(x['cand1'])==truth(y['id']))
  y['adapt']=int(x['equiv'])
 for x in read(r/'ZCode-B/results/TRANSFER_034_ROWS.csv'):
  y=out[x['pcm']];assert x['id']==y['id'] and int(x['hit'])==int(truth(x['top'])==truth(y['id']))
  y[x['model']]=int(x['hit'])
 dump('paired.csv',list(out.values()))
 for g in ['all','S01','S02','S03','S04','情绪','科普','节日']:
  b=[x for x in out.values() if g in ('all',x['speaker'],x['topic'])]
  print(g,len(b),[sum(x[k] for x in b) for k in ['old','f5000','adapt','f10000','f20000']],collections.Counter((x['f5000'],x['adapt']) for x in b))
 for s in ['S01','S02','S03','S04']:
  samples=[x for line in (r/f'ZCode-A/logs/F5_{s}_1401.jsonl').open(encoding='utf8') for x in json.loads(line).get('ordered_samples',[])]
  print(s,len(samples),len({x['pcm_sha256'] for x in samples}&{x['pcm'] for x in a if x['fold']==s}))
 prev=5000;path=r/'ZCode-B/results/cloud/run'
 for step in [10000,20000]:
  j=json.loads((path/f'e{step}.json').read_text())['metrics']['checkpoint']
  assert sha(path/f'f{step}.pt')==j['checkpoint_sha256']
  h=[json.loads(l) for l in (path/f'f{step}.jsonl').read_text().splitlines() if json.loads(l)['event']=='step']
  assert [x['step'] for x in h]==list(range(prev+1,step+1)) and all(math.isfinite(x['loss']+x['grad_norm']) for x in h)
  print(step,j['valid_frame_count'],j['edit_distance_sum']/j['ref_char_count']);prev=step
 for name in ['board_run','board_run_mic_v2','board_run_play']:
  t=(r/f'ZCode-D/results/{name}/console.txt').read_text(errors='replace')
  assert 'RESULT PASS fail=0' in t
  print(name,t.count('Task watchdog got triggered'),t.count('Guru Meditation'))
 for s in ['S02','S04']:
  b=read(r/f'ZCode-C/out/EVAL34_BE10_ARM2_{s}_1401_target.csv');print(s,len(b),sum(int(x['equiv']) for x in b))
if __name__=='__main__':audit()
