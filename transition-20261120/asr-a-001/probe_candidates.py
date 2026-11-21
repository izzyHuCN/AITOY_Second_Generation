import json,sys,wave,array
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"english"))
from engines import Engines
from holiday_dialogue import HolidayDialogue,request_frame
from router import normalize
import hotword_spot as hs
from media_names import score_title
CAP=ROOT/"english/output/asr-captures/89373eaf03bc4c03b85b675aa6999177"
e=Engines();d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
targets={"utterance_0001_generation_1":"stary w","utterance_0005_generation_6":"track aeion","utterance_0006_generation_6":"track a tin","utterance_0011_generation_8":"honta","utterance_0002_generation_1":"story w"}
for stem,label in targets.items():
 meta=json.loads((CAP/(stem+".json")).read_text());wav=CAP/(stem+".wav")
 with wave.open(str(wav),"rb") as w:a=array.array("h");a.frombytes(w.readframes(w.getnframes()))
 text,stats=e.asr(a);frames=stats.get("output_frames");d.clear();base=d.route(text,input_mode="asr_final")
 spoken=normalize(text);core=request_frame(spoken)[0]
 print("\n==",label,"asr",repr(text),"frames",frames,"base",base.get("decision"))
 print("number_frame",hs.number_frame(spoken),"request",hs.request(core))
 if hs.number_frame(spoken):
  kind,head=hs.number_frame(spoken);body=hs._number_body(spoken);print("body",repr(body))
  for n in range(1,100):
   ts=hs._body_similarity(body,hs.number_word(n))
   if ts>=.45:
    ph=hs._phrase(head+" "+hs.number_word(n));sc=e.score_phrase(ph);print(" cand",n,repr(ph),"text",round(ts,3),"score",None if not sc else [round(x,2) for x in sc])
 if hs.request(core):
  kh,body=hs.request(core);print("title body",repr(body))
  rows=[]
  for entry in d.media_names.entries:
   if kh!="any" and entry["kind"]!=kh:continue
   ph=hs._phrase(hs._prefix(spoken)+entry["call_name"]);sc=e.score_phrase(ph)
   if sc:
    ts=max(score_title(body,a,False) for a in entry["aliases"])
    rows.append((ts,entry["kind"],entry["id"],entry["call_name"],ph,sc))
  rows.sort(reverse=True)
  for row in rows[:6]:print(" trow",row[1],row[2],repr(row[3]),"text",round(row[0],3),"score",[round(x,2) for x in row[5]])
e.close()
