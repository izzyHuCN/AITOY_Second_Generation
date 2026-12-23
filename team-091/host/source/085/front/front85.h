#ifndef AITOY_FRONT85_H
#define AITOY_FRONT85_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* For a complete 16k i16 mono capture WITHOUT a front84 start/last only.
 * Replaces (not ORs with) the old timeout quiet decision. 1 skip, 0 keep.
 * Incomplete input is never skipped. No PCM modification or allocation.
 * Optional diagnostics, band pairs [difference, demeaned] in each group:
 * peak active count over 12 frames, total active, first peak end (1-based
 * 20-ms frame index; zero if absent), reserved x2. */
int detail85(const int16_t *pcm, int n, int values[8]);
int quiet85(const int16_t *pcm, int n);
#ifdef __cplusplus
}
#endif
#endif
