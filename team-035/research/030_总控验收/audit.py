from pathlib import Path
import hashlib,statistics,csv,collections,re
q=Path(__file__).resolve().parent;d=q.parent;r=d/'030'
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
def dump(n,a):
 with (q/n).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=a[0]);w.writeheader();w.writerows(a)
def audit():
 for p in sorted(r.iterdir()):
  if not p.is_dir():continue
  file=next(f for f in p.iterdir() if f.name in ('SHA256SUMS','HASHES.txt','HASHES.sha256'))
  rows=file.read_text(encoding='utf-8-sig').splitlines();bad=[]
  for line in rows:
   if not line:continue
   h,name=line.split(maxsplit=1);path=p/name.lstrip('*')
   if not path.is_file() or hashlib.file_digest(path.open('rb'),'sha256').hexdigest()!=h:bad.append(name)
  print(p.name,len(rows),len(bad),bad[:3],flush=True)
 a=read(d/'029_总控验收/diagnostics.csv')
 lookup={(x['speaker'],x['seed'],x['pcm']):x for x in a}
 cpp=read(r/'ZCode-C/out/ALL_ROWS.csv')
 key=lambda x:(x['speaker'],x['seed'],x['pcm_sha256'])
 assert len(cpp)==len(lookup)==3312 and set(map(key,cpp))==set(lookup)
 print('C++ deviations',sum(x['top1_cpp_q12']!=lookup[key(x)]['base'] for x in cpp),sum(x['act_cpp']!=lookup[key(x)]['act0'] for x in cpp))
 ev=read(r/'Harness-A/EVENT_DETAILS.csv')
 assert set(map(key,ev))=={k for k,x in lookup.items() if x['group'].startswith('S') and x['answer_rank']=='0'}
 print('full',len(ev),sum(int(x['full_top1_correct']) for x in ev))
 out=[]
 for s,t in zip(['S01','S02','S03','S04'],['1401']*3+['1402']):
  b=read(r/f'ZCode-A/EVAL30_B_{s}_{t}_{s}.csv')
  assert len(set(x['pcm_sha256'] for x in b))==len(b)==200
  z=dict(speaker=s,seed=t)
  for arm in ['A','B']:
   pair=[(lookup[s,t,x['pcm_sha256']],x) for x in b]
   mat=[(u['hit0'],u['act0'],u['base']==u['id']) if arm=='A' else (v['equiv'],v['new'],v['cand1']==v['id']) for u,v in pair]
   z[arm+'hit']=sum(int(h) for h,_,_ in mat);z[arm+'exact']=sum(i for _,_,i in mat)
   for label,h in [('ok','1'),('wrong','0')]:z[arm+label]=sum(h==f and g=='confirm' for f,g,_ in mat)
  z['gain']=sum(u['hit0']=='0' and v['equiv']=='1' for u,v in pair)
  z['loss']=sum(u['hit0']=='1' and v['equiv']=='0' for u,v in pair)
  out.append(z)
 dump('paired.csv',out);print(out)
 print({k:sum(x[k] for x in out) for k in list(z)[2:]})
 log=(r/'ZCode-D/results/board_run/console.txt').read_text(errors='replace')
 runs=[dict(re.findall(r'(\w+)=([\w.]+)',l)) for l in log.splitlines() if '[ES030] RUN dur=' in l]
 assert len(runs)==100 and all(x['check']=='OK' for x in runs)
 print('wdt',log.count('task_wdt:'))
 out=[]
 for n in ['1s','3s','6s','16s']:
  b=[x for x in runs if x['dur']==n and x['run']!='0']
  out.append(dict(dur=n,n=len(b),**{k:statistics.median(int(x[k]) for x in b)/1000 for k in ['fe_us','ac_us','coarse_us','exact_us','total_us']}))
 print(out);dump('timings_ms.csv',out)
 gap=read(r/'Harness-B/GAPFILL_030.csv');cov=read(r/'Harness-B/COVERAGE_030.csv')
 print('gap',collections.Counter((x['qc_status'],x['training_eligible']) for x in gap),len(set(x['pcm_sha256'] for x in gap)))
 print('coverage',len(cov),min(len(set(x['after_voice_list'].split('|'))) for x in cov))
 hd=read(r/'Harness-D/out/ITEM_ARTIFACT_LINKS_030.csv')
 assert len(set(x['qid'] for x in hd))==1000 and len(set(x['trim_sha256'] for x in hd))==61
 assert all(hashlib.sha256((r/'Harness-D'/x['audio_relpath']).read_bytes()).hexdigest()==x['trim_sha256'] for x in hd)
if __name__=='__main__':audit()
