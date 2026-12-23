#pragma once
#include <cmath>
#include <cstdint>
// Offline candidate for 044. Feed exact normalized linear RMS every complete 320 samples.
// Caller enforces the capture limit and all cancel/stop events. True only marks an endpoint.
struct PauseCandidate {
    uint16_t recent=0;
    unsigned elapsed=0,last=0;
    bool speech=false,peak=false,invalid=false;
    bool push(float rms){
        if(!std::isfinite(rms)||rms<0||rms>1) invalid=true;
        if(invalid) return false;
        ++elapsed;
        recent=((recent<<1)|unsigned(rms>0.020f))&1023u;
        if(!speech && __builtin_popcount(recent)>=4)speech=true;
        peak|=rms>=0.040f;
        if(speech && rms>=0.006f)last=elapsed;
        return speech && last && (elapsed-last)>=55;
    }
};
