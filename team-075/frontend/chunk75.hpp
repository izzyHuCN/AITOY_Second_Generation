#pragma once
#include "front75.hpp"
namespace front75 {
// Optional host-tested adapter. PCM is written by caller before advance().
// One recording per object. Own storage must hold Capacity samples, be
// exclusively held by caller, and be erased after inference or cancellation.
struct Stream {
 Capture gate{};
 int received=0;
 bool closed=false;
 int16_t* base=nullptr;
 Stop step(int16_t* samples,int valid){
  if(closed||!samples||valid!=160||received>Capacity-160||(base&&samples!=base+received)){
   closed=true;gate.status=Error;return Error;
  }
  if(!base)base=samples;
  received+=valid;
  if(received%H==0){
   Stop s=gate.push(base+received-H);
   if(s!=More)closed=true;
  }
  return gate.status;
 }
 void cancel(){closed=true;gate.status=Error;}
 Result render(Workspace& s){
  if(!closed||!base||gate.status==Error||received!=H*gate.count)return {};
  const auto r=finish(gate,base,received,s);
  gate.status=Error;base=nullptr;
  return r;
 }
};
}
