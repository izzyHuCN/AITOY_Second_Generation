from audit import *
import subprocess
v=sorted(lib)
def clean(t):return re.sub('[^a-z]','',t.lower())
def rank(text):
 s='\n'.join([clean(lib[k]['英文说法']) for k in v]+[clean(t) for t in text])+'\n'
 return [[int(i) for i in line.split()] for line in subprocess.check_output([str(q/'editcheck.exe')],input=s,text=True).splitlines()]
wh={x['pcm_sha256']:x['text'] for x in map(json.loads,(h/'whisper_blind_800.jsonl').read_text(encoding='utf8').splitlines())}
orig={x['pcm']:x for x in read(q/'edit.csv')}
out=[]
for name,path in [('whisper','paired.csv'),('C_free','same_match.csv'),('gpu_free','gpu_replay.csv')]:
 rows=[x for x in read(q/path) if x.get('system','C_free')=='C_free' and x.get('group','S').startswith('S')]
 assert len(rows)==800
 texts=[wh[x['pcm']] if name=='whisper' else x.get('text',x.get('free_text')) for x in rows]
 predictions=rank(texts);assert len(predictions)==800
 for x,(idx,ties,n,dn),t in zip(rows,predictions,texts):
  k=v[idx];y=orig[x['pcm']]
  if name=='whisper':assert k==y['prediction']
  assert x['id']==y['id']
  out.append(dict(system=name,pcm=x['pcm'],speaker=y['speaker'],id=x['id'],pred=k,ties=ties,empty=int(not clean(t)),same=int(truth(k)==truth(y['id'])),exact=int(k==x['id'])))
 a=out[-800:];print(name,sum(x['same'] for x in a),sum(x['exact'] for x in a),sum(x['ties']>1 for x in a),sum(x['empty'] for x in a),sum(x['ties']==1 and x['same'] for x in a))
dump('same_edit.csv',out)
