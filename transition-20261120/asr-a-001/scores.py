import sys,json
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"english"))
from holiday_dialogue import HolidayDialogue
from media_names import score_title,title_key
d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
for q in ["honta canifuia","hone califonnia","hunaeu califonnia","hotel califonnia","de lito match grow","a fair tree"]:
 rows=[]
 for e in d.media_names.entries:
  s=max(score_title(q,a,False) for a in e["aliases"])
  rows.append((s,e["id"],e["call_name"]))
 rows.sort(reverse=True)
 print("\n",q)
 for r in rows[:5]: print(round(r[0],3),r[1],r[2])
