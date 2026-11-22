# EN-A1-027 变更计划（A1b 受损节日词确认 + PC 语音打断原型）

- 日期：2026-11-22
- 类型：文本层受损节日词扫描 + 确认门；PC-only 全双工 barge-in 原型；不改内容、ASR 声学模型、TTS、音频资源、阈值基线
- 基于：EN-A1-026（542 项冻结基线，route_checks=904）
- 用户授权：m06712「先裸 stop 优先，只作为设备提示语，不仅要有 stop，还需要有 continue 和 byebye……我批准你的执行顺序」

## 目标

1. 修复上一轮真机长句暴露的确定性问题：A1 的节日词修复只检查句尾 1-2 个 token，`tell me a chrestmas story` / `tell me a creasm my story` 修复失败，整句落入 fallback.unclear。
2. 修复后的受损节日词如果出现在故事请求里，先问 yes/no 确认，绝不直接播放；短词 / 近似词 `crema`、`crime`、`cross` 不得误修。
3. PC 样品增加闭集语音命令：`stop`（在当前 PCM 位置暂停）、`continue`（从原位置继续）、`bye bye / goodbye`（关闭对话和 BGM 全部通道，不播 TTS 告别）。
4. `I am listening.` 仍然只是设备提示语，不是用户命令。
5. 不改 S3 固件；不打开麦克风/声卡/串口做自动验证，不做烧录。

## 变更

### 1. english/holiday_dialogue.py（A1b）

- `holiday_word_repair(n, allow_missing_final_s=False)`：从只看句尾改为扫描整句的连续 1/2/3 个非噪声 token；保留原有音素骨架、起止和 ratio>=.75 门限。
- `len(probe)>=4` 仍为硬门限；只有 `allow_missing_final_s and len(key)>=4` 才追加尾 s。因此 `creasm`(krsm) 可修，`crema/crime`(krm) 与 `cross`(krs) 不误修。
- `route()` 先判断 `damaged_story_context`（story/stories/read/tell/hear/listen），故事请求命中修复且 input_mode=='asr_final' 时，state 进入 story_confirm，返回 `stories.asr_confirmation` 与 `proposed_holiday`；yes 后用 `_random_story(self.state['holiday'])`。
- story 分支使用修复后的 `story_text/story_core` 判断节日和 generic story，不再回退到原始损坏文本。

### 2. english/holiday_audio.py（暂停/继续基础）

- DeviceSink 增加 `reference_blocks`（deque 64）、`reference_lock`、`paused` Event。
- 回调在 paused 或 data 为空时输出静音并记录参考；正常输出后也记录参考。
- 新增 `pause()`：保留 data/position，清 tail，abort 当前流，清参考；不调用 flush。
- 新增 `resume()`：清 paused；data 仍在且流未 active 时 start。
- 新增 `reference_snapshot(seconds=.6)`：返回最近 24k 单声道 int16 参考；flush 清 paused 和参考。

### 3. english/bargein.py（新建，PC-only）

- 闭集 `command_from_text()`：
  - Stop：stop / stop it / stop now / please stop / please stop it / stop playing / stop the music / stop the song / pause / pause it / pause playing；
  - Continue：continue / continue playing / continue the story / please continue / resume / resume playing / go on / keep going / carry on；
  - Goodbye：bye / bye bye / goodbye / good bye / see you / see you later / good night / goodnight / night night。
- `I am listening.`、`stop the music please`、hello 等开放式短语不匹配。
- `BargeInMonitor`：story/music 播放期间开 16k/320 的输入流；pyaec 可用时做 AEC，AEC 构造失败只降级为无 AEC，不终止监控；300ms 静音或 1.2s 上限后调用同一 ASR 引擎；只回调闭集命令。
- 说明：这是 PC 原型；S3 将来用 ESP-SR AEC/MultiNet，不能把本模块当成已上板。

### 4. english/holiday_runtime.py（接线）

- 增加 `_start_bargein/_stop_bargein/_voice_command/_voice_close`。
- Stop 只在 mode 为 speaking/music 且 pipeline 仍活着时执行 `sink.pause()`；Continue 只在已 paused 时 `sink.resume()`；Goodbye 走 `_voice_close()`：generation+1、talk=False、mode idle、dialogue.clear、pipeline.cancel、sink.flush、mic_cancel、清 submit、停 monitor，emit `voice_closed(all_channels_closed=True, spoken_goodbye=False)`。
- story 播放前后、music 循环前后启动/停止 monitor；`_listen` 开头停 monitor 并清 paused；handle 的非 submit 按键路径、catalog 请求、close 都先停 monitor。
- 把 runtime 的 `input_device` 和 `threshold` 传给 monitor，避免 barge-in 用错麦克风。

### 5. english/holiday_app.py

UI 文案加入「播放中可说 stop / continue / bye bye」，仍保留「播放时短按一次：停声、说 I am listening 并直接进入对话」。

### 6. english/run.ps1

-Check 改指 027：

- 报告前缀 `reports/en-a1-027-<guid>`
- verifier `transition-20261121/en-a1-027/verification-tools/verify_runtime_027.py`

### 7. 027 验证包

1. `FROZEN_RUNTIME_027.json`：543 项（026 的 542 + bargein.py），更新 6 个文件哈希。
2. `tools/make_freeze_027.py`：从 026 冻结复制，更新 6 个变更文件。
3. `tools/make_verifier_027.py`：在 026 verifier 基础上增加：
   - A1b 两个受损故事请求 → asr_confirmation；yes 后选择 proposed holiday；
   - 全句 cresmas → christmas.meaning.1 + repaired；
   - crema/crime/cross 负例；
   - 三组命令闭集正例、I am listening/hello 等负例；
   - pause 保持 data/position、resume 清 paused；
   - BargeInMonitor 直接处理合成的 stop 帧并派发；
   - runtime 接线与 UI 文案。
4. `en_a1_027.patch`：HEAD→工作树的六文件合并补丁，LF/无 BOM，已在独立 worktree 验证 `git apply --check` 与实际应用、py_compile 通过。

## 不变量

- 026 冻结文件、报告、验证器不改；025/026 保留为历史基线。
- 内容版本仍为 EN-USER-TEST-011；81 首 BGM、61 篇故事、142 个命名媒体不变。
- ASR 声学模型、TTS 模型、音频资源、匹配阈值基线不变；不替换现役 int4。
- 不覆盖 transition-20261120/en-match-016 至 en-match-024 的冻结产物。
- 未打开麦克风/声卡/串口，未烧录，未做 S3/儿童验收。

## 验收

在 C:\AITOY_NEW\Second_Generation 运行：

    english\run.ps1 -Check

预期与实测：

| 项 | 期望 | 实测 |
|---|---|---|
| passed | true | true |
| release | EN-A1-027 | EN-A1-027 |
| content_version | EN-USER-TEST-011 | EN-USER-TEST-011 |
| frozen_inputs | 543 | 543 |
| route_checks | 912 | 912 |
| stories | 61 | 61 |
| named_media | 142 | 142 |
| freeze_sha256 | 固定 | 21e680dca735ea85920f9e93898754330c997d977d29366f48ecf1593d70d908 |
| devices_opened | false | false |
| en_a1_027_a1b_repair | true | true |
| en_a1_027_bargein | true | true |

报告：english/reports/en-a1-027-e2399a8290d84e2ca159fd8c487443ee/RESULT.json。

## 风险与未测

- A1b 是文本层修复，不提升声学识别率；ASR 完全听错时仍会 unclear。
- 全句 1/2/3 token 扫描是有界近似；已用 crema/crime/cross 负例和 13 条真机 wav 离线回归，但没有新的真人长句集。
- PC barge-in 需要真实声学验证：AEC 在玩具喇叭外放 + 耳机麦/板载麦上的实际抑制、450 RMS 阈值、stop/continue 的听感位置、bye bye 是否被误触发，均未在本次自动检查中开设备验证。
- S3 没有变化；本批不能宣称端侧打断通过。
- 未做 20 轮/15 分钟、儿童听审、1 小时反复切换。
