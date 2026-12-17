from pathlib import Path as P
import hashlib,json,csv
q=P(__file__).resolve().parent;d=q.parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
if __name__=='__main__':
 for role,file in zip(['Harness-A','Harness-C','Harness-D','ZCode-B'],['SHA256SUMS','HASHES.sha256','CHECKSUMS.sha256','MANIFEST.json']):
  root=d/'021'/role;src=(root/file).read_text(encoding='utf-8-sig')
  items=json.loads(src)['files'] if file.endswith('json') else [dict(path=l[66:],sha256=l[:64]) for l in src.splitlines() if l.strip()]
  bad=[x['path'] for x in items if not (root/x['path']).is_file() or sha(root/x['path'])!=x['sha256']]
  print(role,len(items),bad[:5],len(bad))
 for name in ['metrics','events']:assert sha(d/f'020_总控验收/{name}.csv')==sha(d/f'021/Harness-C/repro_{name}.csv')
 rows=read(d/'021/Harness-C/PUBLIC_DEV_100.csv')
 assert len(set(x['sha256'] for x in rows))==len(rows)==100 and all(sha(P(x['file']))==x['sha256'] for x in rows)
 print('dev speakers',len({x['speaker'] for x in rows}))
