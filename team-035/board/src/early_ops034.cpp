#include "early_ops034.h"
#include <cmath>
#include <cstddef>

namespace early034 {
namespace {
inline float sig(float x) { return 1.0f / (1.0f + std::expf(-x)); }
}
int conv1_last_needed_feat(int t_alloc, int j) {
    int m = 2 * j + 2;
    if (m >= t_alloc) m = t_alloc - 1;
    return m;
}
int conv2_ready_frames(int l1, int computed_c1) {
    int t = 0;
    while (t < l1) {
        int need_max = t + 2;
        if (need_max >= l1) need_max = l1 - 1;
        if (need_max >= computed_c1) break;
        ++t;
    }
    return t;
}
void conv1_frame(const float* feat, int t_alloc, int j, const x1::Weights* w, float* conv1, int t1_alloc) {
    const float* wbase = w->conv1_w;
    const float* b = w->conv1_b;
    for (int oc = 0; oc < kC1O; ++oc) {
        const float* woc = wbase + (size_t)oc * 40 * 5;
        float acc = b[oc];
        for (int k = 0; k < 5; ++k) {
            const int idx = 2 * j + k - 2;
            if (idx < 0 || idx >= t_alloc) continue;
            const float* f = feat + (size_t)idx * 40;
            for (int ic = 0; ic < 40; ++ic) acc += woc[ic * 5 + k] * f[ic];
        }
        conv1[(size_t)oc * t1_alloc + j] = acc > 0.0f ? acc : 0.0f;
    }
}
void conv2_frame_tm(const float* conv1, int t1_alloc, int l1, int t, const x1::Weights* w, float* row96) {
    for (int oc = 0; oc < kC2O; ++oc) {
        const float* woc = w->conv2_w + (size_t)oc * 64 * 5;
        float acc = w->conv2_b[oc];
        for (int ic = 0; ic < 64; ++ic) {
            const float* xic = conv1 + (size_t)ic * t1_alloc;
            const float* wic = woc + (size_t)ic * 5;
            const int base = t - 2;
            for (int k = 0; k < 5; ++k) {
                const int idx = base + k;
                if (idx >= 0 && idx < t1_alloc && idx < l1) acc += xic[idx] * wic[k];
            }
        }
        row96[oc] = acc > 0.0f ? acc : 0.0f;
    }
}
void gru_fwd_step(const float* xrow, const x1::Weights* w, float* h, float* out_row) {
    float rv[kHID], zv[kHID], nv[kHID];
    for (int j = 0; j < kHID; ++j) {
        const int rr = j, zr = kHID + j, nr = 2 * kHID + j;
        float rp = w->gru_f_bih[rr] + w->gru_f_bhh[rr];
        float zp = w->gru_f_bih[zr] + w->gru_f_bhh[zr];
        float ni = w->gru_f_bih[nr], nh = w->gru_f_bhh[nr];
        for (int ic = 0; ic < kC2O; ++ic) {
            const float xv = xrow[ic];
            rp += w->gru_f_ih[(size_t)rr * kC2O + ic] * xv;
            zp += w->gru_f_ih[(size_t)zr * kC2O + ic] * xv;
            ni += w->gru_f_ih[(size_t)nr * kC2O + ic] * xv;
        }
        for (int k2 = 0; k2 < kHID; ++k2) {
            rp += w->gru_f_hh[(size_t)rr * kHID + k2] * h[k2];
            zp += w->gru_f_hh[(size_t)zr * kHID + k2] * h[k2];
            nh += w->gru_f_hh[(size_t)nr * kHID + k2] * h[k2];
        }
        rv[j] = sig(rp);
        zv[j] = sig(zp);
        nv[j] = std::tanhf(ni + rv[j] * nh);
    }
    for (int j = 0; j < kHID; ++j) {
        h[j] = (1.0f - zv[j]) * nv[j] + zv[j] * h[j];
        out_row[j] = h[j];
    }
}
void gru_tm_dir(const float* tm, int T, const float* wih, const float* whh,
                const float* bih, const float* bhh, bool rev, float* out) {
    float h[kHID], rv[kHID], zv[kHID], nv[kHID];
    for (int j = 0; j < kHID; ++j) h[j] = 0.0f;
    for (int step = 0; step < T; ++step) {
        const int t = rev ? (T - 1 - step) : step;
        const float* xrow = tm + (size_t)t * kC2O;
        for (int j = 0; j < kHID; ++j) {
            const int rr = j, zr = kHID + j, nr = 2 * kHID + j;
            float rp = bih[rr] + bhh[rr], zp = bih[zr] + bhh[zr], ni = bih[nr], nh = bhh[nr];
            for (int ic = 0; ic < kC2O; ++ic) {
                const float xv = xrow[ic];
                rp += wih[(size_t)rr * kC2O + ic] * xv;
                zp += wih[(size_t)zr * kC2O + ic] * xv;
                ni += wih[(size_t)nr * kC2O + ic] * xv;
            }
            for (int k2 = 0; k2 < kHID; ++k2) {
                rp += whh[(size_t)rr * kHID + k2] * h[k2];
                zp += whh[(size_t)zr * kHID + k2] * h[k2];
                nh += whh[(size_t)nr * kHID + k2] * h[k2];
            }
            rv[j] = sig(rp);
            zv[j] = sig(zp);
            nv[j] = std::tanhf(ni + rv[j] * nh);
        }
        for (int j = 0; j < kHID; ++j) {
            h[j] = (1.0f - zv[j]) * nv[j] + zv[j] * h[j];
            out[(size_t)t * kHID + j] = h[j];
        }
    }
}
void fc_logp(const float* gf, const float* gr, int l1, const float* wfc, const float* bfc, float* logp) {
    for (int t = 0; t < l1; ++t) {
        float logits[kV29];
        for (int c = 0; c < kV29; ++c) {
            float acc = bfc[c];
            const float* wc = wfc + (size_t)c * 128;
            for (int j = 0; j < kHID; ++j) {
                acc += wc[j] * gf[(size_t)t * kHID + j];
                acc += wc[kHID + j] * gr[(size_t)t * kHID + j];
            }
            logits[c] = acc;
        }
        float mx = logits[0];
        for (int c = 1; c < kV29; ++c) if (logits[c] > mx) mx = logits[c];
        float sum = 0.0f;
        for (int c = 0; c < kV29; ++c) sum += std::expf(logits[c] - mx);
        const float lsum = std::logf(sum);
        for (int c = 0; c < kV29; ++c) logp[(size_t)t * kV29 + c] = logits[c] - mx - lsum;
    }
}
}
