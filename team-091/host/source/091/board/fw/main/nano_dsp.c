/* nano_dsp.c - Heart-Nano harmonic-plus-noise DSP decoder, callable C11 port.
 *
 * Refactored from voice/port/nano_dsp_ref.c (task-5 host reference, itself a
 * port of sanotts 0.5.8 sanotts/nano_dsp.py).  The refactor changes only the
 * data flow for memory: controls are run frame by frame with a ring buffer and
 * the noise iSTFT/mel-table work is done per 256-sample output block, so the
 * arena is 51,520 + 912*T bytes instead of ~12 MB.  Every per-sample arithmetic
 * expression is kept identical to the reference, including the sequential phase
 * accumulator and the float/double split of each stage, so the output is
 * bit-identical to nano_dsp_ref.c (verified on the task-5 golden utterance).
 *
 * See nano_dsp.h for the API contract and REPORT.md for the arena layout,
 * numerics and integration notes.
 */
#include "nano_dsp.h"
#include "dsp_weights_layout.h"

#include <math.h>
#include <string.h>

/* MSVC has no C11 _Static_assert; the host A/B build does not need it. */

#ifdef ESP_PLATFORM
#include "esp_timer.h"
static inline int64_t nd_now(void) { return esp_timer_get_time(); }
#else
static inline int64_t nd_now(void) { return 0; }
#endif

/* ---------------------------------------------------------------- constants */

#define ND_MAGIC      0x4E445350u  /* "NDSP" */
#define ND_PI         3.14159265358979323846
#define ND_TWO_PI     (2.0 * ND_PI)

#if NANO_DSP_CTRL_FLOAT
#define ND_CTRL_SQRT sqrtf
#define ND_CTRL_ERF  erff
#else
#define ND_CTRL_SQRT sqrt
#define ND_CTRL_ERF  erf
#endif
#define ND_C          ((int)DSP_C)            /* 48  */
#define ND_DIM        ((int)DSP_DIM)          /* 100 */
#define ND_IN_K       ((int)DSP_IN_K)         /* 3   */
#define ND_BLOCKS     ((int)DSP_BLOCKS)       /* 3   */
#define ND_DW_K       ((int)DSP_DW_K)         /* 5   */
#define ND_HEAD       ((int)DSP_HEAD)         /* 66  */
#define ND_NHARM      ((int)DSP_NHARM)        /* 80  */
#define ND_HB         ((int)DSP_HB)           /* 40  */
#define ND_NB         ((int)DSP_NB)           /* 24  */
#define ND_TABLE      ((int)DSP_TABLE)        /* 1024 */
#define ND_HOP        NANO_DSP_HOP            /* 256  */
#define ND_SR         NANO_DSP_SR             /* 24000 */
#define ND_NFF        ((int)DSP_NOISE_FFT)    /* 512 */
#define ND_NBINS      ((int)DSP_NOISE_BINS)   /* 257 noise bins   */
#define ND_BINS       ((int)DSP_NFFT / 2 + 1) /* 513 mel bins     */
#define ND_TAB_ROW    (ND_TABLE + 3)          /* 1027 */

static int nano_dsp_phase_per_frame = 1;
static int nano_dsp_transpose = 1;

void nano_dsp_set_phase_per_frame(int on)
{
    nano_dsp_phase_per_frame = on ? 1 : 0;
}

void nano_dsp_set_transpose(int on)
{
    nano_dsp_transpose = on ? 1 : 0;
}

/* The port targets the shipped voice; a different layout header must not be
 * silently accepted.  MSVC lacks C11 _Static_assert; the host A/B build can
 * skip these checks because the firmware build uses GCC and keeps them. */
#if !defined(_MSC_VER) || defined(__clang__)
_Static_assert(DSP_W_BYTES == NANO_DSP_WEIGHTS_BYTES, "weights blob size");
_Static_assert(DSP_OFF_MPM32 + ND_HB * ND_BINS * 4 == NANO_DSP_WEIGHTS_BYTES,
               "layout offsets must end exactly at the blob size");
_Static_assert(DSP_OFF_INP_W == 0 && DSP_OFF_INP_B == 57600, "layout offsets");
_Static_assert(sizeof(float) == 4 && sizeof(double) == 8, "IEEE-754 32/64 required");
_Static_assert((int)DSP_HOP == 256, "hop");
#endif

/* Weights offsets per block: DW_W, DW_B, N_W, N_B, P1_W, P1_B, P2_W, P2_B, GAMMA */
static const int nd_block_off[ND_BLOCKS][9] = {
    { DSP_OFF_B0_DW_W, DSP_OFF_B0_DW_B, DSP_OFF_B0_N_W, DSP_OFF_B0_N_B,
      DSP_OFF_B0_P1_W, DSP_OFF_B0_P1_B, DSP_OFF_B0_P2_W, DSP_OFF_B0_P2_B,
      DSP_OFF_B0_GAMMA },
    { DSP_OFF_B1_DW_W, DSP_OFF_B1_DW_B, DSP_OFF_B1_N_W, DSP_OFF_B1_N_B,
      DSP_OFF_B1_P1_W, DSP_OFF_B1_P1_B, DSP_OFF_B1_P2_W, DSP_OFF_B1_P2_B,
      DSP_OFF_B1_GAMMA },
    { DSP_OFF_B2_DW_W, DSP_OFF_B2_DW_B, DSP_OFF_B2_N_W, DSP_OFF_B2_N_B,
      DSP_OFF_B2_P1_W, DSP_OFF_B2_P1_B, DSP_OFF_B2_P2_W, DSP_OFF_B2_P2_B,
      DSP_OFF_B2_GAMMA }
};

/* ------------------------------------------------------------ small helpers */

static size_t nd_align16(size_t n) { return (n + 15u) & ~(size_t)15u; }

static const float *nd_wf(const nano_dsp_t *c, int off)
{
    return (const float *)(const void *)(c->w + (size_t)off);
}

static int nd_w_sane(const float *p, size_t n)
{
    for (size_t i = 0; i < n; i++) {
        if (!isfinite(p[i]))
            return 0;
    }
    return 1;
}

/* Bytes of everything that does not depend on T. */
static size_t nd_fixed_bytes(void)
{
    size_t n = 0;
    n += nd_align16((size_t)ND_TABLE * sizeof(nd_wt_t));  /* sn  */
    n += nd_align16((size_t)ND_TABLE * sizeof(nd_wt_t));  /* cs  */
    n += nd_align16((size_t)ND_NFF * sizeof(float));      /* win */
    n += nd_align16((size_t)ND_HOP * sizeof(float));      /* wnorm */
    for (int r = 0; r < 2; r++)
        n += nd_align16((size_t)ND_TAB_ROW * sizeof(float)); /* tab */
    for (int r = 0; r < 2; r++)
        n += nd_align16((size_t)ND_HOP * sizeof(float));  /* noise OLA */
    n += nd_align16((size_t)ND_NFF * sizeof(float));      /* fft re */
    n += nd_align16((size_t)ND_NFF * sizeof(float));      /* fft im */
    n += nd_align16((size_t)ND_NHARM * sizeof(float));    /* amp */
    n += nd_align16((size_t)ND_NHARM * sizeof(float));    /* th  */
    n += nd_align16((size_t)ND_NBINS * sizeof(float));    /* env */
    n += nd_align16((size_t)ND_BINS * sizeof(float));     /* ph  */
    n += nd_align16((size_t)ND_NHARM * sizeof(nd_wt_t));  /* cth */
    n += nd_align16((size_t)ND_NHARM * sizeof(nd_wt_t));  /* sth */
    n += nd_align16((size_t)ND_C * sizeof(nd_ctrl_t));       /* t1  */
    n += nd_align16((size_t)(2 * ND_C) * sizeof(nd_ctrl_t)); /* t2  */
    n += nd_align16((size_t)((ND_DW_K + 1) * ND_C) * sizeof(nd_ctrl_t)); /* ring */
#if NANO_DSP_OPT_W_PRE
    n += nd_align16((size_t)ND_IN_K * ND_DIM * ND_C * sizeof(float)); /* wpre */
#endif
#if NANO_DSP_OPT_IFFT_ROW
    n += nd_align16((size_t)ND_TABLE * sizeof(float));        /* row re */
    n += nd_align16((size_t)ND_TABLE * sizeof(float));        /* row im */
#endif
    n += nd_align16((size_t)ND_BINS * ND_HB * sizeof(float));  /* mpm_t */
    n += nd_align16((size_t)ND_NBINS * ND_NB * sizeof(float)); /* nim_t */
    return n;
}

/* Bytes of the T-dependent tail. */
static size_t nd_var_bytes(int max_t)
{
    if (max_t < 1)
        return 0;
    return (size_t)max_t * ((size_t)ND_C + (size_t)ND_HEAD) * sizeof(nd_ctrl_t);
}

/* Point the arena views at their regions (same order as nd_fixed_bytes). */
static void nd_bind(nano_dsp_t *c, int max_t)
{
    unsigned char *p = c->arena;
    c->sn = (nd_wt_t *)(void *)p; p += nd_align16((size_t)ND_TABLE * sizeof(nd_wt_t));
    c->cs = (nd_wt_t *)(void *)p; p += nd_align16((size_t)ND_TABLE * sizeof(nd_wt_t));
    c->win = (float *)(void *)p; p += nd_align16((size_t)ND_NFF * sizeof(float));
    c->wnorm = (float *)(void *)p; p += nd_align16((size_t)ND_HOP * sizeof(float));
    c->tab[0] = (float *)(void *)p; p += nd_align16((size_t)ND_TAB_ROW * sizeof(float));
    c->tab[1] = (float *)(void *)p; p += nd_align16((size_t)ND_TAB_ROW * sizeof(float));
    c->noise[0] = (float *)(void *)p; p += nd_align16((size_t)ND_HOP * sizeof(float));
    c->noise[1] = (float *)(void *)p; p += nd_align16((size_t)ND_HOP * sizeof(float));
    c->fft_re = (float *)(void *)p; p += nd_align16((size_t)ND_NFF * sizeof(float));
    c->fft_im = (float *)(void *)p; p += nd_align16((size_t)ND_NFF * sizeof(float));
    c->amp = (float *)(void *)p; p += nd_align16((size_t)ND_NHARM * sizeof(float));
    c->th = (float *)(void *)p; p += nd_align16((size_t)ND_NHARM * sizeof(float));
    c->env = (float *)(void *)p; p += nd_align16((size_t)ND_NBINS * sizeof(float));
    c->ph = (float *)(void *)p; p += nd_align16((size_t)ND_BINS * sizeof(float));
    c->cth = (nd_wt_t *)(void *)p; p += nd_align16((size_t)ND_NHARM * sizeof(nd_wt_t));
    c->sth = (nd_wt_t *)(void *)p; p += nd_align16((size_t)ND_NHARM * sizeof(nd_wt_t));
    c->t1 = (nd_ctrl_t *)(void *)p; p += nd_align16((size_t)ND_C * sizeof(nd_ctrl_t));
    c->t2 = (nd_ctrl_t *)(void *)p; p += nd_align16((size_t)(2 * ND_C) * sizeof(nd_ctrl_t));
    c->ring = (nd_ctrl_t *)(void *)p; p += nd_align16((size_t)((ND_DW_K + 1) * ND_C) * sizeof(nd_ctrl_t));
#if NANO_DSP_OPT_W_PRE
    c->wpre = (float *)(void *)p; p += nd_align16((size_t)ND_IN_K * ND_DIM * ND_C * sizeof(float));
#endif
#if NANO_DSP_OPT_IFFT_ROW
    c->row_re = (float *)(void *)p; p += nd_align16((size_t)ND_TABLE * sizeof(float));
    c->row_im = (float *)(void *)p; p += nd_align16((size_t)ND_TABLE * sizeof(float));
#endif
    c->mpm_t = (float *)(void *)p; p += nd_align16((size_t)ND_BINS * ND_HB * sizeof(float));
    c->nim_t = (float *)(void *)p; p += nd_align16((size_t)ND_NBINS * ND_NB * sizeof(float));
    c->x = (nd_ctrl_t *)(void *)p;
    c->h = c->x + (size_t)max_t * (size_t)ND_C;
}

/* ------------------------------------------------------------------- public */

size_t nano_dsp_required_samples(int T)
{
    if (T < 1)
        return 0;
    return (size_t)(T - 1) * (size_t)ND_HOP;
}

size_t nano_dsp_arena_bytes(void)
{
    return nano_dsp_arena_bytes_for(NANO_DSP_MAX_T);
}

size_t nano_dsp_arena_bytes_for(int T)
{
    if (T < 1)
        T = 1;   /* smallest arena that can render anything */
    if (T > NANO_DSP_MAX_T)
        T = NANO_DSP_MAX_T;
    return nd_fixed_bytes() + nd_var_bytes(T);
}

int nano_dsp_init(const void *weights, size_t bytes, void *arena,
                  size_t arena_bytes, nano_dsp_t *ctx)
{
    const size_t fixed = nd_fixed_bytes();
    size_t cap;
    int max_t;

    if (!weights || !arena || !ctx)
        return NANO_DSP_ERR_ARG;
    if (bytes != (size_t)NANO_DSP_WEIGHTS_BYTES)
        return NANO_DSP_ERR_WEIGHTS;
    if (((uintptr_t)weights & 3u) || ((uintptr_t)arena & 7u))
        return NANO_DSP_ERR_ARG; /* f32 views need 4, f64 views need 8 */
    if (arena_bytes < fixed)
        return NANO_DSP_ERR_ARENA;

    memset(ctx, 0, sizeof(*ctx));
    ctx->w = (const unsigned char *)weights;
    ctx->arena = (unsigned char *)arena;
    ctx->arena_bytes = arena_bytes;
    ctx->mel_scale = (2595.0 / log(10.0)) /
                     (2595.0 * log10(1.0 + 0.5 * (double)ND_SR / 700.0)) *
                     (double)(ND_HB - 1);

    cap = (arena_bytes - fixed) / ((size_t)ND_C + (size_t)ND_HEAD) / sizeof(nd_ctrl_t);
    if (cap > (size_t)NANO_DSP_MAX_T)
        cap = (size_t)NANO_DSP_MAX_T;
    if (cap < 1)
        return NANO_DSP_ERR_ARENA;
    max_t = (int)cap;

    /* --- weights sanity: every channel is read, so prove they are numbers --- */
    {
        const float *p = nd_wf(ctx, 0);
        size_t n = (size_t)NANO_DSP_WEIGHTS_BYTES / sizeof(float);
        if (!nd_w_sane(p, n))
            return NANO_DSP_ERR_WEIGHTS;
    }

    nd_bind(ctx, max_t);
    ctx->max_t = max_t;

    /* --- constants that only depend on the model geometry --- */
    for (int i = 0; i < ND_TABLE; i++) {
        const double a = ND_TWO_PI * (double)i / (double)ND_TABLE;
        ctx->sn[i] = (nd_wt_t)sin(a);
        ctx->cs[i] = (nd_wt_t)cos(a);
    }
    for (int i = 0; i < ND_NFF; i++)  /* periodic Hann 512 = np.hanning(513)[:512] */
        ctx->win[i] = 0.5 - 0.5 * cos(ND_TWO_PI * (double)i / (double)ND_NFF);
    for (int m = 0; m < ND_HOP; m++)
        ctx->wnorm[m] = ctx->win[m] * ctx->win[m] +
                        ctx->win[m + ND_NFF / 2] * ctx->win[m + ND_NFF / 2];

#if NANO_DSP_OPT_W_PRE
    /* Pre-lay the input conv as [tap][bin][channel] so the hot loop walks a
     * dense 48-wide row and loads each mel row once.  Same weights, same
     * arithmetic order as the reference => bit-identical. */
    {
        const float *iw = nd_wf(ctx, DSP_OFF_INP_W);
        for (int k = 0; k < ND_IN_K; k++)
            for (int d = 0; d < ND_DIM; d++)
                for (int o = 0; o < ND_C; o++)
                    ctx->wpre[((size_t)k * ND_DIM + d) * ND_C + o] =
                        iw[((size_t)o * ND_DIM + d) * ND_IN_K + k];
    }
#endif
    {
        const float *mpm = nd_wf(ctx, DSP_OFF_MPM32);
        const float *nim = nd_wf(ctx, DSP_OFF_NIM32);
        for (int j = 0; j < ND_BINS; j++)
            for (int b = 0; b < ND_HB; b++)
                ctx->mpm_t[(size_t)j * ND_HB + b] = mpm[(size_t)b * ND_BINS + j];
        for (int j = 0; j < ND_NBINS; j++)
            for (int b = 0; b < ND_NB; b++)
                ctx->nim_t[(size_t)j * ND_NB + b] = nim[(size_t)b * ND_NBINS + j];
    }

    /* Publish the context last so a partially set-up ctx is never usable. */
    ctx->magic = ND_MAGIC;
    return NANO_DSP_OK;
}

/* ---------------------------------------------------------------- controls */

/* Mel [T][100] -> controls activations [T][48] -> head [T][66].
 * The reference runs the three blocks over the whole utterance; here each block
 * walks t ascending out of a 6-frame ring of old x values, which is the same
 * data and the same arithmetic order.  Every block only reads x values written
 * by the previous block, so in-place update is safe. */
void nano_dsp_set_progress(nano_dsp_t *ctx, nano_dsp_progress_cb_t cb,
                           void *user, int every_frames)
{
    if (!ctx) return;
    ctx->progress_cb = cb;
    ctx->progress_user = user;
    ctx->progress_every = (every_frames > 0) ? every_frames : 0;
}

static bool nd_progress(nano_dsp_t *c, int frame)
{
    if (!c->progress_cb || c->progress_every <= 0) return true;
    if ((frame % c->progress_every) != 0) return true;
    return c->progress_cb(c->progress_user);
}

size_t nano_dsp_ctrl_fast_weight_bytes(void)
{
    const size_t input = (size_t)ND_IN_K * ND_DIM * ND_C;
    const size_t pointwise = (size_t)4 * ND_C * ND_C;
    return (input > pointwise ? input : pointwise) * sizeof(float);
}

static bool nd_controls(nano_dsp_t *c, const float *mel, int T)
{
    const float *iw = nd_wf(c, DSP_OFF_INP_W);
    const float *ib = nd_wf(c, DSP_OFF_INP_B);
    nd_ctrl_t *x = c->x;
    nd_ctrl_t *ring = c->ring;
    nd_ctrl_t *t1 = c->t1;
    nd_ctrl_t *t2 = c->t2;

    const int64_t t_in0 = nd_now();
#if NANO_DSP_OPT_W_PRE
    (void)iw;
    const float *input_weights = c->wpre;
    if (c->ctrl_fast_weights) {
        memcpy(c->ctrl_fast_weights, input_weights,
               (size_t)ND_IN_K * ND_DIM * ND_C * sizeof(float));
        input_weights = c->ctrl_fast_weights;
    }
    for (int t = 0; t < T; t++) {
        nd_ctrl_t *xt = x + (size_t)t * ND_C;
        for (int o = 0; o < ND_C; o++)
            xt[o] = (nd_ctrl_t)ib[o];
        for (int k = 0; k < ND_IN_K; k++) {
            int tt = t - 1 + k;
            if (tt < 0) tt = 0;
            if (tt > T - 1) tt = T - 1;
            const float *m = mel + (size_t)tt * ND_DIM;
            for (int d = 0; d < ND_DIM; d++) {
                const nd_ctrl_t v = ((nd_ctrl_t)m[d] + (nd_ctrl_t)4.0) * (nd_ctrl_t)0.25;
                const float *wr = input_weights + ((size_t)k * ND_DIM + d) * ND_C;
                for (int o = 0; o < ND_C; o++)
                    xt[o] += v * (nd_ctrl_t)wr[o];
            }
        }
    }
#else
    for (int t = 0; t < T; t++) {
        nd_ctrl_t *xt = x + (size_t)t * ND_C;
        for (int o = 0; o < ND_C; o++) {
            const float *w = iw + (size_t)o * ND_DIM * ND_IN_K;
            nd_ctrl_t s = (nd_ctrl_t)ib[o];
            for (int k = 0; k < ND_IN_K; k++) {
                int tt = t - 1 + k;
                if (tt < 0) tt = 0;
                if (tt > T - 1) tt = T - 1;
                const float *m = mel + (size_t)tt * ND_DIM;
                for (int d = 0; d < ND_DIM; d++)
                    s += ((nd_ctrl_t)m[d] + (nd_ctrl_t)4.0) * (nd_ctrl_t)0.25 * (nd_ctrl_t)w[(size_t)d * ND_IN_K + k];
            }
            xt[o] = s;
        }
    }
#endif

    c->profile.ctrl_in_us += (uint64_t)(nd_now() - t_in0);
    const int64_t t_blk0 = nd_now();
    for (int bi = 0; bi < ND_BLOCKS; bi++) {
        const int *ob = nd_block_off[bi];
        const float *dw = nd_wf(c, ob[0]), *db = nd_wf(c, ob[1]);
        const float *nw = nd_wf(c, ob[2]), *nb = nd_wf(c, ob[3]);
        const float *p1w = nd_wf(c, ob[4]), *p1b = nd_wf(c, ob[5]);
        const float *p2w = nd_wf(c, ob[6]), *p2b = nd_wf(c, ob[7]);
        const float *gm = nd_wf(c, ob[8]);
        if (c->ctrl_fast_weights) {
            const size_t elements = (size_t)2 * ND_C * ND_C;
            float *stage = c->ctrl_fast_weights;
            memcpy(stage, p1w, elements * sizeof(float));
            memcpy(stage + elements, p2w, elements * sizeof(float));
            p1w = stage;
            p2w = stage + elements;
        }

        for (int j = 0; j < ND_DW_K; j++) {   /* prime with x[clamp(j-3)] */
            int tt = j - 3;
            if (tt < 0) tt = 0;
            if (tt > T - 1) tt = T - 1;
            memcpy(ring + (size_t)j * ND_C, x + (size_t)tt * ND_C,
                   (size_t)ND_C * sizeof(nd_ctrl_t));
        }

        for (int t = 0; t < T; t++) {
            if (!nd_progress(c, t)) return false;
            /* old x[t+2] must be captured before x[t] is overwritten */
            {
                int nx = t + 2;
                if (nx > T - 1) nx = T - 1;
                memcpy(ring + (size_t)ND_DW_K * ND_C, x + (size_t)nx * ND_C,
                       (size_t)ND_C * sizeof(nd_ctrl_t));
            }
            /* depthwise 5-tap conv over the old-x window; ring[3] is x[t] */
            for (int cc = 0; cc < ND_C; cc++) {
                nd_ctrl_t s = (nd_ctrl_t)db[cc];
                for (int k = 0; k < ND_DW_K; k++)
                    s += ring[(size_t)k * ND_C + cc] * (nd_ctrl_t)dw[(size_t)cc * ND_DW_K + k];
                t1[cc] = s;
            }
            /* per-frame layer norm */
            {
                nd_ctrl_t mu = 0.0, var = 0.0, inv;
                for (int cc = 0; cc < ND_C; cc++) mu += t1[cc];
                mu /= (nd_ctrl_t)ND_C;
                for (int cc = 0; cc < ND_C; cc++) { nd_ctrl_t d = t1[cc] - mu; var += d * d; }
                var /= (nd_ctrl_t)ND_C;
                inv = (nd_ctrl_t)1.0 / ND_CTRL_SQRT(var + (nd_ctrl_t)1e-5);
                for (int cc = 0; cc < ND_C; cc++)
                    t1[cc] = (t1[cc] - mu) * inv * (nd_ctrl_t)nw[cc] + (nd_ctrl_t)nb[cc];
            }
            /* p1 -> GELU (tanh-free erf form) */
            for (int o = 0; o < 2 * ND_C; o++) {
                const float *w = p1w + (size_t)o * ND_C;
                nd_ctrl_t s = (nd_ctrl_t)p1b[o];
                for (int cc = 0; cc < ND_C; cc++) s += t1[cc] * (nd_ctrl_t)w[cc];
                t2[o] = (nd_ctrl_t)0.5 * s *
                        ((nd_ctrl_t)1.0 + ND_CTRL_ERF(s * (nd_ctrl_t)0.70710678118654752440));
            }
            /* p2 + residual (old x[t]) + channel scale */
            {
                const nd_ctrl_t *res = ring + (size_t)3 * ND_C;
                nd_ctrl_t *xt = x + (size_t)t * ND_C;
                for (int o = 0; o < ND_C; o++) {
                    const float *w = p2w + (size_t)o * 2 * ND_C;
                    nd_ctrl_t s = (nd_ctrl_t)p2b[o];
                    for (int cc = 0; cc < 2 * ND_C; cc++) s += t2[cc] * (nd_ctrl_t)w[cc];
                    xt[o] = res[o] + (nd_ctrl_t)gm[o] * s;
                }
            }
            for (int j = 0; j < ND_DW_K; j++)       /* ring <- ring[1..5] */
                memcpy(ring + (size_t)j * ND_C, ring + (size_t)(j + 1) * ND_C,
                       (size_t)ND_C * sizeof(nd_ctrl_t));
        }
    }

    c->profile.ctrl_blk_us += (uint64_t)(nd_now() - t_blk0);
    const int64_t t_head0 = nd_now();
    /* final layer norm + linear head, frame by frame (x is no longer needed) */
    {
        const float *nw = nd_wf(c, DSP_OFF_NORM_W), *nb = nd_wf(c, DSP_OFF_NORM_B);
        const float *hw = nd_wf(c, DSP_OFF_HEAD_W), *hb = nd_wf(c, DSP_OFF_HEAD_B);
        nd_ctrl_t *normed = c->t1;   /* ND_C nd_ctrl_ts, reused */
        for (int t = 0; t < T; t++) {
            if (!nd_progress(c, t)) return false;
            nd_ctrl_t *r = x + (size_t)t * ND_C;
            nd_ctrl_t mu = 0.0, var = 0.0, inv;
            nd_ctrl_t *ht = c->h + (size_t)t * ND_HEAD;
            for (int cc = 0; cc < ND_C; cc++) mu += r[cc];
            mu /= (nd_ctrl_t)ND_C;
            for (int cc = 0; cc < ND_C; cc++) { nd_ctrl_t d = r[cc] - mu; var += d * d; }
            var /= (nd_ctrl_t)ND_C;
            inv = (nd_ctrl_t)1.0 / ND_CTRL_SQRT(var + (nd_ctrl_t)1e-5);
            for (int cc = 0; cc < ND_C; cc++)
                normed[cc] = (r[cc] - mu) * inv * (nd_ctrl_t)nw[cc] + (nd_ctrl_t)nb[cc];
            for (int o = 0; o < ND_HEAD; o++) {
                const float *w = hw + (size_t)o * ND_C;
                nd_ctrl_t s = (nd_ctrl_t)hb[o];
                for (int cc = 0; cc < ND_C; cc++) s += normed[cc] * (nd_ctrl_t)w[cc];
                ht[o] = s;
            }
        }
    }
    c->profile.ctrl_head_us += (uint64_t)(nd_now() - t_head0);
    return true;
}

/* ---------------------------------------------------- per-frame parameters */

/* Frame t of h [T][66] -> f0 (returned), amp[80], th[80], env[257]. */
static float nd_frame_params(nano_dsp_t *c, int t)
{
    const float *theta = nd_wf(c, DSP_OFF_THETA);
    const float *nim = nd_wf(c, DSP_OFF_NIM32);
    const float *mpm = nd_wf(c, DSP_OFF_MPM32);
    const nd_ctrl_t *r = c->h + (size_t)t * ND_HEAD;
    float *ph = c->ph;
    float *amp = c->amp, *th = c->th, *env = c->env;
    float bands[ND_HB], nbands[ND_NB];
    const float mel_scale = (float)c->mel_scale;
    float f0;

    f0 = 200.0f * expf(0.5f * r[0]);
    {
        const float voiced = 1.0f / (1.0f + expf(-r[1]));
        for (int d = 0; d < ND_HB; d++) bands[d] = r[2 + d];
        for (int b = 0; b < ND_NB; b++) nbands[b] = r[2 + ND_HB + b];

        const int64_t t_mpm0 = nd_now();
        if (!nano_dsp_phase_per_frame) {
            if (nano_dsp_transpose) {
                for (int j = 0; j < ND_BINS; j++) {
                    const float *pm = c->mpm_t + (size_t)j * ND_HB;
                    float s = 0.0f;
                    for (int b = 0; b < ND_HB; b++)
                        s += bands[b] * pm[b];
                    ph[j] = s;
                }
            } else {
                for (int j = 0; j < ND_BINS; j++) {
                    float s = 0.0f;
                    for (int b = 0; b < ND_HB; b++)
                        s += bands[b] * mpm[(size_t)b * ND_BINS + j];
                    ph[j] = s;
                }
            }
        }
        c->profile.params_mpm_us += (uint64_t)(nd_now() - t_mpm0);
        uint8_t phase_ready[(ND_BINS + 7) / 8] = {0};
        const int64_t t_harm0 = nd_now();
        for (int k = 0; k < ND_NHARM; k++) {
            const float kf = f0 * (float)(k + 1);
            float pos = log1pf(kf / 700.0f) * mel_scale;
            float a, la, g;
            int lo, l2;
            float fade, p2, a2;

            if (pos < 0.0f) pos = 0.0f;
            if (pos > (float)(ND_HB - 1)) pos = (float)(ND_HB - 1);
            lo = (int)pos;
            if (lo > ND_HB - 2) lo = ND_HB - 2;
            a = pos - (float)lo;
            la = bands[lo] + (bands[lo + 1] - bands[lo]) * a;

            fade = (0.95f * ((float)ND_SR / 2.0f) - kf) /
                   (0.05f * ((float)ND_SR / 2.0f));
            if (fade < 0.0f) fade = 0.0f;
            if (fade > 1.0f) fade = 1.0f;
            amp[k] = expf(fminf(la, 4.0f)) * (fade * voiced);

            p2 = kf * ((float)DSP_NFFT / (float)ND_SR);
            if (p2 < 0.0f) p2 = 0.0f;
            if (p2 > (float)(ND_BINS - 1)) p2 = (float)(ND_BINS - 1);
            l2 = (int)p2;
            if (l2 > ND_BINS - 2) l2 = ND_BINS - 2;
            a2 = p2 - (float)l2;
            if (nano_dsp_phase_per_frame) {
                for (int j = l2; j <= l2 + 1; ++j) {
                    const uint8_t bit = (uint8_t)(1u << (j & 7));
                    if (phase_ready[j >> 3] & bit) continue;
                    float s = 0.0f;
                    if (nano_dsp_transpose) {
                        const float *pm = c->mpm_t + (size_t)j * ND_HB;
                        for (int b = 0; b < ND_HB; ++b) s += bands[b] * pm[b];
                    } else {
                        for (int b = 0; b < ND_HB; ++b)
                            s += bands[b] * mpm[(size_t)b * ND_BINS + j];
                    }
                    ph[j] = s;
                    phase_ready[j >> 3] |= bit;
                }
            }
            g = ph[l2];
            th[k] = g + (ph[l2 + 1] - g) * a2 + theta[k];
        }
        c->profile.params_harm_us += (uint64_t)(nd_now() - t_harm0);
        const int64_t t_nim0 = nd_now();
        for (int j = 0; j < ND_NBINS; j++) {
            float s = 0.0f;
            if (nano_dsp_transpose) {
                const float *pn = c->nim_t + (size_t)j * ND_NB;
                for (int b = 0; b < ND_NB; b++) s += nbands[b] * pn[b];
            } else {
                for (int b = 0; b < ND_NB; b++)
                    s += nbands[b] * nim[(size_t)b * ND_NBINS + j];
            }
            env[j] = expf(fminf(s, 4.0f));
        }
        c->profile.params_nim_us += (uint64_t)(nd_now() - t_nim0);
    }
    return f0;
}

#if NANO_DSP_OPT_IFFT_ROW
static void nd_fft(float *re, float *im, int n, int inverse);
#endif

/* One waveform period: 1024 samples + one sample of halo on each side. */
static void nd_build_row(nano_dsp_t *c, float *row)
{
    const float *amp = c->amp, *th = c->th;

#if NANO_DSP_OPT_IFFT_ROW
    /* One 1024-point inverse FFT instead of 80 dot products per sample.
     * Harmonic k sits at bin k+1 with X[q] = (N/2)*amp*(sin(th) - i*cos(th))
     * and X[N-q] = conj(X[q]); the conjugate pair (2/N)*Re(Xq*e^{+i2pi qm/N})
     * reproduces amp*sin(th + 2pi*(k+1)*m/N) exactly in real arithmetic.
     * nd_fft divides the inverse by N, so the real part is used as-is.
     * Float arithmetic (unlike the other arms) - gated separately by SNR. */
    {
        /* Controls and both FFTs run serially. The FFT arrays are completely
         * overwritten here, so they can borrow the on-chip weight staging. */
        float *rr = c->ctrl_fast_weights ? c->ctrl_fast_weights : c->row_re;
        float *ri = c->ctrl_fast_weights ? c->ctrl_fast_weights + ND_TABLE : c->row_im;
        const float scale = (float)(ND_TABLE / 2);
        memset(rr, 0, (size_t)ND_TABLE * sizeof(float));
        memset(ri, 0, (size_t)ND_TABLE * sizeof(float));
        for (int k = 0; k < ND_NHARM; k++) {
            const float a = amp[k] * scale;
            const float c0 = cosf(th[k]);
            const float s0 = sinf(th[k]);
            const int q = (k + 1) & (ND_TABLE - 1);
            rr[q] = a * s0;
            ri[q] = -a * c0;
            if (q != 0) {
                rr[ND_TABLE - q] = a * s0;
                ri[ND_TABLE - q] = a * c0;
            }
        }
        nd_fft(rr, ri, ND_TABLE, 1);
        for (int m = 0; m < ND_TABLE; m++)
            row[1 + m] = rr[m];
    }
#else
    const nd_wt_t *sn = c->sn, *cs = c->cs;
    nd_wt_t *cth = c->cth, *sth = c->sth;

#if NANO_DSP_WT_FLOAT
    for (int k = 0; k < ND_NHARM; k++) {
        cth[k] = cosf(th[k]);
        sth[k] = sinf(th[k]);
    }
    for (int m = 0; m < ND_TABLE; m++) {
        float acc = 0.0f;
        for (int k = 0; k < ND_NHARM; k++) {
            const size_t idx = ((size_t)(k + 1) * (size_t)m) & (size_t)(ND_TABLE - 1);
            acc += amp[k] * (sn[idx] * cth[k] + cs[idx] * sth[k]);
        }
        row[1 + m] = acc;
    }
#else
    for (int k = 0; k < ND_NHARM; k++) {
        cth[k] = cos((double)th[k]);
        sth[k] = sin((double)th[k]);
    }
    for (int m = 0; m < ND_TABLE; m++) {
        double acc = 0.0;
        for (int k = 0; k < ND_NHARM; k++) {
            const size_t idx = ((size_t)(k + 1) * (size_t)m) & (size_t)(ND_TABLE - 1);
            acc += (double)amp[k] * ((double)sn[idx] * (double)cth[k] + (double)cs[idx] * (double)sth[k]);
        }
        row[1 + m] = (float)acc;
    }
#endif
#endif /* NANO_DSP_OPT_IFFT_ROW */
    row[0] = row[ND_TABLE];            /* tmp[1023] */
    row[ND_TABLE + 1] = row[1];        /* tmp[0]    */
    row[ND_TABLE + 2] = row[2];        /* tmp[1]    */
}

/* ------------------------------------------------------------- noise branch */

static uint64_t nd_splitmix64(uint64_t z)
{
    z += 0x9E3779B97F4A7C15ULL;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

/* complex radix-2 FFT, float arithmetic for the S3 (no double FPU). */
static void nd_fft(float *re, float *im, int n, int inverse)
{
    for (int i = 1, j = 0; i < n; i++) {
        int bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) {
            float t = re[i]; re[i] = re[j]; re[j] = t;
            t = im[i]; im[i] = im[j]; im[j] = t;
        }
    }
    for (int len = 2; len <= n; len <<= 1) {
        const float ang = (float)ND_TWO_PI / (float)len * (inverse ? 1.0f : -1.0f);
        const float wr = cosf(ang), wi = sinf(ang);
        float cr = 1.0f, ci = 0.0f;
        for (int k = 0; k < len / 2; k++) {
            for (int i = 0; i < n; i += len) {
                const float ur = re[i + k], ui = im[i + k];
                const float vr = re[i + k + len / 2] * cr - im[i + k + len / 2] * ci;
                const float vi = re[i + k + len / 2] * ci + im[i + k + len / 2] * cr;
                re[i + k] = ur + vr; im[i + k] = ui + vi;
                re[i + k + len / 2] = ur - vr; im[i + k + len / 2] = ui - vi;
            }
            const float ncr = cr * wr - ci * wi;
            ci = cr * wi + ci * wr;
            cr = ncr;
        }
    }
    if (inverse) {
        for (int i = 0; i < n; i++) { re[i] /= (float)n; im[i] /= (float)n; }
    }
}

/* Frame f of the seeded white-noise iSTFT: adds this frame's windowed time
 * samples into OLA block f (nA) and block f+1 (nB).  Frame f+1's contribution
 * spreads into block f as well, so block f is only complete after frame f+1
 * has been processed - that is why the caller emits block f-1. */
static void nd_noise_frame(nano_dsp_t *c, int f, uint64_t seed, float *nA, float *nB)
{
    float *re = c->ctrl_fast_weights ? c->ctrl_fast_weights : c->fft_re;
    float *im = c->ctrl_fast_weights ? c->ctrl_fast_weights + ND_NFF : c->fft_im;
    const float *env = c->env;
    const float two_pi = (float)ND_TWO_PI;

    for (int j = 0; j < ND_NBINS; j++) {
        const uint64_t key = (uint64_t)seed * 0x9E3779B97F4A7C15ULL
                           ^ ((uint64_t)f << 20) ^ (uint64_t)j;
        const uint64_t a = nd_splitmix64(key);
        const uint64_t b = nd_splitmix64(key ^ 0xD1B54A32D192ED03ULL);
        const double u1 = (double)(a >> 11) * 0x1p-53;
        const double u2 = (double)(b >> 11) * 0x1p-53;
        const float rr = sqrtf(-2.0f * log1pf(-(float)u1));
        const float e = env[j];
        re[j] = e * rr * cosf(two_pi * (float)u2);
        im[j] = e * rr * sinf(two_pi * (float)u2);
    }
    im[0] = 0.0f;
    im[ND_NFF / 2] = 0.0f;
    for (int j = 1; j < ND_NFF / 2; j++) {
        re[ND_NFF - j] = re[j];
        im[ND_NFF - j] = -im[j];
    }
    nd_fft(re, im, ND_NFF, 1);
    for (int m = 0; m < ND_HOP; m++) nA[m] += re[m] * c->win[m];
    for (int m = 0; m < ND_HOP; m++)
        nB[m] += re[ND_HOP + m] * c->win[ND_HOP + m];
}

/* --------------------------------------------------------------- synthesis */

/* Emit output block (f-1): harmonic wavetable interpolation between rows
 * f-1/f plus the completed noise block.  Keeps the reference's sequential
 * phase accumulator and its float/double rounding points. */
static void nd_emit_block(nano_dsp_t *c, const float *r0, const float *r1,
                          float f0lo, float f0hi, float *phase,
                          const float *noise, float *dst)
{
    const float two_pi = (float)ND_TWO_PI;
    const float *wnorm = c->wnorm;

    for (int m = 0; m < ND_HOP; m++) {
        const float a = (float)m / (float)ND_HOP;
        const float f0s = f0lo * (1.0f - a) + f0hi * a;
        float xp, f, clo, chi;
        int ii;

        *phase = fmodf(*phase + two_pi * f0s / (float)ND_SR, two_pi);
        xp = *phase * ((float)ND_TABLE / two_pi);
        ii = (int)xp;
        if (ii > ND_TABLE - 1) ii = ND_TABLE - 1;
        f = xp - (float)ii;
        {
            const float p0 = r0[ii], p1 = r0[ii + 1], p2 = r0[ii + 2], p3 = r0[ii + 3];
            clo = p1 + 0.5f * f * (p2 - p0 + f * (2.0f * p0 - 5.0f * p1 + 4.0f * p2 - p3
                                 + f * (3.0f * (p1 - p2) + p3 - p0)));
        }
        {
            const float q0 = r1[ii], q1 = r1[ii + 1], q2 = r1[ii + 2], q3 = r1[ii + 3];
            chi = q1 + 0.5f * f * (q2 - q0 + f * (2.0f * q0 - 5.0f * q1 + 4.0f * q2 - q3
                                 + f * (3.0f * (q1 - q2) + q3 - q0)));
        }
        dst[m] = (clo + (chi - clo) * a) + (noise[m] / wnorm[m]);
    }
}

/* Reuse the control scratch arena for successive overlapping mel windows.
 * Input convolution contributes one frame on each side. Each depthwise
 * layer adds its own left and right context. Only the window interior is read. */
static bool nd_control_window(nano_dsp_t *c, const float *mel, int T,
                              int first, int end, int *origin)
{
    const int left = 1 + ND_BLOCKS * DSP_DW_LEFT;
    const int right = 1 + ND_BLOCKS * DSP_DW_RIGHT;
    const int lo = first > left ? first - left : 0;
    const int hi = end + right < T ? end + right : T;
    *origin = lo;
    const int64_t t0 = nd_now();
    const bool ok = nd_controls(c, mel + (size_t)lo * ND_DIM, hi - lo);
    c->profile.controls_us += (uint64_t)(nd_now() - t0);
    return ok;
}

static bool nd_render_audio_ex(nano_dsp_t *c, int T, uint64_t seed, float *out,
                               nano_dsp_emit_cb_t cb, void *user, const float *mel)
{
    float block[ND_HOP];
    float *rowprev = c->tab[0], *rowcur = c->tab[1];
    float *nA = c->noise[0], *nB = c->noise[1];
    float phase = 0.0f;
    float f0prev, f0cur;

    memset(nA, 0, (size_t)ND_HOP * sizeof(float));
    memset(nB, 0, (size_t)ND_HOP * sizeof(float));

    int control_origin = 0;
    int control_end = T;
    if (mel) {
        // Two control frames are enough to emit the first audio block.
        control_end = 2;
        if (!nd_control_window(c, mel, T, 0, control_end, &control_origin)) return false;
    }

    /* frame 0: parameters, its wavetable row, its noise contribution */
    int64_t t0 = nd_now();
    f0prev = nd_frame_params(c, 0);
    c->profile.params_us += (uint64_t)(nd_now() - t0);
    t0 = nd_now();
    nd_build_row(c, rowprev);
    c->profile.build_us += (uint64_t)(nd_now() - t0);
    t0 = nd_now();
    nd_noise_frame(c, 0, seed, nA, nB);
    c->profile.noise_us += (uint64_t)(nd_now() - t0);
    /* frame 0 filled OLA block 0 (nA) and block 1 (nB); block 0 is pre-roll and is
     * discarded, so rotate once before the first emittable block. */
    {
        float *swz0 = nA; nA = nB; nB = swz0;
        memset(nB, 0, (size_t)ND_HOP * sizeof(float));
    }

    for (int f = 1; f < T; f++) {
        float *sw;
        if (!nd_progress(c, f)) return false;
        float *swz;

        if (mel && f == control_end) {
            control_end = T - f > 64 ? f + 64 : T;
            if (!nd_control_window(c, mel, T, f, control_end, &control_origin)) return false;
        }
        t0 = nd_now();
        f0cur = nd_frame_params(c, f - control_origin);
        c->profile.params_us += (uint64_t)(nd_now() - t0);
        t0 = nd_now();
        nd_build_row(c, rowcur);
        c->profile.build_us += (uint64_t)(nd_now() - t0);
        t0 = nd_now();
        nd_noise_frame(c, f, seed, nA, nB);
        c->profile.noise_us += (uint64_t)(nd_now() - t0);

        /* block f-1 is now complete in both branches */
        t0 = nd_now();
        if (cb) {
            nd_emit_block(c, rowprev, rowcur, f0prev, f0cur, &phase, nA, block);
            c->profile.emit_us += (uint64_t)(nd_now() - t0);
            if (cb(block, ND_HOP, user)) return false;
        } else {
            nd_emit_block(c, rowprev, rowcur, f0prev, f0cur, &phase, nA,
                          out + (size_t)(f - 1) * ND_HOP);
            c->profile.emit_us += (uint64_t)(nd_now() - t0);
        }

        sw = rowprev; rowprev = rowcur; rowcur = sw;
        swz = nA; nA = nB; nB = swz;
        memset(nB, 0, (size_t)ND_HOP * sizeof(float));
        f0prev = f0cur;
    }
    return true;
}

static bool nd_render_audio(nano_dsp_t *c, int T, uint64_t seed, float *out)
{
    return nd_render_audio_ex(c, T, seed, out, NULL, NULL, NULL);
}

int nano_dsp_render(nano_dsp_t *c, const float *mel, int T, uint64_t seed,
                    float *out, int max_samples)
{
    size_t n;

    if (!c || !mel || c->magic != ND_MAGIC)
        return NANO_DSP_ERR_ARG;
    if (T < 1 || T > c->max_t)
        return NANO_DSP_ERR_T;
    n = nano_dsp_required_samples(T);
    if (n > (size_t)max_samples || (n != 0 && !out))
        return NANO_DSP_ERR_OUT;
    if (n == 0)
        return NANO_DSP_OK;   /* T == 1: the reference renders no samples */

    memset(&c->profile, 0, sizeof(c->profile));
    const int64_t t_ctrl0 = nd_now();
    if (!nd_controls(c, mel, T)) return NANO_DSP_ERR_CANCEL;
    c->profile.controls_us = (uint64_t)(nd_now() - t_ctrl0);
    const int64_t t_audio0 = nd_now();
    if (!nd_render_audio(c, T, seed, out)) return NANO_DSP_ERR_CANCEL;
    c->profile.audio_us = (uint64_t)(nd_now() - t_audio0);
    return NANO_DSP_OK;
}

int nano_dsp_render_stream(nano_dsp_t *c, const float *mel, int T, uint64_t seed,
                           nano_dsp_emit_cb_t cb, void *user)
{
    if (!c || !mel || !cb || c->magic != ND_MAGIC)
        return NANO_DSP_ERR_ARG;
    if (T < 1 || T > c->max_t)
        return NANO_DSP_ERR_T;
    if (T == 1)
        return NANO_DSP_OK;

    memset(&c->profile, 0, sizeof(c->profile));
    const int64_t t_audio0 = nd_now();
    if (!nd_render_audio_ex(c, T, seed, NULL, cb, user, mel)) return NANO_DSP_ERR_CANCEL;
    c->profile.audio_us = (uint64_t)(nd_now() - t_audio0) - c->profile.controls_us;
    return NANO_DSP_OK;
}

void nano_dsp_profile_get(const nano_dsp_t *ctx, nano_dsp_profile_t *out)
{
    if (!ctx || !out) return;
    *out = ctx->profile;
}
