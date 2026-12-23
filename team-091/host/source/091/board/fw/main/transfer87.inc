#include "blocks87.h"
// Only the exact locally generated package may be installed, once.
// Blocks are checked against firmware constants before any write and on readback.
constexpr unsigned part87=32768;
static_assert(sizeof(blocks87)/sizeof(blocks87[0])==(bytes87+part87-1)/part87);
static int temp87=-1;
static unsigned uploaded87=0;
static const char *const path87="/tf/A087.BIN";
static const char *const tmp87="/tf/A087.TMP";
static bool missing87(const char*name){
 struct stat st{};
 return stat(name,&st)<0&&errno==ENOENT;
}
static int create87(){
 if(bank87||temp87>=0||uploaded87)return 11;
 int err=mount87();
 if(err!=2)return 12+err;
 if(!missing87(path87)||!missing87(tmp87))return 16;
 uint64_t total=0,space=0;
 if(esp_vfs_fat_info("/tf",&total,&space)!=ESP_OK||space<bytes87+1048576u)return 17;
 temp87=open(tmp87,O_CREAT|O_EXCL|O_WRONLY,0600);
 return temp87<0?18:0;
}
static int commit87(uint8_t*buf){
 if(temp87<0||uploaded87!=bytes87)return 20;
 if(fsync(temp87))return 21;
 int fd=temp87;temp87=-1;
 if(close(fd))return 22;
 FILE*f=fopen(tmp87,"rb");
 if(!f)return 23;
 setvbuf(f,nullptr,_IONBF,0);
 bool ok=true;
 for(unsigned off=0;ok&&off<bytes87;off+=part87){
    unsigned k=std::min(part87,bytes87-off);
    ok=fread(buf,1,k,f)==k&&matches(buf,k,blocks87[off/part87]);
    if(!(off%4194304)){printf("A87 CHECK %u\n",off);fflush(stdout);}
 }
 ok=ok&&fgetc(f)==EOF&&feof(f)&&!ferror(f);
 if(fclose(f)||!ok)return 24;
 if(!missing87(path87)||rename(tmp87,path87))return 25;
 return mount87()?26:0;
}
static int ingest87(uint8_t*buf,unsigned rate){
 if(temp87<0||uploaded87>=bytes87)return 30;
 printf("A87 RATE %u %u\n",rate,uploaded87);fflush(stdout);
 if(uart_wait_tx_done(port,pdMS_TO_TICKS(600))!=ESP_OK)return 31;
 vTaskDelay(pdMS_TO_TICKS(80));
 if(uart_set_baudrate(port,rate)!=ESP_OK)return 32;
 vTaskDelay(pdMS_TO_TICKS(250));
 int err=0;
 for(unsigned bad=0;uploaded87<bytes87;){
   unsigned n=std::min(part87,bytes87-uploaded87);
   printf("A87 NEED %u %u\n",uploaded87,n);fflush(stdout);
   unsigned got=0;
   int64_t until=clock83()+4000000;
   while(got<n&&clock83()<until){
     int r=uart_read_bytes(port,buf+got,std::min(n-got,2048u),pdMS_TO_TICKS(got?150:2000));
     if(r<=0)break;
     got+=unsigned(r);
   }
   if(got!=n||!matches(buf,n,blocks87[uploaded87/part87])){
     vTaskDelay(pdMS_TO_TICKS(150));uart_flush_input(port);
     if(got==0||++bad>=3){err=33;break;}
     continue;
   }
   bad=0;
   if(write(temp87,buf,n)!=ssize_t(n)){err=34;break;}
   uploaded87+=n;
   if(!(uploaded87%4194304)&&fsync(temp87)){err=35;break;}
 }
 printf("A87 DOWN %d %u\n",err,uploaded87);fflush(stdout);
 uart_wait_tx_done(port,pdMS_TO_TICKS(500));vTaskDelay(pdMS_TO_TICKS(120));
 uart_set_baudrate(port,115200);uart_flush_input(port);vTaskDelay(pdMS_TO_TICKS(350));
 return err;
}
static int transfer87(const char*op){
 if(!strcmp(op,"NEW"))return create87();
 if(!strcmp(op,"POS"))return temp87<0?40:0;
 if(temp87<0)return 41;
 auto*buf=(uint8_t*)heap_caps_aligned_alloc(16,part87,caps);
 if(!buf)return 42;
 int err=43;
 if(!strcmp(op,"SEND2"))err=ingest87(buf,2000000);
 else if(!strcmp(op,"SEND1"))err=ingest87(buf,921600);
 else if(!strcmp(op,"SEND0"))err=ingest87(buf,460800);
 else if(!strcmp(op,"SEAL"))err=commit87(buf);
 free(buf);return err;
}
