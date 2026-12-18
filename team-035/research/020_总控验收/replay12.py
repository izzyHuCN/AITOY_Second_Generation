from probe import *
ad=FrozenAdapter();base=ad.pipe;out=[]
for arm in ['p1401','p1402']:
 ad.model,_=P7.load_ctc(path(arm,400),ad.device);ad.model.eval()
 for x in read(d/'018/Harness-A/LOCAL_LISTEN_SHORTLIST.csv'):
  audio=str(d/'018/Harness-A'/x['audio_relpath'])
  cfg,info=recommend(P7.read_wav(audio),base,P7)
  row=dict(arm=arm,id=x['id'])
  for tag,conf in [('base',base),('weak',cfg)]:
   ad.pipe=conf
   z=ad.transcribe(audio,topk=3)
   t=z['ranked'][0]['tid']
   row[tag]=t
   row[tag+'_ok']=int(all(v[t][k].strip()==v[x['id']][k].strip() for k in ('意图','英文回答')))
  out.append(row)
  print(*row.values())
dump('replay12.csv',out)
