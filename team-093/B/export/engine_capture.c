#include "engine.h"
#include "rt84.h"
#include "tinyasr.h"
#include "tinyasr_lm.h"
#include "tasr_nemo.h"
#include <stdlib.h>
#include <string.h>
#include <setjmp.h>
#ifdef ESP_PLATFORM
#include "esp_heap_caps.h"
#include "mbedtls/platform_util.h"
#define WIPE mbedtls_platform_zeroize
#define HOT (MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT)
#define COLD (MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT)
#else
#define WIPE SecureZeroMemory
#endif
int greedy83(const tasr_nemo_t*,const float*,int,char*,int);
static float saved93[152*1025];
static int saved93_frames;
__declspec(dllexport) float *last93(void){return saved93;}
__declspec(dllexport) int last93frames(void){return saved93_frames;}

/* Allocation and cancellation on the owner only. pair84 always joins
   before a new check or restart. Unwind safely for allocation sites that
   dereference the allocation without checking for out-of-memory. All
   jump targets and stack frames discarded by longjmp are C, no C++ RAII. */
static jmp_buf escape83;
static struct {void *p;size_t bytes;} mem[192];
static int count;
static void check83(void){if(cancelled83())longjmp(escape83,1);}
static void parallel83(tasr_job_fn fn,void *ctx,int n){
    check83();pair84(fn,ctx,n);check83();
}
static void *alloc83(size_t bytes,int kind){
    check83();
    if(count>=192||bytes>8*1024*1024)longjmp(escape83,2);
    size_t n=(bytes+31)&~(size_t)15;
    void *p=NULL;
#ifdef ESP_PLATFORM
    if(kind && heap_caps_get_free_size(HOT)>n+49152)p=heap_caps_aligned_alloc(16,n,HOT);
    if(kind==85&&p)trace84.hot+=(int)bytes;
    if(!p)p=heap_caps_aligned_alloc(16,n,COLD);
#else
    p=malloc(n);
    if(kind==85&&p)trace84.hot+=(int)bytes;
#endif
    if(!p)longjmp(escape83,2);
    mem[count].p=p;mem[count].bytes=n;count++;
    memset(p,0,n);return p;
}
static void release83(int i){
    WIPE(mem[i].p,mem[i].bytes);
    free(mem[i].p);
    count--;mem[i]=mem[count];mem[count].p=NULL;mem[count].bytes=0;
}
static void free83(void *p){
    if(!p)return;
    for(int i=count-1;i>=0;i--)if(mem[i].p==p){release83(i);return;}
    longjmp(escape83,3);
}
extern int rank91(const float*,int,int*,int*);
extern int tighter91(const float*,int,int*,int*);
extern int rank91bytes(void);
#ifndef ESP_PLATFORM
// Test-only fault injection and full search.
extern int exhaustive91(const float*,int,int*,int*);
static int fault92;
__declspec(dllexport) void inject92(int f){fault92=f;}
#endif
static int sane92(int visits){
    if(visits<1||visits>5000)return 0;
    for(int i=0;i<3;i++){
        const int id=trace84.top91[i];
        if(!id)continue; // short inputs may have fewer than three feasible paths
        if(id<1||id>5000||trace84.scores91[i]>100)return 0;
        if(i&&(!trace84.top91[i-1]||trace84.scores91[i]>trace84.scores91[i-1]))return 0;
        for(int j=0;j<i;j++)if(id==trace84.top91[j])return 0;
    }
    return 1;
}
#include "stream_engine89.inc"
static int run83(const uint8_t *model,const uint8_t *lm,const int16_t *pcm,int n,result83 *out){
    int64_t t0=clock83();
    tasr_nemo_t *m=tasr_nemo_load(model,MODEL83_BYTES);
    tasr_lm_t *l=tasr_lm_load(lm84(lm),LM83_BYTES);
    if(!m||!l)return -4;
    tasr_decoder_t *d=tasr_decoder_create(l,1025,4,6,tasr_lm_weight(l,.3f),tasr_lm_bonus(l,.5f));
    if(!d)return -5;
    float *logits=(float*)alloc83(76*1025*sizeof(float),0);
    stage84(0);
    int nf=stream88(m,d,pcm,n,out,logits);
    if(nf<1)return nf;
    if(greedy83(m,logits,nf,out->greedy,sizeof(out->greedy)))return -6;
    out->frames=nf;
    if(nf>152)return -6;
    memcpy(saved93,logits,nf*1025*sizeof(float));saved93_frames=nf;
    int64_t t1=clock83();
    for(int j=0;j<4;j++)trace84.mark[j]-=t0;
    out->asr_us=t1-t0;
    tasr_decoder_free(d);tasr_lm_free(l);tasr_nemo_free(m);
    check83();
    const int64_t start92=clock83();
    int*ids=trace84.top91,*scores=trace84.scores91;
    int tight=trace84.requested92 && nf>=24;
    int visits;
#ifndef ESP_PLATFORM
    if(fault92==2)visits=exhaustive91(logits,nf,ids,scores);
    else
#endif
    visits=tight?tighter91(logits,nf,ids,scores):rank91(logits,nf,ids,scores);
#ifndef ESP_PLATFORM
    if(tight&&fault92==1)visits=-5;
#endif
    if(visits==-3)return -1; // cancellation must never trigger a second pass
    if(tight&&(visits==-5||(visits>=0&&(!sane92(visits)||!ids[2])))){
        check83();
        trace84.fallback92=1;
        tight=0;
        visits=rank91(logits,nf,ids,scores);
    }
    if(visits==-3)return -1;
    if(!sane92(visits))return -7;
    trace84.applied92=tight;
    trace84.visits92=visits;
    trace84.bytes91=rank91bytes();
    for(int i=0;i<3&&ids[i];i++){
        out->item[i].id=ids[i];out->item[i].score=scores[i]/1e6f;
        out->count++;
    }
    trace84.ready92=clock83();
    out->rank_us=trace84.rank91_us=trace84.ready92-start92;
    check83();
    return 0;
}
int infer83(const uint8_t *model,const uint8_t *lm,const int16_t *pcm,int n,result83 *out){
    if(!out)return -8;
    WIPE(out,sizeof(*out));
    if(!pcm||!model||!lm||n<400||n>96000||count)return -8;
    tasr_alloc=alloc83;tasr_free=free83;tasr_parallel=parallel83;
    int jump=setjmp(escape83);
    int ret=jump?-jump:run83(model,lm,pcm,n,out);
    while(count)release83(count-1);
    WIPE(&escape83,sizeof(escape83));
    if(ret){
        WIPE(out,sizeof(*out));
        WIPE(trace84.top91,sizeof(trace84.top91));
        WIPE(trace84.scores91,sizeof(trace84.scores91));
    }
    return ret;
}
