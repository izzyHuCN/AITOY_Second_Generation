#include "clip80.h"
#include "../../079/semantic/align79.cpp"
// Clip statistics accumulated over the exact PCM prefix consumed by 074.
ABI int flags(const int16_t *x,int n,int *z,int reason,int call,int blocked,double delta,double joint,double head,int offer,int conflict){
 if(!x||!z||n<400||n>96000)return -1;
 clip80::Stats s;
 for(int i=0;i<n;i++)s.push(x[i]);
 z[0]=s.count;z[1]=s.longest;z[2]=s.unsupported+int(s.run!=0);
 z[3]=s.sparse();z[4]=s.wave();z[5]=clip80::confident(reason,call,blocked,delta,joint,head);
 z[6]=clip80::quality(s,offer,conflict,reason,call,blocked,delta,joint,head);return 0;
}
