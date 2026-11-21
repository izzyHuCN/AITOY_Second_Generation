# EN-MATCH-022 变更计划（受损数字只确认 + 标题阈值 .60）

日期：2026-11-20
基线：EN-MATCH-021（`FROZEN_RUNTIME_021.json`，566 文件，route_checks=851，freeze_sha256 `cd41c747…ece3`）
范围：只改文本匹配层，不换 ASR 模型、不改 native DLL、不重训、不动内容卡。

## 1. 触发证据

- 25 条真人录音重放（`transition-20261120/asr-a-001/replay_rescue.json`）：`stary w`、`story w`、`track aeion`、`track a tin` 的既有 `hotword_spot.rescue` 全部未触发（`rescue=null`）。根因是 ASR 丢字/坏词，现有文本与声学救援都救不回来。
- 同批 `play honta canifuia` 对 M043 的文本得分 .600，第二候选 .435，margin .165；当时 confirm 阈值 .62，差 .02 未进确认。
- 45 条 fixture 在 021 为 16/23，MISS 含 `stary w`、`story w`、`track aeion`、`track a tin`、`play honta canifuia`、`track eeen`。其中 `track eeen` 的真实 wav 当前解码为 `track eighty one`（直接 M081），是历史 fixture 文本过期。

## 2. 本批改动

### 2.1 `english/media_names.py`

- 把 `catalog_number()` 拆成 `_number_body()` + `_parse_number_body()` + `catalog_number()`，行为不变。
- 新增 `_HEAD_REPAIR={'stary':'story','starry':'story','stori':'story','trak':'track'}`、`_NUMBER_REPAIR={'to':'two','too':'two'}`。
- 新增 `catalog_number_repair(core)`：只修 request head 与末尾 `to/too`；若原文本已可解析，返回 None；调用方必须确认，不能直接播。
- `lookup()` 的中间档阈值 `.62→.60`，margin 仍 `.15`；最高档 `.85/.25` 不变。

### 2.2 `english/holiday_dialogue.py`

- 在 exact ordinal 之前插入 repaired 分支：
  - 有效范围：`_media_question`，`decision='media.number_confirmation'`，`number_repaired=True`，`catalog_number=n`；
  - 越界：`media.number_out_of_range`，不播。
- 该分支不直接返回播放动作；必须用户说 yes 后走既有 `media.confirmed`。

### 2.3 `english/run.ps1`

- `-Check` 指向 `transition-20261120/en-match-022/verification-tools/verify_runtime_022.py`，报告前缀 `en-match-022-`。

### 2.4 测试

- `english/holiday_checks.py` 新增 `test_02c_damaged_number_requests_only_confirm`，使用 production 1000 卡：
  - `story to` / `play stary to` / `story number to` 必须 `media.number_confirmation`，proposed S002；
  - 说 yes 后必须 `media.confirmed` S002；
  - `story two` 仍 `media.catalog_number` S002；
  - `track a tin` 不得进入任何 confirmation。

## 3. 验收门禁

- `run.ps1 -Check` passed=true，frozen_inputs=566，route_checks=860，`en_match_022_number_repair_confirm_only=true`。
- 19 项 unittest 全绿。
- 45 条 fixture：18/23 resolved，播错 0，负例/非语音 0 误执行。
- 不声称真人/儿童/S3 验收通过；本批没有开麦克风、声卡、串口或烧录。

## 4. 明确不做

- 不换 `citrinet256_noisy_int4`（25 条真人 A/B 未稳定胜出）。
- 不改 native 解码偏置，不重训。
- 不修 `stary w`/`story w`/`track aeion`/`track a tin` 的 ASR 丢字；这些留给 A2 微调或后续 native 方案。
- 不覆盖 018–021 冻结文件。
