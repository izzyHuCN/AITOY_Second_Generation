# EN-MATCH-018 变更计划（先写意图，再改代码）

日期：2026-11-20
基线：EN-MATCH-017（`FROZEN_RUNTIME_017.json`，566 项）
来源：用户 2026-11-20 00:00 的 53 段真机日志与文字反馈（`m01497`）
目标：把这一轮暴露的 5 类"可复现、可归因"的问题一次修掉，不换模型、不改 ASR 文本、不碰冻结历史。

## 1. 本轮修什么

| # | 用户看到的现象 | 归因（代码位置） | 改法 | 验收 |
|---|---|---|---|---|
| 1 | `what is halloween` 多次识别不出；怀疑圣诞/万圣分开做 | 不是分开：两套卡都已加载（`HolidayDialogue.__init__` 同时收 christmas/halloween）。`holiday_word_repair` 取尾部音素键后要求 `endswith('n')`，"hollow wing"→`hlwng`、"hllowing"→`hllwng` 都以 g 结尾，被误拒 | 在 endswith/ratio 前做 `probe=key[:-1] if key.endswith('g') else key`；不改字面路径、不改卡片 | 4 条真实变体全进 `halloween.meaning.1` 且 `holiday_word_repaired=true`；4 条近词（hollow/cross/crema/the mass）不得进 |
| 2 | 音乐播放时任何话都没反应，`stop` 喊不到 | 单输出所有者设计：播放时麦克风关闭（`holiday_runtime`），语音 stop 在结构上不可达 | 新增"短按打断"两段式：播放中短按→停声并说 **"I am listening."**（不收音）；再短按→进对话收音。长按仍是直接开/关 | Controller：music 第一次短按 mode=interrupted、talk=False、无 listen；第二次 mode=opening、talk=True、effects 末尾 listen；listening 短按仍 submit |
| 3 | `play christmas music` 说了多次，被 `music.button_help` 打发 | `_route` 对"media 请求含 music/song 但无具体曲名"一律返回按钮教学 | 若请求含 `christmas` 且音乐目录非空→`music.holiday_request` + `M001`（White Christmas）；halloween 无专属曲仍保留 button_help | 2 条措辞→action=music、decision=music.holiday_request、music_id=M001；`play halloween music` 不变 |
| 4 | `bye` 被识别成 `by`，玩偶不告别 | `router.SLEEP` 只有 goodbye/bye 等字面；`by`、`good by` 落入 unknown | SLEEP 增加 `by`、`good by`、`good bye`、`goodby`（保留原词） | 4 条→action=goodbye；runtime 走既有 close notice |
| 5 | `story two` 多次识别不出（`stary tuo` 等） | `hotword_spot.number_frame` 的模糊头阈值 .75：`starry`/`starey` 对 `story` 只有 .727；进入后 per-frame 分也偏负 | 模糊头改为 `guarded and ratio>=.70`，守卫=head 以 `st`（story）或 `tr`（track）开头；`NUMBER_MIN_PER_FRAME` 从 −.40 放到 −1.00、margin 从 .40 放到 .30 | 4 条真实录音全确认 S002；`sorry to`/`track a tin` 仍不进入/不误配 |

## 2. 不做什么

- 不改 ASR 模型、不解码器偏置、不重训；不改 BabyTalk/sanoTTS vendor 原件。
- 不改 013–017 冻结文件；只新增 018 冻结与验证器。
- 不改卡片内容、不动 `talk_prompts.json`（I am listening. 走运行时动态真实 nano 合成，实测 1.461s）。
- 不宣称真人 ASR 已验收；本轮只是把可修的路由/交互修掉。

## 3. 回滚

`english/` 7 个文件恢复到 017 冻结哈希即可（`FROZEN_RUNTIME_017.json` 566 项），018 的新文件全部隔离在 `transition-20261120/en-match-018/`。

## 4. 验收命令

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -Command "cd C:\AITOY_NEW\Second_Generation\english; powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1 -Check"
```

期望：`passed=true`、release EN-MATCH-018、frozen_inputs 566、route_checks 844、四个 018 标志 true。
