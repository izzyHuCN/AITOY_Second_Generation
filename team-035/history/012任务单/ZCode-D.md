# SG-ASR-012-ZCode-D｜硬件预算与独立评测

唯一可写目录 D/012-output/ZCode-D/。D 见下文。其他岗输入为 D/012-output/对应完整岗名/，H 和 Z 分别展开为 Harness 和 ZCode。先读共同约定再执行。

第一优先级。只读查本地 S/.tmp/idf55/esp-idf/components/sdmmc/sdmmc_common.c 和 stageG。SSR cur_bus_width=2 按该驱动打印为 4 位，不能推断吞吐减半。实际顺序读和随机读性能留待板测。查现有产品分区、map、算子与内存证据，区分验证固件和历史产品。分别列 Flash、内部 SRAM/DMA、PSRAM、TF。计算麦克风、重采样、特征、张量、千句解码、索引、会话、Nano TTS、媒体缓冲和栈在监听/推理/播报/切换的峰值，标明可复用条件、最大连续块和未知量。给保留分区、重分配、TF 冷载三种纸面方案，缺依据标待测。禁止把模型文件体积等同于运行峰值。
 
PC 仿真 stageG 24k 双槽 16bit 取首槽，抗混叠转换 16k 单声道，检查分块连续性。实测示例峰值 6818、RMS 949.7、DC −0.2；3.81 倍仅为回放。先验证原样，再分别消融增益、限幅、AGC、高通对裁剪、首尾字、噪声和误提名的影响。标注模拟数据。不得将其当真实板麦。
 
读取 H-C 首录哈希，复核 X1 与原厂同 PCM 同上下文同判分，分报转写与候选。开发数据测 FP32/INT8 导出一致性和错例，列缺失内核、量化尺度、算子回退。输入 1/2/4/8 秒，预热后每档至少 30 次，分阶段列 PC P50/P95、RTF=处理时长/音频时长、句尾至首响应、峰值、MAC/s。区分流式与整句。S3 只给计算需求和证据，不从 PC 毫秒换算。交 RESOURCE_GATE.csv、bench、pairs.csv、待板测清单，先交 X1 初版给 Z-A，再追加候选。正式盲测由本岗隔离保管，候选未锁不评分。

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
