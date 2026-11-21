# EN-HOLIDAY-004 英文双按键电脑样品

2026-11-16用户明确要求改为0.6秒：音乐与对话长按现在统一600ms，30ms消抖、一次触发、松开不补短按、开关问候/告别不变。计时、进度条、文案和日志都读取同一配置button_settings.py。旧003的一秒约定保留为历史，本批以599/600/601ms新边界验证。

用户已实际确认002开关语音提醒解决。本批保持1000ms长按阈值，加入按住进度条和“已触发，可以松开”；一秒是手指按住时间，不需要一直按到问候说完。长按使用独立到期回调，日志写入、音频控制移到后台；界面每帧只渲染有限事件，避免日志或设备调用拖住按钮反馈。

旧日志没有鼠标按下时间，不能据此断言此前阈值大于一秒。新日志有button_press/threshold_reached/release和button_dispatch_started，记录实际held_ms/lateness_ms/queue_wait_ms，后续可区分按住、触发、音频开始的延迟。日志队列有界，堵塞丢事件会明确标记日志不完整，不称零失败。需关闭旧窗口、重启新版后检查真实鼠标手感；本批未操控仍运行的旧窗口或打开音频。

本批在001基线上加入对话开关的真实nano语音提醒，长按0.6秒保持不变：开启说“Hello! I am ready to chat.”，播放并排空后才收音；关闭先停止当前录放，再说“Goodbye! Talk to you next time.”，随后保持关闭。快速开关/切音乐会取消过时提示；短按可以打断开启提示直接转收音，不重复问候。明确识别的goodbye也会播报告别后关闭。

更新后需关闭旧窗口并重启，启动命令不变。提示的实际试听仍待用户确认；本次修复未自动打开音频设备。001冻结清单和Harness回执保留为历史，本批另用FROZEN_EN_HOLIDAY_002.json，不覆盖旧清单。

现役入口：Tkinter双按钮 → 真实BabyTalk C ASR → 节日/故事/少量常识 → 真实nano → 三槽播放。完全离线，没有LLM。旧demo.py与Hello Buddy失败/CTC混淆保留为历史，不是首版前置。

本轮只做静音工程验证，未打开新窗口、麦克风、声卡或串口。**用户另行要求启动后**运行：

```powershell
& 'C:\AITOY_NEW\Second_Generation\english\run.ps1' -Holiday christmas -Log
```

可选 `-Holiday halloween`。按钮实际处理按下/松开，30ms消抖；长按需持续≥600ms，松开不再产生短按。

| 按键 | 短按 | 长按 |
|---|---|---|
| Music | 开音乐/下一首；关闭对话或故事 | 仅停音乐 |
| Talk | 播放/播报中一次短按：停当前活动、说 `I am listening.`、直接转收音；收音中提交；关闭时无动作 | 开/关对话，停音乐，不自动恢复音乐 |

最后操作优先，音乐/对话互斥，不需要唤醒词。20秒无输入只清上下文，继续收音；goodbye关闭对话，stop停当前任务回就绪。句末静音1.2秒，最多8秒，超长丢弃。设备故障进入error，短按Talk重试、长按关闭，不无限重试。

```powershell
& 'C:\AITOY_NEW\Second_Generation\english\run.ps1' -Devices
& 'C:\AITOY_NEW\Second_Generation\english\run.ps1' -InputDevice 2 -OutputDevice 5 -Log
& 'C:\AITOY_NEW\Second_Generation\english\run.ps1' -Check
```

设备号以现场列表为准。默认RMS门槛450，可用-Threshold调整；本轮没有根据缺失真人录音猜测调参。-Log从启动追加本地output/holiday-live-events.jsonl，包含按键/generation、真实转写、决策、准备/播放/水位/断流/取消/错误。默认不记录真人日志；任何模式均不保存raw录音、不上传真人数据。-Log20Turns只是兼容日志开关，不自动宣布通过。

## 内容与工程边界

两节日各6组4轮，含日期、活动、是否所有人庆祝的实际追问。例如What is Christmas → When is it → What do people usually do → Does everyone celebrate it。切Halloween再问日期会改为October 31。

四篇机器辅助原创英文故事：The Lantern Path、The Blue Scarf、The Kind Pumpkin、The Owl Bridge。支持点名/礼貌请求/带引号标题/随机/故事语境another；感谢夸奖保留最近实质故事，未知标题先两选一。随机避最近两篇及本轮已播，耗尽如实说明。新话题/否定/引述/未来优先；上下文最多4轮/120秒互动空闲，故事播放结束后开始计空闲期限。保留24公共问点和有限算术，不宣传通用理解。

四篇逐段通过真实G2P和nano预检。《The Lantern Path》272段，实际总时长921.7387秒（含登记的100ms句间停顿）；其余约84.11、86.33、82.51秒。两首完整原创程序化器乐Snowlight Parade192秒、Pumpkin Garden Dance171.43秒；有完整乐谱和生成代码，不是循环短录音凑长。

三槽各256KiB，总786432B；新原生sink直接写调用方槽，不走翻倍realloc或Python多次PCM复制。24kHz/16bit/mono，每段≤5秒；至少两段ready后开播，队满背压，生产/消费独立。取消先flush，再等待原生生产者退出后复用槽；整次播报结束执行输出drain再开麦，不在每段额外等待设备latency。固定增益10240，不逐段归一化、不跨有声语音混音。

模型/字典/工作区、ASR录音256000B、ffmpeg内部缓冲、声卡/DMA另计，768KiB不是整机内存。固定增益拼接、噪声/儿童语音、可听停止≤150ms仍待实测；电脑RTF不代S3平均RTF≤0.5。

**未完成：用户启动后的界面/按键听审、15分钟真实播放、1小时实播压力、真人20轮≥18成功且控制0错、S3、真实TF、供电充电。** 快速校验和sink和静音计时不充实播。主会话独立复核前不称体验验收通过。

## 卡包、来源与许可

tf-card是电脑逻辑目录，不是实卡。packages提供独立common+Christmas/common+Halloween ZIP，各约5.12MB压缩、6.19MB展开。具体字节/SHA见PACKAGES.json。最低4GB FAT32、8/16GB兼容性待实卡测试，不凑GB。manifest验证product/holiday/locale/voice/content_version/engine_abi和文件SHA；缺损、错音色、非法路径均失败，不格式化、不静默替换。两卡同为en_us_e12nano，不宣称换卡即换真实音色。

故事为本项目原创，不冒称经典改编。音乐为原创程序化器乐，无第三方录音采样，不保证独占权利；来源/制作方式见common/catalog.json及音乐SCORES_AND_SOURCES.json。节日事实参考[Library of Congress圣诞资料](https://www.loc.gov/item/today-in-history/december-25/)、[Halloween历史](https://guides.loc.gov/chronicling-america-halloween)、[美国人口普查局Halloween资料](https://www2.census.gov/programs-surveys/sis/resources/halloween-ff.pdf)。内容仍待人工审阅。

[BabyTalk固定25c9a73b](https://github.com/tlack/babytalk/tree/25c9a73b1d54a48b649b781572ac37fdad761d80)：C stt_core/MMRT/CTC，int4模型5,991,232B，SHA bdb6be064984b86af7c7ead182b2852420edaae252733264cd76f81bad0f8d47。[sanoTTS固定18e26b2](https://github.com/Ampixa/sanoTTS/tree/18e26b2b365bff41d211e516b0760021451438f1)：en_us_e12nano，294642参数、24kHz、gold字典，不是网页heartnano。OOV、丢音素、超时长阻止入包；Santa在当前gold词典缺失，台词已按原意改写，不猜音素。

独立Python3.12 venv、LLVM-MinGW20261104、本地便携ffmpeg均在english。vendor原件不改。ASR保留NVIDIA CC-BY-4.0署名；BabyTalk MIT；TTS混合许可原文保留vendor，分发按上游建议保守按GPL-3.0-or-later处理。ffmpeg构建许可见tools/audio/LICENSE_AND_BUILD.txt；技术测试不是量产许可签字。

## 重建与冻结机械复跑

```powershell
& 'C:\AITOY_NEW\Second_Generation\english\setup.ps1' -Download
& 'C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe' -B -X utf8 'C:\AITOY_NEW\Second_Generation\english\verify_en_holiday_004.py' --output-dir '新的独立输出目录'
```

准备阶段才联网下载依赖，运行不下载。换机用-BasePython指定Python3.12，不复制旧venv。音乐构建使用目录内便携ffmpeg，首次缺失才从已安装工具复制。

复跑输出目录必须不存在，脚本只写该目录，核验冻结输入前后SHA，静音跑工程检查及新runtime隔离验证并产出DONE；不打开GUI/音频或部署。Harness由用户按主会话冻结任务单代转，本会话未派发。

接口见CORE_INTERFACES.md，状态见IMPLEMENTATION_STATUS.json，本批报告见ENGINEERING_REPORT_003.md，冻结输入见FROZEN_EN_HOLIDAY_003.json。001/002报告与冻结清单留为历史，不再用旧机械单验证当前已变更候选。硬件候选原始链接仍在HARDWARE_LINKS.md；BSP待核实际S3资源、PCM、TF、双键和电源，不套旧GPIO/COM/烧录地址，当前无烧录授权。
