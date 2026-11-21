import sys, json
sys.path.insert(0, r"C:\AITOY_NEW\Second_Generation\english")
from media_names import MediaNames, score_title
from router import normalize
LIB = r"C:\AITOY_NEW\Second_Generation\production_library\user-test-011"
doc = json.load(open(LIB + r"\common\system\media_names.json", encoding="utf8"))
cat = json.load(open(LIB + r"\common\catalog.json", encoding="utf8"))["stories"]
mn = MediaNames(doc, {x["story_id"] for x in cat}, {e["id"] for e in doc["entries"] if e["kind"] == "music"})
for q in ["hone califonnia", "blay home tow california", "hunta canifuia", "de lito match grow",
          "a game with me", "sacker with me", "the nightale", "a fair tree", "hotel califonnia"]:
    rows = sorted(((max(score_title(q, a, False) for a in e["aliases"]), e["id"], e["call_name"]) for e in mn.entries), reverse=True)[:3]
    print("%-28r" % q, " | ".join("%.3f %s %s" % r for r in rows))