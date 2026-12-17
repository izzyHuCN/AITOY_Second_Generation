// Research kernel. Rows are indexed by frames consumed. All scores are Q8 integers.
// Compile schedule off-device, store in flash. Timing excludes the offline compilation.
#include <cstdint>
#include <algorithm>
struct Op{uint8_t label,parent,dest,depth,tail,pad;int16_t terminal;};
static_assert(sizeof(Op)==8);
extern "C" __declspec(dllexport) int run(const int16_t *px,const int16_t *stay,int T,const Op* plan,int count,int32_t* work,int rows,int32_t* result,int n){
 if(!px||!stay||!plan||!work||!result||T<1||T>801||rows<2||n<1||count<1)return -1;
 const int stride=T+1;
 work[0]=0;
 for(int i=1;i<=T;i++)work[i]=work[i-1]+px[i-1];
 for(int j=0;j<count;j++){
  const Op& o=plan[j];
  if(o.label<1||o.label>28||o.parent>=rows||o.dest>=rows||!o.depth||o.depth>64||o.terminal>=n)return -2;
  int last=T-o.tail;
  if(o.depth>last){if(o.terminal>=0)result[o.terminal]=-1000000000;continue;}
  auto p=work+o.parent*stride;
  auto dest=work+o.dest*stride;
  auto x=px+o.label*T;
  auto s=stay+o.label*T;
  // No state before depth can be reached. The last tail frames are reserved
  // for the shortest valid descendant. Parent depth can be reused in-place.
  int i=o.depth-1;
  int next=p[i]+x[i];
  for(++i;i<last;i++){
   int emit=p[i]+x[i];
   dest[i]=next;
   next=std::max(next+s[i],emit);
  }
  dest[last]=next;
  if(o.terminal>=0)result[o.terminal]=next;
 }
 return 0;
}
