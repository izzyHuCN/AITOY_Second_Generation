# SG-ASR-012-ZCode-A｜训练总控与容量对照

唯一可写目录 D/012-output/ZCode-A/。D 见下文。其他岗输入为 D/012-output/对应完整岗名/，H 和 Z 分别展开为 Harness 和 ZCode。先读共同约定再执行。

唯一训练调度岗。先复现 X1 旧开发 89/98 与训练 884/902，核对权重、前处理和每句采样次数。建立本地 CPU 可跑的 GPU 训练入口，验证恢复、导出、重载与清单适配。收 H-A/H-D/Z-C 训练包、H-B 标签、Z-B 模块和 Z-D 资源报告。先查许可、去重、泄漏和标签。训练原文用实际话语，个人提示词弱标签单列，非目标真人只用于有转写的声学辅助。合成与真人分桶。
 
逐级设计配对实验。X1 原样、同架构增加真人、再增加合成、再做难例采样。控制目标句访问预算与验证频率，记录辅助时长和总算力，至少两种种子复核优胜方案。容量先试约 25 万参数，50 万仅在有增益且资源核算可行时进入，100 万只作离线教师备选。单独对比 Z-B 训练辅助头与保留推理头。禁所有变量一起改。按开发集语义、误提名、量化回退、资源和延迟联合挑选。
 
本批完成 CPU 小步冒烟和可执行训练包、dataset_lock.json、EXPERIMENTS.csv、GPU_PLAN.md。交预估用时、费用、数据上传边界、断点与停机方案。开机前须经总控复核数据、资源和预算，本单不启动付费训练。数据未齐用小样验证并标明。

## 共同约定

二代项目，2026-12-12。先核对会话身份、在途工作与资源。每个编号只执行一次。先读项目 START_HERE.md、coordination/PROJECT_STATE.md、coordination/HARNESS.md、Second_Generation/HANDOVER.md 和 PRODUCT_CONSTRAINTS.md。以下路径以 D 和 S 展开，输入只读。

- S = <SG>
- D = <SG>/transition-20261208/en-asr-target/specialized-asr/core-rebuild/真人定向采集
- 文本 D/../新版1000句审阅稿.csv，SHA256 a6baff2442944f04baf2ad65094deedf45f8d641d383bdb83214227641a05dbe。880 开场、120 追问，61 意图。保留全部编号和回答。
- 基线 D/zcode-training-010/MODEL_READY.json、runs/ctc9_X1.pt（SHA256 b5c0d286f520a5b5db2a4144cf6383e3cbb4e09fc1beb293f2d07fe22822fb82），D/zcode-analysis-011/ 下的 adapter11.py、FINAL_RECEIPT_011.md、RECONCILE_011.csv，D/harness-fresh-011/ 下的 FREEZE_011.json、recording/results/FRESH100_PAIRS.csv、recording/audio/。历史数据按 D/zcode-asr-009/、D/zcode-training-010/ 的清单追溯。原厂 int8 按冻结清单核对。
- 硬件 S/transition-20261211/hw-bringup-20261211/ 的 HANDOFF_TO_CODEX_20261211.md、DONE_SHA256.txt、stageg/main/、logs/stageG-recplay-dcanalysis.log。ESP32-S3 双核 240 MHz，16 MiB Flash、8 MiB PSRAM 是物理总量。保留 Nano TTS、回复库、确认状态与媒体播放空间。严禁接板、访问串口、烧录、修改固件树或 TF、操作云实例或上传录音。本批限 PC 软件、公开语料本地采集及训练准备。不得打印密钥、私有配置或把个人声音交给第三方。
- X1 冻结前处理 06ba6c1b4ce7c054，仅裁剪，无补边或去 DC。rank10-v1 per_char，accept/confirm 每帧阈值 −1.10/−1.154269，margin 0.48 每字符。实验另起版本，禁覆盖基线。参考句、队列编号、正确答案只进评分器。真实上文可用。首录与重录分开，拒识、恢复、超时计入分母。严格 V、同意图同回答且上下文有效、实际确认话术、错误动作、最终成功分别报告。候选保持确认，原有 exact_text 独列。无真实交互不得推算最终成功。
- 011 保留原始记录，只作回归诊断，不进训练、阈值搜索或选模。新数据按原始录音及派生家族隔离，公开真人按说话人隔离，个人跨会话单报。开发集选型，独立盲测只用一次。正式验收另录千句，可分天，首轮意图 ≥950/1000，错误回答或错误确认合并去重 ≤10/1000。跨说话人与库外另报。
- 每岗只写自己指定目录，包括缓存、临时文件、脚本、日志。其他岗通过 READY.json 及哈希只读交接，不直接修改。依赖未到先做独立工作，列清已完成和阻塞。交付可复跑命令、REPORT.md、READY.json、DONE.json，含任务 ID、状态、输入输出路径/字节/SHA256、环境、计数、失败与未执行项。DONE 不自哈希。检查后停止。结果标实测/估算/待测，禁止擅自发布、替换主模型或宣称上板通过。
