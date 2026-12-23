#pragma once
#include "score83.h"
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#define MODEL83_BYTES 7705504
#define LM83_BYTES 1288852
typedef struct {
 char text[4096],greedy[4096];
 int frames,count;
 score83_item item[3];
 int64_t asr_us,rank_us;
} result83;
int infer83(const uint8_t *model,const uint8_t *lm,const int16_t *pcm,int n,result83 *out);
int cancelled83(void);
int64_t clock83(void);
#ifdef __cplusplus
}
#endif
