#include <cmath>
#include <cstdint>
#include <cstring>

#include "resampler35.h"
#include "tables.h"

namespace {

constexpr int kTaps = 127;
constexpr int kPad = (kTaps - 1) / 2; /* 63 */
constexpr int kBlockIn = 240;           /* 10 ms at 24 kHz */
constexpr int kWorkSize = 64 + kBlockIn + 64;

float g_h0[64];  /* even taps H[0],H[2],...,H[126] (phase p=0, odd m) */
float g_h1[63];  /* odd taps H[1],H[3],...,H[125] (phase p=1, even m) */
int g_tables_ready = 0;

void ensure_tables() {
    if (g_tables_ready) return;
    for (int q = 0; q < 64; ++q) g_h0[q] = kResampleH[2 * q];
    for (int q = 0; q < 63; ++q) g_h1[q] = kResampleH[1 + 2 * q];
    g_tables_ready = 1;
}

inline int16_t to_pcm16(float y) {
    if (y > 1.0f) y = 1.0f;
    if (y < -1.0f) y = -1.0f;
    long v = std::lrintf(y * 32768.0f);
    if (v > 32767) v = 32767;
    if (v < -32768) v = -32768;
    return static_cast<int16_t>(v);
}

inline float select_channel(const int16_t* stereo, int f, int channel_mode, float gain) {
    const float l = static_cast<float>(stereo[2 * f]) / 32768.0f;
    const float r = static_cast<float>(stereo[2 * f + 1]) / 32768.0f;
    float v = l;
    if (channel_mode == 1) v = r;
    else if (channel_mode == 2) v = 0.5f * (l + r);
    return v * gain;
}

inline int max_input_index(int m) { return (3 * m + kPad) >> 1; }

/* ---------------- reference (034 baseline logic) ---------------- */
inline float ref_hist_get(const Rs35RefState* s, int idx) {
    if (idx < s->hist_start || idx >= s->total_in) return 0.0f;
    return s->hist[idx - s->hist_start];
}

float ref_resampled_at(const Rs35RefState* s, int m) {
    const int base = 3 * m + kPad;
    const int p = base & 1;
    float acc = 0.0f;
    for (int j = p; j < kTaps; j += 2) {
        const int i = (base - j) >> 1;
        acc += kResampleH[j] * ref_hist_get(s, i);
    }
    return acc;
}

void ref_prune(Rs35RefState* s) {
    const int need_from = max_input_index(s->next_m) - (kTaps - 1);
    const int drop = need_from - s->hist_start;
    if (drop <= 0) return;
    if (drop >= s->hist_len) {
        s->hist_len = 0;
    } else {
        std::memmove(s->hist, s->hist + drop,
                     static_cast<size_t>(s->hist_len - drop) * sizeof(float));
        s->hist_len -= drop;
    }
    s->hist_start += drop;
}

/* ---------------- shared output computation on contiguous work buffer ---------------- */
/* work layout for a chunk: [0..63] = 64 history samples ending at T0-1 (zero
 * padded before start), [64..64+n-1] = new samples, rest zero. For global
 * input index idx, local = idx - (T0 - 64) = idx - T0 + 64. */
inline float poly_eval(const float* xp, int phase) {
    float acc = 0.0f;
    if (phase == 0) {
        for (int q = 0; q < 64; ++q) acc += g_h0[q] * xp[-q];
    } else {
        for (int q = 0; q < 63; ++q) acc += g_h1[q] * xp[-q];
    }
    return acc;
}

inline float sym_eval(const float* xp, int phase) {
    float acc = 0.0f;
    if (phase == 0) {
        for (int q = 0; q < 32; ++q) {
            acc += g_h0[q] * (xp[-q] + xp[-(63 - q)]);
        }
    } else {
        for (int q = 0; q < 31; ++q) {
            acc += g_h1[q] * (xp[-q] + xp[-(62 - q)]);
        }
        acc += g_h1[31] * xp[-31];
    }
    return acc;
}

struct PolyStateLayout {
    float hist[64];
    float work[kWorkSize];
    int total_in;
    int next_m;
    int channel_mode;
    float gain;
    int finished;
};

int push_common(void* state_ptr, float* hist, float* work, int* total_in, int* next_m,
                int* channel_mode, float gain, int finished, int symmetric,
                const int16_t* stereo, int frames, int16_t* out, int max_out) {
    if (!state_ptr || !stereo || !out || frames < 0 || max_out < 0) return -1;
    if (finished) return -1;
    int written = 0;
    int pos = 0;
    while (pos < frames) {
        int n = frames - pos;
        if (n > kBlockIn) n = kBlockIn;
        const int T0 = *total_in;
        std::memcpy(work, hist, sizeof(float) * 64);
        for (int f = 0; f < n; ++f) {
            work[64 + f] = select_channel(stereo + 2 * (pos + f), 0, *channel_mode, gain);
        }
        for (int k = 0; k < 64; ++k) work[64 + n + k] = 0.0f;
        int m = *next_m;
        while (max_input_index(m) < T0 + n) {
            if (written >= max_out) return -1;
            const int maxidx = max_input_index(m);
            const int local = maxidx - T0 + 64;
            const float* xp = work + local;
            const int phase = (m & 1) ? 0 : 1; /* odd m -> even taps, even m -> odd taps */
            const float y = symmetric ? sym_eval(xp, phase) : poly_eval(xp, phase);
            out[written++] = to_pcm16(y);
            ++m;
        }
        *next_m = m;
        /* last 64 samples of work[0..64+n-1] start at index n */
        std::memcpy(hist, work + n, sizeof(float) * 64);
        *total_in = T0 + n;
        pos += n;
    }
    return written;
}

int finish_common(float* hist, float* work, int total_in, int* next_m, int* finished,
                  int symmetric, int16_t* out, int max_out) {
    if (!hist || !out || max_out < 0) return -1;
    if (*finished) return 0;
    const int total_out = (2 * total_in + 2) / 3;
    int written = 0;
    if (*next_m < total_out) {
        std::memcpy(work, hist, sizeof(float) * 64);
        for (int k = 0; k < 64; ++k) work[64 + k] = 0.0f;
        int m = *next_m;
        while (m < total_out) {
            if (written >= max_out) return -1;
            const int maxidx = max_input_index(m);
            const int local = maxidx - total_in + 64;
            const float* xp = work + local;
            const int phase = (m & 1) ? 0 : 1;
            const float y = symmetric ? sym_eval(xp, phase) : poly_eval(xp, phase);
            out[written++] = to_pcm16(y);
            ++m;
        }
        *next_m = m;
    }
    *finished = 1;
    return written;
}

}  // namespace

extern "C" void rs35_init_tables(void) { ensure_tables(); }
extern "C" size_t rs35_ref_state_bytes(void) { return sizeof(Rs35RefState); }
extern "C" size_t rs35_poly_state_bytes(void) { return sizeof(Rs35PolyState); }
extern "C" size_t rs35_sym_state_bytes(void) { return sizeof(Rs35SymState); }
extern "C" int rs35_block_in_frames(void) { return kBlockIn; }

extern "C" void rs35_ref_init(Rs35RefState* s, int channel_mode, float gain) {
    if (!s) return;
    std::memset(s, 0, sizeof(*s));
    s->channel_mode = channel_mode;
    s->gain = gain;
}

extern "C" int rs35_ref_push(Rs35RefState* s, const int16_t* stereo_interleaved, int frames,
                             int16_t* out, int max_out) {
    if (!s || !stereo_interleaved || !out || frames < 0 || max_out < 0) return -1;
    if (s->finished) return -1;
    int written = 0;
    for (int f = 0; f < frames; ++f) {
        const float v = select_channel(stereo_interleaved, f, s->channel_mode, s->gain);
        if (s->hist_len >= 192) return -1;
        s->hist[s->hist_len++] = v;
        ++s->total_in;
        while (max_input_index(s->next_m) < s->total_in) {
            if (written >= max_out) return -1;
            out[written++] = to_pcm16(ref_resampled_at(s, s->next_m));
            ++s->next_m;
            ref_prune(s);
        }
    }
    return written;
}

extern "C" int rs35_ref_finish(Rs35RefState* s, int16_t* out, int max_out) {
    if (!s || !out || max_out < 0) return -1;
    if (s->finished) return 0;
    const int total_out = (2 * s->total_in + 2) / 3;
    int written = 0;
    while (s->next_m < total_out) {
        if (written >= max_out) return -1;
        out[written++] = to_pcm16(ref_resampled_at(s, s->next_m));
        ++s->next_m;
        ref_prune(s);
    }
    s->finished = 1;
    return written;
}

extern "C" int rs35_ref_resample(const int16_t* stereo_interleaved, int frames,
                                 int channel_mode, float gain, int16_t* out, int max_out) {
    Rs35RefState st;
    rs35_ref_init(&st, channel_mode, gain);
    const int a = rs35_ref_push(&st, stereo_interleaved, frames, out, max_out);
    if (a < 0) return -1;
    const int b = rs35_ref_finish(&st, out + a, max_out - a);
    if (b < 0) return -1;
    return a + b;
}

extern "C" void rs35_poly_init(Rs35PolyState* s, int channel_mode, float gain) {
    ensure_tables();
    if (!s) return;
    std::memset(s, 0, sizeof(*s));
    s->channel_mode = channel_mode;
    s->gain = gain;
}

extern "C" int rs35_poly_push(Rs35PolyState* s, const int16_t* stereo_interleaved, int frames,
                              int16_t* out, int max_out) {
    ensure_tables();
    if (!s) return -1;
    return push_common(s, s->hist, s->work, &s->total_in, &s->next_m, &s->channel_mode,
                       s->gain, s->finished, 0, stereo_interleaved, frames, out, max_out);
}

extern "C" int rs35_poly_finish(Rs35PolyState* s, int16_t* out, int max_out) {
    ensure_tables();
    if (!s) return -1;
    return finish_common(s->hist, s->work, s->total_in, &s->next_m, &s->finished, 0, out, max_out);
}

extern "C" int rs35_poly_resample(const int16_t* stereo_interleaved, int frames,
                                  int channel_mode, float gain, int16_t* out, int max_out) {
    Rs35PolyState st;
    rs35_poly_init(&st, channel_mode, gain);
    const int a = rs35_poly_push(&st, stereo_interleaved, frames, out, max_out);
    if (a < 0) return -1;
    const int b = rs35_poly_finish(&st, out + a, max_out - a);
    if (b < 0) return -1;
    return a + b;
}

extern "C" void rs35_sym_init(Rs35SymState* s, int channel_mode, float gain) {
    ensure_tables();
    if (!s) return;
    std::memset(s, 0, sizeof(*s));
    s->channel_mode = channel_mode;
    s->gain = gain;
}

extern "C" int rs35_sym_push(Rs35SymState* s, const int16_t* stereo_interleaved, int frames,
                             int16_t* out, int max_out) {
    ensure_tables();
    if (!s) return -1;
    return push_common(s, s->hist, s->work, &s->total_in, &s->next_m, &s->channel_mode,
                       s->gain, s->finished, 1, stereo_interleaved, frames, out, max_out);
}

extern "C" int rs35_sym_finish(Rs35SymState* s, int16_t* out, int max_out) {
    ensure_tables();
    if (!s) return -1;
    return finish_common(s->hist, s->work, s->total_in, &s->next_m, &s->finished, 1, out, max_out);
}

extern "C" int rs35_sym_resample(const int16_t* stereo_interleaved, int frames,
                                 int channel_mode, float gain, int16_t* out, int max_out) {
    Rs35SymState st;
    rs35_sym_init(&st, channel_mode, gain);
    const int a = rs35_sym_push(&st, stereo_interleaved, frames, out, max_out);
    if (a < 0) return -1;
    const int b = rs35_sym_finish(&st, out + a, max_out - a);
    if (b < 0) return -1;
    return a + b;
}
