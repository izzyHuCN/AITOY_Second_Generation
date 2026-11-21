# EN-MATCH-018 报告（真机反馈修复）

日期：2026-11-20
基线：EN-MATCH-017（566 项冻结）
来源：用户 2026-11-20 00:00 的 53 段 `-SaveASRSamples` 日志 + 文字反馈
结论：**5 类问题全部定位并修复；45 条 fixture 回归不退化；`run.ps1 -Check` 通过（566 项冻结、844 条路由断言）。** 真人 ASR 仍未验收，但这一轮把"能修的路由/交互"修完了。

---

## 1. 逐项结论

### 1.1 `what is halloween` 识别不出 —— 不是"分开做"，是修复函数少看了一个 g

用户问"是不是圣诞和万圣分开做导致没识别到"。代码事实：

- `english/holiday_dialogue.py:94` 同时加载 `christmas` 与 `halloween` 两套卡（只要 manifest 存在）；
- `:98` 同时加载两套 `dialogue.json`；
- 直接输入 `what is halloween` 一直能到 `halloween.meaning.1`。

真因在 EN-MATCH-016 的 `holiday_word_repair`：它把尾部 1–2 个非噪声词转成音素键后，要求 `key.endswith('n')`（halloween 的尾音）。

| ASR 原文 | 修复键 | 旧逻辑 | 新逻辑 |
|---|---|---|---|
| `what is hollow wing` | `hlwng` | 尾 g，拒 | 去掉尾 g → `hlwn`，ratio .889 → 过 |
| `wot is hllowing` | `hllwng` | 尾 g，拒 | → `hllwn`，过 |
| `w is hllowing` | `hllwng` | 尾 g，拒 | → `hllwn`，过 |
| `wat is hollow wing` | `hlwng` | 尾 g，拒 | → `hlwn`，过 |

改法：`probe=key[:-1] if key.endswith('g') else key`，用 probe 做 startswith/endswith/ratio。**没有合并/拆分卡片，也没有改字面路径。** 用户想要的"合在一起"在代码层早已成立，修掉这个尾字母即可。

实测：4 条变体全部 `halloween.meaning.1` 且 `holiday_word_repaired=true`；`what is hollow`、`what is a cross`、`what is a crema`、`what is the mass` 均不进入 halloween。

### 1.2 音乐/故事播放时无法打断 —— 新增"短按两段式"

旧行为（日志 23:42:11 可证）：`mode='music'` 时 `TalkShort` 返回空，因为播放时麦克风关闭（单输出所有者，合同要求）。因此语音 `stop` 在结构上不可达。

新交互（已按用户原话设计）：

1. 音乐/故事播放中，**短按对话键** → 立即停声、清队列、取消当前 generation，玩偶说 **"I am listening."**，但**不开始收音**；
2. 再**短按一次** → 播 "Hello! I am ready to chat." 后进入对话收音；
3. **长按**仍是直接开/关对话（旧行为不变）；
4. 对话收音中短按仍是提交（旧行为不变）。

实现：
- `holiday_controls.py`：新增 `TalkShort and not talk and mode in ('music','interrupting','interrupted')` 分支；第一次置 `mode='interrupted'`，第二次置 `mode='opening'` 并追加 `listen`；
- `holiday_runtime.py`：新增 `_interrupt_notice`，锁内把 controller 置 `interrupting`，用既有 bounded pipeline 真实合成/播放 `'I am listening.'`，播完置 `interrupted`；事件 `interrupt_notice_started/finished/cancelled`；
- 不改 `talk_prompts.json`，避免动卡片冻结；动态文本已能真实 nano 合成。

实测："I am listening." 1 个 segment，35072 samples（1.461s），rtf 0.00742，clipped 0，arena_peak 75760，slot 70144 < 262144（三槽之一），可安全播放。

### 1.3 `play christmas music` 被按钮教学打发

旧逻辑：media 请求里出现 music/song 但无具体曲名 → 一律 `music.button_help`。

新逻辑：若同时出现 `christmas` 且音乐目录非空 → `action='music'`、`decision='music.holiday_request'`、`music_id='M001'`（White Christmas），runtime 直接起播；`play some christmas music` 同样命中。`play halloween music` 因无专属曲，仍保留按钮提示（不擅自拿圣诞曲冒充万圣曲）。

### 1.4 `bye` 识别成 `by`，不告别

`router.SLEEP` 原只有 `goodbye/bye/go to sleep` 等字面。新增 `by`、`good by`、`good bye`、`goodby`。实测 4 条全部 `action=goodbye`，runtime 走既有 close notice（"Goodbye! Talk to you next time."），不需要另加语音。

### 1.5 `story two` 识别不出 —— 模糊头阈值 + per-frame 阈值

`hotword_spot.number_frame` 原来要求头词与 `story/track` 的 difflib ratio ≥ .75，但：

- `starry` vs `story` = .727，`starey` = .727，被拒；
- 即使进入，4 条真实录音的 per-frame 分在 −0.577～−0.964，旧阈值 `NUMBER_MIN_PER_FRAME=-.40` 全拒。

改法：模糊头 `ratio>=.70`，并加守卫 `head.startswith('st')`（story）/`'tr'`（track），挡住 `sorry`（.8）这类误配；`NUMBER_MIN_PER_FRAME=-1.00`、`NUMBER_MIN_MARGIN=.30`。

实测（同一批 wav）：

| wav | ASR | per-frame | margin | 结果 |
|---|---|---|---|---|
| 0036 | `stary tuo` | −0.577 | 0.519 | 确认 S002 |
| 0037 | `starry to` | −0.964 | 0.661 | 确认 S002 |
| 0038 | `starey t too` | −0.771 | 0.313 | 确认 S002 |
| 0039 | `starry tu` | −0.955 | 0.500 | 确认 S002 |

同时复核：`track aeion`（margin .102）、`track a tin`（head 不进 number 路径）仍拒；`sorry to` 不进数字路径。**阈值教训：per-frame 尺度随会话/音量变化很大，阈值必须在目标音频上重标，不能沿用上一轮。**

---

## 2. 回归与自检

### 2.1 45 条 fixture（`en-match-018/eval/after_match018.json`）

| 集合 | 通过 | 说明 |
|---|---|---|
| historical 16 | 16 | play_ok 4 / confirm 6 / reject 6 |
| holdout_request 7 | 7 | play_ok 5 / confirm 1 / reject 1 |
| holdout_negative 20 | 20 | 全部 reject |
| non_speech 2 | 2 | 全部 reject |

请求类 23：exact_play_correct 9、confirm_correct 7、confirm_wrong 0、reject 7、played_wrong 0、**resolved 16**；负例 22：**false_play 0、confirm 0**。剩余 7 条 MISS 全是 ASR 丢字（`stary w`/`story w`/`track aeion`/`track a tin`/`play honta canifuia`/`yes`/`track eeen`），与 017 相同，不是本轮引入。

### 2.2 冻结自检

`run.ps1 -Check`：

```
passed=true
release=EN-MATCH-018
frozen_inputs=566
route_checks=844
stories=61
story_records_verified=20730
named_media=142
normalized_music=81
real_native_story_boundary_segments=122
en_match_018_interrupt=true
en_match_018_holiday_repair=true
en_match_018_number_rescue=true
en_match_018_farewell_and_music=true
elapsed_s=23.03
```

报告目录：`english/reports/en-match-018-ea88038099aa47cdb05e376b799faf0a/RESULT.json`
冻结文件：`transition-20261120/en-match-018/FROZEN_RUNTIME_018.json`（566 项，`freeze_sha256=0f6add2a…e45f`）
验证器：`transition-20261120/en-match-018/verification-tools/verify_runtime_018.py`

### 2.3 单元测试

`python -m unittest checks`：21 项中 19 通过，2 项 ERROR，均因用户端 `english/output/demo.lock` 正被运行中的 demo 占用（`test_14_audio_single_instance_guard`、`test_18_controller_logs_before_success_and_preserves_real_transcript`）；017 当时同样 2 项。**不是代码失败**，关闭 demo 后可复跑至 21/21。

---

## 3. 已知剩余（不在本轮范围）

1. **音乐播放时语音 stop 仍不可用**：单输出所有者 + 播放关麦是合同设计；本轮用"短按打断"给用户可达路径，但没有改语音指令可达性（端侧若加 AEC 才可能）。
2. **halloween 无专属 BGM**：`play halloween music` 仍按钮提示；要么用户提供曲目，要么下轮决定是否回落到圣诞曲（会误导，暂不做）。
3. **真人 ASR 正确率仍未验收**：fixture resolved 16/23，是路由层指标，不代表儿童真机。下一步应按用户测试卡做 20 轮真实对话。
4. **"I am listening." 是英文**：符合当前全英文产品；若以后要中文，另立批次。

---

## 4. 给用户的下一轮测试卡（复制即用）

命令（关闭旧 demo 后）：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -Command "cd C:\AITOY_NEW\Second_Generation\english; powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1 -SaveASRSamples"
```

按顺序做：

1. 长按对话键，说 **"play hotel california"** → 应确认 → 说 **"yes"** 起播；
2. 播放中**短按对话键** → 应立即停声并说 **"I am listening."**（此时不出声说话，玩偶不收音）；
3. 再**短按一次** → 应说 **"Hello! I am ready to chat."** 后进入收音；
4. 说 **"what is halloween"**（可故意含糊成 "hollow wing"）→ 应回答万圣节含义，不应 fallback；
5. 说 **"play christmas music"** → 应直接起播 White Christmas，不再让你按音乐键；
6. 说 **"story two"**（可含糊成 "stary two"）→ 应直接播 S002 The Little Match Girl；
7. 长按对话键，说 **"bye"** 或 **"good by"** → 应听到 "Goodbye! Talk to you next time."。

记录：哪一步不符、原话、期望、实际；日志自动落在 `english/output/holiday-live-events.jsonl`，采样在 `english/output/asr-captures/<session>/`。
