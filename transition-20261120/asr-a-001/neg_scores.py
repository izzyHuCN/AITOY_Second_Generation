import sys,json
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"english"))
from holiday_dialogue import HolidayDialogue
from media_names import score_title,title_key,normalize
rows=json.loads((ROOT/"transition-20261120/en-match-018/eval/after_match018.json").read_text(encoding="utf-8"))["rows"]
d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
for row in rows:
 if row["kind"] not in ("holdout_negative","non_speech"):continue
 q=normalize(row["raw"])
 # strip command words similarly to lookup would be complex; just score full and all suffixes
 best=[]
 for e in d.media_names.entries:
  s=max(score_title(q,a,False) for a in e["aliases"])
  best.append((s,e["id"],e["call_name"]))
 best.sort(reverse=True)
 print(row["kind"],repr(row["raw"]),"TOP",round(best[0][0],3),best[0][1],best[0][2],"2nd",round(best[1][0],3))
