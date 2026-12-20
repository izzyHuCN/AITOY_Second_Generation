#pragma once
#include <cstdint>
#include <cmath>
namespace clip80 {
struct Stats{
 int count=0,run=0,longest=0,unsupported=0,total=0;
 int prev=0,left=0;
 static int mag(int a){return a<0?-a:a;}
 void push(int sample){
    ++total;
    if(mag(sample)>=32760){
      if(!run)left=prev;
      ++count;++run;if(run>longest)longest=run;
    }else{
      if(run&& (mag(left)<16380||mag(sample)<16380|| (sample<0)!=(left<0) || (sample<0)!=(prev<0)))++unsupported;
      run=0;
    }
    prev=sample;
 }
 bool sparse()const{
    return total>=400&&total<=96000&&count>=1&&count<=8&&count*2000<=total&&longest<=2;
 }
 bool wave()const{return sparse()&&unsupported==0&&!run;}
};
inline bool confident(int reason,int call,int blocked,double delta,double joint,double head){
 return reason==9&&!blocked&&!call&&std::isfinite(delta)&&std::isfinite(joint)&&std::isfinite(head)&&
        delta>=.30&&joint>=.40&&head>=.15;
}
inline bool quality(const Stats&s,bool eligible,bool conflict,int reason,int call,int blocked,double delta,double joint,double head){
 return s.total>=400&&s.total<=96000&&(!s.count || (eligible&&!conflict&&s.wave()&&confident(reason,call,blocked,delta,joint,head)));
}
}
