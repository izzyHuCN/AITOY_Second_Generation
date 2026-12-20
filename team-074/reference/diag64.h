#pragma once
// Single inference task. Summary scores only, never PCM, logits, or free transcripts.
extern double reasons64[34];
// Set only by the foreground while worker idle. Published by launch()
// and reset only after all work has drained. No change in other modes.
extern bool trial73;
extern bool chat74;
inline void gate64(int j,const double* v,int mode,int why,int old,int ok,double cut){
    int b=j?11:0;
    reasons64[b]=mode;reasons64[b+1]=why;reasons64[b+2]=old;reasons64[b+3]=ok;
    reasons64[b+4]=cut;
    for(int i=0;i<6;i++)reasons64[b+5+i]=v[i];
}
