"""Recompute EVAL33 aggregation letter fields from existing ROWS csv without rerunning models.
Fixes earlier metrics() bug that summed total frames (letter_frames) as letter count."""
import csv
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
FOLDS = ("S02", "S04")
STEPS = (100, 200, 400)
MODELS = ("narrow32C", "wide33")


def metrics(rows):
    def eq(v):
        return str(v) == "1"
    actions = Counter(str(x["new"]) for x in rows)
    frames = sum(x["Tlog"] for x in rows)
    letters = sum(x["letter_letters"] for x in rows)
    nonblank = sum(x["letter_nonblank"] for x in rows)
    space = sum(x["letter_space"] for x in rows)
    utt_letter = sum(x["utts_with_letter"] for x in rows)
    return {
        "n": len(rows), "exact": sum(eq(x["exact"]) for x in rows),
        "equiv": sum(eq(x["equiv"]) for x in rows), "top3": sum(eq(x["top3"]) for x in rows),
        "confirm": actions.get("confirm", 0),
        "confirm_ok": sum(x["new"] == "confirm" and eq(x["equiv"]) for x in rows),
        "confirm_err": sum(x["new"] == "confirm" and str(x["equiv"]) == "0" for x in rows),
        "confirm_err_q": sum(x["new"] == "confirm" and not eq(x["equiv"]) for x in rows),
        "actions": dict(sorted(actions.items())),
        "update_or_reject_count": actions.get("retry", 0),
        "check_count": actions.get("neutral_check", 0),
        "letter": {"frames": frames, "letters": letters, "nonblank": nonblank, "space": space,
                   "letter_frame_rate": round(letters / frames, 6) if frames else 0.0,
                   "nonblank_frame_rate": round(nonblank / frames, 6) if frames else 0.0,
                   "space_frame_rate": round(space / frames, 6) if frames else 0.0,
                   "utt_with_letter_rate": round(utt_letter / len(rows), 6) if rows else 0.0},
    }


def b(v):
    v = str(v)
    return True if v == "True" else (False if v == "False" else None)


def load_rows(p):
    out = []
    for r in csv.DictReader(open(p, encoding="utf-8-sig")):
        r["Tlog"] = int(r["Tlog"]); r["Tin"] = int(r["Tin"])
        r["letter_frames"] = int(r["letter_frames"])
        r["letter_letters"] = int(r["letter_letters"])
        r["letter_nonblank"] = int(r["letter_nonblank"])
        r["letter_space"] = int(r["letter_space"])
        r["utts_with_letter"] = int(r["utts_with_letter"])
        r["word_risk"] = int(r["word_risk"]) if r["word_risk"] != "" else None
        r["followup"] = b(r["followup"])
        out.append(r)
    return out


def recompute(prefix, folds):
    rows = load_rows(HERE / f"{prefix}_ROWS.csv")
    jp = HERE / f"{prefix}.json"
    out = json.loads(jp.read_text(encoding="utf-8"))
    out["metrics"] = {}; out["per_fold"] = {}; out["per_set"] = {}; out["target_strata"] = {}
    for kind in MODELS:
        for step in STEPS:
            base = [x for x in rows if x["model"] == kind and x["step"] == str(step)]
            tgt = [x for x in base if x["group"] == x["fold"]]
            reg = [x for x in base if x["group"] != x["fold"]]
            out["metrics"][f"{kind}_s{step}"] = {
                "target_4fold": metrics(tgt), "regression_all": metrics(reg)}
            for sp in folds:
                out["per_fold"][f"{kind}_{sp}_s{step}"] = {
                    "target": metrics([x for x in base if x["fold"] == sp and x["group"] == sp]),
                    "regression": metrics([x for x in base if x["fold"] == sp and x["group"] != sp])}
                for s in ("user_orig", "user_para", "oos50", "public100"):
                    out["per_set"][f"{kind}_{sp}_s{step}_{s}"] = metrics(
                        [x for x in base if x["fold"] == sp and x["group"] == s])
            strata = {}
            for key, fn in (
                ("all_target", lambda x: True),
                ("topic_情绪", lambda x: x["topic"] == "情绪"),
                ("topic_节日", lambda x: x["topic"] == "节日"),
                ("topic_科普", lambda x: x["topic"] == "科普"),
                ("first_question", lambda x: x["followup"] is False),
                ("followup", lambda x: x["followup"] is True),
                ("word_risk", lambda x: x["word_risk"] == 1),
                ("word_no_risk", lambda x: x["word_risk"] == 0),
            ):
                strata[key] = metrics([x for x in tgt if fn(x)])
            out["target_strata"][f"{kind}_s{step}"] = strata
            out["per_set"][f"{kind}_s{step}_4fold_sets"] = {
                s: metrics([x for x in reg if x["group"] == s])
                for s in ("user_orig", "user_para", "oos50", "public100")}
    jp.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(prefix, rows[0].keys())
    for k in ("narrow32C_s400", "wide33_s400"):
        print(k, out["metrics"][k]["target_4fold"]["letter"],
              out["metrics"][k]["regression_all"]["letter"])


def main():
    recompute("EVAL33_S02", ("S02",))
    recompute("EVAL33", ("S02", "S04"))
    # refresh S02_SINGLE nested eval metrics while preserving historical S04_trained_yet=False
    ev = json.loads((HERE / "EVAL33_S02.json").read_text(encoding="utf-8"))
    p = HERE / "S02_SINGLE_033.json"
    single = json.loads(p.read_text(encoding="utf-8"))
    single["S04_trained_yet"] = False
    single["eval_S02"] = {
        "all_ok": ev["all_ok"], "rows": ev["rows"], "three_way_asserts": ev["three_way_asserts"],
        "metrics": {k: {"target": ev["metrics"][k]["target_4fold"],
                        "regression": ev["metrics"][k]["regression_all"]} for k in ev["metrics"]},
        "per_fold": ev["per_fold"], "paired_wide_vs_narrow": ev["paired_wide_vs_narrow"],
        "letter_stats_recomputed_from_rows": True,
    }
    import hashlib
    sha = lambda q: hashlib.sha256((HERE / q).read_bytes()).hexdigest()
    single["files_sha256"] = {"TRAIN33_W_S02_1401.json": sha("TRAIN33_W_S02_1401.json"),
                              "EVAL33_S02.json": sha("EVAL33_S02.json")}
    p.write_text(json.dumps(single, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("updated EVAL33_S02.json, EVAL33.json, S02_SINGLE_033.json")


if __name__ == "__main__":
    main()
