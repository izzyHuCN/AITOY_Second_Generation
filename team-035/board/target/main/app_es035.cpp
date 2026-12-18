/*
 * 034 ZCode-D board fixture (compiled offline, NOT flashed without explicit user approval).
 * Compile-time modes (CMake APP_ES035_MODE):
 *   selftest (default): no I2S/codec/PA/mic touched.
 *     - deterministic tone generator summary (no playback)
 *     - synthetic 24k stereo -> resample -> 100 ms raw-logmel chunks -> normalize -> V1 candidate self-test
 *     - early conv1/conv2 (+ forward GRU) placement timing on 033 same waveform/weights (oracle features)
 *   mic  : user-approved only. ES8311/I2S 24k stereo capture -> left channel -> 24k->16k ->
 *          100 ms raw frame chunks -> normalize -> V1 -> decode; reports noise/signal stats & timing.
 *          PA stays low.
 *   play : user-approved only. Independent deterministic non-private tone via I2S TX/ES8311/PA.
 *          No microphone read.
 * Weights: random non-private weights030.bin (same as 030/032/033); no private weights.
 * WDT stays enabled; long loops yield.
 */
#include <cmath>
#include <cstdio>
#include <cstring>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_heap_caps.h"
#include "esp_system.h"
#include "esp_timer.h"

#include "lat026.h"
#include "coarse8.h"
#include "shared8.h"
#include "zq_core.h"
#include "labels_1000_u8.h"
#include "schedule_029.h"
#include "expected030.h"
#include "acoustic_chain.h"
#include "x1_model.h"
#include "x1_proto.h"
#include "x1_stream.h"
#include "capture034.h"
#include "tone034.h"
#include "early_ops034.h"
#if defined(APP_ES035_MODE_MIC) || defined(APP_ES035_MODE_PLAY) || defined(APP_ES035_MODE_RECORD)
#include "audio_io034.h"
#endif

extern "C" {
extern const uint8_t weights030_bin_start[] asm("_binary_weights030_bin_start");
extern const uint8_t weights030_bin_end[] asm("_binary_weights030_bin_end");
}
extern "C" double x1p_now_ms(void) { return (double)esp_timer_get_time() / 1000.0; }

#define MAX_SAMPLES 256000
#define MAX_FEAT 1700
#define MAX_OUT 801
#define K 32
#define YIELD_OPS 4096

static int16_t *g_pcm;
static int16_t *g_st24;      /* 24k stereo buffer (4.5 s) */
static int16_t *g_pcm16;     /* 16k mono buffer */
static float *g_feat;        /* first feature buffer */
static float *g_feat2;       /* second feature buffer */
static float *g_raw;
static float *g_conv1, *g_conv2, *g_gfwd, *g_grev, *g_logp, *g_logp_base, *g_tm;
static int16_t *g_x, *g_stay, *g_xt, *g_st;
static int32_t *g_q12;
static uint8_t *g_wcopy;
static int32_t g_result[LBL_N];
static int32_t g_top[K];
static int32_t g_sub_ids[K * 64];
static uint32_t g_sub_off[K + 1];
static uint8_t g_sub_int[K];
static uint16_t g_sub_rep[K];
static float g_raw_score[K];
static int32_t g_work[9 * (MAX_OUT + 1)];
static ZqEngine g_sub;
static x1::Weights g_w;
static int g_fail = 0;
static int g_yields = 0;
static size_t g_int_free0 = 0, g_spi_free0 = 0;

static void yield_fn(void *ctx) { (void)ctx; g_yields++; vTaskDelay(1); }
static void ac_yield(void) { g_yields++; vTaskDelay(1); }
static inline void yld(void) { g_yields++; vTaskDelay(1); }
static inline void wait_until_us(int64_t target) {
    for (;;) {
        int64_t rem = target - esp_timer_get_time();
        if (rem <= 0) break;
        if (rem > 1500) vTaskDelay(1);
    }
}
static uint64_t fnv_bytes(uint64_t h, const void *p, size_t n) {
    const unsigned char *b = (const unsigned char *)p;
    for (size_t i = 0; i < n; i++) { h ^= b[i]; h *= 0x100000001B3ULL; }
    return h;
}
static uint64_t fnv_init(void) { return 0xCBF29CE484222325ULL; }
static void synth_pcm033(int16_t *pcm, int samples) {
    uint32_t s = 0x030C0DEu;
    for (int i = 0; i < samples; i++) {
        s = s * 1664525u + 1013904223u;
        int32_t v = (int32_t)((s >> 16) & 0x7FFFu) - 16384;
        pcm[i] = (int16_t)(v / 3);
    }
}
static void *alloc_work(size_t n, const char *name, int *ok) {
    size_t ifree = heap_caps_get_free_size(MALLOC_CAP_INTERNAL);
    size_t ilarge = heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL);
    void *p = NULL;
    const char *pool = "PSRAM";
    if (ilarge >= n) p = heap_caps_malloc(n, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    if (p) pool = "INTERNAL";
    else p = heap_caps_malloc(n, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    printf("[ES035] ALLOC %s bytes=%u pool=%s internal_free_before=%u internal_free_after=%u spiram_free_after=%u ok=%d\n",
           name, (unsigned)n, pool, (unsigned)ifree,
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM), p != NULL);
    fflush(stdout);
    *ok = (p != NULL);
    return p;
}

typedef struct {
    int g1, g2, g3, base, count, top_global;
    double margin, spf;
    uint64_t results_fnv, top32_fnv;
    int ok;
    int64_t coarse_us, exact_us, decision_us;
} dec_t;

static void decode_chain(const float *logp, int tout, const exp030_t *ex, dec_t *o) {
    int64_t t0 = esp_timer_get_time();
    coarse8_convert(logp, tout, g_x, g_stay);
    for (int t = 0; t < tout; t++)
        for (int v = 0; v < 29; v++) {
            g_xt[v * tout + t] = g_x[t * 29 + v];
            g_st[v * tout + t] = g_stay[t * 29 + v];
        }
    int yc = 0;
    int rc = shared8_run(g_xt, g_st, tout, sched029_bytes, SCHED029_COUNT, g_work, 9,
                         g_result, LBL_N, YIELD_OPS, yield_fn, NULL, &yc);
    int cnt = coarse8_select(g_result, lbl_offsets, lbl_repeats, LBL_N, tout, K, g_top);
    int64_t t1 = esp_timer_get_time();
    int total = 0, mlen = 0;
    for (int k = 0; k < K; k++) {
        int li = g_top[k];
        int len = (int)(lbl_offsets[li + 1] - lbl_offsets[li]);
        g_sub_off[k] = (uint32_t)total;
        for (int j = 0; j < len; j++) g_sub_ids[total + j] = (int32_t)lbl_ids[lbl_offsets[li] + j];
        total += len;
        if (len > mlen) mlen = len;
        g_sub_int[k] = lbl_intents[li];
        g_sub_rep[k] = lbl_repeats[li];
    }
    g_sub_off[K] = (uint32_t)total;
    ZdConfig cfg;
    memset(&cfg, 0, sizeof(cfg));
    cfg.chunk = 8;
    int rci = zq_init(&g_sub, g_sub_ids, g_sub_off, g_sub_int, g_sub_rep, K, LBL_VOCAB, mlen, NULL, 0, &cfg);
    int rcv = zq_convert(logp, tout, 29, g_q12);
    int rcs = zq_score_all(&g_sub, g_q12, tout, 29, g_raw_score);
    ZdResult res;
    memset(&res, 0, sizeof(res));
    int rcr = zq_rank(&g_sub, g_raw_score, &res);
    int64_t t2 = esp_timer_get_time();
    o->margin = (res.count >= 2) ? (double)res.top3[0].norm - (double)res.top3[1].norm : -1.0;
    o->spf = (res.count >= 1) ? (double)res.top3[0].raw / (double)tout : 0.0;
    o->base = (o->margin >= 0.50 && o->spf >= -1.1) ? 1 : 0;
    int64_t t3 = esp_timer_get_time();
    o->g1 = (res.count >= 1) ? g_top[res.top3[0].index] : -1;
    o->g2 = (res.count >= 2) ? g_top[res.top3[1].index] : -1;
    o->g3 = (res.count >= 3) ? g_top[res.top3[2].index] : -1;
    o->count = res.count;
    o->top_global = (int)g_top[0];
    o->results_fnv = fnv_bytes(fnv_init(), g_result, sizeof(g_result));
    o->top32_fnv = fnv_bytes(fnv_init(), g_top, sizeof(g_top));
    o->coarse_us = t1 - t0; o->exact_us = t2 - t1; o->decision_us = t3 - t2;
    o->ok = (rc == 0 && rci == 0 && rcv == 0 && rcs == 0 && rcr == 0 && cnt == K && res.count == 3) ? 1 : 0;
}

static int selftest_tone(void) {
    int16_t *buf = (int16_t *)heap_caps_malloc((size_t)tone034::kSamples * sizeof(int16_t), MALLOC_CAP_SPIRAM);
    if (!buf) return -1;
    int n = tone034::fixed_tone_fill(buf, 0, tone034::kFrames);
    auto sm = tone034::summarize(buf, tone034::kFrames);
    int ok = (n == tone034::kFrames && sm.peak == 16384 && sm.clipped == 0 && sm.nonzero > 40000 && sm.nonzero < 48000);
    printf("[ES035] TONE frames=%d bytes=%d peak=%d rms=%.3f clipped=%d nonzero=%d fnv=%016llX check=%s\n",
           sm.frames, sm.bytes, sm.peak, sm.rms, sm.clipped, sm.nonzero,
           (unsigned long long)sm.fnv, ok ? "OK" : "MISMATCH");
    fflush(stdout);
    heap_caps_free(buf);
    return ok ? 0 : -1;
}

/* synthetic 24k stereo -> left -> resample -> 100 ms raw chunks -> candidate, retains 033-style whole comparison */
static int selftest_capture(void) {
    const int IN_FRAMES = 72000; /* 3.0 s at 24 kHz */
    cap034::make_synth_24k_stereo(g_st24, IN_FRAMES, 0x034C0DEu);
    auto in_st = cap034::stats_stereo_left(g_st24, IN_FRAMES);
    int64_t r0 = esp_timer_get_time();
    int n16 = cap034::resample_left(g_st24, IN_FRAMES, g_pcm16, 48000 + 64);
    int64_t r1 = esp_timer_get_time();
    auto out_st = cap034::stats_mono16(g_pcm16, n16);
    int frames = ac::logmel_16k(g_pcm16, n16, 0, g_feat, MAX_FEAT);
    x1::Buffers b0;
    memset(&b0, 0, sizeof(b0));
    b0.conv1 = g_conv1; b0.conv2 = g_conv2; b0.gru_fwd = g_gfwd; b0.gru_rev = g_grev; b0.logp = g_logp_base;
    x1p::Times tv0;
    int tout0 = x1p::forward_baseline(g_feat, frames, frames, &g_w, &b0, &tv0);
    dec_t d0;
    memset(&d0, 0, sizeof(d0));
    decode_chain(g_logp_base, tout0, NULL, &d0);

    const int frames_total = xs::frames_for_samples(n16);
    int computed = 0, nchunks = (n16 + 1599) / 1600;
    int64_t rec_compute = 0, max_chunk = 0;
    int64_t t0 = esp_timer_get_time();
    for (int c = 0; c < nchunks; ++c) {
        int received = (c + 1) * 1600;
        if (received > n16) received = n16;
        int ready = xs::frames_ready_after_samples(received, n16);
        int64_t q0 = esp_timer_get_time();
        for (int fr = computed; fr < ready; ++fr) xs::raw_logmel_frame(g_pcm16, n16, fr, g_raw + (size_t)fr * 40);
        int64_t q1 = esp_timer_get_time();
        rec_compute += q1 - q0;
        if (q1 - q0 > max_chunk) max_chunk = q1 - q0;
        computed = ready;
    }
    int64_t t_last = esp_timer_get_time();
    int64_t q0 = esp_timer_get_time();
    for (int fr = computed; fr < frames_total; ++fr) xs::raw_logmel_frame(g_pcm16, n16, fr, g_raw + (size_t)fr * 40);
    int64_t q1 = esp_timer_get_time();
    int64_t tail_raw = q1 - q0;
    int64_t n0 = esp_timer_get_time();
    xs::normalize_features(g_raw, frames_total, g_feat2);
    int64_t n1 = esp_timer_get_time();
    int feat_eq = (frames == frames_total) && (memcmp(g_feat, g_feat2, (size_t)frames * 40 * sizeof(float)) == 0);
    x1::Buffers b1;
    memset(&b1, 0, sizeof(b1));
    b1.conv1 = g_conv1; b1.conv2 = g_conv2; b1.gru_fwd = g_gfwd; b1.gru_rev = g_grev; b1.logp = g_logp;
    x1p::Times tv1;
    int tout1 = x1p::forward_layout(g_feat2, frames_total, frames_total, &g_w, &b1, g_tm, &tv1);
    dec_t d1;
    memset(&d1, 0, sizeof(d1));
    decode_chain(g_logp, tout1, NULL, &d1);
    int64_t end = esp_timer_get_time();
    int logp_eq = (tout0 == tout1) && (memcmp(g_logp, g_logp_base, (size_t)tout1 * 29 * sizeof(float)) == 0);
    int dec_eq = d0.ok && d1.ok && d0.results_fnv == d1.results_fnv && d0.top32_fnv == d1.top32_fnv &&
                 d0.g1 == d1.g1 && d0.g2 == d1.g2 && d0.g3 == d1.g3 && d0.base == d1.base;
    int ok = (n16 == 48000 && frames == 301 && tout1 == 151 && in_st.clipped == 0 && out_st.clipped == 0 &&
              feat_eq && logp_eq && dec_eq);
    printf("[ES035] CAPTURE_SELFTEST in_frames=%d n16=%d frames=%d tout=%d in_peak=%d in_rms=%.1f in_dc=%.1f clipped=%d "
           "out_peak=%d out_rms=%.1f resample_us=%lld rec_compute_us=%lld max_chunk_us=%lld tail_raw_us=%lld norm_us=%lld "
           "post_stop_us=%lld feat_eq=%d logp_eq=%d dec_eq=%d results_fnv=%016llX g1=%d g2=%d g3=%d base=%d check=%s\n",
           IN_FRAMES, n16, frames, tout1, in_st.peak, in_st.rms, in_st.dc, in_st.clipped,
           out_st.peak, out_st.rms, (long long)(r1 - r0), (long long)rec_compute,
           (long long)max_chunk, (long long)tail_raw, (long long)(n1 - n0),
           (long long)(end - t_last), feat_eq, logp_eq, dec_eq,
           (unsigned long long)d1.results_fnv, d1.g1, d1.g2, d1.g3, d1.base, ok ? "OK" : "MISMATCH");
    (void)t0; fflush(stdout);
    return ok ? 0 : -1;
}

/* early conv1/conv2 (+forward GRU) placement timing on 033 same waveform/weights */
static void run_early_variant(int early_fwd, int di, int frames, int l1, const exp030_t *ex,
                              const dec_t *base_dec, int *out_ok, int64_t *rec_total, int64_t *rec_max,
                              int64_t *post_stop) {
    const int t1_alloc = (frames + 1) / 2;
    memset(g_conv1, 0, (size_t)64 * MAX_OUT * sizeof(float));
    memset(g_conv2, 0, (size_t)96 * MAX_OUT * sizeof(float));
    memset(g_gfwd, 0, (size_t)64 * MAX_OUT * sizeof(float));
    memset(g_grev, 0, (size_t)64 * MAX_OUT * sizeof(float));
    int computed_c1 = 0, computed_c2 = 0, computed_gru = 0;
    float h[64];
    memset(h, 0, sizeof(h));
    int samples = ex->samples;
    int nchunks = (samples + 1599) / 1600;
    int64_t rt = 0, rmax = 0;
    for (int c = 0; c < nchunks; ++c) {
        int received = (c + 1) * 1600;
        if (received > samples) received = samples;
        int ready_feat = xs::frames_ready_after_samples(received, samples);
        int64_t c0 = esp_timer_get_time();
        while (computed_c1 < l1) {
            int j = computed_c1;
            if (early034::conv1_last_needed_feat(frames, j) >= ready_feat) break;
            early034::conv1_frame(g_feat, frames, j, &g_w, g_conv1, t1_alloc);
            ++computed_c1;
        }
        int ready_c2 = early034::conv2_ready_frames(l1, computed_c1);
        while (computed_c2 < ready_c2) {
            int t = computed_c2;
            early034::conv2_frame_tm(g_conv1, t1_alloc, l1, t, &g_w, g_conv2 + (size_t)t * 96);
            ++computed_c2;
        }
        if (early_fwd) {
            while (computed_gru < computed_c2) {
                int t = computed_gru;
                early034::gru_fwd_step(g_conv2 + (size_t)t * 96, &g_w, h, g_gfwd + (size_t)t * 64);
                ++computed_gru;
            }
        }
        int64_t dt = esp_timer_get_time() - c0;
        rt += dt;
        if (dt > rmax) rmax = dt;
        if ((c & 7) == 7) vTaskDelay(1);
    }
    int64_t p0 = esp_timer_get_time();
    while (computed_c1 < l1) {
        early034::conv1_frame(g_feat, frames, computed_c1, &g_w, g_conv1, t1_alloc);
        ++computed_c1;
    }
    while (computed_c2 < l1) {
        early034::conv2_frame_tm(g_conv1, t1_alloc, l1, computed_c2, &g_w, g_conv2 + (size_t)computed_c2 * 96);
        ++computed_c2;
    }
    if (early_fwd) {
        while (computed_gru < l1) {
            early034::gru_fwd_step(g_conv2 + (size_t)computed_gru * 96, &g_w, h, g_gfwd + (size_t)computed_gru * 64);
            ++computed_gru;
        }
    } else {
        early034::gru_tm_dir(g_conv2, l1, g_w.gru_f_ih, g_w.gru_f_hh, g_w.gru_f_bih, g_w.gru_f_bhh, false, g_gfwd);
    }
    vTaskDelay(1);
    early034::gru_tm_dir(g_conv2, l1, g_w.gru_r_ih, g_w.gru_r_hh, g_w.gru_r_bih, g_w.gru_r_bhh, true, g_grev);
    early034::fc_logp(g_gfwd, g_grev, l1, g_w.fc_w, g_w.fc_b, g_logp);
    vTaskDelay(1);
    dec_t d;
    memset(&d, 0, sizeof(d));
    decode_chain(g_logp, l1, ex, &d);
    int64_t p1 = esp_timer_get_time();
    int logp_eq = (memcmp(g_logp, g_logp_base, (size_t)l1 * 29 * sizeof(float)) == 0);
    int ok = d.ok && logp_eq && base_dec->ok && d.results_fnv == base_dec->results_fnv &&
             d.top32_fnv == base_dec->top32_fnv && d.g1 == base_dec->g1 && d.g2 == base_dec->g2 &&
             d.g3 == base_dec->g3 && d.base == base_dec->base &&
             d.results_fnv == ex->results_fnv && d.g1 == ex->g1 && d.g2 == ex->g2 && d.g3 == ex->g3 && d.base == ex->base;
    *out_ok = ok;
    *rec_total = rt; *rec_max = rmax; *post_stop = p1 - p0;
    fflush(stdout);
}

static int selftest_early(void) {
    int all_ok = 1;
    for (int di = 0; di < EXP030_N; ++di) {
        const exp030_t *ex = &kExp030[di];
        synth_pcm033(g_pcm, ex->samples);
        int64_t t0 = esp_timer_get_time();
        int frames = ac::logmel_16k(g_pcm, ex->samples, 0, g_feat, MAX_FEAT);
        int64_t t1 = esp_timer_get_time();
        x1::Buffers b;
        memset(&b, 0, sizeof(b));
        b.conv1 = g_conv1; b.conv2 = g_conv2; b.gru_fwd = g_gfwd; b.gru_rev = g_grev; b.logp = g_logp_base;
        x1p::Times tv;
        memset(&tv, 0, sizeof(tv));
        x1::set_yield_hook(ac_yield);
        int tout = x1::forward(g_feat, frames, frames, &g_w, &b);
        int64_t t2 = esp_timer_get_time();
        dec_t bd;
        memset(&bd, 0, sizeof(bd));
        decode_chain(g_logp_base, tout, ex, &bd);
        int64_t t3 = esp_timer_get_time();
        int okc = 0, okf = 0;
        int64_t c_rt = 0, c_rmax = 0, c_post = 0, f_rt = 0, f_rmax = 0, f_post = 0;
        run_early_variant(0, di, frames, tout, ex, &bd, &okc, &c_rt, &c_rmax, &c_post);
        vTaskDelay(1);
        run_early_variant(1, di, frames, tout, ex, &bd, &okf, &f_rt, &f_rmax, &f_post);
        vTaskDelay(1);
        int ok = bd.ok && okc && okf && frames == ex->logmel_frames && tout == ex->tout;
        if (!ok) all_ok = 0;
        printf("[ES035] EARLY dur=%s ok=%d frames=%d tout=%d base_ok=%d base_logmel_us=%lld base_ac_us=%lld base_decode_us=%lld "
               "base_conv1_us=%.0f base_conv2_us=%.0f base_gruf_us=%.0f base_grur_us=%.0f base_fc_us=%.0f "
               "conv_ok=%d conv_rec_us=%lld conv_max_chunk_us=%lld conv_post_us=%lld "
               "convfwd_ok=%d convfwd_rec_us=%lld convfwd_max_chunk_us=%lld convfwd_post_us=%lld check=%s\n",
               ex->dur, ok, frames, tout, bd.ok, (long long)(t1 - t0), (long long)(t2 - t1), (long long)(t3 - t2),
               tv.conv1 * 1000.0, tv.conv2 * 1000.0, tv.gru_fwd * 1000.0, tv.gru_rev * 1000.0, tv.fc * 1000.0,
               okc, (long long)c_rt, (long long)c_rmax, (long long)c_post,
               okf, (long long)f_rt, (long long)f_rmax, (long long)f_post, ok ? "OK" : "MISMATCH");
        fflush(stdout);
    }
    return all_ok ? 0 : -1;
}

#if defined(APP_ES035_MODE_RECORD)
static const char kBase64[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
static int base64_encode_line(const uint8_t* in, int n, char* out) {
    int o = 0;
    for (int i = 0; i < n; i += 3) {
        uint32_t v = (uint32_t)in[i] << 16;
        if (i + 1 < n) v |= (uint32_t)in[i + 1] << 8;
        if (i + 2 < n) v |= (uint32_t)in[i + 2];
        out[o++] = kBase64[(v >> 18) & 63];
        out[o++] = kBase64[(v >> 12) & 63];
        out[o++] = (i + 1 < n) ? kBase64[(v >> 6) & 63] : '=';
        out[o++] = (i + 2 < n) ? kBase64[v & 63] : '=';
    }
    out[o] = '\0';
    return o;
}
static int run_record_mode(void) {
    int r16 = -1, r14 = -1;
    int rc = audio034::codec_init(&r16, &r14);
    printf("[ES035] REC codec_init_rc=%d reg16=%02X reg14=%02X\n", rc, r16 & 0xFF, r14 & 0xFF);
    if (rc != 0) return -1;
    printf("[ES035] REC READY lead_in_ms=2000 beep_ms=150 capture_ms=6000 sample=16k_mono gain=1.000000 resample=24k_stereo_left_127tap_fir\n");
    fflush(stdout);
    vTaskDelay(pdMS_TO_TICKS(2000));
    audio034::cue_beep(150);
    printf("[ES035] REC BEEP_DONE\n");
    fflush(stdout);
    const int CHUNK = 240;         /* 10 ms at 24 kHz */
    const int NCHUNK = 600;        /* 6.0 s */
    ac::ResamplerState rs;
    ac::resampler_init(&rs, ac::kChannelLeft, 1.0f);
    int n16 = 0, read_errors = 0, dropped_frames = 0, max_chunk_us = 0;
    int64_t rec_compute = 0, t_start = 0, t_last = 0;
    for (int c = 0; c < NCHUNK; ++c) {
        int rr = audio034::read_stereo(g_st24, CHUNK, 200);
        int64_t arr = esp_timer_get_time();
        if (c == 0) t_start = arr;
        if (c == NCHUNK - 1) t_last = arr;
        if (rr != CHUNK) {
            read_errors++;
            int got = rr > 0 ? rr : 0;
            dropped_frames += CHUNK - got;
            memset(g_st24, 0, (size_t)CHUNK * 2 * sizeof(int16_t));
        }
        int64_t q0 = esp_timer_get_time();
        int a = ac::resampler_push(&rs, g_st24, CHUNK, g_pcm16 + n16, 220);
        if (a < 0) return -1;
        n16 += a;
        int64_t q1 = esp_timer_get_time();
        int dt = (int)(q1 - q0);
        if (dt > max_chunk_us) max_chunk_us = dt;
        rec_compute += dt;
    }
    int fin = ac::resampler_finish(&rs, g_pcm16 + n16, 100);
    if (fin < 0) return -1;
    n16 += fin;
    auto st = cap034::stats_mono16(g_pcm16, n16);
    printf("[ES035] REC META n16=%d frames=%d peak=%d rms=%.1f dc=%.2f clipped=%d read_errors=%d dropped_frames=%d "
           "gain=1.000000 resample=24k_stereo_left_127tap_fir reg16=%02X reg14=%02X "
           "rec_audio_us=%lld rec_compute_us=%lld rec_ratio=%.4f max_chunk_us=%d\n",
           n16, xs::frames_for_samples(n16), st.peak, st.rms, st.dc, st.clipped, read_errors, dropped_frames,
           r16 & 0xFF, r14 & 0xFF, (long long)(t_last - t_start), (long long)rec_compute,
           (t_last > t_start) ? (double)rec_compute / (double)(t_last - t_start) : 0.0, max_chunk_us);
    fflush(stdout);
    char line[200];
    const uint8_t* bytes = (const uint8_t*)g_pcm16;
    int total = n16 * 2;
    for (int off = 0; off < total; off += 120) {
        int n = total - off; if (n > 120) n = 120;
        base64_encode_line(bytes + off, n, line);
        printf("[ES035] PCM %s\n", line);
        if (((off / 120) & 15) == 15) vTaskDelay(1);
    }
    uint64_t fnv = fnv_bytes(fnv_init(), g_pcm16, (size_t)total);
    printf("[ES035] PCM_END bytes=%d fnv=%016llX\n", total, (unsigned long long)fnv);
    fflush(stdout);
    return (n16 == 96000 && read_errors == 0) ? 0 : -1;
}
#endif

#if defined(APP_ES035_MODE_PLAY)
static int run_play_mode(void) {
    int r16 = -1, r14 = -1;
    int rc = audio034::codec_init(&r16, &r14);
    printf("[ES035] PLAY codec_init_rc=%d reg16=%02X reg14=%02X\n", rc, r16 & 0xFF, r14 & 0xFF);
    if (rc != 0) return -1;
    audio034::TonePlayStats st;
    memset(&st, 0, sizeof(st));
    int pr = audio034::play_fixed_tone(&st);
    printf("[ES035] PLAY rc=%d frames=%d chunks=%d total_us=%lld peak=%d clipped=%d fnv=%016llX (fixed non-private tone, no audible claim)\n",
           pr, st.frames_written, st.chunks, (long long)st.total_us, st.peak, st.clipped, (unsigned long long)st.fnv);
    fflush(stdout);
    return (pr == 0 && st.frames_written == tone034::kFrames) ? 0 : -1;
}
#endif

#if defined(APP_ES035_MODE_MIC)
static int run_mic_mode(void) {
    int r16 = -1, r14 = -1;
    int rc = audio034::codec_init(&r16, &r14);
    printf("[ES035] MIC codec_init_rc=%d reg16=%02X reg14=%02X\n", rc, r16 & 0xFF, r14 & 0xFF);
    if (rc != 0) return -1;
    printf("[ES035] MIC READY lead_in_ms=2000 noise_ms=1000 signal_ms=6000\n");
    fflush(stdout);
    vTaskDelay(pdMS_TO_TICKS(2000));
    const int CHUNK = 240;            /* 10 ms DMA chunk */
    const int NOISE_CHUNKS = 100;     /* 1.0 s quiet noise window */
    const int SIG_CHUNKS = 600;       /* 6.0 s signal window */
    const int TOTAL_CHUNKS = NOISE_CHUNKS + SIG_CHUNKS;
    double n_sum = 0.0, n_sum2 = 0.0, s_sum = 0.0, s_sum2 = 0.0;
    double sec_sum2[6] = {0};
    int n_peak = 0, n_clip = 0, s_peak = 0, s_clip = 0;
    int sec_peak[6] = {0};
    long n_cnt = 0, s_cnt = 0;
    ac::ResamplerState rs;
    ac::resampler_init(&rs, ac::kChannelLeft, 1.0f);
    int n16 = 0, computed = 0;
    int64_t rec_compute = 0, max_chunk_us = 0, t_sig_start = 0, t_last = 0;
    for (int c = 0; c < TOTAL_CHUNKS; ++c) {
        int rr = audio034::read_stereo(g_st24, CHUNK, 200);
        if (rr != CHUNK) { printf("[ES035] MIC read_fail chunk=%d rr=%d\n", c, rr); return -1; }
        int64_t arr = esp_timer_get_time();
        if (c < NOISE_CHUNKS) {
            for (int i = 0; i < CHUNK; ++i) {
                int v = g_st24[2 * i];
                n_sum += v; n_sum2 += (double)v * v;
                int a = v < 0 ? -v : v;
                if (a > n_peak) n_peak = a;
                if (a >= 32760) n_clip++;
                n_cnt++;
            }
            continue;
        }
        if (c == NOISE_CHUNKS) t_sig_start = arr;
        if (c == TOTAL_CHUNKS - 1) t_last = arr;
        int sec = (c - NOISE_CHUNKS) / 100;
        for (int i = 0; i < CHUNK; ++i) {
            int v = g_st24[2 * i];
            s_sum += v; s_sum2 += (double)v * v;
            int a = v < 0 ? -v : v;
            if (a > s_peak) s_peak = a;
            if (a >= 32760) s_clip++;
            s_cnt++;
            if (sec >= 0 && sec < 6) {
                sec_sum2[sec] += (double)v * v;
                if (a > sec_peak[sec]) sec_peak[sec] = a;
            }
        }
        int64_t q0 = esp_timer_get_time();
        int a = ac::resampler_push(&rs, g_st24, CHUNK, g_pcm16 + n16, 220);
        if (a < 0) return -1;
        n16 += a;
        int ready = (n16 >= 200) ? ((n16 - 200) / 160 + 1) : 0;
        for (int fr = computed; fr < ready; ++fr)
            xs::raw_logmel_frame(g_pcm16, n16, fr, g_raw + (size_t)fr * 40);
        int64_t q1 = esp_timer_get_time();
        int dt = (int)(q1 - q0);
        if (c < TOTAL_CHUNKS - 1) {
            rec_compute += dt;
            if (dt > max_chunk_us) max_chunk_us = dt;
        }
        computed = ready;
    }
    double n_dc = n_cnt > 0 ? n_sum / n_cnt : 0.0;
    double n_var = n_cnt > 0 ? n_sum2 / n_cnt - n_dc * n_dc : 0.0;
    if (n_var < 0) n_var = 0;
    double n_rms = sqrt(n_var);
    printf("[ES035] MIC NOISE frames=%ld peak=%d rms=%.1f dc=%.2f clipped=%d dbfs_rms=%.1f\n",
           n_cnt, n_peak, n_rms, n_dc, n_clip, n_rms > 0 ? 20.0 * log10(n_rms / 32768.0) : -120.0);
    fflush(stdout);
    int fin = ac::resampler_finish(&rs, g_pcm16 + n16, 100);
    if (fin < 0) return -1;
    n16 += fin;
    int frames_total = xs::frames_for_samples(n16);
    int tail_frames = frames_total - computed;
    int64_t n0 = esp_timer_get_time();
    for (int fr = computed; fr < frames_total; ++fr)
        xs::raw_logmel_frame(g_pcm16, n16, fr, g_raw + (size_t)fr * 40);
    xs::normalize_features(g_raw, frames_total, g_feat2);
    int64_t n1 = esp_timer_get_time();
    x1::Buffers b;
    memset(&b, 0, sizeof(b));
    b.conv1 = g_conv1; b.conv2 = g_conv2; b.gru_fwd = g_gfwd; b.gru_rev = g_grev; b.logp = g_logp;
    x1p::Times tv;
    int tout = x1p::forward_layout(g_feat2, frames_total, frames_total, &g_w, &b, g_tm, &tv);
    dec_t d;
    memset(&d, 0, sizeof(d));
    decode_chain(g_logp, tout, NULL, &d);
    int64_t end = esp_timer_get_time();
    double s_dc = s_cnt > 0 ? s_sum / s_cnt : 0.0;
    double s_var = s_cnt > 0 ? s_sum2 / s_cnt - s_dc * s_dc : 0.0;
    if (s_var < 0) s_var = 0;
    double s_rms = sqrt(s_var);
    int ok = (n16 > 0 && frames_total > 0 && tout > 0 && d.ok);
    printf("[ES035] MIC SIG n16=%d frames=%d tout=%d peak=%d rms=%.1f dc=%.2f clipped=%d "
           "per_sec_rms=%.0f,%.0f,%.0f,%.0f,%.0f,%.0f per_sec_peak=%d,%d,%d,%d,%d,%d "
           "rec_audio_us=%lld rec_compute_us=%lld rec_ratio=%.4f max_chunk_us=%d backlog_stop_frames=%d "
           "max_ready_backlog_frames=0 tail_frames=%d tail_norm_us=%lld post_stop_us=%lld yields=%d "
           "results_fnv=%016llX top32_fnv=%016llX g1=%d g2=%d g3=%d base=%d route=%s check=%s\n",
           n16, frames_total, tout, s_peak, s_rms, s_dc, s_clip,
           s_cnt > 0 ? sqrt(sec_sum2[0] / (s_cnt / 6.0)) : 0.0,
           s_cnt > 0 ? sqrt(sec_sum2[1] / (s_cnt / 6.0)) : 0.0,
           s_cnt > 0 ? sqrt(sec_sum2[2] / (s_cnt / 6.0)) : 0.0,
           s_cnt > 0 ? sqrt(sec_sum2[3] / (s_cnt / 6.0)) : 0.0,
           s_cnt > 0 ? sqrt(sec_sum2[4] / (s_cnt / 6.0)) : 0.0,
           s_cnt > 0 ? sqrt(sec_sum2[5] / (s_cnt / 6.0)) : 0.0,
           sec_peak[0], sec_peak[1], sec_peak[2], sec_peak[3], sec_peak[4], sec_peak[5],
           (long long)(t_last - t_sig_start), (long long)rec_compute,
           (t_last > t_sig_start) ? (double)rec_compute / (double)(t_last - t_sig_start) : 0.0,
           (int)max_chunk_us, tail_frames,
           tail_frames, (long long)(n1 - n0), (long long)(end - t_last), g_yields,
           (unsigned long long)d.results_fnv, (unsigned long long)d.top32_fnv,
           d.g1, d.g2, d.g3, d.base, d.base ? "answer" : "confirm", ok ? "OK" : "MISMATCH");
    (void)tv;
    fflush(stdout);
    return ok ? 0 : -1;
}
#endif

extern "C" void app_main(void) {
    printf("\n\n[ES035] ===== 035 ZCode-D board fixture (offline-compiled, approval-gated) =====\n");
    printf("[ES035] reset_reason=%d\n", (int)esp_reset_reason());
    g_int_free0 = heap_caps_get_free_size(MALLOC_CAP_INTERNAL);
    g_spi_free0 = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    size_t wbytes = (size_t)(weights030_bin_end - weights030_bin_start);
    uint64_t wfnv = fnv_bytes(fnv_init(), weights030_bin_start, wbytes);
    printf("[ES035] WEIGHTS bytes=%u fnv=%016llX expected=%016llX\n",
           (unsigned)wbytes, (unsigned long long)wfnv, (unsigned long long)EXP030_WEIGHTS_FNV);
    if (wbytes != 438532 || wfnv != EXP030_WEIGHTS_FNV) g_fail++;
    int ok = 0;
    g_x = (int16_t *)alloc_work((size_t)MAX_OUT * 29 * sizeof(int16_t), "x_q8", &ok); if (!ok) g_fail++;
    g_stay = (int16_t *)alloc_work((size_t)MAX_OUT * 29 * sizeof(int16_t), "stay_q8", &ok); if (!ok) g_fail++;
    g_xt = (int16_t *)alloc_work((size_t)MAX_OUT * 29 * sizeof(int16_t), "xt_q8", &ok); if (!ok) g_fail++;
    g_st = (int16_t *)alloc_work((size_t)MAX_OUT * 29 * sizeof(int16_t), "st_q8", &ok); if (!ok) g_fail++;
    g_q12 = (int32_t *)alloc_work((size_t)MAX_OUT * 29 * sizeof(int32_t), "q12_int32", &ok); if (!ok) g_fail++;
    g_pcm = (int16_t *)alloc_work((size_t)MAX_SAMPLES * sizeof(int16_t), "pcm16k", &ok); if (!ok) g_fail++;
    g_st24 = (int16_t *)alloc_work((size_t)108000 * 2 * sizeof(int16_t), "stereo24k_4_5s", &ok); if (!ok) g_fail++;
    g_pcm16 = (int16_t *)alloc_work((size_t)100000 * sizeof(int16_t), "pcm16_capture", &ok); if (!ok) g_fail++;
    g_feat = (float *)alloc_work((size_t)MAX_FEAT * 40 * sizeof(float), "feat_a", &ok); if (!ok) g_fail++;
    g_feat2 = (float *)alloc_work((size_t)MAX_FEAT * 40 * sizeof(float), "feat_b", &ok); if (!ok) g_fail++;
    g_raw = (float *)alloc_work((size_t)MAX_FEAT * 40 * sizeof(float), "raw_logmel", &ok); if (!ok) g_fail++;
    g_conv1 = (float *)alloc_work((size_t)64 * MAX_OUT * sizeof(float), "conv1", &ok); if (!ok) g_fail++;
    g_conv2 = (float *)alloc_work((size_t)96 * MAX_OUT * sizeof(float), "conv2", &ok); if (!ok) g_fail++;
    g_gfwd = (float *)alloc_work((size_t)MAX_OUT * 64 * sizeof(float), "gru_fwd", &ok); if (!ok) g_fail++;
    g_grev = (float *)alloc_work((size_t)MAX_OUT * 64 * sizeof(float), "gru_rev", &ok); if (!ok) g_fail++;
    g_tm = (float *)alloc_work((size_t)MAX_OUT * 96 * sizeof(float), "tm_v1", &ok); if (!ok) g_fail++;
    g_logp = (float *)alloc_work((size_t)MAX_OUT * 29 * sizeof(float), "logp", &ok); if (!ok) g_fail++;
    g_logp_base = (float *)alloc_work((size_t)MAX_OUT * 29 * sizeof(float), "logp_base", &ok); if (!ok) g_fail++;
    g_wcopy = (uint8_t *)alloc_work(wbytes, "weights_ram", &ok); if (!ok) g_fail++;
    printf("[ES035] MEM after alloc internal_free=%u internal_largest=%u spiram_free=%u spiram_largest=%u\n",
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
           (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL),
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
           (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM));
    fflush(stdout);
    if (g_fail) { printf("[ES035] RESULT FAIL fail=%d (alloc/weights)\n", g_fail); fflush(stdout); while (1) vTaskDelay(pdMS_TO_TICKS(2000)); }
    memcpy(g_wcopy, weights030_bin_start, wbytes);
    if (!x1::bind_weights(g_wcopy, wbytes, &g_w)) { printf("[ES035] bind_weights FAIL\n"); g_fail++; }
    ac::acoustic_init();

#if defined(APP_ES035_MODE_PLAY)
    int rc = run_play_mode();
    if (rc != 0) g_fail++;
    printf("[ES035] RESULT %s fail=%d\n", g_fail == 0 ? "PASS" : "FAIL", g_fail);
#elif defined(APP_ES035_MODE_MIC)
    int rc = run_mic_mode();
    if (rc != 0) g_fail++;
    printf("[ES035] RESULT %s fail=%d\n", g_fail == 0 ? "PASS" : "FAIL", g_fail);
#elif defined(APP_ES035_MODE_RECORD)
    int rc = run_record_mode();
    if (rc != 0) g_fail++;
    printf("[ES035] RESULT %s fail=%d\n", g_fail == 0 ? "PASS" : "FAIL", g_fail);
#else
    if (selftest_tone() != 0) g_fail++;
    if (selftest_capture() != 0) g_fail++;
    if (selftest_early() != 0) g_fail++;
    int hwm = (int)(uxTaskGetStackHighWaterMark(NULL) * sizeof(StackType_t));
    printf("[ES035] RESULT %s fail=%d stack_hwm_bytes=%d\n", g_fail == 0 ? "PASS" : "FAIL", g_fail, hwm);
#endif
    fflush(stdout);
    while (1) vTaskDelay(pdMS_TO_TICKS(2000));
}
