#include "engine.h"
#include "rt84.h"
#include <time.h>
static int polls,fail,tight92;
__declspec(dllexport) void choose92(int v){tight92=v;}
int cancelled83(void){return ++polls==fail;}
int64_t clock83(void){return (int64_t)clock()*1000000/CLOCKS_PER_SEC;}
__declspec(dllexport) int host83(const uint8_t *m,const uint8_t*l,const int16_t *x,int n,result83 *r,int at){
   polls=0;fail=at;return infer83(m,l,x,n,r);
}
__declspec(dllexport) int n83(void){return polls;}
extern void host84_stop(void);
__declspec(dllexport) void finish84(void){host84_stop();}
__declspec(dllexport) int host84(const uint8_t *m,const uint8_t*l,const int16_t *x,int n,result83 *r,int mode,int offset,int tail,int step,int cancel){
    polls=0;fail=cancel;
    memset(&trace84,0,sizeof(trace84));
    /* This host-only wrapper is used exclusively by the synthetic fixture suite. */
    trace84.diagnostic=1;trace84.requested92=tight92;
    if(!worker84_start()||!set84(mode,m,l))return -12;
    if(step>0){
       ahead84_start(m,x);
       for(int i=step;i<n;i+=step)ahead84_feed(i);
       ahead84_feed(n);
    }
    int rc=infer83(m,l,x+offset,n-offset-tail,r);
    ahead84_stop();
    return rc;
}
__declspec(dllexport) int counts84(int i){
    if(i==3)return trace84.staged;
    if(i==4)return trace84.hot;
    return i==0?trace84.tasks:i==1?trace84.reused:(int)trace84.cache_bytes;
}
__declspec(dllexport) uint32_t h85(int i){
    if(i<0||i>=22)return 0;
    return i<18?trace84.hash[i]:trace84.sub[i-18];
}

__declspec(dllexport) int inspect91(int*data){
    for(int j=0;j<3;j++){
        data[2*j]=trace84.top91[j]; data[2*j+1]=trace84.scores91[j];
    }
    data[6]=trace84.bytes91; data[7]=trace84.drops91;data[8]=trace84.reused;
    data[9]=trace84.applied92;data[10]=trace84.visits92;data[11]=trace84.fallback92;
    return trace84.hot;
}
