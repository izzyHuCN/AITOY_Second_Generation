#pragma once
// Research only, not in the 043 board build. Feed 16 kHz mono PCM after resampling.
#include "p7trim036.h"
#include "capture034.h"
#include <algorithm>
struct Meter44 {
    static constexpr int capacity=160000;
    float energy[capacity/320]{};
    int count=0,peak=0,clips=0;
    int64_t sum=0;
    uint64_t squares=0,frame=0;
    bool push(const int16_t* x,int n) {
        if(!x || n<0 || n>capacity-count)return false;
        int offset=count%320;
        for(int i=0;i<n;++i){
            const int v=x[i],a=v<0?-v:v;
            peak=std::max(peak,a);
            clips+=a>=32760;
            sum+=v;
            frame+=uint32_t(v*v);
            ++count;
            if(++offset==320){
                energy[count/320-1]=float(std::sqrt(double(frame)/320.0/1073741824.0));
                squares+=frame;
                frame=0;
                offset=0;
            }
        }
        return true;
    }
    // Integer sufficient statistics. Caller retains PCM for P7 and for near-threshold fallback.
    bool finish(const int16_t* pcm,P7Trim036& t,cap034::Stats& st) const {
        if(!pcm||count<=0)return false;
        const double mean=double(sum)/count;
        const double var=double(squares+frame)/count-mean*mean;
        st={mean,peak,std::sqrt(std::max(0.,var)),clips,count};
        if(std::abs(st.rms-10.)<.001)st=cap034::stats_mono16(pcm,count);
        const int n=count/320;
        if(n==0)return p7trim036::choose_trim(pcm,count,&t)==0;
        t=P7Trim036{};
        t.ok=1;t.nfr=n;
        using namespace p7trim036;
        t.peak=*std::max_element(energy,energy+n);
        t.p20=percentile20(energy,n);
        trim_with_floor(pcm,count,energy,n,kBaseFloor,&t.base_a,&t.base_b);
        trim_with_floor(pcm,count,energy,n,kWideFloor,&t.wide_a,&t.wide_b);
        t.base_frames=tout_for_trimmed(t.base_b-t.base_a);
        t.wide_frames=tout_for_trimmed(t.wide_b-t.wide_a);
        t.trigger=t.peak<.06f&&t.p20<.005&&t.wide_frames*2>=t.base_frames*3;
        t.peak04=t.trigger&&t.peak<.04f;
        t.a=t.peak04?t.wide_a:t.base_a;
        t.b=t.peak04?t.wide_b:t.base_b;
        t.floor_x1000=t.peak04?5:20;
        t.threshold=t.peak04?.005:.020;
        return true;
    }
};
