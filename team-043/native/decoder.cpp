#include <cmath>
#include <cstdint>
#include "shared8.h"
#include "coarse8.h"
#include "zq_core.h"
#include "labels_1000_u8.h"
#include "schedule_029.h"
#include "gate43.h"
// Host test only. One static workspace, called serially.
int replay43(const float *lp,int T,int32_t *out){
    static int16_t x[801*29],stay[801*29],xt[801*29],st[801*29];
    static int32_t work[9*802],coarse[1000],top[32],ids[32*64],q12[801*29];
    static uint8_t intents[32];
    static uint32_t offsets[33];
    static uint16_t repeats[32];
    static float scores[32];
    static ZqEngine engine;
    if(!lp || !out || T<1 || T>801)return -1;
    if(zq_convert(lp,T,29,q12))return -2;
    coarse8_convert(lp,T,x,stay);
    for(int i=0;i<T;i++)for(int j=0;j<29;j++){
        xt[j*T+i]=x[i*29+j];st[j*T+i]=stay[i*29+j];
    }
    int count=0;
    if(shared8_run(xt,st,T,sched029_bytes,SCHED029_COUNT,work,9,coarse,1000,4096,nullptr,nullptr,&count))return -3;
    if(coarse8_select(coarse,lbl_offsets,lbl_repeats,1000,T,32,top)!=32)return -4;
    int pos=0,maxlen=0;
    for(int k=0;k<32;k++){
        int n=top[k],size=lbl_offsets[n+1]-lbl_offsets[n];
        if(size>64 || size<1)return -5;
        maxlen=size>maxlen?size:maxlen;
        offsets[k]=pos;intents[k]=lbl_intents[n];repeats[k]=lbl_repeats[n];
        for(int j=0;j<size;j++)ids[pos++]=lbl_ids[lbl_offsets[n]+j];
    }
    offsets[32]=pos;
    ZdConfig cfg{};cfg.chunk=8;
    if(zq_init(&engine,ids,offsets,intents,repeats,32,29,maxlen,nullptr,0,&cfg))return -6;
    if(zq_score_all(&engine,q12,T,29,scores))return -7;
    ZdResult r{};
    if(zq_rank(&engine,scores,&r)||r.count!=3)return -8;
    out[35]=top[r.top3[1].index]+1;out[36]=top[r.top3[2].index]+1;
    out[0]=top[r.top3[0].index]+1;
    out[1]=(double(r.top3[0].norm)-r.top3[1].norm>=0.50 && double(r.top3[0].raw)/T>=-1.1);
    out[2]=int(route43(r,top,scores,offsets,lp,T,true,false));
    if(route43(r,top,scores,offsets,lp,T,false,false)!=Action43::Retry ||
       route43(r,top,scores,offsets,lp,T,true,true)!=Action43::Control)return -9;
    for(int i=0;i<32;++i)out[3+i]=top[i]+1;
    return 0;
}
