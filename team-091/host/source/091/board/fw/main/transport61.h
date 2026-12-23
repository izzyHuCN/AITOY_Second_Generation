#pragma once
#include <stdint.h>
#include <string.h>
#include <math.h>
namespace transport61 {
constexpr int weights=682848, max_frames=1601, block=1152, maxline=1650;
constexpr char sha144[]="c78819e532af5510e90444cdc33ae756b617abddb042aed5ff4455737e0c5584";
constexpr char sha145[]="39da3c18a6c7c6ccd097daac6cba009c03f154573b8408e9e0c352f851d5b93a";
enum Reply{Err=-1,Status=1,Start=2,Ack=3,Bound=4,Feature=5,Run=6,Clear=7};
inline uint32_t crc(const uint8_t* src,int n){
  uint32_t v=0xffffffffu;
  for(int j=0;j<n;j++){
    v^=src[j];
    for(int i=0;i<8;i++)v=(v>>1)^((v&1)?0xedb88320u:0u);
  }
  return ~v;
}
inline int num(const char* s){
  if(!s||!*s)return -1;
  int x=0;
  for(;*s;s++){if(*s<'0'||*s>'9'||x>1000000)return -1;x=x*10+*s-'0';}
  return x;
}
inline bool hex(const char* s,int n){
  if(!s||int(strlen(s))!=n)return false;
  for(;*s;s++)if(!(*s>='0'&&*s<='9')&&!(*s>='a'&&*s<='f'))return false;
  return true;
}
inline int b64(char a){
  if(a>='A'&&a<='Z')return a-'A';
  if(a>='a'&&a<='z')return a-'a'+26;
  if(a>='0'&&a<='9')return a-'0'+52;
  return a=='+'?62:a=='/'?63:-1;
}
inline bool decode(const char* s,uint8_t* out,int n){
  int size=int(strlen(s));
  if(n<=0||n>block||size!=4*((n+2)/3))return false;
  int j=0;
  for(int i=0;i<size;i+=4){
    int a=b64(s[i]),b=b64(s[i+1]),c=b64(s[i+2]),d=b64(s[i+3]);
    if(a<0||b<0)return false;
    if(j+1>=n){if(s[i+2]!='='||(b&15))return false;c=0;}
    if(j+2>=n){if(s[i+3]!='='||(c&3))return false;d=0;}
    if(c<0||d<0)return false;
    out[j++]=uint8_t((a<<2)|(b>>4));
    if(j<n)out[j++]=uint8_t((b<<4)|(c>>2));
    if(j<n)out[j++]=uint8_t((c<<6)|d);
  }
  return j==n;
}
struct Session {
  uint8_t* model;
  float* x;
  uint8_t tmp[block];
  int seed,mode,frames,received,total,timeout;
  bool valid,ready;
  char expect[65];
  using Hash=bool(*)(const uint8_t*,int,const char*);
  using Bind=int(*)(const uint8_t*,int,int);
  Hash hash; Bind bind;
  void discard(bool all){
    if(x)memset(x,0,max_frames*40*4);
    if(all||mode==1){
      if(model)memset(model,0,weights);
      valid=false;seed=0;
    }
    ready=false;frames=0;mode=0;received=total=timeout=0;
    memset(expect,0,sizeof expect);memset(tmp,0,sizeof tmp);
  }
  Reply error(){discard(false);return Err;}
  Reply receive(char* s){
    if(!s||!model||!x||!hash||!bind)return error();
    char *save=nullptr;
    auto tok=[&](){return strtok_r(nullptr," ",&save);};
    char* magic=strtok_r(s," ",&save);
    if(!magic||strcmp(magic,"Q61"))return error();
    char* cmd=tok();if(!cmd)return error();
    if(!strcmp(cmd,"STATUS")&&!tok())return Status;
    if(!strcmp(cmd,"CLEAR")&&!tok()){discard(true);return Clear;}
    if(!strcmp(cmd,"LOAD")){
      int id=num(tok());
      if((id!=144&&id!=145)||tok())return error();
      discard(true);seed=id;mode=1;total=weights;
      memcpy(expect,id==144?sha144:sha145,65);return Start;
    }
    if(!strcmp(cmd,"FEATURE")){
      int n=num(tok());const char* digest=tok();
      if(!valid||n<=0||n>max_frames||!hex(digest,64)||tok())return error();
      discard(false);frames=n;mode=2;total=n*40*4;memcpy(expect,digest,65);return Start;
    }
    if(!strcmp(cmd,"PUSH")){
      int off=num(tok());const char* check=tok();const char* data=tok();
      if(!mode||off!=received||off>=total||!hex(check,8)||!data||tok())return error();
      int n=total-off>block?block:total-off;
      if(!decode(data,tmp,n))return error();
      uint32_t expected=0;
      for(int i=0;i<8;i++)expected=expected*16+(check[i]<='9'?check[i]-'0':check[i]-'a'+10);
      if(crc(tmp,n)!=expected)return error();
      uint8_t* dst=mode==1?model:reinterpret_cast<uint8_t*>(x);
      memcpy(dst+off,tmp,n);received+=n;
      memset(tmp,0,sizeof tmp);return Ack;
    }
    if(!strcmp(cmd,"END")){
      if(!mode||received!=total||tok())return error();
      const auto* src=mode==1?model:reinterpret_cast<uint8_t*>(x);
      if(!hash(src,total,expect))return error();
      if(mode==1){
        if(bind(model,weights,seed)!=0)return error();
        mode=0;valid=true;return Bound;
      }
      for(int j=0;j<frames*40;j++)if(!isfinite(x[j])||fabsf(x[j])>10000)return error();
      mode=0;ready=true;return Feature;
    }
    if(!strcmp(cmd,"RUN")){
      int ms=num(tok());
      if(ms<20000||ms>180000||tok()||mode||!valid||!ready)return error();
      if(!hash(model,weights,seed==144?sha144:sha145)||bind(model,weights,seed)!=0){discard(true);return Err;}
      if(!hash(reinterpret_cast<uint8_t*>(x),frames*160,expect))return error();
      ready=false;timeout=ms;return Run;
    }
    return error();
  }
};
}
