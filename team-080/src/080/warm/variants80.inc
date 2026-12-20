// No heap or global mutable state. Input length fixed by the 074 detector.
struct Mic79 {
 int rms[5]{},peak=0,floor=0,corr=0,clips=0,firstHot=-1,firstVoice=-1,lastVoice=-1;
 int end=0,a=0,b=0,windows=0;float gain=1.f;
 int last=0,rawClips=0;bool raw=false;
 int64_t sharedUs=0;
    int peak3[3]{},pos[3]{},width[3]{},clip3[3]{},lo[2]{},dc[2]{},corr0[2]{};
    int skip=0,changed=0,lead=0,adapt=0,guard=0;
    float adaptGain=1.f;
};
static void extra80(Mic79& m);
static bool scan79(Mic79& m){
    auto t=now78();
    auto& g=workspace->stream.gate;
    g=front76::Capture{};
    PauseCandidate gate;
    int64_t energy[5]{},lag=0,total=0;
    int peak=0;
    const int ends[5]={1600,8000,32000,56000,72000};
    for(int j=0,k=0;j<72000;j+=320){
        if(abort041())return false;
        if(j>=ends[k])k++;
        int64_t sum=0;
        for(int i=j;i<j+320;i++){
            int x=pcm[i],v=abs(x);
            sum+=x*x;
            if(i<1600&&v>m.peak)m.peak=v;
            if(v>=32760)m.clips++;
            if(i>=56001)lag+=x*pcm[i-1];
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
            if(gate.push(rms)||j+320==72000){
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
    if(!m.end||gate.invalid||g.count!=225)return false;
    for(int j=0;j<5;j++)m.rms[j]=units78(std::sqrt(double(energy[j])/(ends[j]-(j?ends[j-1]:0))));
    if(g.first>=0){m.firstVoice=g.first*20;m.lastVoice=g.last*20;}
    m.corr=energy[4]?units78(1000.*lag/energy[4]):0;
    workspace->fx.order(g.db,225);
    m.floor=units78(workspace->fx.sorted[28]);
    // Only the prefix is visible to further processing.
    g.count=m.end/320;
    extra80(m);
    m.sharedUs=now78()-t;
    return true;
}

// Full-window statistics never inform endpoint or changes to the input.
static void peak80(Mic79& m,const int16_t* x,int h,int n){
    int k=-1,p=0;
    for(int i=0;i<n;i++){
        int t=abs(int(x[i]));
        if(t>=32760)m.clip3[h]++;
        if(t>p){p=t;k=i;}
    }
    m.peak3[h]=p;m.pos[h]=k;
    if(k<0)return;
    int a=k,b=k;
    for(int i=k-n/25;i<=k+n/25;i++){
        if(i<0||i>=n||4*abs(int(x[i]))<p)continue;
        if(i<a)a=i;
        if(i>b)b=i;
    }
    m.width[h]=b-a+1;
}
static void local80(Mic79& m,int j){
    const int a=j*56000;int64_t total=0;
    auto& w=workspace->fx;
    w.order(workspace->stream.gate.db+a/320,50);
    m.lo[j]=units78(w.sorted[6]);
    for(int i=a;i<a+16000;i++)total+=pcm[i];
    m.dc[j]=units78(double(total)/16000.);
    // Center without quantizing the mean. Use scaled signed 64-bit covariance.
    int64_t ss=0,lag=0;
    for(int i=a;i<a+16000;i++){
        int x=pcm[i];
        ss+=x*x;if(i>a)lag+=x*pcm[i-1];
    }
    const int64_t var=ss*16000-total*total;
    const int64_t cov=lag*16000-total*(total-pcm[a]-pcm[a+15999]);
    const double c=double(cov)-double(total)*double(total)/16000.;
    m.corr0[j]=var>0?units78(1000.*c/var):0;
}
#define NARROW79
#include "pulse.hpp"
#undef NARROW79
static void extra80(Mic79& m){
    for(int j=0;j<2;j++){
        peak80(m,workspace->raw[j],j,6000);local80(m,j);
    }
    peak80(m,pcm,2,4000);
    for(int j=1920;j<4000;j++){
        int v=abs(int(pcm[j]));if(v>m.skip)m.skip=v;
    }
    m.a=0;m.b=m.end;
    auto* y=workspace->variant;
    memcpy(y,pcm,m.end*2);
    if(m.raw&&!m.rawClips&&m.pos[2]>=0&&m.pos[2]<1920)m.changed=suppress79(y,m.end);
    // Refuse a front cut unless the first 180 ms are quiet after removing a
    // single very narrow impulse, and speech is independently visible later.
    auto& s=workspace->fx;
    s.order(workspace->stream.gate.db,m.end/320);
    const float floor=s.sorted[m.end/320/8],loud=s.sorted[(m.end/320-1)*93/100];
    const float guardRms=front76::lo(160.f,front76::hi(40.f,2.5f*floor));
    int speech=0,peak=0;
    for(int j=0;j<m.end;j+=320){
        int64_t ss=0;int top=0;
        for(int i=j;i<j+320;i++){
            int v=abs(int(y[i]));ss+=v*v;
            if(v>top)top=v;
        }
        if(top>peak)peak=top;
        if(j<2880&&(ss>320.f*guardRms*guardRms||top>700))m.guard=1;
        if(j>=2880&&ss>=320LL*240*240)++speech;
    }
    if(m.rawClips||m.clip3[0]||m.guard||!m.raw||speech<4){
        m.guard=1;m.changed=0;return;
    }
    m.lead=m.a=1920;
    if(m.changed)m.adapt=1;
    if(!m.changed&&m.peak>500&&m.skip<400)m.adapt=2;
    if(floor<=100.f&&loud>=front76::hi(220.f,5.f*floor)&&loud<900.f&&peak>0){
        float gain=front76::lo(4.f,front76::lo(2100.f/loud,32000.f/peak));
        if(gain>=1.5f){
            m.adaptGain=gain;
            m.adapt=m.changed?4:3;
        }
    }
}
