from pathlib import Path as P
import csv,hashlib,statistics,collections,json,re
q=P(__file__).resolve().parent;d=q.parent;r=d/'028'
rd=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def dump(name,rows):
 with (q/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def verify():
 for role in ['Harness-A','Harness-C','Harness-D','ZCode-A','ZCode-B','ZCode-C','ZCode-D']:
  root=r/role;x=rd(root/'DONE.json')
  if role in ('Harness-A','Harness-C'):
   items={l[66:]:l[:64] for l in (root/('SHA256SUMS' if role=='Harness-A' else 'HASHES.sha256')).read_text(encoding='utf-8-sig').splitlines() if l}
  else:items=x.get('outputs_sha256') or {i['path']:i['sha256'] for i in x['outputs']}
  bad=[k for k,h in items.items() if not (root/k).is_file() or sha(root/k)!=h]
  print(role,len(items),bad[:5],len(bad))
 root=r/'ZCode-D/results';board=rd(root/'board_run_summary.json');f=root/'board_run/console.txt'
 assert sha(f)==board['console']['sha256_raw']
 assert sha(P(board['live_checks']['new_backup']))==board['live_checks']['new_backup_sha256']
 assert sha(P('<SG>/build028_zd_ascii/target/build/hw_es028.bin'))==board['write']['bin_sha256']
 s=f.read_text(encoding='utf8',errors='replace')
 runs=[dict(re.findall(r'(\w+)=([^\s]+)',l)) for l in s.splitlines() if '[ES028] RUN T=' in l and ' run=0 ' not in l][-40:]
 assert 'RESULT PASS fail=0' in s and len(runs)==40 and all(x['check']=='OK' for x in runs)
 out=[]
 for T in [50,150,300,801]:
  a=[x for x in runs if int(x['T'])==T]
  assert [int(x['run']) for x in a]==list(range(1,11))
  out.append(dict(T=T,seconds=T/50,**{k:statistics.median(int(x[k]) for x in a)/1000 for k in ['coarse_us','exact32_us','total_us']},max_ms=max(int(x['total_us']) for x in a)/1000))
  print(out[-1])
 dump('timing_ms.csv',[{k.replace('_us','_ms'):v for k,v in x.items()} for x in out])
 v={x['编号']:(x['意图'],x['英文回答']) for x in read(d.parent/'新版1000句审阅稿.csv')}
 rows=[];diff=[]
 for p in sorted((r/'ZCode-A/eval28').glob('*.csv')):
  a=read(p);target='target' in p.name
  assert len(a)==len({(x['set'],x['pcm_sha256']) for x in a})==(200 if target else 214)
  for x in a:
   if target:
    assert int(x['sl_equiv'])==int(v[x['id']]==v[x['sl_cand1']])
   if any(x['sl_'+k]!=x['ref_'+k] for k in ['cand1','cand2','cand3','new']):diff.append(x)
  rows+=a
 print('diff',[(x['model'],x['id'],x['ref_new'],x['sl_new']) for x in diff])
 for family in ['F','C250']:
  a=[x for x in rows if x['set'] in ('S01','S02','S03','S04') and x['family']==family]
  print(family,len(a),[sum(int(x[k]) for x in a) for k in ['sl_exact','sl_equiv','sl_top3']],collections.Counter(x['sl_equiv'] for x in a if x['sl_new']=='confirm'))
 print(collections.Counter((x['family'],x['set']) for x in rows))
 assert len(rows)==6624 and not any(x['sl_new']!=x['ref_new'] or x['sl_cand1']!=x['ref_cand1'] for x in rows)
 b=[x for x in read(r/'ZCode-B/results/K_PER_ITEM.csv') if x['K']=='32']
 print('K32',len(b),[sum(int(x[k]) for x in b) for k in ['top1_change','top3_change','intent_change','new_change']])
if __name__=='__main__':verify()
