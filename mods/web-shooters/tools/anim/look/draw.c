// SPDX-License-Identifier: GPL-3.0-only
// Skinning, drawing and measuring depth for look.py: plain C, no graphics card. Pictures are float RGB + depth, x right, y down.
#include <math.h>
#include <stdint.h>
#include <string.h>
#if defined(_WIN32)
#define API __declspec(dllexport)
#else
#define API __attribute__((visibility("default")))
#endif

// matrices: 12 floats a slot
API void skin(int count, int each, const int *index, const float *weight, const float *matrix, const float *p, const float *n, float *op, float *on) {
    for (int i = 0; i < count; i++) {
        float m[12] = { 0 };
        for (int k = 0; k < each; k++) {
            float w = weight[i * each + k];
            if (w > 0) for (int j = 0; j < 12; j++) m[j] += w * matrix[index[i * each + k] * 12 + j];
        }
        for (int r = 0; r < 3; r++) {
            op[i * 3 + r] = m[r * 4] * p[i * 3] + m[r * 4 + 1] * p[i * 3 + 1] + m[r * 4 + 2] * p[i * 3 + 2] + m[r * 4 + 3];
            on[i * 3 + r] = m[r * 4] * n[i * 3] + m[r * 4 + 1] * n[i * 3 + 1] + m[r * 4 + 2] * n[i * 3 + 2];
        }
    }
}

// Points in the camera's space: x, y in pixels, z = distance. Lit from the camera's upper left, a little sky from above.
API void draw(int w, int h, float *rgb, float *depth, int tris, const int *t, const float *s, const float *n, const float *uv, const uint8_t *tex, int tw, int th, const float *tint, const float *light, const float *up, float glow) {
    for (int i = 0; i < tris; i++) {
        const int *q = t + i * 3;
        const float *a = s + q[0] * 3, *b = s + q[1] * 3, *c = s + q[2] * 3;
        if (a[2] < .05f || b[2] < .05f || c[2] < .05f) continue;
        float area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
        if (fabsf(area) < 1e-6f) continue;
        int x0 = (int)floorf(fminf(a[0], fminf(b[0], c[0]))), x1 = (int)ceilf(fmaxf(a[0], fmaxf(b[0], c[0])));
        int y0 = (int)floorf(fminf(a[1], fminf(b[1], c[1]))), y1 = (int)ceilf(fmaxf(a[1], fmaxf(b[1], c[1])));
        if (x0 < 0) x0 = 0;
        if (y0 < 0) y0 = 0;
        if (x1 > w - 1) x1 = w - 1;
        if (y1 > h - 1) y1 = h - 1;
        for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
            float px = (float)x + .5f, py = (float)y + .5f;
            float u = ((b[0] - px) * (c[1] - py) - (b[1] - py) * (c[0] - px)) / area, v = ((c[0] - px) * (a[1] - py) - (c[1] - py) * (a[0] - px)) / area, r = 1 - u - v;
            if (u < 0 || v < 0 || r < 0) continue;
            float z = 1 / (u / a[2] + v / b[2] + r / c[2]);
            if (z >= depth[y * w + x]) continue;
            float k[3] = { u * z / a[2], v * z / b[2], r * z / c[2] }, col[3] = { tint[0], tint[1], tint[2] };
            if (tex) {
                float tu = 0, tv = 0;
                for (int j = 0; j < 3; j++) tu += k[j] * uv[q[j] * 2], tv += k[j] * uv[q[j] * 2 + 1];
                int ix = (int)((tu - floorf(tu)) * (float)tw) % tw, iy = (int)((tv - floorf(tv)) * (float)th) % th;
                const uint8_t *e = tex + (iy * tw + ix) * 4;
                for (int j = 0; j < 3; j++) { float g = (float)e[j] / 255; col[j] *= g * g; }
            }
            float m[3];
            for (int j = 0; j < 3; j++) m[j] = k[0] * n[q[0] * 3 + j] + k[1] * n[q[1] * 3 + j] + k[2] * n[q[2] * 3 + j];
            float l = sqrtf(m[0] * m[0] + m[1] * m[1] + m[2] * m[2]) + 1e-9f, d = (m[0] * light[0] + m[1] * light[1] + m[2] * light[2]) / l, sky = (m[0] * up[0] + m[1] * up[1] + m[2] * up[2]) / l;
            float lit = glow + (1 - glow) * (.34f + .16f * sky + .95f * (d > 0 ? d : 0));
            depth[y * w + x] = z;
            for (int j = 0; j < 3; j++) rgb[(y * w + x) * 3 + j] = col[j] * lit;
        }
    }
}

// How deep points are under a surface given as points with normals (it doesn't have to be closed): the nearest one decides.
API void inside(int count, const float *p, int others, const float *q, const float *n, float most, float *deep) {
    for (int i = 0; i < count; i++) {
        float best = most * most;
        int at = -1;
        for (int k = 0; k < others; k++) {
            float x = p[i * 3] - q[k * 3], y = p[i * 3 + 1] - q[k * 3 + 1], z = p[i * 3 + 2] - q[k * 3 + 2], d = x * x + y * y + z * z;
            if (d < best) best = d, at = k;
        }
        deep[i] = 0;
        if (at < 0) continue;
        float d = -((p[i * 3] - q[at * 3]) * n[at * 3] + (p[i * 3 + 1] - q[at * 3 + 1]) * n[at * 3 + 1] + (p[i * 3 + 2] - q[at * 3 + 2]) * n[at * 3 + 2]);
        if (d > 0) deep[i] = d;
    }
}
