#pragma once
#include <stdint.h>
#include <windows.h>
static inline int64_t esp_timer_get_time(void) { LARGE_INTEGER f,t;QueryPerformanceFrequency(&f);QueryPerformanceCounter(&t);return (int64_t)(1000000.0*t.QuadPart/f.QuadPart); }
