import json,sys,wave,array
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"english"))
from engines import Engines
from holiday_dialogue import HolidayDialogue
CAP=ROOT/"english/output/asr-captures"
sessions=["89373eaf03bc4c03b85b675aa6999177","a6d3498015fc4992b072389ac40fd09b"]
d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
e=Engines();rows=[]
for session in sessions:
 for meta_path in sorted((CAP/session).glob("*.json")):
  wav=meta_path.with_suffix(".wav")
  with wave.open(str(wav),"rb") as w:
   pcm=w.readframes(w.getnframes())
  a=array.array("h");a.frombytes(pcm)
  text,stats=e.asr(a)
  d.clear();r=d.route(text,input_mode="asr_final")
  proposed=[x.get("id") for x in (r.get("proposed_media") or [])]
  rows.append(dict(file=meta_path.name,asr=text,action=r.get("action"),decision=r.get("decision"),
   requires=bool(r.get("requires_confirmation")),id=r.get("story_id") or r.get("music_id"),
   proposed=proposed,repaired=bool(r.get("number_repaired"))))
  print(json.dumps(rows[-1],ensure_ascii=False))
(ROOT/"transition-20261120/asr-a-001/replay_route_022.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
e.close()
