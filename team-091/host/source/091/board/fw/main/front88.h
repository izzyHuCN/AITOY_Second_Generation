#pragma once
#include "front87.h"

// O 088, 16k mono. Same contiguous 320-sample input blocks as Front87.
// Never classify an empty LM string by the existence of a top acoustic ID.
static inline bool hasTranscript88(const char *text){
 if(!text)return false;
 while(*text){
  unsigned char c=(unsigned char)*text++;
  if((c>='A'&&c<='Z')||(c>='a'&&c<='z')||(c>='0'&&c<='9'))return true;
 }
 return false;
}
struct Front88:Front87 {
 int detached=0,unfiltered=0,stable88=0,previous88=-1;
 int start88=-1,committed88=0;
 bool invalid88=false;
 bool stream_ready()const{return start88>=0&&!invalid88;}
 int stream_begin()const{return start88;}
 int stream_end()const{return committed88;}
 bool stream_invalid()const{return invalid88;}
 bool evidence() const{
  if(!Front87::supported())return false;
  int noise=std::max({floor[0],floor[1],floor[2]});
  // Correlated two-frame windows should overlap active bands, not just padding.
  int yes=0,streak=0,bestp=0;
  for(int i=std::max(1,lo-1);i<hi;i++){
   bool hot=false;
   for(int k=0;k<3;k++) hot|=level[k][i]*10>=14*floor[k]+40;
   bool ok=hot&&periodic[i];
   yes+=ok;streak=ok?streak+1:0;
   bestp=std::max(bestp,streak);
  }
  if(strongest>=noise*12||strongest<noise*4||hi-lo<40||hits*4>=hi-lo)return true;
  return yes>=6&&bestp>=3;
 }
 bool supported() const{return evidence();}
 bool early() const{return supported()&&n-hi>=10+extra/2;}
 bool push(const int16_t*x){
  if(n>=300)return false;
  if(unfiltered)hi=unfiltered;
  bool done=Front87::push(x);
  unfiltered=hi;
  int noise=std::max({floor[0],floor[1],floor[2]});
  // Only trim a detached tail after a clearly voiced anchor. Extend again
  // immediately when speech resumes. Never shorten the recording deadline.
  detached=0;
  if(voice()&&strongest>=noise*12&&hi-lo>20){
   int anchor=0,limit=std::max(noise*3,strongest/5);
   for(int i=hi-1;i>=lo;i--){
    if(std::min(energy[i],energy[i-1])>=limit){anchor=i+1;break;}
   }
   if(anchor>lo&&hi-anchor>=18){
    int prev=0,stop=anchor;
    for(int i=anchor;i<hi;i++){
     bool active=energy[i]>=std::max(6,std::min(480,strongest/12));
     if(active&&prev){
      if(i-1-stop>=15)break;
      stop=i+1;
     }
     prev=active;
    }
    // A real continuation, even soft, should override a provisional crop.
    int yes=0;
    if(hi-stop>=16){
     for(int i=stop+10;i<hi;i++){
      if(periodic[i])++yes;
     }
     int count=0,broad=0,low=0,quiet=0,top=0,bottom=65536;
     for(int i=stop;i<hi;i++){
      low=energy[i]<=std::max(noise*2,strongest/60)?low+1:0;
      quiet=std::max(quiet,low);
     }
     for(int i=stop+10;i<hi;i++){
      if(energy[i]>=std::max(6,std::min(480,strongest/12))){
       count++;
       bottom=std::min(bottom,energy[i]);top=std::max(top,energy[i]);
       broad+=level[2][i]==energy[i]&&level[0][i]*5>energy[i]&&level[0][i]*2<energy[i]&&level[1][i]*3>energy[i]&&level[1][i]*4<3*energy[i];
      }
     }
     if(yes==0&&stop-lo>=10&&count>=4&&count<=14&&broad==count&&quiet>=8&&top*2<bottom*3){
      hi=stop+1;
      detached=unfiltered-hi;
     }
    }
   }
  }
  if(!invalid88){
   stable88=begin()==previous88?stable88+1:0;
   previous88=begin();
   if(start88<0&&hi-lo>=15&&stable88>=10&&supported())start88=begin();
   if(start88>=0){
    if(begin()!=start88||end(n*320)<committed88)invalid88=true;
    else committed88=std::max(committed88,(hi-2)*320);
   }
  }
  return done&&supported();
 }
};

