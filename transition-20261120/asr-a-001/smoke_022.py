import sys
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"english"))
from holiday_dialogue import HolidayDialogue
from media_names import catalog_number,catalog_number_repair
print([(q,catalog_number(q),catalog_number_repair(q)) for q in ["story to","stary to","story two","track a tin","sorry to"]])
d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
for q in ["story to","play stary to","story two","track a tin","play honta canifuia"]:
 d.clear();r=d.route(q,input_mode="asr_final");print(q,r.get("decision"),r.get("requires_confirmation"),r.get("story_id") or r.get("music_id"),[x.get("id") for x in (r.get("proposed_media") or [])])
