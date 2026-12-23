/* 093 B. Whole-sequence CTC retrieval over RANK93_ROWS questions.
 *
 * Same acoustic score as 092 (eval83 unchanged): no ASR rewriting, no dictionary
 * substitution, no reply decision. Only the index width and the candidate workspace
 * change.
 *
 * 1. starts83 is uint32_t. The 7000-row bank needs 73756 label slots, so a uint16
 *    offset wraps from row 6339 on (first offset 65553). labels83 stays uint16_t
 *    because every label id is in 1..1023.
 * 2. The heap entry is split into two parallel arrays, float bound[] and
 *    uint16_t idx[]. 092 stored {float bound; int idx;} = 8 bytes, which needs
 *    56000 bytes for 7000 rows and pushes the workspace past the 64 KiB budget.
 *    Split, the same 7000 rows cost 28000 + 14000 = 42000 bytes, so one global
 *    heap still fits. Both arrays stay naturally aligned; no packed access.
 * 3. The sweep still runs in chunks of RANK93_CHUNK rows, defaulting to the whole
 *    library. The heap root start is generalised from the hardcoded 2499 to n/2-1,
 *    which equals 2499 when n is 5000.
 *
 * Exactness. bound(k) is an upper bound on eval83(k), so an item with
 * bound+0.25 < out[2].score can never enter the top 3; the sweep stops there
 * because the heap hands out bounds in descending order. The top-3 insertion uses
 * the total order (score descending, id ascending): an item is inserted at the
 * first slot it strictly beats under that order. A total order has a unique
 * top-3, so the result does not depend on visit order, and therefore not on the
 * chunk split or on whether pruning is enabled. Ties on equal score are resolved
 * by the smaller question id, exactly as in 092.
 *
 * Board build: do not define RANK93_HOST_UNBOUNDED.
 */
#include "score83.h"
#include <stdint.h>
#include <string.h>
#include <math.h>
#ifndef RANK93_BANK
#define RANK93_BANK "bank7000.h"
#endif
#include RANK93_BANK
#define BAD83 (-1.e30f)
#include "engine.h"
#define HALT83() (cancelled83()!=0)

#ifndef RANK93_CHUNK
#define RANK93_CHUNK RANK93_ROWS
#endif
#define CHUNK83 RANK93_CHUNK
typedef char CheckIdx83[(RANK93_ROWS<=65535)?1:-1];
typedef char CheckChunk83[(CHUNK83>=1&&CHUNK83<=RANK93_ROWS)?1:-1];

typedef struct {
    float mass[1025],tilt[1025],cost[1025],prob[1025],peak[152],ln[152];
    union {float bound[CHUNK83];float ends[1024];};
    uint16_t idx[CHUNK83];
    int visits; float spans[1024];
} Work83;
#ifdef RANK93_HOST_UNBOUNDED
/* Host-only measurement build, never for the board. */
typedef char Check83[(sizeof(Work83)<=262144)?1:-1];
#else
typedef char Check83[(sizeof(Work83)<=65536)?1:-1];
#endif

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
static inline void down83(float *b,uint16_t *ix,int i,int n){
    float x=b[i];uint16_t xi=ix[i];
    for(int j=2*i+1;j<n;j=2*i+1){
        if(j+1<n && b[j]<b[j+1])++j;
        if(b[j]<=x)break;
        b[i]=b[j];ix[i]=ix[j];i=j;
    }
    b[i]=x;ix[i]=xi;
}
static float eval83(const float *z,int frames,Work83 *w,int k){
    int base=(int)starts83[k],len=(int)starts83[k+1]-base;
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
static int apply93(const float *logits,int frames,score83_item out[3],void *scratch,int prune93){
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
        if(prune93==2){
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
    for(int first=0;first<RANK93_ROWS;first+=CHUNK83){
        int n=RANK93_ROWS-first;if(n>CHUNK83)n=CHUNK83;
        for(int i=0;i<n;++i){
            int k=first+i;
            if(k%20==0&&HALT83())return -3;
            float a=0,b=-penalty,h=baseline;
            for(int j=(int)starts83[k];j<(int)starts83[k+1];++j){
                int l=labels83[j];
                if(prune93==2)h+=w->spans[l];
                a+=w->mass[l];b+=w->tilt[l]+w->cost[l];
            }
            float v=a<b?a:b;
            if(prune93==2){
                if(!ok83(h))return -5;
                if(h<v)v=h;
            }
            w->bound[i]=v;
            w->idx[i]=(uint16_t)k;
        }
        /* Last internal node of a 0-based heap of n items; 2499 when n is 5000. */
        for(int i=n/2-1;i>=0;--i)down83(w->bound,w->idx,i,n);
        for(int m=n;m>0;--m){
            if(m%20==0&&HALT83())return -3;
            float eb=w->bound[0];int k=w->idx[0];
            if(prune93 && out[2].id && eb+0.25f<out[2].score)break;
            w->bound[0]=w->bound[m-1];w->idx[0]=w->idx[m-1];down83(w->bound,w->idx,0,m-1);
            ++w->visits;
            float v=eval83(logits,frames,w,k);
            if(v<=-1.e20f)continue;
            for(int i=0;i<3;++i)if(!out[i].id||v>out[i].score||(v==out[i].score&&k+1<out[i].id)){
                for(int j=2;j>i;--j)out[j]=out[j-1];
                out[i].id=k+1;out[i].score=v;break;
            }
        }
    }
    return 0;
}
#include <stdlib.h>
#ifdef ESP_PLATFORM
#include "esp_heap_caps.h"
#define API93 extern "C"
#else
#define API93 extern "C" __declspec(dllexport)
#endif
API93 int rank91bytes(void){return (int)sizeof(Work83);}
API93 int rank93rows(void){return RANK93_ROWS;}
API93 int rank93chunk(void){return CHUNK83;}
static int run93(const float *z,int frames,int ids[3],int scores[3],int prune){
    if(!ids||!scores)return -1;
    memset(ids,0,sizeof(int)*3);memset(scores,0,sizeof(int)*3);
#ifdef ESP_PLATFORM
    void* buf=heap_caps_malloc(sizeof(Work83),MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
#else
    void* buf=malloc(sizeof(Work83));
#endif
    if(!buf)return -4;
    score83_item top[3]={};
    int rc=apply93(z,frames,top,buf,prune);
    int visits=rc?0:((Work83*)buf)->visits;free(buf);
    if(rc)return rc;
    for(int i=0;i<3;i++){
        ids[i]=top[i].id;
        double v=top[i].score*1e6;
        scores[i]=(v<=-2147483647.)?-2147483647:(int)llround(v);
    }
    return visits;
}
API93 int rank91(const float *z,int frames,int ids[3],int scores[3]){
    return run93(z,frames,ids,scores,1);
}
#ifndef ESP_PLATFORM
API93 int exhaustive91(const float *z,int frames,int ids[3],int scores[3]){
    return run93(z,frames,ids,scores,0);
}
#endif
API93 int tighter91(const float *z,int n,int *ids,int *scores){
    return run93(z,n,ids,scores,n>=24?2:1);
}
#ifndef ESP_PLATFORM
/* Host-only inspection hooks. Not part of the board ABI. */
#include <stddef.h>
API93 int rank93_probe(int *out){
    if(!out)return -1;
    out[0]=(int)sizeof(Work83);
    out[1]=(int)_alignof(Work83);
    out[2]=(int)offsetof(Work83,bound);
    out[3]=(int)offsetof(Work83,idx);
    out[4]=(int)offsetof(Work83,visits);
    out[5]=RANK93_ROWS;
    out[6]=CHUNK83;
    out[7]=MAX83;
    out[8]=(int)sizeof(((Work83*)0)->ends);
    out[9]=SCORE83_BYTES;
    out[10]=(int)sizeof(((Work83*)0)->bound);
    out[11]=(int)sizeof(((Work83*)0)->idx);
    out[12]=(int)offsetof(Work83,spans);
    return 0;
}
API93 int rank93_apply(const float *z,int frames,int ids[3],int scores[3],void *scratch,int prune){
    if(!ids||!scores)return -1;
    memset(ids,0,sizeof(int)*3);memset(scores,0,sizeof(int)*3);
    score83_item top[3]={};
    int rc=apply93(z,frames,top,scratch,prune);
    if(rc)return rc;
    for(int i=0;i<3;i++){
        ids[i]=top[i].id;
        double v=top[i].score*1e6;
        scores[i]=(v<=-2147483647.)?-2147483647:(int)llround(v);
    }
    return ((Work83*)scratch)->visits;
}
#endif