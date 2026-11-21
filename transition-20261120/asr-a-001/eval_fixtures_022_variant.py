import json,sys
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation")
sys.path.insert(0,str(ROOT/"transition-20261120/asr-a-001/variant022"))
sys.path.insert(1,str(ROOT/"english"))
from holiday_dialogue import HolidayDialogue
SOURCE=ROOT/"transition-20261120/en-match-018/eval/after_match018.json"
rows=json.loads(SOURCE.read_text(encoding="utf-8"))["rows"]
out=[];summary={}
d=HolidayDialogue(str(ROOT/"production_library/user-test-011"),holiday="christmas")
for row in rows:
 d.clear();r=d.route(row["raw"],input_mode="asr_final");decision=r.get("decision")
 if r.get("requires_confirmation"):action="confirm"
 elif r.get("action") in ("story","music"):action="play"
 else:action="reject"
 got=r.get("story_id") or r.get("music_id");proposed=r.get("proposed_media") or []
 if got is None and proposed:got=proposed[0].get("id")
 expected=row.get("expected");kind=row["kind"]
 if expected=="yes":action="not_applicable";ok=True
 elif kind.startswith("holdout_negative") or kind=="non_speech":ok=(action=="reject")
 else:ok=(action in ("play","confirm") and got==expected)
 out.append({"kind":kind,"raw":row["raw"],"expected":expected,"action":action,"decision":decision,"got":got,"ok":ok})
 s=summary.setdefault(kind,{"n":0,"ok":0,"play":0,"confirm":0,"reject":0,"wrong":0});s["n"]+=1;s["ok"]+=int(ok)
 if action in ("play","confirm","reject"):s[action]+=1
 if action in ("play","confirm") and expected and got and got!=expected:s["wrong"]+=1
print(json.dumps(summary,ensure_ascii=False,indent=2))
for x in out:
 if not x["ok"]:print("MISS",x["kind"],repr(x["raw"]),"->",x["action"],x["decision"],x["got"],"expected",x["expected"])
(ROOT/"transition-20261120/asr-a-001/fixtures_022_variant.json").write_text(json.dumps({"summary":summary,"rows":out},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")