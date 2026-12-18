"""022 ZCode-A · results tables for leave-one-speaker-out folds vs same-seed K controls."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def j(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def rows(tag):
    p = HERE / f"EVAL22_{tag}.csv"
    if not p.exists():
        return {}
    with p.open(encoding="utf-8-sig") as f:
        return {(r["id"], r["kind"]): r for r in csv.DictReader(f)}


def main():
    L = ["# 022 ZCode-A 结果（留一说话人折，400 步为主）", "",
         "每折从未见过该说话人音频的 010-X1 起训 400 步；对照为同种子同步数 020 K 权重"
         "（只用合成配对）。评测只用目标说话人原 200 条，冻结 P7 0.02 + 全 1000 句 CTC。",
         "单元格：严格V/同答/前三；用户改述与库外不适用于本表。", "",
         "| 说话人 | 种子 | 步 | 模型 | n | 严格V | 同答 | 前三 | new=confirm/retry/neutral | trigger | peak04 |",
         "|---|---|---:|---|---:|---:|---:|---:|---|---:|---:|"]
    for sp in ("S01", "S02", "S03"):
        for seed in (1401, 1402):
            for step, kind in ((400, "主"), (200, "次")):
                for role, tag in (("折", f"F_{sp}_{seed}_{step}"), ("K", f"K_{seed}_{step}_{sp}")):
                    d = j(HERE / f"EVAL22_{tag}.json")
                    if not d:
                        continue
                    a = d["all"]
                    L.append(f"| {sp} | {seed} | {step} | {role}·{kind} | {a['n']} | {a['exact']} | "
                             f"{a['equiv']} | {a['top3']} | {a['new']} | {a['triggers']} | {a['peak04']} |")
    L += ["", "## 400 步折 vs 同种子 K 配对增失（200 条全量）", "",
          "| 说话人 | 种子 | 同答 折/K | 净 | 救回 | 丢失 | 严格V 折/K | 前三 折/K |", "|---|---|---|---:|---|---|---|---|"]
    for sp in ("S01", "S02", "S03"):
        for seed in (1401, 1402):
            f = j(HERE / f"EVAL22_F_{sp}_{seed}_400.json")
            k = j(HERE / f"EVAL22_K_{seed}_400_{sp}.json")
            if not f or not k:
                continue
            A, B = rows(f"F_{sp}_{seed}_400"), rows(f"K_{seed}_400_{sp}")
            ids = [i for (i, kind) in A if kind == "orig" and (i, "orig") in B]
            win = [i for i in ids if A[(i, "orig")]["equiv"] == "1" and B[(i, "orig")]["equiv"] == "0"]
            loss = [i for i in ids if B[(i, "orig")]["equiv"] == "1" and A[(i, "orig")]["equiv"] == "0"]
            L.append(f"| {sp} | {seed} | {f['all']['equiv']}/{k['all']['equiv']} | "
                     f"{f['all']['equiv'] - k['all']['equiv']:+d} | {', '.join(win) or '—'} | "
                     f"{', '.join(loss) or '—'} | {f['all']['exact']}/{k['all']['exact']} | "
                     f"{f['all']['top3']}/{k['all']['top3']} |")
    L += ["", "## H-A 质检分层（400 步，折/K 同答）", "",
          "| 说话人 | 种子 | 层 | n | 折 同答 | K 同答 | 折 严格V | 折 前三 |", "|---|---|---|---:|---:|---:|---:|---:|"]
    for sp in ("S01", "S02", "S03"):
        for seed in (1401, 1402):
            d = j(HERE / f"EVAL22_F_{sp}_{seed}_400.json")
            k = j(HERE / f"EVAL22_K_{seed}_400_{sp}.json")
            if not d:
                continue
            for dec, x in (d.get("strata") or {}).items():
                kx = ((k or {}).get("strata") or {}).get(dec, {})
                L.append(f"| {sp} | {seed} | {dec} | {x['n']} | {x['equiv']} | {kx.get('equiv', '—')} | "
                         f"{x['exact']} | {x['top3']} |")
    L += ["", "## peak04 触发项复测（400 步）", "",
          "| 说话人 | 种子 | 模型 | 触发/peak04 | 原 P7 同答 | peak04 宽裁 同答 | 原/宽 严格V |", "|---|---|---|---:|---:|---:|---|"]
    for sp in ("S01", "S02", "S03"):
        for seed in (1401, 1402):
            for role, tag in (("折", f"F_{sp}_{seed}_400"), ("K", f"K_{seed}_400_{sp}")):
                d = j(HERE / f"EVAL22_{tag}.json")
                if not d:
                    continue
                po = d.get("peak04_orig") or {}
                pw = d.get("peak04_wide") or {}
                tr = d.get("trigger") or {}
                L.append(f"| {sp} | {seed} | {role} | {tr.get('n', 0)}/{po.get('n', 0)} | "
                         f"{po.get('equiv', '—')} | {pw.get('equiv', '—')} | "
                         f"{po.get('exact', '—')}/{pw.get('exact', '—')} |")
    L += ["", "> 说明：折模型训练时完全不含该说话人音频；K 对照仅用同句合成。"
              "S04 结果沿用 020，不在本表重报为泛化。200 步为次要检查点，主比较为 400 步。"]
    (HERE / "RESULTS_022.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:14]))


if __name__ == "__main__":
    main()
