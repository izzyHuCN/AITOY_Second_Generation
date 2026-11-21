# 离线 ASR 方案对比（ESP32-S3-WROOM-1U-N16R8，16MB Flash + 8MB PSRAM）

> 2026-11-20 只读调研，未在板上实测，未改运行代码。数据来自公开仓库/文档；所有“推算”均已标注。

## 结论

1. **同芯片上能跑通的开放词汇英语 ASR 只有两类**：现用 **BabyTalk**（citrinet256 int4）和 **Oído v2**（2026-11，同款 N16R8 的实机项目）。
2. **Whisper / Moonshine / sherpa-onnx / Vosk / Picovoice Cheetah 等都不能直接搬**：权重 20–40MB，超过 8MB PSRAM；或根本没有 Xtensa/ESP32-S3 移植。
3. **ESP-SR（WakeNet/MultiNet/AFE）不是开放词汇替代**：MultiNet 最多约 200–300 条闭集命令；但 AFE（AEC/NS/VAD）对“BGM/TTS 回声 + 玩具噪声”这个真实瓶颈是对症的。
4. **Oído v2 是唯一“更强且塞得进”的候选，但不是无脑升级**：权重 **CC BY-NC-SA 4.0 禁商用**（需 Lokutor 授权）、**无儿童语音评测**、单核 RTF 0.72（实时余量比 BabyTalk 小）、端到端延迟并不更短。

## 基线：BabyTalk（现用）

来源：<https://github.com/tlack/babytalk>（2026-11；代码 MIT；权重 CC-BY-4.0，源自 NVIDIA citrinet256）

| 指标 | 数值 |
|---|---|
| 模型体积 | fp32 39MB → int8 9.8MB → int4 **6.0MB**（int4 就地读 flash） |
| 内存 | STT 约 **84.5KB** 内部 RAM；nano TTS 另 1.9MB flash / 0.5MB PSRAM |
| 速度 | 1s 音频 0.35s、2s 0.51s、4s 0.83s、10s 1.72s（约 **RTF 0.26–0.35**） |
| 清洁 WER | int4 **8.2%**、int8 6.3%、fp32 3.8% |
| 板载真实噪声 WER | int4 **58.1%**、int8 51.5%；官方 noisy 微调 int4 **42.7%** |
| 形态 | 非流式，英语 only，说完再转写 |

**关键判断**：噪声场景下全精度也错一半，说明主要矛盾是**噪声/域偏移**，不是模型容量；官方 noisy 微调就能把 int4 从 58.1% 降到 42.7%。

## 候选对比（按能否塞进 16MB+8MB 排序）

| 方案 | 权重 | 运行内存 | S3 实机 | 开放词汇 | 许可 | 证据 |
|---|---|---|---|---|---|---|
| **BabyTalk**（现用） | 6.0MB int4 | 84.5KB IRAM | 是 | 是 | 代码 MIT / 权重 CC-BY-4.0 | RTF .26–.35；8.2 清洁 / 58.1 板载噪声 |
| **Oído v2a** | 9.0MB（int4+LM） | ≥122KB IRAM + 2.4MB PSRAM 峰值 + 0.9MB mic | 是（麦克风路径作者未实测） | 是 | 代码 GPLv3 / 权重 **CC BY-NC-SA 4.0（禁商用）** | RTF .72 单核；LibriSpeech 流式 7.14/16.37 |
| ESP-SR MultiNet7 | 2.92MB PSRAM | 18KB IRAM | 是 | 否，≤300 词 | ESPRESSIF MIT（限 ESP 芯片） | 8.5/21.3；3m 命令词 92–97% |
| ESP-SR AFE | 0.74MB PSRAM | 60KB IRAM | 是 | — | 同上 | AEC/NS/VAD，约 19% 单核 |
| sherpa-onnx 最小 20M | ~20MB int8 | onnxruntime | 否 | 是 | Apache-2.0 | 无 S3 数据 |
| Moonshine tiny | ~27MB int8 | — | 否 | 是 | MIT | PC fp32 5.0/12.1 |
| Whisper tiny | ~39MB int8 | — | 否 | 是 | MIT | PC fp32 6.3/15.9 |
| Vosk small | 40MB | ~300MB | 否 | 是 | Apache-2.0 | 9.9/21.6 |
| Picovoice Cheetah | 34MB | — | 否 | 是 | 商业 | 无 S3 数据 |

## Oído v2 的三条硬约束

1. **许可**：权重 CC BY-NC-SA 4.0，models/TERMS.md 要求商用书面授权；这是产品化一级门禁。
2. **儿童数据缺失**：全部评测是 LibriSpeech 成人朗读；6–9 岁 + 玩具扬声器 + 房间混响下的退化幅度未核实。
3. **实时余量更小**：单核 RTF 0.72（双核路径作者自述“硅上结果错误已禁用”），只剩 28% 给 TTS/BGM/UI；默认 800ms 静音断句，端到端约 1.1–1.3s，并不比 BabyTalk 快。

## 建议（由用户拍板）

- **A（低风险，推荐先做）**：不换模型。用 100–300 句“儿童 + 玩具扬声器 + 房间”域内录音做 BabyTalk noisy 微调；同时做**受限语法/短语约束**（故事名、数字、节日问句的受控词表）与二次确认。预期噪声场景从 58% 往 40% 以内走，成本是录音 + 软件，不引入许可风险。
- **B（押注）**：换 Oído v2。唯一“更强且同芯片”，但必须先解决商用授权与儿童数据验证，并接受延迟不降、算力余量变薄、重新分区。
- **C（混合）**：BabyTalk 保留为主识别 + ESP-SR MultiNet/WakeNet 做高频指令/打断的“秒回”通道 + AFE 前端降噪。工程复杂度最高，但每块都在官方支持范围。

**本轮不动 ASR 模型**；当前改动只修“已听成 helo/hallo/hulo/kalo 的问候不掉进 unclear”，不改变声学识别率。

## 主要来源

- BabyTalk：<https://github.com/tlack/babytalk>
- Oído：<https://github.com/lokutor-ai/oido>、<https://arxiv.org/abs/2610.13447>
- ESP-SR：<https://docs.espressif.com/projects/esp-sr/en/latest/esp32s3/benchmark/README.html>
- sherpa-onnx：<https://github.com/k2-fsa/sherpa-onnx>
- Vosk：<https://alphacephei.com/vosk/models>
- Whisper：<https://github.com/openai/whisper>
- Moonshine：<https://github.com/moonshine-ai/moonshine>
- Picovoice：<https://picovoice.ai/products/cheetah/>
