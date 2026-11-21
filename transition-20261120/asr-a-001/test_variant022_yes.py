import sys
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"transition-20261120/asr-a-001/variant022"));sys.path.insert(1,str(ROOT/"english"))
from holiday_dialogue import HolidayDialogue
d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
for q in ["story to","play stary to"]:
 d.clear();r=d.route(q,input_mode="asr_final");print(q,r.get("decision"),[x.get("id") for x in (r.get("proposed_media") or [])]);rr=d.route("yes",50,input_mode="asr_final");print(" yes",rr.get("decision"),rr.get("action"),rr.get("story_id") or rr.get("music_id"))
