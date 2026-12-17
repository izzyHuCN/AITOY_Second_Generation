from pathlib import Path
import hashlib,statistics,csv,collections,re,json,wave,math
q=Path(__file__).resolve().parent;d=q.parent;r=d/'033';h=r/'Harness-A'
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(n,rows):
 with (q/n).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
lib={x['编号']:x for x in read(d.parent/'新版1000句审阅稿.csv')}
def truth(k):
 x=lib[k];return (x['意图'],x['英文回答'].strip())
def verify():
 hashes=[]
 for p in sorted(r.iterdir()):
  if not p.is_dir():continue
  for line in (p/'SHA256SUMS').read_text(encoding='utf-8-sig').splitlines():
   if not line:continue
   dig,n=line.split(maxsplit=1);path=p/n.lstrip('*')
   assert path.resolve().is_relative_to(p)
   hashes.append(dict(role=p.name,item=n,ok=int(path.is_file() and sha(path)==dig)))
 print('hash',len(hashes),collections.Counter(x['role'] for x in hashes),[x for x in hashes if not x['ok']][:5],flush=True);dump('hashes.csv',hashes)
 old={x['pcm']:x for x in read(d/'032/ZCode-A/UNIFIED032.csv') if x['group'].startswith('S')}
 w={x['pcm_sha256']:x for x in read(h/'scores_conditions_800.csv') if x['condition']=='whisper_text'}
 assert len(w)==800 and old.keys()==w.keys()
 result=[]
 for item in read(h/'BLIND_AUDIO_MANIFEST.csv'):
  k=item['pcm_sha256'];x=old[k];y=w[k]
  with wave.open(str(h/item['path'])) as f:assert hashlib.sha256(f.readframes(f.getnframes())).hexdigest()==k
  assert item['id']==y['id']==x['id'] and item['speaker']==y['speaker']==x['fold']
  t=y['pred_v_id'];match=int(t in lib and truth(t)==truth(x['id']))
  assert match==int(y['same_answer'])
  result.append(dict(speaker=x['fold'],id=x['id'],pcm=k,topic=x['topic'],C=int(x['C_equiv']),whisper=match,strict=int(t==x['id']),failed=int(all(x[a+'_equiv']=='0' for a in 'ABCD')),action=y['action'],words=int(y['ref_words']),edits=int(y['wer_edits'])))
 assert len(result)==800;dump('paired.csv',result)
 for s in ['all','S01','S02','S03','S04','情绪','节日','科普','persistent']:
  a=[x for x in result if s in ['all',x['speaker'],x['topic']] or s=='persistent' and x['failed']]
  print(s,len(a),sum(x['C'] for x in a),sum(x['whisper'] for x in a),sum(x['strict'] for x in a),sum(x['edits'] for x in a)/sum(x['words'] for x in a),collections.Counter((x['C'],x['whisper']) for x in a))
 print('action',collections.Counter((x['action'],x['whisper']) for x in result))
 z=read(r/'ZCode-A/EVAL33_ROWS.csv')
 for m in ['narrow32C','wide33']:
  a=[x for x in z if x['model']==m and x['step']=='400']
  assert len(a)==828
  b=[x for x in a if x['group']==x['fold']]
  assert len(b)==400 and all(x['id']==old[x['pcm']]['id'] for x in b)
  print(m,sum(int(x['equiv']) for x in b),sum(int(x['exact']) for x in b),sum(x['new']=='confirm' for x in a if x['group'] in ['oos50','public100']))
 for arm in ['ARM1','ARM2']:
  for s in ['S02','S04']:
   a=read(r/f'ZCode-C/out/EVAL33_F020_{arm}_{s}_1401_target.csv')
   assert len(a)==200 and {x['pcm_sha256'] for x in a}=={k for k,y in old.items() if y['fold']==s}
   print(arm,s,sum(int(x['equiv']) for x in a))
 run=r/'ZCode-B/results/cloud/run'
 prev=0
 for step in [500,2000,5000]:
  j=json.loads((run/f'e{step}.json').read_text())['metrics']['checkpoint']
  assert sha(run/f'f{step}.pt')==j['checkpoint_sha256']
  a=[json.loads(l) for l in (run/f'f{step}.jsonl').read_text().splitlines() if json.loads(l)['event']=='step']
  assert [x['step'] for x in a]==list(range(prev+1,step+1)) and all(math.isfinite(x['loss']) for x in a)
  print(step,j['with_letters'],j['edit_distance_sum']/j['ref_char_count']);prev=step
 log=(r/'ZCode-D/results/board_run/console_ascii.txt').read_text(errors='replace')
 a=[dict(re.findall(r'(\w+)=([^\s]+)',l)) for l in log.splitlines() if '[ES033] RUN mode=' in l]
 assert len(a)==200 and all(x['check']=='OK' for x in a)
 for dur in ['1s','3s','6s','16s']:
  b={x['run']:x for x in a if x['dur']==dur and x['mode']=='BASE'}
  t={x['run']:x for x in a if x['dur']==dur and x['mode']=='STREAM'}
  assert b.keys()==t.keys() and all(b[k]['results_fnv']==t[k]['results_fnv'] for k in b)
  for arm,key in [(b,'total_us'),(t,'post_stop_us')]:
   times=[int(row[key])/1000 for k,row in arm.items() if k!='0']
   print(dur,key,statistics.median(times),statistics.quantiles(times,n=100,method='inclusive')[94])
if __name__=='__main__':verify()
