# -*- coding: utf-8 -*-
import json,sys
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation")
sys.path.insert(0,str(ROOT/"english"))
from holiday_dialogue import HolidayDialogue
CARD=str(ROOT/"production_library/user-test-011")
ab=json.loads((ROOT/"transition-20261120/asr-a-001/model_ab.json").read_text(encoding="utf-8"))
labels=json.loads((ROOT/"transition-20261119/software-program/asr-diagnose/report-001/captures.json").read_text(encoding="utf-8"))["items"]
meta={f'{i["session"]}/{i["file"]}.wav':i for i in labels}
d=HolidayDialogue(CARD,holiday="christmas")
def classify(r):
    if r.get("requires_confirmation"): return "confirm", (r.get("proposed_media") or [{}])[0].get("id")
    if r.get("action") in ("story","music","play"): return "play", r.get("story_id") or r.get("music_id")
    return "reject", r.get("decision")
rows=[]
for c,n in zip(ab["clean"]["rows"],ab["noisy"]["rows"]):
    key="/".join(Path(c["wav"]).parts[-2:])
    lab=meta.get(key,{})
    out={"key":key,"label":lab.get("transcript"),"snr_db":lab.get("snr_db")}
    for tag,text in (("clean",c["text"]),("noisy",n["text"])):
        d.clear();r=d.route(text,input_mode="asr_final")
        a,g=classify(r)
        out[tag]={"text":text,"action":a,"id":g,"decision":r.get("decision"),
                  "repaired":bool(r.get("number_repaired")),
                  "proposed":[x.get("id") for x in (r.get("proposed_media") or [])]}
    rows.append(out)
print(json.dumps({"rows":len(rows),
 "text_changed":sum(x["clean"]["text"]!=x["noisy"]["text"] for x in rows),
 "clean_nonreject":sum(x["clean"]["action"]!="reject" for x in rows),
 "noisy_nonreject":sum(x["noisy"]["action"]!="reject" for x in rows),
 "clean_labels":sum(x["clean"]["text"]==x["label"] for x in rows),
 "noisy_labels":sum(x["noisy"]["text"]==x["label"] for x in rows),
 "noisy_fixed":[x["key"] for x in rows if x["clean"]["action"]=="reject" and x["noisy"]["action"]!="reject"],
 "noisy_broke":[x["key"] for x in rows if x["clean"]["action"]!="reject" and x["noisy"]["action"]=="reject"]},ensure_ascii=False,indent=2))
print("key | label | clean text -> action/id | noisy text -> action/id")
for x in rows:
    print(f'{x["key"]:<60} | {str(x["label"]):<24} | {x["clean"]["text"]!r:<30} {x["clean"]["action"]:<7} {str(x["clean"]["id"])[0:18]:<18} | {x["noisy"]["text"]!r:<30} {x["noisy"]["action"]:<7} {str(x["noisy"]["id"])[0:18]}')
(ROOT/"transition-20261120/asr-a-001/ab_route_022.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
