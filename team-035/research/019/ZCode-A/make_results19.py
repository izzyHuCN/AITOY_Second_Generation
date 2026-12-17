"""019 ZCode-A · results for the frame-weighted paired-loss rerun."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = HERE.parents[1] / "018" / "ZCode-A"
SETS = ["dev200", "user_orig", "user_para", "user_follow", "user_overlap",
        "diag40", "hist98", "f011", "oos50"]
LABEL = {"dev200": "S04 200", "user_orig": "用户原23", "user_para": "用户改41",
         "user_follow": "追问17", "user_overlap": "复读3", "diag40": "历史40",
         "hist98": "历史98", "f011": "首录100", "oos50": "库外50"}


def j(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def cell(d, name):
    s = (d or {}).get("sets", {}).get(name)
    if not s:
        return "—"
    if name == "oos50":
        o = d.get("oos", {})
        return f"{o.get('pcm_accept')}/{o.get('pcm_trials')} (ID {o.get('id_any_accept')}/20)"
    if s["strict"] == "NA":
        return f"NA/{s['equiv']}/{s['top3']}"
    return f"{s['strict']}/{s['equiv']}/{s['top3']}"


def logstats(path):
    rows = [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines()
            if '"event": "step"' in l]
    import statistics as st
    return {
        "steps": len(rows),
        "weight_mean": round(st.mean(r["pair_weight"] for r in rows), 4),
        "weight_min": min(r["pair_weight"] for r in rows),
        "weight_max": max(r["pair_weight"] for r in rows),
        "unscaled_mean": round(st.mean(r["pair_loss_unscaled"] for r in rows), 2),
        "scaled_mean": round(st.mean(r["pair_loss_scaled"] for r in rows), 2),
        "cos_old": round(st.mean(r["pair_grad_cosine"]["old"] for r in rows), 4),
        "cos_synth": round(st.mean(r["pair_grad_cosine"]["synth"] for r in rows), 4),
        "cos_new": round(st.mean(r["pair_grad_cosine"]["new"] for r in rows), 4),
        "clip_before_mean": round(st.mean(r["clip_before"] for r in rows), 1),
        "clip_after_mean": round(st.mean(r["clip_after"] for r in rows), 2),
        "pair_frames_mean": round(st.mean(r["frames_by_source"]["pair"] for r in rows), 1),
    }


def main():
    L = ["# 019 ZCode-A 结果（配对损失按帧重加权）", "",
         "四份计划、文本顺序、X1 起点、P7 0.02、9+6+2+4、lr 1e-4、200 步全部沿用 018 final2；"
         "只把两条配对样本的损失和乘以 weights.csv 的 k/p 权重。",
         "单元格：严格V/同答/前三；用户改述与库外的严格V为 NA；库外同时给 50 个 PCM 与 20 个内容 ID。", "",
         "## 1. 同种子新旧对比（200 步）", "",
         "| 种子 | 臂 | 版本 | S04 200 | 原23 | 改41 | 追问17 | 复读3 | 历史40 | 历史98 | 首录100 | 库外50 |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for seed in (1401, 1402):
        for arm, name in (("k", "对照"), ("p", "实验")):
            newtag = f"w19b_k{seed}" if arm == "k" else f"w19_p{seed}"
            for ver, tag in (("old·018", f"final2_{arm}{seed}"), ("new·019", newtag)):
                d = j(HERE / f"EVAL19_{tag}.json")
                L.append(f"| {seed} | {name} | {ver} | " + " | ".join(cell(d, s) for s in SETS) + " |")
    L += ["", "## 2. 新减旧（同种子同臂，200 步）", "",
          "| 种子 | 臂 | 集合 | Δ严格 | Δ同答 | Δ前三 |", "|---|---|---|---:|---:|---:|"]
    for seed in (1401, 1402):
        for arm, name in (("k", "对照"), ("p", "实验")):
            newtag = f"w19b_k{seed}" if arm == "k" else f"w19_p{seed}"
            old = j(HERE / f"EVAL19_final2_{arm}{seed}.json") or {}
            new = j(HERE / f"EVAL19_{newtag}.json") or {}
            for s in SETS:
                a = (old.get("sets", {}) or {}).get(s)
                b = (new.get("sets", {}) or {}).get(s)
                if not a or not b:
                    continue
                if s == "oos50":
                    oa = (old.get("oos") or {}).get("pcm_accept", 0)
                    ob = (new.get("oos") or {}).get("pcm_accept", 0)
                    L.append(f"| {seed} | {name} | {LABEL[s]} | — | — | {ob - oa:+d} |")
                else:
                    ds = "NA" if a["strict"] == "NA" or b["strict"] == "NA" else f"{b['strict'] - a['strict']:+d}"
                    L.append(f"| {seed} | {name} | {LABEL[s]} | {ds} | {b['equiv'] - a['equiv']:+d} | "
                             f"{b['top3'] - a['top3']:+d} |")
    L += ["", "## 3. 配对权重与梯度（200 步日志）", "",
          "| 运行 | 臂 | 权重均值[min,max] | 未缩放/缩放损失均值 | cos(old/synth/new) | 裁剪前均值→后 | 配对帧均值 |",
          "|---|---|---|---|---|---|---|"]
    for rid in ("w19b_k1401", "w19_p1401", "w19b_k1402", "w19_p1402"):
        p = HERE / "logs" / f"{rid}.jsonl"
        if not p.exists():
            continue
        s = logstats(p)
        L.append(f"| {rid} | {'对照' if '_k' in rid else '实验'} | "
                 f"{s['weight_mean']} [{s['weight_min']},{s['weight_max']}] | "
                 f"{s['unscaled_mean']}/{s['scaled_mean']} | "
                 f"{s['cos_old']}/{s['cos_synth']}/{s['cos_new']} | "
                 f"{s['clip_before_mean']}→{s['clip_after_mean']} | {s['pair_frames_mean']} |")
    L += ["", "## 4. 结论", ""]
    s04 = []
    for seed in (1401, 1402):
        old = j(HERE / f"EVAL19_final2_p{seed}.json") or {}
        new = j(HERE / f"EVAL19_w19_p{seed}.json") or {}
        a = (old.get("sets", {}) or {}).get("dev200")
        b = (new.get("sets", {}) or {}).get("dev200")
        if a and b:
            s04.append((seed, b["equiv"] - a["equiv"], b["strict"] - a["strict"], b["top3"] - a["top3"]))
    L.append("实验臂相对同种子旧实验臂的 S04 差值：" + "；".join(
        f"{s}: 同答 {e:+d}、严格 {st:+d}、前三 {t:+d}" for s, e, st, t in s04))
    (HERE / "RESULTS_019.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:16]))


if __name__ == "__main__":
    main()
