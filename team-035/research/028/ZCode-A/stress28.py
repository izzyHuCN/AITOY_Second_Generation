"""028 ZCode-A · fixed-model independent stress test of Q's 32-sentence strategy.

No training. Fixed checkpoints:
  022 F (X1, 109,629 params): 8 folds (4 held-out speakers x 2 seeds)
  024/025 C250 (250,461 params): 8 folds
Target: each fold's 200 held-out recordings = 16*200 = 3200 outputs (8 paired
F/C250 folds on the same PCM).
Regression: 214 items per fold (user_orig 23, user_para 41, oos50 50, public100 100).

Chosen configuration is actually executed: wide(0.005) iff trigger and peak<0.04,
else cfg0(0.02). Reference top-3/new rows are frozen from the verified float CSVs
(reconstructed with the same chosen rule). For every item we compute chosen
features and logp ourselves, run Q's Q8 coarse top-32 screen + exact FP32 replay
of only those 32 candidates, and compare with the frozen reference. Any mismatch
triggers a full-1000 FP32 rescore on the same logp to distinguish screening miss
from config/ref divergence.
"""
import argparse
import copy
import csv
import ctypes as ct
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common28 as C  # noqa: E402

D = C.D
sys.path.insert(0, str(D / "027" / "ZCode-A"))
import eval27 as E27  # noqa: E402

E23 = E27.E23
E24 = E27.E24
core = E23.core
ctcscore = core.ctcscore


def load_coarse():
    C.verify_q()
    src = D / "013" / "ZCode-B" / "inputs"
    with (src / "labels.tsv").open(encoding="utf-8-sig", newline="") as f:
        lib = list(csv.DictReader(f, delimiter="\t"))
    names = [x["v_id"] for x in lib]
    with (src / "labels.bin").open("rb") as f:
        assert f.read(4) == b"CLB1" and int.from_bytes(f.read(4), "little") == 1000
        seq = []
        for _ in range(1000):
            n = int.from_bytes(f.read(4), "little")
            seq.append(np.frombuffer(f.read(4 * n), dtype="<i4").copy())
    assert [core.lookup[x] for x in core.lib] == names
    length = np.array([len(a) for a in seq], dtype=np.int64)
    labels = np.concatenate(seq).astype("u1")
    off = np.array([0] + list(np.cumsum(length)), np.int32)
    rep = np.array([sum(a[1:] == a[:-1]) for a in seq], dtype=np.int64)
    global LENGTH, REP
    LENGTH, REP = length, rep
    dll = ct.CDLL(str(C.Q / "fast.dll"))
    fn = dll.shortlist
    fn.restype = ct.c_int
    fn.argtypes = None
    ptr = lambda a: ct.c_void_p(a.ctypes.data)
    pack = lambda x: np.ascontiguousarray(np.rint(x * 256).clip(-32767, 0), np.int16)

    def coarse(lp_np):
        if lp_np.shape[1] != 29 or not np.isfinite(lp_np).all():
            raise SystemExit("bad logp for coarse")
        start = time.perf_counter_ns()
        x = pack(lp_np)
        stay = pack(np.logaddexp(lp_np, lp_np[:, :1]))
        scores = np.empty(1000, np.int32)
        rc = fn(ptr(x), ptr(stay), int(len(x)), ptr(labels), ptr(off), 1000, ptr(scores))
        if rc != 0:
            raise SystemExit(f"fast.dll shortlist rc={rc}")
        s = scores / length
        s[length + rep > len(x)] = -np.inf
        order = np.argsort(-s, kind="stable")
        return order, (time.perf_counter_ns() - start) / 1e6

    return coarse, names


COARSE = None
LENGTH = None
REP = None


def get_coarse():
    global COARSE
    if COARSE is None:
        COARSE = load_coarse()[0]
    return COARSE


def score_short(lp, keep, item):
    """Exact FP32 replay of only the 32 selected candidate sentences."""
    old = ctcscore.batch_scores
    out = np.full(1000, -np.inf, np.float32)
    stats = {"nfinite": 0}

    def fast(logp, words, dev=None):
        if words is core.lib:
            raw = old(logp, [words[int(j)] for j in keep], dev)[0]
            out[:] = -np.inf
            out[keep] = raw
            stats["nfinite"] = int(np.isfinite(raw).sum())
            return (out,)
        return old(logp, words, dev)

    ctcscore.batch_scores = fast
    try:
        pred = E23.score_lp(lp, item.get("ref_v"), item.get("intent"), item.get("answer"))
    finally:
        ctcscore.batch_scores = old
    return pred, stats["nfinite"]


def score_full(lp, item):
    return E23.score_lp(lp, item.get("ref_v"), item.get("intent"), item.get("answer"))


def feature_entry(pcm):
    cfg0 = core.cfg
    if cfg0["trim"]["abs_floor_rms"] != 0.02:
        raise SystemExit("cfg0 abs floor changed")
    wide = copy.deepcopy(cfg0)
    wide["trim"]["abs_floor_rms"] = 0.005
    _, info = E23.recommend(pcm, cfg0, core.P7)
    trigger = bool(info.get("trigger"))
    peak = float(info.get("peak", 0.0))
    p20 = float(info.get("p20", 0.0))
    peak04 = trigger and peak < 0.04
    cfg = wide if peak04 else cfg0
    feat = core.P7.process(pcm, cfg)["feat"]
    return {"feat": feat, "trigger": int(trigger), "peak": peak, "p20": p20,
            "peak04": int(peak04), "config_floor": 0.005 if peak04 else 0.02,
            "base_frames": info.get("base"), "wide_frames": info.get("wide")}


def normalize_ref_row(r):
    return {"cand1": r["cand1"], "cand2": r["cand2"], "cand3": r["cand3"],
            "score1": float(r["score1"]), "score2": float(r["score2"]),
            "score3": float(r["score3"]), "margin": float(r["margin"]),
            "spf": float(r["spf"]), "regret": float(r["regret"]),
            "old": r.get("old", ""), "new": r["new"],
            "exact": str(r.get("exact", "NA")), "equiv": str(r.get("equiv", "NA")),
            "top3": str(r.get("top3", "NA")),
            "trigger": int(float(r.get("trigger", 0))),
            "peak": float(r.get("peak", 0.0)), "p20": float(r.get("p20", 0.0)),
            "peak04": int(float(r.get("peak04", 0))),
            "ref_v": r.get("ref_v", ""), "ref_text": r.get("ref_text", ""),
            "ref_intent": r.get("ref_intent", ""), "ref_answer": r.get("ref_answer", "")}


def pred_to_row(pred):
    return {"cand1": pred["cand1"], "cand2": pred["cand2"], "cand3": pred["cand3"],
            "score1": float(pred["score1"]), "score2": float(pred["score2"]),
            "score3": float(pred["score3"]), "margin": float(pred["margin"]),
            "spf": float(pred["spf"]), "regret": float(pred["regret"]),
            "old": pred["old"], "new": pred["new"],
            "exact": str(pred["exact"]), "equiv": str(pred["equiv"]),
            "top3": str(pred["top3"])}


def compare_rows(ref, pred, full=None):
    d = {"diff_first": int(pred["cand1"] != ref["cand1"]),
         "diff_top2": int(pred["cand1"] != ref["cand1"] or pred["cand2"] != ref["cand2"]),
         "diff_top3": int(any(pred["cand" + k] != ref["cand" + k] for k in "123")),
         "diff_action": int(pred["new"] != ref["new"]),
         "diff_old": int(pred["old"] != ref["old"])}
    if d["diff_top3"] == 0:
        diffs = [abs(pred["score" + k] - ref["score" + k]) for k in "123"]
        d["score_max_abs_diff"] = max(diffs)
    else:
        # compare scores by candidate id for any shared candidates
        diffs = []
        for k in "123":
            cid = ref["cand" + k]
            for j in "123":
                if pred["cand" + j] == cid:
                    diffs.append(abs(pred["score" + j] - ref["score" + k]))
        d["score_max_abs_diff"] = max(diffs) if diffs else -1.0
    if full is not None:
        d["full_vs_ref_top3"] = int(any(full["cand" + k] != ref["cand" + k] for k in "123"))
        d["full_vs_ref_action"] = int(full["new"] != ref["new"])
        d["short_vs_full_top3"] = int(any(pred["cand" + k] != full["cand" + k] for k in "123"))
        d["short_vs_full_action"] = int(pred["new"] != full["new"])
    return d


def model_summary(rows, refs, kind, model, spec, problems):
    def eqv(v):
        return int(v) if str(v) in ("0", "1") else None

    def agg(xs):
        n = len(xs)

        def ce(prefix):
            return {"ok": sum(1 for x in xs if x[f"{prefix}_new"] == "confirm" and str(x[f"{prefix}_equiv"]) == "1"),
                    "err": sum(1 for x in xs if x[f"{prefix}_new"] == "confirm" and str(x[f"{prefix}_equiv"]) == "0")}

        out = {"n": n}
        for prefix in ("ref", "sl"):
            out[f"{prefix}_exact"] = sum(1 for x in xs if str(x[f"{prefix}_exact"]) == "1")
            out[f"{prefix}_equiv"] = sum(1 for x in xs if str(x[f"{prefix}_equiv"]) == "1")
            out[f"{prefix}_top3"] = sum(1 for x in xs if str(x[f"{prefix}_top3"]) == "1")
            out[f"{prefix}_confirm"] = sum(1 for x in xs if x[f"{prefix}_new"] == "confirm")
            out[f"{prefix}_confirm_ok"] = ce(prefix)["ok"]
            out[f"{prefix}_confirm_err"] = ce(prefix)["err"]
        out["new_correct_confirm"] = sum(1 for x in xs if x["sl_new"] == "confirm" and str(x["sl_equiv"]) == "1"
                                         and not (x["ref_new"] == "confirm" and str(x["ref_equiv"]) == "1"))
        out["lost_correct_confirm"] = sum(1 for x in xs if x["ref_new"] == "confirm" and str(x["ref_equiv"]) == "1"
                                          and not (x["sl_new"] == "confirm" and str(x["sl_equiv"]) == "1"))
        out["new_wrong_confirm"] = sum(1 for x in xs if x["sl_new"] == "confirm" and str(x["sl_equiv"]) == "0"
                                       and not (x["ref_new"] == "confirm" and str(x["ref_equiv"]) == "0"))
        out["removed_wrong_confirm"] = sum(1 for x in xs if x["ref_new"] == "confirm" and str(x["ref_equiv"]) == "0"
                                           and not (x["sl_new"] == "confirm" and str(x["sl_equiv"]) == "0"))
        out["new_confirm_added"] = sum(1 for x in xs if x["sl_new"] == "confirm" and x["ref_new"] != "confirm")
        out["new_confirm_removed"] = sum(1 for x in xs if x["ref_new"] == "confirm" and x["sl_new"] != "confirm")
        for k in ("diff_first", "diff_top2", "diff_top3", "diff_action", "diff_old"):
            out[k] = sum(int(x[k]) for x in xs)
        out["score_checked"] = sum(1 for x in xs if x["score_max_abs_diff"] >= 0)
        out["score_max_abs_diff"] = max([x["score_max_abs_diff"] for x in xs] or [0.0])
        out["config_mismatch"] = sum(int(x["config_mismatch"]) for x in xs)
        out["feasible_lt3"] = sum(int(x["feasible_lt3"]) for x in xs)
        out["coarse_ms_median"] = float(np.median([x["coarse_ms"] for x in xs])) if xs else None
        out["replay32_ms_median"] = float(np.median([x["replay32_ms"] for x in xs])) if xs else None
        out["full_checks"] = sum(int(x["full_checked"]) for x in xs)
        return out

    out = {"kind": kind, "model": model, "family": spec["family"], "speaker": spec["speaker"],
           "seed": spec["seed"], "n": len(rows)}
    if kind == "target":
        out["metrics"] = agg(rows)
    else:
        by = {}
        for s in ("user_orig", "user_para", "oos50", "public100"):
            xs = [x for x in rows if x["set"] == s]
            m = agg(xs)
            m["unique_pcm"] = len({x["pcm_sha256"] for x in xs})
            m["new_false_nomination"] = sum(1 for x in xs if x["sl_new"] == "confirm" and x["ref_new"] != "confirm")
            m["removed_false_nomination"] = sum(1 for x in xs if x["ref_new"] == "confirm" and x["sl_new"] != "confirm")
            by[s] = m
        out["by_set"] = by
        out["metrics"] = agg(rows)
    out["problems"] = problems
    return out


def run_model(spec, kind, items, refmap, features, coarse, full_check=False):
    model, ck = E24.strict_load(spec["ckpt"], "cpu")
    model.eval()
    wsha = ck.get("weight_sha256")
    ref_json = json.loads(Path(spec["target_json" if kind == "target" else "reg_json"]).read_text(encoding="utf-8"))
    if ref_json.get("weight_sha256") != wsha:
        raise SystemExit(f"weight sha mismatch {spec['model']} {kind}: {ref_json.get('weight_sha256')} != {wsha}")
    rows = []
    problems = []
    for item in items:
        key = (item["set"], item["pcm_sha256"])
        if key not in refmap:
            raise SystemExit(f"missing ref {key} {spec['model']}")
        ref_raw = refmap[key]
        if ref_raw.get("id") != item["id"]:
            problems.append({"issue": "id_mismatch", "ref": ref_raw.get("id"), "item": item["id"]})
        ref = normalize_ref_row(ref_raw)
        fe = features[item["pcm_sha256"]]
        cm = int((fe["trigger"] != ref["trigger"]) or (fe["peak04"] != ref["peak04"])
                 or abs(fe["peak"] - ref["peak"]) > 1e-4 or abs(fe["p20"] - ref["p20"]) > 1e-4)
        if cm:
            problems.append({"issue": "config_mismatch", "id": item["id"],
                             "ours": [fe["trigger"], fe["peak"], fe["p20"], fe["peak04"]],
                             "ref": [ref["trigger"], ref["peak"], ref["p20"], ref["peak04"]]})
        lp = E27.forward(model, fe["feat"])
        t0 = time.perf_counter()
        order, coarse_ms = coarse(lp.numpy())
        keep = order[:32]
        t1 = time.perf_counter()
        pred, nfinite = score_short(lp, keep, item)
        replay_ms = (time.perf_counter() - t1) * 1000.0
        prow = pred_to_row(pred)
        d = compare_rows(ref, prow)
        full_checked = 0
        if full_check or d["diff_top3"] or d["diff_action"] or d["score_max_abs_diff"] > 1e-3:
            full_pred = score_full(lp, item)
            frow = pred_to_row(full_pred)
            d.update({k: v for k, v in compare_rows(ref, prow, frow).items() if k in (
                "full_vs_ref_top3", "full_vs_ref_action", "short_vs_full_top3", "short_vs_full_action")})
            # also compare full scores to reference scores
            if any(frow["cand" + k] != ref["cand" + k] for k in "123"):
                d["full_score_max_abs_diff"] = -1.0
            else:
                d["full_score_max_abs_diff"] = max(abs(frow["score" + k] - ref["score" + k]) for k in "123")
            full_checked = 1
        row = {"family": spec["family"], "model": spec["model"], "speaker": spec["speaker"],
               "seed": spec["seed"], "set": item["set"], "id": item["id"],
               "pcm_sha256": item["pcm_sha256"], "step": 400,
               "model_weight_sha256": wsha, "config_floor": fe["config_floor"],
               "trigger": fe["trigger"], "peak": round(fe["peak"], 6), "p20": round(fe["p20"], 6),
               "peak04": fe["peak04"], "config_mismatch": cm,
               "ref_trigger": ref["trigger"], "ref_peak": ref["peak"], "ref_p20": ref["p20"],
               "ref_peak04": ref["peak04"],
               "coarse_ms": round(coarse_ms, 4), "replay32_ms": round(replay_ms, 4),
               "feasible_lt3": int(int((LENGTH + REP <= lp.shape[0]).sum()) < 3),
               "full_checked": full_checked}
        for prefix, srcrow in (("ref", ref), ("sl", prow)):
            for k in ("cand1", "cand2", "cand3", "score1", "score2", "score3", "margin", "spf",
                      "regret", "old", "new", "exact", "equiv", "top3"):
                row[f"{prefix}_{k}"] = srcrow[k]
        for k in ("diff_first", "diff_top2", "diff_top3", "diff_action", "diff_old",
                  "score_max_abs_diff", "full_vs_ref_top3", "full_vs_ref_action",
                  "short_vs_full_top3", "short_vs_full_action", "full_score_max_abs_diff"):
            row[k] = d.get(k, "")
        rows.append(row)
    return rows, problems, wsha, ck


def write_csv(path, rows):
    if not rows:
        return
    cols = list(rows[0].keys())
    with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True, choices=("F", "C250"))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    torch.set_num_threads(1)
    C.verify_q()
    coarse, names = load_coarse()
    specs = C.model_specs(args.family)
    os_dir = HERE / "eval28"
    os_dir.mkdir(exist_ok=True)
    log_path = HERE / "logs" / f"stress28_{args.family}.log"
    log_path.parent.mkdir(exist_ok=True)

    def log(msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    log(f"START family={args.family} specs={len(specs)}")
    # load all target items for this family's speakers and regression once
    target_items = {}
    features = {}
    for sp in ("S01", "S02", "S03", "S04"):
        xs = E27.human_items(sp)
        target_items[sp] = xs
        for x in xs:
            h = x["pcm_sha256"]
            if h not in features:
                features[h] = feature_entry(x["pcm"])
    reg_items = E24._sets_regression()
    for x in reg_items:
        h = x["pcm_sha256"]
        if h not in features:
            features[h] = feature_entry(x["pcm"])
    log(f"features ready target={sum(len(v) for v in target_items.values())} reg={len(reg_items)} unique={len(features)}")

    for spec in specs:
        model = spec["model"]
        done_p = HERE / f"STRESS28_{model}.json"
        if done_p.exists() and not args.force:
            log(f"SKIP {model} already has {done_p.name}")
            continue
        t0 = time.time()
        ref_t, jt = C.load_ref(spec, "target")
        ref_r, jr = C.load_ref(spec, "reg")
        key_set = {(spec["speaker"], x["pcm_sha256"]) for x in target_items[spec["speaker"]]}
        if set(ref_t.keys()) != key_set:
            raise SystemExit(f"target ref keys mismatch {model}: {len(ref_t)} vs {len(key_set)}")
        if set(ref_r.keys()) != {(x["set"], x["pcm_sha256"]) for x in reg_items}:
            raise SystemExit(f"reg ref keys mismatch {model}")
        log(f"RUN {model} target+reg")
        rows_t, prob_t, wsha, ck = run_model(spec, "target", target_items[spec["speaker"]], ref_t,
                                             features, coarse)
        if args.limit:
            rows_t = rows_t[:args.limit]
        rows_r, prob_r, wsha2, _ = run_model(spec, "reg", reg_items, ref_r, features, coarse)
        assert wsha == wsha2
        write_csv(os_dir / f"STRESS28_{model}_target.csv", rows_t)
        write_csv(os_dir / f"STRESS28_{model}_reg.csv", rows_r)
        st = model_summary(rows_t, ref_t, "target", model, spec, prob_t)
        sr = model_summary(rows_r, ref_r, "reg", model, spec, prob_r)
        summary = {"task": "028 ZCode-A", "family": spec["family"], "model": model,
                   "speaker": spec["speaker"], "seed": spec["seed"],
                   "ckpt": spec["ckpt"], "ckpt_file_sha256": C.sha_file(spec["ckpt"]),
                   "weight_sha256": wsha,
                   "ref_target_csv_sha256": C.sha_file(spec["target_csv"]),
                   "ref_reg_csv_sha256": C.sha_file(spec["reg_csv"]),
                   "chosen_policy": "wide(0.005) iff trigger and peak<0.04 else cfg0(0.02); actual tensor used",
                   "target": st, "reg": sr,
                   "problems": [*prob_t, *prob_r], "wall_s": round(time.time() - t0, 2)}
        done_p.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        m = st["metrics"]
        log(f"DONE {model} t={m['n']} diffs first/top2/top3/action={m['diff_first']}/{m['diff_top2']}/{m['diff_top3']}/{m['diff_action']} "
            f"score_max={m['score_max_abs_diff']:.3g} full_checks={m['full_checks']} problems={len(summary['problems'])} wall={time.time()-t0:.1f}s")
    log(f"FAMILY_DONE {args.family} {time.strftime('%H:%M:%S')}")


if __name__ == "__main__":
    main()
