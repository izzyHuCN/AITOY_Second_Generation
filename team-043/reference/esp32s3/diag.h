#pragma once
#include <cmath>
#include <cstdint>
#include <cstring>
struct Level {uint16_t rms,peak,clips;};
struct Frame042 {Level left,right,mono;uint8_t hit;uint8_t flags;float exact;};
static_assert(sizeof(Frame042)==24);
struct Trace042 {Frame042 frame[300]; Level flush[5][2]; int token;};
static Level level042(const int16_t* p,int n,int step){
    uint64_t sum=0;int peak=0,clips=0;
    for(int i=0;i<n;i++){
        int v=p[i*step];int a=v<0?-v:v;
        sum+=(uint64_t)(v*v);if(a>peak)peak=a;if(a>=32760)clips++;
    }
    return {(uint16_t)(std::sqrt((double)sum/n)+.5),(uint16_t)peak,(uint16_t)clips};
}
static void stereo042(Level &l,Level &r,const int16_t* p){
    l=level042(p,480,2);r=level042(p+1,480,2);
}
static void finish042(Trace042 &trace,const int16_t* pcm,float threshold){
    for(int j=0;j<300;j++){
        auto &f=trace.frame[j];const int16_t* p=pcm+j*320;
        f.mono=level042(p,320,1);
        uint64_t s=0;
        for(int i=0;i<320;i++){int v=p[i];s+=v*v;}
        f.exact=(float)std::sqrt((double)s/320.0/1073741824.0);f.hit=f.exact>threshold;
        f.flags=(j<5?1:0)|(j>=295?2:0);
    }
}
static int bytes042(int id){return (lengths[id]+1)/2;}


