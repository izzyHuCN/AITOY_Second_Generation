// PC comparator only. 052 normalization and ratio; return the first ID with minimum distance/max(length).
#include <cstring>
extern "C" int nearest75(const char* src,const char** keys,int n){
 int m=int(strlen(src)); if(m==0||m>200)return 0;
 int best=0,bnum=2,bden=1;
 for(int k=0;k<n;k++){
  int a[65],b[65];const char* t=keys[k];int l=int(strlen(t));
  if(!l||l>64)return 0;
  for(int j=0;j<=l;j++)a[j]=j;
  for(int i=0;i<m;i++){
    b[0]=i+1;
    for(int j=1;j<=l;j++){
      int x=b[j-1]+1,y=a[j]+1,z=a[j-1]+int(src[i]!=t[j-1]);
      b[j]=x<y?x:y;
      if(z<b[j])b[j]=z;
    }
    memcpy(a,b,(l+1)*sizeof(int));
  }
  int den=m>l?m:l;
  if(a[l]*bden<bnum*den){ bnum=a[l];bden=den;best=k+1;}
 }
 return best;
}
