/* Compute raw log-mels that cannot be affected by a future sample. This cache
   never contains normalized features. It is strictly local to one live utterance. */
#ifdef ESP_PLATFORM
#include "esp_heap_caps.h"
#include "mbedtls/platform_util.h"
#define WIPE84 mbedtls_platform_zeroize
#else
#define WIPE84 SecureZeroMemory
#endif
extern int64_t clock83(void);
static struct {
    tasr_nemo_t m;
    float mel[1024];
    int ready,seen;
    const int16_t *pcm;
    float *raw;
} ahead;
void ahead84_stop(void){
    if(ahead.raw){
        WIPE84(ahead.raw,601*NMEL*sizeof(float));
        free(ahead.raw);
    }
    WIPE84(&ahead,sizeof ahead);
}
void ahead84_start(const uint8_t *blob,const int16_t *pcm){
    ahead84_stop();
    if(!blob||!pcm)return;
    tasr_nemo_t *m=&ahead.m;
    // Only the pinned TNM1 layout is accepted by init(). Duplicate the
    // immutable STFT/mel initialization so no inference hooks are live at capture.
    m->window=(const float*)(blob+64);
    const float *fb=m->window+WIN;
    m->mel_w=ahead.mel;
    int off=0;
    for(int j=0;j<NMEL;j++){
        int s=-1,e=-1;
        for(int b=0;b<NBIN;b++)if(fb[b*NMEL+j]!=0.f){if(s<0)s=b;e=b;}
        m->mel_start[j]=(s<0?0:s);
        m->mel_len[j]=s<0?0:e-s+1;
        if(off+m->mel_len[j]>1024)return;
        for(int b=0;b<m->mel_len[j];b++)m->mel_w[off++]=fb[(m->mel_start[j]+b)*NMEL+j];
    }
    for(int i=0;i<256;i++){
        m->tw_re[i]=(float)cos(-2.0*M_PI*i/512);
        m->tw_im[i]=(float)sin(-2.0*M_PI*i/512);
        int r=0;for(int b=0;b<8;b++)r|=((i>>b)&1)<<(7-b);
        m->bitrev[i]=(int16_t)r;
    }
#ifdef ESP_PLATFORM
    ahead.raw=(float*)heap_caps_aligned_alloc(16,601*NMEL*sizeof(float),MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
#else
    ahead.raw=(float*)malloc(601*NMEL*sizeof(float));
#endif
    ahead.pcm=pcm;
}
void ahead84_feed(int samples){
    if(!ahead.raw||samples<200||samples<=ahead.seen||samples>96000)return;
    int end=1+(samples-200)/HOP;
    if(end<=ahead.ready)return;
    int64_t start=clock83();
    nfeat_t fj={&ahead.m,ahead.pcm,samples,ahead.raw};
    end=end>ahead.ready+2?ahead.ready+2:end;
    nfeat_job(&fj,ahead.ready,end,0);
    ahead.ready=end; ahead.seen=samples;
    trace84.ahead_us+=clock83()-start;
}
static int ahead84_finish(nfeat_t *j,int T){
    if(!ahead.raw||T<=5||!ahead.pcm)return 0;
    uintptr_t begin=(uintptr_t)ahead.pcm,at=(uintptr_t)j->pcm;
    if(at<begin||at-begin>192000||(at-begin)%(HOP*sizeof(int16_t)))return 0;
    int offset=(int)((at-begin)/(HOP*sizeof(int16_t)));
    // First two rows can see samples before the crop, last two may depend
    // on discarded samples or on zero padding, so always recompute them.
    int end=T-2;
    if(end+offset>ahead.ready)end=ahead.ready-offset;
    if(end<=2)return 0;
    nfeat_job(j,0,2,0);
    memcpy(j->F+2*NMEL,ahead.raw+(offset+2)*NMEL,(size_t)(end-2)*NMEL*sizeof(float));
    nfeat_job(j,end,T,0);
    trace84.reused=end-2;
    return 1;
}
