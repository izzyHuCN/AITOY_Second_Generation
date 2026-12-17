#include "coarse8.h"

#include <math.h>

int coarse8_scores(const int16_t *x, const int16_t *stay, int T,
                   const uint8_t *labels, const uint32_t *offsets, int n_labels,
                   int32_t *scores_out, int yield_every, coarse8_yield_fn yfn,
                   void *yctx, int *yields_done_out)
{
    if (!x || !stay || !labels || !offsets || !scores_out || T <= 0 || T > COARSE8_MAX_T ||
        n_labels <= 0 || offsets[0] != 0) {
        return -1;
    }
    int yc = 0;
    if (yield_every <= 0) {
        yield_every = n_labels;
    }
    for (int i = 0; i < n_labels; i++) {
        int n = (int)(offsets[i + 1] - offsets[i]);
        if (n < 1 || n > COARSE8_MAX_LEN) {
            return -2;
        }
        const uint8_t *w = labels + offsets[i];
        for (int j = 0; j < n; j++) {
            if (w[j] < 1 || w[j] > 28) {
                return -3;
            }
        }
        int32_t a[COARSE8_MAX_LEN + 1];
        for (int j = 0; j <= n; j++) {
            a[j] = COARSE8_NEG;
        }
        a[0] = 0;
        for (int t = 0; t < T; t++) {
            const int16_t *p = x + (size_t)t * COARSE8_VOCAB;
            const int16_t *b = stay + (size_t)t * COARSE8_VOCAB;
            int hi = (t + 1 < n) ? (t + 1) : n;
            int lo = n - (T - 1 - t);
            if (lo < 1) {
                lo = 1;
            }
            for (int j = hi; j >= lo; j--) {
                int v = w[j - 1];
                int32_t s = a[j] + (int32_t)b[v];
                int32_t adv = a[j - 1] + (int32_t)p[v];
                a[j] = (s > adv) ? s : adv;
            }
            a[0] += (int32_t)p[0];
        }
        scores_out[i] = (n > T) ? COARSE8_NEG : a[n];
        if (yfn && ((i + 1) % yield_every) == 0) {
            yfn(yctx);
            yc++;
        }
    }
    if (yields_done_out) {
        *yields_done_out = yc;
    }
    return 0;
}

static int16_t q8_from_float(float v)
{
    float r = rintf(v * 256.0f);
    if (r < -32767.0f) {
        r = -32767.0f;
    }
    if (r > 0.0f) {
        r = 0.0f;
    }
    return (int16_t)r;
}

void coarse8_convert(const float *logp, int T, int16_t *x, int16_t *stay)
{
    for (int t = 0; t < T; t++) {
        const float *row = logp + (size_t)t * COARSE8_VOCAB;
        float b0 = row[0];
        for (int v = 0; v < COARSE8_VOCAB; v++) {
            float p = row[v];
            x[(size_t)t * COARSE8_VOCAB + v] = q8_from_float(p);
            float m = p > b0 ? p : b0;
            float d = fabsf(p - b0);
            float la = m + log1pf(expf(-d));
            stay[(size_t)t * COARSE8_VOCAB + v] = q8_from_float(la);
        }
    }
}

int coarse8_select(const int32_t *scores, const uint32_t *offsets,
                   const uint16_t *repeats, int n_labels, int T, int K,
                   int32_t *top_idx_out)
{
    if (!scores || !offsets || !repeats || !top_idx_out || K <= 0 || K > COARSE8_MAX_K || K > n_labels) {
        return -1;
    }
    double s[COARSE8_MAX_K];
    int cnt = 0;
    for (int i = 0; i < n_labels; i++) {
        int len = (int)(offsets[i + 1] - offsets[i]);
        double sv;
        if (len <= 0 || len + (int)repeats[i] > T) {
            sv = -INFINITY;
        } else {
            sv = (double)scores[i] / (double)len;
        }
        int pos = cnt;
        for (int j = 0; j < cnt; j++) {
            if (sv > s[j]) {
                pos = j;
                break;
            }
        }
        if (cnt < K) {
            for (int j = cnt; j > pos; j--) {
                s[j] = s[j - 1];
                top_idx_out[j] = top_idx_out[j - 1];
            }
            s[pos] = sv;
            top_idx_out[pos] = i;
            cnt++;
        } else if (pos < K) {
            for (int j = K - 1; j > pos; j--) {
                s[j] = s[j - 1];
                top_idx_out[j] = top_idx_out[j - 1];
            }
            s[pos] = sv;
            top_idx_out[pos] = i;
        }
    }
    return cnt;
}
