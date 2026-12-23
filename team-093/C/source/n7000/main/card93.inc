/* 093-C answer pack. The 7000-slot table stays on the card: the image only pins the
   index header hash and the pack header hash, then verifies what it reads.
   Rules enforced here:
   - a pack that is absent, truncated, mistyped or hash-mismatched is NOT deployed and
     nothing is played; no fixed slot is ever used as a stand-in answer;
   - a subset pack (sample profile) only answers for the slots it really contains;
   - playback exists solely as a temporary timing mode and only for the acoustic first
     place of the round that just finished.
   All new output uses the A93 prefix; no 092 line changes shape. */
#include "c93_pins.h"
#include "c93_index.h"
static int64_t c93_first_block_us=0;
struct C93Clip{int slot=0,samples=0;int16_t*buf=nullptr;int64_t seek_us=0,read_us=0,verify_us=0,first_block_us=0;};
struct C93State{
  int state=0;          /* 0 not deployed, 1 verified */
  int profile=0;        /* 0 none, 1 full, 2 sample */
  int fd_idx=-1,fd_pack=-1;
  c93_entry *list=nullptr;
  uint32_t entries=0;
  uint64_t pack_bytes=0;
  int64_t idx_us=0,pack_us=0;
  int err=0;
  int last_top=0;       /* acoustic first place of the last finished round */
}c93;
static bool c93_read_blocks(int fd,void*dest,size_t bytes){
  uint8_t*buf=(uint8_t*)heap_caps_aligned_alloc(16,8192,hot|MALLOC_CAP_DMA);
  if(!buf)return false;
  size_t got=0;c93_first_block_us=0;
  while(got<bytes){
    size_t n=std::min(size_t(8192),bytes-got);
    const int64_t t0=clock83();
    if(abort041()||read(fd,buf,n)!=ssize_t(n))break;
    if(!got)c93_first_block_us=clock83()-t0;
    memcpy((uint8_t*)dest+got,buf,n);
    got+=n;
  }
  free(buf);return got==bytes;
}
static void c93_drop_index(){if(c93.fd_idx>=0){close(c93.fd_idx);c93.fd_idx=-1;}if(c93.list){free(c93.list);c93.list=nullptr;}}
static void c93_drop_pack(){if(c93.fd_pack>=0){close(c93.fd_pack);c93.fd_pack=-1;}}
static int c93_mount(void){
  if(c93.state==1)return 0;
  if(!card87){int e=mount87();if(!card87){c93.err=100+e;return -1;}}
  for(int k=0;k<2;k++){
    const C93Pin&p=c93_pins[k];
    int fd=open(p.idx_path,O_RDONLY);
    if(fd<0)continue;
    const int64_t t0=clock83();
    const off_t want=off_t(C93_IDX_HEADER)+off_t(C93_IDX_ENTRY)*off_t(p.entries);
    alignas(16) uint8_t h[C93_IDX_HEADER];
    c93_idx_header ih;
    if(lseek(fd,0,SEEK_END)!=want||lseek(fd,0,SEEK_SET)!=0){close(fd);c93.err=201;continue;}
    if(!c93_read_blocks(fd,h,C93_IDX_HEADER)||!matches(h,int(C93_IDX_HEADER),p.idx_header_sha)){close(fd);c93.err=202;continue;}
    if(c93_idx_parse_header(h,&ih)||ih.entries!=p.entries||(uint64_t)ih.pack_bytes!=p.pack_bytes||ih.pack_slots!=p.pack_slots){close(fd);c93.err=203;continue;}
    const size_t body=(size_t)C93_IDX_ENTRY*p.entries;
    c93_entry*list=(c93_entry*)heap_caps_aligned_alloc(16,body,caps);
    if(!list){close(fd);c93.err=204;return -1;}
    if(!c93_read_blocks(fd,list,body)){free(list);close(fd);c93.err=205;continue;}
    char hex[65];hexstr(ih.body_sha,hex);
    if(!matches((const uint8_t*)list,int(body),hex)){free(list);close(fd);c93.err=206;continue;}
    const uint8_t*raw=(const uint8_t*)list;
    int bad=0;
    for(uint32_t i=0;i<p.entries&&!bad;i++){
      c93_entry e;
      c93_idx_parse_entry(raw+(size_t)i*C93_IDX_ENTRY,&e);
      if(c93_entry_check(&e,p.pack_bytes))bad=1;
      if(i&&e.slot<=list[i-1].slot)bad=1;
    }
    if(bad){free(list);close(fd);c93.err=207;continue;}
    c93.idx_us=clock83()-t0;
    const int64_t t1=clock83();
    int pfd=open(p.pack_path,O_RDONLY);
    if(pfd<0){free(list);close(fd);c93.err=208;continue;}
    alignas(16) uint8_t ph[C93_IDX_HEADER];
    if(lseek(pfd,0,SEEK_END)!=off_t(p.pack_bytes)||lseek(pfd,0,SEEK_SET)!=0){close(pfd);free(list);close(fd);c93.err=209;continue;}
    if(!c93_read_blocks(pfd,ph,C93_IDX_HEADER)||!matches(ph,int(C93_IDX_HEADER),p.pack_header_sha)||
       c93_pack_header_check(ph,p.pack_bytes,p.pack_slots)){close(pfd);free(list);close(fd);c93.err=210;continue;}
    c93.pack_us=clock83()-t1;
    c93.list=list;c93.entries=p.entries;c93.pack_bytes=p.pack_bytes;
    c93.fd_idx=fd;c93.fd_pack=pfd;c93.profile=k+1;c93.state=1;c93.err=0;
    return 0;
  }
  c93.state=0;   /* card present or not: no verified answer pack -> not deployed */
  return -1;
}
static int c93_read_slot(uint32_t slot,C93Clip&c){
  if(c93.state!=1)return -1;
  const int i=c93_find_slot(c93.list,c93.entries,slot);
  if(i<0)return -2;                       /* subset pack: refuse, never substitute */
  const c93_entry&e=c93.list[i];
  if(c93_entry_check(&e,c93.pack_bytes))return -3;
  const size_t bytes=(size_t)e.samples*2;
  int16_t*buf=(int16_t*)heap_caps_aligned_alloc(16,bytes,caps);
  if(!buf)return -4;
  c.slot=int(slot);c.samples=int(e.samples);
  const int64_t t=clock83();
  if(lseek(c93.fd_pack,off_t(e.offset),SEEK_SET)!=off_t(e.offset)){free(buf);return -5;}
  c.seek_us=clock83()-t;
  if(!c93_read_blocks(c93.fd_pack,buf,bytes)){free(buf);return -6;}
  c.read_us=clock83()-t;c.first_block_us=c93_first_block_us;
  char hex[65];hexstr(e.sha,hex);
  if(!matches((const uint8_t*)buf,int(bytes),hex)){free(buf);return -7;}
  c.verify_us=clock83()-t;
  c.buf=buf;return 0;
}
static void c93_card_line(int token){
  printf("A93 CARD %d %d %d %u %llu %lld %lld %lld %d %d\n",token,c93.state,c93.profile,(unsigned)c93.entries,
    (unsigned long long)c93.pack_bytes,(long long)c93.idx_us,(long long)c93.pack_us,
    (long long)firstBlockUs87(),c93.err,c93.last_top);
}
static void c93_cmd_card(void){
  c93_mount();
  c93_card_line(0);
}
/* Temporary timing mode only. Plays the acoustic first place of the last finished round
   from the verified pack; refuses when the pack is not deployed or the slot is absent. */
static void c93_cmd_play(int token){
  const int top=c93.last_top;
  int rc=0,frames=0,chunks=0,late=0,first_frame=-1,peak=0,codec_rc=0;
  int64_t first_us=0,total_us=0,max_chunk=0,seek_us=0,read_us=0,verify_us=0,first_block_us=0;
  C93Clip clip;
  if(c93.state!=1)rc=-1;
  else if(top<1)rc=-2;
  else{
    rc=c93_read_slot((uint32_t)top,clip);
    if(rc==0){
      frames=clip.samples;seek_us=clip.seek_us;read_us=clip.read_us;verify_us=clip.verify_us;first_block_us=clip.first_block_us;
      int r16=0,r14=0;
      codec_rc=audio034::codec_init(&r16,&r14);
      if(codec_rc==0)codec_rc=audio034::rx_off();
      if(codec_rc==0){
        audio034::pa_set(0);vTaskDelay(pdMS_TO_TICKS(20));
        audio034::pa_set(1);vTaskDelay(pdMS_TO_TICKS(50));
        const int64_t t0=clock83();
        int pos=0;
        while(pos<frames){
          if(abort041()){rc=-8;break;}
          int n=frames-pos;if(n>240)n=240;
          for(int i=0;i<n;i++){
            const int v=clip.buf[pos+i];const int a=v<0?-v:v;
            if(a>peak)peak=a;
            if(first_frame<0&&a>=128){first_frame=pos+i;first_us=clock83()-t0;}
          }
          const int64_t tw=clock83();
          const int w=audio034::send86(clip.buf+pos,n);
          const int64_t dur=clock83()-tw;
          if(dur>max_chunk)max_chunk=dur;
          if(w!=0){rc=-9;break;}
          pos+=n;++chunks;
          if(clock83()>t0+(int64_t)pos*1000000/24000+2000)++late;   /* write side fell behind real time */
          if((chunks&31)==0)vTaskDelay(1);
        }
        for(int i=0;i<5&&rc==0;i++)if(audio034::send86(nullptr,240)!=0)rc=-9;
        total_us=clock83()-t0;
        audio034::pa_set(0);
      }else rc=-10;
      free(clip.buf);
    }
  }
  printf("A93 PLAY %d %d %d %d %d %d %d %lld %lld %lld %d %d %lld %lld %lld %lld\n",
    token,top,rc,frames,chunks,late,first_frame,(long long)first_us,(long long)total_us,(long long)max_chunk,
    peak,codec_rc,(long long)seek_us,(long long)read_us,(long long)verify_us,(long long)first_block_us);
}
static void c93_emit(int token){
  if(lastTime.trace.top91[0]>0)c93.last_top=lastTime.trace.top91[0];
  printf("A93 MEM %d %u %u %u %u %u %u %u %u %u\n",token,
    unsigned(heap_caps_get_largest_free_block(hot)),unsigned(heap_caps_get_largest_free_block(caps)),
    unsigned(heap_caps_get_minimum_free_size(hot)),unsigned(heap_caps_get_minimum_free_size(caps)),
    unsigned(uxTaskGetStackHighWaterMark(nullptr)),unsigned(uxTaskGetStackHighWaterMark(recorder)),
    unsigned(c93.list?(size_t)C93_IDX_ENTRY*c93.entries:0u),unsigned(c93.state),unsigned(c93.profile));
  c93_card_line(token);
}
