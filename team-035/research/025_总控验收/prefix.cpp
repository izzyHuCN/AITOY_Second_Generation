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
struct Pair {float b,l;};
struct Prefix {
 vector<int> order,common;
 vector<Pair> cache;
 vector<float> score;
 int edges=0;
 Prefix(const vector<vector<int>>& words,int depth,int frames):
 order(words.size()),common(words.size()),cache((depth+1)*(frames+1)),score(words.size()){
  iota(order.begin(),order.end(),0);
  sort(order.begin(),order.end(),[&](int a,int b){return words[a]<words[b];});
  for(int i=0;i<(int)order.size();i++){
   auto& w=words[order[i]];int n=0;
   if(i){auto& v=words[order[i-1]];while(n<(int)min(w.size(),v.size())&&w[n]==v[n])n++;}
   common[i]=n;edges+=int(w.size())-n;
  }
 }
 void process(const ZdEngine& e,const float* x,int T,int V){
  int pitch=T+1;
  assert(cache.size()>=size_t(e.max_label_len+1)*pitch && T>0);
  cache[0]={0,ZD_NEG};
  for(int t=1;t<=T;t++)cache[t]={cache[t-1].b+x[(t-1)*V],ZD_NEG};
  for(int i=0;i<e.n_labels;i++){
   int idx=order[i],n=e.offsets[idx+1]-e.offsets[idx];
   const int32_t* w=e.ids+e.offsets[idx];
   for(int j=common[i];j<n;j++){
    auto* p=cache.data()+j*pitch;auto* u=p+pitch;
    bool jump=j>0&&w[j]!=w[j-1];
    Pair prev={ZD_NEG,ZD_NEG};
    if(j>=T){u[T]=prev;continue;}
    u[j]=prev;
    for(int t=j;t<T;t++){
     float a=x[t*V+w[j]],b=x[t*V];
     float emit=logadd_engine(&e,prev.l+a,p[t].b+a);
     if(jump)emit=logadd_engine(&e,emit,p[t].l+a);
     prev={logadd_engine(&e,prev.b+b,prev.l+b),emit};
     u[t+1]=prev;
    }
   }
   Pair last=cache[n*pitch+T];
   score[idx]=T<n+e.repeats[idx]?ZD_NEG:logadd_engine(&e,last.b,last.l);
  }
 }
};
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
 Prefix trial(words,depth,ZD_MAX_FRAMES);
 cerr<<ids.size()<<" labels, "<<trial.edges<<" edges, depth "<<depth<<", base workspace "<<ws.size()<<endl;
 ifstream list("manifest.tsv");string id,path;ofstream file(argv[2]);
 file<<"id,T,original_ms,prefix_ms,unequal,cache_bytes\n";
 int i=0;
 while(list>>id>>path){
  ifstream inp(path,ios::binary);int T=get32(inp),V=get32(inp);assert(T>0&&T<=ZD_MAX_FRAMES&&V==29);
  vector<float>x(T*V);inp.read((char*)x.data(),x.size()*4);assert(inp);
  ZdResult result;double ms[2]={};
  for(int k=0;k<2;k++){
   int mode=(i+k)%2;auto a=chrono::steady_clock::now();
   if(mode)trial.process(e,x.data(),T,V);
   else assert(zd_process(&e,x.data(),T,V,&result)==0);
   ms[mode]=chrono::duration<double,milli>(chrono::steady_clock::now()-a).count();
  }
  int diff=0;for(int j=0;j<n;j++)diff+=ref[j]!=trial.score[j];
  file<<id<<","<<T<<","<<ms[0]<<","<<ms[1]<<","<<diff<<","<<(depth+1)*(T+1)*sizeof(Pair)<<endl;
  i++;
 }
 assert(i==200);
}
