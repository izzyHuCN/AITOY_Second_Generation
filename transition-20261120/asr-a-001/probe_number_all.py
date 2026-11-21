import json,sys,wave,array
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"english"))
from engines import Engines
from holiday_dialogue import HolidayDialogue,request_frame
from router import normalize
import hotword_spot as hs
CAP=ROOT/"english/output/asr-captures/89373eaf03bc4c03b85b675aa6999177"
e=Engines();d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
for stem in ["utterance_0001_generation_1","utterance_0002_generation_1","utterance_0005_generation_6","utterance_0006_generation_6","utterance_0007_generation_6"]:
 meta=json.loads((CAP/(stem+".json")).read_text());wav=CAP/(stem+".wav")
 with wave.open(str(wav),"rb") as w:a=array.array("h");a.frombytes(w.readframes(w.getnframes()))
 text,stats=e.asr(a);spoken=normalize(text);nf=hs.number_frame(spoken)
 print("\n==",stem,"asr",repr(text),"frames",stats.get("output_frames"),"nf",nf)
 if not nf: continue
 kind,head=nf;body=hs._number_body(spoken);rows=[]
 for n in range(1,100):
  ph=hs._phrase(head+" "+hs.number_word(n));sc=e.score_phrase(ph)
  if sc: rows.append((sc[0]/max(1,stats["output_frames"]),n,hs.number_word(n),sc))
 rows.sort(reverse=True)
 print("top acoustic:",[(round(r[0],3),r[1],r[2],r[3][1],r[3][2]) for r in rows[:8]])
 print("text-sim:",[(n,round(hs._body_similarity(body,hs.number_word(n)),3)) for n in range(1,100) if hs._body_similarity(body,hs.number_word(n))>=0.3][:10])
e.close()
