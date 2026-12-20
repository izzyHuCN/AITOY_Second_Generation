#pragma once
#include "contest.h"
namespace policy74 {
inline float logit(const float* w,const double* v){
  return w[0]+w[1]*low(v[1],1)+w[2]*high(-.75f,low(.75f,v[2]))+w[3]*(high(-6,v[3])+3)+w[4]*(high(-5,v[4])+2)+w[5]*(.75f-v[5]);
}
inline bool extra(const double* v,int reason,int t,const float* w74,const float* b74){
  if(t<12||reason<5||reason>9||v[1]<.06||v[2]<-.42||v[5]>.80)return false;
  for(int j=0;j<6;j++)if(!std::isfinite(v[j]))return false;
  float a=logit(w74,v),b=logit(b74,v);
  return (a>.10f&&b>1.f) || (a>-.5f&&b>2.6f&&v[5]<.68) ||
    (t<=65&&v[1]>.45&&v[2]>.025&&v[3]>-3.75&&v[4]>-2.95&&v[5]<.79);
}
}
