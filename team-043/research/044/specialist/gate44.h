#pragma once
#include "gate43.h"
// Research only. No playback. Input is the output of the validated 043 decoder.
struct Evidence44 {
    double margin,spf,gap,lower,background,bonus;
    int same3,sqrt_same,eligible,edges;
    bool T,L,G,LB,B;
};
inline bool background44(const float* lp,int T,double &total,double &bonus,int &edges){
    if(!lp || T<1 || T>801)return false;
    total=0;bonus=0;edges=0;
    int prev=-1,cur=-1,start=0;
    for(int t=0;t<=T;t++){
        int next=-1;
        if(t<T){
            const float* f=lp+29*t;
            next=0;
            for(int c=0;c<29;c++){
                if(!std::isfinite(f[c])||f[c]>0)return false;
                if(f[c]>f[next])next=c;
            }
            total+=f[next];
        }
        if(next==cur)continue;
        if(cur>=0){
            if(t-start>=2 && prev>=0 && (cur==0||prev==0)){
                const float* f=lp+29*start;
                bonus+=std::log1p(std::exp(double(f[prev])-f[cur]));edges++;
            }
            if(t-start>=3 && next>=0 && (cur==0||next==0)){
                const float* f=lp+29*(t-1);
                bonus+=std::log1p(std::exp(double(f[next])-f[cur]));edges++;
            }
        }
        prev=cur;cur=next;start=t;
    }
    return true;
}
inline bool gate44(const ZdResult &r,const int32_t *ids,const float *raw,const uint32_t *off,
                   const float *lp,int T,Action43 act,bool valid,bool control,Evidence44 &e){
    e={};
    if(!valid||control||!ids||!raw||!off||!lp||T<1||T>801||r.count!=3)return false;
    int a=r.top3[0].index,b=r.top3[1].index,c=r.top3[2].index;
    if(a<0||a>=32||b<0||b>=32||c<0||c>=32||a==b||b==c||a==c)return false;
    int best=-1;double cost=INFINITY,rival=-INFINITY;
    if(ids[a]<0||ids[a]>=1000)return false;
    int g=group43[ids[a]];
    for(int i=0;i<32;i++){
        if(ids[i]<0||ids[i]>=1000||off[i+1]<=off[i]||off[i+1]-off[i]>64)return false;
        if(raw[i]==-INFINITY)continue;
        if(!std::isfinite(raw[i])||raw[i]>0)return false;
        double n=off[i+1]-off[i],score=raw[i]/n;
        if(group43[ids[i]]!=g && score>rival)rival=score;
        if(score*raw[i]<cost){best=i;cost=score*raw[i];}
    }
    if(best<0||!std::isfinite(raw[a])||!std::isfinite(raw[b])||!std::isfinite(raw[c]))return false;
    double maxsum;
    if(!background44(lp,T,maxsum,e.bonus,e.edges))return false;
    double first=r.top3[0].norm,len=off[a+1]-off[a];
    e.margin=first-double(r.top3[1].norm);e.spf=double(raw[a])/T;
    e.gap=std::isfinite(rival)?first-rival:-1;
    e.lower=(maxsum-raw[a])/len;e.background=e.lower+e.bonus/len;
    e.sqrt_same=(group43[ids[best]]==g);
    e.same3=(g==group43[ids[b]] && g==group43[ids[c]]);
    e.eligible=(act==Action43::Retry && !context43[g] && !emotion43[g]);
    e.T=e.eligible && e.same3 && e.margin>=.2 && e.spf>=-.90;
    e.L=e.T && e.lower<=1.5;
    e.G=e.L && e.gap>=.50;
    e.LB=e.L && e.background<=1.5;
    e.B=e.G && e.background<=1.5;
    return true;
}