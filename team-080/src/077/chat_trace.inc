// Half duplex. The serial client can grant or revoke one turn, never submit a
// question number or answer. The board alone selects and plays the response.
#include "prompts74.h"
#include "conversation74.h"
static int context74=-1,miss74=0,reply74=-1;
static int64_t until74=0;
static void reset74(){context74=-1;until74=0;miss74=0;reply74=-1;}
static int choice74(int q,int offered,int64_t now){
  if(now>=until74)context74=-1;
  if(q<0||q>=1000)return -1;
  const int a=answer[q],p=parent74[q];
  // A follow-up with no matching prior turn does not establish a topic.
  if(p!=255&&p!=context74)return miss74%2?63:61;
  if(offered==q){
    if(q==918||q==919)return 65;  // two questions about having to buy a new costume
    if(a==16)return 64;           // worry, without assuming the child is waiting
    return a;
  }
  return mood74[q]?62:(miss74%2?63:61);
}
static bool talk74(int q,bool speech,bool quality,int64_t last){
  const int proposal=turn.pending;
  turn.cancel();
  if(!speech){
    puts("A74 QUIET");fflush(stdout);return true;
  }
  int id=quality?choice74(q,proposal,clock63()):61;
  if(id<0||id>66||!codec||!warmed||abort041())return false;
  int direct=(id<61||id==64||id==65);
  int n=0;
  if(id<61){
    if(!unpack63(bank,pcm,id))return false;
    n=lengths[id];
  }else{
    int k=id-61;
    n=prompt_size[k];
    int start=prompt_off[k];
    if(n<=0||n>256000||start<0||start+(n+1)/2>int(sizeof(prompt74)))return false;
    expand_audio(prompt74+start,n,pcm);
  }
  if(abort041())return false;
  printf("A74 SAY %d %d %d %d\n",turn.token,q+1,id,direct);fflush(stdout);
  audio034::PcmPlayStats ps{};
  int rc=audio034::play_pcm24_mono(pcm,n,&ps);audio034::pa_set(0);
  if(rc||ps.frames_written!=n||ps.first_nonzero_frame<0||abort041())return false;
  if(direct){
    context74=parent74[q]==255?answer[q]:parent74[q];until74=clock63()+30000000;
    miss74=0;
  }else if(++miss74>=2){context74=-1;}
  reply74=id;
  // Optional aggregate evidence; guard against stale traces on the mock injection path.
  // Emit after playback, before the matching DONE. No PCM or per-frame features.
  if(chat74){
    auto d=[](int j)->int{
      const double v=reasons64[j];
      if(!std::isfinite(v)||v>20000||v< -20000)return INT32_MIN;
      return int(v*100000.);
    };
    printf("D77 %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d\n",
      turn.token,q+1,d(1),d(5),d(4),d(6),d(7),d(8),d(9),d(10),d(22),
      d(23),d(24),d(12),d(16),d(15),d(33));
  }
  printf("A74 DONE %d %d %d %d %lld %lld\n",turn.token,q+1,id,direct,
    (long long)(ps.first_nonzero_us-last),(long long)(clock63()-last));
  fflush(stdout);return true;
}
