"""Offline wall-clock turn latency. All timestamps in ms on ONE timebase."""
import csv,math,statistics,sys,collections
def stats(xs):
 xs=sorted(xs)
 return dict(n=len(xs),p50=round(statistics.median(xs),3),p95=round(xs[math.ceil(.95*len(xs))-1],3),maximum=round(max(xs),3))
def report(rows):
 bins=collections.defaultdict(lambda:collections.defaultdict(list));seen=set()
 for x in rows:
  key=(x['platform'],x['model'],x['run'],x['turn'])
  if key in seen:raise ValueError(('duplicate',key))
  seen.add(key)
  group=(x['platform'],x['model'],x['route'],x['start_mode'])
  g=bins[group]
  g['failure'].append(int(x['status']!='ok'))
  if x['status']!='ok':continue
  start,end,vad,asr,matched,audio=ts=[float(x[k]) for k in ['speech_start','speech_end','endpoint','asr_done','match_done','meaningful_audio']]
  if not all(map(math.isfinite,ts)) or end<=start or vad<end or asr<start or matched<max(vad,asr) or audio<matched:raise ValueError(('timing',key))
  g['endpoint_ms'].append(vad-end)
  g['asr_after_endpoint_ms'].append(max(0,asr-vad))
  g['match_after_both_ms'].append(matched-max(vad,asr))
  g['playback_ms'].append(audio-matched)
  g['total_ms'].append(audio-end)
  g['over_1000'].append(int(audio-end>1000))
 return {k:{m:(sum(x) if m in ('failure','over_1000') else stats(x)) for m,x in v.items()} for k,v in bins.items()}
if __name__=='__main__':
 if len(sys.argv)==1:
  r=dict(platform='mock',model='a',run='1',turn='1',route='confirm',start_mode='warm',status='ok',speech_start=0,speech_end=2000,endpoint=2250,asr_done=2200,match_done=2300,meaningful_audio=2500)
  a=next(iter(report([r,dict(r,turn='2',status='timeout')]).values()))
  assert a['failure']==1 and a['total_ms']['p95']==500 and a['asr_after_endpoint_ms']['p50']==0
  for bad in [[r,r],[dict(r,endpoint=1900)],[dict(r,meaningful_audio='nan')]]:
   try:report(bad)
   except ValueError:continue
   raise AssertionError(bad)
  print('synthetic checks passed')
 else:
  for group,data in report(csv.DictReader(open(sys.argv[1],encoding='utf-8-sig'))).items():print(group,data)
