extern bool abort041();
#include "audio_io034.h"
#include "reg63.h"
#include "tone034.h"
#include <cstring>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_err.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "driver/i2s_std.h"
#include "esp_codec_dev.h"
#include "esp_codec_dev_defaults.h"

#include "esp_attr.h"
namespace audio034 {
static DRAM_ATTR unsigned overrun=0;
static bool IRAM_ATTR overflow47(i2s_chan_handle_t, i2s_event_data_t*, void*){
    __atomic_store_n(&overrun,__atomic_load_n(&overrun,__ATOMIC_RELAXED)+1u,__ATOMIC_RELAXED);
    return false;
}
unsigned overflow_count(){return __atomic_load_n(&overrun,__ATOMIC_RELAXED);}

namespace {
bool rx_running=false;
i2s_chan_handle_t s_tx = nullptr, s_rx = nullptr;
esp_codec_dev_handle_t s_dev = nullptr;
const audio_codec_ctrl_if_t* s_ctrl = nullptr;
i2c_master_bus_handle_t s_bus = nullptr;
}
void pa_set(int level) {
    gpio_set_level((gpio_num_t)PIN_PA_EN, level ? 1 : 0);
}
int codec_init(int* reg16_read, int* reg14_read) {
    gpio_config_t pa = {};
    pa.pin_bit_mask = 1ULL << PIN_PA_EN;
    pa.mode = GPIO_MODE_OUTPUT;
    pa.pull_up_en = GPIO_PULLUP_DISABLE;
    pa.pull_down_en = GPIO_PULLDOWN_DISABLE;
    pa.intr_type = GPIO_INTR_DISABLE;
    if (gpio_config(&pa) != ESP_OK) return -1;
    pa_set(0);
    i2c_master_bus_config_t bc = {};
    bc.i2c_port = I2C_NUM_0;
    bc.sda_io_num = (gpio_num_t)PIN_I2C_SDA;
    bc.scl_io_num = (gpio_num_t)PIN_I2C_SCL;
    bc.clk_source = I2C_CLK_SRC_DEFAULT;
    bc.glitch_ignore_cnt = 7;
    bc.flags.enable_internal_pullup = true;
    if (i2c_new_master_bus(&bc, &s_bus) != ESP_OK) return -2;
    if (i2c_master_probe(s_bus, 0x18, 100) != ESP_OK) return -3;
    i2s_chan_config_t cc = {};
    cc.id = I2S_NUM_0;
    cc.role = I2S_ROLE_MASTER;
    cc.dma_desc_num = 10;
    cc.dma_frame_num = CHUNK_FRAMES;
    cc.auto_clear_after_cb = true;
    if (i2s_new_channel(&cc, &s_tx, &s_rx) != ESP_OK) return -4;
    i2s_std_config_t std_cfg = {};
    std_cfg.clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(SAMPLE_RATE);
    std_cfg.slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO);
    std_cfg.gpio_cfg.mclk = (gpio_num_t)PIN_I2S_MCLK;
    std_cfg.gpio_cfg.bclk = (gpio_num_t)PIN_I2S_BCLK;
    std_cfg.gpio_cfg.ws = (gpio_num_t)PIN_I2S_WS;
    std_cfg.gpio_cfg.dout = (gpio_num_t)PIN_I2S_DOUT;
    std_cfg.gpio_cfg.din = (gpio_num_t)PIN_I2S_DIN;
    if (i2s_channel_init_std_mode(s_tx, &std_cfg) != ESP_OK) return -5;
    if (i2s_channel_init_std_mode(s_rx, &std_cfg) != ESP_OK) return -6;
    /* S3 full-duplex requirement: enable RX first, then TX */
    i2s_event_callbacks_t cb{};
    cb.on_recv_q_ovf=overflow47;
    if(i2s_channel_register_event_callback(s_rx,&cb,nullptr)!=ESP_OK)return -27;
    if (i2s_channel_enable(s_rx) != ESP_OK) return -7;
    rx_running=true;
    if (i2s_channel_enable(s_tx) != ESP_OK) return -8;
    audio_codec_i2c_cfg_t ctrl_cfg = {};
    ctrl_cfg.port = I2C_NUM_0;
    ctrl_cfg.addr = 0x18 << 1;
    ctrl_cfg.bus_handle = s_bus;
    audio_codec_i2s_cfg_t data_cfg = {};
    data_cfg.port = I2S_NUM_0;
    data_cfg.tx_handle = s_tx;
    data_cfg.rx_handle = s_rx;
    s_ctrl = audio_codec_new_i2c_ctrl(&ctrl_cfg);
    const audio_codec_data_if_t* data = audio_codec_new_i2s_data(&data_cfg);
    const audio_codec_gpio_if_t* gpio_if = audio_codec_new_gpio();
    if (!s_ctrl || !data || !gpio_if) return -9;
    es8311_codec_cfg_t ec = {};
    ec.ctrl_if = s_ctrl;
    ec.gpio_if = gpio_if;
    ec.codec_mode = ESP_CODEC_DEV_WORK_MODE_BOTH;
    ec.use_mclk = true;
    ec.pa_pin = PIN_PA_EN;
    ec.pa_reverted = false;
    ec.mclk_div = 256;
    const audio_codec_if_t* codec = es8311_codec_new(&ec);
    if (!codec) return -10;
    esp_codec_dev_cfg_t dc = {};
    dc.dev_type = ESP_CODEC_DEV_TYPE_IN_OUT;
    dc.codec_if = codec;
    dc.data_if = data;
    s_dev = esp_codec_dev_new(&dc);
    if (!s_dev) return -11;
    esp_codec_dev_sample_info_t si = {};
    si.bits_per_sample = 16;
    si.channel = 2;
    si.channel_mask = 3;
    si.sample_rate = SAMPLE_RATE;
    if (esp_codec_dev_open(s_dev, &si) != ESP_CODEC_DEV_OK) return -12;
    if (esp_codec_dev_set_out_vol(s_dev, 100) != ESP_CODEC_DEV_OK) return -13;
    /* keep bring-up recommended ADC scaling 0x05 (reg0x14 bit6 DMIC select must stay 0) */
    static_assert(ESP_CODEC_DEV_OK==0);
    pa_set(0);
    return set_adc63(s_ctrl,reg16_read,reg14_read);
}
int rx_on(){
    if(!s_rx||rx_running||i2s_channel_enable(s_rx)!=ESP_OK)return -1;
    rx_running=true;return 0;
}
int rx_off(){
    if(!rx_running)return 0;
    if(!s_rx||i2s_channel_disable(s_rx)!=ESP_OK)return -1;
    rx_running=false;return 0;
}
int read_stereo(int16_t* out, int frames, int timeout_ms) {
    if (!rx_running || !s_rx || !out || frames != CHUNK_FRAMES) return -1;
    size_t total=0, need=size_t(frames)*CHANNELS*2;
    int64_t until=esp_timer_get_time()+1000LL*timeout_ms;
    while(total<need){
        size_t got=0;
        auto left=until-esp_timer_get_time();
        if(left<=0)return -2;
        esp_err_t e=i2s_channel_read(s_rx,reinterpret_cast<uint8_t*>(out)+total,need-total,&got,(left+999)/1000);
        if(e!=ESP_OK&&e!=ESP_ERR_TIMEOUT)return -3;
        if(got>need-total||got%4)return -4;
        if(!got)return -2;
        total+=got;
    }
    return frames;
}
int cue_beep(int ms) {
    if (!s_tx || ms <= 0) return -1;
    int16_t chunk[CHUNK_FRAMES * CHANNELS];
    int total = ms * 24; /* 24 frames per ms at 24 kHz */
    pa_set(1);
    vTaskDelay(pdMS_TO_TICKS(20));
    int pos = 0;
    while (pos < total) {
        if(abort041()){pa_set(0);return -3;}
        int n = total - pos; if (n > CHUNK_FRAMES) n = CHUNK_FRAMES;
        tone034::cue_fill(chunk, pos, n);
        size_t wrote = 0;
        if (i2s_channel_write(s_tx, chunk, (size_t)n * CHANNELS * sizeof(int16_t), &wrote, 80) != ESP_OK || wrote != (size_t)n * CHANNELS * sizeof(int16_t)) { pa_set(0); return -2; }
        pos += n;
    }
    memset(chunk, 0, sizeof(chunk));
    for (int i = 0; i < 5; ++i) {
        size_t wrote = 0;
        if(abort041()){pa_set(0);return -3;}
        if(i2s_channel_write(s_tx, chunk, sizeof(chunk), &wrote, 100)!=ESP_OK || wrote!=sizeof(chunk)){pa_set(0);return -2;}
    }
    pa_set(0);
    return 0;
}
int play_fixed_tone(TonePlayStats* out) {
    if (!s_tx) return -1;
    if (out) memset(out, 0, sizeof(*out));
    int16_t chunk[CHUNK_FRAMES * CHANNELS];
    int frames_written = 0, chunks = 0, peak = 0, clipped = 0;
    uint64_t fnv = 0xCBF29CE484222325ULL;
    int64_t t0 = 0;
    pa_set(0);
    vTaskDelay(pdMS_TO_TICKS(20));
    pa_set(1);
    vTaskDelay(pdMS_TO_TICKS(50));
    t0 = esp_timer_get_time();
    int pos = 0;
    while (pos < tone034::kFrames) {
        int n = tone034::fixed_tone_fill(chunk, pos, CHUNK_FRAMES);
        if (n <= 0) break;
        int bytes = n * CHANNELS * (int)sizeof(int16_t);
        fnv = tone034::fnv1a(chunk, (size_t)bytes);
        /* carry hash across chunks (combine manually rather than restart) */
        pos += n;
        frames_written += n;
        chunks++;
        size_t wrote = 0;
        if (i2s_channel_write(s_tx, chunk, (size_t)bytes, &wrote, 80) != ESP_OK || wrote!=(size_t)bytes) { pa_set(0); return -2; }
    }
    /* recompute whole hash deterministically in a second pass from generator for stats */
    uint64_t h2 = 0xCBF29CE484222325ULL;
    {
        int p = 0;
        while (p < tone034::kFrames) {
            int n = tone034::fixed_tone_fill(chunk, p, CHUNK_FRAMES);
            if (n <= 0) break;
            h2 = tone034::fnv1a(chunk, (size_t)n * CHANNELS * sizeof(int16_t));
            p += n;
        }
    }
    (void)fnv; (void)h2;
    /* flush silence then PA off */
    memset(chunk, 0, sizeof(chunk));
    for (int i = 0; i < 20; ++i) {
        size_t wrote = 0;
        if(i2s_channel_write(s_tx,chunk,sizeof(chunk),&wrote,100)!=ESP_OK||wrote!=sizeof(chunk)){pa_set(0);return -2;}
    }
    pa_set(0);
    int64_t total_us = esp_timer_get_time() - t0;
    /* full tone summary: regenerate into a temporary PSRAM buffer for exact hash/peak/clip */
    int16_t* all = (int16_t*)heap_caps_malloc((size_t)tone034::kSamples * sizeof(int16_t), MALLOC_CAP_SPIRAM);
    if (all) {
        tone034::fixed_tone_fill(all, 0, tone034::kFrames);
        auto sm = tone034::summarize(all, tone034::kFrames);
        peak = sm.peak; clipped = sm.clipped;
        if (out) out->fnv = sm.fnv;
        heap_caps_free(all);
    }
    if (out) {
        out->frames_written = frames_written;
        out->chunks = chunks;
        out->total_us = total_us;
        out->peak = peak;
        out->clipped = clipped;
    }
    return 0;
}

int play_pcm24_mono(const int16_t* mono, int frames, PcmPlayStats* out) {
    if (!s_tx || !mono || frames <= 0) return -1;
    if (out) memset(out, 0, sizeof(*out));
    int16_t chunk[CHUNK_FRAMES * CHANNELS];
    int frames_written = 0, chunks = 0, peak = 0, clipped = 0;
    int first_frame = -1;
    int64_t first_us = 0;
    uint64_t fnv = 0xCBF29CE484222325ULL;
    const uint8_t* bytes = (const uint8_t*)mono;
    for (int i = 0; i < frames * 2; ++i) { fnv ^= bytes[i]; fnv *= 0x100000001B3ULL; }
    for (int i = 0; i < frames; ++i) {
        int v = mono[i];
        int a = v < 0 ? -v : v;
        if (a > peak) peak = a;
        if (a >= 32760) clipped++;
    }
    pa_set(0);
    vTaskDelay(pdMS_TO_TICKS(20));
    pa_set(1);
    vTaskDelay(pdMS_TO_TICKS(50));
    int64_t t0 = esp_timer_get_time();
    int pos = 0;
    while (pos < frames) {
        if(abort041()){pa_set(0);return -3;}
        int n = frames - pos; if (n > CHUNK_FRAMES) n = CHUNK_FRAMES;
        for (int i = 0; i < n; ++i) {
            int16_t v = mono[pos + i];
            chunk[2 * i] = v; chunk[2 * i + 1] = v;
            if (first_frame < 0) {
                int a = v < 0 ? -v : v;
                if (a >= 128) {
                    first_frame = pos + i;
                    first_us = esp_timer_get_time();
                }
            }
        }
        int64_t tw = esp_timer_get_time();
        size_t wrote = 0;
        if (i2s_channel_write(s_tx, chunk, (size_t)n * CHANNELS * sizeof(int16_t), &wrote, 100) != ESP_OK || wrote!=(size_t)n*4) { pa_set(0); return -2; }
        (void)tw;
        pos += n;
        frames_written += n;
        chunks++;
        if ((chunks & 31) == 0) vTaskDelay(1);
    }
    memset(chunk, 0, sizeof(chunk));
    for (int i = 0; i < 5; ++i) {
        size_t wrote = 0;
        if(i2s_channel_write(s_tx,chunk,sizeof(chunk),&wrote,100)!=ESP_OK||wrote!=sizeof(chunk)){pa_set(0);return -2;}
    }
    pa_set(0);
    int64_t total_us = esp_timer_get_time() - t0;
    if (out) {
        out->frames_written = frames_written;
        out->chunks = chunks;
        out->peak = peak;
        out->clipped = clipped;
        out->first_nonzero_frame = first_frame;
        out->first_nonzero_us = first_us;
        out->leading_silence_ms = first_frame >= 0 ? (double)first_frame * 1000.0 / 24000.0 : -1.0;
        out->total_us = total_us;
        out->fnv = fnv;
    }
    return 0;
}
}

namespace audio034 {
int send86(const int16_t *src,int n){
 if(n<=0||n>240||rx_running||!s_tx)return -1;
 int16_t pair[480]={};
 if(src)for(int i=0;i<n;i++)pair[2*i]=pair[2*i+1]=src[i];
 size_t done=0;
 return i2s_channel_write(s_tx,pair,n*4,&done,120)==ESP_OK&&done==size_t(n)*4?0:-1;
}
}
