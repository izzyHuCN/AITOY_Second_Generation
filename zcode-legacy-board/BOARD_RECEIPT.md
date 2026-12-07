# 旧板 8000 模型实测回执

日期：2026-12-06

## 设备与写入

- 芯片：ESP32-S3 QFN56，revision v0.2；MAC `a4:cb:8f:ee:26:50`，对应历史审计中的旧板。
- Flash：16 MiB，manufacturer `0x46`，device `0x4018`。
- 烧录前分区表前 3,072 B SHA-256 为 `d62b9f25d858925aff8992c0c63909a12a84005f711890169d876d9825029d1d`，与审计备份一致。
- 写入地址仅为 `0x8000` 分区表、`0x10000` 自测 app、`0x310000` 8000 模型。没有写 bootloader，没有整片擦除。
- 三段 `write_flash` 均报告 `Hash of data verified`。输入 SHA-256 分别为分区表 `c52529069a1cda51ee4b70b7feabe65d030f2dc0ddda0fe4614e5cfbf74d50fc`、自测 app `e0b5132fbb4ad7b9743cad030cce07661bf85049c356f154bc7f8a42ce920b3d`、模型 `9816d267c54434674275472d6aff7dd243fbc07d90b7e1d68f13d658fd23de98`。
- 独立 Flash 回读：分区表 4 KiB 成功，前 3,072 B 匹配候选分区表，尾部 1 KiB 全为 `0xFF`；自测 app 3,005,904 B SHA 完全匹配。模型完整回读因默认串口速率过慢，在约 5% 时中止，模型写入仍有 esptool 写后校验通过作为证据。

烧录日志为 `logs/flash-legacy-8000-20261206.log`。启动与测试日志为 `logs/boot-8000-selftest-20261206.log`。分区表与 app 回读文件位于同一 `logs/` 目录。

## 启动与固定 PCM

- 启动分区表显示 `asr_model` 位于 `0x310000`、长度 `0x00A00000`（10 MiB）。
- 固件打印模型 SHA `9816d267...de98`、`bytes=9776704`、`partition_bytes=10485760`、`input_exp=-4`、`out_valid=257`、`out_channels=272`。
- 出现 `READY sd=1 psram=4282128 internal=172523`，未见 ASR 分区、模型或 S3 初始化失败。
- 固定 PCM 自测完成，结果为 `ASR_SELFTEST match=0 text=go forw ten meters`，与主机对照记录的真实文本差异一致，未修改断言。
- 固定 PCM 模型推理约 1.091 s；启动时 24/24 提示语预热完成。

## 真实收音

- 用户在进入对话后对板说了一次 `Go forward ten meters.`。真实麦克风链路启动并产生 ASR 输入，但目标语句没有被正确识别。会话开始后的首个完整结果为 `go for tim you`，其后日志又出现 `go beloreen mador`、`go bo ten minutes` 等文本。
- 固件在一次用户触发后连续产生多段收音与识别，且自身播报期间也有收音片段。日志出现 `peak_r=18426` 的输入及播报回合，提示扬声器串扰/回声可能污染输入；本次没有原始录音 WAV，不能进一步确认声学来源。
- 实际 ASR 模型推理约 0.78–1.00 s，端到端 ASR 约 0.83–1.16 s。真实收音验收不通过，不能宣称旧模型提升了实际对话识别。

## 下一步状态

测试完成后恢复旧板原始组合，避免把候选自测固件作为演示镜像。回滚文件与地址见 `ROLLBACK.md`。在恢复完成并重新核对旧模型 SHA 与 `READY` 前，板端状态仍是本候选。
