from pathlib import Path
import json,csv,sys,re,wave,torch,numpy as np,collections
q=Path(__file__).resolve().parent;d=q.parent;h=d/'033/Harness-A'
sys.path.insert(0,str(d/'032/ZCode-A'))
import logp_interface32 as api
sys.path.insert(0,str(d/'012-output/Harness-C/matcher'))
from matcher import Library,Matcher,norm,words
torch.set_num_threads(1)
lib=Library();matcher=Matcher('top3_dedup_context',library=lib)
wmap={x['pcm_sha256']:x['text'] for x in map(json.loads,(h/'whisper_blind_800.jsonl').open(encoding='utf8'))}
rows=list(csv.DictReader((q/'paired.csv').open(encoding='utf-8-sig')))
def identity(k):
 return (lib.by_id[k]['intent'],lib.by_id[k]['answer']) if k in lib.by_id else None
def wer(t,y):
 a,b=words(t),words(y);v=list(range(len(b)+1))
 for i,u in enumerate(a,1):
  z=[i]
  for j,c in enumerate(b,1):z.append(min(v[j]+1,z[-1]+1,v[j-1]+(u!=c)))
  v=z
 return v[-1],len(a)
with (q/'same_match.csv').open('w',encoding='utf-8-sig',newline='') as f:
 writer=csv.writer(f);writer.writerow(['fold','pcm','id','system','text','candidate','action','hit','exact','wer_edits','words'])
 for s in ['S01','S02','S03','S04']:
  m,ck=api.load_x1(d/f'032/ZCode-A/runs/C_{s}_1401_s400.pt')
  for x in rows:
   if x['speaker']!=s:continue
   k=x['pcm']
   with wave.open(str(h/'blind_audio'/f'{k}.wav')) as a:pcm=np.frombuffer(a.readframes(a.getnframes()),dtype='<i2').copy()
   lp=api.acoustic_logp(m,pcm)
   for name,t in [('C_free',api.core.ctcscore.greedy(lp)),('whisper',wmap[k])]:
    dec=matcher.decide(t,None,context_v_id=None,context_age_turns=0)
    v=dec['target_v_id'];hit=int(identity(v)==identity(x['id']))
    if name=='whisper':assert hit==int(x['whisper'])
    writer.writerow([s,k,x['id'],name,t,v,dec['action'],hit,int(v==x['id']),*wer(lib.by_id[x['id']]['text'],t)])
  f.flush();print(s,flush=True)
res=list(csv.DictReader((q/'same_match.csv').open(encoding='utf-8-sig')))
for name in ['C_free','whisper']:
 b=[x for x in res if x['system']==name]
 print(name,len(b),sum(int(x['hit']) for x in b),sum(int(x['exact']) for x in b),sum(int(x['wer_edits']) for x in b)/sum(int(x['words']) for x in b))
