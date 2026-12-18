"""016 ZCode-A · results table: mixed arm vs 015 control / treat / X1.

Reads EVAL6_* (016 mixed arms) and references/EVAL5_* (015 verified arms) and writes
RESULTS_016.md. No inference here; every number traces to a per-item CSV.
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORDER = ["diag40", "hist98", "f011", "train160", "oos50"]


def j(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def sets_of(path):
    d = j(path)
    return (d or {}).get("sets", {})


def main():
    ref = HERE / "references"
    arms = {
        "X1": sets_of(ref / "EVAL5_x1.json"),
        "control1401": sets_of(ref / "EVAL5_c1401_v5.json"),
        "treat1401(5x新)": sets_of(ref / "EVAL5_t1401_v5.json"),
        "mix1401(2-3x新)": sets_of(HERE / "EVAL6_m1401_s200.json"),
        "control1402": sets_of(ref / "EVAL5_c1402_v5.json"),
        "treat1402(5x新)": sets_of(ref / "EVAL5_t1402_v5.json"),
        "mix1402(2-3x新)": sets_of(HERE / "EVAL6_m1402_s200.json"),
    }
    L = ["# 016 ZCode-A 结果（自动生成）", "",
         "200 步，五套集合各自分母；`exact/equiv/top3`。对照臂来自 015 的已验权重（未重训）。", "",
         "| 集合 | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
    for s in ORDER:
        cells = []
        for a in arms:
            v = arms[a].get(s)
            cells.append(f"{v['exact']}/{v['equiv']}/{v['top3']} (n={v['n']})" if v else "—")
        L.append(f"| {s} | " + " | ".join(cells) + " |")
    L += ["", "## 50 / 100 / 200 步（diag40 等价 / 前三）", "",
          "| 步 | control1401 | treat1401 | mix1401 | control1402* | mix1402 |",
          "|---:|---|---|---|---|---|"]
    for step in (50, 100, 200):
        c = sets_of(ref / (f"EVAL5_s{step}_c1401_v5.json" if step < 200 else "EVAL5_c1401_v5.json")).get("diag40", {})
        t = sets_of(ref / (f"EVAL5_s{step}_t1401_v5.json" if step < 200 else "EVAL5_t1401_v5.json")).get("diag40", {})
        m = sets_of(HERE / f"EVAL6_m1401_s{step}.json").get("diag40", {})
        m2 = sets_of(HERE / f"EVAL6_m1402_s{step}.json").get("diag40", {})
        c2 = sets_of(ref / "EVAL5_c1402_v5.json").get("diag40", {}) if step == 200 else {}
        L.append(f"| {step} | {c.get('equiv','—')}/{c.get('top3','—')} | {t.get('equiv','—')}/{t.get('top3','—')} | "
                 f"{m.get('equiv','—')}/{m.get('top3','—')} | "
                 f"{(c2.get('equiv','—') if c2 else '—')}/{(c2.get('top3','—') if c2 else '—')} | "
                 f"{m2.get('equiv','—')}/{m2.get('top3','—')} |")
    L += ["", "*control1402 只在 200 步有已验权重；50/100 未跑，留空。", "",
          "## 重点：诊断收益保住了多少，历史损失减了多少", ""]
    for seed, ctl, trt, mix in (("1401", "control1401", "treat1401(5x新)", "mix1401(2-3x新)"),
                                ("1402", "control1402", "treat1402(5x新)", "mix1402(2-3x新)")):
        d_diag = {a: arms[a].get("diag40", {}).get("equiv") for a in (ctl, trt, mix)}
        d_hist = {a: arms[a].get("hist98", {}).get("equiv") for a in (ctl, trt, mix)}
        L.append(f"- seed {seed}：diag40 等价 control {d_diag[ctl]} / treat {d_diag[trt]} / mix {d_diag[mix]}；"
                 f"hist98 等价 control {d_hist[ctl]} / treat {d_hist[trt]} / mix {d_hist[mix]}。")
    (HERE / "RESULTS_016.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
