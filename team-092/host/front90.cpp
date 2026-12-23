#include "fw/main/front88.h"
extern "C" __declspec(dllexport) int front90(const int16_t*x,int n,int*result){
 Front88 f{};
 for(int i=0;i+320<=n;i+=320)if(f.push(x+i))break;
 result[0]=f.begin();result[1]=f.end(f.n*320);result[2]=f.hi*20;result[3]=f.n*320;
 return f.supported();
}

#include "fw/main/retry91.h"
extern "C" __declspec(dllexport) int sequenceFront91(const int16_t*x,int n,int enabled,int*events,int*diag){
 Front88 f{};Retry91 state;
 int k=0,seen=0,last_a=-1;
 for(int i=0;i+320<=n&&i<96000;i+=320){
   if(f.push(x+i))break;
   state.step(f,enabled);
   if(state.from>=0 && state.written-state.from>=640 &&
      (state.written>seen||(enabled&&(state.from!=last_a||state.written!=seen)))){
      if(state.written>f.n*320 || state.from!=f.begin() || state.written>f.end(f.n*320))return -1;
      events[k++]=last_a=state.from;events[k++]=seen=state.written;events[k++]=0;
   }
 }
 if(!f.supported())return 0;
 events[k++]=f.begin();events[k++]=f.end(f.n*320);events[k++]=1;
 diag[0]=f.hi*20;diag[1]=f.n*320;diag[2]=state.retry;
 return k/3;
}
