import json,sys,wave
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"english"))
from engines import Engines
from holiday_dialogue import HolidayDialogue,request_frame
from router import normalize
import hotword_spot
CAP=ROOT/"english/output/asr-captures"
sessions=["89373eaf03bc4c03b85b675aa6999177","a6d3498015fc4992b072389ac40fd09b"]
d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
e=Engines()
rows=[]
for session in sessions:
 for meta_path in sorted((CAP/session).glob("*.json")):
  meta=json.loads(meta_path.read_text(encoding="utf-8"));wav=meta_path.with_suffix(".wav")
  with wave.open(str(wav),"rb") as w:
   assert w.getnchannels()==1 and w.getsampwidth()==2 and w.getframerate()==16000
   pcm=w.readframes(w.getnframes())
  import array
  a=array.array("h");a.frombytes(pcm)
  text,stats=e.asr(a)
  d.clear();base=d.route(text,input_mode="asr_final")
  spoken=normalize(text);core=request_frame(spoken)[0]
  after=hotword_spot.rescue(d,base,spoken,core,e.score_phrase,stats.get("output_frames"))
  rows.append(dict(session=session,file=meta_path.name,meta_raw=meta["raw_greedy_transcript"],asr=text,
   base=base.get("decision"),after=after.get("decision"),action=after.get("action"),
   rescue=after.get("acoustic_rescue"),mode=after.get("rescue_mode"),call=after.get("rescue_call_name"),
   per=after.get("rescue_per_frame"),margin=after.get("rescue_margin"),id=after.get("story_id") or after.get("music_id")))
  print(json.dumps(rows[-1],ensure_ascii=False))
(ROOT/"transition-20261120/asr-a-001/replay_rescue.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
e.close()
