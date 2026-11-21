import json,sys,wave,array
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"english"))
from engines import Engines
from holiday_dialogue import HolidayDialogue,request_frame
from router import normalize
import hotword_spot as hs
CAP=ROOT/"english/output/asr-captures/89373eaf03bc4c03b85b675aa6999177"
e=Engines();d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
for stem in ["utterance_0005_generation_6","utterance_0006_generation_6"]:
 meta=json.loads((CAP/(stem+".json")).read_text());wav=CAP/(stem+".wav")
 with wave.open(str(wav),"rb") as w:a=array.array("h");a.frombytes(w.readframes(w.getnframes()))
 text,stats=e.asr(a);spoken=normalize(text);g=e.score_phrase(hs._phrase(spoken));frames=stats["output_frames"]
 print("\n==",stem,repr(text),"frames",frames,"greedy",g)
 rows=[]
 for idx,ident in enumerate(d.media_order["music"],1):
  ph=hs._phrase("track "+hs.number_word(idx));sc=e.score_phrase(ph)
  if sc: rows.append((sc[0],idx,hs.number_word(idx),ident,sc[1],sc[2]))
 rows.sort(reverse=True)
 for r in rows[:8]: print(round(r[0],2),r[1],r[2],r[3],(r[4],r[5]),"per",round(r[0]/frames,3))
e.close()
