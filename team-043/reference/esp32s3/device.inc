#include "dialog.h"
#include "audio_io034.h"
#include "diag.h"
static uint8_t *cache;
static Trace042 *trace;
static bool cached[61]={};
static int count042=0,requested=-1,received=0;
static int64_t yes042=0;
static bool initialized=false;
static Dialog turn;
static Interrupt event041;
bool abort041(){
    for(int k=0;k<64;k++){
        int c=uart0_get_byte(0);if(c<0)break;
        event041.byte(c);
    }
    return event041.aborted();
}
static void reset042(){
    turn.cancel();requested=-1;received=0;event041={};
    memset(g_pcm16,0,192000);memset(g_st24,0,960*2);
    if(initialized)audio034::pa_set(0);
}
static void cancel042(){
    reset042();printf("CANCELLED token=%d\n",turn.token);
}
static void dump042(){
    const char* alphabet="0123456789abcdef";
    char line[401];
    for(int t=0;t<count042;t++){
        auto& z=trace[t];
        auto p=(const unsigned char*)z.frame;
        printf("TRACE token=%d bytes=%u fnv=%016llX\n",z.token,(unsigned)sizeof(z.frame),
            (unsigned long long)fnv_bytes(fnv_init(),p,sizeof(z.frame)));
        for(int i=0;i<5;i++){
            auto& l=z.flush[i][0];auto& r=z.flush[i][1];
            printf("FLUSH %d %u %u %u %u %u %u\n",i,l.rms,l.peak,l.clips,r.rms,r.peak,r.clips);
        }
        for(int off=0;off<7200;off+=200){
            for(int i=0;i<200;i++){line[2*i]=alphabet[p[off+i]>>4];line[2*i+1]=alphabet[p[off+i]&15];}
            line[400]=0;printf("F %d %s\n",off,line);vTaskDelay(1);
        }
    }
    printf("TRACE_END n=%d\n",count042);fflush(stdout);
}
static int play042(){
    int id=requested;
    if(id<0||id>=61||received!=bytes042(id))return -1;
    expand_audio(cache+offsets[id],lengths[id],g_pcm);
    if(fnv_bytes(fnv_init(),g_pcm,2*lengths[id])!=hashes[id])return -1;
    cached[id]=true;
    if(abort041())return 1;
    if(turn.expire(now_us())){reset042();printf("EXPIRED token=%d\n",turn.token);return 0;}
    printf("PLAY_BEGIN token=%d id=%d\n",turn.token,id);fflush(stdout);
    audio034::PcmPlayStats ps{};
    int rc=audio034::play_pcm24_mono(g_pcm,lengths[id],&ps);audio034::pa_set(0);
    if(abort041())return 1;
    if(rc||ps.frames_written!=lengths[id]||ps.peak<=128)return -1;
    printf("PLAYED token=%d id=%d frames=%d first_block_us=%lld yes_us=%lld end_us=%lld\n",turn.token,id,ps.frames_written,(long long)ps.first_nonzero_us,(long long)yes042,(long long)now_us());
    reset042();return 0;
}
static int capture042(){
    auto &z=trace[count042];z.token=turn.token;
    int64_t prep=now_us();
    printf("PREP token=%d\n",turn.token);fflush(stdout);
    for(int i=0;i<140;i++){if(abort041())return 1;vTaskDelay(pdMS_TO_TICKS(10));}
    int64_t cue=now_us();
    if(audio034::cue_beep(150)!=0)return event041.aborted()?1:-1;
    int64_t flush=now_us();
    for(int i=0;i<10;i++){
        if(abort041())return 1;
        if(audio034::read_stereo(g_st24+480*(i%2),240,200)!=240)return -1;
        if(i%2)stereo042(z.flush[i/2][0],z.flush[i/2][1],g_st24);
    }
    printf("LISTEN token=%d\n",turn.token);fflush(stdout);
    int64_t start=now_us(),stop=0,maxgap=0,previous=start;
    ac3::ResamplerState rs;ac3::resampler_init(&rs,ac3::kChannelLeft,1.f);
    int n=0;
    for(int j=0;j<600;j++){
        if(abort041())return 1;
        int16_t* chunk=g_st24+480*(j%2);
        if(audio034::read_stereo(chunk,240,200)!=240)return -1;
        stop=now_us();if(stop-previous>maxgap)maxgap=stop-previous;previous=stop;
        if(j%2)stereo042(z.frame[j/2].left,z.frame[j/2].right,g_st24);
        int k=ac3::resampler_push(&rs,chunk,240,g_pcm16+n,220);
        if(k<0||n+k>96000)return -1;
        n+=k;
    }
    n+=ac3::resampler_finish(&rs,g_pcm16+n,100);
    if(n!=96000)return -1;
    printf("PROCESS token=%d\n",turn.token);fflush(stdout);
    if(abort041())return 1;
    infer036_t inf{};
    if(run_infer036(g_pcm16,n,&inf))return -1;
    int64_t ready=now_us();
    auto st=cap034::stats_mono16(g_pcm16,n);
    float thr=(float)(inf.tr.floor_x1000/1000.0);
    float relative=(float)inf.tr.peak*0.08f;if(relative>thr)thr=relative;
    finish042(z,g_pcm16,thr);
    int64_t diag=now_us();
    memset(g_pcm16,0,192000);memset(g_st24,0,960*2);
    count042++;
    if(abort041())return 1;
    turn.result(inf.dec.refined_g1,inf.dec.route43==int(Action43::Offer),st.rms,st.clipped,diag);
    printf("GATE43 token=%d original=%d action=%d pending=%d\n",turn.token,inf.dec.base,inf.dec.route43,turn.pending);
    print_result_line("REC RESULT",turn.token,&inf,ready-stop);
    printf("TIMING token=%d prep=%lld cue=%lld flush=%lld start=%lld stop=%lld ready=%lld diag=%lld maxgap=%lld threshold=%.9g rms=%.3f peak=%d clipped=%d channel=left\n",
       turn.token,(long long)prep,(long long)cue,(long long)flush,(long long)start,(long long)stop,(long long)ready,(long long)diag,(long long)maxgap,thr,st.rms,st.peak,st.clipped);
    printf("OFFER token=%d q=%d\n",turn.token,turn.pending);
    return 0;
}
#include "warm.inc"
static int run_dialog(){
    cache=(uint8_t*)heap_caps_malloc(SIZE,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
    trace=(Trace042*)heap_caps_malloc(4*sizeof(Trace042),MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
    if(!cache||!trace)return -1;
    char line[96];uart0_rx_reset();
    printf("WAIT043 used=0 cold=1\n");
    for(;;){
        fflush(stdout);
        int n=uart0_read_line(line,sizeof(line),1000);
        if(!strcmp(line,"!")){cancel042();continue;}
        if(turn.expire(now_us())){reset042();printf("EXPIRED token=%d\n",turn.token);}
        if(n<0){printf("WAIT043 used=%d cold=%d\n",turn.token,!cached[0]);continue;}
        if(!strcmp(line,"WARM43")&&turn.token==0&&!cached[0]){
            if(warm43()!=0)return -1;
            continue;
        }
        if(!strcmp(line,"REPORT")){reset042();dump042();return 0;}
        if(!strcmp(line,"CAP")&&cached[0]&&turn.token<4&&turn.pending<0&&requested<0){
            reset042();turn.begin();
            if(!initialized){
                int a=-1,b=-1;if(audio034::codec_init(&a,&b))return -1;
                initialized=true;printf("CODEC reg16=%d reg14=%d\n",a,b);
            }
            int rc=capture042();if(rc<0){reset042();return -1;}if(rc>0)cancel042();
            continue;
        }
        if(!strncmp(line,"YES ",4)&&requested<0){
            yes042=now_us();
            requested=turn.command(line,yes042);received=0;
            if(requested>=0){
                if(cached[requested])received=bytes042(requested);
                printf("NEED token=%d id=%d pos=%d bytes=%d\n",turn.token,requested,received,bytes042(requested));
            }
        }else if(!strncmp(line,"BLOCK ",6)&&requested>=0){
            int seq=0,pos=0,qty=0;
            if(sscanf(line+6,"%d %d %d",&seq,&pos,&qty)!=3||seq!=turn.token||pos!=received||qty<1||qty>1024||qty>bytes042(requested)-pos){reset042();return -1;}
            printf("RECV token=%d pos=%d\n",seq,pos);fflush(stdout);
            if(uart0_read_bytes(cache+offsets[requested]+pos,qty,3000)!=qty){reset042();return -1;}
            received+=qty;
            printf("ACK token=%d pos=%d\n",seq,received);
        }else {reset042();printf("REJECT\n");continue;}
        if(requested<0){reset042();printf("REJECT\n");continue;}
        if(received==bytes042(requested)){
            int rc=play042();if(rc<0){reset042();return -1;}if(rc>0)cancel042();
        }
    }
}

