/* nano_front.h — heart-nano 104k front end in C11 (duration + acoustic -> mel-100).
 *
 * Ported from sanotts 0.5.8 runtime/sanotts/nano.py (NanoWeights._front_plan,
 * duration_forward, acoustic_plan, acoustic_frames) for the shipped
 * heart-nano voice (front_q8.bin, NANO_LOCAL_FEATURES=1).  The decoder is NOT
 * part of this file: mel-100 is the output that nano_dsp_ref.c / the S3 DSP
 * decoder consumes.
 *
 * No dynamic allocation, no global state, no dependency beyond libm.
 * The caller supplies one arena; nano_front_arena_bytes() returns exactly how
 * many bytes it must hold for a given token limit.
 *
 * Typical use:
 *     static nano_front_t g_front;
 *     static uint8_t arena[NANO_FRONT_ARENA_BYTES_256];
 *     nano_front_init(front_q8, 75504, &g_front, arena, sizeof arena);
 *     int frames = 0, dur[256];
 *     nano_front_mel(&g_front, ids, n_ids, mel, max_frames,
 *                    &frames, dur);          -- mel is [frames][100] float32
 *
 * Numerics: every Q8 row is dequantised the way nano.py does it
 * (w = (float)((float)q * row_scale) with a float32 multiply; the residual
 * block's second conv and its bias are additionally folded with the block
 * scale in float64 and rounded back to float32, matching _front_plan()).  The
 * embeddings are folded with float64 accumulation exactly like
 * (pw[:, :hd] @ dur_e.T).astype(float32).
 *
 * The default build (NF_DOT_MODE 3, NF_SILU_MODE 1) accumulates every inner
 * product in float64, adds the bias in float64 and rounds once per affine
 * layer, and uses a correctly rounded tanh: that is the most exact chain this
 * front end allows and it reproduces the shipped numpy reference to
 * max|mel delta| = 9.5e-06 over the 51-case golden set (see REPORT.md).
 *
 * Two compile-time switches trade speed for exactness (they live in
 * nano_front.c and can be set with -D on the build line):
 *   NF_DOT_MODE  3 = float64 accumulators (default, host verification)
 *                0 = float32 sequential, 1 = float32 with fmaf, 2 = float64
 *                    accumulators but bias added in float32
 *   NF_SILU_MODE 1 = (float)tanh((double)h) (default), 0 = CRT tanhf
 * For firmware define NF_DOT_MODE=0 to keep the conv loops in float32;
 * measured max|mel delta| for that build is 1.05e-05 (NF_SILU_MODE 1) or
 * 1.24e-05 (NF_SILU_MODE 0).  numpy's BLAS sums in its own blocked order, so
 * bit-exact equality with the reference is impossible.  Build with
 * -ffp-contract=off so the compiler cannot silently fuse mul+add into an FMA.
 */
#ifndef NANO_FRONT_H
#define NANO_FRONT_H

#include <stddef.h>
#include <stdint.h>

#include "front_layout.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Return codes (0 = success, negative = failure). */
enum {
    NANO_FRONT_OK        = 0,
    NANO_FRONT_ERR_ARG   = -1,  /* NULL pointer or nonsensical argument      */
    NANO_FRONT_ERR_BLOB  = -2,  /* blob size not exactly NF_FRONT_BYTES      */
    NANO_FRONT_ERR_ARENA = -3,  /* arena NULL, misaligned or too small       */
    NANO_FRONT_ERR_IDS   = -4,  /* phoneme id outside [0, NF_VOCAB)          */
    NANO_FRONT_ERR_TOKENS= -5,  /* n_ids < 1 or > token limit of this ctx    */
    NANO_FRONT_ERR_FRAMES= -6   /* summed durations exceed max_frames        */
};

/* One quantised layer: int8 rows [out_ch][n16] in front_q8.bin, one float32
 * scale per output row, one float32 bias per output row.  Only the first
 * in_flat entries of each row are meaningful.  scale/bias point into the
 * caller-provided arena (copied there by init so no float is ever read through
 * an unaligned blob pointer). */
typedef struct {
    const int8_t *w;
    const float  *scale;
    const float  *bias;
    int out_ch;
    int n16;
    int in_flat;
} nano_front_q8_t;

/* A residual block: h = silu(conv(c0, x)); x = x + conv(c1 * c1_scale, h).
 * c1_scale is the per-block float32 "scale" tensor; nano.py folds it into the
 * c1 weights and bias in float64 at plan time, this port folds at use time
 * with identical arithmetic. */
typedef struct {
    nano_front_q8_t c0;
    nano_front_q8_t c1;
    float c1_scale;
} nano_front_block_t;

/* The port keeps the frame stage in chunks of NF_FRAME_CHUNK frames with a
 * NF_FRAME_HALO frame overlap on each side.  A k=3 conv stack of depth 3 has a
 * dependency radius of 3, so a 6-frame halo is a safe superset and matches
 * nano.acoustic_halo_frames().  Columns are independent, so chunking does not
 * change a single rounding: only the halo columns (outside the stored range)
 * see chunk-edge zero padding. */
#define NF_FRAME_CHUNK 64
#define NF_FRAME_HALO  6

/* Layer index enum, generated from the shape table in front_layout.h. */
#define NF_PH_ENUM(name, out, n16, in) NF_##name##_IDX,
enum {
    NF_Q8_LAYERS(NF_PH_ENUM)
    NF_NLAYERS
};
/* Number of floats needed for the per-layer scale+bias copies. */
#define NF_PH_SCALARS(name, out, n16, in) + 2 * (out)
enum {
    NF_LAYER_SCALAR_FLOATS = 0 NF_Q8_LAYERS(NF_PH_SCALARS)
};

/* Internal buffer width: token stages need n+2 columns, the frame stage needs
 * NF_FRAME_CHUNK + 2*NF_FRAME_HALO + 2. */
#define NANO_FRONT_WORK_COLS(tok)                                    \
    (((tok) + 2) > (NF_FRAME_CHUNK + 2 * NF_FRAME_HALO + 2)          \
         ? ((tok) + 2)                                               \
         : (NF_FRAME_CHUNK + 2 * NF_FRAME_HALO + 2))

/* Exact arena bytes for a given token limit, as a compile-time constant. */
#define NANO_FRONT_ARENA_BYTES(tok)                                  \
    (((size_t)(NF_PERSISTENT_FLOATS + NF_LAYER_SCALAR_FLOATS +        \
               2 * NF_AC_HIDDEN * NANO_FRONT_WORK_COLS(tok) +         \
               NF_AC_HIDDEN * (tok)) *                                \
          4u +                                                        \
      (size_t)(tok) * 4u))

/* Convenience: the full 256-token limit (134,552 B) and the longest id
 * sequence observed in user-test-014, 213 tokens (118,384 B). */
#define NANO_FRONT_ARENA_BYTES_256 NANO_FRONT_ARENA_BYTES(256)
#define NANO_FRONT_ARENA_BYTES_213 NANO_FRONT_ARENA_BYTES(213)

/* Control block.  Static layout, no pointers to freed memory.  Host: allocate
 * on the stack or statically.  Firmware: make it a file-scope static (~2 KiB);
 * it must stay alive for as long as the ctx is used.  Fields are public only
 * so that the caller can place the object; treat them as read-only. */
typedef struct nano_front {
    const uint8_t *blob;
    size_t blob_bytes;
    int max_tokens;      /* n_ids limit this ctx was initialised for */
    int work_cols;       /* internal buffer width (tokens+2 or frame chunk) */
    float *persist;      /* NF_PERSISTENT_FLOATS folded parameters */
    nano_front_q8_t q8[NF_NLAYERS];
    nano_front_block_t dur_blocks[NF_DUR_DEPTH];
    nano_front_block_t tok_blocks[NF_AC_TOKEN_DEPTH];
    nano_front_block_t fr_blocks[NF_AC_DEPTH];
    /* folded float32 views (all point into persist) */
    float *dur_emb;   /* [NF_DUR_HIDDEN][NF_VOCAB]  (dur_emb @ embedding) */
    float *tok_emb;   /* [NF_AC_HIDDEN][NF_VOCAB]                         */
    float *dur_feat;  /* [NF_DUR_HIDDEN][3]  column 2 = local feature     */
    float *dur_b;     /* [NF_DUR_HIDDEN]                                   */
    float *tok_feat;  /* [NF_AC_HIDDEN][2]   column 1 = duration_hint     */
    float *tok_b;     /* [NF_AC_HIDDEN]                                    */
    float *fr_tok;    /* [NF_AC_HIDDEN][NF_AC_HIDDEN]                      */
    float *fr_feat;   /* [NF_AC_HIDDEN][3]   column 2 = duration position */
    float *fr_b;      /* [NF_AC_HIDDEN]                                    */
    float *out_w;     /* [NF_MELS][NF_AC_HIDDEN]                           */
    float *out_b;     /* [NF_MELS]                                         */
    /* caller arena scratch */
    float *x0;           /* [NF_AC_HIDDEN][work_cols] */
    float *x1;           /* [NF_AC_HIDDEN][work_cols] */
    float *tokf;         /* [NF_AC_HIDDEN][max_tokens] */
    int32_t *starts;     /* [max_tokens] token start frame */
} nano_front_t;

/* Exact arena size in bytes for a token limit of max_tokens (1..256).
 * The arena must be at least 4-byte aligned (16 recommended). */
size_t nano_front_arena_bytes(int max_tokens);

/* Init.  front_blob must be the 75,504-byte front_q8.bin; bytes must equal
 * NF_FRONT_BYTES.  Returns NANO_FRONT_OK or one of the error codes. */
int nano_front_init(const void *front_blob, size_t bytes, nano_front_t *ctx,
                    void *arena, size_t arena_bytes);
int nano_front_init_ex(const void *front_blob, size_t bytes, nano_front_t *ctx,
                       void *arena, size_t arena_bytes, int max_tokens);

/* Duration student only: writes n_ids integer durations (1..80).  Useful to
 * size the mel buffer before calling nano_front_mel. */
int nano_front_durations(nano_front_t *ctx, const int32_t *ids, int n_ids,
                         int *durations_out);

/* Full front end.  mel_out is frame-major [frames][NF_MELS] float32.
 * durations_out may be NULL.  Returns NANO_FRONT_OK, or
 * NANO_FRONT_ERR_FRAMES when the summed durations do not fit max_frames
 * (durations_out is then still filled in, so the caller can retry). */
int nano_front_mel(nano_front_t *ctx, const int32_t *ids, int n_ids,
                   float *mel_out, int max_frames, int *frames_out,
                   int *durations_out);

/* Render using durations already computed for the same context and IDs. */
int nano_front_mel_with_durations(nano_front_t *ctx, const int32_t *ids, int n_ids,
                                  const int *durations, float *mel_out,
                                  int max_frames, int *frames_out);

#ifdef __cplusplus
}
#endif

#endif /* NANO_FRONT_H */
