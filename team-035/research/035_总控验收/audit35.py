from pathlib import Path
import csv,json,collections,wave,hashlib,re,statistics,math
q=Path(__file__).resolve().parent;d=q.parent;r=d/'035';mic=r/'ZCode-D/results/real_mic_035/session_20261216_235415'
def read(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(n,rows):
 with (q/n).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
lib={x['编号']:x for x in read(d.parent/'新版1000句审阅稿.csv')}
def truth(k):
 x=lib[k];return (x['意图'],x['英文回答'].strip())
def main():
 hashes=[]
 for p in sorted(r.iterdir()):
  if not p.is_dir():continue
  for line in (p/'SHA256SUMS').read_text(encoding='utf-8-sig').splitlines():
   if not line:continue
   h,n=line.split(maxsplit=1);f=p/n.lstrip('*')
   assert f.resolve().is_relative_to(p)
   hashes.append(dict(role=p.name,path=n,ok=int(f.is_file() and sha(f)==h)))
 dump('hashes.csv',hashes)
 print('hash',len(hashes),collections.Counter(x['role'] for x in hashes),[x for x in hashes if not x['ok']][:3])
 a=read(r/'ZCode-A/EVAL35_ROWS.csv')+read(r/'ZCode-A/PUBREPLAY_035_ROWS.csv')
 b=read(r/'ZCode-B/results/REPLAY_035_ROWS.csv')
 src=read(d/'034_总控验收/paired.csv')
 refs={x['pcm']:x for x in src}
 arms={}
 for x in a+b:
  if 'fold' in x and (x['step']!='400' or x['model'] not in ('F20adapt','F20P')):continue
  m=x['model'];rec=arms.setdefault(m,{})
  if not x['group'].startswith('S'):continue
  k=x['pcm'];assert k not in rec and x['id']==refs[k]['id'] and x['group']==refs[k]['speaker']
  top=x.get('cand1',x.get('top'));hit=int(truth(top)==truth(x['id']));act=x.get('new',x.get('action'))
  assert hit==int(x.get('equiv',x.get('hit'))) and int(x['exact'])==int(top==x['id'])
  rec[k]=(hit,int(top==x['id']),int(x['top3']),int(act=='confirm' and hit),int(act=='confirm' and not hit))
 assert all(v.keys()==refs.keys() for v in arms.values())
 out=[]
 for tag in ['all','S01','S02','S03','S04','情绪','科普','节日']:
  keys=[k for k,x in refs.items() if tag in ('all',x['speaker'],x['topic'])]
  for m,v in arms.items():
   z=dict(group=tag,model=m,n=len(keys),**dict(zip(['hit','exact','top3','ok','err'],map(sum,zip(*(v[k] for k in keys))))))
   z.update(gain=sum(v[k][0]>arms['f20000'][k][0] for k in keys),loss=sum(v[k][0]<arms['f20000'][k][0] for k in keys))
   out.append(z)
 dump('metrics.csv',out)
 print((q/'metrics.csv').read_text(encoding='utf-8-sig'))
 for s in ['S01','S02','S03','S04']:
  for arm in ['F20','F20P']:
   log=[json.loads(l) for l in (r/f'ZCode-A/logs/{arm}_{s}_1401.jsonl').open(encoding='utf8')]
   steps=[l for l in log if l['event']=='step']
   assert len(steps)==400
   if arm=='F20':
    mainsteps=steps
   else:
    assert all(a0['batch_digest']==a1['task_batch_digest'] and a1['three_way_asserts']['mismatches']==0 for a0,a1 in zip(mainsteps,steps))
   samp=[x for l in mainsteps for x in l['ordered_samples']]
   if arm=='F20P':samp.extend(dict(x,kind='public') for l in steps for x in l['public_samples'])
   assert len(samp)==(8400 if arm=='F20' else 9200)
   overlap={x['pcm_sha256'] for x in samp}&{x['pcm'] for x in a if x['fold']==s}
   assert not overlap-{x['pcm'] for x in a if x['group']=='public100'}
   assert len(overlap)==(17 if arm=='F20P' else 0)
   print(arm,s,len(samp),collections.Counter(x['kind'] for x in samp))
 path=r/'ZCode-B/results/cloud/run'
 for n in (30000,40000):
  j=json.loads((path/f'e{n}.json').read_text())['metrics']['checkpoint']
  assert j['checkpoint_sha256']==sha(path/f'f{n}.pt')
  log=[json.loads(l) for l in (path/f'f{n}.jsonl').read_text().splitlines() if json.loads(l)['event']=='step']
  assert [x['step'] for x in log]==list(range(n-9999,n+1)) and all(math.isfinite(x['loss']+x['grad_norm']) for x in log)
  print(n,j['edit_distance_sum']/j['ref_char_count'],j['valid_frame_count'])
 old=read(r/'ZCode-D/results/k32_f20000_035.csv');new=read(q/'exact.csv')
 assert len(old)==len(new)==1014 and all(x['pcm_sha256']==y['pcm_sha256'] and y['expected_top_id']==x['expected_top_id'] for x,y in zip(old,new))
 print('mismatch',sum(x['top_match']=='0' for x in old),sum(x['top_match']=='0' for x in new))
 print('expansion',collections.Counter(x['assignment'] for x in read(r/'Harness-B/EXPANSION_SPLIT_035.csv')))
if __name__=='__main__':main()
