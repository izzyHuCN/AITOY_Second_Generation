/* 028 ZCode-D: Q8 relaxed-CTC coarse screening port of Q/fast.cpp (one state per char,
 * blank and repeats share the state), plus stable top-K selection and float->Q8 conversion. */
#ifndef COARSE8_H
#define COARSE8_H

#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

#define COARSE8_NEG (-1000000000)
#define COARSE8_MAX_T 801
#define COARSE8_MAX_LEN 64
#define COARSE8_VOCAB 29
#define COARSE8_MAX_K 32

typedef void (*coarse8_yield_fn)(void *ctx);

/* Relaxed CTC single-state scores in Q8 (int16 x/stay per frame/symbol, int32 accumulation).
 * Same recurrence as Q/fast.cpp shortlist(). Returns 0, or negative on invalid input.
 * If yfn != NULL, calls yfn(yctx) after every yield_every labels (for task-WDT feeding). */
int coarse8_scores(const int16_t *x, const int16_t *stay, int T,
                   const uint8_t *labels, const uint32_t *offsets, int n_labels,
                   int32_t *scores_out, int yield_every, coarse8_yield_fn yfn,
                   void *yctx, int *yields_done_out);

/* float logp [T*29] -> Q8 x and stay (int16), same formula as Q/screen27.py pack():
 *   x    = clip(rint(logp*256), -32767, 0)
 *   stay = clip(rint(logaddexp(logp, logp[:, :1])*256), -32767, 0)
 * logadd is computed as max + log1pf(expf(-|a-b|)) in float. */
void coarse8_convert(const float *logp, int T, int16_t *x, int16_t *stay);

/* Stable top-K: s[i] = scores[i]/len[i] (double), masked to -inf when len+repeats > T.
 * Order descending s, ties keep lower index first (numpy argsort(-s, kind="stable")[:K]).
 * Returns number of slots filled (K when n_labels >= K). */
int coarse8_select(const int32_t *scores, const uint32_t *offsets,
                   const uint16_t *repeats, int n_labels, int T, int K,
                   int32_t *top_idx_out);

#ifdef __cplusplus
}
#endif
#endif
