#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/uart.h"
#include "esp_heap_caps.h"
#include "esp_psram.h"
#include "esp_timer.h"
#include "esp_app_desc.h"
#include "esp_system.h"
#include "spi_flash_mmap.h"
#include "mbedtls/sha256.h"
#include "mbedtls/platform_util.h"
#include "transport61.h"
#include "acoustic_chain.h"
#include "audio_io034.h"
#include "p7trim036.h"
#include "pause_candidate.h"
#include "engine.h"
#include "rt84.h"
#include "front84.h"
#include "front85.h"
#include <cmath>
#include <cstdio>
#include <cstring>
#include <cstdlib>
namespace audio034 {int rx_on();int rx_off();unsigned overflow_count();}
#include <algorithm>
#include <atomic>
#include "freertos/semphr.h"
static std::atomic<bool> changed86{false},cancel86{false};
bool abort041(){
  if(cancel86.load())return true;
  size_t bytes=0;
  if(uart_get_buffered_data_len(UART_NUM_0,&bytes)!=ESP_OK)return true;
  if(!bytes)return false;
  cancel86.store(true);uart_flush_input(UART_NUM_0);return true;
}
extern "C" int64_t clock83(){return esp_timer_get_time();}
static int64_t deadline,prevPoll;
extern "C" int cancelled83(){
  int64_t t=clock83();
  if(t<deadline && t-prevPoll<20000)return 0;
  vTaskDelay(1);
  prevPoll=clock83();
  return changed86.load()||abort041()||prevPoll>=deadline;
}
#include "bands86.h"
#include "driver/sdmmc_host.h"
#include "sdmmc_cmd.h"
#include "esp_vfs_fat.h"
#include "retry91.h"
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <cerrno>
namespace audio034 { int send86(const int16_t*,int); }
namespace {
using namespace transport61;
constexpr auto port=UART_NUM_0;
constexpr auto caps=MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT;
constexpr auto hot=MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT;
constexpr int maxSamples=96000;
constexpr const char *modelsha="401db1f5e7789cef76c2953c108778539eb668aef9524e82bff7ea3e265c07ef";
constexpr const char *lmsha="8329a4c94992653f6d1592be1d7747f2d3009473767d0d25c81c17a72af91283";
constexpr size_t modelOff=0x200000,lmOff=0xa00000;
static_assert(modelOff+MODEL83_BYTES<=lmOff&&lmOff+LM83_BYTES<=0x1000000);
static_assert(sizeof(float)==4 && CONFIG_ESP_CONSOLE_UART_NUM==0 && CONFIG_ESP_CONSOLE_UART_BAUDRATE==115200);
spi_flash_mmap_handle_t mapModel,mapLM;
const uint8_t *model,*lm;
char line[maxline],elf[65];
bool ready,codec,workerReady,hasTime;
struct Timing {
  int id;
  Trace84 trace;
  int64_t asr;
  unsigned stack;
  int raw_last,front_last;
} lastTime;
#include "allowed91.h"
bool public85(const char* digest){
  for(const auto *s:allowed91)if(!strcmp(digest,s))return true;
  return false;
}
void trace85(bool sub){
  printf("A85 %s %d",sub?"SUB":"TRACE",lastTime.id);
  auto *d=sub?lastTime.trace.sub:lastTime.trace.hash;
  for(int i=0;i<(sub?4:18);i++)printf(" %08x",unsigned(d[i]));
  putchar('\n');
}
void emitProfile(){
  const auto &v=lastTime.trace;
  printf("A85 STAT %d %d %d %d %d %d %lld %lld %lld %lld",lastTime.id,v.samples,v.old_quiet,v.test_quiet,
      v.staged,v.hot,v.stage_us[0],v.stage_us[1],v.stage_us[2],v.stage_us[3]);
  for(int k:v.quietdiag)printf(" %d",k);
  putchar('\n');
}
void emitTime(){
  auto &v=lastTime;
  auto &j=v.trace;
  auto m=j.mark;
  int64_t assembly=v.asr?m[0]:0;
  int64_t fe=v.asr?m[1]-m[0]:0;
  int64_t sub=v.asr?m[2]-m[1]:0;
  int64_t enc=v.asr?m[3]-m[2]:0;
  int64_t dec=v.asr? v.asr-m[3] :0;
  printf("A84 TIME %d %d %d %lld %lld %lld %lld %lld %d %u %u %u %d %lld %d %d\n",
    v.id,j.mode,j.vad,fe,sub,enc,dec,assembly,j.tasks,j.cache_bytes,j.maxwait_us,v.stack,j.reused,j.ahead_us,v.raw_last,v.front_last);
}
int token;
int16_t *pcm;
result83 *result;
struct Upload {int got,total;bool valid;char sha[65];} rx;
constexpr char alphabet[]="0123456789abcdef";
void hexstr(const uint8_t* raw,char* str){
  for(int i=0;i<32;i++){str[i*2]=alphabet[raw[i]>>4];str[i*2+1]=alphabet[raw[i]&15];}
  str[64]=0;
}
bool matches(const uint8_t* src,int n,const char* target){
  uint8_t digest[32];char actual[65];
  alignas(16) uint8_t b[1024];
  mbedtls_sha256_context ctx;mbedtls_sha256_init(&ctx);
  int err=mbedtls_sha256_starts(&ctx,0);
  for(int i=0;i<n&&!err;i+=1024){
    int k=(n-i>1024)?1024:n-i;
    memcpy(b,src+i,k);
    err=mbedtls_sha256_update(&ctx,b,k);
    if((i&0x3ffff)==0)vTaskDelay(1);
  }
  if(!err)err=mbedtls_sha256_finish(&ctx,digest);
  mbedtls_sha256_free(&ctx);
  mbedtls_platform_zeroize(b,sizeof b);
  if(err)return false;
  hexstr(digest,actual);
  return !strcmp(actual,target);
}
#include "card87.inc"
bool mapBlob(size_t off,int n,const char* digest,spi_flash_mmap_handle_t *h,const uint8_t **dst){
  const void* mapped=nullptr;
  if(spi_flash_mmap(off,n,SPI_FLASH_MMAP_DATA,&mapped,h)!=ESP_OK||!mapped)return false;
  auto p=static_cast<const uint8_t*>(mapped);
  if(!matches(p,n,digest)){spi_flash_munmap(*h);return false;}
  *dst=p;return true;
}
void status(){
  printf("A61 STATUS %s %d %d %d %d %d %u %u %u\n",elf,int(ready),int(rx.total!=0),int(codec),
    model?MODEL83_BYTES:0,lm?LM83_BYTES:0,unsigned(esp_psram_get_size()),unsigned(heap_caps_get_free_size(caps)),unsigned(heap_caps_get_free_size(hot)));
}
void clear(){
  ahead84_stop();
  if(pcm)mbedtls_platform_zeroize(pcm,maxSamples*sizeof(int16_t));
  if(result)mbedtls_platform_zeroize(result,sizeof *result);
  mbedtls_platform_zeroize(&rx,sizeof rx);
  // Replay-only firmware has no audio path.
}
void reject(){clear();puts("A61 REJECT");}
void stop(const char* reason){clear();printf("A83 STOP %d %s\n",token,reason);}
struct Capture {
  Retry91 prefix;
  bool quiet=false;
  const char*err="capture";
  int a=0,b=0;
  int diag[8]{};
  int raw_last=0,front_last=0;
  int n=0,clips=0,endpoint=0,last=0;
  int64_t start=0,energy=0;
};
#include "parallel86.inc"
#include "trace93.h"
#include "live89.inc"
#include "card93.inc"
// No path to hardware capture. Replay only the ten approved public inputs.
bool record(Capture& c){
  Front88 f{};
  c.start=clock83();
  while(c.n+320<=maxSamples){
    const int64_t due=c.start+1000LL*(c.n+320)/16;
    while(clock83()<due){if(cancel86.load())return false;vTaskDelay(1);}
    c.n+=320;
    const bool done=f.push(pcm+c.n-320);
    if(done){c.endpoint=1;break;}
    c.prefix.step(f,enable91);
    publish88(f,c.prefix);
  }
  c.quiet=!f.supported();
  c.front_last=c.last=f.hi*20;
  c.a=f.begin();c.b=f.end(c.n);
  c.diag[0]=f.lo;c.diag[1]=f.hi;c.diag[2]=f.hits;c.diag[3]=f.best;
  for(int k=0;k<3;k++)c.diag[4+k]=f.floor[k];
  c.diag[7]=f.peak;
  return true;
}
static void record86(void*){
 for(;;){
   ulTaskNotifyTake(pdTRUE,portMAX_DELAY);
   guess.ok=record(*active);
   closed89=clock83();
   ended88.store(true,std::memory_order_release);
   xSemaphoreGive(joined);
 }
}
void emit(const char *tag,const char *txt){
  int len=int(strlen(txt));printf("A83 %s %d %d ",tag,token,len);
  if(!len)putchar('-');
  for(int j=0;j<len;j++){
    unsigned char b=txt[j];putchar(alphabet[b>>4]);putchar(alphabet[b&15]);
  }
  putchar('\n');
}
void replay90(){
  constexpr bool mic=true; // use capture timing with a simulated producer only
  if(!rx.valid||!public85(rx.sha)||rx.total>134000||!matches((uint8_t*)pcm,rx.total,rx.sha))return stop("input");
  memmove(pcm+6400,pcm,rx.total);
  memset(pcm,0,12800);
  memset(pcm+6400+rx.total/2,0,2*(maxSamples-6400)-rx.total);

  guess={};next87={};retry87.store(false);liveAhead=trace84.vad;changed86.store(false);peak86=-1;bandsUs=0;
  int speculativeResult=0,rc=0;
  hasTime=false;
  int mode=trace84.mode,vad=trace84.vad;unsigned bytes=trace84.cache_bytes;
  trace84={};trace84.mode=mode;trace84.vad=vad;trace84.cache_bytes=bytes;
  trace84.old_quiet=trace84.test_quiet=-1;
  trace84.requested92=useBound92;
  t93_reset();trace93.epoch_us=clock83();
  t93_switch(T93_EARLY_DEFAULT,T93_WAKE_DEFAULT);   /* both default to 0: 092 baseline path */
  token=(token==INT32_MAX)?1:token+1;
  Capture c;
  clear89();
  if(mic){
    clear89();
    replay88=false;seen88=0;
    prevPoll=clock83();deadline=prevPoll+45000000;
    active=&c;xTaskNotifyGive(recorder);
    rc=infer83(model,lm,pcm,maxSamples,result);
    if(xSemaphoreTake(joined,pdMS_TO_TICKS(16000))!=pdTRUE)esp_restart();
    active=nullptr;
    peak86=int(trials89);
    guess.used=trials89>miss89;
    guess.when=tailStart89?int((tailStart89-c.start)/1000):0;
    speculativeResult=int(miss89);
    bandsUs=tailFinish89?closed89-tailFinish89:0;
    if(!guess.ok||abort041())return stop(ready?c.err:"codec");
    trace84.samples=c.n;
    trace84.old_quiet=c.quiet;
    bool quiet=c.quiet;
    memcpy(trace84.quietdiag,c.diag,sizeof c.diag);
    if(quiet){
      printf("A83 BAND %d %d %lld\n",token,peak86,bandsUs);
      lastTime={token,trace84,0,worker84_stack(),c.raw_last,c.front_last};hasTime=true;
      clear();printf("A83 QUIET %d\n",token);return;
    }
  }else{
    c.n=rx.total/2;
    trace84.samples=c.n;
    if(!matches((uint8_t*)pcm,rx.total,rx.sha)||abort041())return stop("hash");
    trace84.diagnostic=public85(rx.sha);
    if(!trace84.diagnostic)return stop("scope");
  }
  printf("A83 PROCESS %d %d %d %d %d\n",token,c.n,c.clips,c.endpoint,c.last);fflush(stdout);
  int a=0,b=c.n;
  const int64_t beginProcess=clock83();
  const int64_t estimated=mic?c.start+1000LL*c.last:beginProcess;
  int64_t start=estimated<beginProcess?estimated:beginProcess;
  if(mic){
    a=c.a;b=c.b;
    if(a<0||b>c.n||b-a<400)return stop("trim");
  }
  if(abort041())return stop("cancel");
  if(!mic){
    replay88=true;replaySamples88=c.n;seen88=0;
    epoch88=prevPoll=clock83();deadline=prevPoll+45000000;
    rc=infer83(model,lm,pcm,c.n,result);
    start=epoch88+(1000LL*c.n)/16;
    guess.used=trials89>miss89;
    guess.when=tailStart89?int((tailStart89-start)/1000):0;
    bandsUs=tailFinish89?start+1040000-tailFinish89:0;
  }
  const int64_t complete92=clock83()-start;
  const int64_t elapsed=trace84.ready92-start;
  for(int i:{2,3}){
    if(trace84.stage_us[i])trace84.stage_us[i]-=start;
    else trace84.stage_us[i]=INT64_MIN;
  }
  if(abort041()||rc==-1||clock83()>=deadline)return stop("cancel");
  if(rc)return stop(rc==-2?"memory":rc==-7?"score":"asr");
  Voice87 say{};
  if(elapsed<=0||elapsed>complete92||result->count!=3)return stop("rank");
  {
    int voiceErr=read92(say);
    if(voiceErr){printf("A83 STOP %d voice%d\n",token,voiceErr);clear();return;}
  }
  printf("A83 VOICE %d %d %d %d %d %d %d %lld %lld %lld %lld %lld %d %d %d %d %lld %u %u\n",
   token,say.slot,say.samples,say.writeCount,say.peak,say.starve,say.at,say.seek-say.t,say.read-say.t,
   say.start?say.start-start:0LL,say.verified-say.t,say.end?say.end-start:0LL,guess.when,int(guess.used),
   speculativeResult,peak86,bandsUs,unsigned(uxTaskGetStackHighWaterMark(recorder)),unsigned(uxTaskGetStackHighWaterMark(nullptr)));
  printf("A92 RANK %d %d %d %d %d %lld %d %d %d %lld",token,trace84.requested92,c.prefix.retry,trace84.drops91,trace84.bytes91,trace84.rank91_us,
    trace84.applied92,trace84.visits92,trace84.fallback92,complete92);
  for(int j=0;j<3;j++)printf(" %d %d",trace84.top91[j],trace84.scores91[j]);
  putchar('\n');
  for(int j=0;j<trace84.drops91;j++){
    const auto& x=trace84.discarded[j];
    printf("A92 DROP %d %d %d %d %d %d %lld %lld\n",token,j,x.kind,x.a,x.b,x.frames,x.work_us,x.reset_us);
  }
  emit("TEXT",result->text);emit("GREEDY",result->greedy);
  for(int j=0;j<result->count;j++)
    printf("A83 CAND %d %d %d %lld\n",token,j+1,result->item[j].id,(long long)trace84.scores91[j]);
  int count=result->count,nf=result->frames;
  int64_t asr=result->asr_us,score=result->rank_us;
  lastTime={token,trace84,asr,worker84_stack(),c.raw_last,c.front_last};hasTime=true;
  clear();
  {
    int64_t head[T93_HEAD];
    trace93.capture_us=mic?c.start:epoch88;   /* capture-side anchor for the A93 stamps */
    if(t93_head(head,T93_HEAD)){
      printf("A93 HEAD %d %d %d %d %d %d %lld %lld %d %d %d %d %d %lld %lld %d %lld %lld\n",token,
        int(head[0]),int(head[1]),int(head[2]),int(head[3]),int(head[4]),
        (long long)head[5],(long long)head[6],int(head[7]),int(head[8]),int(head[9]),
        int(head[10]),int(head[11]),(long long)head[12],(long long)head[13],
        int(head[14]),(long long)head[15],(long long)start);
      for(int i=0;i<int(head[0]);i++){
        int64_t q[T93_FIELDS];
        if(!t93_dump(i,q,T93_FIELDS))continue;
        printf("A93 BLK %d %d %d %d %d %d %d %d %lld %lld %lld %lld %lld %lld %lld %lld %lld %lld\n",
          token,i,int(q[0]),int(q[1]),int(q[2]),int(q[3]),int(q[4]),int(q[5]),
          (long long)q[6],(long long)q[7],(long long)q[8],(long long)q[9],(long long)q[10],
          (long long)q[11],(long long)q[12],(long long)q[13],(long long)q[14],(long long)q[15]);
      }
    }
  }
  c93_emit(token);
  printf("A83 DONE %d %d %d %d %d %lld %lld %lld %u %u %u\n",token,count,nf,a,b,elapsed,asr,score,
    unsigned(uxTaskGetStackHighWaterMark(nullptr)),unsigned(heap_caps_get_minimum_free_size(hot)),unsigned(heap_caps_get_minimum_free_size(caps)));
}



void command(){
  cancel86.store(false);
  if(!strcmp(line,"Q61 STATUS"))return status();
  if(!strcmp(line,"Q61 CLEAR")){clear();hasTime=false;lastTime={};puts("A61 CLEAR");return;}
  if(!ready)return reject();

  if(!rx.total&&!strncmp(line,"Q92 TIGHTER ",12)&&strlen(line)==13&&(line[12]=='0'||line[12]=='1')){
    useBound92=line[12]=='1';printf("A92 TIGHTER %d\n",int(useBound92));return;
  }
  if(!rx.total&&!strcmp(line,"Q87 CARD")){
    int err=mount87();printf("A87 CARD %d %u 445\n",err,bytes87);return;
  }
  if(!rx.total&&!strcmp(line,"Q93 CARD")){c93_cmd_card();return;}
  if(!rx.total&&!strcmp(line,"Q93 PLAY")){c93_cmd_play(token);return;}
  if(!bank87&&(!strcmp(line,"Q83 CAP")||!strcmp(line,"Q83 RUN")))return reject();
  if(!rx.total&&!strcmp(line,"Q84 TIME")&&hasTime)return emitTime();
  if(!rx.total&&!strcmp(line,"Q85 STAT")&&hasTime)return emitProfile();
  if(!rx.total&&hasTime&&lastTime.trace.diagnostic){
    if(!strcmp(line,"Q85 TRACE"))return trace85(false);
    if(!strcmp(line,"Q85 SUB"))return trace85(true);
  }
  if(!rx.total&&!strncmp(line,"Q84 MODE ",9)&&strlen(line)==10){
    if(line[9]>'2'||!set84(line[9]-'0',model,lm))return reject();
    printf("A84 MODE %d %u %d\n",trace84.mode,trace84.cache_bytes,int(workerReady));return;
  }
  if(!rx.total&&!strncmp(line,"Q84 VAD ",8)&&strlen(line)==9&&(line[8]=='0'||line[8]=='1')){
    trace84.vad=line[8]-'0';printf("A84 VAD %d\n",trace84.vad);return;
  }
  if(!strcmp(line,"Q83 CAP"))return reject();
  if(!strcmp(line,"Q83 RUN")&&rx.valid)return replay90();
  if(!strcmp(line,"Q61 END")&&rx.total&&!rx.valid&&rx.got==rx.total){
    if(!matches((uint8_t*)pcm,rx.total,rx.sha))return reject();
    rx.valid=true;printf("A61 READY %d %s\n",rx.total/2,rx.sha);return;
  }
  char *save=nullptr;
  auto tok=[&](){return strtok_r(nullptr," ",&save);};
  auto a=strtok_r(line," ",&save);auto b=tok();
  if(!a||!b)return reject();
  if(!strcmp(a,"Q83")&&!strcmp(b,"LOAD")&&!rx.total){
    int n=num(tok());auto digest=tok();
    if(n<400||n>maxSamples||!hex(digest,64)||tok())return reject();
    if(n>67000||!public85(digest))return reject();
    hasTime=false;
    lastTime={};
    rx.total=2*n;memcpy(rx.sha,digest,65);
    printf("A61 START 2 %d\n",rx.total);return;
  }
  if(!strcmp(a,"Q61")&&!strcmp(b,"PUSH")&&rx.total&&!rx.valid){
    int off=num(tok());auto check=tok();auto data=tok();
    if(off!=rx.got||off>=rx.total||!hex(check,8)||!data||tok())return reject();
    int k=rx.total-off>block?block:rx.total-off;
    auto dest=reinterpret_cast<uint8_t*>(pcm)+off;
    if(!decode(data,dest,k))return reject();
    uint32_t expected=0;
    for(int i=0;i<8;i++)expected=expected*16+(check[i]<='9'?check[i]-'0':check[i]-'a'+10);
    if(crc(dest,k)!=expected)return reject();
    rx.got+=k;printf("A61 ACK %d\n",rx.got);return;
  }
  reject();
}
bool init(){
  if(esp_psram_get_size()<8388608){puts("A83 ERROR psram");return false;}
  if(!mapBlob(modelOff,MODEL83_BYTES,modelsha,&mapModel,&model)){puts("A83 ERROR model");return false;}
  if(!mapBlob(lmOff,LM83_BYTES,lmsha,&mapLM,&lm)){puts("A83 ERROR lm");return false;}
  pcm=static_cast<int16_t*>(heap_caps_aligned_alloc(16,2*maxSamples,caps));
  result=static_cast<result83*>(heap_caps_aligned_alloc(16,sizeof(result83),caps));
  if(!pcm||!result){puts("A83 ERROR allocation");return false;}
  workerReady=worker84_start()!=0;
  if(!workerReady||!set84(0,model,lm)){puts("A83 ERROR worker_cache");return false;}
  kick=xSemaphoreCreateCounting(3,0);joined=xSemaphoreCreateBinary();
  if(!kick||!joined||xTaskCreatePinnedToCore(record86,"rx87",16384,nullptr,6,&recorder,1)!=pdPASS)return false;
  clear();return true;
}
}
extern "C" void app_main(){
  hexstr(esp_app_get_description()->app_elf_sha256,elf);
  if(uart_driver_install(port,8192,0,0,nullptr,0)!=ESP_OK){puts("A83 ERROR uart");return;}
  ready=init();uart_flush_input(port);status();fflush(stdout);
  int used=0;bool discard=false;int64_t last=clock83();
  for(;;){
    uint8_t buf[256];
    int got=uart_read_bytes(port,buf,sizeof(buf),pdMS_TO_TICKS(12));
    if(got<=0){
      if((used||discard||rx.total)&&clock83()-last>30000000){
        used=0;discard=false;mbedtls_platform_zeroize(line,sizeof line);reject();fflush(stdout);
      }
      continue;
    }
    last=clock83();
    for(int i=0;i<got;i++){
      unsigned char ch=buf[i];
      if(ch=='\n'){
        if(i+1<got||discard||!used){uart_flush_input(port);reject();}
        else{line[used]=0;command();}
        fflush(stdout);
        used=0;discard=false;
        mbedtls_platform_zeroize(line,sizeof line);break;
      }
      if(ch=='\r'&&i+1==got)continue;
      if(ch=='\r'&&buf[i+1]=='\n')continue;
      if(ch<32||ch>126||used>=maxline-1)discard=true;
      else if(!discard)line[used++]=char(ch);
    }
    mbedtls_platform_zeroize(buf,sizeof buf);
  }
}

