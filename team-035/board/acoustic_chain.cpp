#include <cmath>
#include <cstdint>
#include <cstring>

#include "acoustic_chain.h"
#include "tables.h"

namespace ac {
namespace {

constexpr int kFftN = 512;
constexpr int kHop = 160;
constexpr int kWin = 400;
constexpr int kWindowOffset = (kFftN - kWin) / 2;  // torch.stft centers the 400 window in 512
constexpr int kMelBands = 40;
constexpr int kFftBins = 257;

// Scratch buffers: no heap and no re-entrancy; target is single-threaded.
float g_re[kFftN];
float g_im[kFftN];
float g_power[kFftBins];
float g_frame[kFftN];

inline int max_input_index(int m) {
    const int base = 3 * m + kResamplePad;
    const int p = base & 1;
    return (base - p) / 2;
}

inline int min_input_index(int m) { return max_input_index(m) - (kResampleTaps - 1); }

inline float hist_get(const ResamplerState* s, int idx) {
    if (idx < s->hist_start || idx >= s->total_in) return 0.0f;
    return s->hist[idx - s->hist_start];
}

inline int16_t to_pcm16(float y) {
    if (y > 1.0f) y = 1.0f;
    if (y < -1.0f) y = -1.0f;
    long v = std::lrintf(y * 32768.0f);
    if (v > 32767) v = 32767;
    if (v < -32768) v = -32768;
    return static_cast<int16_t>(v);
}

float resampled_at(const ResamplerState* s, int m) {
    const int base = 3 * m + kResamplePad;
    const int p = base & 1;
    float acc = 0.0f;
    for (int j = p; j < kResampleTaps; j += 2) {
        const int i = (base - j) >> 1;
        acc += kResampleH[j] * hist_get(s, i);
    }
    return acc;
}

void prune_history(ResamplerState* s) {
    const int need_from = min_input_index(s->next_m);
    const int drop = need_from - s->hist_start;
    if (drop <= 0) return;
    if (drop >= s->hist_len) {
        s->hist_len = 0;
    } else {
        std::memmove(s->hist, s->hist + drop, static_cast<size_t>(s->hist_len - drop) * sizeof(float));
        s->hist_len -= drop;
    }
    s->hist_start += drop;
}

void fft512(float* re, float* im) {
    for (int i = 1, j = 0; i < kFftN; ++i) {
        int bit = kFftN >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) {
            float tr = re[i]; re[i] = re[j]; re[j] = tr;
            float ti = im[i]; im[i] = im[j]; im[j] = ti;
        }
    }
    for (int len = 2; len <= kFftN; len <<= 1) {
        const int half = len >> 1;
        const int step = kFftN / len;
        for (int i = 0; i < kFftN; i += len) {
            for (int j = 0; j < half; ++j) {
                const int tw = j * step;
                const float wr = kTwRe[tw];
                const float wi = kTwIm[tw];
                const float ur = re[i + j];
                const float ui = im[i + j];
                const float xr = re[i + j + half];
                const float xi = im[i + j + half];
                const float vr = xr * wr - xi * wi;
                const float vi = xr * wi + xi * wr;
                re[i + j] = ur + vr;
                im[i + j] = ui + vi;
                re[i + j + half] = ur - vr;
                im[i + j + half] = ui - vi;
            }
        }
    }
}

}  // namespace

void acoustic_init() {}

void resampler_init(ResamplerState* s, int channel_mode, float gain) {
    std::memset(s, 0, sizeof(*s));
    s->channel_mode = channel_mode;
    s->gain = gain;
}

int resampler_push(ResamplerState* s, const int16_t* stereo_interleaved, int frames,
                   int16_t* out, int max_out) {
    if (!s || !stereo_interleaved || !out || frames < 0 || max_out < 0) return -1;
    if (s->finished) return -1;
    int written = 0;
    for (int f = 0; f < frames; ++f) {
        const float l = static_cast<float>(stereo_interleaved[2 * f]) / 32768.0f;
        const float r = static_cast<float>(stereo_interleaved[2 * f + 1]) / 32768.0f;
        float v = l;
        if (s->channel_mode == kChannelRight) v = r;
        else if (s->channel_mode == kChannelAverage) v = 0.5f * (l + r);
        v *= s->gain;
        if (s->hist_len >= kResampleHistCapacity) return -1;
        s->hist[s->hist_len++] = v;
        ++s->total_in;
        while (max_input_index(s->next_m) < s->total_in) {
            if (written >= max_out) return -1;
            out[written++] = to_pcm16(resampled_at(s, s->next_m));
            ++s->next_m;
            prune_history(s);
        }
    }
    return written;
}

int resampler_finish(ResamplerState* s, int16_t* out, int max_out) {
    if (!s || !out || max_out < 0) return -1;
    if (s->finished) return 0;
    const int total_out = (2 * s->total_in + 2) / 3;
    int written = 0;
    while (s->next_m < total_out) {
        if (written >= max_out) return -1;
        out[written++] = to_pcm16(resampled_at(s, s->next_m));
        ++s->next_m;
        prune_history(s);
    }
    s->finished = 1;
    return written;
}

int resample_24k_stereo_to_16k(const int16_t* stereo_interleaved, int frames,
                               int channel_mode, float gain, int16_t* out, int max_out) {
    ResamplerState s;
    resampler_init(&s, channel_mode, gain);
    const int a = resampler_push(&s, stereo_interleaved, frames, out, max_out);
    if (a < 0) return -1;
    const int b = resampler_finish(&s, out + a, max_out - a);
    if (b < 0) return -1;
    return a + b;
}

int logmel_16k(const int16_t* trimmed_pcm, int samples, int pad_samples,
               float* out, int max_frames) {
    if (!trimmed_pcm || !out || samples < 0 || pad_samples < 0 || max_frames <= 0) return -2;
    int L = samples + 2 * pad_samples;
    if (L < kWin) L = kWin;
    const int frames = 1 + L / kHop;
    if (frames > max_frames) return -1;

    auto sample_at = [&](int idx) -> float {
        if (idx < pad_samples || idx >= pad_samples + samples) return 0.0f;
        return static_cast<float>(trimmed_pcm[idx - pad_samples]) / 32768.0f;
    };

    for (int t = 0; t < frames; ++t) {
        for (int k = 0; k < kFftN; ++k) {
            g_frame[k] = 0.0f;
            g_re[k] = 0.0f;
            g_im[k] = 0.0f;
        }
        const int start = t * kHop - kFftN / 2;
        for (int k = 0; k < kWin; ++k) {
            const int idx = start + k + kWindowOffset;
            g_frame[k + kWindowOffset] = sample_at(idx) * kHann400[k];
        }
        for (int k = 0; k < kFftN; ++k) g_re[k] = g_frame[k];
        fft512(g_re, g_im);
        for (int k = 0; k < kFftBins; ++k) g_power[k] = g_re[k] * g_re[k] + g_im[k] * g_im[k];
        for (int m = 0; m < kMelBands; ++m) {
            const int off = static_cast<int>(kMelOff[m]);
            const int cnt = static_cast<int>(kMelCount[m]);
            float sum = 0.0f;
            for (int q = 0; q < cnt; ++q) {
                sum += kMelWeight[off + q] * g_power[kMelBin[off + q]];
            }
            out[t * kMelBands + m] = std::log(sum + 1e-6f);
        }
    }

    if (frames > 1) {
        for (int m = 0; m < kMelBands; ++m) {
            float sum = 0.0f;
            for (int t = 0; t < frames; ++t) sum += out[t * kMelBands + m];
            const float mean = sum / static_cast<float>(frames);
            float var = 0.0f;
            for (int t = 0; t < frames; ++t) {
                const float d = out[t * kMelBands + m] - mean;
                var += d * d;
            }
            var /= static_cast<float>(frames - 1);
            const float stdv = std::sqrt(var);
            const float inv = 1.0f / (stdv + 1e-5f);
            for (int t = 0; t < frames; ++t) {
                out[t * kMelBands + m] = (out[t * kMelBands + m] - mean) * inv;
            }
        }
    } else {
        for (int m = 0; m < kMelBands; ++m) out[m] = 0.0f;
    }
    return frames;
}

int conv2_relu_forward(const float* x, const float* w, const float* b, int T, float* y) {
    if (!x || !w || !b || !y || T <= 0) return -1;
    for (int oc = 0; oc < 96; ++oc) {
        const float* woc = w + oc * 64 * 5;
        for (int t = 0; t < T; ++t) {
            float acc = b[oc];
            for (int ic = 0; ic < 64; ++ic) {
                const float* xic = x + ic * T;
                const float* wic = woc + ic * 5;
                const int base = t - 2;
                for (int k = 0; k < 5; ++k) {
                    const int idx = base + k;
                    if (idx >= 0 && idx < T) acc += xic[idx] * wic[k];
                }
            }
            y[oc * T + t] = acc > 0.0f ? acc : 0.0f;
        }
    }
    return 0;
}

}  // namespace ac
