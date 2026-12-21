// Experimental host-only instrumentation. Return value is visited count, not status.
/* Whole-sequence CTC. No ASR rewriting, dictionary substitution or reply decision. */
#include "score83.h"
#include <stdint.h>
#include <string.h>
#include <math.h>
#include "rank91bank.h"
#define BAD83 (-1.e30f)
#ifdef ESP_PLATFORM
#define HALT83() (cancelled83()!=0)
#else
#define HALT83() 0
#endif
typedef struct { float bound; int idx; } Entry83;
typedef struct {
    float mass[1025],tilt[1025],cost[1025],prob[1025],peak[152],ln[152];
    union {Entry83 order[5000];float ends[1024];};
    int visits; float spans[1024];
} Work83;
typedef char Check83[(sizeof(Work83)<=65536)?1:-1];
static inline int ok83(float x){
    uint32_t bits; memcpy(&bits,&x,4); return (bits&0x7f800000u)!=0x7f800000u;
}
static inline float lut83(const float *table,float d){
    float v=d*64.f;int k=(int)v;
    return table[k]+(v-(float)k)*(table[k+1]-table[k]);
}
static inline float plus83(float x,float y){
    float m=x>y?x:y,d=fabsf(x-y);
    return d>=14.f?m:m+lut83(soft83,d);
}
static inline void down83(Entry83 *a,int i,int n){
    Entry83 x=a[i];
    for(int j=2*i+1;j<n;j=2*i+1){
        if(j+1<n && a[j].bound<a[j+1].bound)++j;
        if(a[j].bound<=x.bound)break;
        a[i]=a[j];i=j;
    }
    a[i]=x;
}
static float eval83(const float *z,int frames,Work83 *w,int k){
    int base=starts83[k],len=starts83[k+1]-base;
    if(frames<len)return BAD83;
    float dp[2*MAX83+1];dp[0]=0;
    for(int i=1;i<=2*len;++i)dp[i]=BAD83;
    for(int t=0;t<frames;++t,z+=1025){
        float m=w->peak[t],u=w->ln[t],blank=(z[1024]-m)-u;
        int hi=t+1<len?t+1:len;
        for(int i=hi-1;i>=0;--i){
            int j=2*i+1,tok=labels83[base+i];
            dp[j+1]=plus83(dp[j+1],dp[j])+blank;
            float a=plus83(dp[j],dp[j-1]);
            if(i && tok!=labels83[base+i-1])a=plus83(a,dp[j-2]);
            dp[j]=a+((z[tok]-m)-u);
        }
        dp[0]+=blank;
    }
    return plus83(dp[2*len],dp[2*len-1]);
}
static int apply91(const float *logits,int frames,score83_item out[3],void *scratch,int prune91){
    if(!out||!scratch||!logits||((uintptr_t)scratch&3u)||frames<1||frames>152)return -1;
    Work83 *w=(Work83*)scratch;
    memset(w,0,sizeof(*w));memset(out,0,3*sizeof(*out));
    float penalty=0,baseline=0;
    for(int i=0;i<1024;i++)w->spans[i]=w->ends[i]=BAD83;
    for(int t=0;t<frames;++t){
        if((t&3)==0&&HALT83())return -3;
        const float *z=logits+1025*t;
        float mx=z[0];int best=0;
        for(int i=0;i<1025;++i){
            if(!ok83(z[i])||fabsf(z[i])>1.e12f)return -2;
            if(z[i]>mx){mx=z[i];best=i;}
        }
        float sum=0;
        for(int i=0;i<1025;++i){
            float d=mx-z[i];
            /* Tiny floor only inflates the pruning bounds. */
            float p=d>=20.f?2.062e-9f:lut83(exp83,d);
            w->prob[i]=p;sum+=p;
        }
        w->peak[t]=mx;w->ln[t]=logf(sum);
        if(prune91==2){
        baseline+=(z[1024]-mx)-w->ln[t];
        for(int l=0;l<1024;l++){
            w->ends[l]=plus83(0.f,w->ends[l])+(z[l]-z[1024]);
            w->spans[l]=plus83(w->spans[l],w->ends[l]);
        }
    }
    float inv=1.f/sum;
        float mxloss=best==1024?1.f:(1.f-inv);
        if(mxloss<.02f)mxloss=.02f;
        float pc=-logf(mxloss);
        w->cost[best]+=pc;penalty+=pc;
        float mul=inv/mxloss;
        for(int i=0;i<1024;++i){
            w->mass[i]+=w->prob[i]*inv;
            w->tilt[i]+=w->prob[i]*mul;
        }
    }
    for(int i=0;i<1024;++i){
        w->mass[i]=w->mass[i]<1.f?logf(w->mass[i]):0.f;
        w->tilt[i]=w->tilt[i]<1.f?logf(w->tilt[i]):0.f;
    }
    /* Each target token needs its own frame. Union over witnesses gives a product
       of token masses. A second bound also excludes a frame's best nonblank if
       not in the target. A witness can relax that exclusion by exp(cost). */
    for(int k=0;k<5000;++k){
        if(k%20==0&&HALT83())return -3;
        float a=0,b=-penalty,h=baseline;
        for(int j=starts83[k];j<starts83[k+1];++j){
            int l=labels83[j];
            if(prune91==2)h+=w->spans[l]; a+=w->mass[l];b+=w->tilt[l]+w->cost[l];
        }
        w->order[k].bound=a<b?a:b;if(prune91==2 && h<w->order[k].bound)w->order[k].bound=h; w->order[k].idx=k;
    }
    for(int k=2499;k>=0;--k)down83(w->order,k,5000);
    for(int n=5000;n>0;--n){
        if(n%20==0&&HALT83())return -3;
        Entry83 e=w->order[0];
        if(prune91 && out[2].id && e.bound+0.25f<out[2].score)break;
        w->order[0]=w->order[n-1];down83(w->order,0,n-1);
        ++w->visits;
        float v=eval83(logits,frames,w,e.idx);
        if(v<=-1.e20f)continue;
        for(int i=0;i<3;++i)if(!out[i].id||v>out[i].score||(v==out[i].score&&e.idx+1<out[i].id)){
            for(int j=2;j>i;--j)out[j]=out[j-1];
            out[i].id=e.idx+1;out[i].score=v;break;
        }
    }
    return 0;
}
#include <stdlib.h>
#ifdef ESP_PLATFORM
#include "esp_heap_caps.h"
#define API91 extern "C"
#else
#define API91 extern "C" __declspec(dllexport)
#endif
API91 int rank91bytes(void){return (int)sizeof(Work83);}
static int run91(const float *z,int frames,int ids[3],int scores[3],int prune){
    if(!ids||!scores)return -1;
    memset(ids,0,sizeof(int)*3);memset(scores,0,sizeof(int)*3);
#ifdef ESP_PLATFORM
    void* buf=heap_caps_malloc(sizeof(Work83),MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
#else
    void* buf=malloc(sizeof(Work83));
#endif
    if(!buf)return -4;
    score83_item top[3]={};
    int rc=apply91(z,frames,top,buf,prune);
    int visits=((Work83*)buf)->visits;free(buf);
    if(rc)return rc;
    for(int i=0;i<3;i++){
        ids[i]=top[i].id;
        double v=top[i].score*1e6;
        scores[i]=(v<=-2147483647.)?-2147483647:(int)llround(v);
    }
    return visits;
}
API91 int rank91(const float *z,int frames,int ids[3],int scores[3]){
    return run91(z,frames,ids,scores,1);
}
#ifndef ESP_PLATFORM
API91 int exhaustive91(const float *z,int frames,int ids[3],int scores[3]){
    return run91(z,frames,ids,scores,0);
}
#endif

API91 int tighter91(const float *z,int n,int *ids,int *scores){return run91(z,n,ids,scores,2);}
