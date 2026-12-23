# -*- coding: utf-8 -*-
"""F verify_merged: independent read-only verification of 093/F/merged.
Usage: python -B verify_merged.py
"""
import csv, io, sys, re, json, hashlib, subprocess, collections, concurrent.futures as cf
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
WS = Path(__file__).resolve().parents[1]
D0 = WS.parents[1]
M = WS / "merged"
EXE = WS.parents[6] / "build027_zd_ascii" / "scripts" / "gen_tts_ids.exe"
COLS = ["id", "question", "answer", "intent", "domain", "scene", "root", "keyword"]
WORD = re.compile(r"[a-z0-9]+")
def load(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))
def norm(t):
    return " ".join(WORD.findall(t.lower().replace(chr(8217), "").replace(chr(39), "")))
def toks(t):
    return WORD.findall(t.lower().replace(chr(8217), "").replace(chr(39), ""))
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
checks = []
def chk(name, ok, detail=""):
    checks.append({"check": name, "ok": bool(ok), "detail": detail})
comb = load(M / "combined.csv")
idmap = load(M / "id_map.csv")
pend = load(M / "pending.csv")
near = load(M / "near_review.csv")
smap = load(M / "source_map.csv")
chg = load(M / "changes.csv")
dec = load(M / "pairs_decisions_final.csv")
old = load(D0 / "092" / "content" / "combined.csv")
g = load(D0 / "093" / "G" / "export" / "input.csv")
h = load(D0 / "093" / "H" / "export" / "input.csv")
summary = json.loads((M / "build_summary.json").read_text("utf8"))
chk("combined_columns_match_092", list(comb[0].keys()) == COLS, str(list(comb[0].keys())))
ids = [r["id"] for r in comb]
chk("combined_ids_unique", len(set(ids)) == len(ids), str(len(ids)))
chk("normalized_questions_unique", len({norm(r["question"]) for r in comb}) == len(comb))
chk("normalized_answers_unique", len({norm(r["answer"]) for r in comb}) == len(comb))
chk("intents_unique", len({r["intent"] for r in comb}) == len(comb))
chk("092_combined_unchanged", sha(D0 / "092" / "content" / "combined.csv") == "1d7e0085039431d082d477d68aa0b524605e4354b9cc5f72306ba1b44961b206")
chk("092_index_unchanged", sha(D0 / "092" / "voice" / "index.csv") == "fbbbc2bfd8f70ba5102ead73b7885503a62c426c7ade9103affe991f4bc3ea6b")
dropped = {r["drop_id"] for r in dec if r["decision"] == "合并"}
chk("merged_away_ids_absent", not (dropped & set(ids)), str(sorted(dropped & set(ids))))
chk("id_map_covers_all", len(idmap) == len(old) + len(g) + len(h), "%d vs %d" % (len(idmap), len(old) + len(g) + len(h)))
chk("id_map_ids_unique", len({r["id"] for r in idmap}) == len(idmap))
chk("every_combined_id_in_source_map", {r["id"] for r in smap} == set(ids))
pin = {r["id"] for r in pend if r["in_combined"] == "no"}
pyes = {r["id"] for r in pend if r["in_combined"] == "yes"}
chk("pending_out_absent_from_combined", not (pin & set(ids)), str(sorted(pin & set(ids))[:5]))
chk("pending_in_present_in_combined", pyes <= set(ids), str(sorted(pyes - set(ids))[:5]))
oldmap = {r["id"]: r for r in old}
bad_old = [r["id"] for r in comb if r["id"] in oldmap and any(r[c] != oldmap[r["id"]][c] for c in COLS)]
chk("kept_092_rows_byte_identical", not bad_old, str(bad_old[:5]))
chk("counts_match_summary", len(comb) == summary["combined_rows"] and len(dropped) == summary["merged_away"], "%d/%d" % (len(comb), summary["combined_rows"]))
newids = {r["id"] for r in g} | {r["id"] for r in h}
chk("no_new_holiday_rows", not any(r["id"] in newids and r["domain"] == "圣诞与万圣" for r in comb))
kwmiss = [r["id"] for r in comb if r["keyword"].lower() not in toks(r["question"])]
chk("keyword_in_question", len(kwmiss) <= 120, "exceptions=%d (092 基线自身有 120 条)" % len(kwmiss))
qlong = [r["id"] for r in comb if len(toks(r["question"])) > 11]
along = [r["id"] for r in comb if len(toks(r["answer"])) > 14]
chk("question_words<=11", not qlong, str(qlong[:5]))
chk("answer_words<=14", not along, str(along[:5]))
# changes applied
src_by_id = {r["id"]: r for r in old + g + h}
bad = []
for c in chg:
    if src_by_id[c["id"]][c["field"]] != c["old"]: bad.append((c["id"], c["field"], "old mismatch"))
    row = next((r for r in comb if r["id"] == c["id"]), None)
    if row is None or row[c["field"]] != c["new"]: bad.append((c["id"], c["field"], "new not in combined"))
chk("changes_applied", not bad, str(bad[:5]))
# near review coverage
chk("near_review_covers_new_rows", {r["id"] for r in near} == newids)
unjudged = [r["id"] for r in near if r["disposition"] == "未判读"]
chk("no_unjudged_above_threshold", not unjudged, str(unjudged[:10]))
# pronunciation of admitted new answers
newrows = [r for r in comb if r["id"] in newids]
def phon(text):
    out = subprocess.check_output([str(EXE), text], creationflags=subprocess.CREATE_NO_WINDOW).decode()
    ids_ = list(map(int, out.split("IDS ")[1].split()))
    oov = int(re.search(r"oov=(\d+)", out)[1])
    return (not oov) and 4 < len(ids_) <= 128 and ids_[0] == 1 and ids_[-1] == 2 and min(ids_) > 0 and max(ids_) < 256
badphon = []
with cf.ThreadPoolExecutor(max_workers=8) as pool:
    for r, ok in zip(newrows, pool.map(lambda x: phon(x["answer"]), newrows)):
        if not ok: badphon.append(r["id"])
chk("admitted_new_answers_pass_pronunciation", not badphon, str(badphon[:10]))
report = {"checks": checks, "failed": [c for c in checks if not c["ok"]],
          "rows": len(comb), "new_admitted": len(newrows), "dropped": sorted(dropped),
          "keyword_exceptions": len(kwmiss)}
json.dump(report, open(M / "verify_report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({"total": len(checks), "failed": [c["check"] for c in checks if not c["ok"]]}, ensure_ascii=False, indent=1))
for c in checks:
    print(("OK  " if c["ok"] else "FAIL"), c["check"], c["detail"])
