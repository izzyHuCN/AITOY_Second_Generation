#pragma once
#define _USE_MATH_DEFINES
#define NOMINMAX
#include <stdlib.h>
#include <errno.h>
#include <time.h>
#include <windows.h>

/* Win64 malloc meets the upstream host's requested 16-byte alignment. */
static inline int posix_memalign(void **out, size_t alignment, size_t bytes)
{
    if (alignment != 16) return EINVAL;
    void *memory = malloc(bytes);
    if (!memory) return ENOMEM;
    *out = memory;
    return 0;
}

#define CLOCK_MONOTONIC 1
static inline int clock_gettime(int clock_id, struct timespec *stamp)
{
    LARGE_INTEGER counter, frequency;
    (void)clock_id;
    QueryPerformanceCounter(&counter);
    QueryPerformanceFrequency(&frequency);
    stamp->tv_sec = (time_t)(counter.QuadPart / frequency.QuadPart);
    stamp->tv_nsec = (long)((counter.QuadPart % frequency.QuadPart) * 1000000000LL / frequency.QuadPart);
    return 0;
}
