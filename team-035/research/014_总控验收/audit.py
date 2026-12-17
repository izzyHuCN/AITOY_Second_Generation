from pathlib import Path as P
import sys,json,hashlib,csv,collections
D=P(__file__).resolve().parents[1]; A=D/'013/ZCode-A/trainpkg_v3'
sys.path.insert(0,str(D/'zcode-analysis-011'))
from adapter11 import FrozenAdapter,torch,P7
torch.set_num_threads(2)
ad=FrozenAdapter()
v={r['编号']:(r['意图'],r['英文回答']) for r in csv.DictReader((D.parent/'新版1000句审阅稿.csv').open(encoding='utf-8-sig'))}
sp=json.loads((A/'datasets/split_200.json').read_text(encoding='utf8'))
data=[(k,r['v_id'],r['audio_path']) for k in ['dev40','train160'] for r in sp[k]]
data += [('first011',r['item_id'],r['audio_path']) for r in map(json.loads,(D/'012-output/Harness-C/first100.jsonl').read_text(encoding='utf-8-sig').splitlines())]
data += [('dev98',r['item_id'],r['wav']) for r in map(json.loads,(D/'zcode-training-010/BATCH_009_V2.jsonl').read_text(encoding='utf-8-sig').splitlines()) if r['role']=='dev']
with (P(__file__).parent/'audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow('model,set,id,top,exact,equiv,top3,decision,margin'.split(','))
 for m in ['t1401','t1402','c1401','c1402','X1']:
  ad.model,_=P7.load_ctc(ad.ctc_path if m=='X1' else D/'014/ZCode-A/trainpkg_v4/runs'/(m+'_s200.pt'),ad.device)
  for k,t,p in data:
   if k not in ('first011','dev40'):continue
   z=ad.transcribe(p,topk=3);ts=[r['tid'] for r in z['ranked']]
   w.writerow([m,k,t,ts[0],int(ts[0]==t),int(v[t]==v[ts[0]]),int(v[t] in [v[x] for x in ts]),z['decision'],z['margin']])
   f.flush()
  print(m,'done',flush=True)
