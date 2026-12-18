#include "zq_core.h"

#include <math.h>
#include <string.h>

typedef struct ZqTop3 {
    float s[3];
    int idx[3];
    int n;
} ZqTop3;

static int qbetter(float a, int ai, float b, int bi) {
    return a > b || (a == b && ai < bi);
}

static void qtop3_add(ZqTop3* t, float score, int index) {
    if (t->n < 3) {
        t->s[t->n] = score;
        t->idx[t->n] = index;
        t->n++;
    } else {
        int w = 0;
        for (int k = 1; k < 3; ++k)
            if (qbetter(t->s[w], t->idx[w], t->s[k], t->idx[k])) w = k;
        if (qbetter(score, index, t->s[w], t->idx[w])) {
            t->s[w] = score;
            t->idx[w] = index;
        }
    }
    for (int a = 0; a < t->n; ++a)
        for (int b = a + 1; b < t->n; ++b)
            if (qbetter(t->s[b], t->idx[b], t->s[a], t->idx[a])) {
                float ts = t->s[a]; t->s[a] = t->s[b]; t->s[b] = ts;
                int ti = t->idx[a]; t->idx[a] = t->idx[b]; t->idx[b] = ti;
            }
}

static inline void zq_init_table(ZqEngine* e) {
    for (int i = 0; i <= 2048; ++i)
        e->table[i] = int16_t(lround(double(ZQ_SCALE) * log1p(exp(-double(i) / 128.0))));
}

/* Q12 logadd with explicit -inf sentinel; never adds the table to a sentinel. */
static inline int32_t qadd(const ZqEngine* e, int32_t x, int32_t y) {
    if (x == ZQ_NEG) return y;
    if (y == ZQ_NEG) return x;
    int32_t m = x > y ? x : y;
    int32_t d = x > y ? x - y : y - x;  /* both in [ZQ_NEG,0]; diff fits int32 */
    if (d >= 16 * ZQ_SCALE) return m;
    int idx = (d + 16) >> 5;
    if (idx < 0) idx = 0;
    if (idx > 2048) idx = 2048;
    int32_t v = m + int32_t(e->table[idx]);
    return v > 0 ? 0 : v;
}

static inline int32_t qplus(int32_t a, int32_t b) {
    if (a == ZQ_NEG) return ZQ_NEG;
    int64_t s = int64_t(a) + int64_t(b);
    if (s < int64_t(ZQ_NEG)) return ZQ_NEG;
    if (s > 0) return 0;
    return int32_t(s);
}

size_t zq_workspace_bytes(int n_labels, int max_label_len, int chunk) {
    (void)n_labels; (void)max_label_len; (void)chunk;
    return 0;
}

int zq_init(ZqEngine* e, const int32_t* ids, const uint32_t* offsets,
            const uint8_t* intents, const uint16_t* repeats,
            int n_labels, int vocab, int max_label_len,
            void* workspace, size_t workspace_bytes, const ZdConfig* cfg) {
    (void)workspace; (void)workspace_bytes;
    if (!e || !ids || !offsets || !intents || !repeats || !cfg) return ZQ_ERR_ARGS;
    if (n_labels <= 0 || vocab <= 0 || max_label_len <= 0) return ZQ_ERR_ARGS;
    if (max_label_len > ZQ_MAX_LABEL) return ZQ_ERR_ARGS;  /* explicit, no truncation */
    if (cfg->chunk <= 0 || cfg->chunk > 256) return ZQ_ERR_ARGS;
    if (cfg->approx_logadd && (!cfg->logadd_table || cfg->logadd_entries < 2))
        return ZQ_ERR_ARGS;
    for (int i = 0; i < n_labels; ++i) {
        if (offsets[i] > offsets[i + 1]) return ZQ_ERR_ARGS;
        if (int(offsets[i + 1] - offsets[i]) > max_label_len) return ZQ_ERR_ARGS;
        if (intents[i] >= 62) return ZQ_ERR_ARGS;
        if (int(repeats[i]) > int(offsets[i + 1] - offsets[i])) return ZQ_ERR_ARGS;
    }
    for (uint32_t i = 0; i < offsets[n_labels]; ++i)
        if (ids[i] < 0 || ids[i] >= vocab) return ZQ_ERR_ARGS;
    memset(e, 0, sizeof(*e));
    e->ids = ids;
    e->offsets = offsets;
    e->intents = intents;
    e->repeats = repeats;
    e->n_labels = n_labels;
    e->vocab = vocab;
    e->max_label_len = max_label_len;
    e->initialized = 1;
    zq_init_table(e);
    return ZQ_OK;
}

void zq_reset(ZqEngine* e) {
    if (!e) return;
    e->stats.alpha_cells = 0;
    e->stats.full_cells = 0;
    e->stats.logadd_calls = 0;
    e->stats.chunks = 0;
}

static int validate_q(const int32_t* q, int T, int V) {
    int64_t n = int64_t(T) * V;
    const int32_t lo = int32_t(ZQ_MIN_LOGPROB) * ZQ_SCALE;
    for (int64_t i = 0; i < n; ++i)
        if (q[i] > 0 || q[i] < lo) return ZQ_ERR_INPUT;
    return ZQ_OK;
}

/* One label with two rolling rows. Returns raw logP float or -INFINITY. */
static float score_label(ZqEngine* e, int li, const int32_t* q, int T, int V) {
    int start = int(e->offsets[li]);
    int L = int(e->offsets[li + 1]) - start;
    if (L <= 0 || T <= 0) return -INFINITY;
    if (T < L + int(e->repeats[li])) return -INFINITY;
    int S = 2 * L + 1;
    int32_t* a = e->alpha;
    for (int s = 0; s < S; ++s) a[s] = ZQ_NEG;
    a[0] = 0;
    const int32_t* ids = e->ids + start;
    for (int t = 0; t < T; ++t) {
        const int32_t* qt = q + size_t(t) * V;
        int32_t qb = qt[0];
        int hi = (L < t + 1) ? L : t + 1;
        int lo = L - (T - 1 - t);
        if (lo < 1) lo = 1;
        for (int j = hi; j >= lo; --j) {
            int i = 2 * j;
            int32_t e1 = qadd(e, a[i], a[i - 1]);
            a[i] = qplus(e1, qb);
            int32_t m = qadd(e, a[i - 1], a[i - 2]);
            if (j > 1 && ids[j - 1] != ids[j - 2]) m = qadd(e, m, a[i - 3]);
            a[i - 1] = qplus(m, qt[ids[j - 1]]);
        }
        a[0] = qplus(a[0], qb);
    }
    int32_t rawq = qadd(e, a[2 * L], a[2 * L - 1]);
    if (rawq == ZQ_NEG) return -INFINITY;
    return float(rawq) / float(ZQ_SCALE);
}

int zq_convert(const float* logp, int T, int V, int32_t* q12) {
    if (!logp || T < 0 || V <= 0) return ZQ_ERR_ARGS;
    if (T > 0 && !q12) return ZQ_ERR_ARGS;
    if (T > ZQ_MAX_FRAMES) return ZQ_ERR_TOO_LONG;
    int64_t n = int64_t(T) * V;
    for (int64_t i = 0; i < n; ++i) {
        float x = logp[i];
        if (!isfinite(x) || x < ZQ_MIN_LOGPROB || x > 0.0f) return ZQ_ERR_INPUT;
        q12[i] = int32_t(lround(double(x) * ZQ_SCALE));
    }
    return ZQ_OK;
}

int zq_score_all(ZqEngine* e, const int32_t* q12, int T, int V, float* raw_out) {
    if (!e || !e->initialized || !raw_out || (T > 0 && !q12) || V != e->vocab || T < 0)
        return ZQ_ERR_ARGS;
    if (T > ZQ_MAX_FRAMES) return ZQ_ERR_TOO_LONG;
    if (T > 0) {
        int rc = validate_q(q12, T, V);
        if (rc) return rc;
    }
    for (int li = 0; li < e->n_labels; ++li)
        raw_out[li] = (T > 0) ? score_label(e, li, q12, T, V) : -INFINITY;
    return ZQ_OK;
}

static int finish_result(ZqEngine* e, const ZqTop3* top, const float* best_s,
                         const int* best_i, ZdResult* out) {
    memset(out, 0, sizeof(*out));
    out->count = top->n;
    for (int k = 0; k < top->n; ++k) {
        out->top3[k].index = top->idx[k];
        out->top3[k].norm = top->s[k];
        int len = int(e->offsets[top->idx[k] + 1] - e->offsets[top->idx[k]]);
        out->top3[k].raw = top->s[k] * (float)len;
    }
    int bi[3] = {-1, -1, -1};
    for (int it = 0; it <= 61; ++it) {
        if (best_i[it] < 0) continue;
        int w = 0;
        for (int k = 1; k < 3; ++k) {
            if (bi[k] < 0) { w = k; break; }
            if (best_s[bi[k]] < best_s[bi[w]] ||
                (best_s[bi[k]] == best_s[bi[w]] && bi[k] < bi[w])) w = k;
        }
        if (bi[w] < 0) bi[w] = it;
        else if (best_s[it] > best_s[bi[w]] ||
                 (best_s[it] == best_s[bi[w]] && it < bi[w])) bi[w] = it;
        for (int x = 0; x < 2; ++x)
            for (int y = x + 1; y < 3; ++y)
                if (bi[y] >= 0 && (bi[x] < 0 || best_s[bi[y]] > best_s[bi[x]] ||
                    (best_s[bi[y]] == best_s[bi[x]] && bi[y] < bi[x]))) {
                    int t = bi[x]; bi[x] = bi[y]; bi[y] = t;
                }
    }
    for (int k = 0; k < 3; ++k) {
        int it = bi[k];
        if (it < 0) continue;
        int ix = best_i[it];
        out->intent_top3[out->intent_count] = it;
        out->intent_best_index[out->intent_count] = ix;
        out->intent_best_norm[out->intent_count] = best_s[it];
        out->intent_count++;
    }
    return 0;
}

int zq_rank(ZqEngine* e, const float* raw_out, ZdResult* out) {
    if (!e || !e->initialized || !raw_out || !out) return ZQ_ERR_ARGS;
    ZqTop3 top = {{-INFINITY, -INFINITY, -INFINITY}, {-1, -1, -1}, 0};
    float best_s[64];
    int best_i[64];
    for (int i = 0; i < 64; ++i) { best_s[i] = -INFINITY; best_i[i] = -1; }
    for (int li = 0; li < e->n_labels; ++li) {
        int len = int(e->offsets[li + 1] - e->offsets[li]);
        float raw = raw_out[li];
        float norm = len > 0 ? raw / (float)len : -INFINITY;
        qtop3_add(&top, norm, li);
        int it = e->intents[li];
        if (best_i[it] < 0 || norm > best_s[it] ||
            (norm == best_s[it] && li < best_i[it])) {
            best_s[it] = norm;
            best_i[it] = li;
        }
    }
    return finish_result(e, &top, best_s, best_i, out);
}

int zq_process(ZqEngine* e, const int32_t* q12, int T, int V, ZdResult* out) {
    if (!e || !e->initialized || !out || (T > 0 && !q12) || V != e->vocab || T < 0)
        return ZQ_ERR_ARGS;
    if (T > ZQ_MAX_FRAMES) return ZQ_ERR_TOO_LONG;
    if (T > 0) {
        int rc = validate_q(q12, T, V);
        if (rc) return rc;
    }
    ZqTop3 top = {{-INFINITY, -INFINITY, -INFINITY}, {-1, -1, -1}, 0};
    float best_s[64];
    int best_i[64];
    for (int i = 0; i < 64; ++i) { best_s[i] = -INFINITY; best_i[i] = -1; }
    for (int li = 0; li < e->n_labels; ++li) {
        int len = int(e->offsets[li + 1] - e->offsets[li]);
        float raw = (T > 0) ? score_label(e, li, q12, T, V) : -INFINITY;
        float norm = len > 0 ? raw / (float)len : -INFINITY;
        qtop3_add(&top, norm, li);
        int it = e->intents[li];
        if (best_i[it] < 0 || norm > best_s[it] ||
            (norm == best_s[it] && li < best_i[it])) {
            best_s[it] = norm;
            best_i[it] = li;
        }
    }
    return finish_result(e, &top, best_s, best_i, out);
}
