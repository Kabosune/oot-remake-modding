// SPDX-License-Identifier: GPL-3.0-only
// The few maths functions portable/ asks for, so that those files compile unchanged: a module is built freestanding, without a maths
// library. The build has this folder on its include path; the PC tests don't, and use the PC's own. The polynomials are Web Shooters' (wmath.h).
// tests/test_movement_styles.py measures them against the PC's.
#pragma once
#include <stdint.h>

static inline uint32_t mv_bits(float x) { union { float f; uint32_t u; } v = { x }; return v.u; }
static inline float mv_float(uint32_t u) { union { uint32_t u; float f; } v = { u }; return v.f; }
#define isfinite(x) ((mv_bits((float)(x)) & 0x7f800000u) != 0x7f800000u)

static inline float fabsf(float x) { return mv_float(mv_bits(x) & 0x7fffffffu); }
static inline float fminf(float a, float b) { return b != b || a < b ? a : b; }     // a number wins over NaN, as in C
static inline float fmaxf(float a, float b) { return b != b || a > b ? a : b; }
static inline float sqrtf(float x) {
    float r;
#ifdef __aarch64__
    __asm__("fsqrt %s0, %s1" : "=w"(r) : "w"(x));       // __builtin_sqrtf would become an import
#else
    __asm__("sqrtss %1, %0" : "=x"(r) : "x"(x));        // only when a PC test includes this file
#endif
    return r;
}
static inline float hypotf(float a, float b) { return sqrtf(a * a + b * b); }       // speeds and metres: no overflow to fear
static inline float floorf(float x) {
    if (!(fabsf(x) < 8388608.0f)) return x;
    float t = (float)(int32_t)x;
    return t > x ? t - 1 : t;
}
static inline float ceilf(float x) { return -floorf(-x); }

static inline void mv_sincos(float x, float *s, float *c) {
    if (!(fabsf(x) < 100000.0f)) x = 0;
    float n = floorf(x * 0.636619772f + 0.5f);
    float r = ((x - n * 1.5703125f) - n * 4.837512969970703125e-4f) - n * 7.54978995489188e-8f, z = r * r;
    float a = r + r * z * (-1.6666654611e-1f + z * (8.3321608736e-3f - z * 1.9515295891e-4f));
    float b = 1 - 0.5f * z + z * z * (4.166664568298827e-2f + z * (-1.388731625493765e-3f + z * 2.443315711809948e-5f));
    int q = (int)n & 3;
    *s = q == 0 ? a : q == 1 ? b : q == 2 ? -a : -b;
    *c = q == 0 ? b : q == 1 ? -a : q == 2 ? -b : a;
}
static inline float sinf(float x) { float s, c; mv_sincos(x, &s, &c); return s; }
static inline float cosf(float x) { float s, c; mv_sincos(x, &s, &c); return c; }
static inline float mv_atan(float x) {
    float a = fabsf(x), base = 0;
    if (a > 2.414213562f) { base = 1.57079632679f; a = -1 / a; }
    else if (a > 0.4142135624f) { base = 0.78539816340f; a = (a - 1) / (a + 1); }
    float z = a * a;
    float r = base + a + a * z * (-3.33329491539e-1f + z * (1.99777106478e-1f + z * (-1.38776856032e-1f + z * 8.05374449538e-2f)));
    return x < 0 ? -r : r;
}
static inline float atan2f(float y, float x) {
    if (x == 0) return y > 0 ? 1.57079632679f : y < 0 ? -1.57079632679f : 0;
    float r = mv_atan(y / x);
    return x > 0 ? r : y < 0 ? r - 3.14159265359f : r + 3.14159265359f;
}
static inline float acosf(float x) { return atan2f(sqrtf((1 - x) * (1 + x)), x); }
