// SPDX-License-Identifier: GPL-3.0-only
// A small fake game for the swing core: solid shapes cut out by planes, one actor that moves, a Link with the game's own gravity.
// No libc, so the same code also runs as an AArch64 build.
#pragma once
#include "web.h"
#include "clips.h"
#include "wmath.h"

#ifndef WEB_TUNE_IN_WEB_H // as in swing.c
typedef struct { float scale, range, strength, gravity, wait, camera; } WebTune;
extern WebTune web_tune;
#endif

enum { MAX_SOLID = 400 };
typedef struct { V3 n[6]; float d[6]; int planes; uint64_t actor; bool target_only; } Solid; // inside: dot(n, p) <= d for all
static Solid solids[MAX_SOLID]; static int n_solids;
static long rays; static bool ray_nan;

static Solid *box(float x0, float y0, float z0, float x1, float y1, float z1) {
    Solid *s = &solids[n_solids++]; *s = (Solid){ .planes = 6 };
    s->n[0] = v3(1, 0, 0); s->d[0] = x1; s->n[1] = v3(-1, 0, 0); s->d[1] = -x0;
    s->n[2] = v3(0, 1, 0); s->d[2] = y1; s->n[3] = v3(0, -1, 0); s->d[3] = -y0;
    s->n[4] = v3(0, 0, 1); s->d[4] = z1; s->n[5] = v3(0, 0, -1); s->d[5] = -z0;
    return s;
}
static void slope(float x0, float z0, float x1, float z1, float low, float high) { // a hill: its top climbs from low (at z1) to high (at z0)
    Solid *s = box(x0, low - 50, z0, x1, 0, z1); V3 n = v_unit(v3(0, z1 - z0, high - low), v3(0, 1, 0));
    s->n[2] = n; s->d[2] = n.y * low + n.z * z1;
}
static struct { bool there; V3 p; float yaw; V3 half; Solid *solid; uint64_t id; } actor;
static void place_actor(void) {
    if (!actor.solid) return;
    V3 a = v_sub(actor.p, actor.half), b = v_add(actor.p, actor.half); int keep = n_solids; Solid *s = actor.solid;
    if (!actor.there) a = b = v3(0, -9999, 0);
    n_solids = (int)(s - solids); box(a.x, a.y, a.z, b.x, b.y, b.z)->actor = actor.id; n_solids = keep;
}
static bool inside(V3 p, float margin) { // deeper than margin in a fixed solid
    for (int i = 0; i < n_solids; i++) {
        const Solid *s = &solids[i]; bool in = !s->actor && !s->target_only;
        for (int k = 0; k < s->planes && in; k++) in = v_dot(s->n[k], p) < s->d[k] - margin;
        if (in) return true;
    }
    return false;
}
static bool trace(V3 a, V3 b, int kind, bool actors, WebHit *hit) {
    float best = 1; V3 way = v_sub(b, a), n = v3(0, 0, 0); uint64_t who = 0; bool any = false;
    for (int i = 0; i < n_solids; i++) {
        const Solid *s = &solids[i]; float t0 = 0, t1 = 1; int in = -1; bool ok = !(s->target_only && kind == WEB_RAY_SOLID) && (actors || !s->actor);
        for (int k = 0; k < s->planes && ok; k++) {
            float speed = v_dot(s->n[k], way), over = v_dot(s->n[k], a) - s->d[k];
            if (wm_abs(speed) < 1e-9f) { ok = over <= 0; continue; }
            float t = -over / speed;
            if (speed < 0) { if (t > t0) { t0 = t; in = k; } } else if (t < t1) t1 = t;
            ok = t0 <= t1;
        }
        if (ok && in >= 0 && t0 < best) { best = t0; n = s->n[in]; who = s->actor; any = true; }
    }
    if (any && hit) *hit = (WebHit){ v_mad(a, way, best), n, best * v_len(way), who };
    return any;
}
bool web_ray(V3 a, V3 b, int kind, WebHit *hit) {
    rays++;
    bool any = trace(a, b, kind, true, hit);
    if (any && ray_nan && rays % 7 == 0) hit->pos.x = wm_from_bits(0x7fc00000);
    return any;
}
bool web_actor_to_world(uint64_t id, V3 l, V3 *w) {
    float s, c; wm_sincos(actor.yaw, &s, &c);
    if (id != actor.id || !actor.there) return false;
    *w = v3(actor.p.x + l.x * c + l.z * s, actor.p.y + l.y, actor.p.z - l.x * s + l.z * c); return true;
}
bool web_actor_to_local(uint64_t id, V3 w, V3 *l) {
    float s, c; wm_sincos(actor.yaw, &s, &c); V3 d = v_sub(w, actor.p);
    if (id != actor.id || !actor.there) return false;
    *l = v3(d.x * c - d.z * s, d.y, d.x * s + d.z * c); return true;
}

// ---- places ----
static void clear_world(void) { n_solids = 0; actor.solid = 0; actor.there = false; rays = 0; ray_nan = false; }
static void add_actor(V3 p, V3 half) { actor.there = true; actor.id = 77; actor.p = p; actor.half = half; actor.yaw = 0; actor.solid = &solids[n_solids]; n_solids++; place_actor(); }
static void city(float s) { // a street between two rows of towers, s = its size
    box(-500 * s, -5 * s, -900 * s, 500 * s, 0, 500 * s);
    for (int i = 0; i <= 20; i++) {
        float z = -(float)i * 40 * s;
        box(-42 * s, 0, z - 34 * s, -12 * s, (float)(40 + i * 37 % 50) * s, z); box(12 * s, 0, z - 34 * s, 42 * s, (float)(35 + i * 23 % 60) * s, z);
    }
    box(-12 * s, 0, -830 * s, 12 * s, 60 * s, -800 * s);
}
static void field(void) { // open ground with trees (trunk and crown), a hill, a cliff far off
    box(-300, -5, -300, 300, 0, 300); slope(-300, -160, 300, -80, 0, 25); box(-300, 0, -200, 300, 60, -160);
    uint32_t r = 12345;
    for (int i = 0; i < 40; i++) {
        r = r * 1664525u + 1013904223u; float x = (float)(r >> 16) / 65536 * 200 - 100; r = r * 1664525u + 1013904223u; float z = (float)(r >> 16) / 65536 * 200 - 70;
        if (x * x + z * z < 40) continue;
        box(x - 0.4f, 0, z - 0.4f, x + 0.4f, 7, z + 0.4f); box(x - 3, 5, z - 3, x + 3, 11, z + 3)->target_only = i % 2; // every second crown is leaves only
    }
}
static void village(void) { // houses 6 m high with lanes, a well, a watch tower
    box(-200, -5, -200, 200, 0, 200);
    for (int x = -4; x <= 4; x++) for (int z = -4; z <= 4; z++) if (x || z) box((float)x * 14 - 4, 0, (float)z * 14 - 4, (float)x * 14 + 4, 6, (float)z * 14 + 4);
    box(20 - 1.5f, 6, -36, 20 + 1.5f, 18, -33); box(5, 0, 5, 6.5f, 1, 6.5f);
}
static void canyon(void) { // 25 m wide, 50 m deep, a bridge, a river bed with steps
    box(-200, -60, -400, 200, -50, 400); box(-200, -50, -400, -12, 0, 400); box(12, -50, -400, 200, 0, 400); box(-12, -2, -62, 12, -1, -58);
    for (int i = 0; i < 12; i++) box(-12, -50, (float)(i * -30 - 10), 12, -50 + 0.3f * (float)(i % 4), (float)(i * -30));
}
static void room(void) { // 12 x 12 m, 3.2 m high, a pillar
    box(-20, -5, -20, 20, 0, 20); box(-20, 3.2f, -20, 20, 8, 20); box(-20, -1, -20, -6, 4, 20); box(6, -1, -20, 20, 4, 20); box(-20, -1, -20, 20, 4, -6); box(-20, -1, 6, 20, 4, 20);
    box(2, 0, 2, 3, 3.2f, 3);
}

// ---- a Link with a camera ----
static struct { WebIn in; WebOut out; float yaw, pitch; bool was_held; } L;
static void aim(float yaw, float pitch) { L.yaw = yaw; L.pitch = pitch; } // yaw > 0 = to the left, as in the original's test
static void camera_behind(void) {
    float sy, cy, sp, cp; wm_sincos(L.yaw, &sy, &cy); wm_sincos(L.pitch, &sp, &cp); WebIn *i = &L.in;
    i->cam_f = v3(-sy * cp, sp, -cy * cp); i->cam_r = v3(cy, 0, -sy); i->cam_u = v_cross(i->cam_r, i->cam_f);
    V3 eye = v3(i->pos.x, i->pos.y + i->body_h * 0.9f, i->pos.z), way = v3(sy * 4, 1 - sp * 3, cy * 4); WebHit h; // kept out of walls, as a game does
    i->cam_pos = trace(eye, v_add(eye, way), WEB_RAY_SOLID, true, &h) ? v_mad(eye, v_unit(way, eye), wm_max(0.1f, h.dist - 0.2f)) : v_add(eye, way);
}
static void start(V3 feet, float body_h) {
    L.in = (WebIn){ .body_h = body_h, .pos = feet, .fwd = { 0, 0, -1 }, .cam_fov = 0.87f, .allowed = true }; L.was_held = false; L.yaw = L.pitch = 0;
    web_core_reset(); camera_behind();
}
static void game_step(float dt) { // one frame; the presses last one frame
    camera_behind(); L.in.dt = dt; web_core_step(&L.in, &L.out);
    L.in.jump_pressed = L.in.toggle_pressed = L.in.camera_toggle_pressed = false;
    if (L.out.holds_link) { L.in.pos = L.out.pos; L.in.vel = L.out.vel; L.in.fwd = L.out.fwd; }
    else { // the game's own fall
        if (L.was_held) L.in.vel = L.out.vel;
        L.in.vel.y -= 18 * dt; V3 to = v_mad(L.in.pos, L.in.vel, dt), up = v3(0, 0.6f, 0); WebHit h;
        if (trace(v_add(L.in.pos, up), v_add(to, up), WEB_RAY_SOLID, false, &h)) { to = L.in.pos; L.in.vel.x = L.in.vel.z = 0; }
        if (trace(v_add(to, up), v3(to.x, to.y - 0.02f, to.z), WEB_RAY_SOLID, false, &h)) { to.y = h.pos.y; L.in.vel = v3(L.in.vel.x * 0.8f, 0, L.in.vel.z * 0.8f); }
        L.in.pos = to;
    }
    L.was_held = L.out.holds_link;
}
