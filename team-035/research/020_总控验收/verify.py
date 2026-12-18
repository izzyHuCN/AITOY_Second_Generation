from pathlib import Path as P
import csv,json,hashlib,collections,os
files=[P(x) for x in ['020/Harness-C/DONE.json','020/Harness-D/DONE.json','020/ZCode-B/DONE.json','018/ZCode-C/capacity/DONE.json']]
q=P(__file__).resolve().parent;os.chdir(q.parent)
rd=lambda p:json.loads(P(p).read_text(encoding='utf-8-sig'))
read=lambda p:list(csv.DictReader(P(p).open(encoding='utf-8-sig')))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
d=P('018/Harness-A')
f=P('<USER_HOME>/Downloads/review12.json')
r=rd(f);t=read(d/'LOCAL_LISTEN_SHORTLIST.csv')
assert len(t)==len(r)==len({x['id'] for x in r})==12
idx={x['id']:x for x in r}
with (q/'human12.csv').open('w',encoding='utf-8-sig',newline='') as out:
 w=csv.writer(out);w.writerow(['id','speaker','cause','judgment','action','sha256'])
 for x in t:
  y=idx[x['id']];k=y['judgment']
  assert sha(d/x['audio_relpath'])==y['sha']==x['audio_sha256']
  action='quarantine' if k!='内容一致且完整' else ('ctc_recheck' if x['primary_cause']=='frame_insufficient' else 'candidate_after_qc')
  w.writerow([x['id'],x['speaker'],x['primary_cause'],k,action,y['sha']])
(q/'review12.json').write_bytes(f.read_bytes())
print(sha(f),collections.Counter(x['judgment'] for x in r))
for i,p in enumerate(files):
 root=p.parent
 if i<2:xs=[dict(path=l[66:],sha256=l[:64]) for l in (root/('HASHES.sha256' if not i else 'CHECKSUMS.sha256')).read_text(encoding='utf-8-sig').splitlines() if l]
 else:xs=rd(root/'MANIFEST.json')['files'] if i==2 else rd(p)['outputs']
 bad=[x['path'] for x in xs if not (root/x['path']).is_file() or sha(root/x['path'])!=x['sha256']]
 print(p,len(xs),bad[:4],len(bad))
