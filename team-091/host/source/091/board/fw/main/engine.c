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
extern int rank91bytes(void);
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
    int ret=0;
    if(greedy83(m,logits,nf,out->greedy,sizeof(out->greedy)))return -6;
    out->frames=nf;
    int64_t t1=clock83();
    for(int j=0;j<4;j++)trace84.mark[j]-=t0;
    out->asr_us=t1-t0;
    tasr_decoder_free(d);tasr_lm_free(l);tasr_nemo_free(m);
    check83();
    void *work=alloc83(SCORE83_BYTES,1);
    ret=score83(logits,nf,out->item,work);
    if(ret)return -7;
    while(out->count<3&&out->item[out->count].id)out->count++;
    out->rank_us=clock83()-t1;
    check83();
    int64_t start91=clock83();
    ret=rank91(logits,nf,trace84.top91,trace84.scores91);
    trace84.rank91_us=clock83()-start91;
    trace84.bytes91=rank91bytes();
    check83();
    if(ret)return -13;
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
    if(ret)WIPE(out,sizeof(*out));
    return ret;
}
