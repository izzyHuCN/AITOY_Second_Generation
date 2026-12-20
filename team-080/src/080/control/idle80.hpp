#pragma once
#include <cstdint>
// Shadow only. Complete 6s 16k mono from legacy detector with no early endpoint.
// Look for an isolated single-sample transient + very smooth residual only.
// Never returns true with ADC near full scale, partial window, or onset spanning frames.
struct Idle80 {
 int samples=0,peak=0,loud=0,first_index=-1,last_index=-1,prev=0;
 int64_t first_e=0,e=0,d=0;
 int64_t max_d=0,sum_d=0;
 bool veto=false;
 void add(int x){
    if(veto)return;
    int v=x<0?-x:x;
    if(v>=32760){veto=true;return;}
    if(samples<320){
       if(v>peak)peak=v;
       first_e+=x*x;
       if(v>800){if(first_index<0)first_index=samples;last_index=samples;}
    }else{
       if(v>800){veto=true;return;}
       e+=x*x;
       if(samples%320)d+=(x-prev)*(x-prev);
       if(samples%320==319){
          if(e>320*300*300 || d>320*38*38){veto=true;return;}
          if(d>max_d)max_d=d;
          sum_d+=d;
          if(e>320*200*200)loud++;
          if(loud>4){veto=true;return;}
          e=0;d=0;
       }
    }
    prev=x;samples++;
 }
 bool skip()const{
    return !veto&&samples==96000&&
#ifdef STATIONARY80
           299LL*max_d*10<=sum_d*16&&
#endif
           first_index>=0&&last_index-first_index<16&&peak>3500&&
           first_e>=320*197*197&&first_e<4LL*peak*peak;
 }
};
