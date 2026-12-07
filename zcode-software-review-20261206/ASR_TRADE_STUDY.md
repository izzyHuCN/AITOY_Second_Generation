# ASR 路线 trade study：是否必须继续 BabyTalk/Citrinet-256？

## 约束

- 端侧离线：ESP32-S3 N16R8（16MB Flash / 8MB PSRAM），无云。
- 模型分区：当前 10MiB（0x310000–0xD10000）；6MiB 方案仍可作为 fallback。
- 音频：16kHz 单声道，1 米远场，儿童/成人/口音混合。
- 延迟：命令/对话首字要快；长故事不依赖 ASR 流式，但对话要实时。
- 现有 runtime：MMRT v2（1-D int8 算子：DWCONV/CONV1X1/MEAN/LUT/MUL/ADD），S3 汇编 kernel；词表 256 BPE + blank。
- 训练/导出链：NeMo Citrinet-256 → ONNX → ESP-PPQ int8 → MMRT；可替换权重/数据，不必换 runtime。
- 团队两天窗口：不能从零写新 kernel；新架构风险高。

## 候选对比

| 方案 | 尺寸/内存 | 端侧可行性 | 数据/训练 | 两天风险 | 结论 |
|---|---|---|---|---|---|
| **Citrinet-256 int8 混合微调** | 9.78MB，10MiB 分区 | 已验证（旧 8000 同架构） | 可直接复用现有 NeMo/ESP-PPQ/MMRT 链 | 低 | **主路径** |
| Citrinet-256 int4/CB4 混合 | 6.0MB，6MiB 分区 | 已验证（现役） | 同上，量化损失需评估 | 中 | 6MiB fallback/对照 |
| QuartzNet-15x5 / Citrinet-128 | 更小 | 需新导出/可能新 kernel | 需重训/改结构 | 中高 | 仅在尺寸/延迟不够时评估 |
| Citrinet-512 / Conformer | 更大 | 16MB Flash 放不下/更慢 | 需新 kernel/导出 | 高 | 不取 |
| Whisper tiny/base | 39MB+ / 更大 | 放不下、延迟高 | 需不同 runtime | 极高 | 不取 |
| wav2vec2/HuBERT | 95MB+ | 放不下 | 需不同 runtime | 极高 | 不取 |
| ESP-SR MultiNet/WakeNet | 小 | 固定命令/唤醒，非开放词表 | 不能做自由对话 | 低但能力不足 | 只能做唤醒/命令补充 |
| 云端 ASR | — | 违反完全离线 | — | — | 禁止 |

## 结论

1. **不是“必须用 BabyTalk 那套”**：BabyTalk 只是现有 runtime/导出链；模型是 Citrinet-256，权重和数据可以完全重做。
2. **两天内最稳的主路径**：保留 MMRT/ESP-PPQ 导出链，**从 base Citrinet-256 重新混合微调**（不是继续旧儿童 checkpoint），导出 int8（10MiB）和 int4/CB4（6MiB）两版对照。
3. **替代架构只做纸面评估/小实验**：QuartzNet/Citrinet-128 只有在混合模型仍超尺寸或延迟不达标时才进入；Whisper/wav2vec2/Conformer 在 16MB/8MB 约束下不现实。
4. **普适性主要靠数据，不靠换架构**：成人标准 + 口音 + 儿童 + 命令/对话 TTS + 噪声/语速增强；分层评测。Citrinet-256 的容量有限，但比“只训练儿童”的旧模型更平衡。
5. **解码层**：保留 CTC greedy + B3 约束重评分/命令语法；对媒体点播、Stop/Continue/Bye/灯控继续用受限语法，避免开放词表误触发。若混合模型成人/口音仍弱，可加轻量 n-gram/命令 LM 重评分，不增加端侧大模型。

## 训练建议

- 起点：官方/现有 LibriSpeech base Citrinet-256（不是旧 8000 儿童 checkpoint），避免成人能力被遗忘。
- 数据配比初始：儿童 0.4 / 成人标准 0.3 / 口音 0.2 / 命令对话 TTS 0.1；按 dev 结果调整。
- 增强：语速 0.9–1.1、增益、房间混响/噪声床；保留口音，不做“标准音”强制。
- 选点：每 500 步看 child dev + adult dev + accent dev；test 封存，只最终跑一次。
- 导出：int8 真实量化 + 校准；int4 CB4 真实 packing；报告 bytes/input exponent/wfmt；>6MiB 标 research-only，不写 6MiB 板。
- 验收：host WER + 板端同 PCM；不能只看 loss 或单句。

## 待确认

- GPU 实例/预算（本地无 NVIDIA）。
- 口音优先级（US/UK 先，Common Voice 全球英语分层）。
- 产品是否商业销售（决定 OCSC 儿童数据是否可用）。
