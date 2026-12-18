/* 034 ZCode-D: deterministic non-private 24 kHz stereo capture-path self-test helpers. */
#ifndef CAPTURE034_H
#define CAPTURE034_H
#include <cstdint>
#include <cstddef>

namespace cap034 {
constexpr int kInRate = 24000;
constexpr int kOutRate = 16000;
constexpr int kChannels = 2;

/* Deterministic synthetic 24 kHz stereo signal (non-private); left = pseudo-speech-like noise bursts,
 * right = independent different signal so left-channel selection can be verified. */
void make_synth_24k_stereo(int16_t* out, int frames, uint32_t seed);

struct Stats { double dc; int peak; double rms; int clipped; int frames; };
Stats stats_stereo_left(const int16_t* interleaved, int frames);
Stats stats_mono16(const int16_t* mono, int samples);

/* 24k stereo interleaved -> 16k mono using frozen ac resampler (left channel, gain 1.0). Returns samples or <0. */
int resample_left(const int16_t* stereo24, int frames, int16_t* out16, int max_out);
}
#endif
