#pragma once
#include <stdint.h>
#include <string.h>

enum class VoiceCommand { None, Cancel, Stop };
struct Dialog {
  int pending=-1,last=-1,token=0,miss=0;
  int64_t until=0;
  void clear(){pending=last=-1;until=0;}
  void cancel(){clear();miss=0;}
  void begin(){clear();++token;}
  const char* result(int q,bool base,double rms,int clipped,int64_t now){
    clear();
    if(q>=0&&q<1000&&base&&rms>10&&!clipped){
      miss=0;pending=q;until=now+20000000;return "candidate";
    }
    bool end=++miss>=2;
    if(end)miss=0;
    return end?"end":"clarify";
  }
  bool expire(int64_t now){if(until && now>=until){cancel();return true;}return false;}
  int take(int t,bool repeat,int64_t now){
    if(expire(now)||t!=token||(!repeat&&pending<0)||(repeat&&last<0)){cancel();return -1;}
    if(!repeat){last=answer[pending];pending=-1;}
    until=now+20000000;return last;
  }
  int command(const char* s,int64_t now){
    bool repeat=!strncmp(s,"REPEAT ",7);
    if(!repeat&&strncmp(s,"YES ",4)){cancel();return -1;}
    const char* p=s+(repeat?7:4);
    if(*p<'1'||*p>'9'){cancel();return -1;}
    int n=0;
    for(;*p;++p){
      if(*p<'0'||*p>'9'||n>99999999){cancel();return -1;}
      n=n*10+(*p-'0');
    }
    return take(n,repeat,now);
  }
};
struct Window {
  bool manual;
  int limit=600;
  void release(int blocks){if(manual&&limit==600&&blocks<520)limit=blocks+80;}
};
struct Interrupt {
  VoiceCommand reason=VoiceCommand::None;
  bool released=false;
  void accept(VoiceCommand c){if(c!=VoiceCommand::None)reason=c;}
  void byte(int c){
    if(c=='~')released=true;
    else accept(c=='^'?VoiceCommand::Stop:VoiceCommand::Cancel);
  }
  bool aborted()const{return reason!=VoiceCommand::None;}
};

