/* 034 ZCode-D: ES8311/I2S capture and independent fixed test-tone playback channel (board only).
 * Pinout/config follow transition-20261211 stageG bring-up (verified working hardware path).
 * Compile-time mode gating happens in app; these functions must only be called after user approval. */
#ifndef AUDIO_IO034_H
#define AUDIO_IO034_H
#include <cstdint>

namespace audio034 {
constexpr int PIN_I2C_SDA = 40;
constexpr int PIN_I2C_SCL = 41;
constexpr int PIN_I2S_MCLK = 2;
constexpr int PIN_I2S_BCLK = 6;
constexpr int PIN_I2S_WS = 7;
constexpr int PIN_I2S_DOUT = 8;
constexpr int PIN_I2S_DIN = 39;
constexpr int PIN_PA_EN = 17;
constexpr int SAMPLE_RATE = 24000;
constexpr int CHANNELS = 2;
constexpr int CHUNK_FRAMES = 240; /* 10 ms DMA chunk */

/* Initializes I2C/I2S(ES8311 RX+TX) with RX enabled before TX, PA low, reg0x16=0x05.
 * Returns 0 on success, negative on error; fills diag fields if non-null. */
int codec_init(int* reg16_read, int* reg14_read);

/* Records interleaved stereo 24 kHz frames; returns frames filled (>=0) or negative error. */
int read_stereo(int16_t* out, int frames, int timeout_ms);

struct TonePlayStats {
    int frames_written;
    int chunks;
    int64_t total_us;
    uint64_t fnv;
    int peak;
    int clipped;
};
/* Plays the deterministic non-private fixed tone through I2S TX -> ES8311 DAC -> PA(IO17 high).
 * PA is low outside playback; no microphone is read. */
int play_fixed_tone(TonePlayStats* out);
/* Short PA cue beep (1 kHz, -12 dBFS) used only by approved record mode before capture. */
int cue_beep(int ms);
/* 036 ZCode-D: play caller-provided 24 kHz mono PCM duplicated to L/R through ES8311/PA.
 * Device write-side timing only (first |sample|>=128 frame), NOT an acoustic latency measurement. */
struct PcmPlayStats {
    int frames_written;
    int chunks;
    int peak;
    int clipped;
    int first_nonzero_frame;       /* -1 if none >= 128 */
    int64_t first_nonzero_us;      /* from pre-first-write t0 to write start + sample offset */
    double leading_silence_ms;
    int64_t total_us;
    uint64_t fnv;                  /* FNV-1a over mono int16 bytes */
};
int play_pcm24_mono(const int16_t* mono, int frames, PcmPlayStats* out);
void pa_set(int level);
}
#endif
