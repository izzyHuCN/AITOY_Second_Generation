"""025 ZCode-A · merged results markdown from VERIFY_025/PAIRS_025."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    v = json.loads((HERE / "VERIFY_025.json").read_text(encoding="utf-8"))
    p = json.loads((HERE / "PAIRS_025.json").read_text(encoding="utf-8"))
    L = ["# 025 ZCode-A 结果（补完 024 七折；c250k vs 022 F，400 步主比较）", "",
         "全部 8 折从 010-X1 迁移 c250k，同折种子；冻结 P7 + 全 1000 句 CTC + peak04。"
         "原 200 条分母全部保留；另列 human20 分层。", "",
         "## 1. 400 步逐人（原裁剪 / 保护合并）", "",
         "| 留出 | 种子 | 臂 | 原裁剪 严格/同答/前三 | 保护 严格/同答/前三 | 正确/错误提名(保护) |",
         "|---|---|---|---|---|---|"]
    for sp, seed in [("S04", "1401"), ("S01", "1401"), ("S02", "1401"), ("S03", "1401"),
                     ("S04", "1402"), ("S01", "1402"), ("S02", "1402"), ("S03", "1402")]:
        tag = f"C250_{sp}_{seed}"
        if tag not in p:
            L.append(f"| {sp} | {seed} | pending | — | — | — |")
            continue
        for arm, key in (("022 F", "F"), ("C250", "C250")):
            m = p[tag][key]
            a = m["orig"]; b = m["protected"]
            L.append(f"| {sp} | {seed} | {arm} | {a['exact']}/{a['equiv']}/{a['top3']} | "
                     f"{b['exact']}/{b['equiv']}/{b['top3']} | {b['conf_ok']}/{b['conf_err']} |")
    L += ["", "## 2. 400 步配对得失（C250 vs F，保护合并）", "",
          "| 留出 | 种子 | 同答 F/C250 | 净 | 救回 | 丢失 |", "|---|---|---|---:|---|---|"]
    for sp, seed in [("S04", "1401"), ("S01", "1401"), ("S02", "1401"), ("S03", "1401"),
                     ("S04", "1402"), ("S01", "1402"), ("S02", "1402"), ("S03", "1402")]:
        tag = f"C250_{sp}_{seed}"
        if tag not in p:
            continue
        t = p[tag]
        L.append(f"| {sp} | {seed} | {t['F']['protected']['equiv']}/{t['C250']['protected']['equiv']} | "
                 f"{t['C250']['protected']['equiv'] - t['F']['protected']['equiv']:+d} | "
                 f"{len(t['gained_protected'])} | {len(t['lost_protected'])} |")
    L += ["", "## 3. 200 步（检查点同条件）", "",
          "| 留出 | 种子 | C250 原裁剪 严格/同答/前三 | C250 保护同答 | F(200) 保护同答 |", "|---|---|---|---|---|"]
    for sp, seed in [("S04", "1401"), ("S01", "1401"), ("S02", "1401"), ("S03", "1401"),
                     ("S04", "1402"), ("S01", "1402"), ("S02", "1402"), ("S03", "1402")]:
        tag = f"C250_{sp}_{seed}"
        t = p.get(tag, {})
        c2 = t.get("C250_200")
        f2 = t.get("F_200")
        if not c2:
            L.append(f"| {sp} | {seed} | pending | — | — |")
            continue
        L.append(f"| {sp} | {seed} | {c2['orig']['exact']}/{c2['orig']['equiv']}/{c2['orig']['top3']} | "
                 f"{c2['protected']['equiv']} | {f2['protected']['equiv'] if f2 else '—'} |")
    L += ["", "## 4. 回归集（按 (set,pcm_sha256,kind) 去重；new=confirm 原始计数）", "",
          "| 留出 | 种子 | 臂 | 行数 原读/改述/OOS/公开 | new 误提 原读/改述/OOS/公开 |", "|---|---|---|---|---|"]
    for sp, seed in [("S04", "1401"), ("S01", "1401"), ("S02", "1401"), ("S03", "1401"),
                     ("S04", "1402"), ("S01", "1402"), ("S02", "1402"), ("S03", "1402")]:
        tag = f"C250_{sp}_{seed}"
        reg = v["folds"].get(tag, {}).get("reg", {})
        for arm_out, arm in (("F", "F"), ("C250", "C")):
            if arm not in reg:
                L.append(f"| {sp} | {seed} | {arm_out} | pending | — |")
                continue
            g = reg[arm]
            L.append(f"| {sp} | {seed} | {arm_out} | "
                     f"{g['user_orig']['rows']}/{g['user_para']['rows']}/{g['oos50']['rows']}/{g['public100']['rows']} | "
                     f"{g['user_orig']['new_confirm']}/{g['user_para']['new_confirm']}/"
                     f"{g['oos50']['new_confirm']}/{g['public100']['new_confirm']} |")
    L += ["", "## 5. human20 分层（原 200 分母保留，仅旁路标记）", "",
          "| 留出 | 种子 | id | status/stratum | F 原/保护同答 | C250 原/保护同答 |", "|---|---|---|---|---|---|"]
    for h in v.get("human20", []):
        L.append(f"| {h['sp']} | {h['seed']} | {h['id']} | {h['status']}/{h['stratum']} | "
                 f"{h['F']['equiv_orig']}/{h['F']['equiv_prot']} | "
                 f"{h['C250']['equiv_orig']}/{h['C250']['equiv_prot']} |")
    L += ["", "## 6. 新增层梯度/位移与耗时", "",
          "| 运行 | 步2 grad >0 | 步20 grad >0 | 步20 位移范围 | wall_s | peak_mb |",
          "|---|---|---|---|---:|---:|"]
    for tag, f in v["folds"].items():
        g20 = f.get("new_grad_step20") or {}
        d20 = f.get("new_disp_step20") or {}
        rng = f"{min(d20.values()):.4g}–{max(d20.values()):.4g}" if d20 else "—"
        L.append(f"| {tag} | {all(x > 0 for x in (f.get('new_grad_step2') or {}).values())} | "
                 f"{all(x > 0 for x in g20.values())} | {rng} | {f.get('wall_s')} | {f.get('peak_mem_mb')} |")
    L += ["", "## 7. 评估文件哈希映射", "",
          "见 `VERIFY_025.json` 的 `eval_files`（每个 fold×{400,200,reg} 的 json/csv 相对路径、SHA256、权重 SHA 与行数）。"]
    (HERE / "RESULTS_025.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:18]))


if __name__ == "__main__":
    main()
