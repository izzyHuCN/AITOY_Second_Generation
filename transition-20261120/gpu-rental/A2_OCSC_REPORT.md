# A2 — OCSC 儿童语音 Citrinet 微调报告（8000 步，2026-11-21）

> 目的：把 BabyTalk/icefall 的 Citrinet-256 从 LibriSpeech 英语（成人朗读）适配到 6–9 岁儿童自然说话，并在 RTX4090 上完成 8000 步微调、int8/int4 导出、field test 评测与板端分区核对。
> 授权边界：OCSC 为 **CC BY-NC-SA 4.0，仅非商用研究**；本报告与模型只用于 AITOY 二代研究，不得商用分发。数据不上传可保留的云，实例用完即删。

---

## 1. 结论（先看这五条）

1. **8000 步有效**：field test 119 条，float WER **31.9%**（4000 步 37.0%，零样本 85.8%）；比 4000 步再降 5.1 个点。
2. **int8 是当前最佳候选**：WER **46.1%**，比 4000 步 int8（50.0%）好 3.9 点；文件 **9,776,704 B**，现有 asr_model 分区 **10,223,616 B** 可放入，余 **446,912 B**，**不需要改分区**。
3. **int4 不可取**：同一权重 int4 GPTQ WER **63.4%**，量化损失约 17 分；只比现役旧 int4（86.9%）好，远不如 int8。不要为了 6MB 分区退回 int4。
4. **量化仍是主瓶颈**：float→int8 损失约 14 分，int8→int4 再损失约 17 分；下一步收益在 **A1 受限语法/域内词表** 与 **QAT/更好校准**，不是继续堆训练步数。
5. **板端 RTF 未实测**：上游同架构 S3 数据 int8 2s≈498ms、4s≈675ms、10s≈1187ms；按键说话可接受，但必须上 3.1 板实测 RTF/内存/发热后再决定替换现役模型。

---

## 2. 数据与口径

| 项 | 值 |
|---|---|
| 语料 | OCSC（Open Children Speech Corpus）field 子集 |
| 训练 | 26,099 条 / 19.64 h |
| 测试 | 119 条 / 0.07 h（field test） |
| 说话人 | 6–9 岁儿童；119 条中 66 条为单词、其余为短语/句子 |
| 许可 | CC BY-NC-SA 4.0，仅非商用研究 |
| 评测口径 | 整段单次解码，贪婪 CTC，词级 WER（%）；未做 LM、未做命令集映射 |

**重要**：31.9%/46.1% 是**开放词表原始 WER**，不等于产品命令成功率。产品会加 A1 受限语法/域内词表（hello、play、story、number、holiday 等），实际命令命中率会显著高于该数字；但该数字可用于横向比较模型/量化。

---

## 3. 训练

- 硬件：RTX4090 24GB（优云智算 aitoy-a2），CUDA 12.8，torch 2.11.0+cu128。
- 命令：`cd /root/aitoy/train && PYTHONUNBUFFERED=1 uv run finetune.py --device cuda --steps 8000 --batch 24 --workers 8 --weights field=1.0 --eval-every 1000 --ckpt-every 1000`
- 速度：8.67 steps/s，8000 步约 **15.4 分钟**；最终 loss 1.081。
- run 目录：`/root/aitoy/data/train/runs/20261121-053639`
- checkpoint：`model.pt`，39,562,823 B，SHA256 `7CF0869CAFE0016DCAFB7287B4E45A71B7A8D5A7958EADE348AC3001C5B07296`

### 3.1 WER 曲线（field test，119 clips）

| step | 0 | 1000 | 2000 | 3000 | 4000 | 5000 | 6000 | 7000 | 8000 |
|---|---|---|---|---|---|---|---|---|---|
| WER% | 85.83 | 71.65 | 59.84 | 55.12 | 45.67 | 39.76 | 36.22 | 33.07 | **31.89** |

对照 4000 步旧 run：0=85.83，500=70.47，1000=70.47，1500=64.57，2000=58.27，2500=52.36，4000=37.01。

**判断**：8000 步仍在下降但已趋缓（7000→8000 仅 1.18 分）；再翻倍到 16000 步预计收益 <2 分，不如做 A1 语法约束和 QAT。

---

## 4. 导出与量化

### 4.1 ONNX

- 命令：`CITRINET_CKPT=.../model.pt uv run export_onnx.py --win 1600 --cle`
- 产物：`citrinet256_static1600_cle.onnx`，38.7 MB
- 数值：worst rel diff **4.44e-07**，argmax agreement **1.00000**
- 输入 `feats` [1,80,1600]；输出 `logits` [1,257,200]

### 4.2 int8（esp-ppq）

- 命令：`CITRINET_CKPT=.../model.pt uv run mmrt_quant.py`
- 量化张量：162 个；input scale/zero-point (0.0625, -4.0)
- 产物：`citrinet256_int8.mmrt`，**9,776,704 B**，369 ops / 370 tensors，output 272 ch（257 valid）
- 一致性：`mmrt_check_model.py` 对 3 条 test clip（test_00019220_6001 / test_00028110_6002 / test_00022720_6003）347 tensors 全部 0 differ，logits **BIT-EXACT**；转写与 PPQ 完全一致。

### 4.3 int4 GPTQ

- 命令：`CITRINET_CKPT=.../model.pt uv run int4_gptq.py --calib 128 --every 4`
- 变体：`gptq16`，codebook int4
- 校准：165 input tensors，128 clips，198 s
- 指标：`rel_weight_err=0.1949`，`bias_clipped=0`，subset test-clean[::4] WER **72.917%**（30 clips），总耗时 290 s
- 产物：`citrinet256_cb4_gptq16.mmrt`，9,776,704 B（与 int8 同尺寸是 codebook 格式所致，不是同一文件）

### 4.4 最终 WER 对比（field test，119 clips）

| 模型 | 大小 | WER% | 相对 float |
|---|---:|---:|---:|
| float（PyTorch，8000 步） | 38 MB | **31.9** | — |
| **int8（8000 步）** | **9.78 MB** | **46.1** | +14.2 |
| int4 GPTQ（8000 步） | 9.78 MB | 63.4 | +31.5 |
| int8（4000 步，旧） | 9.78 MB | 50.0 | +18.1 |
| int4（4000 步，旧） | 9.78 MB | 64.2 | +32.3 |
| **int4（现役，零样本）** | 9.78 MB | **86.9** | +55.0 |

**结论**：8000 步 int8 比现役 int4 好 **40.8 个点**；int4 即使加训到 8000 步也只到 63.4%，量化损伤无法靠训练弥补。选 int8。

---

## 5. 板端分区与资源核对

文件：`transition-20261119/software-program/firmware/partitions.csv`

| 分区 | offset | size | 字节 | 用途 |
|---|---:|---:|---:|---|
| nvs | 0x9000 | 0x6000 | 24,576 | 配网/音量/上次位置 |
| phy_init | 0xf000 | 0x1000 | 4,096 | RF 校准（ESP-IDF 固定） |
| factory | 0x10000 | 0x200000 | 2,097,152 | 应用 |
| asr_model | 0x210000 | 0x9C0000 | **10,223,616** | int8 ASR |
| tts_model | 0xBD0000 | 0x60000 | 393,216 | nano TTS |
| g2p_lex | 0xC30000 | 0x360000 | 3,538,944 | 词典/文本资源 |
| storage | 0xF90000 | 0x70000 | 458,752 | 小文件/NVS 备份 |

- int8 9,776,704 B 放入 asr_model 后余 **446,912 B**（约 4.4%），足够；不需改分区表。
- int4 与 int8 同尺寸（9.78MB），**没有分区收益**，不存在“为了 6MB 分区选 int4”的理由。
- 板端 RAM：模型 mmap 到 flash，运行时只占 activation；8MB PSRAM 下 int8 与 int4 的峰值差异需实测，但同尺寸 codebook 模型预计差异很小。

### 5.1 速度参考（上游 mmrt README，Waveshare ESP32-S3-CAM，无 PSRAM cache）

| 音频长度 | int8 | int4 |
|---|---:|---:|
| 1 s | 374 ms | — |
| 2 s | 498 ms | 363 ms |
| 4 s | 675 ms | — |
| 10 s | 1187 ms | — |

- 2 s 命令：int8 只比 int4 慢约 0.135 s，儿童按键说话完全可接受。
- 10 s 长句：int8 1.19 s，仍 < 实时；但这是上游板数据，3.1 板 flash/PSRAM 带宽、CPU 主频、cache 配置不同，**必须以实机为准**。
- 风险点：PSRAM 未开 cache 时权重逐层搬运，RTF 可能比上表差 1.3–2×；若 10 s 长句 RTF >1，用“单句 ≤6 s + 分段”兜底，不影响 2–4 s 命令。

---

## 6. 产物与校验

本机目录：`C:\AITOY_NEW\Second_Generation\transition-20261120\gpu-rental\download\`

| 文件 | 字节 | SHA256 |
|---|---:|---|
| citrinet256_int8_8000.mmrt | 9,776,704 | `9816D267C54434674275472D6AFF7DD243FBC07D90B7E1D68F13D658FD23DE98` |
| citrinet256_int4_8000.mmrt | 9,776,704 | `DF39A642BF655454E23A7C023D7917AEAB1BFE6EDCA4D0B9CBEF4981B881E087` |
| model_8000.pt | 39,562,823 | `7CF0869CAFE0016DCAFB7287B4E45A71B7A8D5A7958EADE348AC3001C5B07296` |
| citrinet256_int8_4000.mmrt（对照） | 9,775,936 | `02BB91FFD5A191CB8AF9F6E9597797D395F0F36367BB9A03A1471C7B7110A512` |

远端同名文件已用 `sha256sum` 核对，三个 hash 与本机一致。

---

## 7. 复现命令（远端）

```bash
# 1) 训练
cd /root/aitoy/train
PYTHONUNBUFFERED=1 uv run finetune.py --device cuda --steps 8000 --batch 24 \
  --workers 8 --weights field=1.0 --eval-every 1000 --ckpt-every 1000

# 2) 导出 ONNX + int8 + int4
cd /root/aitoy/export
export CITRINET_CKPT=/root/aitoy/data/train/runs/20261121-053639/model.pt
uv run export_onnx.py --win 1600 --cle
uv run mmrt_quant.py
uv run mmrt_export.py
uv run int4_gptq.py --calib 128 --every 4

# 3) 一致性
mkdir -p /root/aitoy/mmrt/build
uv run mmrt_check_model.py test_00019220_6001 test_00028110_6002 test_00022720_6003

# 4) 评测（field test）
cp data/train/runs/20261121-053639/export/mmrt/citrinet256_int8.mmrt /root/aitoy/models/
cp data/train/runs/20261121-053639/export/mmrt/citrinet256_cb4_gptq16.mmrt /root/aitoy/models/citrinet256_int4.mmrt
uv run field_eval.py --split test --models int8 --float-ckpt .../model.pt -j 8
uv run field_eval.py --split test --models int4 --float-ckpt .../model.pt -j 8
```

**已知脚本问题（远端已临时修补，不随产物交付）**：
- `citrinet.py:31`：设 `CITRINET_CKPT` 后导出目录在 `ckpt.parent/export`，不是仓库根 `export/`。
- `mmrt_check_model.py`：需先 `mkdir -p /root/aitoy/mmrt/build`；默认 ref clips 不存在，必须显式传 test clip 名。
- `field_eval.py:50` 原为 `r["speaker"]`，OCSC manifest 没有该字段，已改为 `r.get("speaker","human")`；line 204 仍用 `r['id']`，打印表格后 KeyError，TSV 不生成，但 WER 已输出。

---

## 8. 下一步（按优先级）

1. **A1 受限语法/域内词表**（最高收益，成本最低）：把 ASR 输出约束到命令集 + 数字/标题热词，预计把“开放词表 46.1%”转成“命令命中率 80%+”；不换模型、不改硬件。
2. **3.1 板端实测 int8**：2 s / 4 s / 10 s 的 RTF、首字延迟、峰值 RAM、电流、发热；通过后再替换现役 int4。需用户本轮启动指令才可开串口/烧录。
3. **若 int8 RTF 不达标**：再评估 int4 + `--keep-io`（首层 1x1 + CTC decoder 保 int8），或 QAT；不要直接退回 int4。
4. **20 轮/15 分钟真机**与 S1-5 内容初筛，仍按原计划。
5. **删除实例**：产物已下载并核验后删除，不建快照；OCSC 数据不保留在云。

---

## 9. 风险与限制

- OCSC 仅非商用研究；若产品商用，需换商用许可语料或自采数据重训。
- field test 仅 119 条，置信区间较宽（约 ±4–5 个点）；31.9 vs 37.0 的 5 分差异在统计上边缘，但 8000 vs 4000 的 int8 50.0→46.1 同向，结论仍成立。
- 测试集是单词/短语为主，未覆盖产品全部句式（“play the story of …”“what is …”）；A1 语法与真实 20 轮才是产品口径。
- int8 的 46.1% 是整段 greedy 解码；产品可用 CTC beam + 词典/语法 rescoring 进一步降 WER，但板端算力要另算。
