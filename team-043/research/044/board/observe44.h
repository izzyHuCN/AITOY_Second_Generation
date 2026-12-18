#pragma once
#include "gate43.h"
#include "pause_candidate.h"
#include <cstddef>
namespace obs44 {
// Diagnostic only. Never consume this result in the decoder or the dialogue state machine.
struct Endpoint {
    PauseCandidate candidate{};
    unsigned frames=0, first=0, late=0;
    bool cancelled=false, malformed=false;
    void cancel(){cancelled=true;}
    void push(float rms){
        if(cancelled||malformed)return;
        if(frames==300){malformed=true;return;}
        ++frames;
        if(first&&rms>.020f&&rms<=1)++late;
        if(candidate.push(rms)&&!first)first=frames;
        malformed=candidate.invalid;
    }
    const char* state(unsigned expected=300) const{
        if(cancelled)return "cancel";
        if(malformed||expected==0||expected>300)return "invalid";
        if(frames!=expected)return "incomplete";
        if(!candidate.speech)return "no_onset";
        if(!candidate.peak)return "low_peak";
        return !first?"window":late?"later_activity":"marker";
    }
    unsigned marker_ms(unsigned expected=300) const{
        return cancelled||malformed||expected==0||expected>300||frames!=expected?0:first*20;
    }
};
// ids are zero-based; no score buffer or input is retained.
struct Gate {
    int top=-1,second=-1,third=-1,rival=-1,root=-1;
    int same2=-1,same3=-1,root_same=-1;
    double margin=NAN,spf=NAN,other_gap=NAN,lower=NAN,excess=NAN;
    const char* reason="invalid_decode";
};
inline Gate inspect(const ZdResult& r,const int32_t* ids,const float* raw,const uint32_t* off,
                    const float* lp,int T,size_t floats,bool valid,bool control,
                    bool audio=false,double rms=0,int clips=0){
    Gate d;
    auto end=[&](const char* why){d.reason=why;return d;};
    if(control)return end("control");
    if(!valid||!ids||!raw||!off||!lp||r.count!=3||T<1||T>801||floats!=size_t(T)*29)return d;
    int i=r.top3[0].index,j=r.top3[1].index,l=r.top3[2].index;
    if(i<0||i>=32||j<0||j>=32||l<0||l>=32||i==j||i==l||j==l)return d;
    if(off[0])return d;
    for(int k=0;k<32;++k){
        if(ids[k]<0||ids[k]>=1000||off[k]>=off[k+1]||off[k+1]-off[k]>64)return d;
        if(raw[k]!=-INFINITY&&(!std::isfinite(raw[k])||raw[k]>0))return d;
    }
    double first=r.top3[0].norm,second=r.top3[1].norm;
    d.spf=double(r.top3[0].raw)/T;
    if(!std::isfinite(first)||!std::isfinite(second)||!std::isfinite(d.spf)||
       first>0||first<second||d.spf>0||!std::isfinite(raw[i])||ids[i]==ids[j])return d;
    d.top=ids[i];d.second=ids[j];d.third=ids[l];d.margin=first-second;
    int group=group43[d.top];
    d.same2=group43[d.second]==group;d.same3=d.same2&&group43[d.third]==group;
    double rival=-INFINITY,cost=INFINITY;
    for(int k=0;k<32;k++){
        if(raw[k]==-INFINITY)continue;
        double len=off[k+1]-off[k],v=raw[k]/len,c=v*raw[k];
        if(c<cost){cost=c;d.root=ids[k];}
        if(group43[ids[k]]!=group&&v>rival){rival=v;d.rival=ids[k];}
    }
    if(d.rival>=0)d.other_gap=first-rival;
    if(d.root>=0)d.root_same=group43[d.root]==group;
    double sum=0;
    for(int t=0;t<T;t++){
        float m=-INFINITY;
        for(int v=0;v<29;v++){
            float p=lp[t*29+v];
            if(!std::isfinite(p)||p>0)return end("invalid_logp");
            if(p>m)m=p;
        }
        sum+=m;
    }
    d.lower=sum;d.excess=(sum-raw[i])/(off[i+1]-off[i]);
    if(d.spf< -1.1)return end("spf_base");
    if(d.margin<.50){
        if(d.spf< -.90)return end("spf_extension");
        if(!d.same2)return end("different_answer");
        if(d.root_same!=1)return end("sqrt_disagrees");
        if(d.rival<0)return end("no_rival");
        if(d.other_gap<.50)return end("rival_close");
        if(d.excess>1.5)return end("acoustic_bound");
        if(context43[group])return end("ask_topic");
        if(emotion43[group])return end("check_feeling");
    }
    if(audio){
        if(!std::isfinite(rms)||rms<0||clips<0)return end("invalid_audio");
        if(rms<=10)return end("quiet");
        if(clips)return end("clipped");
    }
    return end(d.margin>=.5?"base_offer":"extension_offer");
}
}

