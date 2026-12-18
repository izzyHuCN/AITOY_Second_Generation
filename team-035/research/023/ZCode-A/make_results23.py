"""023 ZCode-A · results: new4 x0.25 folds vs 022 F (same fold) and K."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
A22 = HERE.parents[1] / "022" / "ZCode-A"


def j(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def rows(tag):
    p = HERE / f"EVAL23_{tag}.csv"
    if not p.exists():
        return {}
    with p.open(encoding="utf-8-sig") as f:
        return {(r["id"], r["kind"]): r for r in csv.DictReader(f)}


def combined(d):
    """orig + peak04_wide merged per item."""
    out = {}
    for r in d.get("rows", []):
        pass
    return d


def main():
    L = ["# 023 ZCode-A 结果（只把 new4 损失乘 0.25）", "",
         "所有折从 010-X1 起训，400 步；old9、合成、pair 权重、样本与裁剪均不变，只缩放 new4 组。"
         "对照为同折 022 F；K 为同种子 400 步合成对照。", "",
         "| 留出 | 种子 | 臂 | 原裁剪 严格/同答/前三 | peak04 同答 | 保护合并 同答 | 保护 正确/错误提名 |",
         "|---|---|---|---|---|---|---:|---:|"]
    for sp in ("S04", "S01", "S02", "S03"):
        for seed in ("1401", "1402"):
            for role, tag in (("022 F", f"022F_{sp}_{seed}"), ("023 W", f"W_{sp}_{seed}"),
                              ("K", f"K_{seed}_{sp}")):
                p = HERE / f"EVAL23_{tag}.json"
                if not p.exists():
                    L.append(f"| {sp} | {seed} | {role} | 待补 | — | — | — | — |")
                    continue
                d = json.loads(p.read_text(encoding="utf-8"))
                o = d["orig"]; w = d.get("wide") or {}
                # protected combined from CSV when available
                rr = rows(tag)
                prot = None
                if rr:
                    ov = {k[0]: v for k, v in rr.items() if k[1] == "orig"}
                    wv = {k[0]: v for k, v in rr.items() if k[1] == "peak04_wide"}
                    prot = sum(1 for k, v in ov.items() if (wv.get(k, v)["equiv"] == "1"))
                    pok = sum(1 for k, v in ov.items() if (wv.get(k, v)["new"] == "confirm") and (wv.get(k, v)["equiv"] == "1"))
                    perr = sum(1 for k, v in ov.items() if (wv.get(k, v)["new"] == "confirm") and (wv.get(k, v)["equiv"] == "0"))
                nm = f"{pok}/{perr}" if prot is not None else f"{o.get('confirm_ok', '—')}/{o.get('confirm_err', '—')}"
                L.append(f"| {sp} | {seed} | {role} | {o['exact']}/{o['equiv']}/{o['top3']} | "
                         f"{w.get('equiv', '—')} | {prot if prot is not None else '—'} | {nm} |")
    L += ["", "## 023 W 对 022 F 的 400 步配对增失（同折同种子，保护合并）", "",
          "| 留出 | 种子 | 同答 F/W | 净 | 救回 | 丢失 |", "|---|---|---|---:|---|---|"]
    for sp in ("S04", "S01", "S02", "S03"):
        for seed in ("1401", "1402"):
            A, B = rows(f"022F_{sp}_{seed}"), rows(f"W_{sp}_{seed}")
            if not A or not B:
                continue
            ids = [i for (i, k) in A if k == "orig" and (i, "orig") in B]
            def hit(R, i):
                o = R.get((i, "orig")); w = R.get((i, "peak04_wide"))
                return (w or o)["equiv"] == "1"
            win = [i for i in ids if hit(B, i) and not hit(A, i)]
            loss = [i for i in ids if hit(A, i) and not hit(B, i)]
            k = j(HERE / f"EVAL23_K_{seed}_{sp}.json") or {}
            L.append(f"| {sp} | {seed} | {sum(hit(A,i) for i in ids)}/{sum(hit(B,i) for i in ids)} | "
                     f"{len(win) - len(loss):+d} | {', '.join(win) or '—'} | {', '.join(loss) or '—'} |")
    L += ["", "## 回归集（用户原读 23 / 改述 41 / 旧库外 50）", "",
          "| 留出 | 种子 | 臂 | user_orig | user_para | oos50 accept/equiv |", "|---|---|---|---|---|---|"]
    for sp in ("S04", "S01", "S02", "S03"):
        for seed in ("1401", "1402"):
            for role, tag in (("022 F", f"022F_{sp}_{seed}"), ("023 W", f"W_{sp}_{seed}")):
                d = j(HERE / f"EVAL23_{tag}_reg.json")
                if not d:
                    continue
                bs = d.get("by_set", {})
                uo = bs.get("user_orig", {}); up = bs.get("user_para", {}); oo = bs.get("oos50", {})
                rr = rows(f"{tag}_reg")
                ob = sum(1 for k, v in rr.items() if v["set"] == "oos50" and v["kind"] == "orig" and v["base_gate"] == "1")
                L.append(f"| {sp} | {seed} | {role} | {uo.get('exact', 'NA')}/{uo.get('equiv', '—')} | "
                         f"NA/{up.get('equiv', '—')} | {ob}/50 |")
    L += ["", "## new4 缩放与梯度（023 400 步日志）", "",
          "| 运行 | new4 scale | new loss 未缩放/缩放均值 | 组梯度 old/synth/pair/new | 裁剪前总梯度均值 | clip 比均值 |",
          "|---|---:|---|---|---|---:|"]
    for sp in ("S04", "S01", "S02", "S03"):
        for seed in ("1401", "1402"):
            p = HERE / "logs" / f"W_{sp}_{seed}.jsonl"
            if not p.exists():
                continue
            rs = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if '"event": "step"' in l]
            import statistics as st
            L.append(f"| W_{sp}_{seed} | {rs[0]['new4_scale']} | "
                     f"{st.mean(r['new_loss_unscaled'] for r in rs):.1f}/"
                     f"{st.mean(r['new_loss_scaled'] for r in rs):.1f} | "
                     f"{st.mean(r['grad_norm_by_source']['old'] for r in rs):.0f}/"
                     f"{st.mean(r['grad_norm_by_source']['synth'] for r in rs):.0f}/"
                     f"{st.mean(r['grad_norm_by_source']['pair'] for r in rs):.0f}/"
                     f"{st.mean(r['grad_norm_by_source']['new'] for r in rs):.0f} | "
                     f"{st.mean(r['grad_total_before_clip'] for r in rs):.0f} | "
                     f"{st.mean(r['clip_ratio'] for r in rs):.5f} |")
    L += ["", "> S04 的 022 F/K 来自 020 轨迹；023 的 S04 W 是新训留出折。所有比较同折同种子；"
              "不按人、种子或步数挑最优。200 步检查点已保存，主评 400。"]
    (HERE / "RESULTS_023.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:16]))


if __name__ == "__main__":
    main()
