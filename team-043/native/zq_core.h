/* ZQ Q12 fixed-point single-row CTC scorer. Same call signatures and result
 * structs as 013/ZCode-B/core/zd_core.h (ZdResult/ZdConfig reused verbatim);
 * symbols are prefixed zq_ so exact, lut and fixed can be linked and timed in
 * one binary. No heap, no filesystem, no silent truncation. */
#ifndef ZQ_CORE_H
#define ZQ_CORE_H

#include <stddef.h>
#include <stdint.h>
#include "zd_core.h"

#ifdef __cplusplus
extern "C" {
#endif

#define ZQ_MAX_FRAMES 801
#define ZQ_MAX_LABEL 64
#define ZQ_SCALE 4096
#define ZQ_MIN_LOGPROB (-200.0f)
#define ZQ_NEG (-1000000000)
#define ZQ_OK 0
#define ZQ_ERR_ARGS (-1)
#define ZQ_ERR_TOO_LONG (-2)
#define ZQ_ERR_INPUT (-3)

typedef struct ZqEngine {
    const int32_t* ids;
    const uint32_t* offsets;
    const uint8_t* intents;
    const uint16_t* repeats;
    int n_labels;
    int vocab;
    int max_label_len;
    int initialized;
    int16_t table[2049];
    int32_t alpha[2 * ZQ_MAX_LABEL + 1];
    int32_t beta[2 * ZQ_MAX_LABEL + 1];
    ZdStats stats;
} ZqEngine;

/* Workspace is not required (rolling rows live in the struct); returns 0.
 * Signature mirrors zd_workspace_bytes so callers keep the same sequence. */
size_t zq_workspace_bytes(int n_labels, int max_label_len, int chunk);

/* Same contract as zd_init: validates dictionary and config, no allocation.
 * max_label_len > 64, illegal ids/intents or bad offsets return -1 explicitly. */
int zq_init(ZqEngine* e, const int32_t* ids, const uint32_t* offsets,
            const uint8_t* intents, const uint16_t* repeats,
            int n_labels, int vocab, int max_label_len,
            void* workspace, size_t workspace_bytes, const ZdConfig* cfg);

void zq_reset(ZqEngine* e);

/* Convert float logp [T,V] to Q12 with validation. Returns 0 or ZQ_ERR_INPUT
 * when any value is non-finite or outside [-200, 0]. */
int zq_convert(const float* logp, int T, int V, int32_t* q12);

/* Core scoring only: fills raw_out[n_labels] with raw logP (Q12/S -> float,
 * -INFINITY for infeasible). Returns 0 / ZQ_ERR_ARGS / ZQ_ERR_TOO_LONG /
 * ZQ_ERR_INPUT. */
int zq_score_all(ZqEngine* e, const int32_t* q12, int T, int V, float* raw_out);

/* Ranking only: top3 and intent aggregation identical to zd finish_result. */
int zq_rank(ZqEngine* e, const float* raw_out, ZdResult* out);

/* Full single-call path (same role as zd_process): scoring + top3 + intents
 * with a single rolling row (no scores array). */
int zq_process(ZqEngine* e, const int32_t* q12, int T, int V, ZdResult* out);

#ifdef __cplusplus
}
#endif
#endif
