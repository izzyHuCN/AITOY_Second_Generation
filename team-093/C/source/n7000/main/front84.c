#include "front84.h"
#include <math.h>
#include <string.h>
void front84_init(front84_t *s){
    if(s)memset(s,0,sizeof(*s));
}
int front84_quiet(const front84_t *s){
    return s && s->n>=FRONT84_LIMIT && !s->start && s->possible<3 && s->strong<2;
}
int front84_push(front84_t *s,const int16_t *block320){
    if(!s||!block320||s->end||s->n>=FRONT84_LIMIT)return -1;
    /* Low-frequency rejection is confined to activity measurements. */
    float base=s->n?s->base:(float)block320[0],sum=0.f;
    int64_t power=0;
    for(int i=0;i<320;++i){
        int v=block320[i];power+=v*v;
        float a=(float)v-base;
        base+=0.075f*a;
        sum+=a*a;
    }
    s->base=base;
    float v=sqrtf(sum*(1.f/320.f));
    float rms=sqrtf((float)power*(1.f/320.f));
    if(rms>s->peak)s->peak=rms;
    int n=++s->n;
    /* Never extend a weak clean reading beyond the established 083 endpoint. */
    s->raw_recent=((s->raw_recent<<1)|(unsigned)(rms>0.020f*32768.f))&1023u;
    if(!s->raw_voice){
        unsigned bits=s->raw_recent,ones=0;
        for(;bits;bits&=bits-1u)++ones;
        if(ones>=4u)s->raw_voice=1;
    }
    if(s->raw_voice && rms>=0.006f*32768.f)s->raw_last=(unsigned)n;
    if(n<=16){
        int k=n-1;
        for(;k>0&&s->initial[k-1]>v;--k)s->initial[k]=s->initial[k-1];
        s->initial[k]=v;
        s->floor=s->initial[(n-1)/5];
    }else if(v<s->floor)s->floor+=.25f*(v-s->floor);
    else if(!s->start && v<1.7f*s->floor+12.f)s->floor+=.014f*(v-s->floor);
    float f=s->floor;
    int maybe=v>28.f && (v>1.85f*f||v>285.f);
    int voice=v>55.f && (v>2.65f*f||v>485.f);
    int keep=v>32.f && (v>1.92f*f||v>240.f);
    if(maybe)++s->possible;
    if(voice)++s->strong;
    if(voice){if(s->consecutive<12)s->consecutive+=2;}
    else if(s->consecutive>0)--s->consecutive;
    if(!s->start && s->consecutive>=9)s->start=n;
    if(s->start && keep){s->last=n;++s->active;}
    /* Preserve mid-sentence hesitation. Sparse activity cannot end the recording. */
    int tail=s->active>=28?50:51;
    if(s->peak>=1200.f && s->start && s->last && s->active>=8 && n-s->last>=tail)s->end=1;
    if(s->raw_last && (unsigned)n-s->raw_last>=55u && s->start)s->end=1;
    if(n==FRONT84_LIMIT&&!s->end)s->end=front84_quiet(s)?2:3;
    return s->end;
}
