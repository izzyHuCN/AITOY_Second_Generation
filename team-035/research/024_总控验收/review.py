from pathlib import Path as P
import csv,json,collections,hashlib
q=P(__file__).resolve().parent;d=q.parent;r=d/'024';z=r/'ZCode-A'
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
logs=lambda p:list(map(json.loads,p.open(encoding='utf-8-sig')))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def dump(file,rows):
 with (q/file).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def review():
 a=d/'023/Harness-A';b=P('<USER_HOME>/Downloads/review023.json')
 if not b.exists():b=q/'review023.json'
 answers=json.loads(b.read_text(encoding='utf-8-sig'))
 known={x['sha256'] for x in read(d/'020_总控验收/human12.csv')}
 sample={x['blind_id']:x for x in read(a/'BLIND_KEY.csv') if x['wav_sha256'] not in known}
 assert set(sample)=={x['blind_id'] for x in answers} and len(answers)==len(sample)==20
 out=[]
 for x in answers:
  k=x['blind_id'];y=sample[k];assert x['sha']==y['wav_sha256']==sha(a/'blind'/(k+'.wav'))
  out.append(dict(**x,id=y['source_id'],sp=y['speaker'],flags=y['audio_flags'],stratum=y['hard_stratum'],status='content_only' if x['judgment']=='内容一致且完整' else 'hold'))
 print(collections.Counter((x['sp'],x['status']) for x in out))
 print(collections.Counter((x['flags'],x['status']) for x in out))
 print([x['id'] for x in out if x['status']=='hold'])
 dump('human20.csv',out)
 if b.parent!=q:(q/'review023.json').write_bytes(b.read_bytes())
def receipts():
 for role,file in [('Harness-A','SHA256SUMS'),('Harness-C','HASHES.sha256'),('ZCode-B','MANIFEST.json'),('ZCode-A','DONE.json')]:
  root=r/role;s=(root/file).read_text(encoding='utf-8-sig')
  items={x['path']:x['sha256'] for x in json.loads(s)['files' if role=='ZCode-B' else 'outputs']} if file.endswith('.json') else {l[66:]:l[:64] for l in s.splitlines() if l}
  bad=[k for k,h in items.items() if not (root/k).is_file() or sha(root/k)!=h]
  print(role,len(items),len(bad),bad[:6])
if __name__=='__main__':review();receipts()
