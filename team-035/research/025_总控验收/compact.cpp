// PC comparison. Input and workspace allocation, library compilation excluded.
#include "../013/ZCode-B/core/zd_core.cpp"
#include <algorithm>
#include <cassert>
#include <chrono>
#include <fstream>
#include <iostream>
#include <numeric>
#include <vector>
using namespace std;
#include "compact.h"
int get32(ifstream& f){int x;f.read((char*)&x,4);assert(f);return x;}
int main(int argc,char**argv){
 assert(argc==3);ifstream f("labels.bin",ios::binary);get32(f);int n=get32(f);assert(n==1000);
 vector<vector<int>> words(n); vector<int32_t> ids; vector<uint32_t> off{0};vector<uint16_t> rep(n);vector<uint8_t> it(n);int depth=0;
 for(int i=0;i<n;i++){
  int m=get32(f);assert(m>0&&m<200);depth=max(depth,m);
  for(int j=0;j<m;j++){int v=get32(f);assert(v>0&&v<29);rep[i]+=j&&v==ids.back();ids.push_back(v);words[i].push_back(v);}
  off.push_back(ids.size());
 }
 vector<float> ref(n),lut(1025);zd_fill_logadd_table(lut.data(),1025);
 ZdConfig cfg{8,atoi(argv[1]),lut.data(),1025,[](void* p,int i,float raw){((float*)p)[i]=raw;},ref.data()};
 vector<unsigned char> ws(zd_workspace_bytes(n,depth,8));ZdEngine e{};
 assert(zd_init(&e,ids.data(),off.data(),it.data(),rep.data(),n,29,depth,ws.data(),ws.size(),&cfg)==0);
 Compact trial;trial.init();
 cerr<<"workspace "<<sizeof(trial)<<" B, base "<<ws.size()<<endl;
 ifstream list("manifest.tsv");string id,path;ofstream file(argv[2]);
 file<<"id,T,original_ms,compact_ms,top1_change,top3_change,threshold_change,max_norm_diff\n";
 int i=0;
 while(list>>id>>path){
  ifstream inp(path,ios::binary);int T=get32(inp),V=get32(inp);assert(T>0&&T<=ZD_MAX_FRAMES&&V==29);
  vector<float>x(T*V);inp.read((char*)x.data(),x.size()*4);assert(inp);
  vector<float> scores(n);vector<int32_t> px(T*V); ZdResult result;double ms[2]={};
  for(int k=0;k<2;k++){
   int mode=(i+k)%2;auto a=chrono::steady_clock::now();
   if(mode){
    for(int u=0;u<T*V;u++){assert(std::isfinite(x[u])&&x[u]>=-200&&x[u]<=0);px[u]=int32_t(std::lround(x[u]*4096));}
    for(int j=0;j<n;j++)scores[j]=trial.one(ids.data()+off[j],int(words[j].size()),rep[j],px.data(),T,V);
   }
   else assert(zd_process(&e,x.data(),T,V,&result)==0);
   ms[mode]=chrono::duration<double,milli>(chrono::steady_clock::now()-a).count();
  }
  ZdTop3 top={{ZD_NEG,ZD_NEG,ZD_NEG},{-1,-1,-1},0};
  float err=0;
  for(int j=0;j<n;j++){
   assert(isfinite(ref[j])==isfinite(scores[j]));
   if(isfinite(ref[j]))err=max(err,abs(ref[j]-scores[j])/words[j].size());
   top3_add(&top,scores[j]/words[j].size(),j);
  }
  bool changed=false;
  for(int j=0;j<3;j++)changed|=top.idx[j]!=result.top3[j].index;
  float g=top.s[0]-top.s[1],rg=result.top3[0].norm-result.top3[1].norm;
  bool flip=(scores[top.idx[0]]/T>=-.90f)!=(ref[result.top3[0].index]/T>=-.90f);
  for(float b:{.20f,.40f,.50f})flip|=(g>=b)!=(rg>=b);
  file<<id<<","<<T<<","<<ms[0]<<","<<ms[1]<<","<<(top.idx[0]!=result.top3[0].index)<<","<<changed<<","<<flip<<","<<err<<endl;
  i++;
 }
 assert(i==200);
}
