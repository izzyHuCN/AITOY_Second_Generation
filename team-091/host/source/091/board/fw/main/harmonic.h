#pragma once
#include <algorithm>
#include <cstdint>
#include <cmath>
// No audio is retained between calls. Compare two 20 ms
// windows, searching for delayed repeats of 2.5..12.5 ms at 4 kHz.
static int coherence87(const int16_t*x){
 float z[160];
 float last=(x[0]+x[1]+x[2]+x[3])*.25f;
 for(int i=0;i<160;i++){
  const int16_t*b=x+i*4;
  float v=(b[0]+b[1]+b[2]+b[3])*.25f;
  z[i]=v-.94f*last;last=v;
 }
 float power=0;
 for(int i=60;i<160;i++)power+=z[i]*z[i];
 if(power<2500.f)return 0;
 float best=0;
 for(int lag=10;lag<=50;lag++){
   float xy=0,xx=0;
   for(int i=60;i<160;i++){xy+=z[i]*z[i-lag];xx+=z[i-lag]*z[i-lag];}
   if(xy>0)best=std::max(best,2.f*xy/(power+xx));
 }
 return int(1000*best);
}
