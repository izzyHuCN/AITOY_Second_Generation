#include "idle80.hpp"
extern "C" __declspec(dllexport) int idle80(const int16_t* x,int n) {
   Idle80 gate;
   for(int j=0;j<n&&!gate.veto;j++)gate.add(x[j]);
   return gate.skip();
}
