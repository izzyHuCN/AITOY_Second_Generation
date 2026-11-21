import sys
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"english"))
from holiday_dialogue import HolidayDialogue
d=HolidayDialogue()
for q in ["stary to","play stary to","story to","story number to"]:
 d.clear();r=d.route(q,0,input_mode="asr_final");print(q,r.get("decision"),r.get("story_id"),[x.get("id") for x in (r.get("proposed_media") or [])])
