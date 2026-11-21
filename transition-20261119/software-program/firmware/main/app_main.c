/* 二代 3.1 板 B1 自检骨架。
 *
 * 状态：未编译（本机未安装 ESP-IDF）。已实现 B1-1 / B1-2 / B1-9 的骨架，
 * 其余项留 TODO，按 M31_BOARD_SOFTWARE_CONTRACT.md 第 13 节逐项补齐。
 * 每项自检必须打印一行 "B1-x PASS|FAIL <数值>"，便于串口抓取。 */
#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "m31_board_pins.h"

static const char *TAG = "m31";
static adc_oneshot_unit_handle_t s_adc;
static adc_cali_handle_t s_cali;

static void pa_init_muted(void)
{
    /* 上电时 R42 上拉使功放处于开启态：先静音，避免 codec 上电噪声直接出声 */
    gpio_config_t io = {
        .pin_bit_mask = 1ULL << M31_PA_EN_GPIO,
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&io));
    ESP_ERROR_CHECK(gpio_set_level(M31_PA_EN_GPIO, M31_PA_MUTE_LEVEL));
}

static void status_led_init(void)
{
    gpio_config_t io = {
        .pin_bit_mask = 1ULL << M31_STATUS_LED_GPIO,
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&io));
    ESP_ERROR_CHECK(gpio_set_level(M31_STATUS_LED_GPIO, 0));
}

static void adc_init(void)
{
    adc_oneshot_unit_init_cfg_t unit = { .unit_id = ADC_UNIT_1 };
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&unit, &s_adc));

    adc_oneshot_chan_cfg_t ch = {
        .atten = ADC_ATTEN_DB_12,
        .bitwidth = ADC_BITWIDTH_12,
    };
    ESP_ERROR_CHECK(adc_oneshot_config_channel(s_adc, ADC_CHANNEL_0, &ch)); /* IO1  BAT_SENSE */
    ESP_ERROR_CHECK(adc_oneshot_config_channel(s_adc, ADC_CHANNEL_2, &ch)); /* IO38 USB_DET */

#if ADC_CALI_SCHEME_CURVE_FITTING_SUPPORTED
    adc_cali_curve_fitting_config_t cali = {
        .unit_id = ADC_UNIT_1,
        .atten = ADC_ATTEN_DB_12,
        .bitwidth = ADC_BITWIDTH_12,
    };
    if (adc_cali_create_scheme_curve_fitting(&cali, &s_cali) != ESP_OK) {
        s_cali = NULL;
    }
#endif
}

/* 8 次中值采样，返回 mV（校准不可用时退化为线性换算） */
static int adc_read_mv(adc_channel_t ch)
{
    int v[8];
    for (int i = 0; i < 8; i++) {
        ESP_ERROR_CHECK(adc_oneshot_read(s_adc, ch, &v[i]));
        vTaskDelay(pdMS_TO_TICKS(2));
    }
    for (int i = 0; i < 8; i++)
        for (int j = i + 1; j < 8; j++)
            if (v[j] < v[i]) { int t = v[i]; v[i] = v[j]; v[j] = t; }

    if (s_cali) {
        int mv = 0;
        if (adc_cali_raw_to_voltage(s_cali, v[4], &mv) == ESP_OK) return mv;
    }
    return v[4] * 3100 / 4095;
}

static void b1_report(void)
{
    int bat_mv = adc_read_mv(ADC_CHANNEL_0) * 2;            /* VBAT/2 */
    int usb_mv = adc_read_mv(ADC_CHANNEL_2) * 1000 / 600;   /* VBUS*0.6 */

    ESP_LOGI(TAG, "B1-2 INFO  VBAT=%d mV  VBUS=%d mV  vbus_present=%s",
             bat_mv, usb_mv, usb_mv > 3670 ? "yes" : "no");
    ESP_LOGI(TAG, "B1-2 %s", (bat_mv > 3000 && bat_mv < 4400) ? "PASS" : "FAIL");
}

void app_main(void)
{
    pa_init_muted();          /* 第一条：先关功放 */
    status_led_init();
    adc_init();

    ESP_LOGI(TAG, "m31 b1 self-test stub, build=%s %s", __DATE__, __TIME__);
    ESP_LOGI(TAG, "B1-1 PASS  uart 115200, reset_reason=%d", (int)esp_reset_reason());

    /* TODO B1-3 I2C 扫描 ES8311（0x18）
     * TODO B1-4 I2S + ES8311 放音：静音态配 codec -> 拉低 PA_EN -> 播 1kHz -> 拉高 PA_EN
     * TODO B1-5 麦克风回采 RMS
     * TODO B1-6 TF 4-bit 挂载 + 顺序读速度 + CD 中断
     * TODO B1-7 按键 30ms 消抖 + 600ms 长按
     * TODO B1-8 灯板 RMT 单像素测试
     * TODO B1-10 待机电流记录（需硬件配合，串口只打印标记） */

    gpio_set_level(M31_STATUS_LED_GPIO, 1);
    vTaskDelay(pdMS_TO_TICKS(300));
    gpio_set_level(M31_STATUS_LED_GPIO, 0);

    b1_report();

    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(1000));
        b1_report();
    }
}
