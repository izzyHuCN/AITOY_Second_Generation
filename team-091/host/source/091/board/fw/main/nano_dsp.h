/* nano_dsp.h - Heart-Nano harmonic-plus-noise DSP decoder: callable C11 port.
 *
 * Reference implementation (source of truth):
 *   sanotts 0.5.8  sanotts/nano_dsp.py :: nano_dsp.render()
 * Host C reference this port was refactored from (task-5):
 *   voice/port/nano_dsp_ref.c  + voice/port/dsp_weights_layout.h
 * The streaming restructure is bit-identical to nano_dsp_ref.c on the task-5
 * golden utterance (verified: 45,568 of 45,568 samples equal) and within 1.8e-6
 * of the Python reference on 28 golden cases (>= 116 dB SNR; see REPORT.md).
 *
 * CONTRACT
 *   mel   float32 [T][100], frame-major, 1 <= T <= NANO_DSP_MAX_T (task-6 nano_front)
 *   out   float32 mono, exactly (T-1)*256 samples at 24000 Hz
 *   seed  caller supplied; the production seed is 2236265385529901705ULL
 *   The output is the raw decoder voice.  No gain, limiter or normalisation is
 *   applied here: the caller applies the +22.4 dB production gain.
 *
 * PROPERTIES
 *   - no global mutable state (everything lives in the caller's ctx + arena)
 *   - no file I/O, no malloc, no free, no threads, no math beyond libm
 *   - deterministic: same (mel, T, seed) => bit-identical output
 *   - re-entrant: N contexts with N arenas may render concurrently
 *
 * WEIGHTS
 *   The caller passes the 295,688-byte blob voice/port/dsp_weights.bin
 *   (sha256 20ac8d70efafaa7640d1a7a9c73f00c1f9c92c26a5dc8093123c06d6861663fe)
 *   unmodified, 4-byte aligned, little-endian IEEE-754 float32 - i.e. the blob as
 *   exported, memory-mapped from flash/PSRAM is fine.  nano_dsp_init() validates
 *   size, alignment and finiteness; the SHA-256 is the caller's tool-chain check.
 *
 * ARENA
 *   nano_dsp_arena_bytes()        exact bytes for NANO_DSP_MAX_T = 1200 frames
 *   nano_dsp_arena_bytes_for(T)   exact bytes for T frames (T < 1 is treated as 1)
 *   init() derives the usable frame capacity from arena_bytes, so a product that
 *   never exceeds T frames can pass the smaller arena; render() then rejects
 *   T above that capacity.  Region-by-region layout is in REPORT.md.
 */
#ifndef NANO_DSP_H
#define NANO_DSP_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define NANO_DSP_SR             24000
#define NANO_DSP_HOP            256
#define NANO_DSP_MEL_BINS       100
#define NANO_DSP_MAX_T          1200
#define NANO_DSP_WEIGHTS_BYTES  295688

/* Single-precision wavetable A/B switch. 0 = shipped double table, 1 = f32. */
#ifndef NANO_DSP_WT_FLOAT
#define NANO_DSP_WT_FLOAT 0
#endif
#if NANO_DSP_WT_FLOAT
typedef float nd_wt_t;
#else
typedef double nd_wt_t;
#endif

/* Control-network / frame-parameter A/B switch. 0 = double, 1 = f32. */
#ifndef NANO_DSP_CTRL_FLOAT
#define NANO_DSP_CTRL_FLOAT 0
#endif
#if NANO_DSP_CTRL_FLOAT
typedef float nd_ctrl_t;
#else
typedef double nd_ctrl_t;
#endif

/* R8 optimisation A/B switches.  0 = R7 behaviour (bit-identical output).
 * 1 = enable the single kernel change; each switch is independent. */
#ifndef NANO_DSP_OPT_W_PRE
#define NANO_DSP_OPT_W_PRE 0
#endif
#ifndef NANO_DSP_OPT_IFFT_ROW
#define NANO_DSP_OPT_IFFT_ROW 0
#endif

/* Error codes.  0 = success, every failure is a distinct negative value. */
#define NANO_DSP_OK           0
#define NANO_DSP_ERR_ARG     -1   /* NULL pointer or invalid argument          */
#define NANO_DSP_ERR_WEIGHTS -2   /* weights blob size / alignment / contents  */
#define NANO_DSP_ERR_ARENA   -3   /* arena smaller than the fixed region       */
#define NANO_DSP_ERR_T       -4   /* T outside [1, ctx->max_t]                 */
#define NANO_DSP_ERR_OUT     -5   /* max_samples < required, or NULL out       */
#define NANO_DSP_ERR_CANCEL  -6   /* progress callback requested cancellation  */

/* Public context.  Fields are internal; place it in .bss/.data or on the heap.
 * Do not read or write them between calls. */
typedef bool (*nano_dsp_progress_cb_t)(void *user);

/* Streaming output hook: called once per 256-sample block, in order.  Return
 * non-zero to abort (render_stream returns NANO_DSP_ERR_CANCEL).  The pointer is
 * only valid for the duration of the call. */
typedef int (*nano_dsp_emit_cb_t)(const float *pcm, int samples, void *user);

typedef struct nano_dsp_profile {
    uint64_t controls_us;
    uint64_t audio_us;
    uint64_t params_us;
    uint64_t params_mpm_us;
    uint64_t params_harm_us;
    uint64_t params_nim_us;
    uint64_t ctrl_in_us;
    uint64_t ctrl_blk_us;
    uint64_t ctrl_head_us;
    uint64_t build_us;
    uint64_t noise_us;
    uint64_t emit_us;
} nano_dsp_profile_t;

typedef struct nano_dsp {
    const unsigned char *w;     /* weights blob (read-only, caller owned)     */
    unsigned char *arena;       /* arena base (caller owned)                  */
    size_t arena_bytes;
    int    max_t;               /* frame capacity derived from arena_bytes    */
    uint32_t magic;             /* NANO_DSP_MAGIC once initialised            */
    double mel_scale;           /* constant of the mel<->Hz mapping           */

    /* Views into the arena. */
    nd_wt_t *sn, *cs;           /* sin/cos wavetable [1024]                   */
    float  *win;                /* periodic Hann [512]                        */
    float  *wnorm;              /* wsquared OLA normaliser [256]              */
    float  *tab[2];             /* two wavetable rows [1027]                  */
    float  *noise[2];           /* two OLA blocks [256]                       */
    float  *fft_re, *fft_im;    /* noise iSTFT [512]                          */
    float  *amp, *th;           /* per-frame harmonic amp/phase [80]          */
    float  *env;                /* per-frame noise envelope [257]             */
    float  *ph;                 /* per-frame minimum-phase spectrum [513]     */
    nd_wt_t *cth, *sth;         /* per-frame cos/sin of th [80]               */
    nd_ctrl_t *t1, *t2;         /* controls temporaries [48] / [96]           */
    nd_ctrl_t *ring;            /* old-x window 6*48                          */
    float *ctrl_fast_weights;  /* optional internal-RAM staging, caller owned */
#if NANO_DSP_OPT_W_PRE
    float  *wpre;               /* input conv weights [tap][bin][channel]     */
#endif
    float  *mpm_t;              /* transposed MPM [bin][band]                 */
    float  *nim_t;              /* transposed NIM [bin][band]                 */
#if NANO_DSP_OPT_IFFT_ROW
    float  *row_re, *row_im;    /* 1024-point iFFT workspace                  */
#endif
    nd_ctrl_t *x, *h;           /* controls activations [T*48] / head [T*66]  */
    nano_dsp_progress_cb_t progress_cb; /* optional cooperative yield/cancel */
    void *progress_user;
    int progress_every;         /* frames between callbacks; 0 disables      */
    nano_dsp_profile_t profile; /* last render timing, see profile_get       */
} nano_dsp_t;

size_t nano_dsp_ctrl_fast_weight_bytes(void);

/* Samples produced for T mel frames: (T-1)*256, or 0 for T < 1. */
size_t nano_dsp_required_samples(int T);

/* Exact arena bytes for NANO_DSP_MAX_T frames (= nano_dsp_arena_bytes_for(1200)). */
size_t nano_dsp_arena_bytes(void);

/* Exact arena bytes for T frames (T < 1 is treated as 1). */
size_t nano_dsp_arena_bytes_for(int T);

/* Bind a weights blob, an arena and a context.  Returns NANO_DSP_OK or a
 * negative error code.  Nothing else in the API may be called before this
 * succeeds.  The weights blob and the arena must outlive the context. */
int nano_dsp_init(const void *weights, size_t bytes,
                  void *arena, size_t arena_bytes,
                  nano_dsp_t *ctx);

/* Optional cooperative hook.  Called every progress_every frames while
 * controls/audio render; return false to abort with NANO_DSP_ERR_CANCEL.
 * The callback runs in the renderer's task and may yield. */
void nano_dsp_set_progress(nano_dsp_t *ctx, nano_dsp_progress_cb_t cb,
                           void *user, int every_frames);

/* Diagnostic A/B only: 1 = compute phase bins on demand per harmonic,
 * 0 = precompute all 513 bins (default).  The on-demand path is bit-identical
 * for every bin it writes; bins no harmonic reaches are left untouched. */
void nano_dsp_set_phase_per_frame(int on);

/* Diagnostic A/B only: 1 = read MPM/NIM as transposed [bin][band] copies,
 * 0 = read the original [band][bin] blob.  Both orders accumulate b ascending,
 * so the transposed arm is bit-identical. */
void nano_dsp_set_transpose(int on);

/* Copy the timing counters accumulated by the last nano_dsp_render(). */
void nano_dsp_profile_get(const nano_dsp_t *ctx, nano_dsp_profile_t *out);

/* Render one whole utterance: mel [T][100] float32 -> out float32.
 * out must hold >= nano_dsp_required_samples(T) samples; for T == 1 it may be
 * NULL.  Returns NANO_DSP_OK or a negative error code (output untouched on a
 * parameter error; on success exactly nano_dsp_required_samples(T) samples are
 * written). */
int nano_dsp_render(nano_dsp_t *ctx, const float *mel, int T,
                    uint64_t seed, float *out, int max_samples);

/* Streaming render: same contract and numerics as nano_dsp_render(), but each
 * completed 256-sample block is delivered to cb as soon as it is ready instead
 * of filling one big output buffer.  out/max_samples are not used.  The final
 * block is emitted with samples == 256; T == 1 emits nothing and returns OK. */
int nano_dsp_render_stream(nano_dsp_t *ctx, const float *mel, int T,
                           uint64_t seed, nano_dsp_emit_cb_t cb, void *user);

#ifdef __cplusplus
}
#endif
#endif /* NANO_DSP_H */
