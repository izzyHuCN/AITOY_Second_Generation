// Single-command diagnostic, no answer bank and no worker. PCM lives on device only.
struct Pair78 {
    front76::Workspace fx;
    front76::Stream stream;
    ac::ResamplerState rs;
    int16_t chunk[480];
    int16_t variant[96000];
    int16_t raw[2][6000];
};
struct Path78 {
    int n=0,last=0,route=0,active=0,clips=0,win=0,offer=0,eligible=0,frames=0;
    int64_t front=0,infer=0;
    int reason=0,call=0,verifier=0,blocked=0,input=0;
    int marginK=INT32_MIN,marginR=INT32_MIN,stage=INT32_MIN;
};
static int units78(double x){
    return !std::isfinite(x)||std::fabs(x)>2147483646.?INT32_MIN:int(std::round(x));
}
static Pair78* workspace;
static int16_t* pcm;
static int limitCache=0,token78=0;
static bool codec=false,locked=false;
static int64_t now78(){return esp_timer_get_time();}
static bool zero78(const void* a,int bytes){
    const volatile unsigned char* v=(const volatile unsigned char*)a;
    for(int j=0;j<bytes;j++)if(v[j])return false;
    return true;
}
static void erase78(){
    if(codec)audio034::pa_set(0);
    ac::clear_fft68();
    memset(pcm,0,192000);
    memset(scratch,0,capacity);
    memset(reasons64,0,sizeof(reasons64));
    memset(static_cast<void*>(workspace),0,sizeof(Pair78));
    clear62();rx.discard(false);
    trial73=false;chat74=false;
}
static bool empty78(){
    return zero78(workspace,sizeof(Pair78))&&zero78(pcm,192000)&&zero78(scratch,capacity)&&
        zero78(rx.x,max_frames*160)&&zero78(reasons64,sizeof(reasons64))&&
        (!cache62||zero78(cache62,cacheBytes));
}
// Guard the complete receive period, including codec initialization and settling.
static int64_t commandStart80=0;
static bool timeout80(){return now78()-commandStart80>=5700000;}
static std::atomic<uint32_t> emergency80{};
static void expire80(void*){
    uint32_t due=emergency80.load();
    if(due&&int32_t(uint32_t(now78())-due)>=0&&emergency80.compare_exchange_strong(due,0u))esp_restart();
}
#ifdef ESP_PLATFORM
static esp_timer_handle_t fuse80=nullptr;
#endif
static bool arm80(){
#ifdef ESP_PLATFORM
    if(!fuse80){
        esp_timer_create_args_t args{};args.callback=expire80;args.name="micLimit";
        if(esp_timer_create(&args,&fuse80)!=ESP_OK)return false;
    }
#endif
    int64_t due=commandStart80+5880000;
    if(uint32_t(due)==0)--due;
    if(now78()-commandStart80>1000000)return false;
    emergency80.store(uint32_t(due));
#ifdef ESP_PLATFORM
    if(esp_timer_start_once(fuse80,due-now78())!=ESP_OK){emergency80.store(0);return false;}
#endif
    return true;
}
static void disarm80(){
    emergency80.store(0);
#ifdef ESP_PLATFORM
    esp_timer_stop(fuse80);
#endif
}
static bool begin78(bool cue,bool warm,int& drop){
    if(!codec){
        int a=-1,b=-1;
        int rc=audio034::codec_init(&a,&b);
        int close=warm&&!rc&&a==5&&b>=0&&!(b&64)?0:audio034::rx_off();
        if(rc||a!=5||b<0||(b&64)||close){
            locked=true;audio034::pa_set(0);
            printf("A61 CODEC_FAIL %d %d %d\n",close?-21:rc,a,b);fflush(stdout);
            if(close)esp_restart();
            return false;
        }
        codec=true;
    }else if(warm&&audio034::rx_on()){
        locked=true;puts("A61 CODEC_FAIL -20 -1 -1");fflush(stdout);return false;
    }
    printf("A61 PREP %d\n",token78);fflush(stdout);
    for(int i=0;i<60;i++){if(timeout80()||abort041())return false;vTaskDelay(pdMS_TO_TICKS(10));}
    if(cue){
      if(audio034::cue_beep(150)||abort041())return false;
    }else{
      for(int i=0;i<22;i++){if(timeout80()||abort041())return false;vTaskDelay(pdMS_TO_TICKS(10));}
    }
    if(warm){
        for(int j=0;j<10;j++){
            if(timeout80()||abort041()||audio034::read_stereo(workspace->chunk,240,40)!=240)return false;
            memset(workspace->chunk,0,sizeof(workspace->chunk));++drop;
        }
    }else if(audio034::rx_on()){
        locked=true;puts("A61 CODEC_FAIL -20 -1 -1");fflush(stdout);
        return false;
    }
    return true;
}
static bool record78(int& blocks,int64_t& gap){
    // 4.5 s of actual samples in both arms, no zero suffix.
    auto& rs=workspace->rs;
    ac::resampler_init(&rs,ac::kChannelLeft,1.f);
    auto* chunk=workspace->chunk;
    unsigned before=audio034::overflow_count();
    printf("A61 LISTEN %d\n",token78);fflush(stdout);
    int n=0;
    int64_t t=now78();
    for(int j=0;j<450;j++){
        if(timeout80()||abort041()||audio034::read_stereo(chunk,240,40)!=240)return false;
        int64_t next=now78();if(next-t>gap)gap=next-t;t=next;
        if(j<25)for(int i=0;i<240;i++){workspace->raw[0][j*240+i]=chunk[2*i];workspace->raw[1][j*240+i]=chunk[2*i+1];}
        int k=ac::resampler_push(&rs,chunk,240,pcm+n,72000-n);
        if(k<=0||n+k>72000||audio034::overflow_count()!=before)return false;
        n+=k;blocks++;
    }
    int tail=ac::resampler_finish(&rs,pcm+n,72000-n);
    return tail>=0&&n+tail==72000&&audio034::overflow_count()==before&&!abort041();
}
#include "variants80.inc"
static bool path79(Path78& p,int arm,const Path78& base,Mic79& m){
    int64_t t=now78();
    p.n=m.end;p.last=m.last;p.clips=m.rawClips;p.active=m.raw;p.route=arm;
    if(!m.raw){p.front=m.sharedUs+now78()-t;return true;}
    int a=0,b=p.n,limited=0;
    int16_t* buf=pcm;
    if(arm==1&&m.changed){
        buf=workspace->variant;
    }else if(arm==2){
        a=m.a;
    }else if(arm==3){
        if(m.adapt==2)a=m.a;
        else if(m.adapt){
            buf=workspace->variant;
            if(m.adapt==3)memcpy(buf,pcm,p.n*2);
            if(m.adapt==3||m.adapt==4)for(int j=0;j<p.n;j++){
                if((j&2047)==0&&abort041())return false;
                buf[j]=int16_t(float(buf[j])*m.adaptGain);
            }
        }
    }
    if(a<0||b>p.n||b-a<400)return false;
    p.input=b-a;
    if(arm&&a==0&&b==p.n&&(buf==pcm||!memcmp(buf,pcm,p.n*2))){
        p=base;p.route=10+arm;p.infer=0;p.front=m.sharedUs+now78()-t;
        if(limited)p.eligible=0;
        return true;
    }
    P7Trim036 tr{};
    if(p7trim036::choose_trim(buf+a,b-a,&tr)||tr.a<0||tr.b>b-a||tr.b-tr.a<400)return false;
    p.frames=ac::logmel_16k(buf+a+tr.a,tr.b-tr.a,0,rx.x,max_frames);
    if(p.frames<1||p.frames>601||abort041())return false;
    int64_t ready=now78();p.front=m.sharedUs+ready-t;
    Timer timer{ready+20000000,ready,0,0};KR61 out{};
    chat74=true;
    int rc=kr61_run(rx.model,weights,rx.seed,rx.x,p.frames,1,scratch,capacity,micros,checkpoint,&timer,&out);
    chat74=false;
    int64_t end=now78();p.infer=end-ready;
    if(rc||out.status||end>=timer.deadline||abort041()||out.winner<1||out.winner>1000||unsigned(out.offer)>1)return false;
    p.win=out.winner;p.offer=out.offer;p.eligible=out.offer&&m.raw&&!p.clips&&!limited;
    p.reason=out.reason;p.call=out.call;p.verifier=out.verifier;p.blocked=out.blocked;
    p.marginK=units78((reasons64[5]-reasons64[4])*10000.);
    if(out.verifier)p.marginR=units78((reasons64[16]-reasons64[15])*10000.);
    p.stage=units78(reasons64[22]);
    return true;
}
static void print78(int branch,const Path78& p){
    printf("A79 PATH %d %d %d %d %d %d %d %d %d %d %d %lld %lld %d %d %d %d %d %d %d %d\n",
        token78,branch,p.n,p.last,p.route,p.active,p.clips,p.win,p.offer,p.eligible,p.frames,
        (long long)p.front,(long long)p.infer,p.reason,p.call,p.verifier,p.blocked,p.input,p.marginK,p.marginR,p.stage);
}
static bool live78(){
    if(!strcmp(line,"Q63 MEM")){
        constexpr auto in=MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT;
        printf("A61 MEM %d 0 %d %u %u %u %u %u %u\n",int(codec),limitCache,
            unsigned(heap_caps_get_free_size(in)),unsigned(heap_caps_get_minimum_free_size(in)),unsigned(heap_caps_get_largest_free_block(in)),
            unsigned(heap_caps_get_free_size(caps)),unsigned(heap_caps_get_minimum_free_size(caps)),unsigned(uxTaskGetStackHighWaterMark(nullptr)));
        return true;
    }
    if(!strcmp(line,"Q63 CANCEL")){erase78();puts("A61 CANCELLED");return true;}
    if(strcmp(line,"Q80 TEST 0 0")&&strcmp(line,"Q80 TEST 0 1")&&strcmp(line,"Q80 TEST 1 0")&&strcmp(line,"Q80 TEST 1 1"))return false;
    commandStart80=now78();
    const bool cue=line[9]=='1',warm=line[11]=='1',init=!codec;
    if(locked||rx.mode||rx.ready||!rx.valid||rx.seed!=144||checks!=2380||!matches(rx.model,weights,sha144)||abort041()){
        puts("A61 REJECT");return true;
    }
    erase78();
    token78=token78>=999999?1:token78+1;
    Path78 p[4]{};Mic79 m{};int blocks=0;int64_t gap=0;
    if(!arm80()){puts("A61 REJECT");return true;}
    int drop=0;
    unsigned initial=audio034::overflow_count();
    bool ok=begin78(cue,warm,drop);
    unsigned pre=audio034::overflow_count()-initial;
    if(ok)ok=now78()-commandStart80<1180000&&record78(blocks,gap);
    if(audio034::rx_off()){
        locked=true;erase78();puts("A61 CODEC_FAIL -21 -1 -1");fflush(stdout);esp_restart();return true;
    }
    const int64_t elapsed=now78()-commandStart80;
    disarm80();
    if(ok&&elapsed<5800000&&!abort041()){
        printf("A61 PROCESS %d %d\n",token78,blocks);fflush(stdout);
        ok=scan79(m);
        for(int j=0;ok&&j<4;j++){
            ok=!abort041()&&path79(p[j],j,p[0],m);
            clear62();ac::clear_fft68();memset(reasons64,0,sizeof(reasons64));
            memset(scratch,0,capacity);rx.discard(false);
            vTaskDelay(1);
        }
    }else ok=false;
    erase78();
    if(!empty78())locked=true;
    if(!ok||locked||abort041()){puts("A61 CANCELLED");return true;}
    printf("A79 MIC %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d",
        token78,int(cue),m.rms[0],m.rms[1],m.rms[2],m.rms[3],m.rms[4],m.peak,m.floor,m.corr,
        m.clips,m.firstHot,m.firstVoice,m.lastVoice,m.end,units78(m.gain*10000.),m.a,m.b,m.windows);
    for(int h=0;h<3;h++)printf(" %d %d %d %d",m.peak3[h],m.pos[h],m.width[h],m.clip3[h]);
    printf(" %d %d %d %d %d %d %d %d %d %d %d %d",m.lo[0],m.lo[1],m.corr0[0],m.corr0[1],
        m.dc[0],m.dc[1],m.skip,m.changed,m.lead,m.adapt,units78(m.adaptGain*10000.),m.guard);
    printf(" %d %d %d %lld %u\n",int(warm),int(init),drop,(long long)elapsed,pre);
    for(int j=0;j<4;j++)print78(j?j:74,p[j]);
    printf("A79 DONE %d %d %lld %u 1\n",token78,blocks,(long long)gap,unsigned(uxTaskGetStackHighWaterMark(nullptr)));
    return true;
}
