#pragma once
#include <cmath>
#include <cstdint>
// K+R screening for optional additional offers. Existing offer and rival guards
// run outside. No target, prompt index, evaluation-set score, user ID or sample ID.
namespace gate78 {
struct Span {float score;int start,end;};
inline Span align(const float* a,int t,int c,const uint8_t*y,int n){
  Span out{-1e5f,-1,-1};
  if(!a||!y||n<2||n>24||t<n||t>801)return out;
  float d[49];int s[49]={};
  for(auto&v:d)v=-1e6f;
  for(int i=0;i<n;i++)if(!y[i]||y[i]>=c)return out;
  d[0]=0;
  for(int j=0;j<t;j++){
    const float*p=a+c*j;float top=p[0];s[0]=j;
    for(int k=0;k<c;k++){if(!std::isfinite(p[k]))return {-1e5f,-1,-1};if(p[k]>top)top=p[k];}
    for(int k=2*n-1;k>0;k--){
      int h=k/2,l=(k&1)?y[h]:0,src=d[k]>d[k-1]?k:k-1;
      if(l&&h>0&&l!=y[h-1]&&d[k-2]>=d[src])src=k-2;
      d[k]=d[src]+(p[l]-top);s[k]=s[src];
    }
    if(d[n*2-1]>out.score)out={d[n*2-1],s[n*2-1],j};
  }
  if(out.start>=0)out.score/=float(n);
  return out;
}
// Greedy positions are never taken from prompt time. Word separators in both vocabularies are 1.
// Require both heads to corroborate at least one long lexeme from the hypothesis itself.
inline float lexical(const float*const*x,int t,const uint8_t*y,const uint8_t*z,bool(*cancel)(void*),void*ctx){
  float best=-1e5f;int i=0,j=0;
  while(i<64&&j<64&&y[i]&&z[j]){
    if(cancel&&cancel(ctx))return -1e5f;
    int l=i,r=j;
    while(i<64&&y[i]>1)++i;
    while(j<64&&z[j]>1)++j;
    if(i-l>=4&&j-r>=3){
      Span a=align(x[0],t,29,y+l,i-l),b=align(x[1],t,41,z+r,j-r);
      if(a.start>=0&&b.start>=0&&a.start<=b.end&&b.start<=a.end&&
        std::abs(a.start-b.start)<=5&&std::abs(a.end-b.end)<=5){
        float v=a.score<b.score?a.score:b.score;if(v>best)best=v;
      }
    }
    if((i==64||!y[i])!=(j==64||!z[j]))return -1e5f;
    ++i;++j;
  }
  return best;
}
// bits 1: strict double-head, 2: aligned double-head, 4: relaxed reference, 8: same ID reference.
// Inputs must refer to the exact same K/R nomination, not merely the same answer group.
inline int mask(const double* k,const double* r,float a,float b,bool emotion){
  if(!k||!r||!std::isfinite(a)||!std::isfinite(b))return 0;
  for(int i=0;i<6;i++)if(!std::isfinite(k[i])||!std::isfinite(r[i]))return 0;
  int flags=8;
  if(emotion)return flags;
  if(k[1]<.06||r[1]<.06||k[2]<=0||r[2]<=0||k[3]< -3.2||r[3]< -3.2||
     k[4]< -2.5||r[4]< -2.5||k[5]>.8||r[5]>.8)return flags;
  flags|=4;
  if(k[1]+r[1]>=.42&&k[2]+r[2]>=.10&&k[3]+r[3]>=-5.8&&
    k[4]+r[4]>=-4.3&&k[5]+r[5]<=1.5)flags|=1;
  if(a>=-1.f&&b>=-1.f&&k[1]+r[1]>=.30&&k[5]+r[5]<=1.55)flags|=2;
  return flags;
}
}
