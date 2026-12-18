from pathlib import Path as P
import json,csv,collections,hashlib
files=list(P("016").glob("*/DONE.json"))+[P(x) for x in ['013/Harness-A/DONE_ZCD_FILTER_20261213.json','013/ZCode-B/core/DONE.json','013/ZCode-C/admission/DONE.json','013/ZCode-D/DONE.json']]
import os,re
out=P(__file__).resolve().parent
os.chdir(out.parent)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:list(csv.DictReader(open(p,encoding='utf-8-sig')))
for f in files:
 d=json.loads(f.read_text(encoding='utf-8-sig'));rows=d.get('files',d.get('outputs'))
 if rows is None:rows=[dict(path=x[66:],sha256=x[:64]) for x in (f.parent/'HASHES.sha256').read_text(encoding='utf-8-sig').splitlines() if x]
 if isinstance(rows,dict):rows=[dict(v,path=v.get("path",k)) for k,v in rows.items()]
 bad=[r['path'] for r in rows if not (f.parent/r['path']).is_file() or sha(f.parent/r['path'])!=r.get('sha256')]
 print(f,len(rows),len(bad),bad[:3])
for m in ['m1401','m1402']:
 a=[r for r in read(out/'audit.csv') if r['model']==m]
 z={(r['set'],r['id']):r for r in read('016/ZCode-A/EVAL6_'+m+'_s200.csv')}
 print(m,len(a),sum(z[dict(dev40='diag40',first011='f011',dev98='hist98')[r['set']],r['id']]['top1_tid']!=r['top'] for r in a))
 ev=list(map(json.loads,open('016/Harness-C/events/EVENTS_016_'+m+'.jsonl',encoding='utf8')))
 print(collections.Counter((r['action'],r['turn_id'].split(':')[0]) for r in ev),sum(r['playback_allowed'] for r in ev))
v={r['编号']:r for r in read('../新版1000句审阅稿.csv')}
norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
h={r['actual_sha256']:r for r in read('013/Harness-A/data/zcd_filter_20261213/zc_filter.csv') if r['trainable_asr']=='1'}
for k in ['CLOUD_OK','LOCAL_ONLY','BLOCKED']:
 a=list(map(json.loads,open('013/ZCode-C/admission/'+k+'.jsonl',encoding='utf-8-sig')))
 print(k,len(a),len(set(r['sha256'] for r in a)),len(set(r['V'] for r in a if r['V'] in v)),collections.Counter(r['source'] for r in a))
 if k=='LOCAL_ONLY':
  print('mismatch',sum(norm(r['text'])!=norm(v[r['V']]['英文说法']) for r in a if r['V'] in v),collections.Counter(r['V'][:1] for r in a))
 if k=='CLOUD_OK':
  g=[h[r['sha256']] for r in a if r['sha256'] in h and h[r['sha256']]['pcm_sha256']==r['pcm_sha256']]
  print('intersection',len(g),collections.Counter(r['speech_type'] for r in g),len(set(r['speaker_id'] for r in g)))
  with (out/'public.csv').open('w',newline='',encoding='utf-8-sig') as f:
   w=csv.DictWriter(f,fieldnames=['sample_id','actual_sha256','pcm_sha256','speech_type','speaker_id','text'],extrasaction='ignore');w.writeheader();w.writerows(g)

