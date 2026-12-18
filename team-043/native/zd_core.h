/* ZD exact single-utterance CTC decoder. C ABI; no filesystem, no heap. */
#ifndef ZD_CORE_H
#define ZD_CORE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define ZD_MAX_FRAMES 801  /* 8 s at 10 ms stride; longer input is rejected explicitly */

typedef struct ZdCandidate {
    int index;
    float norm;
    float raw;
} ZdCandidate;

typedef struct ZdResult {
    int count;
    ZdCandidate top3[3];
    int intent_count;
    int intent_top3[3];
    int intent_best_index[3];
    float intent_best_norm[3];
} ZdResult;

typedef struct ZdConfig {
    int chunk;                 /* 8 or 16 */
    int approx_logadd;         /* 0 = exact exp/log, 1 = table */
    const float* logadd_table; /* required if approx_logadd != 0 */
    int logadd_entries;        /* >= 2 */
    void (*emit)(void* ctx, int index, float raw); /* optional streaming callback */
    void* emit_ctx;
} ZdConfig;

typedef struct ZdStats {
    uint64_t alpha_cells;
    uint64_t full_cells;
    uint64_t logadd_calls;
    int chunks;
} ZdStats;

/* Caller allocates this on stack/static; fields are internal. */
typedef struct ZdEngine {
    const int32_t* ids;
    const uint32_t* offsets;
    const uint8_t* intents;
    const uint16_t* repeats;
    int n_labels;
    int vocab;
    int max_label_len;
    int chunk;
    int approx;
    const float* table;
    int table_n;
    void (*emit)(void*, int, float);
    void* emit_ctx;
    unsigned char* ws;
    size_t ws_bytes;
    int initialized;
    float* a;
    float* b;
    int32_t* state_ids;
    uint8_t* allow;
    ZdStats stats;
} ZdEngine;

/* Required caller workspace length for one engine; 0 on invalid args. */
size_t zd_workspace_bytes(int n_labels, int max_label_len, int chunk);

/* Fill a table of n entries over d in [0,16] for logadd approximation. */
void zd_fill_logadd_table(float* table, int n);

/* Initialize using caller-owned dictionary and workspace. No allocation. */
int zd_init(ZdEngine* e, const int32_t* ids, const uint32_t* offsets,
            const uint8_t* intents, const uint16_t* repeats,
            int n_labels, int vocab, int max_label_len,
            void* workspace, size_t workspace_bytes, const ZdConfig* cfg);

/* Reset transient workspace/state; dictionary pointers are retained. */
void zd_reset(ZdEngine* e);

/* Process one logp [T,V]; resets online state internally. Returns 0/-1. */
int zd_process(ZdEngine* e, const float* logp, int T, int V, ZdResult* out);

#ifdef __cplusplus
}
#endif
#endif
