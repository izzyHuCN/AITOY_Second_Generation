#include <cstdint>
#include <cmath>
#include <algorithm>
// Numeric token strings, 0-terminated; space=1. No question or speaker id.
extern "C" __declspec(dllexport)
int rank43(const uint8_t *labels,const uint8_t *free_path,const float *raw,
           int n,float peak,const float *w,float *out){
    if(n<1 || n>801)return -1;
    int gl=0,gs=0;
    while(gl<64 && free_path[gl])gs+=free_path[gl++]==1;
    float best=-INFINITY;
    for(int j=0;j<32;j++){
        auto a=labels+j*65;
        uint8_t dp[65];
        for(int i=0;i<=gl;i++)dp[i]=i;
        int l=0,sp=0;
        while(l<64 && a[l]){
            int prev=dp[0];dp[0]=l+1;
            for(int i=1;i<=gl;i++){
                int old=dp[i];
                dp[i]=std::min(prev+(a[l]!=free_path[i-1]),1+std::min(old,(int)dp[i-1]));
                prev=old;
            }
            sp+=a[l++]==1;
        }
        if(!l)return -2;
        float e=float(dp[gl])/std::max(gl,l),s=raw[j]/l;
        float f[12]={s+2,raw[j]/n+1,(peak-raw[j])/l-1,l/24.f-1,l*4.f/n-1,
                 float(std::abs(l-gl))/std::max(l,gl),e,e*e,j/31.f,std::abs(sp-gs)/5.f,peak/n,n/100.f-1};
        for(float &v:f)v=std::clamp(v,-4.f,4.f);
        float adjust=0;
        for(int i=0;i<12;i++)adjust+=w[i]*f[i];
        out[j]=s+.25f*std::tanh(adjust);
        if(s>best){
            best=s;
            out[32]=w[24];
            for(int i=0;i<12;i++)out[32]+=w[i+12]*f[i];
        }
    }
    return 0;
}