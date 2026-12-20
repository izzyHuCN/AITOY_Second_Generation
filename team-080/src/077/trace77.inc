// Single task. No codec or microphone initialization during boot, uploads or probes.
static uint8_t* bank;
static int16_t* pcm;
static bool warmed=false,codec=false,locked=false;
static int limitCache=0;
static Dialog turn;
static int64_t clock63(){return esp_timer_get_time();}
#include "overlap65_board.inc"
#include "rearm67.h"
#include "shadow71.h"
static_assert(ov65::kFinalWaitMs==600 && ov65::kQuietBlocksEndpoint==55);
static void mem63(){
  constexpr auto in=MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT;
  printf("A61 MEM %d %d %d %u %u %u %u %u %u\n",int(codec),int(warmed),limitCache,
    unsigned(heap_caps_get_free_size(in)),unsigned(heap_caps_get_minimum_free_size(in)),unsigned(heap_caps_get_largest_free_block(in)),
    unsigned(heap_caps_get_free_size(caps)),unsigned(heap_caps_get_minimum_free_size(caps)),unsigned(uxTaskGetStackHighWaterMark(nullptr)));
}
static void erase63(){
  if(codec)audio034::pa_set(0);
  ac::clear_fft68();
  memset(pcm,0,512000);memset(scratch,0,capacity);clear62();rx.discard(false);
}
static bool warm63(){
  warmed=false;turn.cancel();
  for(int pos=0;pos<SIZE;){
    int n=SIZE-pos>4096?4096:SIZE-pos;
    printf("A61 PART %d %d\n",pos,n);fflush(stdout);
    int got=uart_read_bytes(port,bank+pos,n,pdMS_TO_TICKS(4000));
    if(got!=n)return false;
    pos+=got;
  }
  if(!matches(bank,SIZE,bank_sha))return false;
  for(int id=0;id<61;id++){
    if(!unpack63(bank,pcm,id))return false;
    vTaskDelay(1);
  }
  warmed=true;return true;
}
struct Capture63 {
  shadow71::Stats stat71{};
  bool observe71=false;
  int n=0,blocks=0,clips=0,endpoint=0,last=0;
  int64_t start=0,stop=0,ready=0,maxgap=0;
  double rms=0;
};
struct OvRound {
  rearm67::Plan plan{};
  bool scrubbing=false,scrubbed=false,rejected=false;
  int resumed=0,firstBlock=0;
  int64_t scrubUs=0;
  bool enabled=false,launched=false,invalid=false,timedOut=false,failClosed=false,reused=false,fallback=false,zeroOk=false;
  uint64_t gen=0;
  int token=-1,prefixN=0,launchBlock=-1;
  ov65::SpecKey key{};
  ov65::ResultFields spec{};
  const char* reason="NOT_EVALUATED";
  int64_t waitUs=0,specWorkUs=0;
  void reset(){
    enabled=false;launched=false;invalid=false;timedOut=false;failClosed=false;reused=false;fallback=false;zeroOk=false;
    gen=0;token=-1;prefixN=0;launchBlock=-1;key={};spec={};reason="NOT_EVALUATED";waitUs=0;specWorkUs=0;
  }
};
static bool capture63(Capture63& c,bool automatic,bool useOverlap,OvRound& ovr){
  int16_t chunk[480]={};
  ac::ResamplerState rs;ac::resampler_init(&rs,ac::kChannelLeft,1.f);
  PauseCandidate gate;
  ovr.token=turn.token;ovr.enabled=useOverlap&&ov65b::enabled();
  auto fail=[&]()->bool{
    if(ovr.launched)ov65b::invalidate();
    // Turn RX off before any wait for the worker. Cleanup occurs in finalFail().
    return false;
  };
  printf("A61 PREP %d\n",turn.token);fflush(stdout);
  for(int j=0;j<60;j++){if(abort041())return fail();vTaskDelay(pdMS_TO_TICKS(10));}
  if(audio034::cue_beep(150)||abort041())return fail();
  for(int j=0;j<10;j++)if(abort041()||audio034::read_stereo(chunk,240,100)!=240)return fail();
  unsigned before=audio034::overflow_count();
  printf("A61 LISTEN %d\n",turn.token);fflush(stdout);
  int consumed=0;c.start=clock63();c.stop=c.start;
  for(int j=0;j<600;j++){
    if(abort041()||audio034::read_stereo(chunk,240,100)!=240)return fail();
    int64_t t=clock63();if(t-c.stop>c.maxgap)c.maxgap=t-c.stop;c.stop=t;
    int k=ac::resampler_push(&rs,chunk,240,pcm+c.n,96000-c.n);
    if(k<=0||c.n+k>96000)return fail();
    c.n+=k;c.blocks++;
    while(consumed+320<=c.n){
      int64_t sum=0;
      for(int i=0;i<320;i++){int v=pcm[consumed+i];sum+=v*v;}
      consumed+=320;
      float rms=sqrtf(float(sum)/320.f)/32768.f;
      if(rms>=.006f)c.last=consumed/16;
      c.endpoint=gate.push(rms)?1:0;
      if(ovr.enabled){
        if(gate.invalid||audio034::overflow_count()!=before||abort041())return fail();
        if(ovr.invalid && ovr.plan.posts==1 && !ovr.rejected && !ovr.scrubbed && !ov65b::busy()){
          if(!ovr.scrubbing){
            ovr.scrubbing=ov65b::beginScrub(ovr.gen,ovr.token,rx.seed);
            ovr.rejected=!ovr.scrubbing;
          }else{
            if(!ov65b::doneFlag.load() || !ov65b::scrubOk){locked=true;return fail();}
            ovr.scrubbed=true;ovr.scrubbing=false;ovr.scrubUs=ov65b::scrubUs;
          }
        }
        int quiet=(gate.speech&&gate.last)?int(gate.elapsed-gate.last):0;
        bool eligible=ov65::should_launch(quiet,gate.speech,gate.peak,int(gate.last),false,false,true);
        bool clean=(!ovr.launched || ovr.scrubbed) && !ov65b::busy();
        uint64_t fresh=(eligible&&clean)?ov65b::newGen():0;
        auto action=ovr.plan.tick(gate.elapsed,eligible,rms>=.006f,true,clean,fresh);
        if(c.observe71){
          c.stat71.before(ovr.plan.posts-int(action==rearm67::Event::post),gate.elapsed,rms);
          c.stat71.after_tick(ovr.plan.posts,quiet,gate.speech&&gate.peak&&gate.last>0);
        }
        if(action==rearm67::Event::fallback)return fail();
        if(action==rearm67::Event::invalidate){
          ++ovr.resumed;ovr.invalid=true;ov65b::invalidate();
        }
        if(action==rearm67::Event::post){
          ovr.gen=fresh;
          int pn=0;
          if(ov65b::buildSnapshot(pcm,c.n,&pn)&&ov65b::launch(ovr.gen,turn.token,rx.seed,rx.seed,pn)){
            if(!ovr.launched)ovr.firstBlock=c.blocks;
            ovr.invalid=false;
            ovr.launched=true;ovr.prefixN=pn;ovr.launchBlock=c.blocks;
          }else{
            return fail();
          }
        }
      }
    }
    if(automatic&&c.endpoint)break;
  }
  if(audio034::overflow_count()!=before||gate.invalid)return fail();
  int tail=ac::resampler_finish(&rs,pcm+c.n,96000-c.n);
  if(tail<0||c.n+tail!=c.blocks*160)return fail();
  c.n+=tail;
  int64_t energy=0;
  for(int i=0;i<c.n;i++){int v=pcm[i];energy+=v*v;if(abs(v)>=32760)++c.clips;}
  c.rms=sqrt(double(energy)/c.n);
  if(abort041())return fail();
  return true;
}
#include "chat_trace.inc"
static bool listen63(bool automatic,bool diagnostic=false,bool compare=false){
  turn.begin();
  if(!codec){
    int r16=-1,r14=-1;
    int err=audio034::codec_init(&r16,&r14);
    if(err||r16!=5||r14<0||(r14&64)){
      audio034::pa_set(0);locked=true;
      int close_rc=audio034::rx_off();
      printf("A61 CODEC_FAIL %d %d %d\n",err,r16,r14);fflush(stdout);
      if(close_rc)esp_restart();
      return false;
    }
    codec=true;
  }else if(audio034::rx_on()){
    locked=true;audio034::pa_set(0);
    puts("A61 CODEC_FAIL -20 -1 -1");fflush(stdout);
    if(audio034::rx_off())esp_restart();
    return false;
  }
  Capture63 c;OvRound ovr;ovr.reset();
  c.observe71=compare||trial73;
  bool useOverlap=automatic&&(!diagnostic||compare)&&ov65b::enabled();
  memset(reasons64,0,sizeof(reasons64));
  bool success=capture63(c,automatic,useOverlap,ovr);
  if(audio034::rx_off()){locked=true;audio034::pa_set(0);puts("A61 CODEC_FAIL -21 -1 -1");fflush(stdout);esp_restart();}
  auto finalFail=[&]()->bool{
    if(ovr.launched)ov65b::drainOrReset();
    if(!ov65b::zeroAll())locked=true;
    return false;
  };
  if(!success||abort041())return finalFail();
  if(chat74&&(!c.last||c.rms<=10)){
    finalFail();turn.cancel();erase63();
    if(locked)return false;
    puts("A74 QUIET");fflush(stdout);return true;
  }
  printf("A61 PROCESS %d %d\n",turn.token,c.blocks);fflush(stdout);
  P7Trim036 tr{};int frames=0;uint8_t fsha[32]{};
  int64_t feStart70=0,feEnd70=0,parallelUs70=0,reapUs70=0;
  int64_t spent70=0,release70=0;bool handoff70=false;
  shadow71::Time time71{};
  auto completeFront70=[&]()->bool{
    feStart70=clock63();
    if(p7trim036::choose_trim(pcm,c.n,&tr)!=0||tr.a<0||tr.b>c.n||tr.b-tr.a<400)return false;
    frames=ac::logmel_16k(pcm+tr.a,tr.b-tr.a,0,rx.x,max_frames);
    if(frames<1||frames>601||abort041())return false;
    sha65::digest(rx.x,size_t(frames)*40*sizeof(float),fsha);
    feEnd70=clock63();
    return !abort041();
  };
  if(ovr.launched){
    const int64_t w0=clock63();
    const int64_t until=w0+int64_t(ov65::kFinalWaitMs)*1000;
    if(!ovr.invalid){
      // Published exactly once per running job. Worker also polls this
      // deadline while the foreground may be busy computing the final FFT.
      ov65b::budgetEnd70=until;
      ov65b::budgetSet70.store(true,std::memory_order_release);
      if(c.observe71)time71.start(ovr.plan.posts,ovr.resumed,ovr.firstBlock,ovr.launchBlock,
                              c.endpoint,w0-ov65b::launchUs);
      while(ov65b::busy()){
        if(abort041())return finalFail();
        const int64_t tick71=clock63();
        if(tick71>=until){ovr.timedOut=true;break;}
        if(c.observe71&&handoff70&&!time71.probe&&tick71-w0>=300000){
          time71.inspect(tick71-w0,frames,ovr.plan.live(ovr.gen)&&!ovr.scrubbing&&
             (!time71.risk||ovr.scrubbed)&&ov65b::busy());
        }
        if(!handoff70&&!ovr.scrubbing&&ovr.plan.live(ovr.gen)
           &&ov65b::frontFree70.load(std::memory_order_acquire)
           &&ov65b::postedGen==ovr.gen && ov65b::token==turn.token
           &&ov65b::seed==rx.seed && ov65b::modelTag==rx.seed){
          handoff70=true;
          if(!completeFront70())return finalFail();
          if(c.observe71)time71.front_done=feEnd70-w0;
          continue;
        }
        vTaskDelay(1);
      }
    }
    if(ov65b::busy()){
      const int64_t reap=clock63();
      ov65b::drainOrReset();reapUs70=clock63()-reap;
    }
    if(!ov65b::doneFlag.load(std::memory_order_acquire))return finalFail();
    if(ovr.scrubbing){
      if(!ov65b::scrubOk){locked=true;return finalFail();}
      ovr.scrubbed=true;ovr.scrubbing=false;ovr.scrubUs=ov65b::scrubUs;
    }
    spent70=clock63()-w0;
    if(c.observe71&&!ovr.invalid)time71.end=ov65b::workEnd-w0;
    if(!ovr.invalid && ov65b::workEnd>=until)ovr.timedOut=true;
    if(!ovr.invalid && ov65b::published70>=ov65b::launchUs)
      release70=ov65b::published70-ov65b::launchUs;
    if(handoff70){
      const auto finish=ov65b::workEnd<feEnd70?ov65b::workEnd:feEnd70;
      if(finish>feStart70)parallelUs70=finish-feStart70;
    }
    ovr.waitUs=spent70-(handoff70?feEnd70-feStart70:0);
  }
  if(!handoff70&&!completeFront70())return finalFail();
  if(abort041())return finalFail();
  int64_t t=clock63();Timer timer{t+20000000,t,0,0};KR61 out{};int rc=0;bool useSpec=false;
  if(ovr.enabled&&ovr.launched&&!ovr.plan.live(ovr.gen)){
    ovr.reason=ovr.rejected?"NO_REARM_WORKER":"RESUMED";
    ovr.fallback=true;
  }else if(ovr.enabled&&ovr.launched&&!ovr.failClosed){
    bool wdone=ov65b::doneFlag.load();
    int wrc=ov65b::workerRc;
    ov65b::fillKey(ovr.key);
    ovr.spec=ov65b::fields();
    ovr.specWorkUs=(ov65b::workEnd>ov65b::workStart)?(ov65b::workEnd-ov65b::workStart):0;
    ov65::VerifyInput vi{};
    vi.enabled=ovr.enabled;vi.posted=ovr.launched;vi.invalidated=ovr.invalid;vi.cancelled=false;
    vi.timedout=ovr.timedOut;vi.worker_failed=false;vi.worker_done=wdone;vi.worker_rc=wrc;
    vi.current_gen=ovr.gen;vi.current_token=turn.token;vi.current_seed=rx.seed;vi.current_model_tag=rx.seed;
    vi.final_n=c.n;vi.final_pcm=pcm;vi.snapshot=ov65b::snap;
    vi.final_trim_a=tr.a;vi.final_trim_b=tr.b;vi.final_floor_x1000=tr.floor_x1000;
    vi.final_frames=frames;vi.final_feature_sha=fsha;vi.key=&ovr.key;vi.result=&ovr.spec;vi.group_expected=ovr.spec.winner>=1&&ovr.spec.winner<=1000?group63[ovr.spec.winner-1]:-1;
    ov65::VerifyDecision vd=ov65::verify_final(vi);
    if(vd.reuse && (ovr.prefixN!=ovr.key.prefix_n || memcmp(rx.x,ov65b::feat,size_t(frames)*40*sizeof(float))!=0)){
      vd.reuse=false;vd.reason="FEATURE_BYTES";
    }
    ovr.reason=vd.reason;
    if(vd.reuse){ov65b::copyOutTo(out);ovr.reused=true;useSpec=true;}
    else ovr.fallback=true;
  }else if(ovr.enabled){
    ovr.reason="NOT_POSTED";
  }else{
    ovr.reason=ovr.failClosed?"FAIL_CLOSED":"DISABLED";
  }
  memset(pcm,0,512000);
  const int64_t choice=clock63();
  int paired=0;
  if(!useSpec||compare){
    KR61 speculative=out;
    double trace[34];memcpy(trace,reasons64,sizeof(trace));
    if(useSpec)clear62();
    rc=kr61_run(rx.model,weights,rx.seed,rx.x,frames,1,scratch,capacity,micros,checkpoint,&timer,&out);
    if(useSpec){
      paired=(!rc&&!memcmp(&out,&speculative,offsetof(KR61,acoustic_us))&&!memcmp(trace,reasons64,sizeof(trace)))?1:-1;
      if(paired!=1){ov65b::setEnabled(false);puts("O66 MISMATCH");return finalFail();}
    }
  }
  c.ready=clock63();
  if(rc||out.status||c.ready>=timer.deadline||abort041()||out.winner<1||out.winner>1000
     ||out.group!=group63[out.winner-1]||unsigned(out.offer)>1)return finalFail();
  if(ovr.launched){
    if(!ov65b::zeroAll())return finalFail();
    ovr.zeroOk=ov65b::buffersZero();
    if(!ovr.zeroOk){locked=true;return finalFail();}
  }
  erase63();
  int64_t cleanDone=clock63();
  if(abort041())return false;
  turn.result(out.winner-1,out.offer!=0,c.rms,c.clips,clock63());
  if(chat74){
    printf("A74 DECISION %d %d %d %d %d %d %d %d %d %d %d %d\n",turn.token,int(out.winner),int(out.offer),
      int(out.reason),int(out.call),int(out.verifier),int(out.blocked),frames,c.blocks,c.clips,int(ovr.reused),c.endpoint);
    int64_t last=c.stop-(c.blocks*10-c.last)*1000LL;
    return talk74(out.winner-1,c.last>0&&c.rms>10,!c.clips&&c.last>0,last);
  }
  if(compare||!diagnostic){
    if(trial73){
      const int base=out.offer&&(!out.call||out.reserved);
      const int eligible=turn.pending>=0;
      printf("G73 %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d\n",
        turn.token,int(out.winner),int(out.call),int(out.verifier),int(out.blocked),
        int(out.primary_offer),int(out.reserved),int(out.secondary_offer),
        base,int(out.offer),int(base&&eligible),eligible,int(c.rms>10),
        int(out.reason),int(reasons64[11]),int(reasons64[12]),int(reasons64[13]),int(reasons64[22]));
      printf("V73 %d",turn.token);
      for(double v:reasons64){
        int32_t z=(!std::isfinite(v)||v>20000||v< -20000)?INT32_MIN:int32_t(v*100000.);
        printf(" %d",int(z));
      }
      puts("");
    }
    if(c.observe71){
      const auto& s=c.stat71;
      const auto& a=s.after[0];const auto& b=s.after[1];
      printf("S71 %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d\n",
             turn.token,s.ticks,s.delayed,s.delayed_lost,
             a.first,a.active,a.strong,a.shorts,a.mids,a.longs,a.width,a.longest,
             b.first,b.active,b.strong,b.shorts,b.mids,b.longs,b.width,b.longest);
      printf("T71 %d %lld %lld %lld %lld %d %d\n",turn.token,(long long)time71.age,
             (long long)time71.front_done,(long long)time71.probe,(long long)time71.end,
             time71.risk,time71.suggest);
    }
    printf("O70 token=%d handoff=%d publish=%lld front=%lld concurrent=%lld elapsed=%lld reap=%lld timeout=%d\n",
      turn.token,int(handoff70),(long long)release70,(long long)(feEnd70-feStart70),
      (long long)parallelUs70,(long long)spent70,(long long)reapUs70,int(ovr.timedOut));
    printf("O68 token=%d posts=%d resumed=%d scrub=%d scrub_us=%lld first=%d final=%d gen=%llu\n",
           turn.token,ovr.plan.posts,ovr.resumed,int(ovr.scrubbed),(long long)ovr.scrubUs,
           ovr.firstBlock,ovr.launchBlock,(unsigned long long)ovr.gen);
    printf("O66 token=%d launched=%d reuse=%d paired=%d reason=%s wait=%lld worker=%lld select=%lld ready=%lld clean=%lld gap=%lld zero=%d stack=%u\n",
           turn.token,int(ovr.launched),int(ovr.reused),paired,ovr.reason,(long long)ovr.waitUs,(long long)ovr.specWorkUs,
           (long long)(choice-c.stop),(long long)(c.ready-c.stop),(long long)(cleanDone-c.ready),(long long)c.maxgap,
           int(ovr.zeroOk),unsigned(ov65b::stackFree));
  }
  if(diagnostic){
    // Report the unmodified path. Do not present or play a candidate in this mode.
    printf("A61 TRACE %d %d %d %d %d",turn.token,int(out.offer),int(turn.pending>=0),int(c.rms>10),int(c.clips==0));
    for(double v:reasons64){
      int32_t z=(!std::isfinite(v)||v>20000||v< -20000)?INT32_MIN:int32_t(v*100000.);
      printf(" %d",int(z));
    }
    puts("");

  }
  printf("A61 OFFER %d %d %d %d %d %d %d %d %d %d %d %d %lld %lld %lld %lld %lld %lld %lld\n",
    turn.token,int(out.winner),turn.pending>=0?int(answer[turn.pending]):-1,
    int(out.group),int(out.call),int(out.verifier),int(out.blocked),frames,c.blocks,c.endpoint,c.last,c.clips,
    (long long)c.start,(long long)c.stop,(long long)(t-c.stop),(long long)c.ready,(long long)out.total_us,
    (long long)out.second_us,(long long)c.maxgap);
  if(diagnostic)turn.cancel();
  return true;
}
static bool play63(int id){
  int64_t yes=clock63();
  if(!codec||!warmed||!unpack63(bank,pcm,id)||abort041())return false;
  printf("A61 PLAY %d %d\n",turn.token,id);fflush(stdout);
  audio034::PcmPlayStats ps{};
  int rc=audio034::play_pcm24_mono(pcm,lengths[id],&ps);
  audio034::pa_set(0);
  if(rc||ps.frames_written!=lengths[id]||ps.first_nonzero_frame<0||abort041())return false;
  printf("A61 PLAYED %d %d %lld %lld %lld\n",turn.token,id,(long long)yes,
         (long long)ps.first_nonzero_us,(long long)clock63());
  return true;
}
static bool live63(){
  turn.expire(clock63());
  if(!strcmp(line,"Q61 CLEAR"))reset74();
  if(!strcmp(line,"Q74 RESET")){
    reset74();turn.cancel();erase63();puts("A74 RESET");return true;
  }
  if(!strcmp(line,"Q74 TALK")){
    if(locked||turn.pending>=0||!warmed||rx.mode||rx.ready||!rx.valid||rx.seed!=144||
        checks!=2380||ov65b::busy()||!ov65b::enabled()||!matches(rx.model,weights,sha144)||abort041()){
      puts("A74 ERROR");return true;
    }
    chat74=true;
    bool ok=listen63(true);
    chat74=false;turn.cancel();erase63();
    if(!ok){reset74();puts("A74 STOP");}
    return true;
  }
  if(!strcmp(line,"Q63 MEM")){mem63();return true;}
  if(!strcmp(line,"Q65 OVERLAP")){
    printf("O65 OVERLAP %d %d\n",int(ov65b::enabled()),int(ov65b::initOk));
    return true;
  }
  if(!strncmp(line,"Q65 OVERLAP ",12)){
    int v=num(line+12);
    if((v!=0&&v!=1)||locked||rx.mode||rx.ready){puts("A61 REJECT");return true;}
    ov65b::setEnabled(v==1);
    printf("O65 OVERLAP %d %d\n",int(ov65b::enabled()),int(ov65b::initOk));
    return true;
  }
  if(!strcmp(line,"Q63 CANCEL")){
    turn.cancel();erase63();puts("A61 CANCELLED");return true;
  }
  if(!strcmp(line,"Q63 CAP R73")){
    if(locked||turn.pending>=0||!warmed||rx.mode||rx.ready||!rx.valid||rx.seed!=144||
       checks!=2380||ov65b::busy()||!ov65b::enabled()||!matches(rx.model,weights,sha144)||abort041()){
      puts("A61 REJECT");return true;
    }
    trial73=true;
    const bool ok=listen63(true);
    trial73=false;
    if(!ok){turn.cancel();erase63();puts("A61 CANCELLED");}
    return true;
  }
  if(turn.pending>=0){
    int id=!strncmp(line,"Q63 YES ",8)?turn.command(line+4,clock63()):-1;
    turn.cancel();
    if(id>=0){
      bool ok=play63(id);erase63();
      if(!ok)puts("A61 CANCELLED");
      return true;
    }
    if(strcmp(line,"Q61 CLEAR")){puts("A61 REJECT");return true;}
  }
  if(!strcmp(line,"Q64 DIAG")||!strcmp(line,"Q66 DIAG")){
    bool compare=!strcmp(line,"Q66 DIAG");
    if(compare&&!ov65b::enabled()){puts("A61 REJECT");return true;}
    if(locked||warmed||rx.mode||rx.ready||!rx.valid||checks!=2380||
       !matches(rx.model,weights,rx.seed==144?sha144:sha145)||abort041()){
      puts("A61 REJECT");return true;
    }
    if(!listen63(true,true,compare)){turn.cancel();erase63();puts("A61 CANCELLED");}
    return true;
  }
  if(strncmp(line,"Q63 ",4))return false;
  if(locked||rx.mode||rx.ready||!rx.valid||checks!=2380){puts("A61 REJECT");return true;}
  if(!strcmp(line,"Q63 WARM")){
    bool ok=warm63();erase63();
    puts(ok?"A61 WARM 61":"A61 REJECT");return true;
  }
  if(!strncmp(line,"Q63 CACHE ",10)){
    int n=num(line+10);
    if((n==73728||n==155648||n==204800||n==cacheBytes)&&n<=cacheBytes&&n>0){
      clear62();limitCache=n;config62(2,cache62,n);
      printf("A61 CACHE %d\n",n);
    }else puts("A61 REJECT");
    return true;
  }
  if(warmed&&(!strcmp(line,"Q63 CAP AUTO")||!strcmp(line,"Q63 CAP FIXED"))&&
      matches(rx.model,weights,rx.seed==144?sha144:sha145)&&!abort041()){
    if(!listen63(!strcmp(line,"Q63 CAP AUTO"))){
      turn.cancel();erase63();puts("A61 CANCELLED");
    }
    return true;
  }
  puts("A61 REJECT");return true;
}
