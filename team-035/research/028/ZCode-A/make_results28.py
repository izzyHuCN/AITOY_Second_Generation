"""028 ZCode-A · aggregate stress results, unique-PCM regression, F vs C250 pairing."""
import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE / "eval28"
SPEAKERS = ("S01", "S02", "S03", "S04")
SEEDS = ("1401", "1402")
REG_SETS = ("user_orig", "user_para", "oos50", "public100")


def read_csv(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def model_order():
    out = []
    for fam in ("F", "C250"):
        for sp in SPEAKERS:
            for seed in SEEDS:
                out.append((fam, sp, seed, f"{'022F' if fam == 'F' else 'C250'}_{sp}_{seed}"))
    return out


def eq(x):
    return str(x) == "1"


def metrics(rows, prefix):
    return {
        "n": len(rows),
        "exact": sum(eq(x[f"{prefix}_exact"]) for x in rows),
        "equiv": sum(eq(x[f"{prefix}_equiv"]) for x in rows),
        "top3": sum(eq(x[f"{prefix}_top3"]) for x in rows),
        "confirm": sum(x[f"{prefix}_new"] == "confirm" for x in rows),
        "confirm_ok": sum(x[f"{prefix}_new"] == "confirm" and eq(x[f"{prefix}_equiv"]) for x in rows),
        "confirm_err": sum(x[f"{prefix}_new"] == "confirm" and str(x[f"{prefix}_equiv"]) == "0" for x in rows),
    }


def target_metrics(rows):
    r = metrics(rows, "ref")
    s = metrics(rows, "sl")
    return {
        "ref": r, "sl": s,
        "new_correct_confirm": sum(x["sl_new"] == "confirm" and eq(x["sl_equiv"])
                                   and not (x["ref_new"] == "confirm" and eq(x["ref_equiv"])) for x in rows),
        "lost_correct_confirm": sum(x["ref_new"] == "confirm" and eq(x["ref_equiv"])
                                    and not (x["sl_new"] == "confirm" and eq(x["sl_equiv"])) for x in rows),
        "new_wrong_confirm": sum(x["sl_new"] == "confirm" and str(x["sl_equiv"]) == "0"
                                 and not (x["ref_new"] == "confirm" and str(x["ref_equiv"]) == "0") for x in rows),
        "removed_wrong_confirm": sum(x["ref_new"] == "confirm" and str(x["ref_equiv"]) == "0"
                                     and not (x["sl_new"] == "confirm" and str(x["sl_equiv"]) == "0") for x in rows),
        "diff_first": sum(int(x["diff_first"]) for x in rows),
        "diff_top2": sum(int(x["diff_top2"]) for x in rows),
        "diff_top3": sum(int(x["diff_top3"]) for x in rows),
        "diff_action": sum(int(x["diff_action"]) for x in rows),
        "diff_old": sum(int(x["diff_old"]) for x in rows),
        "config_mismatch": sum(int(x["config_mismatch"]) for x in rows),
        "feasible_lt3": sum(int(x["feasible_lt3"]) for x in rows),
        "full_checks": sum(int(x["full_checked"]) for x in rows),
        "score_max_abs_diff": max([float(x["score_max_abs_diff"]) for x in rows if x["score_max_abs_diff"] != ""] or [0.0]),
    }


def reg_metrics(rows):
    r = metrics(rows, "ref")
    s = metrics(rows, "sl")
    return {
        "n": len(rows), "ref": r, "sl": s,
        "new_false_nomination": sum(x["sl_new"] == "confirm" and x["ref_new"] != "confirm" for x in rows),
        "removed_false_nomination": sum(x["ref_new"] == "confirm" and x["sl_new"] != "confirm" for x in rows),
        "diff_first": sum(int(x["diff_first"]) for x in rows),
        "diff_top2": sum(int(x["diff_top2"]) for x in rows),
        "diff_top3": sum(int(x["diff_top3"]) for x in rows),
        "diff_action": sum(int(x["diff_action"]) for x in rows),
        "config_mismatch": sum(int(x["config_mismatch"]) for x in rows),
        "full_checks": sum(int(x["full_checked"]) for x in rows),
        "score_max_abs_diff": max([float(x["score_max_abs_diff"]) for x in rows if x["score_max_abs_diff"] != ""] or [0.0]),
    }


def main():
    order = model_order()
    summaries = {}
    target_rows = {}
    reg_rows = {}
    missing = []
    for fam, sp, seed, mid in order:
        jp = HERE / f"STRESS28_{mid}.json"
        tp = EVAL / f"STRESS28_{mid}_target.csv"
        rp = EVAL / f"STRESS28_{mid}_reg.csv"
        if not (jp.exists() and tp.exists() and rp.exists()):
            missing.append(mid)
            continue
        summaries[mid] = json.loads(jp.read_text(encoding="utf-8"))
        target_rows[mid] = read_csv(tp)
        reg_rows[mid] = read_csv(rp)
    if missing:
        raise SystemExit(f"missing model outputs: {missing}")

    # per-model summary CSV
    sum_rows = []
    for fam, sp, seed, mid in order:
        t = target_rows[mid]
        r = reg_rows[mid]
        tm = target_metrics(t)
        by = {s: reg_metrics([x for x in r if x["set"] == s]) for s in REG_SETS}
        s = summaries[mid]
        sum_rows.append({
            "family": fam, "model": mid, "speaker": sp, "seed": seed,
            "n_target": len(t),
            "ref_exact": tm["ref"]["exact"], "ref_equiv": tm["ref"]["equiv"], "ref_top3": tm["ref"]["top3"],
            "ref_confirm_ok": tm["ref"]["confirm_ok"], "ref_confirm_err": tm["ref"]["confirm_err"],
            "sl_exact": tm["sl"]["exact"], "sl_equiv": tm["sl"]["equiv"], "sl_top3": tm["sl"]["top3"],
            "sl_confirm_ok": tm["sl"]["confirm_ok"], "sl_confirm_err": tm["sl"]["confirm_err"],
            "new_correct_confirm": tm["new_correct_confirm"], "lost_correct_confirm": tm["lost_correct_confirm"],
            "new_wrong_confirm": tm["new_wrong_confirm"], "removed_wrong_confirm": tm["removed_wrong_confirm"],
            "diff_first": tm["diff_first"], "diff_top2": tm["diff_top2"], "diff_top3": tm["diff_top3"],
            "diff_action": tm["diff_action"], "diff_old": tm["diff_old"],
            "config_mismatch": tm["config_mismatch"], "feasible_lt3": tm["feasible_lt3"],
            "full_checks": tm["full_checks"], "score_max_abs_diff": tm["score_max_abs_diff"],
            "reg_user_orig_equiv": by["user_orig"]["sl"]["equiv"],
            "reg_user_para_equiv": by["user_para"]["sl"]["equiv"],
            "reg_oos_confirm": by["oos50"]["sl"]["confirm"],
            "reg_public_confirm": by["public100"]["sl"]["confirm"],
            "reg_new_false_oos": by["oos50"]["new_false_nomination"],
            "reg_new_false_public": by["public100"]["new_false_nomination"],
            "problems": len(s["problems"]),
        })
    write_csv = HERE / "STRESS28_SUMMARY.csv"
    with write_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(sum_rows[0].keys()))
        w.writeheader(); w.writerows(sum_rows)

    # aggregates
    all_t = [x for mid in target_rows for x in target_rows[mid]]
    agg = {"all": target_metrics(all_t)}
    for fam in ("F", "C250"):
        rows = [x for fam2, sp, seed, mid in order if fam2 == fam for x in target_rows[mid]]
        agg[fam] = target_metrics(rows)
    # per speaker/seed paired F vs C250
    paired = []
    for sp in SPEAKERS:
        for seed in SEEDS:
            midF = f"022F_{sp}_{seed}"
            midC = f"C250_{sp}_{seed}"
            ft = target_rows[midF]
            ct = target_rows[midC]
            fm = target_metrics(ft)
            cm = target_metrics(ct)
            by_f = {x["pcm_sha256"]: x for x in ft}
            agree = {"first": 0, "top2": 0, "top3": 0, "action": 0}
            f_only_top3 = c_only_top3 = 0
            f_only_cerr = c_only_cerr = 0
            for x in ct:
                y = by_f[x["pcm_sha256"]]
                agree["first"] += int(x["ref_cand1"] == y["ref_cand1"])
                agree["top2"] += int(x["ref_cand1"] == y["ref_cand1"] and x["ref_cand2"] == y["ref_cand2"])
                agree["top3"] += int(all(x["ref_cand" + k] == y["ref_cand" + k] for k in "123"))
                agree["action"] += int(x["ref_new"] == y["ref_new"])
                yt3 = eq(y["ref_top3"]); xt3 = eq(x["ref_top3"])
                f_only_top3 += int(yt3 and not xt3)
                c_only_top3 += int(xt3 and not yt3)
                yce = y["ref_new"] == "confirm" and str(y["ref_equiv"]) == "0"
                xce = x["ref_new"] == "confirm" and str(x["ref_equiv"]) == "0"
                f_only_cerr += int(yce and not xce)
                c_only_cerr += int(xce and not yce)
            paired.append({"speaker": sp, "seed": seed, "n_pcm": len(ft),
                           "F_exact": fm["ref"]["exact"], "F_equiv": fm["ref"]["equiv"], "F_top3": fm["ref"]["top3"],
                           "F_confirm_ok": fm["ref"]["confirm_ok"], "F_confirm_err": fm["ref"]["confirm_err"],
                           "C_exact": cm["ref"]["exact"], "C_equiv": cm["ref"]["equiv"], "C_top3": cm["ref"]["top3"],
                           "C_confirm_ok": cm["ref"]["confirm_ok"], "C_confirm_err": cm["ref"]["confirm_err"],
                           "agree_first": agree["first"], "agree_top2": agree["top2"],
                           "agree_top3": agree["top3"], "agree_action": agree["action"],
                           "F_only_top3_correct": f_only_top3, "C_only_top3_correct": c_only_top3,
                           "F_only_confirm_err": f_only_cerr, "C_only_confirm_err": c_only_cerr,
                           "F_top3_correct": fm["ref"]["top3"], "C_top3_correct": cm["ref"]["top3"]})
    with (HERE / "PAIRED_F_C250_028.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(paired[0].keys()))
        w.writeheader(); w.writerows(paired)

    # regression aggregates + unique PCM table for oos50/public100
    all_r = [x for mid in reg_rows for x in reg_rows[mid]]
    reg_agg = {}
    for fam in ("F", "C250"):
        rr = [x for fam2, sp, seed, mid in order if fam2 == fam for x in reg_rows[mid]]
        reg_agg[fam] = {s: reg_metrics([x for x in rr if x["set"] == s]) for s in REG_SETS}
        reg_agg[fam]["all"] = reg_metrics(rr)
    reg_agg["all"] = {s: reg_metrics([x for x in all_r if x["set"] == s]) for s in REG_SETS}
    reg_agg["all"]["all"] = reg_metrics(all_r)
    reg_set_rows = {}
    for s in REG_SETS:
        xs = [x for x in all_r if x["set"] == s]
        uniq = defaultdict(list)
        for x in xs:
            uniq[x["pcm_sha256"]].append(x)
        reg_set_rows[s] = {"rows": len(xs), "unique_pcm": len(uniq),
                           "runs_per_pcm_min": min(len(v) for v in uniq.values()),
                           "runs_per_pcm_max": max(len(v) for v in uniq.values()),
                           "ref_confirm_rows": sum(x["ref_new"] == "confirm" for x in xs),
                           "sl_confirm_rows": sum(x["sl_new"] == "confirm" for x in xs),
                           "new_false_rows": sum(x["sl_new"] == "confirm" and x["ref_new"] != "confirm" for x in xs),
                           "removed_false_rows": sum(x["ref_new"] == "confirm" and x["sl_new"] != "confirm" for x in xs),
                           "unique_pcm_with_ref_confirm": sum(any(x["ref_new"] == "confirm" for x in v) for v in uniq.values()),
                           "unique_pcm_with_sl_confirm": sum(any(x["sl_new"] == "confirm" for x in v) for v in uniq.values()),
                           "unique_pcm_with_new_false": sum(any(x["sl_new"] == "confirm" and x["ref_new"] != "confirm" for x in v) for v in uniq.values()),
                           "diff_first_rows": sum(int(x["diff_first"]) for x in xs),
                           "diff_top2_rows": sum(int(x["diff_top2"]) for x in xs),
                           "diff_top3_rows": sum(int(x["diff_top3"]) for x in xs),
                           "diff_action_rows": sum(int(x["diff_action"]) for x in xs),
                           "unique_pcm_ids_sample": [v[0]["id"] for v in list(uniq.values())[:5]]}
    # unique PCM rows for oos50 and public100
    unique_rows = []
    for s in ("oos50", "public100"):
        xs = [x for x in all_r if x["set"] == s]
        uniq = defaultdict(list)
        for x in xs:
            uniq[x["pcm_sha256"]].append(x)
        for h in sorted(uniq.keys(), key=lambda k: uniq[k][0]["id"]):
            v = uniq[h]
            ids = sorted({x["id"] for x in v})
            frows = [x for x in v if x["family"] == "F"]
            crows = [x for x in v if x["family"] == "C250"]
            unique_rows.append({
                "set": s, "id": ids[0] if len(ids) == 1 else "|".join(ids), "pcm_sha256": h,
                "n_models": len(v), "n_F": len(frows), "n_C250": len(crows),
                "ref_confirm_models": sum(x["ref_new"] == "confirm" for x in v),
                "sl_confirm_models": sum(x["sl_new"] == "confirm" for x in v),
                "new_false_nomination_models": sum(x["sl_new"] == "confirm" and x["ref_new"] != "confirm" for x in v),
                "removed_false_nomination_models": sum(x["ref_new"] == "confirm" and x["sl_new"] != "confirm" for x in v),
                "diff_action_models": sum(int(x["diff_action"]) for x in v),
                "ref_confirm_F": sum(x["ref_new"] == "confirm" for x in frows),
                "ref_confirm_C250": sum(x["ref_new"] == "confirm" for x in crows),
                "sl_confirm_F": sum(x["sl_new"] == "confirm" for x in frows),
                "sl_confirm_C250": sum(x["sl_new"] == "confirm" for x in crows),
                "models_ref_confirm": ";".join(sorted(x["model"] for x in v if x["ref_new"] == "confirm")),
                "models_new_false": ";".join(sorted(x["model"] for x in v
                                                    if x["sl_new"] == "confirm" and x["ref_new"] != "confirm")),
            })
    with (HERE / "UNIQUE_PCM_OOS_PUBLIC_028.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(unique_rows[0].keys()))
        w.writeheader(); w.writerows(unique_rows)
    # target unique PCM stats
    t_uniq = defaultdict(int)
    for x in all_t:
        t_uniq[x["pcm_sha256"]] += 1
    # list every row where shortlist-32 differs from frozen reference (top1/2/3/new/old)
    shortlist_diffs = []
    for scope, rows in (("target", all_t), ("regression", all_r)):
        for x in rows:
            if any(int(x[k]) for k in ("diff_first", "diff_top2", "diff_top3", "diff_action", "diff_old")):
                shortlist_diffs.append({
                    "scope": scope, "family": x["family"], "model": x["model"],
                    "set": x["set"], "id": x["id"], "pcm_sha256": x["pcm_sha256"],
                    "config_floor": x["config_floor"], "peak04": x["peak04"],
                    "ref_cand1": x["ref_cand1"], "ref_cand2": x["ref_cand2"], "ref_cand3": x["ref_cand3"],
                    "sl_cand1": x["sl_cand1"], "sl_cand2": x["sl_cand2"], "sl_cand3": x["sl_cand3"],
                    "ref_new": x["ref_new"], "sl_new": x["sl_new"],
                    "diff_first": int(x["diff_first"]), "diff_top2": int(x["diff_top2"]),
                    "diff_top3": int(x["diff_top3"]), "diff_action": int(x["diff_action"]),
                    "full_checked": int(x["full_checked"]),
                    "full_vs_ref_top3": x.get("full_vs_ref_top3", ""),
                    "short_vs_full_top3": x.get("short_vs_full_top3", ""),
                    "note": "C250 粗排中参考第2名 V0975 排名33，恰在 K=32 之外；"
                            "同一 logp 全库 1000 句重算与冻结参考一致；动作未变"
                            if x["id"] == "FR-D2-14" and x["model"] == "C250_S01_1402" else "",
                })
    summary = {
        "task": "028 ZCode-A", "models": len(order),
        "shortlist_differences": shortlist_diffs,
        "target": {"rows": len(all_t), "unique_pcm": len(t_uniq),
                   "runs_per_pcm_min": min(t_uniq.values()), "runs_per_pcm_max": max(t_uniq.values()),
                   "by_family": {k: agg[k] for k in ("F", "C250")}, "all": agg["all"]},
        "paired": paired,
        "regression": {"rows": len(all_r), "by_family": reg_agg, "by_set": reg_set_rows},
        "problems": {mid: summaries[mid]["problems"] for mid in summaries if summaries[mid]["problems"]},
    }
    import statistics
    summary["timing"] = {}
    for fam in ("F", "C250"):
        rr = [x for fam2, sp, seed, mid in order if fam2 == fam for x in target_rows[mid] + reg_rows[mid]]
        summary["timing"][fam] = {
            "rows": len(rr),
            "coarse_ms_median": statistics.median(float(x["coarse_ms"]) for x in rr),
            "coarse_ms_max": max(float(x["coarse_ms"]) for x in rr),
            "replay32_ms_median": statistics.median(float(x["replay32_ms"]) for x in rr),
            "replay32_ms_max": max(float(x["replay32_ms"]) for x in rr),
        }
    if (HERE / "PILOT_028.json").exists():
        summary["pilot"] = json.loads((HERE / "PILOT_028.json").read_text(encoding="utf-8"))
    (HERE / "RESULTS_028.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
    print(json.dumps({"target_rows": len(all_t), "target_unique_pcm": len(t_uniq),
                      "target_all": agg["all"], "reg_rows": len(all_r),
                      "reg_by_set": {s: {k: reg_set_rows[s][k] for k in ("rows", "unique_pcm", "new_false_rows", "removed_false_rows")} for s in REG_SETS}},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
