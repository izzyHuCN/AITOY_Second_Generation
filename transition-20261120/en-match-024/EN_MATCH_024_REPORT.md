# EN-MATCH-024 报告：清理后冻结基线

## 结论

**通过。** 删除 `transition-20261117/` 后，EN-MATCH-023 的冻结检查不再可复验；EN-MATCH-024 把冻结清单从 566 项收敛为 542 项，保留原有 863 条路由断言与全部行为 flags，`run.ps1 -Check` 恢复 `passed=true`。

这不是功能版本，也不是内容版本。运行时行为、阈值、内容均未改；它只让清理后的工作区重新拥有一个可完整复验的基线。

## 证据

| 项 | 值 |
|---|---|
| 失败现象 | `AssertionError("Frozen input mismatch: [...24 个 transition-20261117/... 文件...]")` |
| 移除文件数 | 24（全部位于 `transition-20261117/`） |
| 保留冻结文件 | 542 |
| 检查入口 | `english/run.ps1 -Check` → `verify_runtime_024.py` |
| release | EN-MATCH-024 |
| passed | true |
| route_checks | 863 |
| stories / named_media | 61 / 142 |
| freeze_sha256 | `1e3acdfabb4ab4975408fb588baf02567b9bc9627d00c9b987762438298dfb71` |
| devices_opened | false |
| 报告目录 | `english/reports/en-match-024-fe455265529f426c8bc471e2832dba0f` |

## 继承的行为断言

024 仍验证：023 声学数字救援（`en_match_023_acoustic_number_rescue=true`、2 条已识别）、022 受损数字只确认、021 每次可听打断提示、020 UI 文案、019 一次短按/问候/数字门限、018 打断与节日修复、017 声学救援、016 节日问句与确认分层。

## 边界

- 023 本地已不可复验，保留为历史记录；024 是清理后的可验证基线。
- 未新增真机录音、未改 ASR 模型、未做 S3/儿童验收。
- 未开麦克风/声卡/串口/烧录。

## 产物

- `transition-20261120/en-match-024/FROZEN_RUNTIME_024.json`
- `transition-20261120/en-match-024/verification-tools/verify_runtime_024.py`
- `transition-20261120/en-match-024/tools/make_freeze_024.py`
- `transition-20261120/en-match-024/tools/make_verifier_024.py`
- `transition-20261120/en-match-024/CHANGE_PLAN.md`
- `transition-20261120/en-match-024/EN_MATCH_024_REPORT.md`
