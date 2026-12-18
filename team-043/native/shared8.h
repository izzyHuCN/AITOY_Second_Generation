/* 029 ZCode-D: portable C port of Q/shared.cpp shared-prefix Q8 CTC screen kernel.
 * Layout follows shared.cpp: px/stay are label-major [29][T] (row label*T + frame),
 * plan is an array of 8-byte little-endian ops {label,parent,dest,depth,tail,pad,int16 terminal}. */
#ifndef SHARED8_H
#define SHARED8_H

#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct __attribute__((packed)) {
    uint8_t label;
    uint8_t parent;
    uint8_t dest;
    uint8_t depth;
    uint8_t tail;
    uint8_t pad;
    int16_t terminal;
} shared8_op_t;

typedef void (*shared8_yield_fn)(void *ctx);

/* Returns 0 OK, -1 bad args, -2 invalid op field. Same recurrence and edge rules as
 * Q/shared.cpp run().  If yfn != NULL, yields after every yield_every_ops ops. */
int shared8_run(const int16_t *px, const int16_t *stay, int T,
                const uint8_t *plan_bytes, int op_count,
                int32_t *work, int rows, int32_t *result, int n,
                int yield_every_ops, shared8_yield_fn yfn, void *yctx,
                int *yields_out);

/* Structural check of compiled schedule: bounds for every op + terminal coverage of 0..n-1. */
int shared8_validate(const uint8_t *plan_bytes, int op_count, int rows, int n, int *terminals_seen);

#ifdef __cplusplus
}
#endif
#endif
