from pathlib import Path as P
import json,csv,collections,hashlib,wave
def rows(f):return [json.loads(l) for l in P(f).read_text(encoding='utf-8-sig').splitlines()]
def table(f):return list(csv.DictReader(P(f).open(encoding='utf-8-sig')))
D=P(__file__).resolve().parent.parent
A=D/'014/ZCode-A/trainpkg_v4'
Q=D/'013/ZCode-C/hq'
flags={i['actual_sha256']:('fail' if i['hard_fail']=='True' else 'review' if i['review']=='True' else 'pass') for i in table(Q/'OLD004_FULL_AUDIT.csv')}
g=rows(A/'pubgpu/manifest.jsonl');bad=[];excluded=[];h=set()
for r in g:
 p=P(r['wav'])
 if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=r['sha256_wav16_file']:bad.append(r['id']);continue
 with wave.open(str(p)) as w:sha=hashlib.sha256(w.readframes(w.getnframes())).hexdigest()
 h.add(sha)
 if sha!=r['pcm_sha256']:bad.append(r['id'])
 if flags.get(r['sha256_wav16_file']) in ('fail','review'):excluded.append([r['id'],flags[r['sha256_wav16_file']],r['sha256_wav16_file']])
with (D/'014_总控验收/gpu_exclude.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['id','qc','sha256']);w.writerows(excluded)
print(len(g),len(h),len(bad),bad[:3],collections.Counter(x[1] for x in excluded))
