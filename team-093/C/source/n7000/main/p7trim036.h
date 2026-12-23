/* 036 ZCode-D: C++ port of chosen P7 trim-only policy (019 weak_guard recommend + 027 peak04 chosen).
 * 16 kHz mono int16 raw PCM -> chosen trim [a,b) and floor (0.02 base, 0.005 quiet probe).
 * Shared by host validation and board app; no heap, no I/O. */
#ifndef P7TRIM036_H
#define P7TRIM036_H
#include <cmath>
#include <cstdint>
#include <cstring>
#include <cstdlib>

struct P7Trim036 {
    int a = 0, b = 0;
    int nfr = 0;
    int wide_a = 0, wide_b = 0, base_a = 0, base_b = 0;
    int wide_frames = 0, base_frames = 0;
    int trigger = 0, peak04 = 0;
    int floor_x1000 = 20;      /* 20 -> 0.020, 5 -> 0.005 */
    double peak = 0.0, p20 = 0.0;
    double threshold = 0.020;
    int ok = 0;
};

namespace p7trim036 {

constexpr int kFrame = 320;      /* 20 ms at 16 kHz */
constexpr int kMargin = 1600;    /* 100 ms */
constexpr float kBaseFloor = 0.02f;
constexpr float kWideFloor = 0.005f;
constexpr float kPeakFactor = 0.08f;

inline int feat_frames_for_trimmed(int trimmed_samples) {
    return 1 + ((trimmed_samples > 400 ? trimmed_samples : 400) / 160);
}
inline int tout_for_trimmed(int trimmed_samples) {
    return (feat_frames_for_trimmed(trimmed_samples) + 1) / 2;
}

/* trim boundaries exactly as pipeline7.trim(pcm, cfg) for an enabled 20ms/factor .08/margin 100 config. */
inline void trim_with_floor(const int16_t* pcm, int n, const float* rms, int nfr,
                            float floor_rms, int* out_a, int* out_b) {
    if (nfr <= 0) { *out_a = 0; *out_b = n; return; }
    float peak = 0.0f;
    for (int i = 0; i < nfr; ++i) if (rms[i] > peak) peak = rms[i];
    float thr = floor_rms;
    if (peak * kPeakFactor > thr) thr = peak * kPeakFactor;
    int first = -1, last = -1;
    for (int i = 0; i < nfr; ++i) {
        if (rms[i] > thr) { if (first < 0) first = i; last = i; }
    }
    if (first < 0) { *out_a = 0; *out_b = n; return; }
    int a = first * kFrame - kMargin;
    if (a < 0) a = 0;
    long long bb = (long long)(last + 1) * kFrame + kMargin;
    int b = (bb > n) ? n : (int)bb;
    *out_a = a; *out_b = b;
}

/* numpy.percentile(rms, 20) default linear interpolation. */
inline double percentile20(const float* rms, int nfr) {
    if (nfr <= 0) return 0.0;
    float v[320];  /* single-threaded; max 20 s at 20 ms frames; no large stack */
    if (nfr > 320) nfr = 320;
    memcpy(v, rms, sizeof(float) * (size_t)nfr);
    /* insertion sort fine for <=800 (numpy sorts ascending, duplicates irrelevant) */
    for (int i = 1; i < nfr; ++i) {
        float x = v[i]; int j = i - 1;
        while (j >= 0 && v[j] > x) { v[j + 1] = v[j]; --j; }
        v[j + 1] = x;
    }
    double pos = 0.2 * (double)(nfr - 1);
    int lo = (int)std::floor(pos);
    int hi = (int)std::ceil(pos);
    double frac = pos - (double)lo;
    double val = (double)v[lo] + ((double)v[hi] - (double)v[lo]) * frac;
    return val;
}

/* Compute 20ms frame RMS (float, matching float32(np.mean((pcm/32768)^2)) closely). */
inline int rms_frames(const int16_t* pcm, int n, float* rms, int max_frames) {
    int nfr = n / kFrame;
    if (nfr > max_frames) nfr = max_frames;
    for (int i = 0; i < nfr; ++i) {
        const int16_t* p = pcm + (size_t)i * kFrame;
        double s = 0.0;
        for (int j = 0; j < kFrame; ++j) {
            double x = (double)p[j] / 32768.0;
            s += x * x;
        }
        rms[i] = (float)std::sqrt(s / (double)kFrame);
    }
    return nfr;
}

/* Full chosen P7 trim:
 *   recommend(pcm) -> peak,p20,base_frames(0.02),wide_frames(0.005), trigger;
 *   chosen floor = 0.005 iff trigger && peak < 0.04 else 0.02.
 */
#ifdef ESP_PLATFORM
__attribute__((noinline))
#endif
inline int choose_trim(const int16_t* pcm, int n, P7Trim036* out) {
    memset(out, 0, sizeof(*out));
    out->floor_x1000 = 20;
    out->threshold = 0.020;
    out->ok = 1;
    if (n < 0 || !pcm) { out->ok = 0; return -1; }
    float rms[320];
    int nfr = rms_frames(pcm, n, rms, 320);
    out->nfr = nfr;
    if (nfr <= 0) {
        out->a = 0; out->b = n;
        out->wide_a = out->base_a = 0; out->wide_b = out->base_b = n;
        out->wide_frames = tout_for_trimmed(n);
        out->base_frames = out->wide_frames;
        out->floor_x1000 = 20; out->threshold = 0.020;
        return 0;
    }
    float peak = 0.0f;
    for (int i = 0; i < nfr; ++i) if (rms[i] > peak) peak = rms[i];
    double p20 = percentile20(rms, nfr);
    trim_with_floor(pcm, n, rms, nfr, kBaseFloor, &out->base_a, &out->base_b);
    trim_with_floor(pcm, n, rms, nfr, kWideFloor, &out->wide_a, &out->wide_b);
    out->base_frames = tout_for_trimmed(out->base_b - out->base_a);
    out->wide_frames = tout_for_trimmed(out->wide_b - out->wide_a);
    out->peak = (double)peak;
    out->p20 = p20;
    int trig = (peak < 0.06f && p20 < 0.005 && out->wide_frames * 2 >= out->base_frames * 3) ? 1 : 0;
    out->trigger = trig;
    int peak04 = (trig && peak < 0.04f) ? 1 : 0;
    out->peak04 = peak04;
    if (peak04) {
        out->a = out->wide_a; out->b = out->wide_b;
        out->floor_x1000 = 5; out->threshold = 0.005;
    } else {
        out->a = out->base_a; out->b = out->base_b;
        out->floor_x1000 = 20; out->threshold = 0.020;
    }
    return 0;
}

}  // namespace p7trim036
#endif
