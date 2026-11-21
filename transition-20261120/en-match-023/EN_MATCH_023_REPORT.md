# EN-MATCH-023 报告：A1 声学-only 数字救援

日期：2026-11-20
状态：**已冻结、已通过只读自检**；未开麦克风/声卡/串口/烧录，未做 S3/儿童验收。

## 一、结论

1. **不换 noisy int4。** 25 条真人录音的 A/B 中，clean 模型 11 条非拒绝，noisy 10 条；noisy 修复 0 条，反而把 `play honta canifuia` 变成 `play hometa tanfonia` 后 unclear。该批录音 SNR 约 70dB，不是板载噪声集；公开 noisy 收益不能直接套用。
2. **声学-only 数字救援落地。** 对“文本已坏、声学仍可分”的短数字请求，新增一条只问不播的救援路径。25 条真人录音中：
   - `stary w` → `media.name_confirmation`，S001（The Fir Tree），`rescue_mode='number_acoustic'`，per_frame −0.12，margin 0.454；
   - `story w` → 同样 S001，per_frame −0.062，margin 0.344；
   - 两者在 022 都是 `fallback.unclear`。
3. **弱证据仍拒绝。** `track aeion`（top eight −12.0，second one −14.25，gap 2.25）与 `track a tin`（top ten −6.25，second eight −10.5，gap 4.25）保持 `fallback.unclear`，没有被强行救成数字。
4. **不播错。** 所有救援结果都是 `requires_confirmation=True`；本轮 25 条录音重放中，播错 0 条。

## 二、数字

| 项目 | 022 | 023 |
|---|---:|---:|
| 有效真人请求 | 24 | 24 |
| resolved（播/确认） | 18 | **20** |
| 仍 unclear | 6 | 4（另有 1 条非请求的 `yes`） |
| 播错 | 0 | 0 |
| 45 条 fixture | 18/23 | 18/23（纯文本层不变） |
| route_checks | 860 | **863** |
| unittest | 19 | **20** |
| 冻结文件 | 566 | 566 |
| freeze SHA256 | `b7ea259e…1338` | `854ee949…e33c` |

> 20/24 = 83.3%，已达 A1 的“点播/控制意图 ≥80%”门槛；但这是**小样本 PC 回放**，不等于板载噪声/儿童真机也达标。

## 三、证据

- `transition-20261120/asr-a-001/replay_rescue.json`：25 条真人录音逐条记录 base/after/rescue/mode/call/per/margin。
- `transition-20261120/asr-a-001/eval_ab_022.py`、`ab_route_022.json`：clean vs noisy A/B。
- `english/reports/en-match-023-ae6ae7da1f034ba3a75f1ed86717e7f9/RESULT.json`：`run.ps1 -Check` 的原始结果。
- `transition-20261120/en-match-023/FROZEN_RUNTIME_023.json`：566 项冻结清单。

## 四、边界与风险

- **不是 ASR 识别率提升。** 它只把少量“文本坏、声学可分”的命令从 unclear 变成一次确认；WER/自由对话仍取决于模型和儿童域数据。
- **确认可能问错。** `stary w` 声学上更像 one，但孩子可能想说 two；确认句会报出具体故事名（The Fir Tree），说 no 即可，不会直接播。
- **未做 S3 实测。** `score_phrase` 的分数尺度依赖现役 compiled profile；S3 上必须重新校准阈值。
- **A2 仍需录音。** 100–300 句 6–9 岁儿童 + 玩具喇叭 + 房间噪声，才能判断是否要微调；没有这批数据，A1 的匹配层已接近天花板。

## 五、下一步

1. 用户真机 20 轮/15 分钟，观察两声学救援是否真的被儿童说“yes”，以及确认句是否拖慢体验。
2. A1 剩余：受限语法/域内词表重排；先做只读评估，不直接改现役。
3. A2：等儿童域录音；在此之前不训练、不换模型。
