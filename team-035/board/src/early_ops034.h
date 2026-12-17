/* 034 ZCode-D: frame-early conv1/conv2 + forward GRU operators for 033-same-waveform timing comparison.
 * All operators use the same arithmetic accumulation order as X1 V0/V1 so outputs are bitwise comparable.
 * NOTE: early conv/GRU requires normalized feature frames; whole-utterance normalization remains a
 * post-stop dependency in 033/034-P7. Oracle timing here assumes features ready; not a full ARM2 claim. */
#ifndef EARLY_OPS034_H
#define EARLY_OPS034_H
#include <cstdint>
#include "x1_model.h"

namespace early034 {
constexpr int kC1O = 64, kC2O = 96, kHID = 64, kV29 = 29;

/* Compute conv1 output frame j (all 64 channels) into conv1 channel-major [64][t1_alloc]. */
void conv1_frame(const float* feat, int t_alloc, int j, const x1::Weights* w, float* conv1, int t1_alloc);
/* Compute conv2 output frame t (all 96 channels) into time-major row[96]; masked conv1 positions (>=l1) are 0. */
void conv2_frame_tm(const float* conv1, int t1_alloc, int l1, int t, const x1::Weights* w, float* row96);
/* One causal forward-GRU time step (same order as V1 gru_tm_dir); h updated in place, out_row[64] written. */
void gru_fwd_step(const float* tm_row, const x1::Weights* w, float* h, float* out_row);
/* Full GRU direction over time-major conv2 [T][96] (same as V1). */
void gru_tm_dir(const float* tm, int T, const float* wih, const float* whh,
                const float* bih, const float* bhh, bool rev, float* out);
/* FC + log-softmax over l1 frames (same as V0/V1). */
void fc_logp(const float* gf, const float* gr, int l1, const float* wfc, const float* bfc, float* logp);
/* Maximum feature-frame index needed for conv1 frame j (for readiness schedule). */
int conv1_last_needed_feat(int t_alloc, int j);
/* Number of conv2 output frames ready given computed conv1 frames count (for t<l1). */
int conv2_ready_frames(int l1, int computed_c1);
}
#endif
