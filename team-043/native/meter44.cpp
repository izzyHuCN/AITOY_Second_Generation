#include "meter44.h"
#include <chrono>
#include <cstring>
// Test interface only. Compare old and incremental calculations, including partial frames.
#ifdef _WIN32
#define API44 __declspec(dllexport)
#else
#define API44
#endif
extern "C" API44 int meter44_check(const int16_t* pcm,int n,double* out){
    if(n<1 || n>Meter44::capacity || !pcm || !out)return -1;
    using Clock=std::chrono::steady_clock;
    P7Trim036 a{},b{};
    cap034::Stats sb{};
    const auto start=Clock::now();
    if(p7trim036::choose_trim(pcm,n,&a))return -2;
    const auto sa=cap034::stats_mono16(pcm,n);
    const auto old=Clock::now();
    Meter44 m;
    const int widths[]={1,160,257,1024,317};
    for(int i=0,k=0;i<n;++k){
        int z=std::min(n-i,widths[k%5]);
        if(!m.push(pcm+i,z))return -3;
        i+=z;
    }
    const auto fed=Clock::now();
    if(!m.finish(pcm,b,sb))return -4;
    const auto done=Clock::now();
    auto us=[](auto dt){return std::chrono::duration<double,std::micro>(dt).count();};
    out[0]=us(old-start);out[1]=us(fed-old);out[2]=us(done-fed);
    out[3]=std::abs(sa.rms-sb.rms);out[4]=sizeof(m);
    if(sa.dc!=sb.dc||sa.clipped!=sb.clipped||sa.peak!=sb.peak||(sa.rms>10)!=(sb.rms>10))return -5;
    if(a.a!=b.a||a.b!=b.b||a.peak!=b.peak||a.p20!=b.p20||a.trigger!=b.trigger||a.peak04!=b.peak04||a.floor_x1000!=b.floor_x1000||a.base_a!=b.base_a||a.base_b!=b.base_b||a.wide_a!=b.wide_a||a.wide_b!=b.wide_b)return -6;
    if(m.push(pcm,Meter44::capacity-n+1))return -7;
    return 0;
}
