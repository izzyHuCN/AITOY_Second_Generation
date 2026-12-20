#include "../../078/gate/gate78.h"
#ifdef _WIN32
#define ABI extern "C" __declspec(dllexport)
#else
#define ABI extern "C"
#endif
// No before/after PCM, labels or dynamic allocation. Per lexeme, return lower and mean scores
// across the phone and character heads only if both point at the same interval.
ABI int evidence(const float*a,const float*b,int t,const uint8_t*lex,int n,float*out){
 if(!a||!b||!out||!lex||t<1||t>801||n<1||n>512)return -1;
 for(int i=0;i<n;i++,lex+=50,out+=4){
   auto c=gate78::align(a,t,29,lex+1,lex[0]);
   auto p=gate78::align(b,t,41,lex+26,lex[25]);
   out[0]=out[1]=-1e5f;out[2]=out[3]=-1;
   if(c.start<0||p.start<0||std::abs(c.start-p.start)>5||std::abs(c.end-p.end)>5||
     c.start>p.end||p.start>c.end)continue;
   out[0]=c.score<p.score?c.score:p.score;out[1]=(c.score+p.score)*.5f;
   out[2]=(c.start+p.start)/2;out[3]=(c.end+p.end+1)/2;
 }
 return 0;
}
