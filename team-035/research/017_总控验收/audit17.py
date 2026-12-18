from pathlib import Path as P
import json,csv,collections,hashlib,os
files=[P(f) for f in ['017/Harness-A/DONE_MATCH_20261213.json','016/Harness-B/semantic-review/DONE.json','017/Harness-C/DONE.json','016/Harness-D/DONE.json','017/ZCode-A/DONE.json','017/ZCode-B/DONE.json','017/ZCode-C/DONE.json','013/ZCode-D/DONE.json']]
import zipfile,wave,io
out=P(__file__).resolve().parent
os.chdir(out.parent)
sha=lambda b:hashlib.sha256(b).hexdigest()
rd=lambda f:json.loads(f.read_text(encoding='utf-8-sig'))
rows=lambda f:list(map(json.loads,open(f,encoding='utf-8-sig')))
csvr=lambda f:list(csv.DictReader(open(f,encoding='utf-8-sig')))
for f in files:
 d=rd(f)
 if f==files[0]:d=rd(next(f.parent.glob('READY*json')))
 a=d.get('files',d.get('outputs',d.get('artifacts',[])))
 if (f.parent/'HASHES.sha256').exists():a=[dict(path=x[66:],sha256=x[:64]) for x in (f.parent/'HASHES.sha256').read_text().splitlines() if x]
 if isinstance(a,dict):a=[dict(v,path=v.get('path',k)) for k,v in a.items()]
 bad=[x['path'] for x in a if not (f.parent/x['path']).is_file() or sha((f.parent/x['path']).read_bytes())!=x['sha256']]
 print(f,len(a),len(bad),bad[:3],flush=True)
h={r['actual_sha256']:r for r in csvr('016_总控验收/public.csv')}
c={r['sha256']:r for r in rows('013/ZCode-C/admission/CLOUD_OK.jsonl')}
b={r['sha256'] for r in rows('013/ZCode-C/admission/BLOCKED.jsonl')}
pending={r['sha'] for r in csvr('015_总控验收/exclusions.csv') if r['reason']=='pending'}
p=P('013/ZCode-D/017_pkg.zip')
print('zip',sha(p.read_bytes()))
with zipfile.ZipFile(p) as z:
 m=list(map(json.loads,z.read('manifest.jsonl').splitlines()))
 for r in m:
  x=z.read(r['wav']);s=sha(x)
  with wave.open(io.BytesIO(x)) as w:pc=sha(w.readframes(w.getnframes()))
  assert s==r['sha256'] and s not in b and pc==r['pcm_sha256']==h[s]['pcm_sha256']==c[s]['pcm_sha256'] and r['text']==h[s]['text']==c[s]['text']
 for k,v in rd(P('016_总控验收/test17.json'))['files'].items():assert sha(z.read('trainer/'+k))==v
 print('verified',len(m),len(set(r['speaker'] for r in m)),flush=True)
cache={}
a=P('017/ZCode-A')
with (out/'conflicts.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['arm','step','id','sha','pending'])
 for seed in ['1401','1402']:
  for arm in ['p','k']:
   name=arm+seed
   l=[x for x in rows(a/'logs'/(name+'.jsonl')) if x['event']=='step']
   assert [x['step'] for x in l]==list(range(1,201))
   if arm=='p':base=l
   stats=collections.Counter();pub=set();spk=set()
   for x,y in zip(l,base):
    get=lambda x:[r['pcm_sha256'] for r in x['ordered_samples']]
    assert get(x)[:7]+get(x)[9:]==get(y)[:7]+get(y)[9:]
    for r in x['ordered_samples']:
     stats[r['kind']]+=1
     if r['kind'] not in ['synth','public']:continue
     p=r['path']
     if p not in cache:cache[p]=sha(P(p).read_bytes())
     s=cache[p]
     if s in b:w.writerow([name,x['step'],r['id'],s,s in pending]);stats['blocked']+=1
     if r['kind']=='public':pub.add(s);spk.add(h[s]['speaker_id'])
   print(name,stats,len(pub),len(spk),flush=True)
