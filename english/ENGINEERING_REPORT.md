# EN-HOLIDAY-001 工程报告

记录日期：2026-11-15。状态：实现完成至可独立机械复跑，等待主会话审阅和用户授权启动。当前不宣布儿童体验/听审/实板通过。

## 已实现与真实数据

- 双Tk按键：30ms消抖、999/1000/1001ms边界、长按只一次、松开不补短按；音乐/对话互斥、最后generation优先、20秒静默只清上下文。真实按键UI与音频设备本轮未启动。
- 原生固定PCM sink：3×262144=786432B，C直接写槽、原子协作取消、无PCM realloc。每段120000样本硬上限，句间100ms静音计入5秒。推理/读文生产与消费独立；两段ready、背压、过时结果丢弃、取消后等待资源归还。
- 用固定增益10240替代逐段峰值归一化，无跨语音重叠。整篇输出结束才drain再收音，不逐段等待latency。音色/拼缝/可听停止仍pending。
- 两卡各6组4轮，明确date/activities/inclusion facet；礼貌请求外壳、显式对象/否定/引述边界；点名/两选一/another/随机避重、感谢保留实质故事、新题优先。未知不强选top1，四组fallback各>=3同义回复。
- 四原创故事逐段真实nano预检。长篇272段，实际921.738667秒，最慢段prepare=42.612ms，最大段音频=4.356000秒；总prepare=6.818174秒，电脑prepare/audio RTF=0.007397。此为静音真实计算，不是15分钟实播或S3性能。
- 两完整原原创程序化器乐192.0/171.43秒，独立新runtime实际解码全曲样本数核对通过，非短录音循环。乐谱/来源/非独占声明随包保存。
- common+单节日覆盖包各40文件；Christmas展开6193263B/ZIP5121599B，Halloween展开6193179B/ZIP5121507B。两者均nano同声；最低4GB FAT32、8/16GB是待实卡要求。

## 验证和内存口径

静音工程16组通过，涵盖native canary/取消/恢复、队列顺序/故障/槽归还、完整故事时长、24问点与真实预录ASR、双节日追问/名称/状态、卡包路径与哈希、8线程日志160条唯一序号、有界回调错误。

新runtime隔离-I验证导入holiday_app/holiday_runtime等现役模块，拷贝common/qa及两个覆盖包、模型、DLL和本地ffmpeg；旧中文、旧demo.py/旧venv不在隔离目录。实际长篇三槽输出272段及两首完整压缩音乐均经过快速checksum消费，所有槽归还。网络socket连接被阻断，未构造音频设备或Tk窗口。证据：reports/en-holiday-final-check-002，最终冻结复跑另记。

隔离Python/native进程采样PeakWorkingSet=48111616B；不含ffmpeg子进程和活跃声卡/DMA，不是S3内存。PCM768KiB仅三槽；模型/字典/激活、共享arena84464B、nano静态scratch、Python/线程、录音256000B、解码器与驱动缓冲另计。日志状态计数+最近8条，callback不做文件IO；序号/写入串行。

## 首失败与改写留痕

1. 旧首轮真人可见转写全部standby_ignored，无问答；不称50%问答准确率。Hello Buddy及CTC近邻混淆保留history/reports，本合同移除唤醒前置。
2. 长篇初稿真实877.7227秒，不足900。补写独立的学校公共诗歌投稿情节，非重复短片段，最终921.7387秒。初检保留holiday-story-first-preflight.json。
3. 节日台词Santa当前gold G2P返回OOV；首失败保留holiday-content-first-failure.json。按原意改写为That name belongs to a character及this character，不猜音素、不漏词。
4. 初句切分会拆1.5与Dr. Fox。现保护小数，常见缩写/姓名首字母要求编辑展开，空/标点故事明确失败。
5. 日期追问、礼貌请求、故事感谢延续及单SKU缺另一个节日均已补负例；未装节日返回card.holiday_missing，不沿用旧日期。
6. 输出只在整篇drain，设备故障进入error等待按键重试；并发日志锁修复重复序号。旧失败记录保留，不改期望凑通过。

## 未接受项目与下一步

未做新GUI实际按键听审、15分钟真实有声播放、1小时实播/反复切换、人工拼缝听审、20轮真人>=18成功且控制0错、S3/真实TF/独立电源/充电。电脑RTF及静音flush不替代S3<=0.5和可听停止<=150ms。

用户要求启动后，先双键录放/短故事，再长篇实播并观察水位/断流/停止。BSP需核实际S3资源、PCM采样率切换、Codec/PA、TF引脚/文件系统、两个按键、电源负载；旧ESP-Spot与新CI板分别核，禁止套旧GPIO/串口/烧录地址。当前无烧录授权。

唯一机械入口verify_holiday.py --output-dir新的独立目录。冻结清单FROZEN_MANIFEST.json，回执只能mechanical_complete_pending_codex_review。Harness仍由用户代转，本会话未派发。vendor固定原件不改，native适配副本、后处理与调度均留在源码及SHA清单。
