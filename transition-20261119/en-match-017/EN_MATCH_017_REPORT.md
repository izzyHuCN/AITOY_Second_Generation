# EN-MATCH-017 报告：声学二次意见（数字可救，标题暂不可救）

日期：2026-11-19
批次：`transition-20261119/en-match-017/`
运行时：EN-MATCH-017（supersedes EN-MATCH-016）

## 1. 一句话结论

现役 BabyTalk 解码器其实"听得见"部分被听坏的编号：**`stary w` / `story w` 能可靠还原成 "story one"（S001）**，但 `track aeion` / `track a tin` 的声学证据指向错误编号，**拒绝救援是正确的**。标题类救援机制已上线，但在真实失败样例 `play honta canifuia` 上正确项只排第 4，**物理不可救**，因此当前不产生任何真实收益——保留机制，等有新的失败样例再评估。

## 2. 做了什么

失败决策（`fallback.unclear` / `music.name_unknown`）后，用 `host_score_phrase` 对候选短语重新打分，得到"声学二次意见"，**只允许问、不允许播**：

- **数字路径**：`story/track + 编号`，枚举全部 61 篇故事 / 81 首音乐（canonical 短语用规范词，如 "story one"，而不是幻觉文本 "stary one"）。
- **标题路径**：对全部 142 个 call name 打 `prefix + call_name`，要求文本分 ≥0.55 才允许成为候选。
- **门槛**：数字 pf ≥ −0.40 且 margin ≥ 0.40；标题 pf ≥ −0.70、margin ≥ 0.30、文本分 ≥0.55；覆盖率用 **greedy span**（±8 帧），不用总帧数（短语分只覆盖短语自身区间，不惩罚尾部）。
- **守卫**：否定/推迟/疑问/转述词直接不救援；`yes`/`what is christmas` 之类非点播请求不救援；编号体必须像编号（`story please` 不会被当成编号请求）。

## 3. 16 条真实录音前后对照

来源：session `89373eaf03bc4c03b85b675aa6999177`（`english/output/asr-captures/`）。"救援"列空表示未触发。

| # | greedy 转写 | 参考 | 改前决策 | 改后决策 | 救援 |
|---|---|---|---|---|---|
| 0001 | stary w | story one | fallback.unclear | **confirm S001** | 数字 pf −0.295 / margin 1.114 |
| 0002 | story w | story one | fallback.unclear | **confirm S001** | 数字 pf −0.133 / margin 0.733 |
| 0003 | story one | story one | catalog_number | catalog_number | — |
| 0004 | track one | track one | catalog_number | catalog_number | — |
| 0005 | track aeion | eighty one | fallback.unclear | fallback.unclear | 拒（正确项排第 4，pf −0.545 / margin 0.102） |
| 0006 | track a tin | eighty one | fallback.unclear | fallback.unclear | 拒（正确项排第 9，pf −0.26 / margin 0.177） |
| 0007 | track eighty one | eighty one | catalog_number | catalog_number | — |
| 0008 | play hone califonnia | Hotel California | name_confirmation M043 | 同 | 未触发（已解决） |
| 0009 | blay home tow california | Hotel California | name_confirmation M043 | 同 | 未触发 |
| 0010 | play hunaeu califonnia | Hotel California | name_confirmation M043 | 同 | 未触发 |
| 0011 | play honta canifuia | Hotel California | fallback.unclear | fallback.unclear | **拒：声学 top 是 Hometown/Heart/Goat，M043 仅第 4** |
| 0012 | play hotel califonnia | Hotel California | name_confirmation M043 | 同 | 未触发 |
| 0013 | yes | 控制词 | fallback.unclear | fallback.unclear | — |
| 0014 | play a fair tree | The Fir Tree | name_confirmation S001 | 同 | 未触发 |
| 0015 | play de lito match grow | The Little Match Girl | name_confirmation S002 | 同 | 未触发 |
| 0016 | play the peach boy | The Peach Boy | media.exact S010 | 同 | 未触发 |

## 4. 关键发现：分数尺度随 DLL profile 变

同一批音频，同一批短语：

- **legacy DLL**（`babytalk_host.dll`）：`play honta canifuia` 的声学 top1 曾是 M043，`track aeion` 的正确项排第 1。
- **compiled_e12_v1 DLL**（现役）：M043 掉到第 4（−0.712，top1 Hometown −0.346），`track aeion` 正确项掉到第 4。

→ **结论：任何阈值必须在"实际运行的那份二进制"上校准**。此前基于 legacy 的调研结论（"标题类也能救"）已作废，不能作为验收证据。这也是本批次最终只救 2 条、而不是 4–5 条的原因。

## 5. 守卫与回归

- 乐观打分器（任何短语都给 `(0.0, 0, 20)`）下，22 条守卫用例 **全部不救援**，含：`play a game with me`、`play the litt match girl later`、`play honta canifuia`、`track a tin`、`track aeion`、`what is christmas`、`yes`、否定/转述/疑问句等。
- 45 条 fixture 回归：与 EN-MATCH-016 **完全一致**（requests 16/23 resolved、播错 0、负例 22 条误播 0 / 误确认 0）。

## 6. 冻结数字

`run.ps1 -Check`（报告目录 `english/reports/en-match-017-89dbda3458934efc8d461ac9e3cf334d/`）：

```
passed=true  release=EN-MATCH-017  frozen_inputs=566  route_checks=830
stories=61    story_records_verified=20730   named_media=142
normalized_music=81   real_native_story_boundary_segments=122
en_match_017_acoustic_rescue=true
elapsed_s≈22.8
```

新增冻结文件：`english/hotword_spot.py`；变更冻结文件：`engines.py`、`holiday_dialogue.py`、`holiday_runtime.py`、`run.ps1`。

## 7. 代价与残余风险

- 标题路径每次失败要做 142 次短语打分；PC 上 <0.2 s，**S3 上未实测**（上板时必须改成"只打域内前 K 个候选"或离线预算）。
- 救援只能提升"编号类"召回，对 `track aeion`/`track a tin` 这类**声学证据错误**无能为力；这类样本的下一步不是偏置，而是**受限语法 + 让用户说数字**（或换更强模型，属合同变更）。
- 救援仍可能把"听起来像编号"的句子变成一次多余的确认（不会误播），属于可接受代价。

## 8. 用户可测

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -Command "cd C:\AITOY_NEW\Second_Generation\english; powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1 -SaveASRSamples"
```

测法：先说 "story one"（应直接播 The Fir Tree）；再故意含糊说 "story w"（应问 "Did you mean this story? The Fir Tree."）；说 "no" 应取消。日志里看 `acoustic_rescue: true` 与 `rescue_call_name`。
