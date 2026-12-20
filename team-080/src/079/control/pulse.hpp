#pragma once
// Offline-only 16 kHz mono. Examine first 250 ms after the legacy stop is final.
// At most one isolated transient. Preserve sample count, gate, raw clip flag, and all speech after it.
static int suppress79(int16_t* x,int n){
 if(n<9600)return 0;
 int k=0;
 for(int i=1;i<4000;++i)if(abs(int(x[i]))>abs(int(x[k])))k=i;
 const int peak=abs(int(x[k]));
 if(peak<3500||peak>=32760)return 0;
 const int threshold=peak/4;
 int a=k,b=k;
 for(int i=k>160?k-160:0;i<=k+160;i++)if(abs(int(x[i]))>=threshold){if(i<a)a=i;if(i>b)b=i;}
 if(b-a>=160)return 0;
#ifdef NARROW79
 // Only an isolated click shorter than 1 ms. Leave longer signals intact.
 if(b-a>=16)return 0;
#endif
 a=a<6?0:a-6;b+=9;
 // Require weak context both sides for 60/120ms; reject uncertain regions.
 for(int i=a>960?a-960:0;i<b+1920;i++)if((i<a||i>=b)&&abs(int(x[i]))>960)return 0;
 int hits=0;
 for(int j=b+1920;j+320<=n&&hits<4;j+=320){
   int64_t ss=0;
   for(int i=j;i<j+320;i++)ss+=int(x[i])*int(x[i]);
   if(ss>=320*240*240)hits++;
 }
 if(hits<4)return 0;
 const int l=a?x[a-1]:0,r=x[b];
 for(int i=a;i<b;i++)x[i]=int16_t(l+(r-l)*(i-a+1)/(b-a+1));
 return b-a;
}
