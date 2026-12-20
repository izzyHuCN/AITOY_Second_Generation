#pragma once
// Post-hoc, for host comparison only. Use only frames up to the fixed legacy endpoint.
// Tail summaries over the rest of the 6-second diagnostic must not influence routing.
struct Route79 {int arm;int floor;int loud;int diffuse;};
static Route79 choose79(Mic79 const& m){
    auto& g=workspace->stream.gate;
    auto& w=workspace->fx;
    int stop=m.end/320;
    w.order(g.db,stop);
    float floor=w.sorted[stop/8];
    int n=(m.b-m.a)/320;
    w.order(g.db+m.a/320,n);
    float loud=w.sorted[(n-1)*93/100];
    int arm=0;
    if(m.raw&&!m.rawClips){
        if(floor>=200 && g.diffuse>=7)arm=3;
        else if(floor<100 && loud<800 && m.gain>=4.f)arm=1;
    }
    return {arm,int(floor),int(loud),g.diffuse};
}
