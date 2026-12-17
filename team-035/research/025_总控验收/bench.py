from pathlib import Path
q=Path(__file__).resolve().parent
s=(q/'prefix.cpp').read_text(encoding='utf8')
s=s[:s.index('struct Pair')]+'#include "compact.h"\n'+s[s.index('int get32'):]
s=s[:s.index(' Prefix trial')]+''' Compact trial;trial.init();
 cerr<<"workspace "<<sizeof(trial)<<" B, base "<<ws.size()<<endl;
 '''+s[s.index('ifstream list'):]
s=s.replace('unequal,cache_bytes','top1_change,top3_change,threshold_change,max_norm_diff')
s=s.replace('ZdResult result;', 'vector<float> scores(n);vector<int32_t> px(T*V); ZdResult result;')
s=s.replace('if(mode)trial.process(e,x.data(),T,V);','''if(mode){
    for(int u=0;u<T*V;u++){assert(std::isfinite(x[u])&&x[u]>=-200&&x[u]<=0);px[u]=int32_t(std::lround(x[u]*4096));}
    for(int j=0;j<n;j++)scores[j]=trial.one(ids.data()+off[j],int(words[j].size()),rep[j],px.data(),T,V);
   }''')
s=s[:s.index('  int diff=0;')]+'''  ZdTop3 top={{ZD_NEG,ZD_NEG,ZD_NEG},{-1,-1,-1},0};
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
'''
(q/'compact.cpp').write_text(s.replace('prefix_ms','compact_ms'),encoding='utf8')
