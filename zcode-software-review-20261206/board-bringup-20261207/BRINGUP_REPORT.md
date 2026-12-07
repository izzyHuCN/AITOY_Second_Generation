# 新板 bring-up 报告（2026-12-07）

## 板子

- MAC：`a4:cb:8f:ee:25:d8`
- ESP32-S3 QFN56 rev v0.2，8MB PSRAM，16MB Flash，quad，3.3V
- 端口：COM11（CH340）

## 已通过

从 10 分钟 UART 捕获的 boot log：

- PSRAM 8MB 初始化、SPI SRAM memory test OK
- Flash 16MB / DIO / 80MHz
- 分区表：nvs / phy / factory 3M @0x10000 / asr_model 10M @0x310000
- `SD_MOUNT ok name=asdfg size=4026531840`（新 4GB 卡）
- `MEDIA entries=1650`
- `PACK christmas scenarios=8 games=4 qa=20 dialogue_groups=12`
- `PACK halloween scenarios=8 games=4 qa=20 dialogue_groups=11`
- `QA_INDEX entries=63`（014 + 3 轮 overlay）
- TTS 音色：`VOICE heartnano front=75504 dsp=295688`
- `LIGHT_READY gpio=47 leds=8 max=10%`
- `KWS_B3_INIT pieces=200 seqs=1660 cmd_phrases=29`
- `ASR_MODEL SHA256=99557ef7... bytes=9776448 partition_bytes=10485760 input_exp=-4 out_valid=257 out_channels=272`

## 阻塞

- `i2c.master: I2C transaction timeout detected`
- `es8311` 打开失败 → `AUDIO_INIT_FAIL`；`app_main` 返回，麦克风/TTS/PA 全部未初始化
- I2C 扫描 app（`m31_full_i2c_scan.bin`，SHA `626e8fc6...`）结果：
  - `I2C_SCAN levels sda=1 scl=1`
  - `I2C_SCAN done found=0`
  - 0x08..0x77 无任何 ACK，包括 ES8311 的 0x18

## 固件引脚/地址

- I2C SDA GPIO40，SCL GPIO41，ES8311 地址 0x18
- I2S MCLK GPIO2 / BCLK 6 / WS 7 / DOUT 8 / DIN 39
- PA_EN GPIO17

## 下一步硬件检查

1. ES8311 VDD（3V3）与 DVDD/1V8 对 GND 电压；GND 通断。
2. SDA/SCL 到 GPIO40/41 的连续性；有无短路/虚焊。
3. SDA/SCL 到 3V3 的外部上拉（2.2k–10k）；扫描时内部弱上拉会让线读高，不能证明外部上拉正常。
4. ES8311 RESET 脚必须为高，不能悬空/被拉低。
5. QFN 方向/引脚 1/连锡；必要时换一颗 ES8311 重新热风回流。

## 修复后的顺序

1. 先跑 I2C 扫描 app，确认出现 `I2C_ACK 0x18`。
2. 烧回产品 APP `m31_full_mixed5500_dialogue_qa_common.bin`（SHA `69fa3d6b...`）@0x10000，模型/分区/卡不动。
3. boot log 应看到 `AUDIO_INIT` 成功，再进麦克风/1 米/TTS/PA 测试。
4. 卡继续用 E: 那张（CARD_RECEIPT.json），不要格式化。

## 证据

- `boot_new.log`：完整 boot log（含两次启动）
- `CURRENT_IMAGE.json`：旧镜像/回滚信息（上一块板）
- `CARD_RECEIPT.json` / `CARD_COPY_VERIFY.json`：新卡收据
- `m31_full_i2c_scan.bin`：扫描 app
- `NEW_BOARD.json`：板子/镜像记录
