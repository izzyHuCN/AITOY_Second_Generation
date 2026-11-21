import json,sys,wave,array
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"english"))
from engines import Engines
from holiday_dialogue import HolidayDialogue
from router import normalize
import hotword_spot as hs
CAP=ROOT/"english/output/asr-captures/89373eaf03bc4c03b85b675aa6999177"
e=Engines();d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
for stem in ["utterance_0001_generation_1","utterance_0002_generation_1"]:
 meta=json.loads((CAP/(stem+".json")).read_text());wav=CAP/(stem+".wav")
 with wave.open(str(wav),"rb") as w:a=array.array("h");a.frombytes(w.readframes(w.getnframes()))
 text,stats=e.asr(a);spoken=normalize(text);g=e.score_phrase(hs._phrase(spoken))
 print(stem,repr(text),"frames",stats["output_frames"],"greedy_span",g)
 for n in (1,2):
  ph=hs._phrase("story "+hs.number_word(n));print(ph,e.score_phrase(ph))
e.close()
