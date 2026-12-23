/* 034 ZCode-D: deterministic non-private fixed test tone playback channel (16-bit stereo 24 kHz). */
#ifndef TONE034_H
#define TONE034_H
#include <cstdint>
#include <cstddef>

namespace tone034 {
constexpr int kRate = 24000;
constexpr int kChannels = 2;
constexpr int kFrames = 38400; /* 1.60 s: 0.2 silence + 0.4 1k(-12dB) + 0.2 silence + 0.4 2k(-18dB) + 0.2 silence + 0.2 1k(-6dB) */
constexpr int kSamples = kFrames * kChannels;

/* Fill interleaved stereo int16 for frames starting at start_frame; returns frames written (clamped). */
int fixed_tone_fill(int16_t* out_stereo, int start_frame, int frames);
/* 1 kHz -12 dBFS cue beep (peak 8192), deterministic stereo; independent of built-in tone segments. */
int cue_fill(int16_t* out_stereo, int start_frame, int frames);
/* Deterministic FNV-1a over interleaved PCM bytes. */
uint64_t fnv1a(const void* data, size_t bytes);
struct Summary { int frames; int bytes; int peak; double rms; int clipped; int nonzero; uint64_t fnv; };
Summary summarize(const int16_t* stereo, int frames);
}
#endif
