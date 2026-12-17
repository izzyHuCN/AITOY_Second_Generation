from pathlib import Path as P
import csv,re,json,collections,hashlib,sys
out=P(__file__).resolve().parent
root=next(x for x in out.parents if x.name=='Second_Generation')
repo=root/'public-handoff-2000'
def read(p):return list(csv.DictReader((repo/p).open(encoding='utf-8-sig')))
def save(p,a):
 with (repo/p).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,list(a[0]),lineterminator='\n');w.writeheader();w.writerows(a)
freq={r.rsplit(' ',1)[0]:i for i,r in enumerate((root/'en_50k_014_reference.txt').read_text(encoding='utf8').splitlines(),1)}
ref=json.loads((out/'refs.json').read_text())
base=read('corpus/base.csv')
def tok(s):return re.findall('[a-z0-9]+',s.lower().replace("'","").replace("’",""))
old=collections.Counter(t for r in base for t in set(tok(r['question'])))
seen={tuple(tok(r['question'])):r['id'] for r in base}
a=[];words=[];intents=[];counts=collections.Counter();issues=0
for i,line in enumerate((out/'dialogue.txt').read_text(encoding='utf8').splitlines(),1):
 h,y,*qs=line.split('|');g=h.split()[0];w=h.split()[-1]
 topic='holiday' if i<=20 else 'life' if i<=110 else 'science'
 tag=g if topic=='holiday' else 'EM' if topic=='life' else 'SC'
 counts[tag]+=1;t='%s-%03d'%(tag,100+counts[tag])
 dom=h.split()[-2]
 if i>110:
  dom=({'geo':'geography','fresh':'rivers','earth':'water','nature':'geology','rock':'geology','soil':'geology','ocean':'ocean','body':'body','sound':'hearing','eye':'vision','animal':'animals','life':'plants','physics':'physics','energy':'energy','electric':'electricity','computer':'computers','math':'geometry','num':'numbers'})[g]
  if w=='chain':dom='ecology'
  if w in ('ramp','wheel','wheels','lever'):dom='machines'
  if w in ('pitch','sound'):dom='sound'
  if w in ('bend','mirror'):dom='optics'
 wid=f'W{i:04d}';terms=collections.Counter(k for q in qs for k in set(tok(q)))
 if topic=='science' and w in ['mountain','valley','plain','continent','island','coast']:g='land'
 src=ref.get(g,'original') if topic!='life' else 'original'
 if len(tok(y))>14:print('long answer',t,y)
 for q in qs:
  k=f'V{1001+len(a):04d}'
  if not q.endswith(('.','?','!')):q+='?'
  key=tuple(tok(q))
  if key in seen or len(key)>12:print('fix',i,seen.get(key),k,q);issues+=1
  seen[key]=k
  a.append(dict(id=k,topic=topic,intent=t,parent='',question=q,answer=y,word_ids=wid,domain=dom,source=src,status='pending'))
 if not freq.get(w) or not terms[w]:print('anchor',i,w,freq.get(w),terms[w])
 words.append(dict(word_id=wid,topic=topic,domain=dom,word=w,parent_word={'CH':'christmas','HW':'halloween','EM':{'feelings':'feel','friends':'friend','routine':'day','family':'home','greeting':'hello','pets':'pet','name':'hello','school':'school','sports':'play'}.get(dom,'play'),'SC':{'rivers':'water','ocean':'water','water':'water','geology':'earth','hearing':'body','vision':'body','animals':'animal','plants':'plant','ecology':'food','optics':'light','machines':'move','physics':'move','electricity':'energy','computers':'computer','geometry':'shape','numbers':'count'}.get(dom,dom)}.get(tag),spoken_evidence=f"OpenSubtitles EN 2018 rank {freq.get(w,'outside 50000')}",child_scene=a[-5]['question'],product_gap=f"{t} | base DF {old[w]} | new group DF {terms[w]}",source='https://github.com/hermitdave/FrequencyWords/blob/master/content/2018/en/en_50k.txt',status='pending'))
 intents.append(dict(intent=t,topic=topic,domain=dom,word=w,first_id=a[-5]['id'],last_id=k,question=a[-5]['question'],answer=y))
print(len(a),len(intents),counts,len(set(x['word'] for x in words)),sum(old[x['word']]==0 for x in words),sum(freq.get(x['word'],100000)<=5000 for x in words))
if issues:sys.exit(1)
save('corpus/words.csv',words);save('corpus/additions.csv',a);save('knowledge/new_intents.csv',intents)
save('corpus/recording_2000.csv',base+[{k:r[k] for k in base[0]} for r in a])
with (repo/'corpus/recording_2000.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for r in base+a:print(json.dumps(dict(r,stage='base' if r in base else 'recording_candidate'),ensure_ascii=False),file=f)
print('sha',hashlib.sha256((repo/'corpus/recording_2000.csv').read_bytes()).hexdigest())
