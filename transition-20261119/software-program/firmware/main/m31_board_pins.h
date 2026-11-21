/* 二代 3.1 板引脚定义 —— 唯一真相，来自 epru 网络表逐网络核对（2026-11-19）。
 * 改这里之前先读 M31_BOARD_SOFTWARE_CONTRACT.md 第 2 节。 */
#pragma once

/* 按键：低有效，硬件 10k 上拉 */
#define M31_KEY1_GPIO        4
#define M31_KEY2_GPIO        5

/* I2S / ES8311 */
#define M31_I2S_MCLK_GPIO    2
#define M31_I2S_BCLK_GPIO    6
#define M31_I2S_WS_GPIO      7
#define M31_I2S_DOUT_GPIO    8    /* -> ES8311 DSDIN */
#define M31_I2S_DIN_GPIO     39   /* <- ES8311 ASDOUT */
#define M31_I2C_SDA_GPIO     40
#define M31_I2C_SCL_GPIO     41
#define M31_ES8311_I2C_ADDR  0x18 /* 待实测确认 */

/* 功放静音：高 = 静音（Q2 把 FM8002A SHDN 拉到 0V）。
 * 上电默认功放是"开"的，所以第一条命令必须把它置高。 */
#define M31_PA_EN_GPIO       17
#define M31_PA_MUTE_LEVEL    1
#define M31_PA_UNMUTE_LEVEL  0

/* TF 卡：4-bit SDIO（走 GPIO matrix，非 IOMUX 默认脚） */
#define M31_SD_CLK_GPIO      12
#define M31_SD_CMD_GPIO      11
#define M31_SD_D0_GPIO       13
#define M31_SD_D1_GPIO       14
#define M31_SD_D2_GPIO       21
#define M31_SD_D3_GPIO       10
#define M31_TF_CD_GPIO       9    /* 插卡 = 低 */

/* 指示与灯板 */
#define M31_LAMP_DATA_GPIO   47   /* 灯板 DATA，经 330R；5V 供电经 1N4007 */
#define M31_STATUS_LED_GPIO  48   /* 板载 LED1，高 = 亮，约 1.3mA */

/* 采样 */
#define M31_BAT_SENSE_GPIO   1    /* VBAT/2，R38/R39 各 100k */
#define M31_USB_DET_GPIO     38   /* VBUS*0.6，R50 100k / R34 150k */

/* 串口（唯一烧录/日志通道；USB D+/D- 未接） */
#define M31_UART_TX_GPIO     43
#define M31_UART_RX_GPIO     44
