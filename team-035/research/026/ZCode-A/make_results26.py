"""026 ZCode-A · render RESULTS_026.md from SUMMARY_026.json."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
O = HERE / "026out"


def main():
    s = json.loads((O / "SUMMARY_026.json").read_text(encoding="utf-8"))
    r = json.loads((O / "RECONCILE_026.json").read_text(encoding="utf-8"))
    m = json.loads((O / "META_026.json").read_text(encoding="utf-8"))
    L = ["# 026 ZCode-A 结果（X1 vs C250 同输入成本，PC CPU batch=1 单线程）", "",
         f"预算 {s['budget_s']}s；完成 wave 数 {s['waves_done']}（每 wave 每人 12 条=4 短/4 中/4 长，"
         "每 tertile 取 max-RMS 升序的 0/1/中位/3/4 分位）；repeats={}；计时器开销 {:.1f} ns/call；"
         "系统忙时 before/after = {}/{}%。".format(s["repeats"], s["timer_overhead_ns_per_call"],
                                                s["system_busy_percent_before"], s["system_busy_percent_after"]),
         "**注意**：`ctc_scores_ms` 是 Python 对全部 1000 句的穷举 CTC 评分（PC），不是固件耗时；"
         "`rtf_acoustic` 仅含 peak04 判定+前处理+卷积+BiGRU+输出，不含 1000 句评分/决策。", "",
         "## 1. 热态中位/P95（ms；按 arch）", "",
         "| 阶段 | X1 median | X1 P95 | C250 median | C250 P95 |", "|---|---:|---:|---:|---:|"]
    stages = ["peak04_ms", "pre_ms", "conv_ms", "gru_ms", "fc_ms", "acoustic_ms",
              "ctc_scores_ms", "rank_ms", "greedy_regret_ms", "action_ms", "decision_ms", "total_ms"]
    for st in stages:
        a = s["warm"]["X1"].get(st, {}); b = s["warm"]["C250"].get(st, {})
        L.append(f"| {st} | {a.get('median','—')} | {a.get('p95','—')} | {b.get('median','—')} | {b.get('p95','—')} |")
    for st in ("rtf_acoustic", "rtf_total_pc"):
        a = s["warm"]["X1"].get(st, {}); b = s["warm"]["C250"].get(st, {})
        L.append(f"| {st} | {a.get('median','—')} | {a.get('p95','—')} | {b.get('median','—')} | {b.get('p95','—')} |")
    L += ["", "热态样本数：X1={}、C250={}（每 model×item×repeat 一条）。".format(
        s["warm"]["X1"]["n"], s["warm"]["C250"]["n"]),
        "", "## 2. 按音频秒数分箱（热态，中位）", "",
        "| 箱 | arch | runs | items | 音频中位 s | total ms 中位/P95 | acoustic ms | ctc_scores ms | RTF acoustic | RTF total PC |",
        "|---|---|---:|---:|---:|---|---:|---:|---:|---:|"]
    for arch in ("X1", "C250"):
        for b, v in s[f"by_audio_bin_{arch}"].items():
            L.append(f"| {b} | {arch} | {v['n_runs']} | {v['items']} | {v['audio_sec_median']} | "
                     f"{v['total_ms_median']}/{v['total_ms_p95']} | {v['acoustic_ms_median']} | "
                     f"{v['ctc_scores_ms_median']} | {v['rtf_acoustic_median']} | {v['rtf_total_pc_median']} |")
    L += ["", "## 3. 冷态（每模型 load 后首次推理，不含 load；详见 META load_ms）", "",
          "| arch | n | acoustic 中位 | ctc_scores 中位 | decision 中位 | total 中位 ms | RTF acoustic 中位 |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for arch in ("X1", "C250"):
        c = s["cold"][arch]
        L.append(f"| {arch} | {c['n']} | {c.get('acoustic_ms',{}).get('median')} | "
                 f"{c.get('ctc_scores_ms',{}).get('median')} | {c.get('decision_ms',{}).get('median')} | "
                 f"{c.get('total_ms',{}).get('median')} | {c.get('rtf_acoustic',{}).get('median')} |")
    L += ["", "## 4. 逐行对账原评分", "",
          f"- 抽查 {r['checked']} 个 model-item 与原 EVAL 表逐字段比较（按 effective kind: peak04→wide，否则 orig）："
          f"**不一致行 {len(r['mismatches'])}**。",
          f"- 最大绝对差：{json.dumps(r['max_diff'], ensure_ascii=False)}。"]
    L += ["", "## 5. 模型与输入哈希", "",
          "| model tag | 文件 SHA256 | 权重 SHA256 | params | load_ms |", "|---|---|---|---:|---:|"]
    for tag, mm in sorted(m["models"].items()):
        L.append(f"| {tag} | `{mm['file_sha256'][:16]}` | `{str(mm['weight_sha256'])[:16]}` | "
                 f"{mm['params']} | {mm['load_ms']} |")
    L += ["", "抽样 logp、字典顺序（29 词表、1000 句库顺序）与 PCM/模型哈希见 `026out/LOGP_026.npz`、"
          "`026out/META_026.json`、`026out/TIMING_026.csv`。"]
    (HERE / "RESULTS_026.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:16]))


if __name__ == "__main__":
    main()
