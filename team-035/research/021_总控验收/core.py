import sys,subprocess,io,zipfile,wave
from audit import q as here,sha
sys.path.insert(0,str(here.parent/'020_总控验收'))
from probe import *
from decision21 import decide
lib,lookup=P7.library()
assert len(lib)==len(lookup)==1000
cfg=json.loads((d/'zcode-analysis-011/PIPELINE.json').read_text())
def write(file,rows):
 with (here/file).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def negative(text):
 s=text.lower().strip(' .!?')
 tail=re.sub(r"^i(?:'m| am| feel| was| get) (?:feeling )?",'',s)
 root=re.sub(r'^(so|a bit|pretty|really|very|all) ','',tail)
 return sorted({i+t for i in ["i'm not ","i am not ","i don't feel "] for t in [tail,root]})
def contrast(lp,t,score):
 phrases=negative(v[t]['英文说法'])
 raw=ctcscore.batch_scores(lp,phrases,'cpu')[0]
 return score-max(float(s)/len(ctcscore.encode(y)) for s,y in zip(raw,phrases))
def action(lp,t,u,m,p,g,score):
 tag=decide(v[t],v[u],m,p,g)
 gap=None
 if tag=='neutral_check':
  gap=contrast(lp,t,score)
  if gap>.50 and re.match(r'^i feel ',v[t]['英文说法'],re.I) and not re.search(r"\b(no|not|never|don't)\b",ctcscore.greedy(lp)):return tag,'confirm',gap
 return tag,tag,gap
def score_one(lp):
 raw=ctcscore.batch_scores(lp,lib,'cpu')[0]
 score=raw/lens
 i,j=np.argsort(score)[::-1][:2];t,u=lookup[lib[i]],lookup[lib[j]]
 m=float(score[i]-score[j]);p=float(raw[i])/len(lp)
 ids=lp.argmax(-1).unique_consecutive();ids=ids[ids!=0]
 free=-float(torch.nn.functional.ctc_loss(lp[:,None,:],ids,torch.tensor([len(lp)]),torch.tensor([len(ids)]),reduction='sum'))
 g=(free-float(raw[i]))/lens[i]
 tag,new,gap=action(lp,t,u,m,p,g,score[i])
 return dict(t=t,u=u,margin=m,spf=p,regret=g,base=int(m>=.50 and p>=-1.1),old=tag,new=new,gap=gap)
lens=np.array([len(ctcscore.encode(x)) for x in lib],dtype=float)
def forward(model,f):return model(torch.as_tensor(f).T.unsqueeze(0))[0].log_softmax(-1)
def public(models):
 out=[]
 for x in read(d/'021/Harness-C/PUBLIC_DEV_100.csv'):
  assert sha(P(x['file']))==x['sha256']
  buf=subprocess.check_output(['ffmpeg','-v','error','-i',x['file'],'-ar','16000','-ac','1','-f','s16le','-'])
  feat=P7.process(np.frombuffer(buf,dtype='<i2').copy(),cfg)['feat']
  for arm,model in models.items():
   out.append(dict(arm=arm,id=x['id'],speaker=x['speaker'],**score_one(forward(model,feat))))
 write('public.csv',out)
 for key in models:print(key,collections.Counter((x['base'],x['old'],x['new']) for x in out if x['arm']==key),flush=True)
def replay(models):
 out=[];ac={(x['arm'],x['pcm']):float(x['regret']) for x in read(q/'acoustic.csv')}
 for arm,model in models.items():
  for x in read(c/(arm+'_400.csv')):
   k=x['pcm_sha256'];t=x['top1_tid'];u=x['cand2']
   m,p,g=float(x['margin']),float(x['spf']),ac[arm+'_400',k]
   tag=decide(v[t],v[u],m,p,g);new=tag;gap=None
   if tag=='neutral_check':
    with np.load(a/'data/eval_feat32'/(k+'__06ba6c1b4ce7c054.npz')) as z:lp=forward(model,z['f'])
    tag,new,gap=action(lp,t,u,m,p,g,float(x['score1']))
   out.append(dict(arm=arm,pcm=k,old=tag,new=new,gap=gap,candidate=t if new=='confirm' else ''))
 write('events.csv',out)
def weak(models):
 src=P('<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12')
 outer=zipfile.ZipFile(src/'录音.zip')
 out=[]
 for s in ['S04','S02','S03','S01']:
  z=zipfile.ZipFile(src/'33f6e39befa9-5-S01.zip') if s=='S01' else zipfile.ZipFile(io.BytesIO(outer.read(next(x for x in outer.namelist() if x.endswith(s+'.zip')))))
  for x in read(d/'018_录音预审'/('dev.csv' if s=='S04' else 'train_candidate.csv')):
   if x['speaker']!=s:continue
   with wave.open(io.BytesIO(z.read(x['file']))) as w:buf=w.readframes(w.getnframes())
   import hashlib
   assert hashlib.sha256(buf).hexdigest()==x['pcm_sha256']
   pcm=np.frombuffer(buf,dtype='<i2').copy();wide,info=recommend(pcm,cfg,P7)
   if not info['trigger']:continue
   for kind,conf in [('original',cfg),('wide',wide)]:
    feat=P7.process(pcm,conf)['feat']
    for arm,model in models.items():
     pred=score_one(forward(model,feat))
     ok=all(v[pred['t']][k].strip()==v[x['id']][k].strip() for k in ['意图','英文回答'])
     out.append(dict(arm=arm,speaker=s,id=x['id'],kind=kind,hit=int(ok),frames=info['base'],peak=info['peak'],**pred))
  print(s,len(out),flush=True)
  if out:write('weak.csv',out)
if __name__=='__main__':
 with torch.inference_mode():
  models={arm:P7.load_ctc(path(arm,400),'cpu')[0].eval() for arm in ['p1401','p1402']}
  for fn in sys.argv[1:]:globals()[fn](models)
