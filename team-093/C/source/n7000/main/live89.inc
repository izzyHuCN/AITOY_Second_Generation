// The producer publishes a single coherent span in 20 ms units. Audio already
// committed is immutable. The owner may finish twice, never play before join.
static std::atomic<uint32_t> span89{0};
static std::atomic<bool> ended88{false};
static bool replay88=false;
static constexpr bool enable91=true;
static bool useBound92;
static int seenFrom91;
static int replaySamples88=0,seen88=0;
static int64_t epoch88=0;
static unsigned trials89,miss89;
static int earlyMs89;
static int64_t tailStart89,tailFinish89,closed89;
constexpr uint32_t tail89=1u<<31;
static std::atomic<int64_t> spanTime89{0};
static TaskHandle_t inferTask89=nullptr;
// Encoder chunk j completes once the stream holds 20480*j+20520 samples from its
// start (mel rows 4*t2+3 for t2=32j+31). Return the samples that complete every
// chunk the audio already covers, so a stable prefix can be committed early.
static int chunkSpan93(int avail){
 if(avail<20520)return 0;
 const int k=(avail-20520)/20480+1;
 return 20480*(k-1)+20520;
}
extern "C" int64_t spanTime88(void){return spanTime89.load(std::memory_order_acquire);}
static void publish88(const Front88& f,const Retry91& p){
 uint32_t msg=0;
 if(f.run==0&&f.n-std::max(f.hi,f.last)>=(trace84.mode==2?9+f.extra/2:18)&&f.supported()){
   int a=f.begin()/320,b=f.end(f.n*320)/320;
   if(a>=0&&b<=f.n&&b-a>=2)msg=tail89|(unsigned(a)<<10)|unsigned(b);
 }else if(p.from>=0){
   int a=p.from/320,b=p.written/320;
   if(t93_early&&a>=0){
     const int lim=std::min(f.n,f.end(f.n*320)/320);
     const int need=chunkSpan93(lim*320-a*320);
     if(need>0){
       const int b2=(a*320+need+319)/320;
       if(b2>b&&b2<=lim){b=b2;++trace93.early_commits;}
     }
   }
   if(a>=0&&b<=f.n&&b-a>=2)msg=(unsigned(a)<<10)|unsigned(b);
 }
 span89.store(msg,std::memory_order_release);
 spanTime89.store(clock83(),std::memory_order_release);
 if(t93_wake&&inferTask89)xTaskNotifyGive(inferTask89);
}
static void clear89(){
 ended88.store(false);span89.store(0);seen88=0;seenFrom91=-1;
 trials89=miss89=0;tailStart89=tailFinish89=closed89=0;earlyMs89=0;
}
static inline bool end89(){return abort041()||clock83()>=deadline;}
extern "C" int pull88(int*a,int*b){
 static bool init89=false;
 if(!init89){inferTask89=xTaskGetCurrentTaskHandle();init89=true;}
 for(;;){
   if(end89())return -1;
   if(replay88){
     // Exact public audio, wall-clock arrival, identical 1040 ms end wait.
     const int64_t elapsed=clock83()-epoch88;
     const int64_t post=elapsed-(1000LL*replaySamples88)/16;
     *a=0;
     if(post>=1040000){*b=replaySamples88;return 1;}
     if(post>=360000&&trace84.mode==1&&!trials89){
         *b=replaySamples88;trials89++;tailStart89=clock83();return 2;
     }
     int available=std::min(int(elapsed/20000)*320,replaySamples88);
     if(available>seen88){*b=seen88=available;return 0;}
   }else{
     if(ended88.load(std::memory_order_acquire)){
       if(!guess.ok||active->quiet)return -1;
       *a=active->a;*b=active->b;return 1;
     }
     uint32_t msg=span89.load(std::memory_order_acquire);
     int lo=int((msg>>10)&1023)*320,hi=int(msg&1023)*320;
     if((msg&tail89)&&trace84.mode>=1&&trials89<2){
        *a=lo;*b=hi;trials89++;tailStart89=clock83();return 2;
     }
     if(msg&&!(msg&tail89)&&(hi>seen88||(enable91&&(lo!=seenFrom91||hi!=seen88)))){
       seenFrom91=lo;
       *a=lo;*b=seen88=hi;return 0;
     }
   }
   if(t93_wake){if(ulTaskNotifyTake(pdTRUE,1))++trace93.wakeups;}
   else vTaskDelay(1);
 }
}
// Returns 1 for an exact final span, 0 to re-decode, -1 for silence/error.
// A changed span can only invalidate a result, never release one.
extern "C" int accept89(int a,int b){
 tailFinish89=clock83();
 for(;;){
   if(end89())return -1;
   if(replay88){
      if(clock83()>=epoch88+(1000LL*replaySamples88)/16+1040000)return 1;
   }else{
      if(ended88.load(std::memory_order_acquire)){
         if(!guess.ok||active->quiet)return -1;
         if(a==active->a&&b==active->b)return 1;
         ++miss89;seen88=0;return 0;
      }
      const uint32_t msg=span89.load(std::memory_order_acquire);
      if(msg&&((int((msg>>10)&1023)*320!=a) || int(msg&1023)*320>b ||
              ((msg&tail89)&&int(msg&1023)*320!=b))){
         ++miss89;seen88=0;return 0;
      }
   }
   if(t93_wake){if(ulTaskNotifyTake(pdTRUE,1))++trace93.wakeups;}
   else vTaskDelay(1);
 }
}
