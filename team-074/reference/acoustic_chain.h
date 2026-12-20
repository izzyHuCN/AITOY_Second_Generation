#ifndef ACOUSTIC_CHAIN_H
#define ACOUSTIC_CHAIN_H

#include <cstdint>

namespace ac {
void clear_fft68();

constexpr int kInRate = 24000;
constexpr int kOutRate = 16000;
constexpr int kInChannels = 2;
constexpr int kResampleTaps = 127;
constexpr int kResamplePad = (kResampleTaps - 1) / 2;
constexpr int kResampleHistCapacity = 192;
constexpr int kChannelLeft = 0;
constexpr int kChannelRight = 1;
constexpr int kChannelAverage = 2;

struct ResamplerState {
    float hist[kResampleHistCapacity];
    int hist_start;
    int hist_len;
    int total_in;
    int next_m;
    int channel_mode;
    float gain;
    int finished;
};

// Initializes static FIR phase coefficients and mel offsets. No heap, no I/O.
void acoustic_init();

// 24 kHz interleaved stereo int16 -> 16 kHz mono int16, anti-alias FIR.
void resampler_init(ResamplerState* s, int channel_mode, float gain);
int resampler_push(ResamplerState* s, const int16_t* stereo_interleaved, int frames,
                   int16_t* out, int max_out);
int resampler_finish(ResamplerState* s, int16_t* out, int max_out);
int resample_24k_stereo_to_16k(const int16_t* stereo_interleaved, int frames,
                               int channel_mode, float gain, int16_t* out, int max_out);

// Frozen P7 (007-pipeline-v2-trimonly) remaining front end:
// already-trimmed 16 kHz mono int16 -> 40-dim log-mel, 063 frozen corpus mean/std.
// pad_samples=0 for the frozen pipeline; >0 is supported for controlled tests.
// Output layout is [40][frames] row-major. Returns frames or negative (-1 size,
// -2 invalid input).
int logmel_16k(const int16_t* trimmed_pcm, int samples, int pad_samples,
               float* out, int max_frames);

// 065: optional single-thread cancellation hook for logmel (set only by the
// speculative worker; the main task must not call logmel concurrently because
// FFT scratch is static). Null hook falls back to abort041().
typedef bool (*CancelHook)();
void set_cancel_hook(CancelHook hook);

// Heaviest single feed-forward Conv1d kernel in X1:
// conv2: 64 -> 96, kernel 5, stride 1, padding 2, plus ReLU.
// x: [64][T] row-major (channel-major), w: [96][64][5], b: [96], y: [96][T].
// No heap; returns 0 on success, negative on invalid size.
int conv2_relu_forward(const float* x, const float* w, const float* b, int T, float* y);

// Static cache sizes exposed for the report/tests (bytes).
constexpr int kResamplerStateBytes = sizeof(ResamplerState);
constexpr int kLogmelScratchBytes = 512 * 2 * 4 + 257 * 4;  // FFT re/im + power
constexpr int kTmpFrameBytes = 512 * 4;                    // windowed frame

}  // namespace ac

#endif
