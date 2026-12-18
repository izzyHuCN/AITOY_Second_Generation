#include "shared8.h"

#include <string.h>

int shared8_run(const int16_t *px, const int16_t *stay, int T,
                const uint8_t *plan_bytes, int op_count,
                int32_t *work, int rows, int32_t *result, int n,
                int yield_every_ops, shared8_yield_fn yfn, void *yctx,
                int *yields_out)
{
    if (!px || !stay || !plan_bytes || !work || !result || T < 1 || T > 801 ||
        rows < 2 || n < 1 || op_count < 1) {
        return -1;
    }
    const int stride = T + 1;
    work[0] = 0;
    for (int i = 1; i <= T; i++) {
        work[i] = work[i - 1] + px[i - 1];
    }
    int yc = 0;
    if (yield_every_ops <= 0) {
        yield_every_ops = op_count;
    }
    for (int j = 0; j < op_count; j++) {
        shared8_op_t o;
        memcpy(&o, plan_bytes + (size_t)j * 8, sizeof(o));
        if (o.label < 1 || o.label > 28 || o.parent >= rows || o.dest >= rows ||
            !o.depth || o.depth > 64 || (o.terminal >= n)) {
            return -2;
        }
        int last = T - o.tail;
        if (o.depth > last) {
            if (o.terminal >= 0) {
                result[o.terminal] = -1000000000;
            }
        } else {
            int32_t *p = work + (size_t)o.parent * stride;
            int32_t *dst = work + (size_t)o.dest * stride;
            const int16_t *x = px + (size_t)o.label * T;
            const int16_t *s = stay + (size_t)o.label * T;
            int i = (int)o.depth - 1;
            int32_t next = p[i] + x[i];
            for (++i; i < last; i++) {
                int32_t emit = p[i] + x[i];
                dst[i] = next;
                int32_t stayv = next + s[i];
                next = (stayv > emit) ? stayv : emit;
            }
            dst[last] = next;
            if (o.terminal >= 0) {
                result[o.terminal] = next;
            }
        }
        if (yfn && ((j + 1) % yield_every_ops) == 0) {
            yfn(yctx);
            yc++;
        }
    }
    if (yields_out) {
        *yields_out = yc;
    }
    return 0;
}

int shared8_validate(const uint8_t *plan_bytes, int op_count, int rows, int n, int *terminals_seen)
{
    if (!plan_bytes || op_count < 1 || rows < 2 || n < 1 || n > 1000) {
        return -1;
    }
    unsigned char seen[1000];
    memset(seen, 0, sizeof(seen));
    int count_seen = 0;
    for (int j = 0; j < op_count; j++) {
        shared8_op_t o;
        memcpy(&o, plan_bytes + (size_t)j * 8, sizeof(o));
        if (o.label < 1 || o.label > 28 || o.parent >= rows || o.dest >= rows ||
            o.depth < 1 || o.depth > 64 || o.pad != 0) {
            return -2;
        }
        if (o.terminal >= n || o.terminal < -1) {
            return -3;
        }
        if (o.terminal >= 0) {
            if (seen[o.terminal]) {
                return -4;
            }
            seen[o.terminal] = 1;
            count_seen++;
        }
    }
    for (int i = 0; i < n; i++) {
        if (!seen[i]) {
            return -5;
        }
    }
    if (terminals_seen) {
        *terminals_seen = count_seen;
    }
    return 0;
}
