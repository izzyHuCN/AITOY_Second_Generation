// No heap or global mutable state. Input length fixed by the 074 detector.
struct Mic79 {
 int rms[5]{},peak=0,floor=0,corr=0,clips=0,firstHot=-1,firstVoice=-1,lastVoice=-1;
 int end=0,a=0,b=0,windows=0;float gain=1.f;
 int last=0,rawClips=0;bool raw=false;
 int64_t sharedUs=0;
};
static bool scan79(Mic79& m){
    auto t=now78();
    auto& g=workspace->stream.gate;
    g=front76::Capture{};
    PauseCandidate gate;
    int64_t energy[5]{},lag=0,total=0;
    int peak=0;
    const int ends[5]={1600,8000,32000,80000,96000};
    for(int j=0,k=0;j<96000;j+=320){
        if(abort041())return false;
        if(j>=ends[k])k++;
        int64_t sum=0;
        for(int i=j;i<j+320;i++){
            int x=pcm[i],v=abs(x);
            sum+=x*x;
            if(i<1600&&v>m.peak)m.peak=v;
            if(v>=32760)m.clips++;
            if(i>=80001)lag+=x*pcm[i-1];
            if(!m.end&&v>peak)peak=v;
        }
        energy[k]+=sum;
        const float rms=std::sqrt(float(sum)/320.f)/32768.f;
        if(m.firstHot<0&&rms>=.006f)m.firstHot=j/16;
        // Detector continues over the entire window solely to report full-window timing.
        // Never let its own endpoint override 074 or introduce future evidence into a branch.
        g.status=front76::More;
        if(g.push(pcm+j)==front76::Error)return false;
        if(!m.end){
            total+=sum;
            if(rms>=.006f)m.last=(j+320)/16;
            if(gate.push(rms)||j+320==96000){
                m.end=j+320;m.rawClips=m.clips;
                m.raw=m.last>0&&total>100LL*m.end;
                auto& w=workspace->fx;
                w.order(g.db,g.count);
                float floor=w.sorted[g.count/8];
                m.b=m.end;
                if(g.first>=0&&g.hits>=2&&g.peak>=front76::hi(54.f,1.52f*floor)){
                    m.a=(g.first>8?g.first-8:0)*320;
                    m.b=(g.last+8<g.count?g.last+8:g.count)*320;
                }
                if(m.a<0||m.b>m.end||m.b-m.a<400)return false;
                int len=(m.b-m.a)/320;
                w.order(g.db+m.a/320,len);
                float loud=w.sorted[(len-1)*93/100];
                // This arm only increases amplitude. Never attenuate near full scale.
                float gain=front76::lo(7.f,4587.f/front76::hi(144.f,loud));
                if(peak)gain=front76::lo(gain,32300.f/peak);
                if(m.raw)m.gain=front76::hi(1.f,gain);
            }
        }
    }
    if(!m.end||gate.invalid||g.count!=300)return false;
    for(int j=0;j<5;j++)m.rms[j]=units78(std::sqrt(double(energy[j])/(ends[j]-(j?ends[j-1]:0))));
    if(g.first>=0){m.firstVoice=g.first*20;m.lastVoice=g.last*20;}
    m.corr=energy[4]?units78(1000.*lag/energy[4]):0;
    workspace->fx.order(g.db,300);
    m.floor=units78(workspace->fx.sorted[37]);
    // Only the prefix is visible to further processing.
    g.count=m.end/320;
    m.sharedUs=now78()-t;
    return true;
}
static front76::Result reduce79(int16_t* pcm,front76::Workspace& s,front76::Capture const& g){
 using namespace front76;
 Result r{};
 r.end=r.consumed=g.count*H;r.gain=1.f;r.accepted=1;
 s.init();s.order(g.db,g.count);r.floor=s.sorted[g.count/8];
 if(r.floor>50.f){
  for(float& v:s.noise)v=0;
  for(int t=0;t+1<g.count;t++){
    if(abort041()){r.accepted=0;return r;}
    if(g.db[t]>r.floor*1.13f||g.db[t+1]>r.floor*1.13f)continue;
    s.window(pcm,r.consumed,t*H);
    for(int j=0;j<=B;j++)s.noise[j]+=s.power(j);
    if(++r.noise_frames==36)break;
  }
 }
 if(r.noise_frames<4){
   // Insufficient noise evidence: retain original samples exactly.
   return r;
 }
 for(float& v:s.over)v=0;
 for(float& v:s.noise)v/=r.noise_frames;
 auto* region=pcm+r.begin;const int len=r.end-r.begin;
 for(int pos=-B;pos<len;pos+=B){
   if(abort041()){r.accepted=0;return r;}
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
