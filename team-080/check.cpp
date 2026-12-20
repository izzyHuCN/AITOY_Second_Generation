// Host checks. No microphone, serial, network or data files.
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include "src/080/semantic/clip80.cpp"
#include "src/080/control/idle80.hpp"
#define NARROW79
#include "src/079/control/pulse.hpp"
#ifdef NDEBUG
#error Assertions required
#endif
int main(){
  std::vector<int16_t> x(96000);
  int z[7]={};
  x[22]=32767;
  assert(flags(x.data(),96000,z,9,0,0,.8,.8,.8,1,0)==0);
  assert(z[0]==1&&z[1]==1&&z[2]==1&&!z[6]);
  x[21]=x[23]=20000;
  assert(flags(x.data(),96000,z,9,0,0,.8,.8,.8,1,0)==0&&z[6]);
  assert(flags(x.data(),96000,z,9,0,0,.8,.8,.8,1,1)==0&&!z[6]);
  uint8_t lex[50]={};lex[0]=2;lex[25]=2;
  lex[1]=lex[26]=3;lex[2]=lex[27]=4;
  float a[29*4]={},b[41*4]={},out[4]={};
  a[3]=b[3]=9;a[29+4]=b[41+4]=9;
  assert(evidence(a,b,4,lex,1,out)==0&&out[0]>-1&&out[2]>=0&&out[3]>=out[2]);
  assert(evidence(a,b,0,lex,1,out)<0);
  std::fill(x.begin(),x.end(),0);
  x[5]=20500;
  Idle80 gate;
  for(auto sample:x)gate.add(sample);
  assert(gate.skip());
  assert(!suppress79(x.data(),96000));
  for(int j=9000;j<14000;j++)x[j]=int16_t(1800*std::sin(.15*j));
  Idle80 speech;
  for(auto sample:x)speech.add(sample);
  assert(!speech.skip());
  assert(suppress79(x.data(),96000)>0 && x[5]==0);
  std::puts("PASS: clip, conflict, alignment, isolated onset and speech");
}
