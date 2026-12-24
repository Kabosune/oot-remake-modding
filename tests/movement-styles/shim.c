// SPDX-License-Identifier: GPL-3.0-only
// mods/movement-styles/math.h under other names, next to this PC's own functions.
#include <math.h>
static float pc_sin(float x) { return sinf(x); }
static float pc_cos(float x) { return cosf(x); }
static float pc_atan2(float y, float x) { return atan2f(y, x); }
static float pc_acos(float x) { return acosf(x); }
static float pc_hypot(float x, float y) { return hypotf(x, y); }
static float pc_ceil(float x) { return ceilf(x); }
#undef isfinite
#define fabsf my_fabsf
#define fminf my_fminf
#define fmaxf my_fmaxf
#define sqrtf my_sqrtf
#define hypotf my_hypotf
#define floorf my_floorf
#define ceilf my_ceilf
#define sinf my_sinf
#define cosf my_cosf
#define atan2f my_atan2f
#define acosf my_acosf
#include MODULE_MATH

float shim_worst(float *where);
float shim_worst(float *where) {
    float worst = 0;
    *where = 0;
#define SEE(a, b) do { float d = my_fabsf((a) - (b)); if (!(d <= worst)) worst = d, *where = x; } while (0)
    for (int i = -20000; i <= 20000; i++) {
        float x = (float)i * 0.0007f, u = (float)i / 20000;
        SEE(my_sinf(x), pc_sin(x));
        SEE(my_cosf(x), pc_cos(x));
        SEE(my_acosf(u), pc_acos(u));
        for (int k = -3; k <= 3; k++) {
            SEE(my_atan2f(x, (float)k * 1.7f), pc_atan2(x, (float)k * 1.7f));
            SEE(my_hypotf(x, (float)k), pc_hypot(x, (float)k));
        }
        SEE(my_ceilf(x), pc_ceil(x));
    }
    return worst;
}
