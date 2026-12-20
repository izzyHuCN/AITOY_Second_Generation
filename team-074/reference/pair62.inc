#include "../../../../060/board/net60.h"
#include <math.h>
#include <string.h>
#ifdef Q60_HOST
#include <chrono>
#endif
#include "fast62.h"
namespace q60 {
#ifdef Q60_LUT
#include "tables.inc"
inline float lerp(const float* a,float u){
  int i=int(u);
  return a[i]+(u-i)*(a[i+1]-a[i]);
}
inline float squish(float v){
  float z=fabsf(v);float y=z>=10.f?1.f:lerp(th,z*128.f);
  return v<0?-y:y;
}
inline float ex(float x){return x<=-16.f?0.f:lerp(ep,-128.f*x);}
inline float logarithm(float x){
  // x is a sum of exponentials after subtracting the max, hence 1..41.
  uint32_t u;memcpy(&u,&x,sizeof u);
  int e=int(u>>23)-127;
  return e*0.6931471805599453f+lerp(lg,float(u&0x7fffff)*(128.f/8388608.f));
}
inline float sigmoid(float x){return (1.f+squish(.5f*x))*.5f;}
#else
inline float squish(float v){return tanhf(v);}
inline float ex(float x){return expf(x);}
inline float logarithm(float x){return logf(x);}
inline float sigmoid(float x){return 1.f/(1.f+expf(-x));}
#endif
struct Affine {int weights,bias,out,in;};
// Offsets checked against both original 058 manifests, including both GRU biases.
static constexpr Affine layers[]={
 {0,13056,64,200},{13312,44416,96,320},
 {44800,321280,768,96},{121600,324352,768,256},
 {327424,603904,768,96},{404224,606976,768,256},
 {610048,625012,29,512},{625128,646284,41,512}
};
inline float val(const uint8_t* p){float f;memcpy(&f,p,4);return f;}
int bind(const uint8_t* p,int bytes,Weights& net){
  net.data=nullptr;
  if(!p||bytes!=ModelSize)return BadWeights;
  for(const auto& l:layers){
    for(int i=0;i<l.out;i++){
      float f=val(p+l.weights+i*4),b=val(p+l.bias+i*4);
      if(!isfinite(f)||!(f>0)||f>128||!isfinite(b)||fabsf(b)>1.e4f)return BadWeights;
    }
  }
  net.data=p;return Ok;
}
template<int N> inline float encode(const float* x,int8_t* q){
  float high=1e-8f;
  for(int i=0;i<N;i++)if(fabsf(x[i])>high)high=fabsf(x[i]);
  float step=high/127.f,inv=1.f/step;
  for(int i=0;i<N;i++){
    float a=x[i]*inv;
    int k=int(a+(a<0?-.5f:.5f));
    q[i]=int8_t(k>127?127:k< -127?-127:k);
  }
  return step;
}
template<int N,int M,bool relu=false> static void linear(const uint8_t* base,const Affine& a,const int8_t* q,float step,float* out){
  using namespace fast62;
  const auto* s=base+a.weights;const auto* b=base+a.bias;
  const auto* w=reinterpret_cast<const int8_t*>(s+4*M);
  if(st.mode && N==96){memcpy(act,q,96);q=act;}
  if(st.mode && N==200)memset(act+200,0,8);
  if(st.mode && N==200){memcpy(act,q,200);q=act;}
  for(int i=0;i<M;i++){
    const auto* row=w+i*N;
    if constexpr(N==96){if(st.mode==2)row=cache+i*96;}
    if constexpr(N==256){if(st.mode==2 && 73728+(i+1)*256<=capacity)row=cache+73728+i*256;}
    int32_t sum;
    if constexpr(N==200)sum=st.mode?dot<208>(q,packed+i*208):dot<200>(q,row);
    else sum=dot<N>(q,row);
    float z=float(sum)*(step*val(s+4*i))+val(b+4*i);
    out[i]=relu&&z<0?0:z;
  }
}
template<int M> static void head(const uint8_t* base,const Affine& a,bool back,const Scratch& w,float* out,int offset){
  const auto* s=base+a.weights;const auto* bias=base+a.bias;
  const auto* p=reinterpret_cast<const int8_t*>(s+4*M)+(back?256:0);
  if(fast62::st.mode)p=fast62::packed+64*208+512*offset+(back?256:0);
  for(int i=0;i<M;i++){
    float z=float(fast62::dot<256>(w.hidden,p+i*512))*w.scale;
    // Forward partials live in the output buffer. No T x 512 hidden-state matrix.
    out[i]=back?(out[i]+z)*val(s+4*i)+val(bias+4*i):z;
  }
  if(back){
    float hi=out[0],mass=0;
    for(int i=1;i<M;i++)if(out[i]>hi)hi=out[i];
    for(int i=0;i<M;i++)mass+=ex(out[i]-hi);
    float norm=logarithm(mass);
    for(int i=0;i<M;i++)out[i]=(out[i]-hi)-norm;
  }
}
inline bool stop(const Request& r){return r.cancel&&r.cancel(r.ctx);}
static int forward(const Request& r,Scratch& w,float* probe,const uint8_t* second=nullptr,float* alt=nullptr){
  const int t=(r.frames+1)/2;
  const auto* p=r.weights.data;
  for(int f=0;f<r.frames*40;f++){
    if((f&1023)==0&&stop(r))return Timeout;
    if(!isfinite(r.mel[f])||fabsf(r.mel[f])>1.e4f)return BadValue;
  }
  using namespace fast62;
  if(st.mode){
    auto start=tick();
    for(int i=0;i<64;i++){
      memcpy(packed+208*i,p+256+200*i,200);
      memset(packed+208*i+200,0,8);
    }
    auto* dst=packed+64*208;
    for(auto* source:{p+610048,second}){
      if(!source)break;
      memcpy(dst,source+4*29,29*512);
      memcpy(dst+29*512,source+15080+4*41,41*512);
      dst+=70*512;
    }
    st.pack+=tick()-start;
  }
  // Cross correlation, zero padding of 2, strides 2 and 1.
  for(int frame=0;frame<t+2;frame++){
    if(stop(r))return Timeout;
    auto ts=tick();
    if(frame<t){
      for(int c=0;c<40;c++)for(int k=0;k<5;k++){
        int idx=frame*2+k-2;
        w.window[c*5+k]=idx>=0&&idx<r.frames?r.mel[c*r.frames+idx]:0;
      }
      float sc=encode<200>(w.window,w.x);
      auto* dest=w.ring[frame%5];
      linear<200,64,true>(p,layers[0],w.x,sc,dest);
      if(probe)memcpy(probe+frame*64,dest,64*sizeof(float));
    }
      st.conv1+=tick()-ts;
    if(frame<2)continue;
    ts=tick();
    int u=frame-2;
    for(int k=0;k<5;k++){
      int idx=u+k-2;
      const float* col=idx>=0&&idx<t?w.ring[idx%5]:nullptr;
      for(int c=0;c<64;c++)w.window[5*c+k]=col?col[c]:0;
    }
    float sc=encode<320>(w.window,w.x);
    linear<320,96,true>(p,layers[1],w.x,sc,w.input);
    if(probe)memcpy(probe+t*64+u*96,w.input,96*sizeof(float));
    r.scales[u]=encode<96>(w.input,r.seq+u*96);
    st.conv2+=tick()-ts;
  }
  for(int back=0;back<2;back++){
    if(st.mode==2){
      auto ts=tick();
      memcpy(cache,p+layers[2+2*back].weights+768*4,73728);
      if(capacity>73728)memcpy(cache+73728,p+layers[3+2*back].weights+768*4,capacity-73728);
      st.pack+=tick()-ts;
    }
    memset(w.hidden,0,sizeof(w.hidden));
    memset(w.cell,0,sizeof(w.cell));
    w.scale=1.f;
    for(int j=0;j<t;j++){
      if(stop(r))return Timeout;
      auto ts=tick();
      int f=back?t-j-1:j;
      linear<96,768>(p,layers[2+2*back],r.seq+96*f,r.scales[f],w.input);
      linear<256,768>(p,layers[3+2*back],w.hidden,w.scale,w.rec);
      for(int i=0;i<256;i++){
        float reset=sigmoid(w.input[i]+w.rec[i]);
        float update=sigmoid(w.input[256+i]+w.rec[256+i]);
        float proposal=squish(w.input[512+i]+reset*w.rec[512+i]);
        float prev=r.fpCarry?w.cell[i]:float(w.hidden[i])*w.scale;
        w.cell[i]=proposal+update*(prev-proposal);
      }
      w.scale=encode<256>(w.cell,w.hidden);
      if(probe)memcpy(probe+(160+256*back)*t+256*f,w.cell,256*sizeof(float));
      auto tk=tick();(back?st.bw:st.fw)+=tk-ts;
      head<29>(p,layers[6],back,w,r.chars+29*f,0);
      head<41>(p,layers[7],back,w,r.phones+41*f,29);
      auto tr=tick();st.k+=tr-tk;
      if(second){
         head<29>(second,{0,14964,29,512},back,w,alt+29*f,70);
         head<41>(second,{15080,36236,41,512},back,w,alt+29*t+41*f,99);
         st.r+=tick()-tr;
      }
    }
  }
  if(stop(r))return Timeout;
  for(int j=0;j<t*29;j++)if(!isfinite(r.chars[j]))return BadValue;
  for(int j=0;j<t*41;j++)if(!isfinite(r.phones[j]))return BadValue;
  return Ok;
}
static int checked(const Request& r,Scratch& w,float* debug){
  if(!r.weights.data||!r.mel||!r.chars||!r.phones||!r.seq||!r.scales||r.frames<1||
       r.capacity<1||r.capacity>Max)return BadInput;
  if(r.frames>2*r.capacity)return TooLong;
  int rc=forward(r,w,debug);
  if(rc!=Ok){
    int n=(r.frames+1)/2;
    memset(r.chars,0,n*29*sizeof(float));memset(r.phones,0,n*41*sizeof(float));
  }
  return rc;
}
int run(const Request& r,Scratch& w){return checked(r,w,nullptr);}
}
#ifdef Q60_HOST
namespace {
struct Abort {int n,stop;};
bool timer(void* p){auto& a=*static_cast<Abort*>(p);return ++a.n>=a.stop;}
}
#define API extern "C" __declspec(dllexport)
API int validate60(const uint8_t* p,int bytes){
  q60::Weights w;return q60::bind(p,bytes,w);
}
API int infer60(const uint8_t* weights,const float* x,int n,int cap,int carry,int stop,
        float* c,float* p,int8_t* seq,float* scales,float* debug,int64_t* stats){
  using Clock=std::chrono::steady_clock;
  q60::Scratch w;Abort a{0,stop};
  q60::Request r{{weights},x,n,cap,c,p,seq,scales,carry!=0,stop>0?timer:nullptr,&a};
  auto start=Clock::now();
  int rc=q60::checked(r,w,debug);
  stats[0]=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
  stats[1]=sizeof(w);stats[2]=a.n;
  return rc;
}
#endif

#ifndef Q60_HOST
#define API extern "C"
#endif
API int pair60(const uint8_t* base,int length,const float* x,int frames,float* c,float* p,int8_t* seq,float* sc,float* alt,q60::Scratch* w,bool(*stop)(void*),void* ctx){
    using namespace q60;
    if(length!=646448+36400||!base||!x||!c||!p||!seq||!sc||!alt||!w||frames<1||frames>2*Max)return BadInput;
    Request r{{base},x,frames,Max,c,p,seq,sc,false,stop,ctx};
    int status=forward(r,*w,nullptr,base+646448,alt);
    int t=(frames+1)/2;
    if(status==Ok)for(int j=0;j<t*70;j++)if(!isfinite(alt[j])){status=BadValue;break;}
    if(status!=Ok){memset(c,0,t*29*4);memset(p,0,t*41*4);memset(alt,0,t*70*4);}
    return status;
}
API int space60(){return sizeof(q60::Scratch);}
