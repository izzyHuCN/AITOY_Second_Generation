#ifndef AITOY_FRONT84_H
#define AITOY_FRONT84_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#define FRONT84_SAMPLES 320
#define FRONT84_LIMIT 300
typedef struct {
    int n, last, start, active, strong, possible, end, consecutive;
    float base, floor, peak;
    float initial[16];
    unsigned raw_recent, raw_voice, raw_last;
} front84_t;
void front84_init(front84_t *s);
/* Exactly 320 new samples of signed 16-bit mono PCM at 16 kHz.
 * 0 continue, 1 endpoint, 2 quiet timeout, 3 retain full window, <0 error. */
int front84_push(front84_t *s, const int16_t *block320);
int front84_quiet(const front84_t *s);
#ifdef __cplusplus
}
#endif
#endif
