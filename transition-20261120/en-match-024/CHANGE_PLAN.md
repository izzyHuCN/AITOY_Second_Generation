# EN-MATCH-024 变更计划（清理后冻结基线）

- 日期：2026-11-20
- 类型：仅冻结清单清理，不改任何运行时行为、不改内容、不改测试阈值
- 起因：删除 `transition-20261117/`（已归档到私有 GitHub 快照）后，EN-MATCH-023 的 `run.ps1 -Check` 因 24 个该目录文件缺失报 `Frozen input mismatch`。
- 目标：产出一个在清理后工作区可完整复验的 566→542 项基线，保留 023 的全部行为断言。

## 变更

1. 新增 `transition-20261120/en-match-024/`。
2. `tools/make_freeze_024.py`：从 `FROZEN_RUNTIME_023.json` 过滤掉 `transition-20261117/` 前缀的 24 项，保留 542 项；同步更新 `english/run.ps1` 的哈希；写入 `cleanup_excluded_prefixes` 与 `cleanup_note`。
3. `tools/make_verifier_024.py`：复制 023 verifier，release/冻结文件名改为 024，新增 `en_match_024_cleanup_baseline=true`。
4. `english/run.ps1:19-20`：`-Check` 的报告前缀与 verifier 路径改为 024。
5. 生成 `FROZEN_RUNTIME_024.json`（542 文件）。

## 不变量

- 运行时源码、内容、阈值、路由行为均未改；只改冻结清单与检查入口。
- 023 的 `en_match_023_acoustic_number_rescue=true` 及其全部历史 flags 继续由 024 验证。
- 不覆盖 018–023 冻结文件；023 保留为历史基线。
- 未开麦克风/声卡/串口/烧录。

## 验收

`english\run.ps1 -Check`：`passed=true`、`release=EN-MATCH-024`、`frozen_inputs=542`、`route_checks=863`、`freeze_sha256=1e3acdfabb4ab4975408fb588baf02567b9bc9627d00c9b987762438298dfb71`。
