# EN-A1-028 报告：真实转写变体、故事监听与命令原子性

日期：2026-11-23
状态：代码与冻结校验完成；真实麦克风复测尚未进行。

## 1. 本次改了什么

### 1.1 命令表只接受真实出现过的有限变体

真实会话 869c072c 的日志里，stop 可以命中，continue 和 bye bye 不能。原因是 command_from_text 只做 normalize 后精确匹配。028 增加：

- Continue：continue please、please resume；有限白名单 containu、contanu、containyou、cantanio、canu、comiu、conani、canio；前缀 continue/continu/contine/resume。
- Goodbye：有限白名单 bbay、babay、tobye、goodby；前缀 goodbye/byebye/seeyou。
- Stop：stop please。

这不是“模糊识别”。contain、country、can you 等近似词仍必须返回 None；I am listening. 仍未命令。后续如果 ASR 产生新的转写，只能按日志新增白名单，不扩大开放匹配。

### 1.2 故事播放也启动打断监听

voice 点播和节日确认后的故事由 _listen 分支播放，027 只在该分支 pipeline.start 后直接 _wait_pipeline，没有 _start_bargein；所以故事播放中 stop 没有反应。028 在播放前后用 try/finally 启停 BargeInMonitor，catalog_story 与 music 循环也使用同样的兜底停止。

### 1.3 命令与新 generation 原子化

旧实现先在 state_lock 内检查 generation/mode，再释放锁执行 sink.pause/resume；MusicShort 可在这个窗口里切歌，旧 Stop 会暂停新曲。028 将 generation 校验与 sink.pause/resume 放在同一个 state_lock 临界区；_voice_close 也在锁内完成 pipeline.cancel 与 sink.flush，避免旧关闭拆掉新曲。

## 2. 验证证据

| 项 | 结果 |
|---|---|
| py_compile（bargein、holiday_runtime、holiday_dialogue、holiday_audio） | 通过 |
| .tmp/test_bargein_logic.py | 通过；观察到的 Continue/Goodbye 变体命中，负例不命中 |
| .tmp/test_runtime_voice.py | 通过；Stop/Continue/Goodbye 事件顺序正确 |
| .tmp/test_voice_race.py | 通过；暂停持锁期间 generation 不能推进、最终不残留 paused；旧 close 不会停掉新 monitor |
| run.ps1 -Check | passed=true |
| 冻结项 | 543 |
| route_checks | 912 |
| freeze_sha256 | 6320dce8c1553e438871df2bd52d029504dff3bf7273b5e0237e45a957c384b5 |
| devices_opened | false |
| 新 flag | en_a1_028_command_variants / story_monitor / command_atomicity 全 true |

官方报告目录：english/reports/en-a1-028-e505c97981a844009def213011baa6f8/

## 3. 产物哈希

| 文件 | 字节 | SHA256 |
|---|---:|---|
| english/bargein.py | 6,927 | ecaaca44c4b651727cf2d076487bbbc7a9df1c377a04602a86039eb3bfe1dda8 |
| english/holiday_runtime.py | 19,963 | e41b9a982e3c31f6160017059db1bcd57f2c93bcb7170761e639bb8fc55759da |
| english/run.ps1 | 2,426 | 6b3deb3aa07c106bc7248d53de0a004c83c7c2f68bf3ba5a846e5cb38e4f2d8c |
| FROZEN_RUNTIME_028.json | 110,575 | 6320dce8c1553e438871df2bd52d029504dff3bf7273b5e0237e45a957c384b5 |
| verify_runtime_028.py | 38,688 | afa02b12eab9b597e826ec97c954c685354dd3ba9b11c1477f0b881208a4f15a |
| en_a1_028.patch | 10,108 | 4b1b2acc90c5dc5266f77b33dead196b714087162b66204a1a3d700a97b134d9 |

## 4. 未验证与风险

- 尚未重新打开真实麦克风；continue、bye bye、故事播放中 stop 必须由用户复测，不能把变体白名单当作声学通过。
- 变体白名单是有限的；若下一轮出现新的转写形式，仍会 command=None。应继续保留 bargein_asr 日志，最好在下一轮增加 bargein 原始音频保存，才能离线复现声学。
- AEC 质量、阈值 450、误触发（电视/环境声）未在本轮改变；仍以真实测试为准。
- PC 原型不代表 S3；ESP-SR AEC/MultiNet 仍需板到后单独验证。
- 故事监听现在覆盖 voice/catalog 两条路径；若后续新增第三条播放入口，必须同样接入 _start_bargein。

## 5. 复测卡（建议）

1. Music 播放中先说 stop，确认暂停；再说 continue，确认从暂停处继续。
2. 再说一次 stop，随后说 bye bye，确认音乐和对话都关闭且没有 TTS 告别。
3. 长按 Talk 打开，点播一个故事（按钮或说 story），故事播放中说 stop，确认暂停；再说 continue，确认识别并继续。
4. 在音乐/故事播放中检查控制台是否出现 bargein_started、bargein_asr、voice_command/voice_closed；若失败，记录转写原样。