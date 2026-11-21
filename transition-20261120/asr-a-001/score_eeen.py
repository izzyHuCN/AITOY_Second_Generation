import json,sys,wave,array
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"english"))
from engines import Engines
import hotword_spot as hs
CAP=ROOT/"english/output/asr-captures/89373eaf03bc4c03b85b675aa6999177"
e=Engines()
for stem in ["utterance_0007_generation_6"]:
 with wave.open(str(CAP/(stem+".wav")),"rb") as w:a=array.array("h");a.frombytes(w.readframes(w.getnframes()))
 text,st=e.asr(a);print(repr(text),st["output_frames"])
 for n in [1,2,7,10,11,17,18,19,81]:
  ph=f"track {hs.number_word(n)}";sc=e.score_phrase(ph);print(n,hs.number_word(n),sc,"per",None if not sc else round(sc[0]/st["output_frames"],3))
e.close()
