# 数据清单审核

来源：`transition-20261206/asr-overnight/data/`
结论：数据可复用；OCSC 许可限制和标签口径必须保留；新增 Libri 未超 1GB。

## 1. 旧 OCSC（保留复用）

| split | 句数 | 说话人 | bytes | 时长 |
| --- | ---: | ---: | ---: | ---: |
| train | 26,099 | 63 | 2,263,595,274 | 19.639 h |
| dev | 3,150 | 8 | 268,216,738 | 2.327 h |
| test | 2,713 | 8 | 245,792,400 | 2.133 h |

- speaker overlap：0；cross-split exact audio overlap：0。
- 许可：`CC-BY-NC-SA-4.0`，`training_scope=noncommercial_research`。
- 人类音频审核：本批未做（`human_audio_audited_this_batch=false`）。
- 旧 119 pilot：103 条与 train 同说话人/同音频，历史回归，不作独立测试。
- 1052 本机 capture：`local_only=true`、无可靠转写，未训练/未上传。
- test 2,713：封存，未出现在 `AUDIO_TRANSFER`。

## 2. 新 LibriSpeech（待 Harness 复核）

| split | 句数 | 说话人 | 解包 bytes | 许可 |
| --- | ---: | ---: | ---: | --- |
| train-clean-5 | 1,519 | 28 | 344,648,212 | CC-BY-4.0 |
| dev-clean-2 | 1,089 | 26 | 134,653,742 | CC-BY-4.0 |

- 压缩包：332,954,390 + 126,046,265 = 459,000,655 B。
- 解包 + 压缩包总计：938,302,609 B。
- 上限：1,000,000,000 B；余量：61,697,391 B。
- 官方 MD5 已核对；train/dev 说话人重叠 0。
- 仍未完成：人工听审、来源许可最终确认（Harness）。

## 3. 传输包

`deployment/AUDIO_TRANSFER.jsonl`：

- 31,857 行 / 3,011,113,966 B。
- OCSC 29,249（train+dev），Libri 2,608。
- test 条目 0；`asr-captures` 0。
- 音频包 `audio-upload.tar.gz` 31,857 条，gzip 完整，SHA 匹配。

## 4. 训练目标 OOV

`board_vocab.json` 256 项；当前训练 manifest 的 WordPiece 跳过字符为 **0**，
但仍必须保留计数/过滤逻辑，因为 `WordPiece.encode` 会静默跳过未知字符。
`zero_infinity=True` 仍可能掩盖不可对齐/重复标签样本；训练前必须显式检查。
