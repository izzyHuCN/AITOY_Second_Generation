#ifndef RESAMPLER35_H
#define RESAMPLER35_H

#include <stddef.h>
#include <stdint.h>

#ifdef _WIN32
#define RS35_API __declspec(dllexport)
#else
#define RS35_API
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* 24 kHz interleaved stereo int16 -> 16 kHz mono int16, 127-tap FIR, same
 * coefficients/output semantics as 034 ac::resampler. Three implementations:
 *   ref  : bit-exact copy of the 034 baseline (per-output history memmove, bounds checks)
 *   poly : contiguous block-cached polyphase (precomputed even/odd phase tables;
 *          no per-tap phase/index branch, no per-output history memmove; exact same
 *          multiply order as baseline => bit-exact int16 output)
 *   sym  : polyphase block cache + symmetric-coefficient folding (32 multiplies/output
 *          instead of 63/64; summation order changes => possible <=1 LSB differences)
 * All support arbitrary push chunk sizes and finish() tail zero padding.
 * channel_mode: 0=left, 1=right, 2=average; gain multiplies selected channel. */

typedef struct {
    float hist[192];
    int hist_start;
    int hist_len;
    int total_in;
    int next_m;
    int channel_mode;
    float gain;
    int finished;
} Rs35RefState;

typedef struct {
    float hist[64];
    float work[368]; /* 64 history + 240 new input (10 ms 24k) + 64 right zeros */
    int total_in;
    int next_m;
    int channel_mode;
    float gain;
    int finished;
} Rs35PolyState;

typedef struct {
    float hist[64];
    float work[368];
    int total_in;
    int next_m;
    int channel_mode;
    float gain;
    int finished;
} Rs35SymState;

RS35_API void rs35_init_tables(void);
RS35_API size_t rs35_ref_state_bytes(void);
RS35_API size_t rs35_poly_state_bytes(void);
RS35_API size_t rs35_sym_state_bytes(void);
RS35_API int rs35_block_in_frames(void); /* 240 = 10 ms at 24 kHz */

/* Baseline exact 034 implementation. */
RS35_API void rs35_ref_init(Rs35RefState* s, int channel_mode, float gain);
RS35_API int rs35_ref_push(Rs35RefState* s, const int16_t* stereo_interleaved, int frames,
                           int16_t* out, int max_out);
RS35_API int rs35_ref_finish(Rs35RefState* s, int16_t* out, int max_out);
RS35_API int rs35_ref_resample(const int16_t* stereo_interleaved, int frames,
                               int channel_mode, float gain, int16_t* out, int max_out);

/* Polyphase block-cached (bit-exact output vs ref). */
RS35_API void rs35_poly_init(Rs35PolyState* s, int channel_mode, float gain);
RS35_API int rs35_poly_push(Rs35PolyState* s, const int16_t* stereo_interleaved, int frames,
                            int16_t* out, int max_out);
RS35_API int rs35_poly_finish(Rs35PolyState* s, int16_t* out, int max_out);
RS35_API int rs35_poly_resample(const int16_t* stereo_interleaved, int frames,
                                int channel_mode, float gain, int16_t* out, int max_out);

/* Polyphase + symmetric folding. */
RS35_API void rs35_sym_init(Rs35SymState* s, int channel_mode, float gain);
RS35_API int rs35_sym_push(Rs35SymState* s, const int16_t* stereo_interleaved, int frames,
                           int16_t* out, int max_out);
RS35_API int rs35_sym_finish(Rs35SymState* s, int16_t* out, int max_out);
RS35_API int rs35_sym_resample(const int16_t* stereo_interleaved, int frames,
                               int channel_mode, float gain, int16_t* out, int max_out);

#ifdef __cplusplus
}
#endif

#endif
