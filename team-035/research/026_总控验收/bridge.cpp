#include "zq_core.h"
#include <cmath>
#include <algorithm>
#include <cstdint>
// PC-only bridge. One instance, single-threaded. Buffers held by Python.
static ZqEngine e;
static int32_t scratch[801*29];
extern "C" __declspec(dllexport) int setup(const int32_t *id,const uint32_t *off,const uint8_t *it,const uint16_t *rep,int n,int depth){
 ZdConfig cfg{};cfg.chunk=8;
 return zq_init(&e,id,off,it,rep,n,29,depth,nullptr,0,&cfg);
}
extern "C" __declspec(dllexport) int run(const float* p,int T,float* scores,int32_t* rank){
 if(T<=0||T>801)return -1;
 int ret=zq_convert(p,T,29,scratch);if(ret)return ret;
 ret=zq_score_all(&e,scratch,T,29,scores);if(ret)return ret;
 ZdResult out{};ret=zq_rank(&e,scores,&out);if(ret)return ret;
 if(out.count!=3)return -4;
 for(int i=0;i<3;i++)rank[i]=out.top3[i].index;
 return 0;
}
