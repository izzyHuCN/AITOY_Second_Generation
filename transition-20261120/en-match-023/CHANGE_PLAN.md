# EN-MATCH-023 变更计划（A1 声学-only 数字救援）

日期：2026-11-20
基线：EN-MATCH-022（566 项冻结，route_checks=860，freeze_sha256 `b7ea259eae8d37afdefaa139ef92529290758cdc030a5269aadf4ae18fe71338`）
范围：仅 `english/hotword_spot.py` 的声学救援分支与对应测试；不换 ASR 模型、不改 native、不重训、不动内容。

## 为什么做

EN-MATCH-022 的 25 条真人录音重放中，`stary w` / `story w` 的文本候选为空（body 只有 `w`，与 one/two 的正文相似度为 0），所以旧的“正文相似度 .55”门禁直接把它们挡在救援之外，最终 `fallback.unclear`。但同一批声学分数显示：
- `stary w`：`story one` 分数 −3.25，`story two` −16.25，差距 13.0；
- `story w`：`story one` −2.0，`story two` −16.25，差距 14.25。

这类请求的**文本已经不可用，声学仍可区分**。022 的“noisy int4 A/B”也已确认不换模型：25 条安静录音上 noisy 修复 0 条、反而弄坏 1 条（`play honta canifuia`→`play hometa tanfonia`），因此继续在匹配层做有边界的救援。

## 改了什么

### 1. `english/hotword_spot.py`

新增常量：
- `ACOUSTIC_NUMBER_MIN_PER_FRAME=-.30`
- `ACOUSTIC_NUMBER_MIN_GAP=8.0`
- `ACOUSTIC_NUMBER_MAX_BODY=5`

在 `propose()` 的数字分支，当**文本候选 `rows` 为空**且 body 去空格长度 ≤5 时：
1. 对 `order[kind]` 的全部数字候选做 `score_phrase(head + ' ' + number_word(index))`；
2. 至少要有 2 个候选；
3. 第一名与第二名的原始分差必须 ≥8.0；
4. 第一名 `score / frames` 必须 ≥−.30；
5. `_covered(best.span, greedy_span)` 必须通过；
6. 返回 `mode='number_acoustic'`、`text_score=0.0`。

这条路径**不直接播放**：`rescue()` 只调用 `dialogue.ask_media(entry, raw)`，返回 `media.name_confirmation` + `requires_confirmation=True`，说 yes 才播。

### 2. `english/holiday_checks.py`

新增 `test_02d_acoustic_only_number_rescue_asks_one_confirmation`：
- 假打分器让 `stary w` 的 `story one` 明显胜出，断言返回 `media.name_confirmation`、S001、`rescue_mode='number_acoustic'`；
- 假打分器让 `track aeion` 的 `eight/one` 差距不足，断言仍是 `fallback.unclear`。

### 3. `english/run.ps1`

`-Check` 指向 `transition-20261120/en-match-023/verification-tools/verify_runtime_023.py`，报告前缀 `en-match-023-`。

## 冻结

- `FROZEN_RUNTIME_023.json`：566 项，从 022 派生，仅更新 `english/hotword_spot.py` 与 `english/run.ps1`。
- freeze SHA256：`854ee949f8aba0c0e4fa94e0f50a29b5052ef86b56d6e132278a0908ca50e33c`
- `run.ps1 -Check`：`passed=true`，`route_checks=863`，`elapsed_s≈30`，`devices_opened=false`。

## 明确不做

- 不把 `track a tin` / `track aeion` 强行救成数字；它们证据不足，保持 unclear。
- 不改 `number_frame` 去接受含 `a` 的 body。
- 不换 noisy int4；A/B 证据不支持。
- 不声称 S3 实测或儿童听感通过；本轮全部是 PC 回放。
