#pragma once
#include <cstdint>
// Planner only. No serial, audio, endpoint, result adoption or authorization code.
// Caller supplies the original should_launch() energy condition *without* its spent flag.
// Every post must have a fresh work generation and still pass 066.1 final verification.
namespace rearm67 {
enum class Event : uint8_t { wait, post, invalidate, fallback };
struct Plan {
    uint32_t last_tick=0, posted_at=0;
    uint64_t generation=0;
    int posts=0;
    bool failed=false,active=false;
    bool live(uint64_t id) const {return active && !failed && id && id==generation;}
    Event tick(uint32_t now,bool eligible,bool resumed,bool healthy,bool idle_and_scrubbed,uint64_t fresh){
        if(failed||!healthy||!now||now!=last_tick+1){
            failed=true; active=false;
            return Event::fallback; // caller cancels and drains before any further work
        }
        last_tick=now;
        if(resumed){
            if(active){active=false;return Event::invalidate;}
            return Event::wait;
        }
        if(!eligible||active||!idle_and_scrubbed||posts==2||(posts&&now-posted_at<12))return Event::wait;
        if(!fresh||fresh<=generation){failed=true;return Event::fallback;}
        generation=fresh;posted_at=now;++posts;active=true;
        return Event::post;
    }
};
}
