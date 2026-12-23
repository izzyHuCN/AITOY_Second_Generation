#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include "harmonic.h"
// Only sample offsets and non-invertible levels are retained during capture.
// Bands: moving-average difference (reject DC), high-mid, first difference.
struct Front87 {
 int n=0,first=0,last=0,hits=0,run=0,peak=0,best=0;
 int extra=0,lo=0,hi=0,strongest=0,energy[300]{};
 int level[3][300]{},floor[3]{};
 unsigned char periodic[300]{};
 bool supported()const{
   if(!voice())return false;
   int count=0;
   for(int i=std::max(1,begin()/320+1);i<end(n*320)/320;i++)
     if(periodic[i]&&++count>=3)return true;
   return false;
 }
 bool voice()const{return hits>=6&&best>=4&&last-first>=5;}
 int begin()const{return std::max(0,lo-1-8-extra)*320;}
 int end(int total)const{return std::min(total,(hi+8+extra/2)*320);}
 bool early()const{return supported()&&n-hi>=10+extra/2;}
 bool push(const int16_t*x){
  if(n>=300)return false;
  float sum[3]={};
  for(int j=16;j<320;j+=2){
    int a=x[j]+x[j-1]+x[j-2]+x[j-3], b=x[j-4]+x[j-5]+x[j-6]+x[j-7];
    int z=x[j-8]+x[j-9]+x[j-10]+x[j-11]+x[j-12]+x[j-13]+x[j-14]+x[j-15];
    float lo=float(a+b-z)*.125f, mid=float(a-b)*.25f,hi=float(x[j]-x[j-1]);
    sum[0]+=lo*lo;sum[1]+=mid*mid;sum[2]+=hi*hi;
  }
  for(int k=0;k<3;k++){
   int v=int(sqrtf(sum[k]/152.f)+.5f);
   level[k][n]=v;peak=std::max(peak,v);
  }
  energy[n]=std::max({level[0][n],level[1][n],level[2][n]});
  // The caller supplies successive 320-sample blocks of one contiguous buffer.
  if(n>0&&energy[n]>=6)periodic[n]=coherence87(x-320)>=500;
  ++n;
  if(n<10)return false;
  // Re-evaluate early onsets as the noise estimate converges. Lock the
  // start and noise floor once an utterance has credible sustained support.
  bool locked=voice();
  if(!locked){
   for(int k=0;k<3;k++){
    int tmp[48]={};int len=std::min(n,48);std::copy(level[k]+n-len,level[k]+n,tmp);
    std::nth_element(tmp,tmp+len/8,tmp+len);
    floor[k]=std::max(5,tmp[len/8]);
   }
   first=last=hits=run=best=0;
  }
  for(int i=locked?n-1:std::max(0,n-48);i<n;i++){
    int strong=0,weak=0;
    for(int k=0;k<3;k++){
     strong+=(level[k][i]*10>=floor[k]*19+50);
     weak+=(level[k][i]*10>=floor[k]*14+40);
    }
    bool active=(strong>=1&&weak>=2)||(level[0][i]>=3*floor[0]+10);
    run=active?run+1:0;
    best=std::max(best,run);
    if(run>=2){
      if(!first)first=i;
      last=i+1;hits+=run==2?2:1;
    }
  }
  if(!voice())return false;
  if(!locked){
   for(int i=1;i<n;i++)strongest=std::max(strongest,std::min(energy[i],energy[i-1]));
  }else strongest=std::max(strongest,std::min(energy[n-1],energy[n-2]));
  // Refine around a confirmed utterance, not around ambient peak impulses.
  int noise=std::max({floor[0],floor[1],floor[2]});
  int threshold=std::max(6,std::min(480,strongest/12));
  extra=strongest<noise*8?8:0;int previous=0,span=0;lo=hi=0;
  for(int i=std::max(0,first-1-35);i<n;i++){
   int bands=0;
   for(int k=0;k<3;k++)bands+=level[k][i]*10>floor[k]*14+10;
   bool signal=energy[i]>=threshold&&(bands>=1||energy[i]>noise*2);
   if(signal&&previous){
     if(!lo)lo=i;
     span=i+1;
   }
   previous=signal;
  }
  if(!lo){lo=first;hi=last;}else hi=span;
  return n-std::max(last,hi)>=52&&run==0&&supported();
 }
};

