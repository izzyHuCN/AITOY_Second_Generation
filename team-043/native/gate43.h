#pragma once
#include <cmath>
#include <cstdint>
#include "meta43.h"
#include "zd_core.h"
enum class Action43 : int { Retry, Offer, AskTopic, CheckFeeling, Control };

// Shadow-only proposal. Keep the existing dialog confirmation, control and PCM gates upstream.
// A is the global question index for each local K32 slot; scores are raw log probabilities.
inline Action43 route43(const ZdResult &r,const int32_t *A,const float *raw,const uint32_t *off,
                        const float *logp,int T,bool valid,bool control){
    using Act=Action43;
    if(control) return Act::Control;
    if(!valid || !A || !raw || !off || !logp || T<1 || T>801 || r.count!=3) return Act::Retry;
    int i=r.top3[0].index,j=r.top3[1].index;
    if(i<0 || j<0 || i>=32 || j>=32 || i==j) return Act::Retry;
    if(A[i]<0||A[i]>=1000||A[j]<0||A[j]>=1000||A[i]==A[j])return Act::Retry;
    double first=r.top3[0].norm, second=r.top3[1].norm;
    double spf=double(r.top3[0].raw)/T;
    if(!std::isfinite(first)||!std::isfinite(second)||!std::isfinite(spf)||
       first>0||first<second||spf>0||spf< -1.1)return Act::Retry;
    if(first-second>=0.5) return Act::Offer;
    const int winner=group43[A[i]];
    if(spf< -0.9 || winner!=group43[A[j]])return Act::Retry;
    int best=-1;
    double mincost=0, rival=-INFINITY;
    for(int k=0;k<32;++k){
        if(A[k]<0||A[k]>=1000||off[k+1]<=off[k]||off[k+1]-off[k]>64)return Act::Retry;
        if(raw[k]==-INFINITY)continue;
        if(!std::isfinite(raw[k])||raw[k]>0)return Act::Retry;
        const double n=off[k+1]-off[k],v=raw[k]/n;
        const double cost=v*raw[k]; // maximizing raw/sqrt(n) for nonpositive log probabilities
        if(best<0 || cost<mincost){best=k;mincost=cost;}
        if(group43[A[k]]!=winner && v>rival)rival=v;
    }
    if(best<0||group43[A[best]]!=winner||!std::isfinite(rival)||first-rival<.5)return Act::Retry;
    double sum=0;
    for(int t=0;t<T;++t){
        float m=-INFINITY;
        for(int v=0;v<29;++v){
            float p=logp[t*29+v];
            if(!std::isfinite(p)||p>0)return Act::Retry;
            if(p>m)m=p;
        }
        sum+=m;
    }
    if(sum-raw[i]>1.5*(off[i+1]-off[i]))return Act::Retry;
    return context43[winner]?Act::AskTopic:emotion43[winner]?Act::CheckFeeling:Act::Offer;
}
