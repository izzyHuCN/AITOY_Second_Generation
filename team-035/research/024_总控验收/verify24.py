from review import *
import torch
trial=logs(q/'runner/logs/parity20.jsonl')[1:]
log=logs(z/'logs/C250_S04_1401.jsonl')[1:]
base=logs(d/'020/Codex/cached/redo/p1401.jsonl')[1:]
assert len(trial)==20 and len(log)==len(base)==400
assert all(x[k]==y[k] for x,y in zip(trial,log) for k in ['weight_sha256','loss','ordered_samples','frames_by_source'])
hold={x['id'] for x in read(q/'human20.csv') if x['status']=='hold'}
pcm={x['pcm_sha256']:x['id'] for x in read(d/'018_录音预审/train_candidate.csv') if x['id'] in hold}
held={x['pcm_sha256'] for x in read(d/'018_录音预审/dev.csv')}
cnt=collections.Counter()
for a,b in zip(log,base):
 ids=[x['pcm_sha256'] for x in a['ordered_samples']]
 assert len(ids)==21 and ids==[x['pcm_sha256'] for x in b['ordered_samples']] and not held.intersection(ids)
 cnt.update(pcm[t] for t in ids if t in pcm)
print('hold exposure',cnt)
lib={x['编号']:(x['意图'],x['英文回答'].strip()) for x in read(d.parent/'新版1000句审阅稿.csv')}
ref={x['pcm_sha256']:x for x in read(d/'023/ZCode-A/EVAL23_022F_S04_1401.csv')}
assert set(ref)==held
for step in [200,400]:
 ck=z/f'runs/C250_S04_1401_s{step}.pt'
 state=torch.load(ck,map_location='cpu',weights_only=True)['model']
 h=hashlib.sha256()
 for k in sorted(state):h.update(k.encode());h.update(state[k].numpy().tobytes())
 assert h.hexdigest()==log[step-1]['weight_sha256']
 filehash=sha(ck);rows=read(z/('EVAL24_C250_S04_1401'+('_200' if step==200 else '')+'.csv'))
 assert len(rows)==len(held)==200 and {x['pcm_sha256'] for x in rows}==held
 cases=[]
 for x in rows:
  assert x['model_file_sha256']==filehash and x['weight_sha256']==h.hexdigest()
  old=ref[x['pcm_sha256']]
  assert old['id']==x['id'] and int(x['equiv'])==int(lib[x['id']]==lib[x['cand1']]) and int(x['exact'])==int(x['id']==x['cand1'])
  assert int(x['top3'])==int(any(lib[x['id']]==lib[x['cand'+str(t)]] for t in range(1,4)))
  cases.append(dict(id=x['id'],hold=int(x['id'] in hold),f=int(old['equiv']),c=int(x['equiv']),old=old['new'],new=x['new'],pred=x['cand1']))
 print(step,collections.Counter((x['f'],x['c']) for x in cases),collections.Counter((x['new'],x['c']) for x in cases),[(x['id'],x['pred']) for x in cases if x['new']=='confirm' and not x['c']])
 dump('paired'+str(step)+'.csv',cases)
for arm in ['022F','C250']:
 rows=read(z/f'EVAL24_{arm}_S04_1401_r24.csv')
 print(arm,collections.Counter(x['set'] for x in rows),collections.Counter(x['set'] for x in rows if x['new']=='confirm'))
