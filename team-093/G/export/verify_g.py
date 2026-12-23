# -*- coding: utf-8 -*-
"""Independent verification of G deliverables (re-runnable).
Run: python -B 093/G/export/verify_g.py
Checks format, ids, word limits, keyword-in-question, domain, uniqueness, batch
consistency with input.csv, scene/priority coverage, and writes validation.json.
"""
import csv, re, sys, io, json, hashlib, collections
from pathlib import Path

G = Path(__file__).resolve().parents[1]
D0 = G.parents[1]
E = G / "export"
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

FIELDS = ["id", "question", "answer", "intent", "domain", "scene", "root", "keyword"]
WORD_RE = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?")
def words(s): return WORD_RE.findall(s)
def norm(s): return " ".join(re.findall(r"[a-z0-9]+", s.lower().replace("'", "").replace(chr(8217), "")))

def load(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
checks = []
def ck(name, ok, detail=""):
    checks.append(dict(check=name, ok=bool(ok), detail=str(detail)))
    return ok

inp = E / "input.csv"
raw = inp.read_bytes()
ck("no_bom_utf8", not raw.startswith(b"\xef\xbb\xbf"), "plain UTF-8")
new = load(inp)
ck("columns_exact", list(new[0].keys()) == FIELDS, list(new[0].keys()))
ck("row_count_650", len(new) == 650, len(new))
ck("ids_sequence", [r["id"] for r in new] == [f"L093{i:04d}" for i in range(1, 651)])
ck("domain_life_emotion", all(r["domain"] == "生活与情绪" for r in new))
for col in ("question", "answer", "intent"):
    vals = [norm(r[col]) if col != "intent" else r[col].strip() for r in new]
    ck(f"unique_{col}", len(set(vals)) == len(vals), len(set(vals)))
qwc = [len(words(r["question"])) for r in new]
awc = [len(words(r["answer"])) for r in new]
ck("q_words_2_11", all(2 <= n <= 11 for n in qwc), f"min {min(qwc)} max {max(qwc)}")
ck("a_words_5_14", all(5 <= n <= 14 for n in awc), f"min {min(awc)} max {max(awc)}")
ck("keyword_in_question", all(r["keyword"].lower() in norm(r["question"]).split() for r in new),
   sum(1 for r in new if r["keyword"].lower() not in norm(r["question"]).split()))
ck("root_single_common_word", all(re.fullmatch(r"[a-z]+", r["root"]) for r in new))
scenes = collections.Counter(r["scene"] for r in new)
ck("scenes_ge_25", len(scenes) >= 25, len(scenes))
cov = load(E / "coverage.csv")
ck("coverage_26_rows", len(cov) == 26 and sum(int(c["actual_count"]) for c in cov) == 650,
   sum(int(c["actual_count"]) for c in cov))
ck("coverage_actual_matches_scenes", all(int(c["actual_count"]) == scenes.get(c["scene"], 0) for c in cov))
# batch files consistent
batch_files = sorted((E / "batches").glob("batch*.csv"))
ck("batch_13_files", len(batch_files) == 13, len(batch_files))
bt = []
for bf in batch_files:
    br = load(bf)
    ck(f"{bf.name}_50_rows", len(br) == 50, len(br))
    bt.extend(br)
ck("batches_equal_input", bt == new, len(bt))
ck("rejected_nonempty", len(load(E / "rejected.csv")) > 0, len(load(E / "rejected.csv")))
ck("near_diff_nonempty", len(load(E / "near_diff_pairs.csv")) > 0, len(load(E / "near_diff_pairs.csv")))
ck("near_review_all_650", len(load(E / "near_review_all.csv")) == 650, len(load(E / "near_review_all.csv")))
# banned capability phrases in answers / question
txt = " ".join(r["answer"].lower() for r in new)
for bad in ["internet", "google", "online", "gps", "i can see", "remember your family", "secret"]:
    ck(f"no_{bad.replace(' ', '_')}", bad not in txt, txt.count(bad))
qmark = sum(1 for r in new if r["answer"].rstrip().endswith("?"))
ck("answers_no_followup_question", qmark == 0, qmark)
# input hashes
old_sha = sha(D0 / "092" / "content" / "combined.csv")
ck("092_combined_sha_unchanged", old_sha == "1d7e0085039431d082d477d68aa0b524605e4354b9cc5f72306ba1b44961b206", old_sha)

failed = [c for c in checks if not c["ok"]]
summary = dict(
    rows=len(new), batches=len(batch_files), scenes=len(scenes), roots=len({r["root"] for r in new}),
    q_words=dict(sorted(collections.Counter(qwc).items())),
    a_words=dict(sorted(collections.Counter(awc).items())),
    q_prefer_2_8=int(sum(1 for n in qwc if 2 <= n <= 8)), q_9_11=int(sum(1 for n in qwc if 9 <= n <= 11)),
    a_prefer_5_12=int(sum(1 for n in awc if 5 <= n <= 12)), a_13_14=int(sum(1 for n in awc if 13 <= n <= 14)),
    scene_counts=dict(scenes),
    input_sha256=hashlib.sha256(raw).hexdigest(),
    coverage_sha256=sha(E / "coverage.csv"), rejected_rows=len(load(E / "rejected.csv")),
    near_diff_pairs=len(load(E / "near_diff_pairs.csv")),
    checks_total=len(checks), checks_failed=len(failed),
    failed=failed,
)
(E / "validation.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
print("checks", len(checks), "failed", len(failed))
for f in failed: print("FAIL", f)
print(json.dumps({k: v for k, v in summary.items() if k not in ("scene_counts", "failed")}, ensure_ascii=False))
sys.exit(1 if failed else 0)
