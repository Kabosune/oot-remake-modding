// A stand-in for the game's physics ray cast, for tests/test_web_shooters_game.py. Linked at fixed addresses: ray_cast inside
// the fake main where the real one sits, the rest in its own region. The world is a floor, and boxes the test fills in.
// The query's layout is the one in docs/physics-rays.md, written down again here on purpose: if the mod's own copy is
// changed by accident, this one doesn't follow.
#include <stdint.h>

#define F(p, off) (*(float *)((char *)(p) + (off)))
#define U32(p, off) (*(uint32_t *)((char *)(p) + (off)))
#define U64(p, off) (*(uint64_t *)((char *)(p) + (off)))

typedef struct { float lo[3], hi[3]; uint64_t body; uint32_t material, on; } Box;
Box ray_boxes[8];
uint64_t ray_tags[8];
int ray_calls, ray_bad;            // bad: a query the real function couldn't have used
uint32_t ray_own, ray_ignore;      // the newest query's filter
uint64_t ray_layers;
uint64_t ray_vtable, ray_filter_vtable;

__attribute__((section(".fake_ray"))) int ray_cast(char *q, int zero) {
    ray_calls++;
    char *f = (char *)U64(q, 0x60);
    if (zero || U64(q, 0) != ray_vtable || f != q + 0x128 || U64(f, 0) != ray_filter_vtable || U32(q, 0x90) != 1 ||
        U32(q, 0x114) != 1 || (q[0x118] & 8) || U32(q, 0x3C) != 0xBF800000 || U64(q, 0x158) != 1) {
        ray_bad++;
        return 0;
    }
    ray_own = U32(f, 8), ray_ignore = U32(f, 12), ray_layers = U64(f, 16);
    float a[3], d[3], best = 2, n[3] = { 0, 0, 0 };
    const Box *hit = 0;
    for (int i = 0; i < 3; i++)
        a[i] = F(q, 8 + 4 * i), d[i] = F(q, 0x14 + 4 * i) - a[i];
    for (int b = 0; b < 8; b++) {
        const Box *box = &ray_boxes[b];
        if (!box->on)
            continue;
        float in = 0, out = 1;
        int side = -1;
        for (int i = 0; i < 3 && in <= out; i++) {
            if (d[i] > -1e-6f && d[i] < 1e-6f) {
                if (a[i] < box->lo[i] || a[i] > box->hi[i])
                    out = -1;
                continue;
            }
            float t0 = (box->lo[i] - a[i]) / d[i], t1 = (box->hi[i] - a[i]) / d[i];
            if (t0 > t1) { float t = t0; t0 = t1; t1 = t; }
            if (t0 > in) in = t0, side = i;
            if (t1 < out) out = t1;
        }
        if (side < 0 || in > out || in >= best)      // from inside a box there is no hit
            continue;
        best = in, hit = box;
        n[0] = n[1] = n[2] = 0;
        n[side] = d[side] > 0 ? -1.0f : 1.0f;
    }
    if (!hit)
        return 0;
    q[0x20] = 1;
    for (int i = 0; i < 3; i++)
        F(q, 0x24 + 4 * i) = a[i] + d[i] * best, F(q, 0x30 + 4 * i) = n[i];
    F(q, 0x3C) = best;
    U32(q, 0x48) = hit->material;
    U64(q, 0x50) = ray_tags[hit - ray_boxes];
    U64(q, 0x178) = hit->body;
    return 1;
}
