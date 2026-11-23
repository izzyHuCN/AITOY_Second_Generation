# EN-A1-028 变更计划

日期：2026-11-23
范围：只改 PC 样品的语音打断与运行时；不动内容、模型、硬件、串口、烧录。

## 1. 真实测试暴露的问题

2026-11-23 的 869c072c 会话中：

1. 音乐播放时裸 stop 能暂停；continue 的转写为 containu、canu、cantanio、comiu、conani、canio 等，bye bye 的转写为 b bay、ba bay、to bye 等，均因命令表精确匹配而 command=None。
2. 语音点播/节日确认后的故事由 _listen 分支直接播放，未调用 _start_bargein；故事播放中 stop 没有进入监听。
3. _voice_command 在 state_lock 内检查 generation，释放锁后才 pause/resume；MusicShort 可在窗口内切到新 generation，旧 Stop 会暂停新曲。_voice_close 在 generation+1 后释放锁再 cancel/flush，也可能拆掉新 generation。

## 2. 补丁内容

### english/bargein.py

- Stop 增加 stop please。
- Continue 增加 continue please、please resume。
- 新增有限的 _EXTRA：Continue 收录 containu、contanu、containyou、cantanio、canu、comiu、conani、canio；Goodbye 收录 bbay、babay、tobye、goodby。
- command_from_text 先精确匹配，再 compact 白名单，再做 continue/continu/contine/resume 与 goodbye/byebye/seeyou 的前缀匹配。
- 不做开放模糊：contain、country、can you 必须保持 None。

### english/holiday_runtime.py

- _listen 的故事播放分支在 pipeline.start 后调用 _start_bargein(g)，用 try/finally 包住 _wait_pipeline(g) 并停止监听。
- catalog_story 与 music 循环也改为 try/finally，异常时也能停监听。
- _voice_command 的 Stop/Continue 在 state_lock 内完成 generation 校验和 sink.pause/resume；事件 emit 移到锁外。
- _voice_close 在 state_lock 内完成 generation+1、talk/mode/context、mic_cancel、pipeline.cancel、sink.flush、mic_submit.clear、dialogue.clear，并捕获旧 monitor；锁外只停那一个旧 monitor、发 voice_closed。_stop_bargein(monitor) 只停传入的 monitor，不按 self.bargein 盲停，避免旧 close 停掉新 generation 的监听。

### english/run.ps1

- -Check 指向 028 校验器，报告前缀改为 en-a1-028-。

## 3. 不变量

- stop 只在 speaking/music 且 pipeline 活跃时暂停；continue 只在已暂停时恢复；bye bye/goodbye 静默关闭，不播 TTS 告别。
- I am listening. 仍只是设备提示语，不是用户命令。
- 未改变 ASR 模型、内容卡、S3 固件或任何硬件配置。

## 4. 复验

- py_compile 通过。
- .tmp/test_bargein_logic.py：观察到的 Continue/Goodbye 变体全部命中；contain、country、can you、stop the music please、hello there 均不命中。
- .tmp/test_runtime_voice.py：Stop/Continue/Goodbye 状态与事件通过。
- .tmp/test_voice_race.py：暂停持锁期间新 generation 不能推进；旧 Stop 不会留下新曲暂停；旧 close 只停旧 monitor，不停新 monitor。
- verify_runtime_028.py：passed=true，543 项冻结、912 条路由断言、devices_opened=false。
