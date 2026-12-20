// Standalone host tests. No board access, speech, network or trained weights.
#ifdef NDEBUG
#error Tests require assertions
#endif
#include <cassert>
#include <iostream>
#include "contest.h"
#include "scores.h"
#include "decision.h"
#include "pause_candidate.h"
#include "control.h"

int main() {
    static_assert(sizeof(answer)==1000 && sizeof(parent74)==1000);
    bool seen[67]={}; int follows=0;
    for(int i=0;i<1000;i++){
        reset74();
        if(parent74[i]!=255){
            ++follows;
            int fallback=choice74(i,i,1);
            assert(fallback==61||fallback==66);
            seen[fallback]=true;
            context74=parent74[i];until74=100;
        }
        int id=choice74(i,i,3);
        assert(id==answer[i]||id==64||id==65);
        if(parent74[i]!=255)assert(choice74(i,i,100)>=61);
        assert(answer[i]<61);seen[answer[i]]=true;seen[id]=true;
        reset74();context74=parent74[i];until74=100;int f=choice74(i,-1,10);
        assert(f==61||f==62);seen[f]=true;
        miss74=1;f=choice74(i,-1,11);assert(f==62||f==63);seen[f]=true;
    }
    assert(follows==120);
    for(bool item:seen)assert(item);
    reset74();assert(choice74(-1,-1,0)==-1&&choice74(1000,0,0)==-1);
    PauseCandidate gate;
    for(int i=0;i<10;i++)assert(!gate.push(.08f));
    for(int i=0;i<25;i++)assert(!gate.push(0));
    for(int i=0;i<5;i++)assert(!gate.push(.06f));
    for(int i=0;i<54;i++)assert(!gate.push(0));
    assert(gate.push(0));
    Dialog d; d.begin();d.result(0,true,20,0,0);assert(d.command("YES 1",1)==0);
    d.begin();d.result(0,true,20,0,0);assert(d.command("YES 1",1)==-1);
    float coeff[6]={0};double v[6]={};
    assert(!policy74::extra(v,9,10,coeff,coeff));
    std::cout<<"PASS: 1000 IDs, 120 follow-ups, 61 groups, 6 prompts, pause and stale tokens\n";
}
