#pragma once
#include <stdint.h>
#include <math.h>
// Post-K32 proposal only. No playback. All question and answer ids are zero-based.
// prev is the previously CONFIRMED answer, -1 when expired, cancelled or unknown.
// Caller remains responsible for the audio quality gate and explicit confirmation.
enum class Route40 : int { Retry, Offer, AskTopic, CheckFeeling, Control };
inline Route40 route40(int a, int b, int c, double margin, double spf,
                      int prev, bool control, bool valid_audio, double path_deficit,
                      const uint8_t* answer, const int8_t* parent,
                      const uint8_t* emotion) {
  if (control) return Route40::Control;
  if (!valid_audio || !isfinite(margin) || !isfinite(spf) ||
      margin < 0 || spf < -1.1 || spf > 0 || !answer || !parent || !emotion ||
      a<0 || a>=1000 || b<0 || b>=1000 || c<0 || c>=1000 ||
      a==b || a==c || b==c) return Route40::Retry;
  const int winner=answer[a];
  const bool pair=winner==answer[b], all=pair && winner==answer[c];
  const bool strong = margin>=0.5;
  const bool support = spf>=-0.9 && pair && (margin>=0.2 || all)
                       && isfinite(path_deficit) && path_deficit<=1.5;
  if (!strong && !support) return Route40::Retry;
  if (parent[a]>=0 && parent[a]!=prev && !all) return Route40::AskTopic;
  if (emotion[a] && !strong) return Route40::CheckFeeling;
  return Route40::Offer;
}
// Lower bound on CTC regret, using only frame maxima and the winning raw log probability.
inline double lower_bound40(const float* lp, int frames, int length, double raw) {
  if (!lp || frames<=0 || length<=0 || !isfinite(raw)) return INFINITY;
  double sum=0;
  for (int t=0;t<frames;++t) {
    float m=lp[29*t];
    for(int i=1;i<29;++i) if (lp[29*t+i]>m) m=lp[29*t+i];
    if(!isfinite(m))return INFINITY;
    sum+=m;
  }
  return (sum-raw)/length;
}
