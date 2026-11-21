# -*- coding: utf-8 -*-
import json,sys
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation")
sys.path.insert(0,str(ROOT/"english"))
from holiday_dialogue import HolidayDialogue
CARD=str(ROOT/"production_library/user-test-011")
SOURCE=ROOT/"transition-20261120/en-match-018/eval/after_match018.json"
rows=json.loads(SOURCE.read_text(encoding="utf-8"))["rows"]
out=[]; summary={}
d=HolidayDialogue(CARD,holiday="christmas")
for row in rows:
    d.clear()
    r=d.route(row["raw"],input_mode="asr_final")
    decision=r.get("decision")
    if r.get("requires_confirmation"): action="confirm"
    elif r.get("action") in ("story","music"): action="play"
    else: action="reject"
    got=r.get("story_id") or r.get("music_id")
    proposed=r.get("proposed_media") or []
    if got is None and proposed: got=proposed[0].get("id")
    expected=row.get("expected")
    kind=row["kind"]
    if expected=="yes": action="not_applicable"; ok=True
    elif kind.startswith("holdout_negative") or kind=="non_speech": ok=(action=="reject")
    else: ok=(action in ("play","confirm") and got==expected)
    out.append({"kind":kind,"raw":row["raw"],"reference":row.get("reference"),"expected":expected,"action":action,"decision":decision,"got":got,"text":(r.get("text") or "")[:120],"ok":ok})
    s=summary.setdefault(kind,{"n":0,"ok":0,"play":0,"confirm":0,"reject":0,"wrong":0})
    s["n"]+=1;s["ok"]+=int(ok)
    if action in ("play","confirm","reject"): s[action]+=1
    if action in ("play","confirm") and expected and got and got!=expected:s["wrong"]+=1
(ROOT/"transition-20261120/asr-a-001/fixtures_021.json").write_text(json.dumps({"summary":summary,"rows":out},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
for x in out:
    if not x["ok"]:print("MISS",x["kind"],repr(x["raw"]),"->",x["action"],x["decision"],x["got"],"expected",x["expected"])
