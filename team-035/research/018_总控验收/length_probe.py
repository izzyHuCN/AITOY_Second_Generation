from pathlib import Path as P
import sys,csv,torch,numpy as np,json,collections,math
q=P(__file__).resolve().parent
d=q.parent;a=d/'018/ZCode-A'
sys.path.insert(0,str(d/'zcode-analysis-011'))
from adapter11 import P7,ctcscore
torch.set_num_threads(1)
v={r['编号']:r for r in csv.DictReader((d.parent/'新版1000句审阅稿.csv').open(encoding='utf-8-sig'))}
lib,ref=P7.library()
lens={ref[x]:len(ctcscore.encode(x)) for x in lib}
with (q/'length.csv').open('w',encoding='utf-8-sig',newline='') as f,torch.inference_mode():
 w=csv.writer(f);w.writerow('model,set,pcm,orig,sqrt,expected,adaptive,top,alt,frames,estimate,base_length,gate,otherrisk'.split(','))
 for m in ['p1401','p1402','k1401','k1402']:
  model,_=P7.load_ctc(a/'runs'/('final2_'+m+'_s200.pt'),'cpu')
  model.eval()
  for r in csv.DictReader((a/f'EVAL18_final2_{m}.csv').open(encoding='utf-8-sig')):
   path=a/'data/eval_feat'/(r['pcm_sha256']+'__'+r['pipeline_hash']+'.npz')
   with np.load(path) as data:x=torch.from_numpy(data['f'].astype(np.float32))
   p=model(x.T.unsqueeze(0))[0].softmax(-1)[:,1:]
   n=float(p.sum()-(p[1:]*p[:-1]).sum())
   opts=[(r[f'cand{i}'],float(r[f'cand{i}_score'])) for i in range(1,11) if r[f'cand{i}'] and math.isfinite(float(r[f'cand{i}_score']))]
   orig=opts[0][0]
   sqrt=max(opts,key=lambda z:z[1]*math.sqrt(lens[z[0]]))[0]
   def score(z):
    k,s=z
    return s-abs(lens[k]-n)/max(1,n)
   alt=max(opts,key=score)[0]
   gate=r['decision']=='accept' and float(r['margin'])>=.5
   def ok(k):return int(v[k]['意图']==r['ref_intent'] and v[k]['英文回答']==r['ref_answer'])
   w.writerow([m,r['set'],r['pcm_sha256'],ok(orig),ok(sqrt),ok(alt),ok(orig if gate else alt),orig,alt,len(p),round(n,2),lens[orig],int(gate),int(v[alt]['意图']!=v[orig]['意图'])]);f.flush()
  print(m,flush=True)
