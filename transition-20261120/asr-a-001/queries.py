import sys,json
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation");sys.path.insert(0,str(ROOT/"english"))
import media_names
rows=json.loads((ROOT/"transition-20261120/en-match-018/eval/after_match018.json").read_text(encoding="utf-8"))["rows"]
from holiday_dialogue import HolidayDialogue
d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
seen=[]
orig=media_names.score_title
def wrap(query,alias,bare):
    seen.append((query,bare));return orig(query,alias,bare)
media_names.score_title=wrap
for row in rows:
    seen.clear();d.clear()
    try:d.route(row["raw"],input_mode="asr_final")
    except Exception as e:print("ERR",row["raw"],e)
    q=seen[0][0] if seen else None;bare=seen[0][1] if seen else None
    if not q:continue
    rank=[]
    for e in d.media_names.entries:
        s=max(orig(q,a,bare) for a in e["aliases"]);rank.append((s,e["id"],e["call_name"]))
    rank.sort(reverse=True)
    print(row["kind"],repr(row["raw"]),"Q",repr(q),"bare",bare,"TOP",round(rank[0][0],3),rank[0][1],"2nd",round(rank[1][0],3),rank[1][1])
