#pragma once
// Numeric-only counters local to one listen63 call. Neither this observer
// nor its output is consumed by the recognizer or the scheduling policy.
namespace shadow71 {
struct Runs {
    int active=0,strong=0,shorts=0,mids=0,longs=0,width=0,longest=0,first=0;
    void tick(int at,float rms){
        if(rms>=.006f){
            ++active;if(rms>.020f)++strong;
            if(!first)first=at;
            ++width;if(width>longest)longest=width;
        }else if(width){
            if(width<=2)++shorts;
            else if(width<=5)++mids;
            else ++longs;
            width=0;
        }
    }
};
struct Stats {
    Runs after[2]{};
    int ticks=0,delayed=0,delayed_lost=0;
    void before(int posts,int at,float rms){
        ticks=at;
        if(posts==1||posts==2)after[posts-1].tick(at,rms);
        if(delayed && rms>=.006f)delayed_lost=1;
    }
    void after_tick(int posts,int quiet,bool eligible){
        // At or after the actual retry. In this hypothetical schedule
        // the worker was already free when the real retry was posted.
        if(!delayed && posts==2 && eligible && quiet>=12)delayed=ticks;
    }
};
struct Time {
    int64_t age=0,front_done=0,probe=0,end=0;
    int risk=0,suggest=0;
    void start(int posts,int resumed,int first,int final,bool endpoint,int64_t lead){
        age=lead;
        risk=endpoint && posts==2 && resumed==1 && first>0 && first<=final &&
             final<=600 && final-first>=110;
    }
    void inspect(int64_t elapsed,int frames,bool valid){
        // Called in the busy loop after synchronized handoff and complete
        // front-end. A negative recommendation never extends the budget.
        if(!valid || probe || front_done<=0 || elapsed<front_done || elapsed<300000 ||
           elapsed>=600000 || age<0 || age>6000000 || frames<1 || frames>601)return;
        probe=elapsed;
        suggest=risk && (int64_t(frames)*6735-(age+elapsed)>=600000-elapsed+20000);
    }
};
static_assert(sizeof(Stats)+sizeof(Time)<=128);
}
