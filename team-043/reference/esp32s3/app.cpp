#include <cmath>
#include <cstdio>
#include <cstring>
#include <cstdlib>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_heap_caps.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "hal/uart_ll.h"

#include "lat026.h"
#include "coarse8.h"
#include "shared8.h"
#include "zq_core.h"
#include "gate43.h"
#include "labels_1000_u8.h"
#include "schedule_029.h"
#include "acoustic_chain.h"
#include "x1_model.h"
#include "capture034.h"
#include "p7trim036.h"
extern "C" {
extern const uint8_t f80_bin_start[] asm("_binary_f80_bin_start");
extern const uint8_t f80_bin_end[] asm("_binary_f80_bin_end");
}

#define MAX_SAMPLES 256000
#define MAX_FEAT 1700
#define MAX_OUT 801
#define K 32
#define YIELD_OPS 4096

static const uint32_t kWeightsBytes = 438532;
static const uint64_t kWeightsFnv = 0xEA0CE99CF9324354ULL;
/* host compute_selftest_036 on fixed synthetic vector (seed 0x034C0DE, 72000 frames 24k stereo,
 * resample left -> 48000 samples 16k, chosen trim [0,48000], 301 frames, 151 rows) */
static const int kSelfN16 = 48000;
static const int kSelfFrames = 301, kSelfTout = 151;
static const int kSelfCoarseTop = 967, kSelfRefinedG1 = 967, kSelfRefinedG2 = 697, kSelfRefinedG3 = 449;
static const int kSelfBase = 0;

static int16_t *g_pcm;
static int16_t *g_st24;
static int16_t *g_pcm16;
static float *g_feat;
static float *g_conv1, *g_conv2, *g_gfwd, *g_grev, *g_logp;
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

#ifdef OPT
#include "x1_model3.h"
#include "acoustic_chain3.h"
static opt::Weights tw;

#endif
static bool fast;
static void stats(){
    printf("[ES043] STATS variant=%s stack_free=%u int_free=%u int_min=%u int_total=%u ext_free=%u ext_min=%u ext_total=%u\n",
      fast?"opt":"ref", (unsigned)uxTaskGetStackHighWaterMark(NULL),
      (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
      (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
      (unsigned)heap_caps_get_total_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
      (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
      (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_SPIRAM),
      (unsigned)heap_caps_get_total_size(MALLOC_CAP_SPIRAM));
}
static int g_fail = 0;
static int g_yields = 0;
static uart_dev_t *g_u0;

static void yield_fn(void *ctx) { (void)ctx; g_yields++; vTaskDelay(1); }
static void ac_yield(void) { g_yields++; vTaskDelay(1); }
static inline int64_t now_us(void) { return esp_timer_get_time(); }

static uint64_t fnv_bytes(uint64_t h, const void *p, size_t n) {
    const unsigned char *b = (const unsigned char *)p;
    for (size_t i = 0; i < n; i++) { h ^= b[i]; h *= 0x100000001B3ULL; }
    return h;
}
static uint64_t fnv_init(void) { return 0xCBF29CE484222325ULL; }

static void *alloc_work(size_t n, const char *name, int *ok) {
    size_t ifree = heap_caps_get_free_size(MALLOC_CAP_INTERNAL);
    size_t ilarge = heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL);
    void *p = NULL;
    const char *pool = "PSRAM";
    if (ilarge >= n) p = heap_caps_malloc(n, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    if (p) pool = "INTERNAL";
    else p = heap_caps_malloc(n, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    printf("[ES043] ALLOC %s bytes=%u pool=%s internal_free_before=%u internal_free_after=%u spiram_free_after=%u ok=%d\n",
           name, (unsigned)n, pool, (unsigned)ifree,
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM), p != NULL);
    fflush(stdout);
    *ok = (p != NULL);
    return p;
}

typedef struct {
    int coarse_top;                 /* top[0]: coarse Q8 rank #1 (diagnostic only) */
    int refined_g1, refined_g2, refined_g3; /* exact32 ranking; formal candidate = refined_g1 */
    int base, count, route43;
    double margin, spf;
    uint64_t results_fnv, top32_fnv;
    int ok;
    int64_t coarse_us, exact_us, decision_us;
} dec036_t;

static void decode_chain036(const float *logp, int tout, dec036_t *o) {
    int64_t t0 = now_us();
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
    int64_t t1 = now_us();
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
    int64_t t2 = now_us();
    o->margin = (res.count >= 2) ? (double)res.top3[0].norm - (double)res.top3[1].norm : -1.0;
    o->spf = (res.count >= 1) ? (double)res.top3[0].raw / (double)tout : 0.0;
    o->base = (o->margin >= 0.50 && o->spf >= -1.1) ? 1 : 0;
    o->route43 = (rc==0 && rci==0 && rcv==0 && rcs==0 && rcr==0 && cnt==K)
        ? int(route43(res,g_top,g_raw_score,g_sub_off,logp,tout,true,false)) : 0;
    int64_t t3 = now_us();
    o->coarse_top = (int)g_top[0];
    o->refined_g1 = (res.count >= 1) ? (int)g_top[res.top3[0].index] : -1;
    o->refined_g2 = (res.count >= 2) ? (int)g_top[res.top3[1].index] : -1;
    o->refined_g3 = (res.count >= 3) ? (int)g_top[res.top3[2].index] : -1;
    o->count = res.count;
    o->results_fnv = fnv_bytes(fnv_init(), g_result, sizeof(g_result));
    o->top32_fnv = fnv_bytes(fnv_init(), g_top, sizeof(g_top));
    o->coarse_us = t1 - t0; o->exact_us = t2 - t1; o->decision_us = t3 - t2;
    o->ok = (rc == 0 && rci == 0 && rcv == 0 && rcs == 0 && rcr == 0 && cnt == K && res.count == 3) ? 1 : 0;
}

typedef struct {
    int input_samples;
    P7Trim036 tr;
    int feat_frames, tout;
    int logp_finite;
    uint64_t logp_fnv;
    dec036_t dec;
    char free_text[96];
    int64_t trim_us, logmel_us, acoustic_us, decode_us, infer_us;
    int ok;
} infer036_t;

static void greedy_text036(const float *logp, int tout, char *out, int max_out) {
    int o = 0, prev = 0;
    for (int t = 0; t < tout; ++t) {
        int id = 0; float best = logp[t * 29];
        for (int v = 1; v < 29; ++v) if (logp[t * 29 + v] > best) { best = logp[t * 29 + v]; id = v; }
        if (id != 0 && id != prev && o < max_out - 1) {
            if (id == 1) out[o++] = ' ';
            else if (id == 2) out[o++] = '\'';
            else out[o++] = (char)('a' + (id - 3));
        }
        prev = id;
    }
    out[o] = '\0';
}

static int run_infer036(const int16_t *pcm, int n_in, infer036_t *o) {
    memset(o, 0, sizeof(*o));
    o->input_samples = n_in;
    if (!pcm || n_in <= 0) return -1;
    int64_t t0 = now_us();
    p7trim036::choose_trim(pcm, n_in, &o->tr);
    int64_t t1 = now_us();
    int ns = o->tr.b - o->tr.a;
    if (ns <= 0) return -1;
    int frames = ac3::logmel_16k(pcm + o->tr.a, ns, 0, g_feat, MAX_FEAT);
    int64_t t2 = now_us();
    if (frames <= 0) return -1;
    int tout=-1;

#ifdef OPT
    if(fast){
        opt::Buffers b{g_conv1,g_conv2,g_gfwd,g_grev,nullptr,g_logp};
        tout=opt::forward(g_feat,frames,frames,&tw,&b);
    }
#endif
    int64_t t3 = now_us();
    if (tout <= 0) return -1;
    int finite = 1;
    uint64_t lfnv = fnv_init();
    for (int i = 0; i < tout * 29; ++i) {
        if (!std::isfinite(g_logp[i])) finite = 0;
        lfnv ^= ((const uint8_t*)&g_logp[i])[0]; lfnv *= 0x100000001B3ULL;
        lfnv ^= ((const uint8_t*)&g_logp[i])[1]; lfnv *= 0x100000001B3ULL;
        lfnv ^= ((const uint8_t*)&g_logp[i])[2]; lfnv *= 0x100000001B3ULL;
        lfnv ^= ((const uint8_t*)&g_logp[i])[3]; lfnv *= 0x100000001B3ULL;
    }
    decode_chain036(g_logp, tout, &o->dec);
    int64_t t4 = now_us();
    greedy_text036(g_logp, tout, o->free_text, (int)sizeof(o->free_text));
    o->feat_frames = frames; o->tout = tout; o->logp_finite = finite; o->logp_fnv = lfnv;
    o->trim_us = t1 - t0; o->logmel_us = t2 - t1; o->acoustic_us = t3 - t2; o->decode_us = t4 - t3;
    o->infer_us = t4 - t0;
    o->ok = (o->dec.ok && finite && frames > 0 && tout > 0) ? 1 : 0;
    return o->ok ? 0 : -1;
}

static void print_result_line(const char *tag, int idx, const infer036_t *inf, int64_t post_stop_us) {
    const P7Trim036 *tr = &inf->tr;
    const dec036_t *d = &inf->dec;
    printf("[ES043] %s idx=%d trim_a=%d trim_b=%d trim_samples=%d floor_x1000=%d trigger=%d peak04=%d "
           "peak=%.9g p20=%.9g frames=%d tout=%d coarse_top=%d refined_g1=%d refined_g2=%d refined_g3=%d "
           "formal_source=refined_g1 base=%d margin=%.9g spf=%.9g logp_finite=%d logp_fnv=%016llX "
           "results_fnv=%016llX top32_fnv=%016llX decode_ok=%d trim_us=%lld logmel_us=%lld acoustic_us=%lld "
           "decode_us=%lld infer_us=%lld post_stop_us=%lld yields=%d free_text=\"%s\" check=%s\n",
           tag, idx, tr->a, tr->b, tr->b - tr->a, tr->floor_x1000, tr->trigger, tr->peak04,
           tr->peak, tr->p20, inf->feat_frames, inf->tout, d->coarse_top, d->refined_g1, d->refined_g2, d->refined_g3,
           d->base, d->margin, d->spf, inf->logp_finite, (unsigned long long)inf->logp_fnv,
           (unsigned long long)d->results_fnv, (unsigned long long)d->top32_fnv, d->ok,
           (long long)inf->trim_us, (long long)inf->logmel_us, (long long)inf->acoustic_us,
           (long long)inf->decode_us, (long long)inf->infer_us, (long long)post_stop_us, g_yields,
           inf->free_text, inf->ok ? "OK" : "FAIL");
    printf("[ES043] DETAIL coarse_us=%lld exact_us=%lld decision_us=%lld\n",(long long)d->coarse_us,(long long)d->exact_us,(long long)d->decision_us);
    stats();
    fflush(stdout);
}

static int selftest036(void) {
    const int IN_FRAMES = 72000;
    cap034::make_synth_24k_stereo(g_st24, IN_FRAMES, 0x034C0DEu);
    int n16 = cap034::resample_left(g_st24, IN_FRAMES, g_pcm16, 48000 + 64);
    printf("[ES043] SELF VECTOR synth_24k_stereo seed=0x034C0DE in_frames=%d n16=%d public_non_private_fixed=1\n",
           IN_FRAMES, n16);
    infer036_t inf;
    memset(&inf, 0, sizeof(inf));
    int rc = run_infer036(g_pcm16, n16, &inf);
    print_result_line("SELF_RESULT", 0, &inf, 0);
    int g1 = (inf.dec.refined_g1 == kSelfRefinedG1), coarse = (inf.dec.coarse_top == kSelfCoarseTop);
    int g2 = (inf.dec.refined_g2 == kSelfRefinedG2), g3 = (inf.dec.refined_g3 == kSelfRefinedG3);
    int ok = (rc == 0 && n16 == kSelfN16 && inf.tr.a == 0 && inf.tr.b == kSelfN16 &&
              inf.tr.floor_x1000 == 20 && inf.tr.trigger == 0 && inf.feat_frames == kSelfFrames &&
              inf.tout == kSelfTout && g1 && coarse && g2 && g3 && inf.dec.base == kSelfBase &&
              inf.logp_finite && inf.dec.ok);
    printf("[ES043] SELF CHECK n16=%d/%d trim=[%d,%d)/[0,%d) floor_x1000=%d/20 trigger=%d/0 frames=%d/%d tout=%d/%d "
           "coarse_top=%d/%d refined_g1=%d/%d refined_g2=%d/%d refined_g3=%d/%d base=%d/%d check=%s\n",
           n16, kSelfN16, inf.tr.a, inf.tr.b, kSelfN16, inf.tr.floor_x1000, inf.tr.trigger,
           inf.feat_frames, kSelfFrames, inf.tout, kSelfTout,
           inf.dec.coarse_top, kSelfCoarseTop, inf.dec.refined_g1, kSelfRefinedG1,
           inf.dec.refined_g2, kSelfRefinedG2, inf.dec.refined_g3, kSelfRefinedG3,
           inf.dec.base, kSelfBase, ok ? "OK" : "MISMATCH");
    fflush(stdout);
    return ok ? 0 : -1;
}

/* ---------------- UART0 low-level command/data channel (RX FIFO polling) ---------------- */
static void uart0_rx_reset(void) { uart_ll_rxfifo_rst(g_u0); }
static int uart0_get_byte(int timeout_ms) {
    int64_t end = (timeout_ms >= 0) ? (now_us() + (int64_t)timeout_ms * 1000) : 0;
    for (;;) {
        if (uart_ll_get_rxfifo_len(g_u0) > 0) {
            uint8_t ch = 0;
            uart_ll_read_rxfifo(g_u0, &ch, 1);
            return (int)ch;
        }
        if (timeout_ms >= 0 && now_us() >= end) return -1;
        vTaskDelay(1);
    }
}
static int uart0_read_line(char *out, int max_len, int timeout_ms) {
    int o = 0;
    for (;;) {
        int c = uart0_get_byte(timeout_ms);
        if (c < 0) { out[o] = '\0'; return -1; }
        if(c=='!'||c=='^'||c=='~'){out[0]=(char)c;out[1]=0;return 1;}
        if (c == '\r') continue;
        if (c == '\n') { out[o] = '\0'; return o; }
        if (o < max_len - 1) out[o++] = (char)c; else out[0]='?';
    }
}
static int uart0_read_bytes(uint8_t *dst, int n, int timeout_ms) {
    int got = 0, since_yield = 0;
    int64_t end = now_us() + (int64_t)timeout_ms * 1000;
    while (got < n) {
        uint32_t avail = uart_ll_get_rxfifo_len(g_u0);
        if (avail > 0) {
            int want = n - got;
            if ((uint32_t)want > avail) want = (int)avail;
            uart_ll_read_rxfifo(g_u0, dst + got, (uint32_t)want);
            got += want;
            since_yield += want;
            if (since_yield >= 1024) { since_yield = 0; vTaskDelay(1); }
        } else {
            if (now_us() >= end) break;
            vTaskDelay(1);
        }
    }
    return got;
}

#include "device.inc"
extern "C" void app_main(void) {
    printf("\n\n[ES043] ===== 043 dialog F80000 gate43 warm43 =====\n");
    printf("[ES043] reset_reason=%d\n", (int)esp_reset_reason());
    g_u0 = UART_LL_GET_HW(0);
    size_t wbytes = (size_t)(f80_bin_end - f80_bin_start);
    uint64_t wfnv = fnv_bytes(fnv_init(), f80_bin_start, wbytes);
    int magic_ok = (wbytes >= 4) && memcmp(f80_bin_start, "X1W1", 4) == 0;
    printf("[ES043] WEIGHTS file=f80.bin bytes=%u/%u fnv=%016llX/%016llX magic=%d expected_sha256=97130605...\n",
           (unsigned)wbytes, (unsigned)kWeightsBytes, (unsigned long long)wfnv, (unsigned long long)kWeightsFnv, magic_ok);
    fflush(stdout);
    if (wbytes != kWeightsBytes || wfnv != kWeightsFnv || !magic_ok) g_fail++;
    int ok = 0;
    g_x = (int16_t *)alloc_work((size_t)MAX_OUT * 29 * sizeof(int16_t), "x_q8", &ok); if (!ok) g_fail++;
    g_stay = (int16_t *)alloc_work((size_t)MAX_OUT * 29 * sizeof(int16_t), "stay_q8", &ok); if (!ok) g_fail++;
    g_xt = (int16_t *)alloc_work((size_t)MAX_OUT * 29 * sizeof(int16_t), "xt_q8", &ok); if (!ok) g_fail++;
    g_st = (int16_t *)alloc_work((size_t)MAX_OUT * 29 * sizeof(int16_t), "st_q8", &ok); if (!ok) g_fail++;
    g_q12 = (int32_t *)alloc_work((size_t)MAX_OUT * 29 * sizeof(int32_t), "q12_int32", &ok); if (!ok) g_fail++;
    g_pcm = (int16_t *)alloc_work((size_t)MAX_SAMPLES * sizeof(int16_t), "pcm16k_ram", &ok); if (!ok) g_fail++;
    g_st24 = (int16_t *)alloc_work((size_t)108000 * 2 * sizeof(int16_t), "stereo24k_4_5s", &ok); if (!ok) g_fail++;
    g_pcm16 = (int16_t *)alloc_work((size_t)100000 * sizeof(int16_t), "pcm16_capture", &ok); if (!ok) g_fail++;
    g_feat = (float *)alloc_work((size_t)MAX_FEAT * 40 * sizeof(float), "feat", &ok); if (!ok) g_fail++;
    g_conv1 = (float *)alloc_work((size_t)64 * MAX_OUT * sizeof(float), "conv1", &ok); if (!ok) g_fail++;
    g_conv2 = (float *)alloc_work((size_t)96 * MAX_OUT * sizeof(float), "conv2", &ok); if (!ok) g_fail++;
    g_gfwd = (float *)alloc_work((size_t)MAX_OUT * 64 * sizeof(float), "gru_fwd", &ok); if (!ok) g_fail++;
    g_grev = (float *)alloc_work((size_t)MAX_OUT * 64 * sizeof(float), "gru_rev", &ok); if (!ok) g_fail++;
    g_logp = (float *)alloc_work((size_t)MAX_OUT * 29 * sizeof(float), "logp", &ok); if (!ok) g_fail++;
    g_wcopy = (uint8_t *)alloc_work(wbytes, "weights_ram_copy", &ok); if (!ok) g_fail++;
    printf("[ES043] MEM after alloc internal_free=%u internal_largest=%u spiram_free=%u spiram_largest=%u\n",
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
           (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL),
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
           (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM));
    fflush(stdout);
    if (g_fail) {
        printf("[ES043] RESULT FAIL fail=%d reason=weights_or_alloc\n", g_fail);
        fflush(stdout);
        while (1) vTaskDelay(pdMS_TO_TICKS(2000));
    }
    memcpy(g_wcopy, f80_bin_start, wbytes);
    ac::acoustic_init(); ac3::acoustic_init();

#ifdef OPT
    if(!opt::bind_weights(g_wcopy,wbytes,&tw))return;
    opt::set_yield_hook(ac_yield);
    fast=true;
    if(selftest036())return;
#endif
    printf("[ES043] SELF PASS\n");
    int rc=run_dialog();
    if (rc != 0) g_fail++;
    printf("[ES043] RESULT %s fail=%d\n", g_fail == 0 ? "PASS" : "FAIL", g_fail);
    fflush(stdout);
    while (1) vTaskDelay(pdMS_TO_TICKS(2000));
}
