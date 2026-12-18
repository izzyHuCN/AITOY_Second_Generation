"""025 ZCode-A · verify all 8 folds and build merged per-person/regression/human20 tables."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
A24 = D / "024" / "ZCode-A"
A23 = D / "023" / "ZCode-A"
SPEAKERS = [("S04", "1401"), ("S01", "1401"), ("S02", "1401"), ("S03", "1401"),
            ("S04", "1402"), ("S01", "1402"), ("S02", "1402"), ("S03", "1402")]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def read(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def eval_paths(sp, seed):
    tag = f"C250_{sp}_{seed}"
    if (sp, seed) == ("S04", "1401"):
        base = A24
        p400 = base / f"EVAL24_{tag}.json"
        p200 = base / f"EVAL24_{tag}_200.json"
        preg = base / f"EVAL24_{tag}_r24.json"
    else:
        base = HERE
        p400 = base / f"EVAL23_{tag}.json"
        p200 = base / f"EVAL23_{tag}_200.json"
        preg = base / f"EVAL23_{tag}_r24.json"
    return p400, p200, preg


def train_paths(sp, seed):
    tag = f"C250_{sp}_{seed}"
    if (sp, seed) == ("S04", "1401"):
        b = A24
    else:
        b = HERE
    return b / f"TRAIN24_{tag}.json", b / "logs" / f"{tag}.jsonl"


def load_eval(jsonp):
    d = json.loads(Path(jsonp).read_text(encoding="utf-8"))
    csvp = Path(jsonp).with_suffix(".csv")
    rows = read(csvp)
    return d, rows, csvp


def fold_rows(rows):
    """key by pcm for human folds; return orig dict, wide dict, protected computed"""
    o = {r["pcm_sha256"]: r for r in rows if r["kind"] == "orig"}
    w = {r["pcm_sha256"]: r for r in rows if r["kind"] == "peak04_wide"}
    return o, w


def metrics(o, w, ids):
    def m(y):
        return {"exact": int(y["exact"] == "1"), "equiv": int(y["equiv"] == "1"),
                "top3": int(y["top3"] == "1"),
                "conf_ok": int(y["new"] == "confirm" and y["equiv"] == "1"),
                "conf_err": int(y["new"] == "confirm" and y["equiv"] == "0")}
    orig = [m(o[i]) for i in ids]
    prot = [m(w.get(i, o[i])) for i in ids]
    out = {}
    for name, arr in (("orig", orig), ("protected", prot)):
        out[name] = {k: sum(x[k] for x in arr) for k in ("exact", "equiv", "top3", "conf_ok", "conf_err")}
    return out


def main():
    problems = []
    cand = read(D / "018_录音预审" / "train_candidate.csv")
    dev = read(D / "018_录音预审" / "dev.csv")
    held_pcm = {}
    for sp in ("S01", "S02", "S03"):
        held_pcm[sp] = {r["pcm_sha256"] for r in cand if r["speaker"] == sp}
    held_pcm["S04"] = {r["pcm_sha256"] for r in dev}

    verify = {"task": "025 ZCode-A", "kind": "verify25", "folds": {}, "eval_files": {},
              "problems": problems}
    pairs = []
    metrics_tbl = {}
    for sp, seed in SPEAKERS:
        tag = f"C250_{sp}_{seed}"
        ts, tl = train_paths(sp, seed)
        if not tl.exists():
            problems.append({"fold": tag, "issue": "missing_log"})
            continue
        allrows = jl(tl)
        steps = [r for r in allrows if r.get("event") == "step"]
        start = allrows[0]
        ref = jl(D / ("020/Codex/cached/redo/p" + seed + ".jsonl" if sp == "S04"
                      else f"022/ZCode-A/logs/{sp}_{seed}.jsonl"))
        refsteps = [r for r in ref if r.get("event") == "step"]
        bad = {"steps": len(steps) != 400, "params": start.get("params") != 250461,
               "init": start.get("init_sha256") != "b5c0d286f520a5b5db2a4144cf6383e3cbb4e09fc1beb293f2d07fe22822fb82",
               "pcm": 0, "slots": 0, "holdout": 0}
        for i, st in enumerate(steps):
            osamp = st["ordered_samples"]
            if len(osamp) != 21:
                bad["slots"] += 1
                continue
            if [x["pcm_sha256"] for x in osamp] != [x["pcm_sha256"] for x in refsteps[i]["ordered_samples"]]:
                bad["pcm"] += 1
            for x in osamp:
                if x["pcm_sha256"] in held_pcm[sp]:
                    bad["holdout"] += 1
        # new layer diagnostics
        g2 = steps[1].get("new_slice_grad") or {}
        g20 = steps[19].get("new_slice_grad") or {}
        d2 = steps[1].get("new_slice_disp") or {}
        d20 = steps[19].get("new_slice_disp") or {}
        diag_ok = (all(v > 0 for v in g2.values()) and all(v > 0 for v in g20.values())
                   and all(v > 0 for v in d2.values()) and all(v > 0 for v in d20.values())) if g2 and g20 else False
        summary = json.loads(ts.read_text(encoding="utf-8")) if ts.exists() else {}
        sha_ok = summary.get("weight_sha256_final") == steps[-1]["weight_sha256"] if steps else False
        if not sha_ok:
            problems.append({"fold": tag, "issue": "weight_sha_final"})
        if any(v for k, v in bad.items() if k != "steps" and v) or bad["steps"]:
            problems.append({"fold": tag, "issue": "log", "bad": bad})

        # evaluations
        p400, p200, preg = eval_paths(sp, seed)
        ev = {}
        for name, p, step in (("400", p400, 400), ("200", p200, 200), ("reg", preg, 400)):
            if not p.exists():
                problems.append({"fold": tag, "issue": f"missing_eval_{name}"})
                continue
            d, rows, cp = load_eval(p)
            w_ok = d.get("weight_sha256") == steps[step - 1]["weight_sha256"]
            if not w_ok:
                problems.append({"fold": tag, "issue": f"eval_weight_{name}",
                                 "eval": d.get("weight_sha256"), "log": steps[step - 1]["weight_sha256"]})
            ev[name] = {"json": str(p.relative_to(D)), "csv": str(cp.relative_to(D)),
                        "json_sha256": sha(p), "csv_sha256": sha(cp),
                        "weight_sha256": d.get("weight_sha256"), "rows": len(rows)}
            verify["eval_files"][f"{tag}_{name}"] = ev[name]
            if name in ("400", "200"):
                o, w = fold_rows(rows)
                if len(o) != 200 or len({r['pcm_sha256'] for r in rows if r['kind'] == 'orig'}) != 200:
                    problems.append({"fold": tag, "issue": f"rows_{name}", "orig": len(o)})
                if set(w) != {k for k, v in o.items() if v["peak04"] == "1"}:
                    problems.append({"fold": tag, "issue": f"wide_set_{name}"})
        verify["folds"][tag] = {"steps": len(steps), "params": start.get("params"),
                                "init": start.get("init_sha256"), "bad": bad,
                                "new_grad_step2": g2, "new_grad_step20": g20,
                                "new_disp_step2": d2, "new_disp_step20": d20,
                                "new_grad_nonzero": diag_ok, "final_sha_ok": sha_ok,
                                "wall_s": summary.get("wall_s"), "peak_mem_mb": summary.get("peak_mem_mb"),
                                "eval": {k: {x: v[x] for x in ("weight_sha256", "rows")} for k, v in ev.items()}}

        if "400" not in ev or "reg" not in ev:
            continue
        # F comparison (400 orig/protected)
        _, frows, _ = load_eval(A23 / f"EVAL23_022F_{sp}_{seed}.json")
        fo, fw = fold_rows(frows)
        co, cw = fold_rows(load_eval(p400)[1])
        ids = sorted(set(co) & set(fo))
        if len(ids) != 200:
            problems.append({"fold": tag, "issue": "pair_ids", "n": len(ids)})
        cm = metrics(co, cw, ids)
        fm = metrics(fo, fw, ids)
        gained = [i for i in ids if cw.get(i, co[i])["equiv"] == "1" and fw.get(i, fo[i])["equiv"] != "1"]
        lost = [i for i in ids if fw.get(i, fo[i])["equiv"] == "1" and cw.get(i, co[i])["equiv"] != "1"]
        # also orig-action losses (not protected)
        g_orig = [i for i in ids if co[i]["equiv"] == "1" and fo[i]["equiv"] != "1"]
        l_orig = [i for i in ids if fo[i]["equiv"] == "1" and co[i]["equiv"] != "1"]
        metrics_tbl[tag] = {"C250": cm, "F": fm, "gained_protected": gained,
                            "lost_protected": lost, "gained_orig": g_orig, "lost_orig": l_orig}
        if p200.exists():
            o2, w2 = fold_rows(load_eval(p200)[1])
            metrics_tbl[tag]["C250_200"] = metrics(o2, w2, sorted(o2))
        fp2 = A23 / f"EVAL23_F_{sp}_{seed}_200.json"
        if fp2.exists():
            o3, w3 = fold_rows(load_eval(fp2)[1])
            metrics_tbl[tag]["F_200"] = metrics(o3, w3, sorted(o3))
        for i in ids:
            def rowm(x):
                return [x["exact"], x["equiv"], x["top3"], x["new"],
                        x["cand1"], x["margin"], x["spf"], x["regret"], x["free_decode"]]
            pairs.append({"sp": sp, "seed": seed, "id": co[i]["id"], "pcm_sha256": i,
                          **{f"F_orig_{k}": v for k, v in zip(
                              ["exact", "equiv", "top3", "new", "cand1", "margin", "spf", "regret", "free"],
                              rowm(fo[i]))},
                          **{f"C_orig_{k}": v for k, v in zip(
                              ["exact", "equiv", "top3", "new", "cand1", "margin", "spf", "regret", "free"],
                              rowm(co[i]))},
                          "F_prot_equiv": fw.get(i, fo[i])["equiv"],
                          "C_prot_equiv": cw.get(i, co[i])["equiv"],
                          "F_prot_new": fw.get(i, fo[i])["new"],
                          "C_prot_new": cw.get(i, co[i])["new"]})
        # regression by (set,pcm,kind)
        for name, path in (("C", preg), ("F", A24 / f"EVAL24_022F_{sp}_{seed}_r24.json")):
            if not path.exists():
                problems.append({"fold": tag, "issue": f"missing_reg_{name}"})
                continue
            rr = [r for r in load_eval(path)[1] if r["kind"] == "orig"]
            keys = [(r["set"], r["pcm_sha256"]) for r in rr]
            cnt = Counter(k[0] for k in keys)
            if len(rr) != 214 or len(set(keys)) != 214 or cnt != Counter(
                    {"user_orig": 23, "user_para": 41, "oos50": 50, "public100": 100}):
                problems.append({"fold": tag, "issue": f"reg_keys_{name}", "n": len(rr),
                                 "unique": len(set(keys)), "counts": dict(cnt)})
            verify["folds"][tag].setdefault("reg", {})[name] = {
                g: {"rows": cnt[g], "new_confirm": sum(1 for r in rr if r["set"] == g and r["new"] == "confirm"),
                    "base_gate": sum(1 for r in rr if r["set"] == g and r["base_gate"] == "1")}
                for g in ("user_orig", "user_para", "oos50", "public100")}

    # human20 strata
    human = read(D / "024_总控验收" / "human20.csv")
    h_by = {}
    for h in human:
        h_by.setdefault(h["sp"], []).append(h)
    h_rows = []
    for sp, seed in SPEAKERS:
        tag = f"C250_{sp}_{seed}"
        p400, _, _ = eval_paths(sp, seed)
        if not p400.exists():
            continue
        co, cw = fold_rows(load_eval(p400)[1])
        fo, fw = fold_rows(load_eval(A23 / f"EVAL23_022F_{sp}_{seed}.json")[1])
        by_pcm_id = {r["pcm_sha256"]: r["id"] for r in co.values()}
        id2pcm = {v: k for k, v in by_pcm_id.items()}
        for h in h_by.get(sp, []):
            pcm = id2pcm.get(h["id"])
            if not pcm:
                continue
            def g(o, w):
                return {"equiv_orig": int(o[pcm]["equiv"] == "1"),
                        "equiv_prot": int(w.get(pcm, o[pcm])["equiv"] == "1"),
                        "new_prot": w.get(pcm, o[pcm])["new"]}
            h_rows.append({"sp": sp, "seed": seed, "id": h["id"], "status": h["status"],
                           "stratum": h["stratum"], "judgment": h["judgment"],
                           "F": g(fo, fw), "C250": g(co, cw)})

    verify["human20"] = h_rows
    verify["all_ok"] = not problems
    (HERE / "VERIFY_025.json").write_text(json.dumps(verify, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    (HERE / "PAIRS_025.json").write_text(json.dumps(metrics_tbl, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
    if pairs:
        with (HERE / "PAIRS_025.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(pairs[0].keys()))
            w.writeheader()
            w.writerows(pairs)
    print(json.dumps({"problems": problems[:5], "n_problems": len(problems),
                      "folds": list(verify["folds"]), "all_ok": verify["all_ok"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
