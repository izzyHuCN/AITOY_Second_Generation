"""Exploratory after error inspection. Only veto or clarify. No direct answers or actions."""
from replay import *
import re
def competitors(t):
 text=c.v[t]['英文说法'].lower()
 out=set()
 # Global interrupts always compete. Also include generic questions as clarification hypotheses.
 for obj in ['music','a story','the song']:
  for verb in ['play','stop','do not play',"don't play"]:
   out.add(verb+' '+obj)
 out.update(['stop','no','never mind','cancel','stop playing','please stop','stop talking'])
 if re.search(r'tell me|about|when|date|what|who',text):
  for subject in ['the moon','the sun','stars','the sky','the ocean','animals','christmas','halloween','santa','snow','the weather','dinosaurs','my family','my friends']:
   for pre in ['tell me about ','what about ']:
    out.add(pre+subject)
 rival=None
 if 'thank' in text:rival='apology'
 if re.search(r'sorry|apolog',text):rival='thanks'
 if rival:
  for vid,v in c.v.items():
   s=v['英文说法'].lower()
   if re.search(r'sorry|apolog' if rival=='apology' else r'thank',s):out.add(s)
 clean=lambda s:tuple(c.ctcscore.encode(s))
 # Remove the current answer's phrasings from competitors.
 allow={clean(v['英文说法']) for vid,v in c.v.items() if truth(vid)==truth(t)}
 return sorted(x for x in out if clean(x) not in allow)
@torch.inference_mode()
def guard(m,pcm,t):
 lp=api.acoustic_logp(m,pcm)
 texts=[c.v[t]['英文说法']]+competitors(t)
 scores=c.ctcscore.batch_scores(lp,texts,'cpu')[0]/np.array([len(c.ctcscore.encode(x)) for x in texts])
 j=1+np.argmax(scores[1:])
 return float(scores[0]-scores[j]),texts[j],len(texts)-1
if __name__=='__main__':
 arm=sys.argv[1] if len(sys.argv)>1 else "F60"
 assert arm in ('F40','F60')
 reg=api.E23.sets_regression()
 result=[]
 for sp in ['S01','S02','S03','S04']:
  cases={hashlib.sha256(it['pcm'].tobytes()).hexdigest():it for it in api.E27.human_items(sp)+reg}
  m=load((o if arm=='F60' else d/'036/ZCode-A')/f'runs/{arm}_{sp}_1401_s400.pt')
  for x in read(o/f'{arm}-{sp}.csv'):
   if x['group_gate']!='confirm' or x['group']=='public100':continue
   it=cases[x['pcm']]
   gap,alt,n=guard(m,it['pcm'],x['cand1'])
   result.append(dict(group='target' if x['group']==sp else x['group'],fold=sp,pcm=x['pcm'],id=x['id'],top=x['cand1'],contrast=alt,margin=gap,size=n,hit=int(x['equiv']),old=x['new'],decision='clarify' if gap<.4 else 'confirm'))
 save('guard.csv' if arm=='F60' else 'guard40.csv',result)
 for group in ['target','oos50','user_orig','user_para']:
  rs=[x for x in result if x['group']==group]
  print(group,collections.Counter((x['decision'],x['hit']) for x in rs),len({x['pcm'] for x in rs if x['decision']=='confirm' and not x['hit']}),[x['id'] for x in rs if not x['hit'] and x['decision']=='confirm'][:12])
