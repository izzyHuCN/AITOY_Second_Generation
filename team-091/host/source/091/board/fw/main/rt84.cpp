#include "rt84.h"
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
