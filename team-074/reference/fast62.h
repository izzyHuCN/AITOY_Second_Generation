#pragma once
#include "profile62.h"
#include "../../../../060/board/net60.h"
#ifdef Q60_HOST
#define EX62 extern "C" __declspec(dllexport)
#else
#include "esp_timer.h"
#include "esp_rom_crc.h"
#define EX62 extern "C"
#endif
namespace fast62 {
// One serial runner. Never use these globals concurrently.
static Stats62 st;
static int8_t* cache;
static int capacity;
alignas(16) static q60::Scratch hot;
alignas(16) static int8_t act[320];
static int8_t* packed; // 64 x 208 convolution + four 512-wide matrices, within Front.
inline int64_t tick(){
#ifdef Q60_HOST
  return std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
#else
  return esp_timer_get_time();
#endif
}
template<int N> inline int32_t scalar(const int8_t* q,const int8_t* w){
  static_assert(N>0 && N<=512 && 512*128*128<INT32_MAX);
  int32_t acc=0;
  for(int i=0;i<N;i++)acc+=int(q[i])*int(w[i]);
  return acc;
}
template<int N> inline int32_t dot(const int8_t* q,const int8_t* w){
  static_assert(N>=16 && N<=512);
  if(!st.mode || ((uintptr_t(q)|uintptr_t(w))&15)) {
    ++st.scalar_rows;return scalar<N>(q,w);
  }
  ++st.vector_rows;
  int32_t acc;
#ifdef Q60_HOST
  acc=0;
  for(int i=0;i<(N&~15);i+=16)acc+=scalar<16>(q+i,w+i);
#else
  // Stream exactly N/16 chunks. Last MAC has no fused read.
  const int8_t* x=q;const int8_t* y=w;
  int loops=N/16-1;
  asm volatile(
    "ee.zero.accx\n"
    "ee.vld.128.ip q1, %1, 16\n"
    "loopnez %3, 1f\n"
    "ee.vld.128.ip q0, %0, 16\n"
    "ee.vmulas.s8.accx.ld.ip q1, %1, 16, q0, q1\n"
    "1: ee.vld.128.ip q0, %0, 16\n"
    "ee.vmulas.s8.accx q0, q1\n"
    "nop\n"
    "rur.accx_0 %2\n"
    : "+&r"(x),"+&r"(y),"=&r"(acc) : "r"(loops) : "memory");
#endif
  if constexpr(N%16)acc+=scalar<N%16>(q+(N&~15),w+(N&~15));
  return acc;
}
inline void reset() {
  int mode=st.mode;
  st={};st.mode=mode;st.cache_bytes=mode==2?capacity:0;
}
template<int N> bool test(int8_t* a,int8_t* b){
  for(int j=0;j<=16;j++){
    const int8_t* x=a+j%16;const int8_t* y=b+(j==16?1:j%16);
    int64_t ref=0;for(int k=0;k<N;k++)ref+=int(x[k])*int(y[k]);
    if(dot<N>(x,y)!=ref)return false;
  }
  return true;
}
}
EX62 int config62(int mode,void* mem,int bytes){
  using namespace fast62;
  if(mode<0||mode>2||(mode==2&&(!mem||uintptr_t(mem)%16||bytes<73728||bytes>270336||bytes%256)))return -1;
  cache=static_cast<int8_t*>(mem);capacity=bytes;
  st.mode=mode;reset();return 0;
}
EX62 void clear62(){
  using namespace fast62;
  memset(&hot,0,sizeof hot);memset(act,0,sizeof act);
  if(cache&&capacity>0)memset(cache,0,capacity);
}
EX62 const Stats62* stats62(){return &fast62::st;}
EX62 int check62(){
  using namespace fast62;
  alignas(16) int8_t a[528],b[528];
  uint32_t u=6209;
  const Stats62 before=st;st.mode=1;reset();
  int ok=1;
  for(int k=0;k<20;k++){
    for(int j=0;j<528;j++){
      u=1664525u*u+1013904223u;a[j]=k<4?(k&1?-128:127):int8_t(u>>24);
      u=1664525u*u+1013904223u;b[j]=k<4?(k&2?-128:127):int8_t(u>>24);
    }
    ok&=test<16>(a,b)&&test<96>(a,b)&&test<200>(a,b)&&test<208>(a,b)&&test<256>(a,b)&&test<320>(a,b)&&test<512>(a,b);
  }
  ok&=st.vector_rows==140 && st.scalar_rows==2240;st=before;
  return ok?2380:0;
}
