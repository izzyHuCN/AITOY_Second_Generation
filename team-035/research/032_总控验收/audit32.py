from pathlib import Path
import csv,hashlib,json,math,collections,re
q=Path(__file__).resolve().parent;d=q.parent;r=d/'032';h=next(x for x in q.parents if x.name=='Second_Generation')/'build032_zd_ascii'
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(n,rows):
 with (q/n).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def audit():
 hashes=[]
 for p in sorted(r.iterdir()):
  if not p.is_dir():continue
  for line in (p/'SHA256SUMS').read_text(encoding='utf-8-sig').splitlines():
   if not line:continue
   dig,n=line.split(maxsplit=1);path=p/n.lstrip('*')
   assert path.resolve().is_relative_to(p)
   hashes.append(dict(role=p.name,item=n,ok=int(path.is_file() and sha(path)==dig)))
 print('hash',len(hashes),collections.Counter(x['role'] for x in hashes),[x for x in hashes if not x['ok']][:5]);dump('hashes.csv',hashes)
 a=read(r/'ZCode-A/UNIFIED032.csv')
 key=lambda x:(x['fold'],x['pcm'])
 old={key(x):x for x in read(d/'031_总控验收/pairs.csv')}
 assert len(a)==len(old)==1656 and set(map(key,a))==set(old)
 lib={x['编号']:(x['意图'],x['英文回答'].strip()) for x in read(d.parent/'新版1000句审阅稿.csv')}
 for x in a:
  y=old[key(x)]
  assert (x['group'],x['id'])==(y['group'],y['id'])
  for m in 'ABCD':
   hit=int(x[m+'_equiv']=='1');act=x[m+'_new']
   if x['group'].startswith('S'):
    assert hit==int(lib[x[m+'_cand1']]==lib[x['id']])
    assert int(x[m+'_exact'])==int(x[m+'_cand1']==x['id'])
   if m in 'AB':assert int(y[m])==hit and int(y[m+'err'])==(1-hit)*int(act=='confirm') and int(y[m+'ok'])==hit*int(act=='confirm')
   x[m]=hit
 b=[x for x in a if x['group'].startswith('S')]
 assert len(b)==len({x['pcm'] for x in b})==800
 out=[]
 for tag in ['all4','S01','S02','S03','S04','情绪','科普','节日','user_orig','user_para','oos50','public100','0','1']:
  rows=b if tag=='all4' else [x for x in a if tag==x['group'] or (x['group'].startswith('S') and tag in (x['topic'],x['word_risk']))]
  rec=dict(group=tag,n=len(rows))
  for m in 'ABCD':
   rec[m]=sum(x[m] for x in rows)
   rec[m+'ok']=sum(x[m] for x in rows if x[m+'_new']=='confirm')
   rec[m+'err']=sum(1-x[m] for x in rows if x[m+'_new']=='confirm')
  rec['BCgain']=sum(x['C']>x['B'] for x in rows);rec['BCloss']=sum(x['C']<x['B'] for x in rows)
  out.append(rec)
 dump('paired.csv',out);print((q/'paired.csv').read_text(encoding='utf-8-sig'))
 print('p',2*sum(math.comb(53,k) for k in range(25))/2**53)
 print('all wrong',sum(not any(x[k] for k in 'ABCD') for x in b))
 for s in ['S01','S02','S03','S04']:
  for m in 'CD':
   samp=[v for l in (r/f'ZCode-A/logs/{m}_{s}_1401.jsonl').open(encoding='utf8') for v in json.loads(l).get('ordered_samples',[])]
   assert len(samp)==8400 and not ({v['pcm_sha256'] for v in samp}&{x['pcm'] for x in a if x['fold']==s})
   assert len({x['pcm_sha256'] for x in samp if x['kind']=='synth'})==2393
 for arm in ['ARM1','ARM2']:
  for s in ['S02','S04']:
   arr=read(r/f'ZCode-C/out/EVAL32_{arm}_{s}_1401_target.csv')
   assert len(arr)==200 and {x['pcm_sha256'] for x in arr}=={x['pcm'] for x in b if x['fold']==s}
   print(arm,s,sum(int(x['equiv']) for x in arr))
 br=h/'board_run';flash=json.loads((br/'flash_guard_stdout.json').read_text(encoding='utf-8-sig'))
 bk=Path(flash['backup_run_dir'])/flash['backup_name'];assert sha(bk)==flash['backup_sha256']
 log=(br/'console.txt').read_text(errors='replace')
 info=dict(original=flash['bin_sha256'],current_build=sha(h/'target/build/hw_es032.bin'),backup=sha(bk),log_sha=sha(br/'console.txt'),wdt=log.count('Interrupt wdt timeout on CPU0'),result=log.count('[ES032] RESULT'),sched=log.count('[ES032] SCHED'),backtrace=log.count('0x42008711:0x3fca6660 0x4200941a:0x3fca9300'))
 print(info);(q/'board.json').write_text(json.dumps(info,indent=2))
if __name__=='__main__':audit()
