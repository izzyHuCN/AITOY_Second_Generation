# -*- coding: utf-8 -*-
"""F build_merged: assemble the 093 candidate main table from 092 + G + H.
Read-only on 092/G/H; writes only under 093/F/merged.
Usage: python -B build_merged.py
"""
import csv, io, sys, re, json, collections
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
WS = Path(__file__).resolve().parents[1]
D0 = WS.parents[1]
M = WS / "merged"
M.mkdir(exist_ok=True)
COLS = ["id", "question", "answer", "intent", "domain", "scene", "root", "keyword"]
WORD = re.compile(r"[a-z0-9]+")
def load(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))
def norm(t):
    return " ".join(WORD.findall(t.lower().replace(chr(8217), "").replace(chr(39), "")))
def write(name, cols, rows):
    with open(M / name, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})
old = load(D0 / "092" / "content" / "combined.csv")
g = load(D0 / "093" / "G" / "export" / "input.csv")
h = load(D0 / "093" / "H" / "export" / "input.csv")
hsrc = {r["id"]: r for r in load(D0 / "093" / "H" / "export" / "sources.csv")}
hpend = {r["id"]: r for r in load(D0 / "093" / "H" / "export" / "pending_review.csv")}
dec = load(WS / "work" / "pairs_decisions_final.csv")
AFIX = json.loads((WS / "export" / "answer_fixes.json").read_text("utf8"))
QFIX = json.loads((WS / "export" / "question_fixes.json").read_text("utf8"))
FFIX = json.loads((WS / "export" / "field_fixes.json").read_text("utf8"))
near = {r["id"]: r for r in load(WS / "work" / "near_raw.csv")}
nd_path = WS / "export" / "near_decisions.csv"
ND = {r["id"]: r for r in load(nd_path)} if nd_path.exists() else {}
phon_bad = load(WS / "export" / "phon_bad.csv")
flags = load(WS / "export" / "format_flags.csv")
# ---- pair decisions ----
drop2keep = {r["drop_id"]: r["keep_id"] for r in dec if r["decision"] == "合并"}
pair_pending = [r for r in dec if r["decision"] == "待审"]
# ---- new rows with fixes ----
changes = []
new = []
for tag, rows in (("G", g), ("H", h)):
    for r in rows:
        r = dict(r); r["origin"] = tag
        if r["id"] in QFIX:
            changes.append({"id": r["id"], "field": "question", "old": r["question"], "new": QFIX[r["id"]],
                            "reason": "题面间接引语人称与意图、答案不一致，按意图改写为 they"})
            r["question"] = QFIX[r["id"]]
        if r["id"] in AFIX:
            changes.append({"id": r["id"], "field": "answer", "old": r["answer"], "new": AFIX[r["id"]],
                            "reason": "回答含发音前端未收录词，改写为同义词形以通过读音检查"})
            r["answer"] = AFIX[r["id"]]
        for fld, (o, n) in FFIX.get(r["id"], {}).items():
            assert r[fld] == o, (r["id"], fld, r[fld])
            changes.append({"id": r["id"], "field": fld, "old": o, "new": n,
                            "reason": "与 092 字段惯例对齐（关键词/根词为单个无连字符小写词）"})
            r[fld] = n
        new.append(r)
# ---- pending / rejected new rows ----
pending = {}
rejected = {}
def pend(i, typ, issue, related="", suggest=""):
    if i in rejected: return
    pending.setdefault(i, {"id": i, "issue_type": typ, "issue": issue, "related_id": related, "suggest": suggest})
for i, r in hpend.items():
    pend(i, r["issue_type"], r["issue"], "", "核实来源或改写后并入主表")
for r in phon_bad:
    if r["field"] == "question":
        pend(r["id"], "题面含发音前端未收录词",
             "问题文本含词表未收录词（%s）；回答合成不受影响，若题面需朗读或做音素匹配需人工确认" % r["issue"],
             "", "确认题面是否需要通过读音前端，否则可改写为词表内同义词")
for r in flags:
    if r["src"] == "092": continue
    if "yn_question_non_yn_answer" in r["flags"]:
        pend(r["id"], "是否问句未直接答复", "问题为是否问句，回答未以是/否开头，建议人工确认答法是否合适", "", "补一句直接答复或改写问题")
for i, r in ND.items():
    if r["disposition"] == "候审":
        pend(i, "近邻待审", r["note"], r.get("near_id", ""), "人工确认是否与近邻合并或改写")
    elif r["disposition"] == "淘汰":
        rejected[i] = {"id": i, "reason": r["note"], "near_id": r.get("near_id", "")}
for i in rejected:
    pending.pop(i, None)
# ---- combined ----
kept_old = [r for r in old if r["id"] not in drop2keep]
admitted = [r for r in new if r["id"] not in pending and r["id"] not in rejected]
combined = kept_old + admitted
assert len({r["id"] for r in combined}) == len(combined)
write("combined.csv", COLS, combined)
# ---- id_map ----
idmap = []
for r in old:
    if r["id"] in drop2keep:
        idmap.append({"id": r["id"], "origin": "092", "status": "合并并入", "target_id": drop2keep[r["id"]], "note": "同义合并，见 pairs_decisions_final.csv"})
    else:
        idmap.append({"id": r["id"], "origin": "092", "status": "保留", "target_id": r["id"], "note": ""})
for r in new:
    st = "新增入选"
    note = ""
    if r["id"] in rejected:
        st = "新增淘汰"; note = rejected[r["id"]]["reason"]
    elif r["id"] in pending:
        st = "新增候审"; note = pending[r["id"]]["issue_type"]
    elif r["id"] in AFIX or r["id"] in FFIX or r["id"] in QFIX:
        st = "新增入选（已修正字段）"; note = "见 changes.csv"
    idmap.append({"id": r["id"], "origin": "093-" + r["origin"], "status": st, "target_id": r["id"], "note": note})
write("id_map.csv", ["id", "origin", "status", "target_id", "note"], idmap)
# ---- pending table ----
prow = []
for i, p in pending.items():
    row = next(r for r in new if r["id"] == i)
    prow.append({"id": i, "origin": "093-" + row["origin"], "in_combined": "no", "question": row["question"], "answer": row["answer"],
                 "issue_type": p["issue_type"], "issue": p["issue"], "related_id": p["related_id"], "suggest": p["suggest"]})
for r in pair_pending:
    for i in (r["a_id"], r["b_id"]):
        row = next(x for x in old if x["id"] == i)
        other = r["b_id"] if i == r["a_id"] else r["a_id"]
        prow.append({"id": i, "origin": "092", "in_combined": "yes", "question": row["question"], "answer": row["answer"],
                     "issue_type": "近义待审", "issue": r["reason"], "related_id": other,
                     "suggest": "确认是否同义合并；合并需两答案可互换且不丢独立场景"})
for i, r in rejected.items():
    row = next(x for x in new if x["id"] == i)
    prow.append({"id": i, "origin": "093-" + row["origin"], "in_combined": "no", "question": row["question"], "answer": row["answer"],
                 "issue_type": "新增淘汰", "issue": r["reason"], "related_id": r["near_id"], "suggest": "如需保留请改写为独立意图后重审"})
write("pending.csv", ["id", "origin", "in_combined", "question", "answer", "issue_type", "issue", "related_id", "suggest"], prow)
# ---- near_review ----
nrow = []
for r in new:
    n = near[r["id"]]
    d = ND.get(r["id"])
    extra = ("；另有候审原因：" + pending[r["id"]]["issue_type"]) if r["id"] in pending else ""
    if d:
        disp, note = d["disposition"], d["note"] + extra
    elif r["id"] in rejected:
        disp, note = "淘汰", rejected[r["id"]]["reason"]
    elif float(n["h"]) >= 0.72:
        disp, note = "未判读", "超过复核线但未逐条判读"
    else:
        disp, note = "保留", "低于复核线 0.72，未见同义冲突" + extra
    nrow.append({"id": r["id"], "origin": "093-" + r["origin"], "near_id": n["near_id"], "near_origin": n["near_src"],
                 "h": n["h"], "q_sim": n["q_sim"], "a_sim": n["a_sim"], "j_sim": n["j_sim"], "dim": n["dim"],
                 "threshold": "0.72", "disposition": disp, "note": note,
                 "question": r["question"], "answer": r["answer"], "near_question": n["near_q"], "near_answer": n["near_a"]})
write("near_review.csv", ["id", "origin", "near_id", "near_origin", "h", "q_sim", "a_sim", "j_sim", "dim", "threshold",
                          "disposition", "note", "question", "answer", "near_question", "near_answer"], nrow)
# ---- source map ----
srow = []
for r in combined:
    if r["id"] in {x["id"] for x in old}:
        srow.append({"id": r["id"], "origin": "092", "origin_file": "092/content/combined.csv", "scene": r["scene"], "root": r["root"],
                     "url": "", "verification_level": "", "source_key": ""})
    else:
        o = r["origin"]
        if o == "H":
            s = hsrc.get(r["id"], {})
            srow.append({"id": r["id"], "origin": "093-H", "origin_file": "093/H/export/input.csv", "scene": r["scene"], "root": r["root"],
                         "url": s.get("url", ""), "verification_level": s.get("verification_level", ""), "source_key": s.get("source_key", "")})
        else:
            srow.append({"id": r["id"], "origin": "093-G", "origin_file": "093/G/export/input.csv", "scene": r["scene"], "root": r["root"],
                         "url": "", "verification_level": "", "source_key": ""})
write("source_map.csv", ["id", "origin", "origin_file", "scene", "root", "url", "verification_level", "source_key"], srow)
write("changes.csv", ["id", "field", "old", "new", "reason"], changes)
write("pairs_decisions_final.csv", ["a_id", "b_id", "decision", "keep_id", "drop_id", "answers_interchangeable", "reason", "proposed_question", "proposed_answer", "batch"], dec)
summary = {
    "old_total": len(old),
    "old_kept": len(kept_old),
    "merged_away": len(drop2keep),
    "old_rewritten": 0,
    "new_total": len(new),
    "new_admitted": len(admitted),
    "new_pending": len(pending),
    "new_rejected": len(rejected),
    "combined_rows": len(combined),
    "net_vs_7000": len(combined) - 7000,
    "admitted_G": sum(1 for r in admitted if r["origin"] == "G"),
    "admitted_H": sum(1 for r in admitted if r["origin"] == "H"),
    "pending_G": sum(1 for r in new if r["origin"] == "G" and r["id"] in pending),
    "pending_H": sum(1 for r in new if r["origin"] == "H" and r["id"] in pending),
    "changes": len(changes),
    "pair_decisions": dict(collections.Counter(r["decision"] for r in dec)),
    "near_unjudged_ge_072": sum(1 for r in nrow if r["disposition"] == "未判读"),
}
json.dump(summary, open(M / "build_summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(summary, ensure_ascii=False, indent=1))
