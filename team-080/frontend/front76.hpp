#pragma once
// 16-kHz mono s16. Feed one 20-ms chunk after decimation.
// Caller owns PCM; no heap, recursion, globals, or Q&A-dependent signals.
#include <cstdint>
#include <cmath>
namespace front76 {
constexpr int H=320,N=512,B=256,Capacity=96000,Max=Capacity/H;
enum Stop:int {More=0,End=1,Empty=2,Limit=3,Error=-1};
inline float hi(float x,float y){return x>y?x:y;}
inline float lo(float x,float y){return x<y?x:y;}
struct Capture {
 // Track 074 onset in parallel. Louder voiced frames extend the tail.
 int diffuse=0; bool oldspeech=false;
 int oldlast=-1;
 unsigned oldmask=0;
 float db[Max],floor=0,peak=0;
 int count=0,first=-1,last=-1,hits=0;
 unsigned recent=0;
 Stop status=More;
 Stop push(const int16_t* p){
   if(status!=More)return status;
   if(!p||count>=Max)return status=Error;
   int64_t ss=0,lag=0;
   for(int j=0;j<H;++j){
     int x=p[j];ss+=x*x;if(j)lag+=x*p[j-1];
   }
   const float rms=std::sqrt(float(ss)/H);
   db[count++]=rms;
   oldmask=((oldmask<<1)|unsigned(rms>655.36f))&1023;
   if(__builtin_popcount(oldmask)>=4)oldspeech=true;
   if(oldspeech&&rms>=196.608f)oldlast=count;
   // Track only downward changes quickly. Freeze the noise floor during voiced intervals.
   if(count==1)floor=lo(360.f,rms);
   const float old=floor;
   bool coherent=lag>.21f*float(ss);
   if(count<=10 && !coherent && rms>=160)++diffuse; bool hot=rms>hi(28.f,1.21f*old) && coherent;
   if(rms<floor)floor+=.35f*(rms-floor);
   else if(!hot)floor+=.035f*(lo(rms,floor+110.f)-floor);
   recent=((recent<<1)|unsigned(hot))&31;
   unsigned votes=0;for(unsigned v=recent;v;v>>=1)votes+=v&1;
   if(hot&&votes>=3){
     if(first<0)first=count>5?count-5:0;
     last=count;hits++;peak=hi(peak,rms);
   }
   if(first>=0&&count-last>=(peak<800.f?85:55)&&count-oldlast>=55)return status=End;
   if(count==125&&first==0&&hits>=115){
     float valley=peak;for(int i=0;i<count;++i)valley=lo(valley,db[i]);
     if(peak<1.25f*valley)return status=Empty;
   }
   if(first<0&&count>=250&&!recent)return status=Empty;
   if(count==Max)return status=Limit;
   return More;
 }
};
struct Workspace {
 float re[N],im[N],win[N],cosine[B],sine[B],over[B],noise[B+1],sorted[Max],eout[B+1];
 void init(){
  constexpr float pi=3.14159265358979323846f;
  for(int j=0;j<N;j++)win[j]=std::sin(pi*j/N);
  for(int j=0;j<B;j++){cosine[j]=std::cos(pi*j/B);sine[j]=std::sin(pi*j/B);}
 }
 void fft(bool inv){
  for(int i=1,j=0;i<N;i++){
    int bit=B;for(;j&bit;bit>>=1)j^=bit;j^=bit;
    if(i<j){float x=re[i],y=im[i];re[i]=re[j];im[i]=im[j];re[j]=x;im[j]=y;}
  }
  for(int n=2;n<=N;n*=2){
   const int m=n/2,inc=N/n;
   for(int j=0;j<N;j+=n)for(int k=0;k<m;k++){
    int a=j+k,b=a+m;
    float c=cosine[k*inc],s=inv?sine[k*inc]:-sine[k*inc];
    float x=c*re[b]-s*im[b],y=s*re[b]+c*im[b];
    re[b]=re[a]-x;im[b]=im[a]-y;re[a]+=x;im[a]+=y;
   }
  }
 }
 void window(const int16_t* pcm,int n,int start){
   for(int j=0;j<N;j++){int k=start+j;re[j]=(k>=0&&k<n)?win[j]*pcm[k]:0;im[j]=0;}
   fft(false);
 }
 float power(int j){return re[j]*re[j]+im[j]*im[j];}
 void order(const float* r,int n){
   for(int j=0;j<n;j++){float v=r[j];int k=j;while(k>0&&sorted[k-1]>v){sorted[k]=sorted[k-1];k--;}sorted[k]=v;}
 }
};
struct Result { int consumed=0,begin=0,end=0,noise_frames=0,accepted=0,limited=0;float floor=0,gain=1; int route=0; };
inline int16_t clip(float x,Result& r){
 if(x>32400.f||x< -32400.f)++r.limited;
 return int16_t(lo(32400.f,hi(-32400.f,x)));
}
// One bounded pass on the captured interval. Writes in-place after endpoint.
// Requires a non-shared initialized Workspace, and caller provided count*320 PCM.
inline Result finish(Capture const& g,int16_t* pcm,int n,Workspace& s){
 Result r{};
 if(!pcm||n<g.count*H||n>Capacity||g.status==Error)return r;
 r.consumed=g.count*H;
 if(g.status==Empty||g.first<0||g.hits<2||g.count<5)return r;
 s.order(g.db,g.count);
 r.floor=s.sorted[g.count/8];
 if(g.peak<hi(54.f,r.floor*1.52f))return r;
 int a=g.first>8?g.first-8:0,b=g.last+8;
 if(b>g.count)b=g.count;
 s.order(g.db+a,b-a);
 const float loud=s.sorted[(b-a-1)*93/100];
 r.gain=lo(7.f,hi(.55f,4587.f/hi(144.f,loud)));
 r.begin=a*H;r.end=b*H;r.accepted=1;
 // Raw route retains exact endpoint interval; P7 performs final crop.
 bool impulse=false;
 for(int j=0;j<a;j++)if(g.db[j]>hi(500.f,6*r.floor)){impulse=true;break;}
 const bool noisy=r.floor>=200.f&&g.diffuse>=7, weak=r.gain>=6&&g.peak<1400;
 if(!impulse&&!weak&&!noisy){
   r.begin=0;r.end=r.consumed;r.gain=1;
   return r;
 }
 r.route=noisy?2:(impulse?3:1);
 int peak=0;
 for(int j=r.begin;j<r.end;j++){int x=pcm[j];x=x<0?-x:x;if(x>peak)peak=x;}
 if(peak>0)r.gain=lo(r.gain,(r.floor>50.f ? 28600.f : 32300.f)/peak);
 if(r.floor>50.f){
  for(float& v:s.noise)v=0;
  for(int t=0;t+1<g.count;t++){
    if(g.db[t]>r.floor*1.13f||g.db[t+1]>r.floor*1.13f)continue;
    s.window(pcm,r.consumed,t*H);
    for(int j=0;j<=B;j++)s.noise[j]+=s.power(j);
    if(++r.noise_frames==36)break;
  }
 }
 if(r.noise_frames<4){
   for(int k=r.begin;k<r.end;k++)pcm[k]=clip(pcm[k]*r.gain,r);
   return r;
 }
 for(float& v:s.over)v=0;
 for(float& v:s.noise)v/=r.noise_frames;
 auto* region=pcm+r.begin;const int len=r.end-r.begin;
 for(int pos=-B;pos<len;pos+=B){
   s.window(region,len,pos);
   // Pooled neighbouring bins suppress isolated noise spikes. Symmetric real FFT.
   for(int k=0;k<=B;k++)s.eout[k]=s.power(k);
   for(int j=0;j<=B;j++){
     const int left=j>0?j-1:j,right=j<B?j+1:B;
     const float e=.25f*(s.eout[left]+2*s.eout[j]+s.eout[right]);
     const float noise=.25f*(s.noise[left]+2*s.noise[j]+s.noise[right]);
     float f=hi(.035f,1.f-1.82f*noise/(1.f+e));
     s.re[j]*=f;s.im[j]*=f;
     if(j&&j<B){s.re[N-j]*=f;s.im[N-j]*=f;}
   }
   s.fft(true);
   for(int k=0;k<B;k++){
     if(pos+k>=0&&pos+k<len)region[pos+k]=clip((s.over[k]+s.re[k]*s.win[k]/N)*r.gain,r);
     s.over[k]=s.re[k+B]*s.win[k+B]/N;
   }
 }
 return r;
}
} // namespace front76
