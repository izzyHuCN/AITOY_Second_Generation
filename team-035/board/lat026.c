/* lat026 — 计时适配层实现。见 lat026.h。无堆分配、无文件 I/O（CSV 写入调用方缓冲）。 */
#include "lat026.h"

#include <stdio.h>
#include <string.h>

#if defined(ESP_PLATFORM)
#include "esp_timer.h"
#include "esp_heap_caps.h"
#elif defined(_WIN32)
#include <windows.h>
#else
#include <time.h>
#endif

int64_t lat026_now_us(void)
{
#if defined(ESP_PLATFORM)
    return (int64_t)esp_timer_get_time();
#elif defined(_WIN32)
    LARGE_INTEGER f, c;
    QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&c);
    return (int64_t)((double)c.QuadPart * 1000000.0 / (double)f.QuadPart);
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000000LL + (int64_t)(ts.tv_nsec / 1000);
#endif
}

uint32_t lat026_min_free_internal(void)
{
#if defined(ESP_PLATFORM)
    return (uint32_t)heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL);
#else
    return 0;
#endif
}

static void copy_str(char *dst, size_t cap, const char *src)
{
    if (cap == 0) {
        return;
    }
    if (!src) {
        dst[0] = '\0';
        return;
    }
    size_t i = 0;
    for (; i + 1 < cap && src[i]; i++) {
        dst[i] = src[i];
    }
    dst[i] = '\0';
}

void lat026_init(lat026_record_t *r, const char *platform, const char *model,
                 const char *run, const char *turn, const char *route,
                 const char *start_mode, const char *status)
{
    if (!r) {
        return;
    }
    memset(r, 0, sizeof(*r));
    for (int i = 0; i < LAT026_EV_COUNT; i++) {
        r->t_us[i] = -1;
    }
    r->mem_watermark_us = -1;
    copy_str(r->platform, sizeof(r->platform), platform);
    copy_str(r->model, sizeof(r->model), model);
    copy_str(r->run, sizeof(r->run), run);
    copy_str(r->turn, sizeof(r->turn), turn);
    copy_str(r->route, sizeof(r->route), route);
    copy_str(r->start_mode, sizeof(r->start_mode), start_mode);
    copy_str(r->status, sizeof(r->status), status);
}

int lat026_mark_at(lat026_record_t *r, lat026_event_t ev, int64_t t_us)
{
    if (!r || (int)ev < 0 || ev >= LAT026_EV_COUNT) {
        return -1;
    }
    if (r->t_us[ev] >= 0) {
        return 1;
    }
    r->t_us[ev] = t_us;
    return 0;
}

int lat026_mark(lat026_record_t *r, lat026_event_t ev)
{
    return lat026_mark_at(r, ev, lat026_now_us());
}

void lat026_set_status(lat026_record_t *r, const char *status)
{
    if (!r) {
        return;
    }
    copy_str(r->status, sizeof(r->status), status);
    if (status && strcmp(status, "timeout") == 0) {
        r->flags |= LAT026_FLAG_TIMEOUT;
    }
}

void lat026_set_route(lat026_record_t *r, const char *route)
{
    if (!r) {
        return;
    }
    copy_str(r->route, sizeof(r->route), route);
}

void lat026_set_mem_watermark(lat026_record_t *r, uint32_t bytes, int64_t t_us)
{
    if (!r) {
        return;
    }
    r->mem_watermark_bytes = bytes;
    r->mem_watermark_us = t_us;
}

void lat026_set_flag(lat026_record_t *r, uint32_t flag, int on)
{
    if (!r) {
        return;
    }
    if (on) {
        r->flags |= flag;
    } else {
        r->flags &= ~flag;
    }
}

int64_t lat026_t(const lat026_record_t *r, lat026_event_t ev)
{
    if (!r || (int)ev < 0 || ev >= LAT026_EV_COUNT) {
        return -1;
    }
    return r->t_us[ev];
}

int64_t lat026_asr_done_us(const lat026_record_t *r)
{
    int64_t a = lat026_t(r, LAT026_EV_ASR_ACOUSTIC_DONE);
    int64_t c = lat026_t(r, LAT026_EV_CTC_DONE);
    if (a < 0) {
        return c;
    }
    if (c < 0) {
        return a;
    }
    return a > c ? a : c;
}

int64_t lat026_meaningful_audio_us(const lat026_record_t *r)
{
    /* 代理值：I2S TX 首个非静音样本送出时刻。扬声器真正可听 >= 该值。
     * 是否真的可听只能靠外部确认（LAT026_FLAG_AUDIBLE_VERIFIED）。 */
    return lat026_t(r, LAT026_EV_I2S_TX_FIRST_NON_SILENT);
}

int lat026_validate(const lat026_record_t *r, char *err, size_t errlen)
{
    if (!r) {
        if (err && errlen) {
            snprintf(err, errlen, "null record");
        }
        return -1;
    }
    if (r->status[0] == '\0') {
        if (err && errlen) {
            snprintf(err, errlen, "missing status");
        }
        return -1;
    }
    if (strcmp(r->status, "ok") != 0) {
        if ((r->flags & LAT026_FLAG_TIMEOUT) && strcmp(r->status, "timeout") != 0) {
            /* 只提示；非 ok 行 latency.py 不做时序校验 */
        }
        return 0;
    }
    if (r->start_mode[0] == '\0' || r->route[0] == '\0') {
        if (err && errlen) {
            snprintf(err, errlen, "missing route or start_mode");
        }
        return -1;
    }
    int64_t start = lat026_t(r, LAT026_EV_SPEECH_START);
    int64_t end   = lat026_t(r, LAT026_EV_SPEECH_END);
    int64_t vad   = lat026_t(r, LAT026_EV_ENDPOINT);
    int64_t asr   = lat026_asr_done_us(r);
    int64_t match = lat026_t(r, LAT026_EV_MATCH_DONE);
    int64_t audio = lat026_meaningful_audio_us(r);
    if (start < 0 || end < 0 || vad < 0 || asr < 0 || match < 0 || audio < 0) {
        if (err && errlen) {
            snprintf(err, errlen, "missing core timing field");
        }
        return -1;
    }
    if (!(end > start) || !(vad >= end) || !(asr >= start) || !(match >= (vad > asr ? vad : asr)) || !(audio >= match)) {
        if (err && errlen) {
            snprintf(err, errlen, "timing order violated");
        }
        return -1;
    }
    return 0;
}

static int fmt_ms(char *out, size_t n, int64_t t_us)
{
    if (t_us < 0) {
        if (n) {
            out[0] = '\0';
        }
        return 0;
    }
    int64_t ms = t_us / 1000;
    int frac = (int)(t_us % 1000);
    if (frac < 0) {
        frac = -frac;
    }
    return snprintf(out, n, "%lld.%03d", (long long)ms, frac);
}

#define LAT026_COLUMNS "platform,model,run,turn,route,start_mode,status," \
    "speech_start,speech_end,endpoint,asr_done,match_done,meaningful_audio," \
    "audio_last_frame,feat_end,acoustic_done,ctc_done,route_done," \
    "tts_first_pcm_queued,record_first_pcm_queued," \
    "i2s_tx_first_non_silent,i2s_rx_first_non_silent," \
    "mem_watermark_bytes,timeout_flag,audible_verified\n"

size_t lat026_csv_header(char *buf, size_t n)
{
    if (!buf || n == 0) {
        return 0;
    }
    int k = snprintf(buf, n, "%s", LAT026_COLUMNS);
    if (k < 0) {
        return 0;
    }
    return (size_t)k < n ? (size_t)k : n - 1;
}

size_t lat026_csv_row(const lat026_record_t *r, char *buf, size_t n)
{
    if (!r || !buf || n == 0) {
        return 0;
    }
    char ms[LAT026_EV_COUNT][24];
    fmt_ms(ms[LAT026_EV_SPEECH_START], sizeof(ms[0]), lat026_t(r, LAT026_EV_SPEECH_START));
    fmt_ms(ms[LAT026_EV_SPEECH_END], sizeof(ms[0]), lat026_t(r, LAT026_EV_SPEECH_END));
    fmt_ms(ms[LAT026_EV_ENDPOINT], sizeof(ms[0]), lat026_t(r, LAT026_EV_ENDPOINT));
    fmt_ms(ms[LAT026_EV_ASR_ACOUSTIC_DONE], sizeof(ms[0]), lat026_asr_done_us(r));
    fmt_ms(ms[LAT026_EV_MATCH_DONE], sizeof(ms[0]), lat026_t(r, LAT026_EV_MATCH_DONE));
    fmt_ms(ms[LAT026_EV_I2S_TX_FIRST_NON_SILENT], sizeof(ms[0]), lat026_meaningful_audio_us(r));

    char ext[LAT026_EV_COUNT][24];
    fmt_ms(ext[0], sizeof(ext[0]), lat026_t(r, LAT026_EV_AUDIO_LAST_FRAME));
    fmt_ms(ext[1], sizeof(ext[0]), lat026_t(r, LAT026_EV_FEATURE_END));
    fmt_ms(ext[2], sizeof(ext[0]), lat026_t(r, LAT026_EV_ASR_ACOUSTIC_DONE));
    fmt_ms(ext[3], sizeof(ext[0]), lat026_t(r, LAT026_EV_CTC_DONE));
    fmt_ms(ext[4], sizeof(ext[0]), lat026_t(r, LAT026_EV_ROUTE_DONE));
    fmt_ms(ext[5], sizeof(ext[0]), lat026_t(r, LAT026_EV_TTS_FIRST_PCM_QUEUED));
    fmt_ms(ext[6], sizeof(ext[0]), lat026_t(r, LAT026_EV_RECORD_FIRST_PCM_QUEUED));
    fmt_ms(ext[7], sizeof(ext[0]), lat026_t(r, LAT026_EV_I2S_TX_FIRST_NON_SILENT));
    fmt_ms(ext[8], sizeof(ext[0]), lat026_t(r, LAT026_EV_I2S_RX_FIRST_NON_SILENT));

    int k = snprintf(
        buf, n,
        "%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%lu,%d,%d\n",
        r->platform, r->model, r->run, r->turn, r->route, r->start_mode, r->status,
        ms[LAT026_EV_SPEECH_START], ms[LAT026_EV_SPEECH_END], ms[LAT026_EV_ENDPOINT],
        ms[LAT026_EV_ASR_ACOUSTIC_DONE], ms[LAT026_EV_MATCH_DONE],
        ms[LAT026_EV_I2S_TX_FIRST_NON_SILENT],
        ext[0], ext[1], ext[2], ext[3], ext[4], ext[5], ext[6], ext[7], ext[8],
        (unsigned long)r->mem_watermark_bytes,
        (r->flags & LAT026_FLAG_TIMEOUT) ? 1 : 0,
        (r->flags & LAT026_FLAG_AUDIBLE_VERIFIED) ? 1 : 0);
    if (k < 0) {
        return 0;
    }
    return (size_t)k < n ? (size_t)k : n - 1;
}
