struct Early86 {
 int a,b,when,last;
 bool sent,ok,used;
 long long began;
};
static Early86 guess,next87;
static std::atomic<bool> retry87{false};
static bool liveAhead;

static int peak86;
static long long bandsUs;
static SemaphoreHandle_t kick,joined;
static TaskHandle_t recorder;
static Capture *active;
static void speculative(const Front87 &f,int n){
 if(!liveAhead)return;
 int a=f.begin(),b=f.end(n);
 const auto&prev=next87.sent?next87:guess;
 if(prev.sent&&(a!=prev.a||b!=prev.b))changed86.store(true);
 if(!f.early()||b<=a||b>n||b-a<400||next87.sent)return;
 if(guess.sent){
  if(!changed86.load()||!retry87.exchange(false))return;
  changed86.store(false);
  next87={a,b,n/16,f.last,true,false,false,clock83()};
 }else guess={a,b,n/16,f.last,true,false,false,clock83()};
 if(xSemaphoreGive(kick)!=pdTRUE)esp_restart();
}
