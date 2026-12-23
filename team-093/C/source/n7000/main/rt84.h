#pragma once
#include <stdint.h>
#include <stddef.h>
#include "tinyasr.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct {
    int mode,vad,tasks,reused;
    unsigned maxwait_us,cache_bytes;
    int64_t mark[4],ahead_us;
    int samples,old_quiet,test_quiet,staged,hot,quietdiag[8];
    int64_t stage_us[4];
    int diagnostic;
    int top91[3],scores91[3],bytes91;
    int64_t rank91_us,ready92;
    int requested92,applied92,visits92,fallback92;
    struct { int kind,a,b,frames; int64_t work_us,reset_us; } discarded[8];
    int drops91;
    uint32_t hash[18],sub[4];
} Trace84;
extern Trace84 trace84;
int worker84_start(void);
unsigned worker84_stack(void);
void pair84(tasr_job_fn fn,void *ctx,int n);
int set84(int mode,const uint8_t *model,const uint8_t *lm);
void stage84(int stage);
const uint8_t *hot84(const uint8_t *p,size_t n);
const uint8_t *lm84(const uint8_t *lm);
void ahead84_start(const uint8_t *model,const int16_t *pcm);
void ahead84_feed(int samples);
void ahead84_stop(void);
#ifdef __cplusplus
}
#endif
