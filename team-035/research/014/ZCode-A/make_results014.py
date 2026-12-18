"""014 ZCode-A · generate the results tables from the eval JSON/CSV artifacts.

No inference here: reads EVAL4_*.json (per-set counts) and EVAL4_*.csv (per-item
verdicts) and writes RESULTS_014.md with
  * one block per set, never merged into a single percentage
  * the 50/100/200 step curve for seed 1401, both arms, on diag40
  * per-item wins/losses of each treatment arm versus its control and versus X1
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE / "trainpkg_v4"
ORDER = ["diag40", "train160", "hist98", "f011", "oos50"]
ARMS = [("x1", "X1"), ("c1401", "control 1401"), ("t1401", "treat 1401"),
        ("c1402", "control 1402"), ("t1402", "treat 1402")]


def jload(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def csvrows(tag):
    p = PKG / f"EVAL4_{tag}.csv"
    if not p.exists():
        return {}
    return {(r["set"], r["id"]): r for r in csv.DictReader(p.open(encoding="utf-8-sig"))}


def main():
    sets = {}
    for tag, _ in ARMS:
        d = jload(PKG / f"EVAL4_{tag}.json")
        o = jload(PKG / f"EVAL4_{tag}_oos.json")
        merged = dict((d or {}).get("sets") or {})
        if o:
            merged.update(o.get("sets") or {})
        sets[tag] = merged

    lines = ["# 014 ZCode-A 结果（自动生成）", ""]
    lines.append("每套集合各自分母；不合并成单一百分比。`equiv` = 同意图同答案，`exact` = 严格同 V，`top3` = 前三含正确。")
    lines.append("")
    lines.append("| 集合 | " + " | ".join(lbl for _, lbl in ARMS) + " |")
    lines.append("|---|" + "---|" * len(ARMS))
    for s in ORDER:
        cells = []
        for tag, _ in ARMS:
            v = sets[tag].get(s)
            cells.append(f"{v['exact']}/{v['equiv']}/{v['top3']} (n={v['n']})" if v else "—")
        lines.append(f"| {s} | " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("## 50 / 100 / 200 步（seed 1401，diag40）")
    lines.append("")
    lines.append("| 步 | control equiv | control top3 | treat equiv | treat top3 | X1 equiv |")
    lines.append("|---:|---:|---:|---:|---:|---:|")
    x1 = sets["x1"].get("diag40", {})
    for step in (50, 100, 200):
        c = jload(PKG / f"EVAL4_s{step}_c1401.json") if step < 200 else jload(PKG / "EVAL4_c1401.json")
        t = jload(PKG / f"EVAL4_s{step}_t1401.json") if step < 200 else jload(PKG / "EVAL4_t1401.json")
        cv = ((c or {}).get("sets") or {}).get("diag40", {})
        tv = ((t or {}).get("sets") or {}).get("diag40", {})
        lines.append(f"| {step} | {cv.get('equiv', '—')} | {cv.get('top3', '—')} | "
                     f"{tv.get('equiv', '—')} | {tv.get('top3', '—')} | {x1.get('equiv', '—')} |")
    lines.append("")
    lines.append("## 逐条救回与丢失")
    lines.append("")
    lines.append("| 集合 | 对比 | 救回 | 丢失 | 净 |")
    lines.append("|---|---|---|---|---:|")
    for s in ORDER:
        for arm, base in (("t1401", "c1401"), ("t1401", "x1"), ("t1402", "c1402"), ("t1402", "x1")):
            A, B = csvrows(arm), csvrows(base)
            if not A or not B:
                continue
            ids = [i for (k, i) in A if k == s and (k, i) in B]
            wins = [i for i in ids if int(A[(s, i)]["equiv"]) and not int(B[(s, i)]["equiv"])]
            loss = [i for i in ids if int(B[(s, i)]["equiv"]) and not int(A[(s, i)]["equiv"])]
            lines.append(f"| {s} | {arm} vs {base} | {len(wins)} | {len(loss)} | {len(wins) - len(loss)} |")
            if wins or loss:
                lines.append(f"| | 明细 | {', '.join(wins) or '—'} | {', '.join(loss) or '—'} | |")
    lines.append("")
    lines.append("## 错误确认（decision=confirm 且不一致）")
    lines.append("")
    lines.append("| 集合 | " + " | ".join(lbl for _, lbl in ARMS) + " |")
    lines.append("|---|" + "---|" * len(ARMS))
    for s in ORDER:
        cells = []
        for tag, _ in ARMS:
            rows = [r for (k, _i), r in csvrows(tag).items() if k == s]
            cells.append(str(sum(1 for r in rows if r["decision"] == "confirm" and not int(r["equiv"]))) if rows else "—")
        lines.append(f"| {s} | " + " | ".join(cells) + " |")
    (HERE / "RESULTS_014.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:14]))


if __name__ == "__main__":
    main()
