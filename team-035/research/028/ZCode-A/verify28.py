"""028 ZCode-A · independent post-run verification of outputs."""
import csv
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE / "eval28"
SPEAKERS = ("S01", "S02", "S03", "S04")
SEEDS = ("1401", "1402")


def read_csv(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    cfg = json.loads((HERE / "CONFIG_028.json").read_text(encoding="utf-8"))
    res = json.loads((HERE / "RESULTS_028.json").read_text(encoding="utf-8"))
    problems = []
    models = []
    total_t = total_r = 0
    all_diffs = []
    for fam in ("F", "C250"):
        for sp in SPEAKERS:
            for seed in SEEDS:
                mid = f"{'022F' if fam == 'F' else 'C250'}_{sp}_{seed}"
                jp = HERE / f"STRESS28_{mid}.json"
                tp = EVAL / f"STRESS28_{mid}_target.csv"
                rp = EVAL / f"STRESS28_{mid}_reg.csv"
                if not (jp.exists() and tp.exists() and rp.exists()):
                    problems.append({"model": mid, "issue": "missing_output"})
                    continue
                s = json.loads(jp.read_text(encoding="utf-8"))
                t = read_csv(tp)
                r = read_csv(rp)
                total_t += len(t)
                total_r += len(r)
                entry = {"model": mid, "target_rows": len(t), "reg_rows": len(r),
                         "problems": len(s.get("problems", [])),
                         "weight_sha256": s["weight_sha256"]}
                if len(t) != 200 or len(r) != 214:
                    problems.append({"model": mid, "issue": "row_count", "t": len(t), "r": len(r)})
                if s.get("problems"):
                    problems.append({"model": mid, "issue": "run_problems", "detail": s["problems"][:2]})
                if len({x["set"] for x in t}) != 1 or {x["set"] for x in t} != {sp}:
                    problems.append({"model": mid, "issue": "target_set"})
                if Counter(x["set"] for x in r) != Counter({"user_orig": 23, "user_para": 41, "oos50": 50, "public100": 100}):
                    problems.append({"model": mid, "issue": "reg_set_counts", "counts": dict(Counter(x["set"] for x in r))})
                # chosen feature/config consistency
                bad_cfg = sum(1 for x in t + r if int(x["config_floor"] != ("0.005" if x["peak04"] == "1" else "0.02"))
                              or int(x["trigger"]) != int(x["ref_trigger"])
                              or int(x["peak04"]) != int(x["ref_peak04"])
                              or abs(float(x["peak"]) - float(x["ref_peak"])) > 1e-4
                              or abs(float(x["p20"]) - float(x["ref_p20"])) > 1e-4)
                bad_summary = int(s["target"]["metrics"]["n"] != len(t) or s["reg"]["n"] != len(r))
                if bad_cfg or bad_summary:
                    problems.append({"model": mid, "issue": "config_or_summary", "bad_cfg": bad_cfg,
                                     "bad_summary": bad_summary})
                for scope, rows in (("target", t), ("reg", r)):
                    for x in rows:
                        if any(int(x[k]) for k in ("diff_first", "diff_top2", "diff_top3", "diff_action", "diff_old")):
                            all_diffs.append({"scope": scope, "model": mid, "set": x["set"], "id": x["id"],
                                              "diff_first": int(x["diff_first"]), "diff_top2": int(x["diff_top2"]),
                                              "diff_top3": int(x["diff_top3"]), "diff_action": int(x["diff_action"]),
                                              "diff_old": int(x["diff_old"])})
                models.append(entry)
    # PCM uniqueness checks
    t_hashes = Counter()
    oos = Counter()
    pub = Counter()
    for fam in ("F", "C250"):
        for sp in SPEAKERS:
            for seed in SEEDS:
                mid = f"{'022F' if fam == 'F' else 'C250'}_{sp}_{seed}"
                tp = EVAL / f"STRESS28_{mid}_target.csv"
                rp = EVAL / f"STRESS28_{mid}_reg.csv"
                if tp.exists():
                    for x in read_csv(tp):
                        t_hashes[x["pcm_sha256"]] += 1
                if rp.exists():
                    for x in read_csv(rp):
                        if x["set"] == "oos50":
                            oos[x["pcm_sha256"]] += 1
                        elif x["set"] == "public100":
                            pub[x["pcm_sha256"]] += 1
    out = {
        "task": "028 ZCode-A", "kind": "verify28",
        "models": models,
        "target_rows": total_t, "reg_rows": total_r,
        "target_unique_pcm": len(t_hashes),
        "target_runs_per_pcm": [min(t_hashes.values()), max(t_hashes.values())] if t_hashes else None,
        "oos50_unique_pcm": len(oos), "oos50_runs_per_pcm": [min(oos.values()), max(oos.values())] if oos else None,
        "public100_unique_pcm": len(pub), "public100_runs_per_pcm": [min(pub.values()), max(pub.values())] if pub else None,
        "shortlist_differences": all_diffs,
        "problems": problems,
        "all_ok": not problems and total_t == 3200 and total_r == 3424
                  and len(t_hashes) == 800 and len(oos) == 50 and len(pub) == 100,
    }
    (HERE / "VERIFY_028.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "models": len(models), "target_rows": total_t,
                      "reg_rows": total_r, "unique": [len(t_hashes), len(oos), len(pub)],
                      "diffs": len(all_diffs), "problems": problems[:3]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
