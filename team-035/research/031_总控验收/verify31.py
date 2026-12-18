from pathlib import Path
import hashlib,statistics,csv,collections,re,json,wave,math
q=Path(__file__).resolve().parent;d=q.parent;r=d/'031';z=r/'ZCode-A'
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
def dump(n,a):
 with (q/n).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=a[0]);w.writeheader();w.writerows(a)
def verify():
 rows=[]
 for p in sorted(r.iterdir()):
  if not p.is_dir():continue
  for l in (p/'SHA256SUMS').read_text(encoding='utf-8-sig').splitlines():
   if not l:continue
   h,n=l.split(maxsplit=1);f=p/n.lstrip('*')
   assert f.resolve().is_relative_to(p)
   with f.open('rb') as file:ok=hashlib.file_digest(file,'sha256').hexdigest()==h
   rows.append(dict(role=p.name,item=n,match=int(ok)))
 print('hashes',len(rows),collections.Counter(x['role'] for x in rows),[x for x in rows if not x['match']][:4]);dump('hash_check.csv',rows)
 voices=read(r/'Harness-B/LOCAL_TRAIN_CANDIDATES_031.csv')
 lib={x['编号']:x for x in read(d.parent/'新版1000句审阅稿.csv')}
 groups=collections.defaultdict(set)
 for x in voices:
  assert lib[x['target_id']]['英文说法']==x['transcript']
  with wave.open(str(d/x['audio_path'])) as f:
   assert f.getframerate()==16000 and f.getsampwidth()==2 and f.getnchannels()==1
   assert hashlib.sha256(f.readframes(f.getnframes())).hexdigest()==x['pcm_sha256']
  groups[x['target_id']].add(x['voice_id'])
 assert len(groups)==1000 and min(map(len,groups.values()))==3 and len({x['pcm_sha256'] for x in voices})==3000
 for name,subset in [('pass_only',[x for x in voices if x['qc_status']=='pass']),('no_tail',[x for x in voices if 'abrupt_ending_suspect' not in x['qc_notes']]),('tail_hold',[x for x in voices if 'abrupt_ending_suspect' in x['qc_notes']])]:
  print(name,len(subset),len({x['target_id'] for x in subset}),round(sum(float(x['duration_s']) for x in subset)/3600,3));dump(name+'.csv',subset)
 for fn in ['FULL_SLIDE_ROWS','FULL_ROWS']:
  a=read(r/f'ZCode-C/out/{fn}.csv')
  assert len(a)==len({x['pcm_sha256'] for x in a})==1014
  print(fn,[sum(int(x[f'w{k}_greedy_match']) for x in a) for k in (8,16,32)])
 public=read(z/'PUBLIC_MANIFEST_EXT_031.csv')
 print('public',len(public),list(public[0]))
def pairs():
 out=[];logs=[]
 for s in ['S01','S02','S03','S04']:
  for suf,part in [(s,'target'),('regression','reg')]:
   a={x['pcm_sha256']:x for x in read(d/f'028/ZCode-A/eval28/STRESS28_022F_{s}_1401_{part}.csv')}
   b=read(z/f'EVAL31_BAL_{s}_1401_{suf}.csv')
   assert len(a)==len(b) and set(a)==set(x['pcm_sha256'] for x in b)
   for x in b:
    y=a[x['pcm_sha256']];assert y['id']==x['id'] and x['set']==y['set']
    h=int(y['ref_equiv']=='1');i=int(x['equiv']=='1')
    out.append(dict(fold=s,group=x['set'],id=x['id'],pcm=x['pcm_sha256'],A=h,B=i,gain=int(i>h),loss=int(i<h),Ae=int(y['ref_exact']=='1'),Be=int(x['exact']=='1'),Aok=h*int(y['ref_new']=='confirm'),Bok=i*int(x['new']=='confirm'),Aerr=(1-h)*int(y['ref_new']=='confirm'),Berr=(1-i)*int(x['new']=='confirm')))
  samples=[x for l in (z/f'logs/BAL_{s}_1401.jsonl').open(encoding='utf8') for x in json.loads(l).get('ordered_samples',[])]
  assert len(samples)==8400 and not {x['pcm_sha256'] for x in samples}&{x['pcm'] for x in out if x['fold']==s}
  for sp in sorted({x['speaker'] for x in samples if x['kind'] in ['old','new']}):
   assert sp!=s
   cnt=collections.Counter(x['pcm_sha256'] for x in samples if x['kind'] in ['old','new'] and x['speaker']==sp)
   logs.append(dict(fold=s,speaker=sp,unique=len(cnt),draws=sum(cnt.values()),peak=max(cnt.values())))
 dump('speaker.csv',logs);print('peak',max(logs,key=lambda x:x['peak']))
 dump('pairs.csv',out);summary=[]
 for group in ['all4']+sorted(set(x['group'] for x in out)):
  a=[x for x in out if (x['group'].startswith('S') if group=='all4' else x['group']==group)]
  t=dict(group=group,rows=len(a),pcm=len({x['pcm'] for x in a}),**{k:sum(x[k] for x in a) for k in list(a[0])[4:]});summary.append(t)
 dump('totals.csv',summary);print((q/'totals.csv').read_text(encoding='utf-8-sig'))
 g,l=summary[0]['gain'],summary[0]['loss'];print('nominal',2*sum(math.comb(g+l,i) for i in range(min(g,l)+1))/2**(g+l))
if __name__=='__main__':pairs();verify()
