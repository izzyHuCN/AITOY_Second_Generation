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
import sys,torch,numpy as np
sys.path[:0]=[str(d/'027_总控验收'),str(d/'027/ZCode-A'),str(d/'032/ZCode-A'),str(d/'032_总控验收/public33')]
from screen27 import coarse,names
import logp_interface32 as api
import model_x1
c=api.core
torch.set_num_threads(1)
def load(step):
 p=d/('034' if step==20000 else '035')/f'ZCode-B/results/cloud/run/f{step}.pt'
 m=model_x1.CTCNet();m.load_state_dict(torch.load(p,map_location='cpu',weights_only=True)['model']);m.eval();return m
@torch.inference_mode()
def score(m,pcm):
 lp=api.acoustic_logp(m,pcm)
 order,_=coarse(lp.numpy());keep=order[:32]
 raw=c.ctcscore.batch_scores(lp,[c.lib[i] for i in keep],'cpu')[0].astype(float)
 L=c.lens[keep];v=raw/L;i,j=np.argsort(-v)[:2]
 t,u=names[keep[i]],names[keep[j]]
 ids=lp.argmax(-1).unique_consecutive();ids=ids[ids!=0]
 free=-float(torch.nn.functional.ctc_loss(lp[:,None,:],ids,torch.tensor([len(lp)]),torch.tensor([len(ids)]),reduction='sum'))
 _,act,_=c.action(lp,t,u,float(v[i]-v[j]),float(raw[i]/len(lp)),float((free-raw[i])/L[i]),float(v[i]))
 return t,act
def wav(p):
 with wave.open(str(p)) as f:
  assert (f.getframerate(),f.getnchannels(),f.getsampwidth())==(16000,1,2)
  return f.readframes(f.getnframes())
if __name__=='__main__':
 hist={x['item_id']:x for x in map(json.loads,(d/'zcode-training-010/BATCH_009_V2.jsonl').read_text(encoding='utf8').splitlines())}
 models={i:load(i) for i in [20000,30000,40000]}
 out=[]
 for x in read(mic/'MIC12_PREDICTIONS_035.csv'):
  k=x['source_id'];n=x['trial_no'];pcm=wav(mic/'audio'/f'{n}_1.wav')
  meta=json.loads((mic/f'meta/{n}_1.json').read_text())
  assert pcm==(mic/'audio'/f'{n}_1.raw16k.pcm').read_bytes() and len(pcm)==192000 and hashlib.sha256(pcm).hexdigest()==x['pcm_sha256']==meta['pcm_sha256']
  assert not any(meta['board_meta'][f] for f in ['read_errors','clipped','dropped_frames'])
  old=hist.get(k);assert not old or old['text']==lib[k]['英文说法']
  for method,b in [('board_mic',pcm),('historic',wav(old['wav']) if old and Path(old['wav']).exists() else None)]:
   if not b:continue
   row=dict(trial=n,source=method,id=k,text=lib[k]['英文说法'])
   for step,m in models.items():
    t,act=score(m,np.frombuffer(b,dtype='<i2').copy())
    if step==20000 and method=='board_mic':assert (x['candidate_id'],x['action'])==(t,act)
    row['top'+str(step)]=t;row['ok'+str(step)]=int(truth(t)==truth(k));row['act'+str(step)]=act
   out.append(row)
 dump('mic_comparison.csv',out)
 for src in ['board_mic','historic']:
  b=[x for x in out if x['source']==src]
  for step in map(str,models):print(src,step,len(b),sum(x['ok'+step] for x in b),[x['trial'] for x in b if not x['ok'+step]],collections.Counter(x['ok'+step] for x in b if x['act'+step]=='confirm'))
