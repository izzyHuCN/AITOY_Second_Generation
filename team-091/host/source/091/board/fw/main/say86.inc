#include "phones86.h"
#include "nano_front.h"
#include "nano_dsp.h"
#include <atomic>
#ifdef ESP_PLATFORM
extern const uint8_t voiceFront[] asm("_binary_front_q8_bin_start");
extern const uint8_t voiceDsp[] asm("_binary_dsp_weights_bin_start");
namespace audio034 {int send86(const int16_t*,int);}
#else
alignas(16) uint8_t voiceFront[75504],voiceDsp[295688];
#endif
struct Say86 {
 int slot,samples,frames,writeCount,starve,peak,at;
 long long t,mel,first,start,render,end;
 int16_t *out;
 std::atomic<int> ready{0},halt{0};
};
static nano_front_t nf86;
static nano_dsp_t nd86;
#ifdef ESP_PLATFORM
static TaskHandle_t tx86;
static SemaphoreHandle_t sent86;
static Say86 *job86;
static void play86(void*){
 for(;;){
  ulTaskNotifyTake(pdTRUE,portMAX_DELAY);
  auto& s=*job86;
  while(s.ready.load()<std::min(s.samples,std::max(5760,s.samples*30/100))&&!s.halt.load())vTaskDelay(1);
  if(!s.halt.load()){
   audio034::pa_set(1);vTaskDelay(45);
   int pos=0;
   while(pos<s.samples&&!s.halt.load()){
    int n=std::min(240,s.samples-pos);
    if(pos+n>s.ready.load()){
      s.starve++;
      while(pos+n>s.ready.load()&&!s.halt.load())vTaskDelay(1);
      if(s.halt.load())break;
    }
    long long ts=clock83();
    if(audio034::send86(s.out+pos,n)){s.halt.store(1);break;}
    if(!s.start)for(int i=0;i<n;i++)if(abs(s.out[pos+i])>=128){s.at=pos+i;s.start=ts+(long long)i*1000000/24000;break;}
    pos+=n;s.writeCount=pos;
   }
   if(!s.halt.load())for(int i=0;i<8;i++)if(audio034::send86(nullptr,240)){s.halt.store(1);break;}
   audio034::pa_set(0);
  }
  s.end=clock83();xSemaphoreGive(sent86);
 }
}
#endif
static int collect86(const float* x,int n,void*ctx){
 Say86& s=*(Say86*)ctx;
 int k=s.ready.load();
 if(n<1||k+n>s.samples||s.halt.load()||abort041())return 1;
 if(!k)s.first=clock83();
 for(int i=0;i<n;i++){
  float v=x[i]*3.9810717f,a=fabsf(v);
  if(!std::isfinite(a))return 1;
  if(a>0.446684f)a=0.446684f+0.115657f*tanhf((a-0.446684f)/0.115657f);
  int z=int(a*32767.f);
  if(z>s.peak)s.peak=z;
  s.out[k+i]=v<0?-z:z;
 }
 s.ready.store(k+n);
 return 0;
}
static int say86(int id,Say86& s,bool play){
 if(id<1||id>=int(sizeof(lookup86)/sizeof(*lookup86)))return 1;
 s.t=clock83();s.slot=lookup86[id];
 int off=start86[s.slot-1],n=start86[s.slot]-off;
 if(n<1||n>128)return 2;
 int32_t ids[128];int dur[128];
 for(int i=0;i<n;i++)ids[i]=phones86[off+i];
 auto take=[](size_t sz){
#ifdef ESP_PLATFORM
 return heap_caps_aligned_alloc(16,sz,MALLOC_CAP_8BIT|MALLOC_CAP_SPIRAM);
#else
 return malloc(sz);
#endif
 };
 size_t fb=nano_front_arena_bytes(128);
 void *a=nullptr;
#ifdef ESP_PLATFORM
 a=heap_caps_aligned_alloc(16,fb,MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT);
#endif
 if(!a)a=take(fb);
 if(!a)return 3;
 if(nano_front_init_ex(voiceFront,75504,&nf86,a,fb,128)||nano_front_durations(&nf86,ids,n,dur)){free(a);return 4;}
 for(int i=0;i<n;i++)s.frames+=dur[i];
 if(s.frames<2||s.frames>NANO_DSP_MAX_T||abort041()){free(a);return 5;}
 int got=0;
 float *mel=(float*)take(400*s.frames);
 bool ok=mel&&!nano_front_mel_with_durations(&nf86,ids,n,dur,mel,s.frames,&got)&&got==s.frames;
 free(a);
 if(!ok||abort041()){free(mel);return 6;}
 s.mel=clock83();
 auto db=nano_dsp_arena_bytes_for(s.frames);
 void *b=take(db);
 s.samples=int(nano_dsp_required_samples(s.frames));
 s.out=(int16_t*)take(2*s.samples);
 if(!b||!s.out||nano_dsp_init(voiceDsp,295688,b,db,&nd86)){
   free(mel);free(b);free(s.out);return 7;
 }
 nano_dsp_set_phase_per_frame(1);nano_dsp_set_transpose(1);
#ifdef ESP_PLATFORM
 if(heap_caps_get_free_size(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT)>nano_dsp_ctrl_fast_weight_bytes()+49152)
   nd86.ctrl_fast_weights=(float*)heap_caps_aligned_alloc(16,nano_dsp_ctrl_fast_weight_bytes(),MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT);
 if(play){job86=&s;xTaskNotifyGive(tx86);}
#endif
 int e=nano_dsp_render_stream(&nd86,mel,s.frames,2236265385529901705ULL,collect86,&s);
 s.render=clock83();
 if(e||s.ready.load()!=s.samples||s.peak<128)s.halt.store(1);
#ifdef ESP_PLATFORM
 if(play){
   while(xSemaphoreTake(sent86,20)!=pdTRUE){
    if(abort041())s.halt.store(1);
    if(clock83()-s.t>40000000){audio034::pa_set(0);esp_restart();}
   }
   job86=nullptr;
   if(s.writeCount!=s.samples||!s.start)s.halt.store(1);
 }
#endif
 free(nd86.ctrl_fast_weights);nd86.ctrl_fast_weights=nullptr;free(b);free(mel);free(s.out);s.out=nullptr;
 return s.halt.load()?8:0;
}
