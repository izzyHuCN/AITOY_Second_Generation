/* Optional phoneme-metadata entry point. The existing text path, model
 * arithmetic, gain, fixed sink and cooperative cancellation remain identical.
 * Phonemes are prepared by the pinned upstream frontend at content-build time;
 * the device still performs every nano acoustic/vocoder inference at playback.
 */
#include "bounded_sink.c"
API int host_tts_ids_into(const int32_t *ids,int count,int16_t *dst,int capacity,
                         volatile LONG *cancel,double *stats){
    memset(stats,0,8*sizeof(double));
    if(!ids||!dst||capacity<=0||capacity>131072)return -100;
    if(count<3||count>207||ids[0]!=1||ids[count-1]!=2)return -106;
    for(int i=1;i<count-1;i++)if(ids[i]<3||ids[i]>61)return -106;
    if(cancelled(cancel))return -103;
    void *arena=sram_pool_acquire(2,NULL);if(!arena)return -102;
    snt_nano_config cfg;memset(&cfg,0,sizeof(cfg));
    cfg.front_blob=SANOTTS_FRONT_BLOB;cfg.dec_blob=SANOTTS_DEC_BLOB;
    cfg.arena=arena;cfg.arena_size=84464;cfg.noise_seed=2236265385529901705ULL;
    sink_t sink={dst,capacity,0,0,0,0,0,cancel};snt_nano_stats ns;memset(&ns,0,sizeof(ns));
    int64_t t1=esp_timer_get_time();int rc=snt_nano_synthesize(&cfg,ids,count,bounded_pcm,&sink,&ns);
    sram_pool_release(2);stats[0]=sink.n;stats[2]=(esp_timer_get_time()-t1)/1000.0;
    stats[3]=sink.peak;stats[4]=sink.clipped;stats[5]=ns.arena_peak;
    stats[6]=sink.callbacks;stats[7]=count;
    if(cancelled(cancel))return -103;if(sink.overflow)return -104;return rc;
}
