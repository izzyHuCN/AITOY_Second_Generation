#include "chunk76.hpp"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <chrono>
#include <cstdlib>
#include <initializer_list>
using namespace front76;
static Workspace s;
static int16_t memory[Capacity+2],*pcm=memory+1;
int main(){
 s.init();memory[0]=1122;memory[Capacity+1]=1234;
 float err=0;
 for(int i=0;i<N;i++){s.re[i]=std::sin(i*.21f);s.im[i]=0;}
 s.fft(false);s.fft(true);
 for(int i=0;i<N;i++)err=hi(err,std::fabs(s.re[i]/N-std::sin(i*.21f)));
 assert(err<.00005f);
 int good=0,empty=0,delayed=0;
 // A short leading click followed by two voiced segments, with a half-second pause.
 for(int v:{150,500,4000,22000}){
  for(int delay:{1600,16000,30400,46400}){
   for(int offset=0;offset<320;offset+=5){
    memset(pcm,0,sizeof(int16_t)*Capacity);
    pcm[240]=32760;
    int a=delay+offset,b=a+7200,c=b+8000,d=c+7200;
    for(int i=a;i<d;i++)if(i<b||i>=c)pcm[i]=int16_t(v*std::sin(.083*i));
    Stream t;
    for(int j=0;j<Capacity&&t.step(pcm+j,160)==More;j+=160){}
    auto r=t.render(s);
    if(delay<40000){
     assert(r.accepted&&r.begin<=a&&r.end>=d&&r.consumed>=d);
     good++;
    }else{
     assert(r.accepted&&r.begin<=a&&r.end>=d&&r.consumed>=d);delayed++;
    }
    assert(!t.render(s).accepted);
    assert(memory[0]==1122&&memory[Capacity+1]==1234);
   }
  }
 }
 for(int offset=0;offset<320;++offset){
   memset(pcm,0,sizeof(int16_t)*Capacity);
   for(int j=0;j<144;j++)pcm[15040+offset+j]=int16_t(12000*std::sin(.33*j));
   Stream t;
   for(int j=0;j<Capacity&&t.step(pcm+j,160)==More;j+=160){}
   auto r=t.render(s);assert(!r.accepted&&r.consumed==80000);empty++;
 }
 for(int n=0;n<500;++n){
  Stream u;
  for(int j=0;j<n;++j)assert(u.step(pcm+160*j,160)==More);
  u.cancel();assert(!u.render(s).accepted&&u.step(pcm,160)==Error);
 }
 Stream u;assert(u.step(nullptr,160)==Error);
 Stream v;assert(v.step(pcm,159)==Error);
 Stream w;assert(w.step(pcm,160)==More&&w.step(pcm+161,160)==Error);
 Stream z;assert(z.step(pcm,160)==More&&!z.render(s).accepted);
 Stream raw;
 for(int j=0;j<Capacity;j++)pcm[j]=int16_t(32768*std::sin(.12*j)*(.65+.30*std::sin(.008*j)));
 for(int j=0;j<Capacity&&raw.step(pcm+j,160)==More;j+=160){}
 assert(raw.received==Capacity&&raw.gate.status==Limit);
 raw.render(s);
 assert(memory[0]==1122&&memory[Capacity+1]==1234);
 printf("stream=%zu workspace=%zu FFTerr=%.8f two_burst=%d short_pulse=%d late=%d cancel=500\n",sizeof(Stream),sizeof(Workspace),err,good,empty,delayed);
}
