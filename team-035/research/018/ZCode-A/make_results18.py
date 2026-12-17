"""018 ZCode-A · assemble RESULTS_018.md from the run and evaluation artifacts."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SETS = ["dev200", "user64_orig", "user64_para", "diag40", "hist98", "f011", "oos50"]
LABEL = {"dev200": "S04 全200", "user64_orig": "用户64·原句23",
         "user64_para": "用户64·改述41", "diag40": "历史40", "hist98": "历史98",
         "f011": "首录100", "oos50": "库外50(实为20条)"}


def j(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def rows(tag):
    p = HERE / f"EVAL18_{tag}.csv"
    if not p.exists():
        return {}
    with p.open(encoding="utf-8-sig") as f:
        return {(r["set"], r["id"]): r for r in csv.DictReader(f)}


def cell(ev, name):
    s = (ev or {}).get("sets", {}).get(name)
    if not s:
        return "—"
    if name == "oos50":
        return f"{s['decision'].get('accept', 0)}/{s['n']}"
    return f"{s['exact']}/{s['equiv']}/{s['top3']}"


def main():
    L = ["# 018 ZCode-A 结果（配对槽：同V合成 vs 同V真人）", "",
         "每步 21 位：9 旧真人 + 6 共同合成 + 2 配对 + 4 新遍；两臂文本、顺序、步数相同，"
         "仅配对槽换源。X1 起点、P7 原参数、lr 1e-4、200 步。",
         "单元格：严格V/同答/前三；库外为 accept 数/条数。", "",
         "| 种子 | 臂 | 步 | S04 全200 | 用户·原23 | 用户·改41 | 历史40 | 历史98 | 首录100 | 库外 |",
         "|---|---|---:|---|---|---|---|---|---|---|"]
    for seed in (1401, 1402):
        for arm, label in (("k", "对照·同V合成"), ("p", "实验·同V真人")):
            for step in (50, 100, 200):
                cands = [f"final2_{arm}{seed}_s{step}", f"final_{arm}{seed}_s{step}", f"prov_{arm}{seed}_s{step}" if arm == "k"
                         else f"x_{arm}{seed}_s{step}"]
                if step == 200:
                    cands.insert(1, f"final2_{arm}{seed}")
                tag = next((t for t in cands if (HERE / f"EVAL18_{t}.json").exists()), None)
                if not tag:
                    continue
                ev = j(HERE / f"EVAL18_{tag}.json")
                L.append(f"| {seed} | {label} | {step} | " +
                         " | ".join(cell(ev, s) for s in SETS) + " |")
    exp_ready = any((HERE / f"EVAL18_final2_p{seed}.json").exists() for seed in (1401, 1402)) or \
        any((HERE / f"EVAL18_x_p{seed}_s200.json").exists() for seed in (1401, 1402))
    if not exp_ready:
        L += ["", "> **阶段状态**：实验臂未启动。按 018 任务约定，训练只取 Harness-A 已审核合格项，"
                  "实验臂必须等 `PASS.jsonl` 白名单锁定后才训练；本表只含对照臂（临时全池计划）。"
                  "白名单到达后重建计划、对照复跑，再跑实验臂。"]
    L += ["", "## 200 步增失（实验 vs 同种子对照）", "",
          "| 种子 | 集合 | 救回 | 丢失 | 净 |", "|---|---|---|---:|---:|"]
    any_loss = False
    for seed in (1401, 1402):
        A = rows(f"final2_p{seed}") or rows(f"final2_p{seed}_s200") or rows(f"final_p{seed}_s200") or rows(f"x_p{seed}_s200")
        B = rows(f"final2_k{seed}") or rows(f"final2_k{seed}_s200") or rows(f"final_k{seed}_s200") or rows(f"prov_k{seed}_s200")
        for s in SETS:
            if not A or not B:
                continue
            ids = [i for (k, i) in A if k == s and (k, i) in B]
            win = [i for i in ids if int(A[(s, i)]["equiv"]) and not int(B[(s, i)]["equiv"])]
            loss = [i for i in ids if int(B[(s, i)]["equiv"]) and not int(A[(s, i)]["equiv"])]
            any_loss = True
            L.append(f"| {seed} | {LABEL[s]} | {', '.join(win) or '—'} | {', '.join(loss) or '—'} | {len(win) - len(loss)} |")
    if not any_loss:
        L.append("| — | — | 实验未启动 | — | — |")

    L += ["", "## 每臂梯度与帧数（200 步）", "",
          "| 运行 | 臂 | 步 | 总帧数 | 梯度均值 old/synth/pair/new | 末步 loss | 权重 SHA |",
          "|---|---|---:|---:|---|---:|---|"]
    for rid in ("final2_k1401", "final2_p1401", "final2_k1402", "final2_p1402", "final_k1401", "final_p1401", "final_k1402", "final_p1402",
                "prov_k1401", "prov_k1402", "x_p1401", "x_p1402"):
        t = j(HERE / f"TRAIN18_{rid}.json")
        if not t:
            continue
        g = t.get("grad_mean", {})
        L.append(f"| {rid} | {t['arm']}·{t['pair_source']} | {t['steps']} | {t['frames_total']:,} | "
                 f"{g.get('old')}/{g.get('synth')}/{g.get('pair')}/{g.get('new')} | "
                 f"{t['loss_last']} | `{t['weight_sha256_final'][:12]}` |")

    L += ["", "## 决策分列（200 步）", "",
          "| 种子 | 臂 | 集合 | accept 对/错 | confirm 对/错 |", "|---|---|---|---|---|"]
    for seed in (1401, 1402):
        for arm, label in (("k", "对照"), ("p", "实验")):
            cands = [f"final2_{arm}{seed}_s200", f"final2_{arm}{seed}", f"final_{arm}{seed}_s200", f"prov_{arm}{seed}_s200" if arm == "k"
                     else f"x_{arm}{seed}_s200"]
            tag = next((t for t in cands if (HERE / f"EVAL18_{t}.json").exists()), None)
            ev = j(HERE / f"EVAL18_{tag}.json") if tag else None
            if not ev:
                continue
            for s in SETS:
                x = ev["sets"].get(s)
                if x:
                    L.append(f"| {seed} | {label} | {LABEL[s]} | {x['accept_correct']}/{x['accept_wrong']} | "
                             f"{x['confirm_correct']}/{x['confirm_wrong']} |")
    (HERE / "RESULTS_018.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:14]))


if __name__ == "__main__":
    main()
