// Best local CTC Viterbi evidence relative to unrestricted frame maximum.
// First and last frames are free. No transcript, prompt or reference required.
#include <cmath>
#include <algorithm>
#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C"
#endif
API int spot(const float* x,int t,int c,const unsigned char* dict,int n,float* out) {
 if(!x||!out||!dict||t<1||t>801||(c!=29&&c!=41)||n<1||n>512)return -1;
 float mx[801];
 for(int j=0;j<t;j++)mx[j]=*std::max_element(x+j*c,x+(j+1)*c);
 for(int i=0;i<n;i++){
   const auto* y=dict+32*i;int len=y[0];
   if(!len||len>31)return -2;
   for(int k=1;k<=len;k++)if(!y[k]||y[k]>=c)return -3;
   float d[64];std::fill_n(d,64,-1e6f);d[0]=0;
   float best=-1e6f;
   for(int j=0;j<t;j++){
     const float* a=x+j*c;
     for(int k=2*len-1;k>0;k--){
       int h=k/2+1,l=k%2?y[h]:0;
       float b=std::max(d[k],d[k-1]);
       if(l&&h>1&&l!=y[h-1])b=std::max(b,d[k-2]);
       d[k]=b+(a[l]-mx[j]);
     }
     best=std::max(best,d[2*len-1]);
   }
   out[i]=best/len;
 }
 return 0;
}
