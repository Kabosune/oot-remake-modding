// SPDX-License-Identifier: GPL-3.0-only
// Emotes: the numbers its bones need.
#pragma once
#include "emotes.h"

static inline float root2(float v) {               // __builtin_sqrtf would become an import
    float out;
    __asm__("fsqrt %s0, %s1" : "=w"(out) : "w"(v > 0 ? v : 0));
    return out;
}
static inline V3 add(V3 a, V3 b) { return (V3){ a.x + b.x, a.y + b.y, a.z + b.z }; }
static inline V3 sub(V3 a, V3 b) { return (V3){ a.x - b.x, a.y - b.y, a.z - b.z }; }
static inline V3 mul(V3 a, float k) { return (V3){ a.x * k, a.y * k, a.z * k }; }
static inline float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline V3 cross(V3 a, V3 b) { return (V3){ a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x }; }
static inline V3 unit(V3 a, V3 otherwise) { float n = root2(dot(a, a)); return n > 1e-5f ? mul(a, 1 / n) : otherwise; }
static inline float qdot(Quat a, Quat b) { return a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w; }
static inline Quat qunit(Quat q) { float n = root2(qdot(q, q)); return n > 1e-6f ? (Quat){ q.x / n, q.y / n, q.z / n, q.w / n } : (Quat){ 0, 0, 0, 1 }; }
static inline Quat qconj(Quat q) { return (Quat){ -q.x, -q.y, -q.z, q.w }; }
static inline Quat qmul(Quat a, Quat b) {
    return (Quat){ a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y, a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x,
                   a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w, a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z };
}
static inline V3 turn(Quat q, V3 v) { V3 u = { q.x, q.y, q.z }, t = mul(cross(u, v), 2); return add(add(v, mul(t, q.w)), cross(u, t)); }
static inline Quat qmix(Quat a, Quat b, float t) {
    float k = qdot(a, b) < 0 ? -t : t, r = 1 - t;
    return qunit((Quat){ a.x * r + b.x * k, a.y * r + b.y * k, a.z * r + b.z * k, a.w * r + b.w * k });
}
static inline Quat between(V3 a, V3 b) {           // the smallest turn from one direction to another; they are never opposite here
    V3 c = cross(a, b);
    return qunit((Quat){ c.x, c.y, c.z, 1 + dot(a, b) });
}

typedef struct { float m[3][4]; } Mtx;      // the game's: rows, the place in the 4th column
static inline V3 place(const Mtx *t) { return (V3){ t->m[0][3], t->m[1][3], t->m[2][3] }; }
static inline Quat turn_of(const Mtx *t) {         // without the scale
    V3 c[3];
    for (int k = 0; k < 3; k++)
        c[k] = unit((V3){ t->m[0][k], t->m[1][k], t->m[2][k] }, (V3){ k == 0, k == 1, k == 2 });
    float xx = c[0].x, yy = c[1].y, zz = c[2].z;
    if (xx + yy + zz > 0) return qunit((Quat){ c[1].z - c[2].y, c[2].x - c[0].z, c[0].y - c[1].x, 1 + xx + yy + zz });
    if (xx > yy && xx > zz) return qunit((Quat){ 1 + xx - yy - zz, c[1].x + c[0].y, c[2].x + c[0].z, c[1].z - c[2].y });
    if (yy > zz) return qunit((Quat){ c[1].x + c[0].y, 1 + yy - xx - zz, c[2].y + c[1].z, c[2].x - c[0].z });
    return qunit((Quat){ c[2].x + c[0].z, c[2].y + c[1].z, 1 + zz - xx - yy, c[0].y - c[1].x });
}
static inline Mtx matrix(Quat q, V3 p) {
    float x = q.x, y = q.y, z = q.z, w = q.w;
    return (Mtx){ { { 1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), p.x },
                    { 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), p.y },
                    { 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), p.z } } };
}
