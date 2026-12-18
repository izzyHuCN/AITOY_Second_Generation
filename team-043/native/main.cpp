// Offline CPU reference. Input is little-endian mono PCM16, no capture or playback.
#include "acoustic_chain.h"
#include "capture034.h"
#include "p7trim036.h"
#include "x1_model.h"
#include <cstdio>
#include <cstring>
#include <cmath>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
int replay43(const float*,int,int32_t*);
int main(int argc,char** argv){
    if(argc!=2 || (std::strcmp(argv[1],"test") && std::strcmp(argv[1],"pcm")))return 1;
    bool demo=!std::strcmp(argv[1],"test");
    alignas(16) static unsigned char blob[x1::kWeightBytes];
    FILE *fp=std::fopen("F80000.bin","rb");
    if(!fp || std::fread(blob,1,sizeof(blob),fp)!=sizeof(blob)||std::fgetc(fp)!=EOF)return 2;
    std::fclose(fp);
    ac::acoustic_init();
    x1::Weights w{};
    if(!x1::bind_weights(blob,sizeof(blob),&w))return 3;
    static int16_t pcm[160001], stereo[144000];
    int n;
    if(demo){
        cap034::make_synth_24k_stereo(stereo,72000,0x034C0DEu);
        n=cap034::resample_left(stereo,72000,pcm,160000);
    }else{
#ifdef _WIN32
        _setmode(_fileno(stdin),_O_BINARY);
#endif
        n=int(std::fread(pcm,2,160001,stdin));
    }
    if(n<1600||n>160000)return 4;
    const auto st=cap034::stats_mono16(pcm,n);
    if(st.rms<=10||st.clipped){std::puts("audio_guard");return 0;}
    P7Trim036 p{};
    if(p7trim036::choose_trim(pcm,n,&p)||!p.ok||p.b<=p.a)return 5;
    static float feat[1700*40],a[801*64],b[801*96],c[801*64],d[801*64],lp[801*29];
    int t=ac::logmel_16k(pcm+p.a,p.b-p.a,0,feat,1700);
    if(t<1||t>1601)return 6;
    x1::Buffers work{a,b,c,d,nullptr,lp};
    int count=x1::forward(feat,t,t,&w,&work);
    if(count<1||count>801)return 7;
    int32_t out[37]={};
    int rc=replay43(lp,count,out);
    if(rc){std::fprintf(stderr,"decoder rc %d\n",rc);return 8;}
    std::printf("%d %d %d %d %d %d %d %d %d\n",out[0],out[35],out[36],out[1],out[2],p.a,p.b,t,count);
}
