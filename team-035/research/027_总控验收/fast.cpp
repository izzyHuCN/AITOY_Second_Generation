// PC research. Relaxed CTC: one state per character, blank and repeat share a state.
// Inputs are validated Q8 log probabilities and a precomputed stay table.
#include <algorithm>
#include <cstdint>
extern "C" __declspec(dllexport) int shortlist(const int16_t* x,const int16_t* stay,int T,const uint8_t* labels,const int* offsets,int N,int* result){
 if(!x||!stay||!labels||!offsets||!result||T<=0||T>801||N!=1000||offsets[0]!=0)return -1;
 constexpr int neg=-1000000000;
 for(int i=0;i<N;i++){
  int n=offsets[i+1]-offsets[i];if(n<1||n>64)return -2;
  auto w=labels+offsets[i];
  for(int j=0;j<n;j++)if(w[j]<1||w[j]>28)return -3;
  int32_t a[65];std::fill(a,a+n+1,neg);a[0]=0;
  for(int t=0;t<T;t++){
   auto p=x+t*29,b=stay+t*29;
   for(int j=std::min(n,t+1);j>=std::max(1,n-(T-1-t));--j){
    int v=w[j-1];a[j]=std::max(a[j]+b[v],a[j-1]+p[v]);
   }
   a[0]+=p[0];
  }
  result[i]=n>T?neg:a[n];
 }
 return 0;
}
