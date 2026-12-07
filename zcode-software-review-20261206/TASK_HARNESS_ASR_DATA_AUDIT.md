# TASK HARNESS：ASR 数据/许可/US 英语配比只读审计

> 用户已确定市场为**美国**，口音优先级 US/UK 先、暂不考虑其他地区。本任务只读，不下载、不上传、不占串口、不写 TF、不改固件/014/生产源码。
> 唯一输出：`C:\AITOY_NEW\Second_Generation\zcode-software-review-20261206\harness-asr-data-audit\`

## 输入

- `zcode-software-review-20261206/DATA_LICENSE_MATRIX.md`
- `zcode-software-review-20261206/ASR_TRADE_STUDY.md`
- `transition-20261206/asr-overnight/data/` 现有清单：OCSC train/dev/test、Libri train-clean-5/dev-clean-2
- 公网数据集的官方许可/元数据（只查许可与口音标签，不下载完整音频）

## 要回答

1. **许可**：逐项核对 OCSC、LibriSpeech、Common Voice、MLS English、VoxPopuli、TED-LIUM、People's Speech 的许可是否允许“训练 + 商业产品”。标出 ND/NC/SA 限制。
2. **US 英语配比**：在美国市场前提下，给出一个 1GB 训练字节内的配比方案（儿童 OCSC + Libri 成人 + Common Voice US + 命令/对话 TTS），并说明每个来源的句数/时长/说话人/字节。
3. **口音分层**：Common Voice US 的 accent/age/gender 元数据是否可用；如何按 speaker/accent 做 dev/test 隔离；不要用 test 选点。
4. **数据缺口**：现有 OCSC 儿童 + Libri 成人能否覆盖 6–9 岁儿童 + 美国成人；缺什么（儿童口音、远场、噪声、命令词）。
5. **商业风险**：如果产品商业销售，OCSC 非商业许可的替代方案（授权、合成儿童语音、其他可商用儿童数据）；给出可执行建议，不自行下载/采购。

## 交付

写入 `harness-asr-data-audit/`：

- `LICENSE_MATRIX.md`：来源/许可/商用/训练/衍生/证据链接。
- `US_MIX_PLAN.md`：1GB 内配比、句数/时长/说话人/字节、训练/ dev/test 划分。
- `ACCENT_SPLIT.md`：Common Voice US accent 元数据与隔离方案。
- `GAPS.md`：覆盖缺口与风险。
- `HASHES.json`：输入/输出哈希。

## 边界

- 只读；不下载完整数据集、不上传、不训练。
- 不占串口、不写 TF、不改 014/固件/生产源码。
- 不把旧 119 pilot 当独立测试；OCSC test 封存。
- 不采购/不联系第三方；只给建议。
