# EN-MATCH-022 报告（受损数字只确认 + 标题阈值 .60）

日期：2026-11-20
状态：冻结通过（只读自检；未开设备、未做真人/儿童/S3 验收）
基线：EN-MATCH-021

## 1. 结论

022 只改文本匹配层，解决两件可验证的事：

1. 受损数字点播不再掉进 `fallback.unclear`：`story to` / `play stary to` / `story number to` 现在只问 yes/no，proposed S002，确认后才播。
2. `play honta canifuia` 的 M043 确认恢复：标题中间档阈值 .62→.60，margin 仍 .15。

不换 ASR 模型，不改 native，不重训。剩余 5 条 fixture MISS 都是 ASR 丢字/坏词，文本层无法可靠救，留给 A2 或后续 native 方案。

## 2. 冻结与自检

- 冻结：`transition-20261120/en-match-022/FROZEN_RUNTIME_022.json`，566 文件。
- freeze_sha256：`b7ea259eae8d37afdefaa139ef92529290758cdc030a5269aadf4ae18fe71338`
- `english/run.ps1 -Check`：passed=true，frozen_inputs=566，route_checks=860，elapsed≈27.3s，devices_opened=false。
- 新增 flags：`en_match_022_number_repair_confirm_only=true`；021 及更早 flags 全部保留。
- 汇报目录：`english/reports/en-match-022-6ef58d9224814eba8396cd3175c03a65`。

## 3. 路由行为

| 输入（asr_final） | 022 行为 |
|---|---|
| `story to` | `media.number_confirmation`，proposed S002；yes → S002 |
| `play stary to` | 同上 |
| `story number to` | 同上 |
| `story two` | `media.catalog_number`，直接 S002 |
| `play honta canifuia` | `media.name_confirmation`，proposed M043 |
| `track a tin` | `fallback.unclear`，不进确认 |
| `sorry to` | 不进入数字修复 |
| `track eeen`（历史 fixture） | 真实 wav 当前解码 `track eighty one` → M081；fixture 文本过期 |

## 4. 测试

- 19 项 unittest 全绿（含新增 `test_02c_damaged_number_requests_only_confirm`）。
- 45 条 fixture：historical_user 12/16、holdout_request 6/7、holdout_negative 20/20、non_speech 2/2；总请求 23 中 18 resolved，播错 0，负例/非语音误执行 0。
- 剩余 MISS：`stary w`、`story w`、`track aeion`、`track a tin`、`track eeen`（最后一条为过期 fixture 文本）。
- 25 条真人录音重放（`asr-a-001/replay_route_022.json`）：24 条有效请求中 18 条落到 play/confirm，6 条仍 unclear（`stary w`、`story w`、`track aeion`、`track a tin`、`one is eight`、`w christmas`），0 条播错；`play honta canifuia` 已从 fallback 变为 M043 确认。

## 5. 未做 / 风险

- 未做真人、儿童、玩具喇叭、S3 验收；这些必须另跑 20 轮/15 分钟。
- `stary w` 等丢字仍会 unclear；A2 需要 100–300 句儿童+玩具喇叭录音，本轮没有录。
- 阈值 .60 是窄幅调整；45 条负例仍 0 误执行，但真实噪声下需继续观察。
- 未改 native；没有解码偏置/hotword 接口。

## 6. 回退

回到 021：`git`/备份中取 `transition-20261120/en-match-021/` 与对应 `english/media_names.py`、`english/holiday_dialogue.py`、`english/run.ps1`；或按 `baseline/PRE_022_SHA256.tsv` 的三份旧 SHA 校验回退文件。
