#ifndef X1_MODEL_H
#define X1_MODEL_H

#include <cstddef>
#include <cstdint>

namespace x1 {

constexpr int kConv1In = 40;
constexpr int kConv1Out = 64;
constexpr int kConv2Out = 96;
constexpr int kHidden = 64;
constexpr int kVocab = 29;
constexpr int kStride1 = 2;
constexpr int kStride2 = 1;
constexpr int kParams = 109629;
constexpr int kWeightHeaderBytes = 16;
constexpr int kWeightBytes = kWeightHeaderBytes + kParams * 4;

struct Weights {
    const float* conv1_w;  // [64,40,5]
    const float* conv1_b;  // [64]
    const float* conv2_w;  // [96,64,5]
    const float* conv2_b;  // [96]
    const float* gru_f_ih; // [192,96]
    const float* gru_f_hh; // [192,64]
    const float* gru_f_bih;
    const float* gru_f_bhh;
    const float* gru_r_ih; // reverse
    const float* gru_r_hh;
    const float* gru_r_bih;
    const float* gru_r_bhh;
    const float* fc_w;     // [29,128]
    const float* fc_b;     // [29]
};

struct Buffers {
    float* conv1;    // [64 * T1_alloc]
    float* conv2;    // [96 * T1_alloc]
    float* gru_fwd;  // [T_out * 64]
    float* gru_rev;  // [T_out * 64]
    float* logits;   // optional [T_out * 29], may be null
    float* logp;     // [T_out * 29]
};

struct Workspace {
    int t1_alloc;
    int t_out;
    size_t conv1_bytes;
    size_t conv2_bytes;
    size_t gru_fwd_bytes;
    size_t gru_rev_bytes;
    size_t logits_bytes;
    size_t logp_bytes;
    size_t total_bytes;
};

int conv_frames(int t_in);
int output_frames(int valid_t);
Workspace workspace_bytes(int t_alloc, int valid_t);

/* 030 ZCode-D addition: optional scheduling yield hook between chunks (no effect on math).
 * Board sets it to vTaskDelay(1) so long acoustic passes feed the task watchdog. */
typedef void (*YieldHook)();
void set_yield_hook(YieldHook hook);

// Binds the fixed X1W1 little-endian; blob must be 4-byte aligned.
bool bind_weights(const void* blob, size_t bytes, Weights* out);

// feat: [t_alloc][40] row-major (the same layout as the C++ logmel output).
// valid_t <= t_alloc; rows >= valid_t are treated exactly like the training
// model's padded batch (conv1 is computed on the supplied buffer, then
// conv1/conv2 outputs beyond ceil(valid_t/2) are masked; GRU uses the valid
// frames only and returns ceil(valid_t/2) output frames).
// Returns t_out on success, negative on invalid arguments.
int forward(const float* feat, int t_alloc, int valid_t,
            const Weights* w, const Buffers* b);

// Small per-layer helpers exposed for the PC tests.
int conv1_relu(const float* feat, int t_alloc, const float* w, const float* b,
               float* out);
void mask_time_channels(float* y, int channels, int t_alloc, int valid_t);

}  // namespace x1

#endif
