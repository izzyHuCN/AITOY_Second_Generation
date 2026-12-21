// Desktop only. Synthetic CTC peaks check table wiring, never acoustic accuracy.
#include <cassert>
#include <cstdio>
#include <vector>
#include <limits>
#include "src/retry91.h"
#ifndef _MSC_VER
#define __declspec(x)
#endif
#include "src/rank91.cpp"
int main(){
  static_assert(sizeof(starts83)/sizeof(starts83[0])==5001);
  assert(rank91bytes()==57620);
  int id[3],v[3],all[3],p[3];
  Front88 f{}; Retry91 retry{};
  std::vector<int16_t> zero(320*150,0);
  for(int i=0;i<150;i++){
    f.push(zero.data()+i*320);
    retry.step(f,true);
    assert(!f.supported() && retry.from==-1);
  }
  for(int k=0;k<5000;k++){
    int start=starts83[k],len=starts83[k+1]-start;
    assert(len>0 && len<=MAX83);
    int n=2*len+1;
    std::vector<float> z(1025*n,-18.f);
    for(int i=0;i<n;i++){
      int t=i%2?labels83[start+i/2]:1024;
      assert(t>0 && t<=1024);
      z[i*1025+t]=4.f;
    }
    assert(rank91(z.data(),n,id,v)==0 && id[0]==k+1);
    if(k%199==0 || k==4999){
      assert(exhaustive91(z.data(),n,all,p)==0);
      for(int j=0;j<3;j++)assert(all[j]==id[j] && v[j]==p[j]);
    }
  }
  float x[1025]={};
  x[0]=std::numeric_limits<float>::quiet_NaN();
  assert(rank91(x,1,id,v)==-2 && id[0]==0);
  puts("PASS synthetic 5000 slots, exhaustive subset, silence and NaN");
}
