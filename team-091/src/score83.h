#ifndef AITOY_SCORE83_H
#define AITOY_SCORE83_H
#ifdef __cplusplus
extern "C" {
#endif
#define SCORE83_BYTES 65536
#define SCORE83_MAX_FRAMES 152
#define SCORE83_WIDTH 1025
typedef struct { int id; float score; } score83_item;
/* Input: contiguous row-major raw logits, last column is blank. Scratch 4-byte aligned.
 * Success: 0, dateset ids 1..1000 in descending whole-sequence log likelihood.
 * Unused entries: {0,0}. Failure: negative, ignore all outputs. No implicit microphone access. */
int score83(const float *logits, int frames, score83_item out[3], void *scratch);
#ifdef ESP_PLATFORM
int cancelled83(void);
#endif
#ifdef __cplusplus
}
#endif
#endif
