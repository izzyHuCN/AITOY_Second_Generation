#pragma once
/* 093-A per-chunk diagnostics. Additive only: no field of Trace84 moves and
   no inference result depends on anything declared here. Every stamp uses the
   monotonic clock83(); nothing is printed inside a hot loop. */
#include <stdint.h>
#ifdef ESP_PLATFORM
#define T93_API
#else
#define T93_API __declspec(dllexport)
#endif
/* Build-time defaults of the two interventions; 0 keeps the 092 baseline path.
   Override with -DT93_EARLY_DEFAULT=1 / -DT93_WAKE_DEFAULT=1, or call t93_switch(). */
#ifndef T93_EARLY_DEFAULT
#define T93_EARLY_DEFAULT 0
#endif
#ifndef T93_WAKE_DEFAULT
#define T93_WAKE_DEFAULT 0
#endif
#define T93_BLOCKS 24
#define T93_FIELDS 16
#define T93_HEAD 16
typedef struct {
    int32_t index, rows;          /* first encoder frame, rows in the chunk */
    int32_t span_a, span_b;       /* span whose feed completed the chunk */
    int32_t kind;                 /* 0 provisional prefix, 1 trial tail, 2 final */
    int32_t reason;               /* 0 none, 1 start moved, 2 end shrank, 3 trial rejected */
    int64_t ready_us;             /* capture task published the completing span */
    int64_t submit_us;            /* inference task started that feed */
    int64_t wait_us;              /* pull88/accept89 wait charged to this chunk */
    int64_t xfer_us;              /* ring copy */
    int64_t front_us;             /* mel + conv0 + im2col + conv2 + sub */
    int64_t enc_us;               /* encoder layers */
    int64_t dec_us;               /* head emit + decoder step */
    int64_t sync_us;              /* worker join wait */
    int64_t done_us;              /* chunk finished encoding */
    int64_t avail_us;             /* result accepted (final arbitration passed) */
} t93_block;
typedef struct {
    int32_t blocks, spans, early_commits, wakeups, resets;
    int32_t disc_blocks;
    int64_t disc_us;
    int64_t epoch_us, capture_us;
    int64_t acc_wait_us, acc_xfer_us, acc_front_us, acc_sync_us;
    int64_t cur_ready_us, cur_submit_us;
    int32_t cur_a, cur_b, cur_kind, cur_open;
    t93_block blk[T93_BLOCKS];
} Trace93;
#ifdef __cplusplus
extern "C" {
#endif
extern Trace93 trace93;
extern int t93_early, t93_wake;
T93_API void t93_reset(void);
T93_API void t93_span(int a, int b, int kind, int64_t ready_us, int64_t submit_us);
T93_API void t93_add_wait(int64_t us);
T93_API void t93_add_xfer(int64_t us);
T93_API void t93_add_front(int64_t us);
T93_API void t93_add_sync(int64_t us);
T93_API void t93_chunk(int first, int rows, int64_t total_us, int64_t enc_us, int64_t dec_us, int64_t done_us);
T93_API void t93_invalidate(int reason);
T93_API void t93_avail(int64_t us);
T93_API void t93_switch(int early, int wake);
T93_API int t93_dump(int i, int64_t *out, int n);
T93_API int t93_head(int64_t *out, int n);
#ifdef __cplusplus
}
#endif
