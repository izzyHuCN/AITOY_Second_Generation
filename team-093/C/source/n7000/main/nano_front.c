/* nano_front.c — heart-nano 104k front end (duration + acoustic -> mel-100).
 *
 * C11 port of the numeric path the shipped voice actually runs:
 *   NanoWeights._front_plan  -> nf_fold()/init
 *   duration_forward         -> nf_duration()
 *   acoustic_plan            -> nf_tokens() + nf_frames() bookkeeping
 *   acoustic_frames(0, T)    -> nf_frames()
 * All rules are the local (NANO_LOCAL_FEATURES=1) ones: no token position ramp,
 * no frame position ramp, no length hint, duration_hint = log1p(dur)/log1p(80).
 *
 * No allocation, no globals, no I/O.  Only libm (tanhf, expf, nearbyintf,
 * log1pf, fmaxf) is required.
 */
#include "nano_front.h"

#include <math.h>
#include <stdint.h>
#include <string.h>

#if NF_LOCAL_FEATURES != 1
#error "nano_front.c implements the local (NANO_LOCAL_FEATURES=1) front end only"
#endif

/* Largest in_flat in the blob is 93 (31 channels x k=3). */
#define NF_MAX_IN_FLAT 128

/* ------------------------------------------------------------------ *
 *  Dot-product policy.
 *
 *  numpy evaluates every matmul through BLAS, whose summation order and FMA
 *  usage inside a dot product are not observable from Python.  No C
 *  implementation can reproduce those bits; this switch selects which
 *  order/rounding the port uses.  All three were measured against the shipped
 *  runtime on the 51-case golden set (see REPORT.md):
 *    0: separate float32 multiply and add, channel-major/kernel-minor order
 *    1: fused multiply-add (fmaf), same order
 *    2: float64 accumulator, rounded once to float32
 *  The default is the one with the smallest measured maximum deviation.
 *
 *  NF_DOT_MODE 0/1 are only reproducible when the compiler does not contract
 *  mul+add on its own: build with -ffp-contract=off.  Mode 1 is explicit fmaf
 *  and is therefore immune to that flag, but can be a libm call on targets
 *  without an FMA instruction.
 * ------------------------------------------------------------------ */
/* Defaults are the host-verification configuration: exact double inner
 * products with one float rounding per affine layer (NF_DOT_MODE 3) and a
 * correctly rounded tanh (NF_SILU_MODE 1).  That chain reproduces the shipped
 * numpy reference to max|mel delta| = 9.5e-06 over the 51-case golden set.
 *
 * For firmware, define NF_DOT_MODE=0 (and optionally NF_SILU_MODE=0): it keeps
 * everything in float32 and avoids soft-double on parts without a DP FPU.
 * That build's numbers are in REPORT.md (max|mel delta| 1.05e-05 with
 * NF_SILU_MODE=1, 1.24e-05 with NF_SILU_MODE=0). */
#ifndef NF_DOT_MODE
#define NF_DOT_MODE 3
#endif

#if NF_DOT_MODE == 0
typedef float nf_acc_t;
#define NF_ACC_ZERO 0.0f
#define NF_MAC(a, b, acc) ((acc) + (a) * (b))
#define NF_ACC_FIN(acc) (acc)
#elif NF_DOT_MODE == 1
typedef float nf_acc_t;
#define NF_ACC_ZERO 0.0f
#define NF_MAC(a, b, acc) fmaf((a), (b), (acc))
#define NF_ACC_FIN(acc) (acc)
#elif NF_DOT_MODE == 2
typedef double nf_acc_t;
#define NF_ACC_ZERO 0.0
#define NF_MAC(a, b, acc) ((acc) + (double)(a) * (double)(b))
#define NF_ACC_FIN(acc) ((float)(acc))
#elif NF_DOT_MODE == 3
/* Exact inner product, single rounding per affine layer: the bias is added in
 * double before the one float conversion (an "ideal arithmetic" chain). */
typedef double nf_acc_t;
#define NF_ACC_ZERO 0.0
#define NF_MAC(a, b, acc) ((acc) + (double)(a) * (double)(b))
#define NF_ACC_FIN(acc) ((float)(acc))
#define NF_ACC_FIN_B(acc, b) ((float)((acc) + (double)(b)))
#else
#error "NF_DOT_MODE must be 0, 1, 2 or 3"
#endif

#ifndef NF_ACC_FIN_B
#define NF_ACC_FIN_B(acc, b) (NF_ACC_FIN(acc) + (b))
#endif

/* ------------------------------------------------------------------ *
 *  Layout table (generated from front_layout.h, so offsets and shapes can
 *  never drift from the blob description).
 * ------------------------------------------------------------------ */
typedef struct {
    const char *name;
    uint32_t off_w;
    uint32_t off_s;
    uint32_t off_b;
    int out_ch;
    int n16;
    int in_flat;
} nf_desc;

#define NF_DESC_ROW(name, out, n16, in)                              \
    {                                                                \
        #name, NF_OFF_##name##_W8, NF_OFF_##name##_SCALE,            \
            NF_OFF_##name##_BIAS, out, n16, in                       \
    },
static const nf_desc nf_descs[NF_NLAYERS] = {NF_Q8_LAYERS(NF_DESC_ROW)};

/* Build-time shape guards: the stages below hard-code these kernels. */
typedef char nf_assert_kernel3[(NF_DUR_KERNEL == 3 && NF_AC_KERNEL == 3) ? 1 : -1];
typedef char nf_assert_dur_proj[(NF_N16_DUR_PROJ >= NF_DUR_HIDDEN + 3) ? 1 : -1];

/* A residual block is a pair of adjacent layers in the table. */
static void nf_block(nano_front_block_t *b, const nano_front_q8_t *pair, float scale)
{
    b->c0 = pair[0];
    b->c1 = pair[1];
    b->c1_scale = scale;
}

/* ------------------------------------------------------------------ *
 *  little-endian readers (the blob is a little-endian dump)
 * ------------------------------------------------------------------ */
static uint32_t nf_rd_u32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) |
           ((uint32_t)p[3] << 24);
}

static float nf_rd_f32(const uint8_t *p)
{
    uint32_t u = nf_rd_u32(p);
    float f;
    memcpy(&f, &u, sizeof f);
    return f;
}

/* ------------------------------------------------------------------ *
 *  numeric building blocks (each mirrors one line of nano.py)
 * ------------------------------------------------------------------ */

/* _silu_tanh(): x*0.5 -> tanh -> +1 -> *x -> *0.5, each step rounded to f32.
 *
 * NF_SILU_MODE selects how the tanh is evaluated.  The shipped runtime calls
 * numpy's float32 tanh, which is neither the CRT's tanhf nor a correctly
 * rounded tanh (see REPORT.md): 0 = CRT tanhf, 1 = double tanh rounded once.
 */
#ifndef NF_SILU_MODE
#define NF_SILU_MODE 1
#endif

static float nf_silu(float v)
{
    float h = v * 0.5f;
#if NF_SILU_MODE == 0
    h = tanhf(h);
#elif NF_SILU_MODE == 1
    h = (float)tanh((double)h);
#else
#error "NF_SILU_MODE must be 0 or 1"
#endif
    h = h + 1.0f;
    h = h * v;
    h = h * 0.5f;
    return h;
}

/* Row o of a Q8 layer, dequantised exactly like Q8Layer:
 *   w = (float)((float)q * scale[o])
 * folded != 0 additionally applies the block scale the way _front_plan does:
 *   (float)((double)w * (double)block_scale)
 */
static void nf_row(const nano_front_q8_t *L, int o, int folded, float mul, float *dst)
{
    const int8_t *q = L->w + (size_t)o * (size_t)L->n16;
    const float s = L->scale[o];
    int i;
    if (!folded) {
        for (i = 0; i < L->in_flat; i++) dst[i] = (float)((float)q[i] * s);
    } else {
        for (i = 0; i < L->in_flat; i++) {
            const float w = (float)((float)q[i] * s);
            dst[i] = (float)((double)w * (double)mul);
        }
    }
}

static float nf_bias(const nano_front_q8_t *L, int o, int folded, float mul)
{
    return folded ? (float)((double)L->bias[o] * (double)mul) : L->bias[o];
}

/* y[o][t+1] = sum_{c,k} w[o][c*K+k] * x[c][t+k] + b[o], t in [0,ncols).
 *
 * x and y are scratch buffers with one zero column before the data (index 0)
 * and one after it (index ncols+1): that is exactly conv1d's zero padding, and
 * the +1 shift keeps both buffers in the same coordinate system.  Row order
 * c*K+k ascending matches the gathered view nano.py feeds to its matmul. */
static void nf_conv(float *x, int ch, int ld, int ncols, const nano_front_q8_t *L,
                    int folded, float mul, float *y, int yld, int with_silu,
                    int kernel)
{
    float row[NF_MAX_IN_FLAT];
    int o, t, c, k;

    for (c = 0; c < ch; c++) {
        x[(size_t)c * ld + 0] = 0.0f;
        x[(size_t)c * ld + ncols + 1] = 0.0f;
    }
    for (o = 0; o < ch; o++) {
        const float b = nf_bias(L, o, folded, mul);
        float *yo = y + (size_t)o * (size_t)yld + 1;
        nf_row(L, o, folded, mul, row);
        for (t = 0; t < ncols; t++) {
            nf_acc_t acc = NF_ACC_ZERO;
            for (c = 0; c < ch; c++) {
                const float *xs = x + (size_t)c * ld + t;
                const float *wr = row + c * kernel;
                for (k = 0; k < kernel; k++) acc = NF_MAC(wr[k], xs[k], acc);
            }
            {
                const float v = NF_ACC_FIN_B(acc, b);
                yo[t] = with_silu ? nf_silu(v) : v;
            }
        }
    }
}

/* x[o][t+1] = x[o][t+1] + (sum_{c,k} w[o][c*K+k] * h[c][t+k] + b[o])
 * (the residual "x + c1(h)" step; h is zero padded like nf_conv's input). */
static void nf_conv_add(float *x, int ch, int ld, int ncols, float *h, int hld,
                        const nano_front_q8_t *L, int folded, float mul,
                        int kernel)
{
    float row[NF_MAX_IN_FLAT];
    int o, t, c, k;

    for (c = 0; c < ch; c++) {
        h[(size_t)c * hld + 0] = 0.0f;
        h[(size_t)c * hld + ncols + 1] = 0.0f;
    }
    for (o = 0; o < ch; o++) {
        const float b = nf_bias(L, o, folded, mul);
        float *xo = x + (size_t)o * ld + 1;
        nf_row(L, o, folded, mul, row);
        for (t = 0; t < ncols; t++) {
            nf_acc_t acc = NF_ACC_ZERO;
            for (c = 0; c < ch; c++) {
                const float *hs = h + (size_t)c * hld + t;
                const float *wr = row + c * kernel;
                for (k = 0; k < kernel; k++) acc = NF_MAC(wr[k], hs[k], acc);
            }
            xo[t] = xo[t] + NF_ACC_FIN_B(acc, b);
        }
    }
}

/* _residual_stack(): three (x + scale-conv(silu(conv(x)))) blocks. */
static void nf_stack(float *x, float *h, int ch, int ld, int ncols,
                     const nano_front_block_t *blocks, int depth, int kernel)
{
    int i;
    for (i = 0; i < depth; i++) {
        const nano_front_block_t *blk = &blocks[i];
        nf_conv(x, ch, ld, ncols, &blk->c0, 0, 0.0f, h, ld, 1, kernel);
        nf_conv_add(x, ch, ld, ncols, h, ld, &blk->c1, 1, blk->c1_scale, kernel);
    }
}

/* y[o][tbase+t] = sum_c w[o][c] * x[c][t+1] + b[o]  (a k=1 projection). */
static void nf_project(const float *x, int ch, int ld, int ncols, const float *w,
                       const float *b, int out_ch, float *y, int yld, int tbase)
{
    int o, t, c;
    for (t = 0; t < ncols; t++) {
        const float *xs = x + t + 1;
        for (o = 0; o < out_ch; o++) {
            const float *wr = w + (size_t)o * ch;
            nf_acc_t acc = NF_ACC_ZERO;
            for (c = 0; c < ch; c++) acc = NF_MAC(wr[c], xs[(size_t)c * ld], acc);
            y[(size_t)o * yld + tbase + t] = NF_ACC_FIN_B(acc, b[o]);
        }
    }
}

/* ------------------------------------------------------------------ *
 *  _FrontPlan: fold the projection layers into the persistent arena.
 * ------------------------------------------------------------------ */
static int nf_fold(nano_front_t *ctx)
{
    const uint8_t *blob = ctx->blob;
    const nano_front_q8_t *dur_proj = &ctx->q8[NF_DUR_PROJ_IDX];
    const nano_front_q8_t *tok_proj = &ctx->q8[NF_AC_TPROJ_IDX];
    const nano_front_q8_t *fr_proj = &ctx->q8[NF_AC_FPROJ_IDX];
    const nano_front_q8_t *ac_out = &ctx->q8[NF_AC_OUT_IDX];
    float *p = ctx->persist;
    float row[NF_MAX_IN_FLAT];
    int o, a, j;

    ctx->dur_emb = p;
    p += (size_t)NF_DUR_HIDDEN * NF_VOCAB;
    ctx->tok_emb = p;
    p += (size_t)NF_AC_HIDDEN * NF_VOCAB;
    ctx->dur_feat = p;
    p += (size_t)NF_DUR_HIDDEN * 3;
    ctx->dur_b = p;
    p += NF_DUR_HIDDEN;
    ctx->tok_feat = p;
    p += (size_t)NF_AC_HIDDEN * 2;
    ctx->tok_b = p;
    p += NF_AC_HIDDEN;
    ctx->fr_tok = p;
    p += (size_t)NF_AC_HIDDEN * NF_AC_HIDDEN;
    ctx->fr_feat = p;
    p += (size_t)NF_AC_HIDDEN * 3;
    ctx->fr_b = p;
    p += NF_AC_HIDDEN;
    ctx->out_w = p;
    p += (size_t)NF_MELS * NF_AC_HIDDEN;
    ctx->out_b = p;
    p += NF_MELS;
    if ((size_t)(p - ctx->persist) != (size_t)NF_PERSISTENT_FLOATS) return NANO_FRONT_ERR_BLOB;

    /* dur_emb = (proj.weight[:, :hd] @ dur_emb_table.T).astype(f32): the
     * matmul runs in float64 in _FrontPlan, so accumulate in double. */
    for (o = 0; o < NF_DUR_HIDDEN; o++) {
        nf_row(dur_proj, o, 0, 0.0f, row);
        for (j = 0; j < NF_VOCAB; j++) {
            const uint8_t *e = blob + NF_OFF_DUR_EMB_F32 + 4u * (size_t)(j * NF_DUR_HIDDEN);
            double acc = 0.0;
            for (a = 0; a < NF_DUR_HIDDEN; a++)
                acc += (double)row[a] * (double)nf_rd_f32(e + 4u * (size_t)a);
            ctx->dur_emb[(size_t)o * NF_VOCAB + j] = (float)acc;
        }
        /* dur_feat is the projection's extra column 2 (local feature), f32. */
        ctx->dur_feat[(size_t)o * 3 + 0] = row[NF_DUR_HIDDEN + 0];
        ctx->dur_feat[(size_t)o * 3 + 1] = row[NF_DUR_HIDDEN + 1];
        ctx->dur_feat[(size_t)o * 3 + 2] = row[NF_DUR_HIDDEN + 2];
        ctx->dur_b[o] = dur_proj->bias[o];
    }
    for (o = 0; o < NF_AC_HIDDEN; o++) {
        nf_row(tok_proj, o, 0, 0.0f, row);
        for (j = 0; j < NF_VOCAB; j++) {
            const uint8_t *e = blob + NF_OFF_AC_EMB_F32 + 4u * (size_t)(j * NF_AC_HIDDEN);
            double acc = 0.0;
            for (a = 0; a < NF_AC_HIDDEN; a++)
                acc += (double)row[a] * (double)nf_rd_f32(e + 4u * (size_t)a);
            ctx->tok_emb[(size_t)o * NF_VOCAB + j] = (float)acc;
        }
        ctx->tok_feat[(size_t)o * 2 + 0] = row[NF_AC_HIDDEN + 0];
        ctx->tok_feat[(size_t)o * 2 + 1] = row[NF_AC_HIDDEN + 1];
        ctx->tok_b[o] = tok_proj->bias[o];
    }
    for (o = 0; o < NF_AC_HIDDEN; o++) {
        nf_row(fr_proj, o, 0, 0.0f, row);
        for (a = 0; a < NF_AC_HIDDEN; a++)
            ctx->fr_tok[(size_t)o * NF_AC_HIDDEN + a] = row[a];
        for (a = 0; a < 3; a++)
            ctx->fr_feat[(size_t)o * 3 + a] = row[NF_AC_HIDDEN + a];
        ctx->fr_b[o] = fr_proj->bias[o];
    }
    for (o = 0; o < NF_MELS; o++) {
        nf_row(ac_out, o, 0, 0.0f, row);
        for (a = 0; a < NF_AC_HIDDEN; a++)
            ctx->out_w[(size_t)o * NF_AC_HIDDEN + a] = row[a];
        ctx->out_b[o] = ac_out->bias[o];
    }
    return NANO_FRONT_OK;
}

/* ------------------------------------------------------------------ *
 *  stages
 * ------------------------------------------------------------------ */
static int nf_check_ids(const nano_front_t *ctx, const int32_t *ids, int n)
{
    int i;
    if (n < 1) return NANO_FRONT_ERR_ARG;
    if (n > ctx->max_tokens) return NANO_FRONT_ERR_TOKENS;
    for (i = 0; i < n; i++)
        if (ids[i] < 0 || ids[i] >= NF_VOCAB) return NANO_FRONT_ERR_IDS;
    return NANO_FRONT_OK;
}

/* duration_forward(): per token integer duration 1..80. */
static void nf_duration(nano_front_t *ctx, const int32_t *ids, int n, int32_t *dur)
{
    const int ch = NF_DUR_HIDDEN;
    const int ld = ctx->work_cols;
    float *x = ctx->x0;
    float *h = ctx->x1;
    float row[NF_MAX_IN_FLAT];
    const float db = ctx->q8[NF_DUR_OUT_IDX].bias[0];
    int t, o;

    for (t = 0; t < n; t++) {
        const int32_t id = ids[t];
        for (o = 0; o < ch; o++) {
            /* x = dur_emb[:, ids]; x += dur_feat[:, 2:3] + dur_b  (local only) */
            const float cst = ctx->dur_feat[(size_t)o * 3 + 2] + ctx->dur_b[o];
            x[(size_t)o * ld + t + 1] =
                ctx->dur_emb[(size_t)o * NF_VOCAB + id] + cst;
        }
    }
    nf_stack(x, h, ch, ld, n, ctx->dur_blocks, NF_DUR_DEPTH, NF_DUR_KERNEL);

    nf_row(&ctx->q8[NF_DUR_OUT_IDX], 0, 0, 0.0f, row);
    for (t = 0; t < n; t++) {
        nf_acc_t acc = NF_ACC_ZERO;
        for (o = 0; o < ch; o++) acc = NF_MAC(row[o], x[(size_t)o * ld + t + 1], acc);
        {
            const float v = NF_ACC_FIN_B(acc, db);   /* log_d */
            float e = expf(v);
            e = fmaxf(e, 1.0f);                     /* np.maximum(exp, 1.0) */
            e = nearbyintf(e);                      /* np.round == half-to-even */
            if (!(e >= 1.0f)) dur[t] = 1;           /* NaN or below 1 */
            else if (e > (float)NF_DUR_MAX_DURATION) dur[t] = NF_DUR_MAX_DURATION;
            else dur[t] = (int32_t)e;
        }
    }
}

/* acoustic_plan() for local voices: token stage + per-frame token vectors. */
static void nf_tokens(nano_front_t *ctx, const int32_t *ids, int n,
                      const int32_t *dur, float *tokf)
{
    const int ch = NF_AC_HIDDEN;
    const int ld = ctx->work_cols;
    const double denom = log1p(80.0);   /* np.log1p(np.float64(80.0)) */
    float *x = ctx->x0;
    float *h = ctx->x1;
    int t, o;

    for (t = 0; t < n; t++) {
        const int32_t id = ids[t];
        /* duration_hint = (log1p(dur_f32) / log1p(80.0)).astype(f32):
         * float32 log1p, float64 division, final float32 rounding. */
        const float hint = (float)((double)log1pf((float)dur[t]) / denom);
        for (o = 0; o < ch; o++) {
            float v = ctx->tok_emb[(size_t)o * NF_VOCAB + id];
            v = v + ctx->tok_feat[(size_t)o * 2 + 1] * hint;   /* local: no ramp */
            v = v + ctx->tok_b[o];
            x[(size_t)o * ld + t + 1] = v;
        }
    }
    nf_stack(x, h, ch, ld, n, ctx->tok_blocks, NF_AC_TOKEN_DEPTH, NF_AC_KERNEL);
    nf_project(x, ch, ld, n, ctx->fr_tok, ctx->fr_b, ch, tokf, n, 0);
}

/* acoustic_frames(0, T): frame features + frame blocks + mel projection.
 * Runs in NF_FRAME_CHUNK chunks with a NF_FRAME_HALO overlap; columns are
 * independent so the stored frames are bit-identical to one whole pass. */
static void nf_frames(nano_front_t *ctx, const int32_t *dur, int n, int frames,
                      float *mel)
{
    const int ch = NF_AC_HIDDEN;
    const int ld = ctx->work_cols;
    float *x = ctx->x0;
    float *h = ctx->x1;
    int32_t start = 0;
    int i, lo;

    for (i = 0; i < n; i++) {
        ctx->starts[i] = start;
        start += dur[i];
    }

    for (lo = 0; lo < frames; lo += NF_FRAME_CHUNK) {
        int hi = lo + NF_FRAME_CHUNK;
        int alo, ahi, ncols, t, o, c, tok;

        if (hi > frames) hi = frames;
        alo = lo - NF_FRAME_HALO;
        if (alo < 0) alo = 0;
        ahi = hi + NF_FRAME_HALO;
        if (ahi > frames) ahi = frames;
        ncols = ahi - alo;

        /* x[c][t] = token_f[c][frame_token[t]] + fr_feat[c][2] * duration_pos */
        tok = 0;
        for (t = alo; t < ahi; t++) {
            int32_t within, span;
            float dpos;
            int32_t ft;
            while (tok + 1 < n && ctx->starts[tok + 1] <= t) tok++;
            ft = tok;
            within = t - ctx->starts[ft];
            span = dur[ft] - 1;
            dpos = (span > 0) ? (float)within / (float)span : 0.0f;
            for (o = 0; o < ch; o++) {
                const float tf = ctx->tokf[(size_t)o * n + ft];
                const float feat = ctx->fr_feat[(size_t)o * 3 + 2] * dpos;
                x[(size_t)o * ld + (t - alo) + 1] = tf + feat;
            }
        }

        nf_stack(x, h, ch, ld, ncols, ctx->fr_blocks, NF_AC_DEPTH, NF_AC_KERNEL);

        for (t = lo; t < hi; t++) {
            const float *xs = x + (t - alo) + 1;
            float *dst = mel + (size_t)t * NF_MELS;
            for (o = 0; o < NF_MELS; o++) {
                const float *wr = ctx->out_w + (size_t)o * ch;
                nf_acc_t acc = NF_ACC_ZERO;
                for (c = 0; c < ch; c++)
                    acc = NF_MAC(wr[c], xs[(size_t)c * ld], acc);
                dst[o] = NF_ACC_FIN_B(acc, ctx->out_b[o]);
            }
        }
    }
}

/* ------------------------------------------------------------------ *
 *  public API
 * ------------------------------------------------------------------ */
size_t nano_front_arena_bytes(int max_tokens)
{
    if (max_tokens < 1) max_tokens = 1;
    if (max_tokens > NF_DUR_MAX_TOKENS) max_tokens = NF_DUR_MAX_TOKENS;
    return (size_t)NANO_FRONT_ARENA_BYTES(max_tokens);
}

int nano_front_init(const void *front_blob, size_t bytes, nano_front_t *ctx,
                    void *arena, size_t arena_bytes)
{
    return nano_front_init_ex(front_blob, bytes, ctx, arena, arena_bytes,
                              NF_DUR_MAX_TOKENS);
}

int nano_front_init_ex(const void *front_blob, size_t bytes, nano_front_t *ctx,
                       void *arena, size_t arena_bytes, int max_tokens)
{
    const uint8_t *blob = (const uint8_t *)front_blob;
    float *scal;
    float *q;
    int i, j;

    if (front_blob == NULL || ctx == NULL || arena == NULL)
        return NANO_FRONT_ERR_ARG;
    if (bytes != (size_t)NF_FRONT_BYTES) return NANO_FRONT_ERR_BLOB;
    if (max_tokens < 1 || max_tokens > NF_DUR_MAX_TOKENS)
        return NANO_FRONT_ERR_ARG;
    if (((uintptr_t)arena & 3u) != 0u) return NANO_FRONT_ERR_ARENA;
    if (arena_bytes < nano_front_arena_bytes(max_tokens))
        return NANO_FRONT_ERR_ARENA;

    memset(ctx, 0, sizeof *ctx);
    ctx->blob = blob;
    ctx->blob_bytes = bytes;
    ctx->max_tokens = max_tokens;
    ctx->work_cols = (int)NANO_FRONT_WORK_COLS(max_tokens);
    ctx->persist = (float *)arena;

    /* descriptors + per-layer scale/bias copies (all floats live in the arena,
     * so the blob is only ever read byte-wise or as int8 rows). */
    scal = ctx->persist + NF_PERSISTENT_FLOATS;
    for (i = 0; i < NF_NLAYERS; i++) {
        const nf_desc *d = &nf_descs[i];
        nano_front_q8_t *L = &ctx->q8[i];
        if (d->n16 < d->in_flat) return NANO_FRONT_ERR_BLOB;
        if ((d->off_s & 3u) != 0u || (d->off_b & 3u) != 0u) return NANO_FRONT_ERR_BLOB;
        if ((uint64_t)d->off_w + (uint64_t)d->out_ch * (uint64_t)d->n16 >
            (uint64_t)NF_FRONT_BYTES) return NANO_FRONT_ERR_BLOB;
        if ((uint64_t)d->off_b + 4u * (uint64_t)d->out_ch > (uint64_t)NF_FRONT_BYTES)
            return NANO_FRONT_ERR_BLOB;
        L->w = (const int8_t *)(const void *)(blob + d->off_w);
        L->out_ch = d->out_ch;
        L->n16 = d->n16;
        L->in_flat = d->in_flat;
        L->scale = scal;
        L->bias = scal + d->out_ch;
        for (j = 0; j < d->out_ch; j++) {
            scal[j] = nf_rd_f32(blob + d->off_s + 4u * (uint32_t)j);
            scal[d->out_ch + j] = nf_rd_f32(blob + d->off_b + 4u * (uint32_t)j);
        }
        scal += 2 * d->out_ch;
    }
    if ((size_t)(scal - ctx->persist) !=
        (size_t)(NF_PERSISTENT_FLOATS + NF_LAYER_SCALAR_FLOATS))
        return NANO_FRONT_ERR_BLOB;

    /* stage shapes must match what the stages above hard-code */
    for (i = 0; i < NF_NLAYERS; i++) {
        const nano_front_q8_t *L = &ctx->q8[i];
        if (L->n16 < L->in_flat) return NANO_FRONT_ERR_BLOB;
        if (i == NF_DUR_PROJ_IDX || i == NF_AC_TPROJ_IDX || i == NF_AC_FPROJ_IDX) {
            const int ch = (i == NF_DUR_PROJ_IDX) ? NF_DUR_HIDDEN : NF_AC_HIDDEN;
            if (L->out_ch != ch || L->in_flat != ch + (i == NF_AC_TPROJ_IDX ? 2 : 3))
                return NANO_FRONT_ERR_BLOB;
        } else if (i == NF_DUR_OUT_IDX) {
            if (L->out_ch != 1 || L->in_flat != NF_DUR_HIDDEN) return NANO_FRONT_ERR_BLOB;
        } else if (i == NF_AC_OUT_IDX) {
            if (L->out_ch != NF_MELS || L->in_flat != NF_AC_HIDDEN) return NANO_FRONT_ERR_BLOB;
        } else {
            const int is_dur = (i >= NF_DUR_B0_C0_IDX && i <= NF_DUR_B2_C1_IDX);
            const int ch = is_dur ? NF_DUR_HIDDEN : NF_AC_HIDDEN;
            const int k = is_dur ? NF_DUR_KERNEL : NF_AC_KERNEL;
            if (L->out_ch != ch || L->in_flat != ch * k) return NANO_FRONT_ERR_BLOB;
        }
    }

    nf_block(&ctx->dur_blocks[0], &ctx->q8[NF_DUR_B0_C0_IDX],
             nf_rd_f32(blob + NF_OFF_DUR_B0_SCALE_F32));
    nf_block(&ctx->dur_blocks[1], &ctx->q8[NF_DUR_B1_C0_IDX],
             nf_rd_f32(blob + NF_OFF_DUR_B1_SCALE_F32));
    nf_block(&ctx->dur_blocks[2], &ctx->q8[NF_DUR_B2_C0_IDX],
             nf_rd_f32(blob + NF_OFF_DUR_B2_SCALE_F32));
    nf_block(&ctx->tok_blocks[0], &ctx->q8[NF_AC_TB0_C0_IDX],
             nf_rd_f32(blob + NF_OFF_AC_TB0_SCALE_F32));
    nf_block(&ctx->tok_blocks[1], &ctx->q8[NF_AC_TB1_C0_IDX],
             nf_rd_f32(blob + NF_OFF_AC_TB1_SCALE_F32));
    nf_block(&ctx->tok_blocks[2], &ctx->q8[NF_AC_TB2_C0_IDX],
             nf_rd_f32(blob + NF_OFF_AC_TB2_SCALE_F32));
    nf_block(&ctx->fr_blocks[0], &ctx->q8[NF_AC_FB0_C0_IDX],
             nf_rd_f32(blob + NF_OFF_AC_FB0_SCALE_F32));
    nf_block(&ctx->fr_blocks[1], &ctx->q8[NF_AC_FB1_C0_IDX],
             nf_rd_f32(blob + NF_OFF_AC_FB1_SCALE_F32));
    nf_block(&ctx->fr_blocks[2], &ctx->q8[NF_AC_FB2_C0_IDX],
             nf_rd_f32(blob + NF_OFF_AC_FB2_SCALE_F32));

    i = nf_fold(ctx);
    if (i != NANO_FRONT_OK) return i;

    q = ctx->persist + NF_PERSISTENT_FLOATS + NF_LAYER_SCALAR_FLOATS;
    ctx->x0 = q;
    q += (size_t)NF_AC_HIDDEN * (size_t)ctx->work_cols;
    ctx->x1 = q;
    q += (size_t)NF_AC_HIDDEN * (size_t)ctx->work_cols;
    ctx->tokf = q;
    q += (size_t)NF_AC_HIDDEN * (size_t)max_tokens;
    ctx->starts = (int32_t *)(void *)q;
    if ((size_t)(q - ctx->persist) * 4u + (size_t)max_tokens * 4u !=
        nano_front_arena_bytes(max_tokens))
        return NANO_FRONT_ERR_ARENA;
    return NANO_FRONT_OK;
}

int nano_front_durations(nano_front_t *ctx, const int32_t *ids, int n_ids,
                         int *durations_out)
{
    int32_t dur[NF_DUR_MAX_TOKENS];
    int i, rc;
    if (ctx == NULL || ids == NULL || durations_out == NULL)
        return NANO_FRONT_ERR_ARG;
    rc = nf_check_ids(ctx, ids, n_ids);
    if (rc != NANO_FRONT_OK) return rc;
    nf_duration(ctx, ids, n_ids, dur);
    for (i = 0; i < n_ids; i++) durations_out[i] = (int)dur[i];
    return NANO_FRONT_OK;
}

int nano_front_mel_with_durations(nano_front_t *ctx, const int32_t *ids, int n_ids,
                                  const int *durations, float *mel_out,
                                  int max_frames, int *frames_out)
{
    if (!ctx || !ids || !durations || !mel_out || !frames_out || max_frames < 1)
        return NANO_FRONT_ERR_ARG;
    const int rc = nf_check_ids(ctx, ids, n_ids);
    if (rc != NANO_FRONT_OK) return rc;
    int32_t dur[NF_DUR_MAX_TOKENS];
    int frames = 0;
    for (int i = 0; i < n_ids; ++i) {
        if (durations[i] <= 0 || durations[i] > NF_DUR_MAX_DURATION ||
            durations[i] > max_frames - frames)
            return NANO_FRONT_ERR_FRAMES;
        dur[i] = durations[i];
        frames += durations[i];
    }
    nf_tokens(ctx, ids, n_ids, dur, ctx->tokf);
    nf_frames(ctx, dur, n_ids, frames, mel_out);
    *frames_out = frames;
    return NANO_FRONT_OK;
}

int nano_front_mel(nano_front_t *ctx, const int32_t *ids, int n_ids,
                   float *mel_out, int max_frames, int *frames_out,
                   int *durations_out)
{
    int32_t dur[NF_DUR_MAX_TOKENS];
    int frames = 0;
    int i, rc;

    if (ctx == NULL || ids == NULL || mel_out == NULL || frames_out == NULL)
        return NANO_FRONT_ERR_ARG;
    if (max_frames < 1) return NANO_FRONT_ERR_ARG;
    rc = nf_check_ids(ctx, ids, n_ids);
    if (rc != NANO_FRONT_OK) return rc;

    nf_duration(ctx, ids, n_ids, dur);
    for (i = 0; i < n_ids; i++) frames += dur[i];
    if (durations_out != NULL)
        for (i = 0; i < n_ids; i++) durations_out[i] = (int)dur[i];
    if (frames > max_frames) return NANO_FRONT_ERR_FRAMES;

    nf_tokens(ctx, ids, n_ids, dur, ctx->tokf);
    nf_frames(ctx, dur, n_ids, frames, mel_out);
    *frames_out = frames;
    return NANO_FRONT_OK;
}
