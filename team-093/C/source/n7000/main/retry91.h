#pragma once
#include "front88.h"
// Publish only immutable PCM offsets. No change to VAD, final crop or endpoint.
struct Retry91 {
 int from=-1,stable=0,written=0,retry=0,prior=-1;
 void step(const Front88& f,bool enabled){
    const int a=f.begin(),b=f.end(f.n*320);
    stable=prior==a?stable+1:0;
    prior=a;
    if(f.stream_ready()){from=f.stream_begin();written=f.stream_end();}
    if(f.stream_invalid()){
      if(!enabled){from=-1;written=0;return;}
      if(from!=a || written>b){from=-1;written=0;}
      if(from<0&&retry<2&&stable>=4&&f.hi-f.lo>=15&&f.supported()){from=a;++retry;}
      if(from==a)written=std::max(written,(f.hi-2)*320);
    }
 }
};
