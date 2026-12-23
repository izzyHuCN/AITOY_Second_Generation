// Inputs are a monotonic committed prefix or a final crop, always [start,end).
// pull88 runs on the inference owner. A later crop change invalidates reuse.
#ifdef ESP_PLATFORM
extern int accept89(int a,int b);
extern int pull88(int *a,int *b);
extern int64_t spanTime88(void);
#else
static int hoststep88=320;
static int events91[302][3],count91,index91;
__declspec(dllexport) int sequence91(const int*events,int n){
    if(n<0||n>302)return -1;
    index91=0;count91=n;
    if(n)memcpy(events91,events,sizeof(*events91)*n);
    return 0;
}
static int split89,off89,fail89,issued89;
__declspec(dllexport) void probe89(int b,int a,int fail){split89=b;off89=a;fail89=fail;issued89=0;}
static int accept89(int a,int b){(void)a;(void)b;return fail89?-1:off89==0&&split89==issued89;}

__declspec(dllexport) void step88(int n){hoststep88=n;}
#endif
// Elapsed feed + finish wall time (including worker joins), never input waiting.
// A discarded attempt is a provisional prefix (1) or a rejected tail (2).
static void discard91(int kind,int a,int b,int frames,int64_t cost,int64_t reset){
    if(trace84.drops91>=8)return;
    int k=trace84.drops91++;
    trace84.discarded[k].kind=kind;
    trace84.discarded[k].a=a;
    trace84.discarded[k].b=b;
    trace84.discarded[k].frames=frames;
    trace84.discarded[k].work_us=cost;
    trace84.discarded[k].reset_us=reset;
}
static int stream88(const tasr_nemo_t*m,tasr_decoder_t*d,const int16_t*pcm,int n,result83*out,float*logits){
    const int chunk=16;
    tasr_nemo_stream_t*s=tasr_nemo_stream_new(m,chunk,64,d);
    if(!s)return -6;
    tasr_nemo_stream_set_sink(s,logits,76);
    stage84(1);
    int from=-1,pos=0,done=0,decoded=0;
    int64_t wait_us=0,work91=0;
    int retried=0;
    for(;;){
    while(!done){
        check83();
        int a=0,b=n;
        int64_t ready93=clock83(),pull93=0;
#ifdef ESP_PLATFORM
        int64_t t=clock83();
        done=pull88(&a,&b);
        pull93=clock83()-t;
        wait_us+=pull93;
        if(done<0)return -9;
        ready93=spanTime88();
#else
        if(count91){
            if(index91>=count91)return -15;
            a=events91[index91][0];b=events91[index91][1];done=events91[index91++][2];
        }else if(split89&&!retried&&pos+320>=split89){a=off89;b=split89;issued89=n;done=2;}
        else if(hoststep88>0&&pos+hoststep88<n)b=pos+hoststep88;else done=1;
#endif
        if(a<0||a>=b||b>n)return -10;
        t93_add_wait(pull93);
        if(from!=a||pos>b){
            if(from>=0){
                int64_t before91=clock83();
                tasr_nemo_stream_reset(s);
                discard91(1,from,pos,decoded,work91,clock83()-before91);
                t93_invalidate(from!=a?1:2);
                work91=0;
                ++trace84.hot;
                decoded=0;
                trace84.staged=0; trace84.reused=0;
                trace84.stage_us[2]=trace84.stage_us[3]=0;
            }
            from=a;pos=a;
        }
        if(pos<b){
            int prev88=decoded;
            t93_span(a,b,done==2?1:(done?2:0),ready93,clock83());
            int64_t feed91=clock83();
            decoded=tasr_nemo_stream_feed(s,pcm+pos,b-pos);
            work91+=clock83()-feed91;
            if(decoded>prev88){
                if(!prev88)trace84.stage_us[2]=clock83();
                trace84.stage_us[3]=clock83();
            }
            pos=b;
            if(decoded<0||decoded>76)return -6;
            if(!done){
                trace84.staged=decoded;
                trace84.reused=pos-from;
            }
        }
    }
    stage84(2);
    trace84.ahead_us=wait_us;
    int64_t finish91=clock83();
    int nf=tasr_nemo_stream_finish(s,out->text,sizeof(out->text));
    work91+=clock83()-finish91;
    if(done==2){
       int64_t t=clock83();
       int match=accept89(from,pos);
       wait_us+=clock83()-t;
       t93_add_wait(clock83()-t);
       if(match<0)return -9;
       if(!match){
          if(++retried>2)return -11;
          int64_t reset91=clock83();
          tasr_nemo_stream_reset(s);
          WIPE(logits,76*1025*sizeof(float));
          WIPE(out,sizeof(*out));
          discard91(2,from,pos,nf,work91,clock83()-reset91);
          t93_invalidate(3);
          work91=0;
          decoded=done=pos=0;from=-1;
          trace84.staged=trace84.reused=0;
          trace84.stage_us[2]=trace84.stage_us[3]=0;
          ++trace84.hot;
          continue;
       }
    }
    trace84.ahead_us=wait_us;
    stage84(3);
    t93_avail(clock83());
    trace84.stage_us[1]=trace84.mark[3]-trace84.mark[1]-wait_us-trace84.stage_us[0];
    if(nf<1||nf>76||nf!=(pos-from)/1280+1)return -6;
    tasr_nemo_stream_free(s);
    return nf;
    }
}
