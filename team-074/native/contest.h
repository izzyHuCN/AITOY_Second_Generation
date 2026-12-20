#pragma once
#include <cmath>
#include <stdint.h>
using Word74=uint8_t[2][40];
#include "lex74.h"

namespace policy74 {
inline float high(float a,float b){return a>b?a:b;}
inline float low(float a,float b){return a<b?a:b;}
constexpr int lim=156;
struct Scratch {float maximum[lim],end[lim],lead[lim],state[81];};
// Bounded prefix/suffix Viterbi, same word ending for both hypotheses.
inline void curve(Scratch &s,const float* lp,int t,int c,const uint8_t*y,bool reverse,float* out){
  int n=y[0];for(int j=0;j<=2*n;j++)s.state[j]=-1e7f;
  s.state[0]=0;
  for(int i=0;i<t;++i){
    int f=reverse?t-1-i:i;
    const float* p=lp+c*f;
    for(int j=2*n;j>0;--j){
      int k=reverse?n-j/2:1+j/2;
      int id=(j&1)?y[k]:0;
      float u=high(s.state[j],s.state[j-1]);
      if(id&&j>1&&id!=y[k+(reverse?1:-1)])u=high(u,s.state[j-2]);
      s.state[j]=u+(p[id]-s.maximum[f]);
    }
    s.state[0]+=p[0]-s.maximum[f];
    out[f]=high(s.state[2*n],s.state[2*n-1]);
  }
}
inline int contest(int word,int literal,const float*const* x,int t,Scratch& s,bool(*stop)(void*),void* ctx){
  if(!word||t<10||t>lim)return 0;
  float joint[17]={};
  float cue=0;
  for(int h=0;h<2;h++){
    int c=h?41:29;
    for(int i=0;i<t;i++){
      const float*p=x[h]+i*c;float m=p[0];for(int j=1;j<c;j++)m=high(m,p[j]);s.maximum[i]=m;
    }
    const auto *tail=suffix74[word-1][h];
    curve(s,x[h],t,c,tail,true,s.end);
    int boundary=0;
    for(int j=1;j<t;j++)if(s.end[j]>s.end[boundary])boundary=j;
    float start=-100.f,mid=-100.f,finish=-100.f;
    for(int j=0;j<=boundary&&j<t;j++){
      const float *a=x[h]+j*c;
      finish=high(finish,mid+a[h?15:8]);
      mid=high(mid,start+high(a[h?24:16],a[h?32:22]));
      start=high(start,a[h?10:6]);
    }
    cue+=finish;
    for(int i=0;i<17;i++){
      if(stop(ctx))return -1;
      const auto *p=prefix74[i==16?literal:i][h];
      curve(s,x[h],t,c,p,false,s.lead);
      float best=-1e7f;
      for(int j=1;j<t-1;j++){
        float gap=high(x[h][j*c],x[h][j*c+1])-s.maximum[j];
        best=high(best,s.lead[j-1]+gap+s.end[j+1]);
      }
      joint[i]+=best/sqrtf(float(1+p[0]+tail[0]));
    }
  }
  float no=-1e7f,yes=-1e7f;
  for(int i=0;i<16;i++){if(i<5)yes=high(yes,joint[i]);else no=high(no,joint[i]);}
  yes=high(yes,joint[16]);
  return no>yes-0.35f || (literal==2&&cue>-10.0f);
}

} // policy74
