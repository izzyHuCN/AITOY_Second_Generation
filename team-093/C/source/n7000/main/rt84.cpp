#include "rt84.h"
#include "trace93.h"
#include "engine.h"
#include <atomic>
#include <cstring>
#include <cstdlib>
#include <cstdint>
#ifdef ESP_PLATFORM
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "esp_heap_caps.h"
#include "esp_system.h"
#if CONFIG_FREERTOS_UNICORE || !CONFIG_ESP_MAIN_TASK_AFFINITY_CPU0
#error "084 requires app_main on CPU0 and worker on CPU1"
#endif
#else
#include <cassert>
#include <mutex>
#include <condition_variable>
#include <thread>
#endif
Trace84 trace84{};
Trace93 trace93{};
int t93_early = 0, t93_wake = 0;
extern "C" void t93_reset(void){
  Trace93 keep=trace93;
  trace93=Trace93{};
  (void)keep;
}
extern "C" void t93_switch(int early,int wake){t93_early=early?1:0;t93_wake=wake?1:0;}
extern "C" void t93_span(int a,int b,int kind,int64_t ready_us,int64_t submit_us){
  ++trace93.spans;
  trace93.cur_a=a;trace93.cur_b=b;trace93.cur_kind=kind;
  trace93.cur_ready_us=ready_us;trace93.cur_submit_us=submit_us;trace93.cur_open=1;
}
extern "C" void t93_add_wait(int64_t us){trace93.acc_wait_us+=us;}
extern "C" void t93_add_xfer(int64_t us){trace93.acc_xfer_us+=us;}
extern "C" void t93_add_front(int64_t us){trace93.acc_front_us+=us;}
extern "C" void t93_add_sync(int64_t us){trace93.acc_sync_us+=us;}
extern "C" void t93_chunk(int first,int rows,int64_t total_us,int64_t enc_us,int64_t dec_us,int64_t done_us){
  if(trace93.blocks>=T93_BLOCKS)return;
  t93_block &k=trace93.blk[trace93.blocks++];
  k.index=first;k.rows=rows;k.span_a=trace93.cur_a;k.span_b=trace93.cur_b;k.kind=trace93.cur_kind;
  k.reason=0;k.ready_us=trace93.cur_ready_us;k.submit_us=trace93.cur_submit_us;
  k.wait_us=trace93.acc_wait_us;k.xfer_us=trace93.acc_xfer_us;
  /* front_us = mel/conv0/im2col/conv2 charged to this chunk + the sub/stack projection
     that precedes the encoder call.  dec_us and sync_us are measured INSIDE enc_us,
     so they are reported separately but never subtracted from it. */
  k.front_us=trace93.acc_front_us+(total_us-enc_us);
  k.enc_us=enc_us;k.dec_us=dec_us;k.sync_us=trace93.acc_sync_us;k.done_us=done_us;k.avail_us=0;
  trace93.acc_wait_us=trace93.acc_xfer_us=trace93.acc_front_us=trace93.acc_sync_us=0;
}
extern "C" void t93_invalidate(int reason){
  ++trace93.resets;
  for(int i=0;i<trace93.blocks;i++)if(!trace93.blk[i].reason){
    trace93.blk[i].reason=reason;
    ++trace93.disc_blocks;
    trace93.disc_us+=trace93.blk[i].enc_us+trace93.blk[i].front_us;   /* dec/sync are inside enc */
  }
  trace93.blocks=0;
  trace93.acc_wait_us=trace93.acc_xfer_us=trace93.acc_front_us=trace93.acc_sync_us=0;
  trace93.cur_open=0;
}
extern "C" void t93_avail(int64_t us){
  for(int i=0;i<trace93.blocks;i++)if(!trace93.blk[i].reason)trace93.blk[i].avail_us=us;
}
extern "C" int t93_dump(int i,int64_t *out,int n){
  if(i<0||i>=trace93.blocks||n<T93_FIELDS)return 0;
  const t93_block &k=trace93.blk[i];
  out[0]=k.index;out[1]=k.rows;out[2]=k.span_a;out[3]=k.span_b;out[4]=k.kind;out[5]=k.reason;
  out[6]=k.ready_us;out[7]=k.submit_us;out[8]=k.wait_us;out[9]=k.xfer_us;out[10]=k.front_us;
  out[11]=k.enc_us;out[12]=k.dec_us;out[13]=k.sync_us;out[14]=k.done_us;out[15]=k.avail_us;
  return T93_FIELDS;
}
extern "C" int t93_head(int64_t *out,int n){
  if(n<T93_HEAD)return 0;
  out[0]=trace93.blocks;out[1]=trace93.spans;out[2]=trace93.early_commits;out[3]=trace93.wakeups;
  out[4]=trace93.resets;out[5]=trace93.epoch_us;out[6]=trace93.capture_us;out[7]=t93_early;
  out[8]=t93_wake;out[9]=trace93.cur_a;out[10]=trace93.cur_b;out[11]=trace93.cur_kind;
  out[12]=trace93.acc_wait_us;out[13]=trace93.acc_front_us;
  out[14]=trace93.disc_blocks;out[15]=trace93.disc_us;
  return T93_HEAD;
}
namespace {
constexpr size_t PREFIX=2304*1024;
constexpr size_t CACHE=PREFIX+LM83_BYTES;
const uint8_t *origin,*lmorigin;
uint8_t *cache;
bool initialized=false;
struct Job84 {tasr_job_fn fn;void *ctx;int mid,n;};
// No task owns more than one live dispatch. Publish the job before
// wake-up, publish completion only after its last write. CPU0 is the
// sole allocator and never cancels or releases memory across this barrier.
Job84 job;
std::atomic<unsigned> ticket{0},finished{0};
void evaluate(){
  unsigned id=ticket.load(std::memory_order_acquire);
  auto j=job;
  j.fn(j.ctx,j.mid,j.n,1);
  finished.store(id,std::memory_order_release);
}
#ifdef ESP_PLATFORM
SemaphoreHandle_t ack;
TaskHandle_t helper;
static void worker(void*){
  if(xPortGetCoreID()!=1)esp_restart();
  xSemaphoreGive(ack);
  for(;;){
    ulTaskNotifyTake(pdTRUE,portMAX_DELAY);
    evaluate();
    if(xSemaphoreGive(ack)!=pdTRUE)esp_restart();
  }
}
void launch(){xTaskNotifyGive(helper);}
void join(unsigned id){
  if(xSemaphoreTake(ack,pdMS_TO_TICKS(3500))!=pdTRUE||
     id!=finished.load(std::memory_order_acquire)){
    // If a task cannot be joined, never touch outstanding pointers again.
    esp_restart();
  }
}
#else
struct Worker{
 std::thread th;std::mutex m;std::condition_variable cv;bool end=false,go=false,done=false;
 Worker(){th=std::thread([this](){
  std::unique_lock<std::mutex> lock(m);
  for(;;){
   cv.wait(lock,[&]{return go||end;});if(end)return;
   go=false;lock.unlock();evaluate();lock.lock();done=true;cv.notify_one();
  }
 });}
 ~Worker(){{std::lock_guard<std::mutex> lock(m);end=true;}cv.notify_one();th.join();}
};
Worker *ptr;
Worker &host(){if(!ptr)ptr=new Worker;return *ptr;}
void launch(){auto&w=host();std::lock_guard<std::mutex> lock(w.m);w.go=true;w.cv.notify_one();}
void join(unsigned id){
 auto &w=host();std::unique_lock<std::mutex> lock(w.m);
 w.cv.wait(lock,[&]{return w.done;});w.done=false;
 assert(id==finished.load(std::memory_order_acquire));
}
#endif
}
#ifndef ESP_PLATFORM
extern "C" void host84_stop(){delete ptr;ptr=nullptr;initialized=false;free(cache);cache=nullptr;origin=lmorigin=nullptr;}
#endif
extern "C" int worker84_start(){
  if(initialized)return 1;
#ifdef ESP_PLATFORM
  if(xPortGetCoreID()!=0)return 0;
  ack=xSemaphoreCreateBinary();
  if(!ack||xTaskCreatePinnedToCore(worker,"nn84",16384,nullptr,3,&helper,1)!=pdPASS)return 0;
  if(xSemaphoreTake(ack,pdMS_TO_TICKS(250))!=pdTRUE)return 0;
#else
  host();
#endif
  initialized=true;return 1;
}
extern "C" unsigned worker84_stack(){
#ifdef ESP_PLATFORM
  return initialized?unsigned(uxTaskGetStackHighWaterMark(helper)):0;
#else
  return initialized?16384:0;
#endif
}
extern "C" void pair84(tasr_job_fn fn,void *ctx,int n){
  if(!initialized||n<2){
    fn(ctx,0,n,0);return;
  }
  int mid=n/2;
  if(n>=64&&n%16==0)mid=((n+16)/32)*16;
  job={fn,ctx,mid,n};
  unsigned id=ticket.fetch_add(1,std::memory_order_release)+1;
  ++trace84.tasks;
  launch();
  fn(ctx,0,mid,0);
  auto t=clock83();
  join(id);
  auto us=unsigned(clock83()-t);
  if(us>trace84.maxwait_us)trace84.maxwait_us=us;
  t93_add_sync((int64_t)us);
  job={};
}
extern "C" void stage84(int n){trace84.mark[n]=clock83();}
extern "C" int set84(int mode,const uint8_t *m,const uint8_t *lm){
  if(mode<0||mode>3||!m||!lm||!initialized)return 0;
  {
    if(!cache){
#ifdef ESP_PLATFORM
      cache=(uint8_t*)heap_caps_aligned_alloc(64,CACHE,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
#else
      cache=(uint8_t*)malloc(CACHE);
#endif
      if(!cache)return 0;
      memcpy(cache,m,PREFIX);memcpy(cache+PREFIX,lm,LM83_BYTES);
      if(memcmp(cache,m,PREFIX)||memcmp(cache+PREFIX,lm,LM83_BYTES)){free(cache);cache=nullptr;return 0;}
      origin=m;lmorigin=lm;
    }else if(origin!=m||lmorigin!=lm)return 0;
  }
  trace84.mode=mode;trace84.cache_bytes=cache?CACHE:0;
  return 1;
}
extern "C" const uint8_t *hot84(const uint8_t *p,size_t n){
  if(!cache||n>PREFIX)return p;
  uintptr_t off=uintptr_t(p)-uintptr_t(origin);
  return off<=PREFIX-n?cache+off:p;
}
extern "C" const uint8_t *lm84(const uint8_t *p){return cache&&p==lmorigin?cache+PREFIX:p;}
