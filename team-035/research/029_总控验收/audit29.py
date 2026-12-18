from pathlib import Path as P
import csv,json,hashlib,collections,statistics,re,wave
q=P(__file__).resolve().parent;d=q.parent;r=d/'029'
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
rd=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def dump(name,rows):
 with (q/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def audit():
 for role in ['Harness-A','Harness-B','Harness-C','Harness-D','ZCode-A','ZCode-B','ZCode-C','ZCode-D']:
  root=r/role;x=rd(root/'DONE.json')
  if role in ('Harness-A','Harness-B','Harness-C','ZCode-A'):
   items={l[66:]:l[:64] for l in (root/('HASHES.sha256' if role=='Harness-C' else 'SHA256SUMS')).read_text(encoding='utf-8-sig').splitlines() if l}
  else:items=x.get('outputs_sha256') or {i['path']:i['sha256'] for i in x['outputs']}
  bad=[k for k,h in items.items() if not (root/k).is_file() or sha(root/k)!=h]
  print(role,len(items),len(bad),bad[:2],flush=True)
 b=r/'ZCode-D/results';j=rd(b/'board_run_summary.json');log=b/'board_run/console.txt'
 assert sha(log)==j['console']['sha256_raw'] and sha(P(j['live_checks']['new_backup']))==j['live_checks']['new_backup_sha256']
 runs=[dict(re.findall(r'(\w+)=([^\s]+)',l)) for l in log.read_text(encoding='utf8',errors='replace').splitlines() if '[ES029] A RUN T=' in l and ' run=0 ' not in l]
 assert len(runs)==40 and all(x['check']=='OK' for x in runs)
 timing=[]
 for t in [50,150,300,801]:
  sub=[x for x in runs if int(x['T'])==t];assert len(sub)==10
  timing.append(dict(T=t,sec=t/50,**{k:statistics.median(int(x[k+'_us']) for x in sub)/1000 for k in ['shared','exact32','total']},max_ms=max(int(x['total_us']) for x in sub)/1000))
 print(timing);dump('board_ms.csv',timing)
 root=r/'Harness-D'
 lib=read(d.parent/'新版1000句审阅稿.csv')
 a=read(root/'out/OLD_CACHE_ITEMS_029.csv')
 assert collections.Counter(x['英文回答'] for x in lib)=={x['text']:int(x['occurrence_count']) for x in a}
 size=0
 for x in a:
  p=root/'data/audition'/('old_'+x['answer_id']+'_trim.wav');assert sha(p)==x['trim_sha256']
  size+=p.stat().st_size
  with wave.open(str(p)) as f:assert f.getframerate()==24000 and f.getnchannels()==1 and f.getsampwidth()==2 and f.getnframes()>0
 print('voices',len(a),size)
 pool=read(r/'ZCode-A/PORTABLE_PUBLIC_POOL_029.csv')
 approved=read(r/'Harness-B/FROZEN_PUBLIC_ELIGIBLE.csv')
 allow={x['sha256_wav16_file'] for x in approved}
 match=[x for x in pool if x['file_sha256'] in allow]
 print('pools',len(pool),len(approved),len(match),len({x['pcm_sha256'] for x in pool}))
 print('overlap',collections.Counter(x['usage'] for x in match),'review',collections.Counter(x['usage'] for x in pool if x['file_sha256'] not in allow))
 dump('pool_alignment.csv',[dict(sample_id=x['sample_id'],sha=x['file_sha256'],common=int(x['file_sha256'] in allow),usage=x['usage']) for x in pool])
 synth=read(r/'Harness-B/FROZEN_SYNTH_TRAIN.csv')
 clean=read(r/'ZCode-A/TARGET_SENTENCE_VOICE_COVERAGE_029.csv')
 print(len(synth),collections.Counter(x['kind'] for x in synth),collections.Counter(x['local_clean_voice_count'] for x in clean))
 print('cloud_count',sum(int(x['cloud_ready_synthetic_rows']) for x in clean))
 print('resume',rd(r/'ZCode-A/RESUME_EQUIV_029.json').get('all_equal'))
if __name__=='__main__':audit()
