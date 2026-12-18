"""026 ZCode-A · stage timing X1 vs C250 on identical PCM (batch=1, CPU 1 thread).

Selection rule uses ONLY audio duration and max 20 ms frame RMS (no predictions):
per speaker 200 items are split into short/mid/long duration tertiles; within each
tertile items are ordered by max-frame RMS ascending; the first 4 (weakest, 2nd
weakest, median, upper-mid) give the primary 12; further waves of 4 per tertile
are added only if the time budget allows.
"""
import argparse
import csv
import ctypes
import hashlib
import io
import json
import os
import sys
import time
import wave
import zipfile
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
for _p in (str(D / "024" / "ZCode-A"), str(D / "023" / "ZCode-A"), str(D / "021_总控验收")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import eval24 as E24  # noqa: E402
E23 = E24.E

SRC = Path("<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12")
OUTER = zipfile.ZipFile(SRC / "录音.zip")
ZIP = {"S01": zipfile.ZipFile(SRC / "33f6e39befa9-5-S01.zip")}
for sp, m in (("S02", "录音/02/33f6e39befa9-5-S02.zip"),
              ("S03", "录音/03/33f6e39befa9-5-S03.zip"),
              ("S04", "录音/04/33f6e39befa9-5-S04.zip")):
    ZIP[sp] = zipfile.ZipFile(io.BytesIO(OUTER.read(m)))


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def speaker_items(sp):
    if sp == "S04":
        rows = csvrows(D / "018_录音预审" / "dev.csv")
    else:
        rows = csvrows(D / "018_录音预审" / "train_candidate.csv")
    return [r for r in rows if r["speaker"] == sp]


def model_paths(sp, seed):
    if sp == "S04":
        x1 = D / "020" / "Codex" / "cached" / "redo" / f"p{seed}_s400.pt"
        c250 = (D / "024" / "ZCode-A" / "runs" / "C250_S04_1401_s400.pt") if seed == "1401" \
            else (D / "025" / "ZCode-A" / "runs" / f"C250_{sp}_{seed}_s400.pt")
    else:
        x1 = D / "022" / "ZCode-A" / "runs" / f"{sp}_{seed}_s400.pt"
        c250 = D / "025" / "ZCode-A" / "runs" / f"C250_{sp}_{seed}_s400.pt"
    return x1, c250


def orig_eval_csv(sp, seed, arch):
    if arch == "X1":
        return D / "023" / "ZCode-A" / f"EVAL23_022F_{sp}_{seed}.csv"
    if sp == "S04" and seed == "1401":
        return D / "024" / "ZCode-A" / "EVAL24_C250_S04_1401.csv"
    return D / "025" / "ZCode-A" / f"EVAL23_C250_{sp}_{seed}.csv"


def read_pcm(sp, fn):
    raw = ZIP[sp].read(fn)
    with wave.open(io.BytesIO(raw)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()


def sys_times():
    class FT(ctypes.Structure):
        _fields_ = [("lo", ctypes.c_ulong), ("hi", ctypes.c_ulong)]
    k32 = ctypes.windll.kernel32
    idle, kern, user = FT(), FT(), FT()
    k32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern), ctypes.byref(user))
    def val(f):
        return (f.hi << 32) | f.lo
    return val(idle), val(kern), val(user)


def busy_sample(seconds=0.5):
    i0, k0, u0 = sys_times()
    time.sleep(seconds)
    i1, k1, u1 = sys_times()
    total = (k1 - k0) + (u1 - u0)
    idle = i1 - i0
    return round(100.0 * (total - idle) / total, 2) if total else 0.0


def conv_len(n, s1=2, s2=1):
    n = (n + s1 - 1) // s1 if s1 > 1 else n
    return (n + s2 - 1) // s2 if s2 > 1 else n


def staged_forward(model, feat, t):
    """Mirror model2.CTCNet.forward(lengths=None) stage by stage."""
    x = feat.transpose(0, 1).unsqueeze(0)
    y = torch.relu(model.conv1(x))
    y = torch.relu(model.conv2(y))
    y = y.transpose(1, 2)
    t.append(time.perf_counter_ns())
    y, _ = model.gru(y)
    t.append(time.perf_counter_ns())
    logits = model.fc(y)
    lp = logits[0].log_softmax(-1)
    t.append(time.perf_counter_ns())
    return lp


def score_staged(lp, item, t):
    core = E23.core
    ctc = E23.ctcscore
    lib = core.lib
    lens = core.lens
    lookup = core.lookup
    raw = ctc.batch_scores(lp, lib, "cpu")[0]
    t.append(time.perf_counter_ns())
    score = raw / lens
    order = np.argsort(score)[::-1]
    i, j = int(order[0]), int(order[1])
    cand1, cand2, cand3 = lookup[lib[i]], lookup[lib[j]], lookup[lib[int(order[2])]]
    margin = float(score[i] - score[j])
    spf = float(raw[i]) / len(lp)
    t.append(time.perf_counter_ns())
    ids = lp.argmax(-1).unique_consecutive()
    ids = ids[ids != 0]
    greedy = ctc.greedy(lp)
    if len(ids):
        free = -float(F.ctc_loss(lp[:, None, :], ids, torch.tensor([len(lp)]),
                                 torch.tensor([len(ids)]), reduction="sum"))
    else:
        free = -float(F.ctc_loss(lp[:, None, :], torch.zeros(0, dtype=torch.long),
                                 torch.tensor([len(lp)]), torch.tensor([0]), reduction="sum"))
    regret = float((free - float(raw[i])) / lens[i])
    t.append(time.perf_counter_ns())
    base = int(margin >= 0.50 and spf >= -1.1)
    tag, new, gap = core.action(lp, cand1, cand2, margin, spf, regret, float(score[i]))
    v = core.v
    truth = v[item["id"]]
    def same(tid):
        x = v[tid]
        return x["意图"] == truth["意图"] and x["英文回答"].strip() == truth["英文回答"].strip()
    top3 = int(any(same(lookup[lib[int(k)]]) for k in order[:3]))
    out = {"cand1": cand1, "cand2": cand2, "cand3": cand3,
           "score1": float(score[i]), "score2": float(score[j]), "score3": float(score[int(order[2])]),
           "margin": margin, "spf": spf, "free_decode": greedy, "regret": regret,
           "base_gate": base, "old": tag, "new": new,
           "neg_gap": None if gap is None else float(gap),
           "exact": int(cand1 == item["id"]), "equiv": int(same(cand1)), "top3": top3}
    t.append(time.perf_counter_ns())
    return out


def compare_row(calc, orig):
    mism = []
    def chk(name, a, b, tol=None):
        if isinstance(a, float) and isinstance(b, float):
            if tol is None:
                ok = abs(a - b) <= 1e-5 * max(1.0, abs(a), abs(b))
            else:
                ok = abs(a - b) <= tol
        else:
            ok = a == b
        if not ok:
            mism.append({"field": name, "calc": a, "orig": b})
    for k in ("cand1", "cand2", "cand3", "free_decode", "old", "new"):
        chk(k, calc[k], orig[k])
    for k in ("base_gate", "exact", "equiv", "top3"):
        chk(k, calc[k], int(orig[k]))
    a_ng, b_ng = calc["neg_gap"], orig.get("neg_gap")
    b_ng = None if b_ng in (None, "") else float(b_ng)
    chk("neg_gap", a_ng, b_ng, 1e-4)
    for k, tol in (("margin", 1e-4), ("spf", 1e-4), ("regret", 1e-4),
                   ("score1", 1e-5), ("score2", 1e-5), ("score3", 1e-5)):
        chk(k, calc[k], float(orig[k]), tol)
    return mism


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=1500.0, help="seconds for timed waves")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--max-waves", type=int, default=3)
    args = ap.parse_args()
    torch.set_num_threads(1)
    out = HERE / "026out"
    out.mkdir(exist_ok=True)
    E24.HERE  # noqa

    # ---------- selection (audio only) ------------------------------------
    selection = {}
    pcm_cache = {}
    for sp in ("S01", "S02", "S03", "S04"):
        rows = speaker_items(sp)
        assert len(rows) == 200
        info = []
        for r in rows:
            raw = ZIP[sp].read(r["file"])
            if hashlib.sha256(raw).hexdigest() != r["sha256"]:
                raise SystemExit(f"file sha {r['id']}")
            pcm = read_pcm(sp, r["file"])
            if hashlib.sha256(pcm.tobytes()).hexdigest() != r["pcm_sha256"]:
                raise SystemExit(f"pcm sha {r['id']}")
            rms = E23.core.P7._rms_frames(pcm, 320)
            maxrms = float(rms.max()) if rms is not None and len(rms) else 0.0
            info.append({"id": r["id"], "file": r["file"], "pcm_sha256": r["pcm_sha256"],
                         "seconds": len(pcm) / 16000.0, "max_frame_rms": maxrms,
                         "pcm": pcm})
        order_dur = sorted(range(200), key=lambda i: (info[i]["seconds"], info[i]["id"]))
        strata = [order_dur[:67], order_dur[67:134], order_dur[134:]]
        picks = []
        per_stratum_lists = []
        for idxs in strata:
            o = sorted(idxs, key=lambda i: (info[i]["max_frame_rms"], info[i]["id"]))
            per_stratum_lists.append(o)
        # 4 ranks per tertile per wave, deterministic sequence
        rank_seq = [0, 1, len(per_stratum_lists[0]) // 2, (3 * len(per_stratum_lists[0])) // 4,
                    2, 3, len(per_stratum_lists[0]) // 3, (2 * len(per_stratum_lists[0])) // 3,
                    4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
        for s_i, o in enumerate(per_stratum_lists):
            used = set()
            for r in rank_seq:
                k = min(r, len(o) - 1)
                while k in used and k + 1 < len(o):
                    k += 1
                used.add(k)
                picks.append((s_i, o[k]))
        # interleave: wave w = items 4*w..4*w+3 of each stratum
        waves = []
        for w in range(args.max_waves):
            wave = []
            for s_i in range(3):
                for t in range(4):
                    idx = picks[s_i * 20 + w * 4 + t][1]
                    wave.append(idx)
            waves.append(wave)
        selection[sp] = {"info": info, "waves": waves}
        for w in waves:
            for i in w:
                pcm_cache[(sp, info[i]["pcm_sha256"])] = info[i]["pcm"]
        print("selected", sp, [len(w) for w in waves], flush=True)

    # ---------- models ----------------------------------------------------
    models = {}
    cold_rows = []
    model_meta = {}
    for sp in ("S01", "S02", "S03", "S04"):
        for seed in ("1401", "1402"):
            x1, c250 = model_paths(sp, seed)
            for arch, path in (("X1", x1), ("C250", c250)):
                tag = f"{arch}_{sp}_{seed}"
                t0 = time.perf_counter_ns()
                m, ck = E24.strict_load(str(path), "cpu")
                load_ms = (time.perf_counter_ns() - t0) / 1e6
                model_meta[tag] = {"path": str(path), "file_sha256": sha_file(path),
                                   "weight_sha256": ck.get("weight_sha256"),
                                   "params": m.config()["params"], "load_ms": round(load_ms, 3)}
                models[tag] = {"model": m, "sp": sp, "seed": seed, "arch": arch, "path": path,
                               "ck": ck, "cold_done": False, "warm_done": False}
    print("models loaded", len(models), flush=True)

    # original scoring CSVs keyed by (pcm, kind)
    orig = {}
    for sp in ("S01", "S02", "S03", "S04"):
        for seed in ("1401", "1402"):
            for arch in ("X1", "C250"):
                p = orig_eval_csv(sp, seed, arch)
                rows = csvrows(p)
                orig[(sp, seed, arch)] = {(r["pcm_sha256"], r["kind"]): r for r in rows}

    vocab = list(E23.ctcscore.VOCAB)
    lib, _ = E23.core.P7.library()
    meta = {"task": "026 ZCode-A", "selection_rule":
            "per speaker: duration tertiles; within each tertile sort by max 20ms frame RMS ascending; "
            "ranks [0,1,median,3/4] = primary 4 per tertile (12 total); each extra wave uses next 4 ranks",
            "budget_s": args.budget, "repeats": args.repeats,
            "vocab": vocab, "library": lib, "models": model_meta,
            "selection": {sp: [{"id": selection[sp]["info"][i]["id"],
                                "pcm_sha256": selection[sp]["info"][i]["pcm_sha256"],
                                "seconds": round(selection[sp]["info"][i]["seconds"], 3),
                                "max_frame_rms": round(selection[sp]["info"][i]["max_frame_rms"], 6),
                                "wave": w + 1}
                               for w in range(len(selection[sp]["waves"]))
                               for i in selection[sp]["waves"][w]]
                          for sp in selection}}

    timing_rows = []
    reconcile = {"checked": 0, "mismatches": [], "max_diff": {}}
    logp_store = {}
    overhead_ns = []
    t_bench0 = time.perf_counter()

    def run_item(md, sp, item_idx, phase, rep):
        info = selection[sp]["info"][item_idx]
        pcm = info["pcm"]
        core = E23.core
        cfg0 = core.cfg
        t = [time.perf_counter_ns()]
        # peak04 decision and effective config (part of the runtime decision stage)
        cfg_use, pinfo = E23.recommend(pcm, cfg0, core.P7)
        t.append(time.perf_counter_ns())
        trigger = bool(pinfo.get("trigger"))
        peak = float(pinfo.get("peak", 0.0))
        peak04 = trigger and peak < 0.04
        kind = "peak04_wide" if peak04 else "orig"
        with torch.inference_mode():
            feat = core.P7.process(pcm, cfg_use)["feat"]
            t.append(time.perf_counter_ns())
            md["model"].eval()
            lp = staged_forward(md["model"], feat, t)
            calc = score_staged(lp, info, t)
        # t: 0 start,1 peak04,2 pre,3 conv,4 gru,5 fc,6 ctc,7 rank,8 greedy,9 action
        ms = lambda a, b: (t[b] - t[a]) / 1e6
        row = {"arch": md["arch"], "speaker": sp, "seed": md["seed"],
               "model_tag": f"{md['arch']}_{sp}_{md['seed']}", "id": info["id"],
               "pcm_sha256": info["pcm_sha256"], "audio_sec": round(info["seconds"], 4),
               "phase": phase, "repeat": rep,
               "peak04": int(peak04), "kind": kind, "peak": round(peak, 6),
               "peak04_ms": ms(0, 1), "pre_ms": ms(1, 2), "conv_ms": ms(2, 3),
               "gru_ms": ms(3, 4), "fc_ms": ms(4, 5), "ctc_scores_ms": ms(5, 6),
               "rank_ms": ms(6, 7), "greedy_regret_ms": ms(7, 8), "action_ms": ms(8, 9),
               "decision_ms": ms(6, 9), "total_ms": ms(0, 9), "wall_ms": ms(0, 9),
               "acoustic_ms": ms(0, 5),
               "rtf_acoustic": round(ms(0, 5) / 1000.0 / info["seconds"], 5) if info["seconds"] else None,
               "rtf_total_pc": round(ms(0, 9) / 1000.0 / info["seconds"], 5) if info["seconds"] else None,
               "new": calc["new"], "cand1": calc["cand1"],
               "spf": calc["spf"], "margin": calc["margin"], "regret": calc["regret"]}
        row["t_start"] = t[0]
        if phase == "warm" and rep == 1:
            logp_store[f"{md['arch']}_{sp}_{md['seed']}|{info['pcm_sha256']}"] = lp.float().numpy().copy()
            key = (sp, md["seed"], md["arch"])
            orow = orig[key].get((info["pcm_sha256"], kind))
            if orow is None:
                reconcile["mismatches"].append({"model": row["model_tag"], "id": info["id"],
                                                "issue": "orig_row_missing", "kind": kind})
            else:
                mism = compare_row(calc, orow)
                reconcile["checked"] += 1
                if mism:
                    reconcile["mismatches"].append({"model": row["model_tag"], "id": info["id"],
                                                    "kind": kind, "mismatch": mism})
                for f in ("margin", "spf", "regret", "score1", "score2", "score3"):
                    if f in calc:
                        dd = abs(float(calc[f]) - float(orow[f]))
                        reconcile["max_diff"][f] = max(reconcile["max_diff"].get(f, 0.0), dd)
        return row

    # cold + warmup per model (first wave item 0), then waves
    for tag, md in models.items():
        sp = md["sp"]
        i0 = selection[sp]["waves"][0][0]
        info0 = selection[sp]["info"][i0]
        # cold first inference (no warmup)
        row = run_item(md, sp, i0, "cold", 0)
        timing_rows.append(row)
        cold_rows.append(row)
        # warmup (not recorded)
        run_item(md, sp, i0, "warm", 9)
        md["warm_done"] = True
    print("cold+warmup done", round(time.perf_counter() - t_bench0, 1), flush=True)

    waves_done = 0
    for wave in range(args.max_waves):
        tw = time.perf_counter()
        for tag, md in models.items():
            sp = md["sp"]
            for i in selection[sp]["waves"][wave]:
                for rep in range(1, args.repeats + 1):
                    timing_rows.append(run_item(md, sp, i, "warm", rep))
        waves_done += 1
        elapsed = time.perf_counter() - t_bench0
        print("wave", wave + 1, "done, elapsed", round(elapsed, 1), flush=True)
        if wave + 1 >= args.max_waves:
            break
        estimate = (time.perf_counter() - tw)
        remaining = args.budget - elapsed
        if remaining < estimate * 1.15:
            print("budget stop after wave", wave + 1, "remaining", round(remaining, 1),
                  "est", round(estimate, 1), flush=True)
            break
        if waves_done >= len(selection["S01"]["waves"]):
            break

    # timers overhead
    n = 200000
    t0 = time.perf_counter_ns()
    for _ in range(n):
        time.perf_counter_ns()
    overhead_ns = (time.perf_counter_ns() - t0) / n

    # ---------- summaries ------------------------------------------------
    timing_rows.sort(key=lambda r: (r["phase"], r["arch"], r["speaker"], r["seed"], r["id"], r["repeat"]))
    with (out / "TIMING_026.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(timing_rows[0].keys()))
        w.writeheader()
        w.writerows(timing_rows)

    import statistics as st
    def pct(xs, p):
        xs = sorted(xs)
        return xs[min(len(xs) - 1, int(np.ceil(p * len(xs)) - 1))]
    bins = [(0, 1.5), (1.5, 2.5), (2.5, 3.5), (3.5, 99)]
    def binof(sec):
        for k, (a, b) in enumerate(bins):
            if a <= sec < b:
                return f"{a}-{b}s"
        return "other"
    stages = ["peak04_ms", "pre_ms", "conv_ms", "gru_ms", "fc_ms", "ctc_scores_ms", "rank_ms",
              "greedy_regret_ms", "action_ms", "decision_ms", "total_ms", "acoustic_ms"]
    summary = {"task": "026 ZCode-A", "kind": "timing_summary",
               "note": "Python PC benchmark, batch=1, torch threads=1; ctc_scores is the "
                       "Python 1000-sentence exhaustive CTC scoring, NOT firmware latency",
               "selection_rule": meta["selection_rule"], "budget_s": args.budget,
               "waves_done": waves_done, "repeats": args.repeats,
               "timer_overhead_ns_per_call": round(overhead_ns, 2),
               "system_busy_percent_before": busy_sample(),
               "warm": {}, "cold": {}, "bins": [f"{a}-{b}s" for a, b in bins]}
    for arch in ("X1", "C250"):
        warm = [r for r in timing_rows if r["arch"] == arch and r["phase"] == "warm"]
        summary["warm"][arch] = {"n": len(warm)}
        for s in stages + ["rtf_acoustic", "rtf_total_pc"]:
            xs = [r[s] for r in warm if r[s] is not None]
            if xs:
                summary["warm"][arch][s] = {"median": round(float(st.median(xs)), 4),
                                            "p95": round(float(pct(xs, 0.95)), 4)}
        cold = [r for r in timing_rows if r["arch"] == arch and r["phase"] == "cold"]
        summary["cold"][arch] = {"n": len(cold)}
        for s in ["total_ms", "acoustic_ms", "ctc_scores_ms", "decision_ms", "rtf_acoustic"]:
            xs = [r[s] for r in cold if r[s] is not None]
            if xs:
                summary["cold"][arch][s] = {"median": round(float(st.median(xs)), 4),
                                            "values": [round(float(x), 4) for x in xs]}
        # by audio-second bin (warm)
        summary[f"by_audio_bin_{arch}"] = {}
        for b in summary["bins"]:
            xs = [r for r in warm if binof(r["audio_sec"]) == b]
            if not xs:
                continue
            summary[f"by_audio_bin_{arch}"][b] = {
                "n_runs": len(xs), "items": len({r["pcm_sha256"] for r in xs}),
                "audio_sec_median": round(float(st.median([r["audio_sec"] for r in xs])), 3),
                "total_ms_median": round(float(st.median([r["total_ms"] for r in xs])), 3),
                "total_ms_p95": round(float(pct([r["total_ms"] for r in xs], 0.95)), 3),
                "acoustic_ms_median": round(float(st.median([r["acoustic_ms"] for r in xs])), 3),
                "ctc_scores_ms_median": round(float(st.median([r["ctc_scores_ms"] for r in xs])), 3),
                "rtf_acoustic_median": round(float(st.median([r["rtf_acoustic"] for r in xs])), 5),
                "rtf_total_pc_median": round(float(st.median([r["rtf_total_pc"] for r in xs])), 5)}
    summary["reconcile"] = {"checked": reconcile["checked"],
                            "mismatch_rows": len(reconcile["mismatches"]),
                            "max_diff": reconcile["max_diff"]}
    summary["system_busy_percent_after"] = busy_sample()
    summary["bench_wall_s"] = round(time.perf_counter() - t_bench0, 1)
    (out / "SUMMARY_026.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    (out / "RECONCILE_026.json").write_text(json.dumps(reconcile, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
    (out / "META_026.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    np.savez_compressed(out / "LOGP_026.npz", **logp_store)
    print(json.dumps({"rows": len(timing_rows), "waves": waves_done,
                      "reconcile": summary["reconcile"], "bench_wall_s": summary["bench_wall_s"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
