#include "phones86.h"
#include "cache87.h"
struct Voice87{
 int slot,samples,writeCount,peak,starve,at;
 long long t,seek,read,start,verified,end;
};
static sdmmc_card_t*card87=nullptr;
static bool bank87=false;
static int bankfd=-1;
static bool blockRead87(int fd,void*dest,size_t bytes){
    uint8_t*buf=(uint8_t*)heap_caps_aligned_alloc(16,8192,hot|MALLOC_CAP_DMA);
    if(!buf)return false;
    size_t got=0;
    while(got<bytes){
       size_t n=std::min(size_t(8192),bytes-got);
       if(abort041()||read(fd,buf,n)!=ssize_t(n))break;
       memcpy((uint8_t*)dest+got,buf,n);
       got+=n;
    }
    free(buf);return got==bytes;
}
static int mount87(){
 if(bank87)return 0;
 if(!card87){
   sdmmc_host_t host=SDMMC_HOST_DEFAULT();
   host.slot=SDMMC_HOST_SLOT_1;host.max_freq_khz=SDMMC_FREQ_DEFAULT;
   sdmmc_slot_config_t pins=SDMMC_SLOT_CONFIG_DEFAULT();
   pins.clk=GPIO_NUM_12;pins.cmd=GPIO_NUM_11;pins.d0=GPIO_NUM_13;
   pins.d1=GPIO_NUM_14;pins.d2=GPIO_NUM_21;pins.d3=GPIO_NUM_10;
   pins.width=1;pins.flags|=SDMMC_SLOT_FLAG_INTERNAL_PULLUP;
   esp_vfs_fat_sdmmc_mount_config_t conf{};
   conf.format_if_mount_failed=false;conf.max_files=2;
   if(esp_vfs_fat_sdmmc_mount("/tf",&host,&pins,&conf,&card87)!=ESP_OK){card87=nullptr;return 1;}
 }
 int fd=open("/tf/A087.BIN",O_RDONLY);
 if(fd<0)return 2;
 alignas(16) uint8_t h[512];
 if(lseek(fd,0,SEEK_END)!=off_t(bytes87)||lseek(fd,0,SEEK_SET)!=0||
    !blockRead87(fd,h,512)||!matches(h,512,header87)){close(fd);return 3;}
 bankfd=fd;bank87=true;return 0;
}
static int play87(int id,Voice87&s,bool play){
 if(!bank87||id<1||id>=int(sizeof lookup86/sizeof *lookup86))return 4;
 s.slot=lookup86[id];
 if(s.slot<1||s.slot>445)return 5;
 s.t=clock83();
 const auto&e=list87[s.slot-1];s.samples=e.samples;s.peak=e.peak;
 int bytes=s.samples*2;
 if(lseek(bankfd,e.offset,SEEK_SET)!=off_t(e.offset))return 6;
 s.seek=clock83();
 auto*buf=(int16_t*)heap_caps_aligned_alloc(16,bytes,caps);
 if(!buf)return 7;
 int err=0;
 if(!blockRead87(bankfd,buf,bytes))err=8;
 s.read=clock83();
 if(!err&&!matches((uint8_t*)buf,bytes,e.sha))err=9;
 s.verified=clock83();
 if(!err&&play&&!abort041()){
   audio034::pa_set(1);vTaskDelay(pdMS_TO_TICKS(45));
   for(int pos=0;pos<s.samples;){
     int n=std::min(240,s.samples-pos);
     if(abort041()){err=10;break;}
     long long ts=clock83();
     if(audio034::send86(buf+pos,n)){err=11;break;}
     if(!s.start)for(int i=0;i<n;i++)if(abs(buf[pos+i])>=128){s.at=pos+i;s.start=ts+1000000LL*i/24000;break;}
     s.writeCount=pos+=n;
   }
   if(!err)for(int k=0;k<15;k++)if(audio034::send86(nullptr,240)){err=12;break;}
   audio034::pa_set(0);
   if(!s.start||abort041())err=13;
 }else if(play&&!err)err=14;
 s.end=clock83();
 free(buf);
 if(err){close(bankfd);bankfd=-1;bank87=false;}
 return err;
}
