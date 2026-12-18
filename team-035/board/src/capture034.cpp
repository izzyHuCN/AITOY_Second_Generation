#include "capture034.h"
#include "acoustic_chain.h"
#include <cmath>
#include <cstring>

namespace cap034 {
namespace {
/* deterministic integer envelope pattern, ~0.15..0.75 full-scale modulation */
const int kEnvL[8] = { 4096, 8192, 24576, 12288, 6144, 20480, 10240, 16384 };
const int kEnvR[8] = { 12288, 6144, 16384, 8192, 4096, 10240, 6144, 8192 };
}
void make_synth_24k_stereo(int16_t* out, int frames, uint32_t seed) {
    if (!out || frames <= 0) return;
    uint32_t sl = seed ? seed : 0x034C0DEu;
    uint32_t sr = sl ^ 0x5A5A5A5Au;
    for (int n = 0; n < frames; ++n) {
        sl = sl * 1664525u + 1013904223u;
        sr = sr * 1664525u + 1013904223u;
        int32_t rl = (int32_t)((sl >> 16) & 0x7FFFu) - 16384;
        int32_t rr = (int32_t)((sr >> 16) & 0x7FFFu) - 16384;
        int el = kEnvL[(n / 1500) & 7];
        int er = kEnvR[((n / 1500) + 3) & 7];
        int32_t l = (rl * el) >> 15;
        int32_t r = (rr * er) >> 15;
        if (l > 32767) l = 32767;
        if (l < -32768) l = -32768;
        if (r > 32767) r = 32767;
        if (r < -32768) r = -32768;
        out[2 * n] = (int16_t)l;
        out[2 * n + 1] = (int16_t)r;
    }
}
int resample_left(const int16_t* stereo24, int frames, int16_t* out16, int max_out) {
    if (!stereo24 || !out16 || frames < 0 || max_out <= 0) return -1;
    ac::ResamplerState st;
    ac::resampler_init(&st, ac::kChannelLeft, 1.0f);
    int a = ac::resampler_push(&st, stereo24, frames, out16, max_out);
    if (a < 0) return -1;
    int b = ac::resampler_finish(&st, out16 + a, max_out - a);
    if (b < 0) return -1;
    return a + b;
}
Stats stats_stereo_left(const int16_t* interleaved, int frames) {
    Stats s{0.0, 0, 0.0, 0, frames};
    if (!interleaved || frames <= 0) return s;
    double sum = 0.0, acc = 0.0;
    for (int i = 0; i < frames; ++i) {
        int v = interleaved[2 * i];
        sum += v;
        int a = v < 0 ? -v : v;
        if (a > s.peak) s.peak = a;
        if (a >= 32760) s.clipped++;
    }
    s.dc = sum / frames;
    for (int i = 0; i < frames; ++i) {
        double d = interleaved[2 * i] - s.dc;
        acc += d * d;
    }
    s.rms = std::sqrt(acc / frames);
    return s;
}
Stats stats_mono16(const int16_t* mono, int samples) {
    Stats s{0.0, 0, 0.0, 0, samples};
    if (!mono || samples <= 0) return s;
    double sum = 0.0, acc = 0.0;
    for (int i = 0; i < samples; ++i) {
        int v = mono[i];
        sum += v;
        int a = v < 0 ? -v : v;
        if (a > s.peak) s.peak = a;
        if (a >= 32760) s.clipped++;
    }
    s.dc = sum / samples;
    for (int i = 0; i < samples; ++i) {
        double d = mono[i] - s.dc;
        acc += d * d;
    }
    s.rms = std::sqrt(acc / samples);
    return s;
}
}
