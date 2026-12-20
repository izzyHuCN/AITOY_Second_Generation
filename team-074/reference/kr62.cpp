// Single C++ translation unit for host and ESP-IDF. Inputs are normalized log-mel [40,N].
// No audio, filesystem, heap, or serial access. SHA-256 pinning belongs to the loader.
#include "kr61.h"
#include "diag64.h"
double reasons64[34]={};
bool trial73=false;
#include "conversation74.h"
bool chat74=false;
static policy74::Scratch ctx74;
#ifdef Q60_HOST
extern "C" __declspec(dllexport) void enable74(int v){chat74=(v==1);}
#endif
#ifdef Q60_HOST
extern "C" __declspec(dllexport) void enable73(int value){trial73=value==1;}
extern "C" __declspec(dllexport) const double* trace64(){return reasons64;}
#endif
#include <new>
#include <initializer_list>
#include <cmath>
#include <cstring>
#ifndef Q59_FAST
#error Must use -DQ59_FAST in all translation units
#endif
#include "frozen/tables.inc"
struct Clock61 {kr61clock now; kr61cancel stop;void *ctx;int64_t tick(){return now?now(ctx):0;}};
static bool krStop(void *v){auto& c=*static_cast<Clock61*>(v);return c.stop && c.stop(c.ctx);}
#include "frozen/shared8.c"
#include "frozen/coarse8.c"
#include "frozen/zq_core.cpp"
#include "frozen/labels_1000_u8.h"
#include "frozen/schedule_029.h"
#include "frozen/gate43.h"
#include "pair62.inc"
#include "../../../../058/port/gate58.cpp"
#include "../../../../059/control/guard59.cpp"
#include "../../../../061/gate/rescue61.h"
namespace kr {
struct Nom {
    int16_t xt[801*29],st[801*29];
    union {struct {int16_t x[801*29],stay[801*29];} co;int32_t q12[801*29];};
    int32_t work[9*802],coarse[1000],ids[32*64];
    uint8_t intents[32];uint32_t offsets[33];uint16_t repeats[32];float scores[32];
    ZqEngine engine;
};
struct Rank {
    q59::Work w;q59::Tree tree;q59::Result result;
    uint8_t y[2][32*64],g[32];
    rival59::Scratch rv;
};
struct Front {q60::Scratch w;int8_t seq[801*96];float scale[801];int8_t pack[64*208+140*512+15];};
union Phase {Nom nom;Rank rank;Front front;};
struct State {int32_t top[32];Phase phase;};
static_assert(sizeof(float)==4 && sizeof(int)==4);
static int nominate(const float* lp,int T,State& s,Clock61& clk,int& old){
    auto& n=*new(&s.phase.nom) Nom;
    for(int start=0;start<T;start+=32){
        if(krStop(&clk))return -3;
        int cnt=(T-start<32?T-start:32);
        coarse8_convert(lp+29*start,cnt,n.co.x+29*start,n.co.stay+29*start);
    }
    for(int j=0;j<29;j++)for(int i=0;i<T;i++){
        n.xt[j*T+i]=n.co.x[i*29+j];n.st[j*T+i]=n.co.stay[i*29+j];
    }
    int count=0;
    int rc=shared8_run(n.xt,n.st,T,sched029_bytes,SCHED029_COUNT,n.work,9,n.coarse,1000,4096,nullptr,&clk,&count);
    if(rc)return rc==-3?-3:-4;
    if(coarse8_select(n.coarse,lbl_offsets,lbl_repeats,1000,T,32,s.top)!=32)return -5;
    if(zq_convert(lp,T,29,n.q12))return -6;
    int pos=0,maxlen=0;
    for(int k=0;k<32;k++){
        int a=s.top[k];if(a<0||a>=1000)return -7;
        int length=lbl_offsets[a+1]-lbl_offsets[a];if(length>64||length<1)return -7;
        if(length>maxlen)maxlen=length;
        n.offsets[k]=pos;n.intents[k]=lbl_intents[a];n.repeats[k]=lbl_repeats[a];
        for(int j=0;j<length;j++)n.ids[pos++]=lbl_ids[lbl_offsets[a]+j];
    }
    n.offsets[32]=pos;ZdConfig cfg{};cfg.chunk=8;
    if(zq_init(&n.engine,n.ids,n.offsets,n.intents,n.repeats,32,29,maxlen,nullptr,0,&cfg))return -8;
    for(int i=0;i<32;i++){
        if(krStop(&clk))return -3;
        n.scores[i]=score_label(&n.engine,i,n.q12,T,29);
    }
    ZdResult r{};
    if(zq_rank(&n.engine,n.scores,&r)||r.count!=3)return -9;
    old=int(route43(r,s.top,n.scores,n.offsets,lp,T,true,false)==Action43::Offer);
    return 0;
}
static int decode(const float* a,const float* b,int T,int seed,State& s,Clock61& clk,KR61& out,bool second){
    int old=0;
    auto ti=clk.tick();int rc=nominate(a,T,s,clk,old);if(rc)return rc;
    auto tm=clk.tick();out.shortlist_us+=tm-ti;
    auto& r=*new(&s.phase.rank) Rank;
    memset(r.y,0,sizeof(r.y));
    for(int i=0;i<32;i++){
        int k=s.top[i];
        memcpy(r.y[0]+64*i,lbl_ids+lbl_offsets[k],lbl_offsets[k+1]-lbl_offsets[k]);
        memcpy(r.y[1]+64*i,phones61+offset61[k],offset61[k+1]-offset61[k]);r.g[i]=gid61[k];
    }
    const auto cuts=seed==144?cut144:cut145;
    const bool r73=second&&seed==144&&trial73;
    const port58::Gate gates[2]={{false,cuts[0]-(r73?0.10:0.)},{true,cuts[1]}};
    q59::Request q{{a,b},{r.y[0],r.y[1]},r.g,gates,T,801,1,old,second?q59::Screen:q59::Trie,krStop,&clk};
    rc=q59::run(q,r.w,&r.tree,r.result);
    if(rc)return rc==q59::Deadline?-3:-10-rc;
    auto tr=clk.tick();out.rank_us+=tr-tm;
    const int j=r.result.winner;if(j<0||j>=32||!r.w.done[j])return -20;
    int winner=s.top[j]+1;
    bool accept=r.result.gate.offer[0];
    if(chat74&&!second){
        bool propose=!accept&&policy74::extra(r.result.gate.value,r.result.gate.reason,T);
        if(mood74[winner-1] && word74[winner-1]){
            int neg=policy74::contest(word74[winner-1],literal74[winner-1],q.lp,T,ctx74,krStop,&clk);
            memset(&ctx74,0,sizeof(ctx74));
            if(neg<0)return -3;
            if(neg){out.winner=winner;out.group=r.g[j];out.reason=r.result.gate.reason;
                gate64(0,r.result.gate.value,r.result.gate.mode,r.result.gate.reason,old,false,cuts[0]);out.blocked=1;return 0;}
        }
        out.reserved=propose;
    }else if(chat74&&second&&out.reserved&&r.g[j]==out.group){
        const double* v=r.result.gate.value;
        const double* u=reasons64+5;
        bool same=winner==out.winner;
        bool ok=r.result.gate.reason>=5&&v[1]>.02&&v[2]>-.55&&v[3]>-3.85&&v[4]>-3.0&&v[5]<=.80;
        bool stable=(same||v[1]>.24) && u[1]+v[1]>.62 && u[1]>.16;
        bool relevant=(policy74::logit(b74,v)+policy74::logit(b74,u)>4.f && (v[5]+u[5])<1.48) ||
            (same && word74[winner-1] && T<=65 && u[1]>.4 && v[1]>.25);
        if(ok&&stable&&relevant)accept=true;
    }
    if(r73){
        // Only Rank compares the threshold. Keep and Stop are invariant.
        // Old R acceptance is a subset; both share the same rival and group checks.
        out.reserved=r.result.gate.mode==port58::Rank ?
          int(r.result.gate.value[0]>=cuts[0]):int(accept);
        if(out.reserved&&!accept)return -25;
    }
    gate64(second,r.result.gate.value,r.result.gate.mode,r.result.gate.reason,old,accept,cuts[0]);
    if(second){out.verifier=winner;out.secondary_offer=accept;}
    else{out.winner=winner;out.group=r.g[j];out.primary_offer=accept;out.reason=r.result.gate.reason;}
    int call=0;
    if(!second && !accept){
        if(rescue61_bytes()>int(sizeof(r.tree)))return -21;
        call=rescue61(&q,&r.w,&r.result,seed,winner,&r.tree,sizeof(r.tree));
        if(call<0)return call==-3?-3:-22;
        if(call>1)return -23;
        if(chat74&&out.reserved)call=1;
    }
    auto ts=clk.tick();out.rescue_us+=ts-tr;
    if(!call&&!accept)return 0;
    double pair[]={r.w.scores[0][j],r.w.scores[1][j]};
    int block=rival59::score(q.lp,T,rivals61,pair,r.rv,true,krStop,&clk);
    out.guard_us+=clk.tick()-ts;
    if(block<0)return block==-2?-3:-24;
    if(block){out.blocked=second?2:1;return 0;}
    if(second)out.offer=accept&&r.g[j]==out.group;
    else{out.call=call;out.offer=accept;}
    return 0;
}
static int execute(const uint8_t* base,int bytes,int seed,const float* x,int frames,void* scratch,Clock61& clk,KR61& out){
    auto& s=*new(scratch) State;
    auto& w=*new(&s.phase.front) Front;
    int t=(frames+1)/2;out.frames=t;
    auto* a=reinterpret_cast<float*>(static_cast<uint8_t*>(scratch)+sizeof(State));
    auto* b=a+29*t;auto* alt=b+41*t;
    fast62::reset();
    fast62::packed=reinterpret_cast<int8_t*>((uintptr_t(w.pack)+15)&~uintptr_t(15));
    auto start=clk.tick();
    int rc=pair60(base,bytes,x,frames,a,b,w.seq,w.scale,alt,fast62::st.mode?&fast62::hot:&w.w,krStop,&clk);
    out.acoustic_us=clk.tick()-start;
    if(rc)return rc==q60::Timeout?-3:-30-rc;
#ifndef Q60_HOST
    fast62::st.crc=esp_rom_crc32_le(0,reinterpret_cast<const uint8_t*>(a),560*t);
#endif
    rc=decode(a,b,t,seed,s,clk,out,false);if(rc)return rc;
    if(out.call){
        auto begin=clk.tick();
        rc=decode(alt,alt+29*t,t,seed,s,clk,out,true);
        out.second_us=clk.tick()-begin;
        if(rc)return rc;
    }
    if(krStop(&clk))return -3;
    out.total_us=clk.tick()-start;
    return 0;
}
}
#ifdef _WIN32
#define KREX extern "C" __declspec(dllexport)
#else
#define KREX extern "C"
#endif
KREX int kr61_bytes(int frames){
    return frames<1||frames>1601?0:int(sizeof(kr::State))+560*((frames+1)/2);
}
KREX int kr61_validate(const uint8_t* p,int bytes,int seed){
    if(!p||bytes!=682848||(seed!=144&&seed!=145))return -1;
    q60::Weights net;
    if(q60::bind(p,646448,net))return -2;
    for(auto l:{q60::Affine{646448,661412,29,512},q60::Affine{661528,682684,41,512}}){
        for(int i=0;i<l.out;i++){
            float sc=q60::val(p+l.weights+4*i),b=q60::val(p+l.bias+4*i);
            if(!isfinite(sc)||sc<=0||sc>128||!isfinite(b)||fabsf(b)>1.e4f)return -2;
        }
    }
    return 0;
}
KREX int kr61_run(const uint8_t* p,int bytes,int seed,const float* x,int frames,int valid,void* scratch,int size,
             kr61clock fn,kr61cancel stop,void* ctx,KR61* out){
    for(auto& v:reasons64)v=0;
    if(!out)return -1;
    *out={};out->status=-1;
    if(!x||!scratch||uintptr_t(scratch)%8||!kr61_bytes(frames)||size<kr61_bytes(frames)||valid!=1)return -1;
    if(kr61_validate(p,bytes,seed)){out->status=-2;return -2;}
    Clock61 clk{fn,stop,ctx};KR61 local{};
    int rc=kr::execute(p,bytes,seed,x,frames,scratch,clk,local);
    if(!rc)*out=local;
    out->status=rc;
    return rc;
}
