#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
// 300 x 20ms Hann windows, exact DFT bins 4..83 via Goertzel.
static int band86(const int16_t*x,float*buf){
 float coef[80],win[320],row[320],tmp[300],base[16];
 auto mid=[](float*p,int n){std::nth_element(p,p+n/2,p+n);
   return 0.5f*(p[n/2]+*std::max_element(p,p+n/2));};
 for(int f=0;f<80;f++)coef[f]=2.f*cosf((f+4)*6.28318530718f/320.f);
 for(int j=0;j<320;j++)win[j]=0.5f-0.5f*cosf(j*6.28318530718f/319.f);
 for(int t=0;t<300;t++){
  if((t%12)==0&&abort041())return -1;
  for(int j=0;j<320;j++)row[j]=win[j]*x[t*320+j];
  for(int i=0;i<16;i++){
   float total=0;
   for(int f=i*5;f<i*5+5;f++){
    float a=0,b=0,c=coef[f];
    for(float v:row){float y=v+c*a-b;b=a;a=y;}
    total+=a*a+b*b-c*a*b;
   }
   buf[t*16+i]=total;
  }
 }
 for(int i=0;i<16;i++){
  for(int j=0;j<300;j++)tmp[j]=buf[j*16+i];
  base[i]=std::max(30000.f,mid(tmp,300));
 }
 int peak=0,cnt=0,q[15]={};
 for(int t=0;t<300;t++){
  float mx=0;
  for(int j=0;j<16;j++){tmp[j]=buf[t*16+j]/base[j];mx=std::max(mx,tmp[j]);}
  cnt-=q[t%15];q[t%15]=mx>6.f*std::max(1.f,mid(tmp,16));cnt+=q[t%15];peak=std::max(peak,cnt);
 }
 std::fill_n(row,320,0.f);std::fill_n(tmp,300,0.f);return peak;
}
