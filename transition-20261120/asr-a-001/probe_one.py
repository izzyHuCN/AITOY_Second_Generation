import json,sys
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"english"))
from holiday_dialogue import HolidayDialogue
d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
for t in ["story one","track one","play the peach boy","play hone califonnia","yes"]:
 d.clear();r=d.route(t,input_mode="asr_final");print("\n",t);print(json.dumps(r,ensure_ascii=False,default=str)[:1800])
