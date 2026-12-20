// Single-command diagnostic, no answer bank and no worker. PCM lives on device only.
struct Pair78 {
    front76::Workspace fx;
    front76::Stream stream;
    ac::ResamplerState rs;
    int16_t chunk[480];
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
static bool begin78(){
    if(!codec){
        int a=-1,b=-1;
        int rc=audio034::codec_init(&a,&b);
        int close=audio034::rx_off();
        if(rc||a!=5||b<0||(b&64)||close){
            locked=true;audio034::pa_set(0);
            printf("A61 CODEC_FAIL %d %d %d\n",close?-21:rc,a,b);fflush(stdout);
            if(close)esp_restart();
            return false;
        }
        codec=true;
    }
    printf("A61 PREP %d\n",token78);fflush(stdout);
    for(int i=0;i<60;i++){if(abort041())return false;vTaskDelay(pdMS_TO_TICKS(10));}
    if(audio034::cue_beep(150)||abort041())return false;
    if(audio034::rx_on()){
        locked=true;puts("A61 CODEC_FAIL -20 -1 -1");fflush(stdout);
        return false;
    }
    return true;
}
static bool record78(int& blocks,int64_t& gap){
    // Always record the same six-second test window. Endpoint decisions are replayed
    // on this window independently, never allowing an early branch to cut the other.
    auto& rs=workspace->rs;
    ac::resampler_init(&rs,ac::kChannelLeft,1.f);
    auto* chunk=workspace->chunk;
    unsigned before=audio034::overflow_count();
    printf("A61 LISTEN %d\n",token78);fflush(stdout);
    int n=0;
    int64_t t=now78();
    for(int j=0;j<600;j++){
        if(abort041()||audio034::read_stereo(chunk,240,100)!=240)return false;
        int64_t next=now78();if(next-t>gap)gap=next-t;t=next;
        int k=ac::resampler_push(&rs,chunk,240,pcm+n,96000-n);
        if(k<=0||n+k>96000||audio034::overflow_count()!=before)return false;
        n+=k;blocks++;
    }
    int tail=ac::resampler_finish(&rs,pcm+n,96000-n);
    return tail>=0&&n+tail==96000&&audio034::overflow_count()==before&&!abort041();
}
static bool path78(Path78& p,bool revised){
    int64_t t=now78();
    auto& s=workspace->stream;
    s=front76::Stream{};
    PauseCandidate gate;
    int64_t energy=0;
    for(int j=0;j<96000;j+=320){
        if(abort041())return false;
        int64_t sum=0;
        for(int k=0;k<320;k++){
            int x=pcm[j+k];sum+=x*x;
            if(abs(x)>=32760)++p.clips;
        }
        energy+=sum;
        p.n=j+320;
        const float rms=sqrtf(float(sum)/320.f)/32768.f;
        if(rms>=.006f)p.last=p.n/16;
        if(revised){
            if(s.step(pcm+j,160)!=front76::More)return false;
            if(s.step(pcm+j+160,160)!=front76::More)break;
        }else if(gate.push(rms))break;
    }
    if(gate.invalid||!p.n||abort041())return false;
    const bool raw=p.last>0&&energy>100LL*p.n;
    int a=0,b=p.n,limited=0;
    p.active=raw;
    if(revised){
        workspace->fx.init();
        auto r=s.render(workspace->fx);
        if(r.consumed!=p.n||abort041())return false;
        a=r.begin;b=r.end;limited=r.limited;
        p.route=r.route;p.active=r.accepted;
    }
    if(!p.active){p.front=now78()-t;return true;}
    if(a<0||b>p.n||b-a<400)return false;
    p.input=b-a;
    P7Trim036 tr{};
    if(p7trim036::choose_trim(pcm+a,b-a,&tr)||tr.a<0||tr.b>b-a||tr.b-tr.a<400)return false;
    p.frames=ac::logmel_16k(pcm+a+tr.a,tr.b-tr.a,0,rx.x,max_frames);
    if(p.frames<1||p.frames>601||abort041())return false;
    int64_t ready=now78();p.front=ready-t;
    Timer timer{ready+20000000,ready,0,0};KR61 out{};
    chat74=true;
    int rc=kr61_run(rx.model,weights,rx.seed,rx.x,p.frames,1,scratch,capacity,micros,checkpoint,&timer,&out);
    chat74=false;
    int64_t end=now78();p.infer=end-ready;
    if(rc||out.status||end>=timer.deadline||abort041()||out.winner<1||out.winner>1000||unsigned(out.offer)>1)return false;
    p.win=out.winner;p.offer=out.offer;p.eligible=out.offer&&raw&&!p.clips&&!limited;
    p.reason=out.reason;p.call=out.call;p.verifier=out.verifier;p.blocked=out.blocked;
    p.marginK=units78((reasons64[5]-reasons64[4])*10000.);
    if(out.verifier)p.marginR=units78((reasons64[16]-reasons64[15])*10000.);
    p.stage=units78(reasons64[22]);
    return true;
}
static void print78(int branch,const Path78& p){
    printf("A78 PATH %d %d %d %d %d %d %d %d %d %d %d %lld %lld %d %d %d %d %d %d %d %d\n",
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
    if(strcmp(line,"Q78 PAIR"))return false;
    if(locked||rx.mode||rx.ready||!rx.valid||rx.seed!=144||checks!=2380||!matches(rx.model,weights,sha144)||abort041()){
        puts("A61 REJECT");return true;
    }
    erase78();
    token78=token78>=999999?1:token78+1;
    Path78 old{},next{};int blocks=0;int64_t gap=0;
    bool ok=begin78()&&record78(blocks,gap);
    if(audio034::rx_off()){
        locked=true;erase78();puts("A61 CODEC_FAIL -21 -1 -1");fflush(stdout);esp_restart();return true;
    }
    if(ok&&!abort041()){
        printf("A61 PROCESS %d %d\n",token78,blocks);fflush(stdout);
        ok=path78(old,false);
        clear62();ac::clear_fft68();memset(reasons64,0,sizeof(reasons64));
        memset(scratch,0,capacity);rx.discard(false);
        ok=ok&&!abort041()&&path78(next,true);
    }else ok=false;
    erase78();
    if(!empty78())locked=true;
    if(!ok||locked||abort041()){puts("A61 CANCELLED");return true;}
    print78(74,old);print78(76,next);
    printf("A78 DONE %d %d %lld %u 1\n",token78,blocks,(long long)gap,unsigned(uxTaskGetStackHighWaterMark(nullptr)));
    return true;
}
