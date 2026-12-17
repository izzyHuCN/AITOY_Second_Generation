#include <cmath>
#include <cstdint>
#include <cstring>

#include "acoustic_chain.h"
#include "x1_model.h"

namespace x1 {
namespace {

YieldHook g_yield_hook = nullptr;
inline void maybe_yield() { if (g_yield_hook) g_yield_hook(); }

inline float sigmoidf(float x) { return 1.0f / (1.0f + std::expf(-x)); }

void gru_direction(const float* x, int x_stride, int T,
                   const float* w_ih, const float* w_hh,
                   const float* b_ih, const float* b_hh,
                   bool reverse, float* out) {
    float h[kHidden];
    float rv[kHidden], zv[kHidden], nv[kHidden];
    for (int j = 0; j < kHidden; ++j) h[j] = 0.0f;
    for (int step = 0; step < T; ++step) {
        const int t = reverse ? (T - 1 - step) : step;
        for (int j = 0; j < kHidden; ++j) {
            const int r_row = j;
            const int z_row = kHidden + j;
            const int n_row = 2 * kHidden + j;
            float r_pre = b_ih[r_row] + b_hh[r_row];
            float z_pre = b_ih[z_row] + b_hh[z_row];
            float n_ih = b_ih[n_row];
            float n_hh = b_hh[n_row];
            for (int ic = 0; ic < kConv2Out; ++ic) {
                const float xv = x[ic * x_stride + t];
                r_pre += w_ih[r_row * kConv2Out + ic] * xv;
                z_pre += w_ih[z_row * kConv2Out + ic] * xv;
                n_ih += w_ih[n_row * kConv2Out + ic] * xv;
            }
            for (int k = 0; k < kHidden; ++k) {
                r_pre += w_hh[r_row * kHidden + k] * h[k];
                z_pre += w_hh[z_row * kHidden + k] * h[k];
                n_hh += w_hh[n_row * kHidden + k] * h[k];
            }
            rv[j] = sigmoidf(r_pre);
            zv[j] = sigmoidf(z_pre);
            nv[j] = std::tanhf(n_ih + rv[j] * n_hh);
        }
        for (int j = 0; j < kHidden; ++j) {
            h[j] = (1.0f - zv[j]) * nv[j] + zv[j] * h[j];
            out[t * kHidden + j] = h[j];
        }
        if ((step & 127) == 127) maybe_yield();
    }
}

}  // namespace

void set_yield_hook(YieldHook hook) { g_yield_hook = hook; }

int conv_frames(int t_in) { return (t_in + 1) / 2; }
int output_frames(int valid_t) { return (valid_t + 1) / 2; }

Workspace workspace_bytes(int t_alloc, int valid_t) {
    Workspace w{};
    if (t_alloc <= 0 || valid_t <= 0) return w;
    w.t1_alloc = conv_frames(t_alloc);
    w.t_out = output_frames(valid_t);
    w.conv1_bytes = static_cast<size_t>(kConv1Out) * w.t1_alloc * sizeof(float);
    w.conv2_bytes = static_cast<size_t>(kConv2Out) * w.t1_alloc * sizeof(float);
    w.gru_fwd_bytes = static_cast<size_t>(w.t_out) * kHidden * sizeof(float);
    w.gru_rev_bytes = static_cast<size_t>(w.t_out) * kHidden * sizeof(float);
    w.logits_bytes = static_cast<size_t>(w.t_out) * kVocab * sizeof(float);
    w.logp_bytes = w.logits_bytes;
    w.total_bytes = w.conv1_bytes + w.conv2_bytes + w.gru_fwd_bytes + w.gru_rev_bytes
                  + w.logits_bytes + w.logp_bytes;
    return w;
}

bool bind_weights(const void* blob, size_t bytes, Weights* out) {
    if (!blob || !out || bytes < static_cast<size_t>(kWeightBytes)) return false;
    if (reinterpret_cast<uintptr_t>(blob) % 4 != 0) return false;
    const uint8_t* b = static_cast<const uint8_t*>(blob);
    if (std::memcmp(b, "X1W1", 4) != 0) return false;
    uint32_t version = 0, count = 0;
    std::memcpy(&version, b + 4, sizeof(version));
    std::memcpy(&count, b + 8, sizeof(count));
    if (version != 1 || count != 14) return false;
    const float* p = reinterpret_cast<const float*>(b + kWeightHeaderBytes);
    Weights w{};
    w.conv1_w = p; p += 64 * 40 * 5;
    w.conv1_b = p; p += 64;
    w.conv2_w = p; p += 96 * 64 * 5;
    w.conv2_b = p; p += 96;
    w.gru_f_ih = p; p += 192 * 96;
    w.gru_f_hh = p; p += 192 * 64;
    w.gru_f_bih = p; p += 192;
    w.gru_f_bhh = p; p += 192;
    w.gru_r_ih = p; p += 192 * 96;
    w.gru_r_hh = p; p += 192 * 64;
    w.gru_r_bih = p; p += 192;
    w.gru_r_bhh = p; p += 192;
    w.fc_w = p; p += 29 * 128;
    w.fc_b = p; p += 29;
    *out = w;
    return true;
}

int conv1_relu(const float* feat, int t_alloc, const float* w, const float* b,
               float* out) {
    if (!feat || !w || !b || !out || t_alloc <= 0) return -1;
    const int t1 = conv_frames(t_alloc);
    for (int oc = 0; oc < kConv1Out; ++oc) {
        for (int j = 0; j < t1; ++j) {
            float acc = b[oc];
            for (int k = 0; k < 5; ++k) {
                const int idx = 2 * j + k - 2;
                if (idx < 0 || idx >= t_alloc) continue;
                const float* f = feat + static_cast<size_t>(idx) * kConv1In;
                const float* woc = w + static_cast<size_t>(oc) * kConv1In * 5;
                for (int ic = 0; ic < kConv1In; ++ic) {
                    acc += woc[ic * 5 + k] * f[ic];
                }
            }
            out[static_cast<size_t>(oc) * t1 + j] = acc > 0.0f ? acc : 0.0f;
        }
    }
    return t1;
}

void mask_time_channels(float* y, int channels, int t_alloc, int valid_t) {
    if (!y || valid_t >= t_alloc) return;
    for (int c = 0; c < channels; ++c) {
        float* row = y + static_cast<size_t>(c) * t_alloc;
        for (int t = valid_t; t < t_alloc; ++t) row[t] = 0.0f;
    }
}

int forward(const float* feat, int t_alloc, int valid_t,
            const Weights* w, const Buffers* b) {
    if (!feat || !w || !b || !b->conv1 || !b->conv2 || !b->gru_fwd || !b->gru_rev || !b->logp)
        return -1;
    if (t_alloc <= 0 || valid_t <= 0 || valid_t > t_alloc) return -1;
    const int t1_alloc = conv_frames(t_alloc);
    const int l1 = output_frames(valid_t);
    const int t1 = conv1_relu(feat, t_alloc, w->conv1_w, w->conv1_b, b->conv1);
    if (t1 != t1_alloc) return -1;
    mask_time_channels(b->conv1, kConv1Out, t1_alloc, l1);
    maybe_yield();
    if (ac::conv2_relu_forward(b->conv1, w->conv2_w, w->conv2_b, t1_alloc, b->conv2) != 0)
        return -1;
    mask_time_channels(b->conv2, kConv2Out, t1_alloc, l1);
    maybe_yield();

    gru_direction(b->conv2, t1_alloc, l1, w->gru_f_ih, w->gru_f_hh,
                  w->gru_f_bih, w->gru_f_bhh, false, b->gru_fwd);
    maybe_yield();
    gru_direction(b->conv2, t1_alloc, l1, w->gru_r_ih, w->gru_r_hh,
                  w->gru_r_bih, w->gru_r_bhh, true, b->gru_rev);
    maybe_yield();

    float local_logits[kVocab];
    for (int t = 0; t < l1; ++t) {
        if ((t & 127) == 127) maybe_yield();
        float* logits = b->logits ? (b->logits + static_cast<size_t>(t) * kVocab) : local_logits;
        for (int c = 0; c < kVocab; ++c) {
            float acc = w->fc_b[c];
            const float* wc = w->fc_w + static_cast<size_t>(c) * (2 * kHidden);
            for (int j = 0; j < kHidden; ++j) {
                acc += wc[j] * b->gru_fwd[static_cast<size_t>(t) * kHidden + j];
                acc += wc[kHidden + j] * b->gru_rev[static_cast<size_t>(t) * kHidden + j];
            }
            logits[c] = acc;
        }
        float mx = logits[0];
        for (int c = 1; c < kVocab; ++c) if (logits[c] > mx) mx = logits[c];
        float sum = 0.0f;
        for (int c = 0; c < kVocab; ++c) sum += std::expf(logits[c] - mx);
        const float logsum = std::logf(sum);
        float* logp = b->logp + static_cast<size_t>(t) * kVocab;
        for (int c = 0; c < kVocab; ++c) logp[c] = logits[c] - mx - logsum;
    }
    return l1;
}

}  // namespace x1
