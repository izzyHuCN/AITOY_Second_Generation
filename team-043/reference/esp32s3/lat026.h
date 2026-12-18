/*
 * lat026 — 真实硬件计时适配层（026 ZCode-D）
 *
 * 目标：把板端各环节的打点导出成 025_总控验收/latency.py 可直接吃的 CSV，
 * 所有时间戳来自同一个单调时钟（目标端 esp_timer_get_time()，主机端 CLOCK_MONOTONIC），
 * 单位统一为毫秒（3 位小数）写盘，内部保存微秒。
 *
 * 只在独立目录编译；不读串口、不烧录、不接板。
 */
#ifndef LAT026_H
#define LAT026_H

#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/* 事件点。顺序无关，全部相对同一单调时基（µs）。 */
typedef enum {
    LAT026_EV_SPEECH_START = 0,        /* 用户语音起点（VAD/端点判定给出） */
    LAT026_EV_SPEECH_END,              /* 用户语音终点（末帧判定） */
    LAT026_EV_ENDPOINT,                /* 判停作出：可以认为说完了 */
    LAT026_EV_AUDIO_LAST_FRAME,        /* 带语音的最后一帧 PCM 被采入 */
    LAT026_EV_FEATURE_END,             /* 前端（裁剪/logMel）完成 */
    LAT026_EV_ASR_ACOUSTIC_DONE,       /* 声学模型前向完成 */
    LAT026_EV_CTC_DONE,                /* CTC 解码完成（文本可用） */
    LAT026_EV_ROUTE_DONE,              /* 路由/意图/确认决策完成 */
    LAT026_EV_MATCH_DONE,              /* 匹配+决策整体完成（latency.py 的 match_done） */
    LAT026_EV_TTS_FIRST_PCM_QUEUED,    /* TTS 首包 PCM 写入播放队列（≠ 可听） */
    LAT026_EV_RECORD_FIRST_PCM_QUEUED, /* 录音首包写入队列/开始落地（≠ 采集起点） */
    LAT026_EV_I2S_TX_FIRST_NON_SILENT, /* I2S TX 送出首个非静音样本（可听时间 >= 此值） */
    LAT026_EV_I2S_RX_FIRST_NON_SILENT, /* I2S RX 采到首个非静音样本 */
    LAT026_EV_COUNT
} lat026_event_t;

#define LAT026_FLAG_TIMEOUT           0x01u /* 本轮超时 */
#define LAT026_FLAG_AUDIBLE_VERIFIED  0x02u /* 外部（人/拾音）确认扬声器确实出声 */
#define LAT026_FLAG_COLD_START        0x04u /* 冷启动 */
#define LAT026_FLAG_QUEUE_ONLY        0x08u /* meaningful_audio 只是队列/总线代理，未证可听 */

typedef struct {
    int64_t  t_us[LAT026_EV_COUNT]; /* -1 = 未打点 */
    uint32_t flags;
    uint32_t mem_watermark_bytes;   /* 本轮观测到的最低空闲内部堆（0 = 未测） */
    int64_t  mem_watermark_us;      /* 观测时刻（µs，单调时基）；未测为 -1 */
    char platform[12];
    char model[16];
    char run[12];
    char turn[12];
    char route[24];
    char start_mode[8];             /* warm | cold */
    char status[12];                /* ok | timeout | error | bargein | ... */
} lat026_record_t;

/* 单调时钟，µs。目标端 esp_timer_get_time()，主机端 CLOCK_MONOTONIC。 */
int64_t lat026_now_us(void);

/* 目标端可用的最低空闲内部堆；主机端返回 0。 */
uint32_t lat026_min_free_internal(void);

/* 初始化一条记录；各字符串按长度截断拷贝，允许 NULL（写空串）。 */
void lat026_init(lat026_record_t *r, const char *platform, const char *model,
                 const char *run, const char *turn, const char *route,
                 const char *start_mode, const char *status);

/* 用 lat026_now_us() 打点；已打过点的事件保留第一次，返回 0=本次写入，1=已有。 */
int lat026_mark(lat026_record_t *r, lat026_event_t ev);

/* 用外部给定时间戳打点（仿真/夹具/跨模块传递）；同样只保留第一次。 */
int lat026_mark_at(lat026_record_t *r, lat026_event_t ev, int64_t t_us);

void lat026_set_status(lat026_record_t *r, const char *status);
void lat026_set_route(lat026_record_t *r, const char *route);
void lat026_set_mem_watermark(lat026_record_t *r, uint32_t bytes, int64_t t_us);
void lat026_set_flag(lat026_record_t *r, uint32_t flag, int on);

/* 读取某事件时间（µs），未打点返回 -1。 */
int64_t lat026_t(const lat026_record_t *r, lat026_event_t ev);

/* 导出到 latency.py 的派生字段（µs，未定义返回 -1）。 */
int64_t lat026_asr_done_us(const lat026_record_t *r);      /* max(acoustic, ctc) */
int64_t lat026_meaningful_audio_us(const lat026_record_t *r); /* I2S TX 首个非静音 */

/* 与 latency.py 同口径的校验。返回 0=ok；非 0 时 err 写入原因。 */
int lat026_validate(const lat026_record_t *r, char *err, size_t errlen);

/* CSV 头与一行。latency.py 的 13 列在前（名字逐字符一致），扩展列在后。 */
size_t lat026_csv_header(char *buf, size_t n);
size_t lat026_csv_row(const lat026_record_t *r, char *buf, size_t n);

#ifdef __cplusplus
}
#endif

#endif /* LAT026_H */
