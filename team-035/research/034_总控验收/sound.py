from audit34 import *
import sys,subprocess,functools
sys.path.insert(0,str(d.parents[1]/'voice-diversity/deps'))
from piper.phonemize_espeak import EspeakPhonemizer
engine=EspeakPhonemizer()
v=sorted(lib)
codes={}
@functools.lru_cache(None)
def encode(s):
 s=s.lower().replace('’',"'")
 a=re.sub('[^a-z]','',s)
 if not a:return ['','']
 p=[p for line in engine.phonemize('en-us',s) for p in line if p.isalpha()]
 b=''.join(codes.setdefault(x,chr(35+len(codes))) for x in p)
 assert len(codes)<90
 return [a,b]
def process(items):
 lines=[code for s in [lib[k]['英文说法'] for k in v]+[x[2] for x in items] for code in encode(s)]
 answers=subprocess.check_output([str(q/'dual.exe')],input='\n'.join(lines)+'\n',text=True).splitlines()
 assert len(items)==len(answers)
 result=[]
 for (pcm,g,t,gold),line in zip(items,answers):
  item=dict(pcm=pcm,group=g,text=t)
  a=line.split()
  for j,method in enumerate(['char','sound','blend']):
   idx,cost,n=a[3*j:3*j+3];pred=v[int(idx)]
   item.update({method:pred,method+'_cost':float(cost),method+'_ties':int(n),method+'_hit':int(gold==truth(pred))})
  result.append(item)
 return result
w={x['pcm_sha256']:x['text'] for x in map(json.loads,(d/'033/Harness-A/whisper_blind_800.jsonl').read_text(encoding='utf8').splitlines())}
ref={x['pcm_sha256']:(x['intent'],(x['answer'] or '').strip()) for x in map(json.loads,(r/'Harness-A/items214_REF.jsonl').read_text(encoding='utf8').splitlines())}
base=read(q/'paired.csv')
for tag in ['whisper','gpu']:
 if tag=='whisper':
  items=[(x['pcm'],'target',w[x['pcm']],truth(x['id'])) for x in base]+[(x['pcm_sha256'],x['set'],x['whisper_text'],ref[x['pcm_sha256']]) for x in read(r/'Harness-A/scores_214_034.csv')]
 else:items=[(x['pcm'],'target' if x['group'].startswith('S') else x['group'],x['free_text'],truth(x['id']) if x['group'].startswith('S') else ref[x['pcm']]) for x in read(q/'replay20.csv')]
 result=process(items);dump('phonetic_'+tag+'.csv',result)
 for g in ['target','user_orig','user_para','negative']:
  b=[x for x in result if x['group']==g or (g=='negative' and x['group'] in ['oos50','public100'])]
  print(tag,g,len(b),[(sum(x[m+'_hit'] for x in b),sum(x[m+'_cost']<=.17 and x[m+'_ties']==1 for x in b),sum(x[m+'_cost']<=.17 and x[m+'_ties']==1 and x[m+'_hit'] for x in b)) for m in ['char','sound','blend']],collections.Counter((x['char_hit'],x['blend_hit']) for x in b))
