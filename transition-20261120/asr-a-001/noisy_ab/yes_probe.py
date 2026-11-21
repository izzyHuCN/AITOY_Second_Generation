import sys
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation")
sys.path.insert(0,str(ROOT/"english"))
from holiday_dialogue import HolidayDialogue
d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
for first,second in [("play hone califonnia","yes"),("play hot tel california","yas"),("play hone califonnia","yas")]:
    d.clear()
    a=d.route(first,input_mode="asr_final")
    b=d.route(second,input_mode="asr_final")
    print(first,"=>",a.get("decision"),"|",second,"=>",b.get("action"),b.get("decision"),b.get("music_id") or b.get("story_id"))
