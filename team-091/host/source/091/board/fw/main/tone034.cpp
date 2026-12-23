#include "tone034.h"
#include <cmath>
#include <cstring>

namespace tone034 {
namespace {
/* 24-sample sine cycle at 24 kHz (1 kHz), max 8192 (-12 dBFS peak), integer table for cross-platform determinism. */
const int16_t kSine24[24] = {
    0, 2120, 4096, 5793, 7094, 7912, 8192, 7912, 7094, 5793, 4096, 2120,
    0, -2120, -4096, -5793, -7094, -7912, -8192, -7912, -7094, -5793, -4096, -2120
};
struct Seg { int start, end, step, amp; };
/* step in kSine24 index per frame: 1k -> 1, 2k -> 2; amp scaled against table max 8192 */
const Seg kSegs[] = {
    {0, 4800, 0, 0},
    {4800, 14400, 1, 8192},
    {14400, 19200, 0, 0},
    {19200, 28800, 2, 4096},
    {28800, 33600, 0, 0},
    {33600, 38400, 1, 16384},
};
}
int fixed_tone_fill(int16_t* out, int start_frame, int frames) {
    if (!out || start_frame < 0 || frames <= 0) return 0;
    if (start_frame >= kFrames) return 0;
    if (start_frame + frames > kFrames) frames = kFrames - start_frame;
    for (int i = 0; i < frames; ++i) {
        int n = start_frame + i;
        int32_t v = 0;
        for (unsigned s = 0; s < sizeof(kSegs) / sizeof(kSegs[0]); ++s) {
            if (n >= kSegs[s].start && n < kSegs[s].end) {
                if (kSegs[s].step != 0) {
                    int idx = ((n - kSegs[s].start) * kSegs[s].step) % 24;
                    v = (int32_t)kSine24[idx] * kSegs[s].amp / 8192;
                }
                break;
            }
        }
        if (v > 32767) v = 32767;
        if (v < -32768) v = -32768;
        out[2 * i] = (int16_t)v;
        out[2 * i + 1] = (int16_t)v;
    }
    return frames;
}
int cue_fill(int16_t* out, int start_frame, int frames) {
    if (!out || start_frame < 0 || frames <= 0) return 0;
    for (int i = 0; i < frames; ++i) {
        int n = start_frame + i;
        int32_t v = kSine24[n % 24];
        out[2 * i] = (int16_t)v;
        out[2 * i + 1] = (int16_t)v;
    }
    return frames;
}
uint64_t fnv1a(const void* data, size_t bytes) {
    const unsigned char* b = (const unsigned char*)data;
    uint64_t h = 0xCBF29CE484222325ULL;
    for (size_t i = 0; i < bytes; ++i) { h ^= b[i]; h *= 0x100000001B3ULL; }
    return h;
}
Summary summarize(const int16_t* stereo, int frames) {
    Summary s{};
    s.frames = frames;
    s.bytes = frames * kChannels * (int)sizeof(int16_t);
    double acc = 0.0;
    for (int i = 0; i < frames * kChannels; ++i) {
        int v = stereo[i];
        int a = v < 0 ? -v : v;
        if (a > s.peak) s.peak = a;
        if (v != 0) s.nonzero++;
        if (a >= 32760) s.clipped++;
        acc += (double)v * (double)v;
    }
    s.rms = frames > 0 ? std::sqrt(acc / (frames * kChannels)) : 0.0;
    s.fnv = fnv1a(stereo, (size_t)s.bytes);
    return s;
}
}
