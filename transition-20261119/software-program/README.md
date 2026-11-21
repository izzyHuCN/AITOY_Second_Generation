# software-program（工作区）

日期：2026-11-19
用途：承接 SOFTWARE_MASTER_PLAN.md 的 S1-4（3.1 契约 + 固件骨架）。

## 内容

| 文件 | 说明 |
|---|---|
| M31_BOARD_SOFTWARE_CONTRACT.md | MCU 侧唯一真相：引脚、上电顺序、电源状态机、音频/存储/按键/灯板、ADC 换算、资源预算、B1 自检清单、未决项 |
| firmware/main/m31_board_pins.h | 引脚定义（与契约 §2 一一对应） |
| firmware/main/app_main.c | B1 自检骨架：已实现 B1-1/2/9，其余 TODO 标注 |
| firmware/partitions.csv | 16MB 分区草案（ASR 9.8MB + TTS 0.34MB + G2P 3.4MB） |
| firmware/sdkconfig.defaults | 16MB QIO / Octal PSRAM 80MHz / 240MHz / FATFS LFN |

## 状态与限制（必须如实对待）

- 未编译：本机只有 Espressif ComponentManager，没有 ESP-IDF 框架（AppData\\Local\\Espressif 下无 frameworks/esp-idf）。骨架是"可评审的源码"，不是"已验证的固件"。
- 未上板：没有任何串口/烧录/上电记录。
- 分区大小、PSRAM 配置、SDIO 频率、ES8311 分频全部是草案值，等 B1 实测修正。

## 下一步（B1 落地顺序）

1. 安装 ESP-IDF（v5.x），idf.py set-target esp32s3。
2. 编译骨架，确认 banner 与 ADC 读数（B1-1/B1-2）。
3. I2C 扫描确认 ES8311（B1-3），同时验证未决项 4。
4. 放音/录音（B1-4/B1-5）—— 验证共 MCLK 分频（未决项 1，最高风险）。
5. TF 4-bit（B1-6）—— 验证 GPIO matrix 下的实际频率。
6. 按键/灯板/电源（B1-7..B1-10）。

## 写权限

本目录属 2026-11-19 新批次，主会话可写；english/ 仍按 AGENTS.md 归 03 会话，未获用户确认前不改。
