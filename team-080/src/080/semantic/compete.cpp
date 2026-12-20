#include <algorithm>
#include <cmath>
extern "C" __declspec(dllexport) int contrast(const float*x,int t,int c,const unsigned char*y,int n,float*out){
 if(!x||!y||!out||t<1||t>301||n<1||n>128||(c!=29&&c!=41))return -1;
 float mx[301];
 for(int j=0;j<t;j++)mx[j]=*std::max_element(x+j*c,x+(j+1)*c);
 for(int h=0;h<n;h++,y+=40){
    int l=y[0];if(l<1||l>39)return -2;
    float d[80];std::fill_n(d,80,-1e7f);d[0]=0;
    for(int j=0;j<t;j++){
      for(int k=2*l;k>=0;k--){
        int i=1+k/2,id=(k&1)?y[i]:0;
        if(id>=c)return -3;
        float src=k?std::max(d[k],d[k-1]):d[k];
        if(id&&i>1&&id!=y[i-1])src=std::max(src,d[k-2]);
        d[k]=src+(x[j*c+id]-mx[j]);
      }
    }
    out[h]=std::max(d[2*l],d[2*l-1])/std::sqrt(float(l));
 }
 return 0;
}
