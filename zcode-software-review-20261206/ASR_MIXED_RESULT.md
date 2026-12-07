# 混合 ASR 训练结果（2026-12-06）

## 结论

从 NVIDIA Citrinet-256 基座重新混合微调，得到一版**儿童与成人同时达标**的 int8 模型：

| 数据 | 条数 | float WER | int8 WER | 目标 |
|---|---:|---:|---:|---:|
| OCSC 儿童 dev | 3,150 | **32.38%** | 30.52%（64 条选点集） | ≤40% |
| Libri 成人 dev | 1,089 | **7.09%** | 9.57%（95 条选点集） | ≤12% |
| 板端 11 条儿童同 PCM | 11 | 64.91% | **56.14%** | 对比旧 57.89% / 现役 96.49% |

板端同 PCM 上，新 int8 比旧 8000 int8 略好 1.75 点，比现役 int4 好 40.35 点；成人从旧 8000 的 31.57% 拉回 9.57%。这是第一次做到“儿童不退步、成人不崩”。

## 配方与选点

- 基座：`nvidia/stt_en_citrinet_256_ls`（HF revision `c7cdacff...`，nemo 36,693,216 B，SHA `a00c8fb7...`）。
- 数据：OCSC 儿童 train 26,099 条 + Libri train-clean-5 1,519 条；**不加** Common Voice / TTS。
- 配比：`field=0.6, libri=0.4`；batch 24；lr 3e-5；6000 步；seed 20261206。
- 选点：每 500 步 child/adult dev；按 0.7×child + 0.3×adult 选，且人工复核成人 ≤12%。
- 最终选 **step 5500**（child 28.17% / adult 7.60% on 64/95 选点集）；step 6000 为 30.52/7.36，反而更差。

### 失败的第一轮（保留 checkpoint）

`field=0.7, libri=0.3`、lr 5e-5：step 1500 child 46.48% / adult 16.60%，成人回退过大，已停。checkpoint 在实例 `data/train/runs/mixed/`；本地只保留结果记录，不用于候选。

## 模型

- 文件：`zcode-legacy-board/artifacts/citrinet256_int8_mixed5500.mmrt`
- 大小：**9,776,448 B**
- SHA-256：`99557ef7b790b824552e9bbbf5b2feb054ff20c7e90c5a521229b28d295191a1`
- MMRT v2，369 ops / 370 tensors，out_valid 257，输出 272 通道，input exponent -4，165 个 conv1x1 全 int8（无 CB4）。
- 3 条参考片段逐 tensor 与 ESP-PPQ 模拟 **bit-exact**。
- 适配 10MiB 候选分区（0x310000–0xD10000），**不适配现役 6MiB 分区**。

## 板端候选

- 工程：`zcode-legacy-board/m31-full/harness/candidate-mixed-5500/`
- 最新 app：`artifacts/m31_full_mixed5500_dialogue_qa_common.bin`，2,923,920 B，SHA `69fa3d6beacd4b495b96af1b353bca2a2af5db892c760d8087e00d70c66e4a6e`
- 分区表：`c52529069a1cda51ee4b70b7feabe65d030f2dc0ddda0fe4614e5cfbf74d50fc`（10MiB asr_model，与旧候选一致）
- app 内已确认包含新模型 SHA 字符串；旧 `9816...` 字符串不再存在。
- 已包含的对话修复：
  1. 板端加载 `christmas/dialogue.json` 与 `halloween/dialogue.json`，4 轮对话组可按 more/why/what else 推进；
  2. 板端加载 `common/qa/index.json`（原 60 主题 / 183 问），按匹配项读取 `answers/*.txt`；
  3. 高频 QA 16 个主题扩成 3 轮；overlay 另加 3 个主题（天气穿衣、呼吸水汽、萤火虫），共 63 主题 / 195 问；`tell me more` / `more please` / `another fact` 可推进；需要把 `zcode-software-review-20261206/qa-expansion/common/qa/index.json`（26,036 B，SHA `28a6a42b…`）覆盖到 014 卡的 `common/qa/index.json`（先备份原文件，答案文件不动，新条目自带 turns）；
  4. pending 确认窗口从 30 秒改为 120 秒（`PENDING_MS`）；
  5. “I don't want a story, I just want to talk” 在否定守卫之前进入 companion；
  6. Stop 自然变体（stop for a moment/second/minute、hold on、wait a moment/second、just a moment、one moment）；
  7. Continue 自然变体（keep playing、go ahead）；
  8. 否定 + 媒体/控制动词可出现在句中（如 “Please do not read the spooky part again”）；
  9. 情绪词表扩展（wobbly、uneasy、bang、left out、grumpy、annoyed、glad、cheerful），并支持 “I felt / I was / I heard / makes me / Is it okay to be”；
  10. 个人分享承接（“Can I tell you…”、“My…”、“I made…”、“The dog…”）不再直接落 fallback，而是追问 “What happened next?”；
  11. 感官分享（“smells like / tastes like / feels like”）→ “What does it remind you of?”；
  12. 愿望（“I wish…”）→ “What would your perfect day look like?”；
  13. “Do you think…” → “I am not sure. What do you think?”，不编造事实；
  14. “make up a story” → 明确“不能新编，只能读现成故事”，不假装生成；
  15. 最小猜谜游戏：soft/hard → big/small → guess，stop/bye 可退出；
  16. 统一会话记录（topic/turns/entity，TTL 120 秒）：每次 speak/play 记录 topic 与轮次；不清楚的陈述不再直接 “I did not catch that”，而是 “We were talking about that…” 承接；
  17. “What were we talking about?” 可回忆儿童友好 topic（the Moon / fireflies / what to wear / how you feel / our game 等）。
- 未完成：会话记录已有儿童友好标签，但各模块仍各自持有回合状态，还没有跨模块 3–6 轮规划器；`dialogue.json` 和 `common/qa` 的匹配是精确 + 唯一两词重叠，未见改述仍可能 miss。所有改动均未上板实测。

## PC 端真实 host DLL 对比（2026-12-06）

用 `english/build/babytalk_host.dll` 直接 `host_open` 三个模型，在同一组 11 条板端儿童 PCM 上跑，命令 `pc_host_eval.py`：

| 模型 | WER | errors / ref words |
|---|---:|---:|
| 新混合 int8 | **56.14%** | 32 / 57 |
| 旧 8000 int8 | 57.89% | 33 / 57 |
| 现役 int4 | 96.49% | 55 / 57 |

三个数字与板端 A/B 逐位一致，说明新模型在电脑端真实 DLL 路径可加载、可解码；PC 结果仍不是板端/儿童真声验收。

## 证据文件

`zcode-software-review-20261206/gpu/results/`：

- `FULL_DEV.json`、`MODEL_LAYOUT.json`、`best.json`
- `QUANT_COMPARISON_selection.json`（64 儿童 + 95 成人，float vs int8）
- `QUANT_COMPARISON_board.json`（11 条板端儿童同 PCM + 95 成人）
- `board_child_compare.tsv`（逐句 old/current/new）
- `PC_HOST_COMPARISON.json`（PC 真实 host DLL：new/old/current 三模型同 11 条 PCM）
- `train_balanced.log`、`export-balanced.log`
- `FULL_DEV_4500.json`、`best_balanced2_step4500.json`、`train_balanced2.log`、`full-dev-balanced2-4500.log`（第二配比，不采纳）
- `PC_TTS_QA_AUDIT.json`、`PC_CONTENT_PROBE.json`、`PC_DIALOGUE_PROBE.json`
- `model_step_05500.pt`（float checkpoint，38MB）
- `citrinet256_int8.info`（57MB，逐 op 图）
- `RESULTS.json`、`DONE.json`

## 成本与状态

- 实例 `cpod-1ykouth7m5xq` 已关机，页面显示实例 **0/小时**、关机不收费；系统盘 0.00 元/小时。
- 运行约 1 小时 05 分（21:35–22:41），按 ¥2.15/h 约 ¥2.3；余额未逐分核对。
- 未烧录、未开串口、未改 014 内容；板端候选只构建，等新硬件回板后验收。

## 口径限制

- OCSC 是 CC BY-NC-SA 4.0，仅非商业研究；商业销售需换数据或授权。
- 没有 Common Voice / 口音 test，**不能声称“任何口音都高”**；本批只证明儿童+Libri 成人混合有效。
- 11 条板端儿童同 PCM 有 3 秒截断，WER 不能与全 dev 直接比较；它是真实收音条件下的对照，不是儿童真人验收。
- 主机/板端 PCM 通过不等于儿童真实体验接受；仍需新硬件回板后的 1 米真人测试。

## 第二配比 0.65/0.35（2026-12-07）

- 训练：`field=0.65,libri=0.35`，lr 3e-5，6000 步，seed 20261207。
- 选择集最佳 step 4500：儿童 26.29% / 成人 9.40%（64/95 条）。
- **全 dev：儿童 34.52% / 成人 7.98%**；当前 0.6/0.4 模型是 32.38% / 7.09%。
- 两项都不如当前，**不采纳**；64 条选择集上的 26.29% 属于噪声/过拟合，不能拿它替换。
- 证据：`FULL_DEV_4500.json`、`best_balanced2_step4500.json`、`train_balanced2.log`、`full-dev-balanced2-4500.log`。

## PC 内容/TTS 审计（2026-12-07）

- QA overlay 100 条文本全部通过真实 nano TTS：**0 OOV / 0 失败**（含 bioluminescence）。
- 内容覆盖：19/19 个扩展/新增主题有 3 轮；23/23 个节日 dialogue 组有 4 轮；4/4 个指定 QA 主题命中并有 3 轮。
- 20 条改述只用 QA 匹配时命中 4/20；其余依赖板端的分享/情绪/愿望/猜谜分支，不能当“QA 库万能”。
- 证据：`PC_TTS_QA_AUDIT.json`、`PC_CONTENT_PROBE.json`、`PC_DIALOGUE_PROBE.json`。

## 新板 bring-up（2026-12-07）

- 板子 MAC `a4:cb:8f:ee:25:d8`，ESP32-S3 / 8MB PSRAM / 16MB Flash。
- boot log 通过：PSRAM、分区表、`SD_MOUNT ok`、`MEDIA entries=1650`、圣诞 dialogue_groups=12、万圣 11、`QA_INDEX entries=63`、TTS 音色、灯圈、KWS、`ASR_MODEL SHA256=99557ef7...`。
- **阻塞：ES8311 I2C 超时 → AUDIO_INIT_FAIL**；I2C 扫描 `sda=1 scl=1`、`found=0`，0x18 无 ACK。
- 下一步：查 ES8311 供电、SDA/SCL 到 GPIO40/41 通断、外部上拉、RESET 脚、QFN 方向/连锡；修好后先看 `I2C_ACK 0x18`，再烧回产品 APP `69fa3d6b...`。
- 详细报告：`board-bringup-20261207/BRINGUP_REPORT.md`。
