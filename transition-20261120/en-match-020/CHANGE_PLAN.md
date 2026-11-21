# EN-MATCH-020 变更计划（PC demo 文案修正）

## 目标

019 已把播放中短按改为“一次短按 = 停当前活动 + 说 I am listening. + 直接收音”。但 PC demo 顶部仍写着“再短按进入对话”，会误导测试者。020 只改这一处用户可见文案和指向 020 的检查脚本，不改运行逻辑。

## 变更文件

| 文件 | 改动 |
|---|---|
| english/holiday_app.py | 顶部提示改为“播放时短按一次：停声、说 I am listening. 并直接进入对话” |
| english/run.ps1 | -Check 指向 en-match-020 verifier 与报告前缀 |

## 不改

- 不改 019 的 Controller/runtime/dialogue/hotword_spot 逻辑；
- 不改卡片内容、音频、问答、TF 布局；
- 不改 018 历史冻结文件；
- 未开麦克风/声卡/串口，未烧录。

## 验收

- 020 verifier 新增断言：holiday_app.py 含“播放时短按一次”，且不含“再短按进入对话”；
- 继承 019/018/017/016 全部路由与真实 TTS 边界检查；
- run.ps1 -Check 必须 passed=true。
