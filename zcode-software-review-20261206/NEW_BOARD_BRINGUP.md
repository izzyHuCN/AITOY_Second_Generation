# 新板到达前后 24 小时行动清单（2026-12-06）

新板只改了**收音链路**（底噪更干净）和**咪头**（距离更远），其余没改。这意味着：
- 收音/距离是这轮唯一变好的地方；
- **TF、PA 复位、I2C 这几个旧问题不会因为换咪头自动消失**。上一块新板 …25:e0 的 TF 挂载失败、播放瞬间 POWERON 复位，仍要按“未修复”对待。

## 0. 不要做的事

- **不要再手焊一块新板**。新板改的正是咪头/收音链路，手工焊接是前几块板故障点分散的最可能原因。等硬件部门的新板；要练手就用废板。
- **不要给 …25:58 上电**（两次返修后仍 I2C/TF 失败，2026-12-05 上电升温）。
- 不要用旧板/PC 结果冒充新板验收；不要用单句通过冒充对话通过。

## 1. 今天就能做（无新板）

### A. 咪头 + USB 声卡预测试（最高优先）

目的：在焊到板子前，先确认新咪头本身是否干净、距离是否真的更远。

1. 咪头接 USB 声卡/PC 麦克风输入（按 datasheet 供偏置；电驻极体注意偏置电阻）。
2. 安静房间录 10 秒底噪；再在 10 / 30 / 50 cm 说同一组 11 条 OCSC 儿童句（或固定 5 句）。
3. 记录：底噪 RMS/peak、语音 RMS/peak、是否削顶、1–4 kHz 能量。
4. 用 `zcode-software-review-20261206/gpu/pc_host_eval.py` 的同一 DLL 路径跑 WER；把 PC 声卡录音与板端 11 条 PCM 对比。
5. 结论只写“咪头+声卡”层，不写“新板通过”。

### B. PC 端继续跑（不上板）

- 新 int8 已在 PC 真实 `babytalk_host.dll` 上验证：11 条同 PCM 56.14%（旧 57.89%、现役 96.49%）。
- 用 PC 文本层跑 3 轮 QA / 节日 dialogue / 20 条改述；记录哪些是内容命中、哪些是 fallback。
- 用 PC 跑 TTS 长句/分段，确认新 QA 文案都能合成（TTS 仍是旧音色，不改内容）。

### C. 旧板 …25:e0 的“非麦克风”bring-up

只做不被咪头/PA 阻断的部分：

- 烧 10MiB 分区表 + 新 app + 新模型；读回模型前缀 SHA。
- 看 boot log：新 HASH、`MODEL_BYTES 9776448`、`mmrt_open` 通过。
- TF 挂载（旧板 TF 正常）、014 内容、故事/音乐索引、按键、灯圈、TTS 播放、ASR 固定 PCM 自测。
- **不判**麦克风收音、1 米距离、PA 播放复位（旧板这两项已知有问题）。

## 2. 新板到达后的前 30 分钟

1. 台面电源限流 500 mA，先量 3V3/1V8 对地无短路，再上电。
2. 烧写顺序：
   - `partition-table.bin @0x8000`（仅当仍是旧 6MiB asr_model 布局）
   - `m31_full_mixed5500_dialogue_qa_common.bin @0x10000`
   - `citrinet256_int8_mixed5500.mmrt @0x310000`，**只写 9,776,448 字节**，不要用 10MiB 填充覆盖。
3. esptool 读回模型前缀，SHA 必须为 `99557ef7...`；boot log 必须出现新 HASH 和 `MODEL_BYTES 9776448`。
4. TF：
   - 先 4-bit；失败则烧 `build-candidate-sd1bit` 的 1-bit app（10 MHz，DAT0-only）。
   - 1-bit 仍失败 → 停，按硬件查 3V3、CMD 上拉、卡座、走线；不要再靠软件硬撑。
5. 麦克风：
   - 烧 `build-candidate-mic-sweep`（`M31_MIC_SWEEP_AUTO=1`），串口看 6 组 PGA/数字增益/DAC mute 的 RMS/peak。
   - 选底噪低且不削顶的一组；再录 10/30/50 cm 同一组句，跑 ASR。
6. PA/播放：
   - 播 TTS/故事，观察是否 POWERON 复位；若复位，先查 PA 电源/软启动/大电容，软件只能加 unmute 延迟，不能修电源。
7. 按键、灯圈、I2C 扫描；确认 ES8311 地址/上拉。

## 3. 关键判断

- **新板成功的最小集**：boot + 模型 SHA + TF 挂载 + 1 米语音可转写 + TTS 可播 + 不复位。
- **不要**因为“新咪头底噪低”就认为 TF/PA 也好了；这三块是独立电路。
- **不要**因为 PC/旧板通过就认为新板通过；新板只改咪头，旧板问题仍在。

## 4. GPU 再训练几个小时？

可以做，但不是当前最高杠杆：

- 现模型全 dev 儿童 32.38% / 成人 7.09%，板端同 PCM 56.14%；瓶颈更像咪头/房间/3 秒截断，不是干净数据不足。
- 若再训，目标应是**噪声/混响/远场增强 + 命令/对话 TTS**，不是再堆 Libri 干净句；保留当前模型做基线，不覆盖。
- 实例已关机；重启按 ¥2.15/h 计费，余额约 ¥6，跑 2 小时约 ¥4.3；需你确认再开。

## 5. 现有产物

- 候选 app：`zcode-legacy-board/artifacts/m31_full_mixed5500_dialogue_qa_common.bin`（2,923,920 B，SHA `69fa3d6b...`）
- 模型：`zcode-legacy-board/artifacts/citrinet256_int8_mixed5500.mmrt`（9,776,448 B，SHA `99557ef7...`）
- 1-bit SD app：`zcode-legacy-board/artifacts/m31_full_mixed5500_sd1bit.bin`（2,923,920 B，SHA `70315ce8...`）；脚本 `candidate-mixed-5500/build-candidate-sd1bit.bat`
- 咪头扫频构建脚本：`candidate-mixed-5500/build-candidate-mic-sweep.bat`（用 `M31_MIC_SWEEP_AUTO=1` 现场构建）
- PC DLL 对比：`zcode-software-review-20261206/gpu/results/PC_HOST_COMPARISON.json`
