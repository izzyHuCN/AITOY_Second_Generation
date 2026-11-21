import json,sys
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation")
sys.path.insert(0,str(ROOT/"transition-20261120/asr-a-001/variant022"))
sys.path.insert(1,str(ROOT/"english"))
from holiday_dialogue import HolidayDialogue
from media_names import catalog_number_repair,catalog_number
print("repairs",[(q,catalog_number(q),catalog_number_repair(q)) for q in ["story to","stary to","play stary to","story two","story tomorrow","track a tin","sorry to","story number to","play story to"]])
d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
for q in ["story to","play stary to","story two","track a tin","play honta canifuia","play hotel california"]:
 d.clear();r=d.route(q,input_mode="asr_final");print(q,"->",r.get("decision"),r.get("action"),r.get("story_id") or r.get("music_id"),r.get("requires_confirmation"),r.get("number_repaired"),[x.get("id") for x in (r.get("proposed_media") or [])])
 if r.get("requires_confirmation"):
  d.clear();rr=d.route("yes",50,input_mode="asr_final");print("  yes ->",rr.get("decision"),rr.get("action"),rr.get("story_id") or rr.get("music_id"))
