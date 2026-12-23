// SPDX-License-Identifier: GPL-3.0-only
// The swing core flown through the fake places of world.h. The ideas are those of tests/street.luau and tests/car.luau of dreddsy's
// GTA-6-Webshooters (commit 59bf974, GPL-3.0). "replay" reads inputs recorded from the original script and prints what this core does.
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "path.h"

static bool loud; static int failures, checks; static const char *test_name;
void web_log(const char *f, ...) { if (!loud) return; va_list a; va_start(a, f); printf("    log: "); vprintf(f, a); printf("\n"); va_end(a); }
static void check(bool ok, const char *f, ...) {
    checks++; if (ok) return;
    if (++failures > 40) exit(1);
    va_list a; va_start(a, f); printf("FAILED %s: ", test_name); vprintf(f, a); printf("\n"); va_end(a);
}
static const char *clip_name(int c) {
#define X(id, s, l) #id,
    static const char *N[] = { WEB_CLIPS(X) };
#undef X
    return c < 0 ? "-" : N[c];
}

// ---- things that must hold on every frame, whatever is pressed ----
static V3 last_mid; static bool last_held; static float worst_speed, worst_up, top; static uint32_t events; static int most_rays, most_slow; static long held_rays, held_frames; static bool clip_used[WEB_CLIP_COUNT];
static void run(float dt) {
    long r0 = rays; game_step(dt); const WebOut *o = &L.out; const WebIn *i = &L.in; float s = web_tune.scale;
    if (rays - r0 > most_rays && dt <= 0.034f) most_rays = (int)(rays - r0);
    most_slow = (int)wm_max((float)most_slow, (float)(rays - r0)); check(rays - r0 <= 130, "%ld rays in one frame of %.0f ms", rays - r0, dt * 1000);
    if (o->holds_link && dt <= 0.034f) { held_rays += rays - r0; held_frames++; }
    check(v_finite(o->pos) && v_finite(o->vel) && v_finite(o->fwd) && v_finite(o->up) && v_finite(o->cam_offset) && wm_finite(o->cam_fov) && v_finite(o->aim), "a number is not finite");
    check(fabsf(v_len(o->fwd) - 1) < 1e-3f && fabsf(v_len(o->up) - 1) < 1e-3f, "fwd or up is not of length 1");
    check(o->clip >= -1 && o->clip < WEB_CLIP_COUNT && o->clip_phase >= 0 && o->clip_phase <= 1, "clip %d phase %f", o->clip, o->clip_phase);
    check(o->holds_link == (o->mode == WEB_SWING || o->mode == WEB_AIR || o->mode == WEB_SKID), "mode %d does not fit holds_link", o->mode);
    check(!o->holds_link || (o->clip >= 0 && o->safe_fall && fabsf(v_dot(o->fwd, o->up)) < 1e-3f), "held without clip or safety, or fwd leans on up");
    const float loops[6] = { o->loop_vertical, o->loop_horizontal, o->loop_rope, o->loop_speed, o->loop_lowest, o->loop_skid };
    for (int k = 0; k < 6; k++) check(loops[k] >= 0 && loops[k] <= 1 && (o->holds_link || loops[k] == 0), "loop volume %d is %f", k, loops[k]);
    if (o->clip >= 0) clip_used[o->clip] = true;
    V3 mid = i->pos; mid.y += i->body_h * 0.555f;
    if (o->holds_link) {
        for (int k = 0; k < 4; k++) { V3 p = o->pos; p.y += i->body_h * (k == 0 ? 0.25f : k == 1 ? 0.555f : k == 2 ? 0.8f : 0.98f); check(!inside(p, 0.02f), "inside a wall at %.2f %.2f %.2f (mode %d, part %d)", p.x, p.y, p.z, o->mode, k); }
        if (last_held && dt < 0.04f) check(!trace(last_mid, mid, WEB_RAY_SOLID, false, 0), "went through something at %.2f %.2f %.2f", mid.x, mid.y, mid.z);
        WebHit h; V3 down = v3(mid.x, mid.y - 60, mid.z);
        if (trace(mid, down, WEB_RAY_SOLID, false, &h)) check(o->pos.y > h.pos.y - 0.05f * wm_max(s, 1), "feet %.2f m in the ground (mode %d)", h.pos.y - o->pos.y, o->mode);
        if (o->cam_on && !inside(i->cam_pos, 0)) check(!inside(v_add(i->cam_pos, o->cam_offset), 0.02f), "the camera is in a wall: game's %.2f %.2f %.2f, offset %.2f %.2f %.2f, Link %.2f %.2f %.2f, mode %d, scale %.1f, size %.2f, dt %.3f", i->cam_pos.x, i->cam_pos.y, i->cam_pos.z, o->cam_offset.x, o->cam_offset.y, o->cam_offset.z, i->pos.x, i->pos.y, i->pos.z, o->mode, s, i->body_h, dt);
        worst_speed = wm_max(worst_speed, v_len(v_flat(o->vel))); worst_up = wm_max(worst_up, o->vel.y);
    }
    top = wm_max(top, i->pos.y); events |= o->events; last_mid = mid; last_held = o->holds_link;
}
static void run_for(float seconds, float dt) { for (float t = 0; t < seconds; t += dt) run(dt); }
static void begin(V3 feet, float body_h) { web_tune = (WebTune){ 1, 1, 1, 1, 1, 1 }; start(feet, body_h); last_held = false; worst_speed = worst_up = top = 0; events = 0; L.in.toggle_pressed = true; run(1 / 60.f); run_for(1.6f, 1 / 60.f); }
static bool swing_from(V3 feet, float h, float yaw, float pitch, float dt) { begin(feet, h); aim(yaw, pitch); L.in.fire_held = true; for (int k = 0; k < 5; k++) run(dt); return L.out.mode == WEB_SWING; }
static float energy(void) { return 0.5f * v_dot(L.out.vel, L.out.vel) + 18.5f * L.out.pos.y; }

static void test_maths(void) {
    float bad[8] = { 0 };
    for (int k = -40000; k <= 40000; k++) {
        float x = (float)k * 0.001f, u = (float)k / 40000;
        bad[0] = fmaxf(bad[0], fabsf(wm_sin(x) - (float)sin(x))); bad[1] = fmaxf(bad[1], fabsf(wm_cos(x) - (float)cos(x)));
        bad[2] = fmaxf(bad[2], fabsf(wm_atan(x) - (float)atan(x))); bad[3] = fmaxf(bad[3], fabsf(wm_acos(u) - (float)acos(u)));
        bad[4] = fmaxf(bad[4], fabsf(wm_exp(x) / (float)exp(x) - 1)); bad[5] = fmaxf(bad[5], fabsf(wm_floor(x) - floorf(x)));
        bad[6] = fmaxf(bad[6], fabsf(wm_atan2(u, 0.3f) - (float)atan2(u, 0.3f)) + fabsf(wm_atan2(u, -0.3f) - (float)atan2(u, -0.3f)));
        bad[7] = fmaxf(bad[7], fabsf(wm_tan(u) - (float)tan(u)));
    }
    static const float LIMIT[8] = { 1e-5f, 1e-5f, 1e-6f, 3e-6f, 2e-6f, 0, 2e-6f, 1e-5f };
    for (int k = 0; k < 8; k++) check(bad[k] <= LIMIT[k], "function %d is off by %g", k, bad[k]);
    float nan = wm_from_bits(0x7fc00000);
    check(wm_clamp(nan, 2, 3) == 2 && !wm_finite(nan) && !wm_finite(1 / 0.0f * 1) && wm_mod(-1, 4) == 3, "clamp, finite or mod");
}
static void test_city(void) { // chains of swings down the street, from 24 places: one flight alone hangs on a single web that just hits or misses
    static const float DT[4] = { 1 / 60.f, 1 / 30.f, 1 / 10.f, 0 }; static const char *const NAME[4] = { "60 FPS", "30 FPS", "10 FPS", "uneven frames" }; float far[4];
    enum { STARTS = 24 };
    for (int d = 0; d < 4; d++) {
        int swings = 0, few = 0; float sum = 0, high = 0, fast = 0, up = 0; uint32_t r = 7;
        for (int n = 0; n < STARTS; n++) {
            float t = 0, from = -(float)(n / 8) * 6; int mine = 0;
            clear_world(); city(1); begin(v3((float)(n % 8) - 3.5f, 0, from), 1.8f); L.in.stick_y = 1;
            for (int k = 0; k < 9; k++) {
                aim(k % 2 ? 0.35f : -0.35f, 0.45f); L.in.fire_held = true;
                for (float e = t + 1.3f; t < e;) { r = r * 1664525u + 1013904223u; float dt = DT[d] > 0 ? DT[d] : 0.004f + (float)(r >> 24) / 255 * 0.09f; run(dt); t += dt; if (L.out.events & WEB_EV_SWING_START) mine++; }
                L.in.fire_held = false;
                for (float e = t + 0.45f; t < e;) { float dt = DT[d] > 0 ? DT[d] : 0.05f; run(dt); t += dt; }
            }
            sum += from - L.in.pos.z; swings += mine; few += mine < 8; high = wm_max(high, top); fast = wm_max(fast, worst_speed); up = wm_max(up, worst_up);
            L.in.stick_y = 0; run_for(12, 1 / 60.f); check(!L.out.holds_link && L.out.mode == WEB_READY, "not back on his feet, mode %d", L.out.mode);
        }
        far[d] = sum / STARTS; printf("  city, %s: %.0f m in 16 s, %.1f swings (%d of %d flights under 8), top %.0f m, fastest %.1f m/s level, %.1f up\n", NAME[d], far[d], (float)swings / STARTS, few, STARTS, high, fast, up);
        check(swings >= 8 * STARTS && far[d] > 150, "only %.1f swings, %.0f m", (float)swings / STARTS, far[d]); check(fast < 27 && up < 25, "too fast"); check(high < 90, "too high: %.0f m", high);
    }
    for (int d = 1; d < 4; d++) check(fabsf(far[0] - far[d]) < 0.15f * far[0], "%s differs from 60: %.0f and %.0f m", NAME[d], far[d], far[0]);
}
static void test_hang(void) { // keep holding: one swing, then he comes to rest under the web
    static const float Q[4][2] = { { 0.35f, 0.55f }, { 0.35f, 1.0f }, { -0.35f, 0.8f }, { 0.8f, 0.6f } };
    for (int q = 0; q < 4; q++) for (int fps = 0; fps < 2; fps++) {
        float dt = fps ? 1 / 30.f : 1 / 60.f; clear_world(); city(1); check(swing_from(v3(0, 0, 0), 1.8f, Q[q][0], Q[q][1], dt), "no web");
        L.in.stick_y = 1; run_for(1, dt); L.in.stick_y = 0; float low = 99, e0 = 0, most = 0;
        for (int k = 0; k < 14 * (fps ? 30 : 60); k++) { run(dt); if (k == 3 * (fps ? 30 : 60)) e0 = energy(); if (e0 > 0) most = wm_max(most, energy()); if (L.out.mode == WEB_SWING) low = wm_min(low, L.out.pos.y); }
        V3 off = v_flat(v_sub(L.out.strand[0].to, L.out.pos));
        check(L.out.mode == WEB_SWING && v_len(L.out.vel) < 0.6f, "not at rest: mode %d, %.2f m/s", L.out.mode, v_len(L.out.vel));
        check(L.out.clip == WEB_CLIP_hang && v_len(off) < 1.6f && L.out.up.y > 0.95f, "hangs wrong: %s, %.1f m beside, up %.2f", clip_name(L.out.clip), v_len(off), L.out.up.y);
        check(low > 0.8f, "feet only %.2f m clear of the ground", low); check(most < e0 * 1.4f + 60, "energy grows from %.0f to %.0f", e0, most);
        L.in.stick_y = 1; run_for(3, dt); check(L.out.mode == WEB_SWING && v_len(L.out.vel) < 12, "the stick should only sway him: %.1f m/s", v_len(L.out.vel));
        L.in.stick_y = 0; L.in.fire_held = false; run_for(10, dt); check(!L.out.holds_link, "not down");
    }
}
static void test_taps(void) { // taps give height once, not without end
    clear_world(); city(1); begin(v3(0, 0, 0), 1.8f); aim(0.35f, 0.55f); int webs = 0;
    for (int k = 0; k < 50; k++) { L.in.fire_held = true; for (int j = 0; j < 6; j++) { run(1 / 60.f); webs += !!(L.out.events & WEB_EV_FIRE); } L.in.fire_held = false; for (int j = 0; j < 6; j++) { run(1 / 60.f); webs += !!(L.out.events & WEB_EV_FIRE); } }
    printf("  hammering for 10 s in the city: %d webs, highest %.1f m\n", webs, top); check(webs >= 4 && webs <= 8 && top > 3 && top < 30, "%d webs, %.1f m", webs, top);
    clear_world(); field(); begin(v3(0, 0, 0), 1.3f); aim(0.6f, 0.35f);
    for (int k = 0; k < 600; k++) { L.in.fire_held = k % 12 < 6; if (k % 12 == 0) aim((float)k * 0.1f, L.in.pos.y > 8 ? -0.5f : 0.35f); run(1 / 60.f); }
    printf("  hammering for 10 s in the field (trees 11 m): highest %.1f m\n", top); check(top < 11 + 15, "%.1f m", top);
}
static void test_ways_out(void) { // every state is left cleanly, at once when `allowed` goes, and later by itself
    for (int state = 0; state < 3; state++) for (int way = 0; way < 4; way++) for (int age = 0; age < 2; age++) {
        clear_world(); city(1); bool got = swing_from(v3(0, 0, 0), age ? 1.75f : 1.25f, 0.35f, 0.4f, 1 / 60.f); check(got, "no web"); L.in.stick_y = 1;
        run_for(1.2f, 1 / 60.f); if (state) { L.in.fire_held = false; run(1 / 60.f); check(L.out.mode == WEB_AIR, "not in the air"); L.in.stick_y = 0; }
        if (state == 2) { for (int k = 0; k < 900 && L.out.mode == WEB_AIR; k++) run(1 / 60.f); check(L.out.mode == WEB_SKID, "no skid, mode %d", L.out.mode); }
        if (way == 0) {
            L.in.allowed = false; run(1 / 60.f); check(!L.out.holds_link && L.out.mode == WEB_READY && !L.out.cam_on && !L.out.aim_ok && !L.out.strand[0].on && L.out.clip < 0, "still there after allowed = false");
            run_for(1, 1 / 60.f); L.in.allowed = true; bool again = false; for (int k = 0; k < 60; k++) { run(1 / 60.f); again |= L.out.mode == WEB_SWING; }
            check(!again, "a button held through a cutscene shoots"); L.in.fire_held = false; L.in.stick_y = 0; run_for(3, 1 / 60.f); L.in.pos = L.in.vel = v3(0, 0, 0); last_held = false; aim(0.35f, 0.4f); L.in.fire_held = true; run_for(0.1f, 1 / 60.f); check(L.out.mode == WEB_SWING, "no new web afterwards");
        } else if (way == 1) { L.in.toggle_pressed = true; run(1 / 60.f); L.in.stick_y = 0; run_for(9, 1 / 60.f); check(L.out.mode == WEB_OFF, "switched off, mode %d", L.out.mode); }
        else if (way == 2) { L.in.fire_held = false; L.in.stick_y = 0; run_for(9, 1 / 60.f); check(L.out.mode == WEB_READY, "let go, mode %d", L.out.mode); }
        else { // the game puts him elsewhere: it wins
            V3 to = v3(0, 0, -300); bool let = false; for (int k = 0; k < 10; k++) { WebIn in = L.in; in.pos = to; in.dt = 1 / 60.f; web_core_step(&in, &L.out); let |= !L.out.holds_link; } check(let, "does not notice that the game moved him"); L.in.pos = to; last_held = false; L.was_held = false;
        }
    }
}
static void test_skid(void) {
    bool jumped = false, back = false;
    clear_world(); city(1); swing_from(v3(0, 0, 0), 1.8f, 0.35f, 0.4f, 1 / 60.f); L.in.stick_y = 1; run_for(1.2f, 1 / 60.f); L.in.fire_held = false;
    for (int k = 0; k < 900 && L.out.mode != WEB_SKID; k++) run(1 / 60.f);
    check(L.out.mode == WEB_SKID && L.out.loop_skid > 0, "no skid"); run_for(0.1f, 1 / 60.f); L.in.jump_pressed = true; run(1 / 60.f); jumped = L.out.mode == WEB_AIR && L.out.vel.y > 4;
    check(jumped, "no jump off the skid"); L.in.stick_y = 0; for (int k = 0; k < 900 && L.out.holds_link; k++) { if (L.out.mode == WEB_SKID) { L.yaw = 0.35f + WM_PI; back = true; } run(1 / 60.f); }
    check(back && !L.out.holds_link, "the skid does not end");
}
static void test_actor(void) {
    float most = 0, sum = 0; int n = 0;
    for (int fps = 0; fps < 2; fps++) { // pulled by a cart
        float dt = fps ? 1 / 30.f : 1 / 60.f; clear_world(); city(1); add_actor(v3(0, 0.9f, -14), v3(1, 0.6f, 1.8f)); begin(v3(0, 0, 0), 1.8f); aim(0, -0.1f); L.in.fire_held = true; run_for(0.2f, dt);
        check(L.out.mode == WEB_SWING, "no web on the cart"); float v = 0;
        for (int k = 0; k < 14 * (fps ? 30 : 60); k++) { v = wm_min(v + 6 * dt, 18); actor.p.z -= v * dt; place_actor(); run(dt); float d = v_len(v_sub(actor.p, L.out.pos)); if (v >= 18) { most = wm_max(most, d); sum += d; n++; } }
        check(L.out.mode == WEB_SWING && fabsf(v_len(L.out.vel) - 18) < 2, "does not follow: %.1f m/s", v_len(L.out.vel)); check(sum / (float)n > 5 && most < 16, "%.1f m behind it, at most %.1f", sum / (float)n, most);
        L.in.stick_x = 1; run(dt); for (int k = 0; k < (fps ? 30 : 60); k++) { actor.p.z -= v * dt; place_actor(); run(dt); } check(L.out.pos.x > 1.5f, "cannot steer out to the right: x %.1f", L.out.pos.x); L.in.stick_x = 0;
        actor.there = false; place_actor(); run(dt); check(L.out.mode == WEB_AIR, "the cart is gone, mode %d", L.out.mode); L.in.fire_held = false; run_for(6, dt); check(!L.out.holds_link, "not down");
    }
    // under a platform that flies up and along: he hangs on it and goes with it
    clear_world(); box(-300, -5, -300, 300, 0, 300); add_actor(v3(0, 16, -8), v3(3, 0.5f, 3)); begin(v3(0, 0, 0), 1.3f); aim(0, 1.0f); L.in.fire_held = true; run_for(0.3f, 1 / 60.f); check(L.out.mode == WEB_SWING, "no web on the platform");
    for (int k = 0; k < 900; k++) { actor.p = v_add(actor.p, v3(4 / 60.f, 1 / 60.f, 0)); place_actor(); run(1 / 60.f); }
    check(L.out.mode == WEB_SWING && v_len(v_flat(v_sub(actor.p, L.out.pos))) < 8 && L.out.pos.y > 8, "lost the platform: %.1f m beside, %.1f m up", v_len(v_flat(v_sub(actor.p, L.out.pos))), L.out.pos.y);
    V3 far = actor.p; far.x += 100; actor.p = far; place_actor(); run(1 / 60.f); check(L.out.mode == WEB_AIR, "a jump of 100 m is no movement");
}
static void test_scale(void) { // half the size: the same swing, half as big
    V3 path[2][400];
    for (int s = 0; s < 2; s++) {
        float k = s ? 0.5f : 1; clear_world(); city(k); web_tune = (WebTune){ k, 1, 1, 1, 1, 1 }; start(v3(0, 0, 0), 1.8f * k); L.in.toggle_pressed = true;
        for (int f = 0; f < 400; f++) {
            aim(0.35f, 0.5f); L.in.fire_held = f > 100 && f < 260; camera_behind(); L.in.cam_pos = v_add(L.in.pos, v3(1.4f * k, 1.2f * k, 3.7f * k)); L.in.dt = 1 / 60.f; web_core_step(&L.in, &L.out); L.in.toggle_pressed = false;
            if (L.out.holds_link) { L.in.pos = L.out.pos; L.in.vel = L.out.vel; L.in.fwd = L.out.fwd; }
            path[s][f] = v_mul(L.in.pos, 1 / k);
        }
    }
    float worst = 0; for (int f = 0; f < 400; f++) worst = wm_max(worst, v_len(v_sub(path[0][f], path[1][f])));
    check(path[0][200].y > 2 && worst < 0.05f, "at half the scale the way differs by %.3f m", worst); last_held = false;
}
static void test_robust(void) { // hitches, frames without time, broken numbers
    float nan = wm_from_bits(0x7fc00000), inf = wm_from_bits(0x7f800000);
    clear_world(); city(1); swing_from(v3(0, 0, 0), 1.3f, 0.35f, 0.5f, 1 / 60.f); L.in.stick_y = 1;
    for (int k = 0; k < 60; k++) { run(k % 10 == 9 ? 0.5f : 1 / 60.f); L.in.fire_held = k % 25 < 18; }
    L.in.fire_held = true; V3 at = L.in.pos; run(0); check(v_len(v_sub(at, L.in.pos)) < 1e-4f, "moved in no time");
    for (int k = 0; k < 24; k++) {
        clear_world(); city(1); swing_from(v3(0, 0, 0), 1.3f, 0.35f, 0.5f, 1 / 60.f); WebIn ok = L.in; float bad = k & 1 ? nan : inf;
        switch (k / 2) {
        case 0: L.in.dt = bad; break; case 1: L.in.vel.x = bad; break; case 2: L.in.stick_x = bad; break; case 3: L.in.body_h = bad; break; case 4: L.in.fwd.x = bad; break;
        case 5: L.in.cam_pos.y = bad; break; case 6: L.in.cam_f.y = bad; break; case 7: L.in.cam_fov = bad; break; case 8: L.in.pos.z = bad; break; case 9: web_tune.scale = bad; web_tune.gravity = bad; break; case 10: ray_nan = true; break; default: L.in.dt = -1;
        }
        for (int j = 0; j < 30; j++) {
            web_core_step(&L.in, &L.out); const WebOut *o = &L.out;
            check(v_finite(o->pos) && v_finite(o->vel) && v_finite(o->fwd) && v_finite(o->up) && v_finite(o->cam_offset) && wm_finite(o->cam_fov) && v_finite(o->strand[0].from), "case %d lets a broken number through", k);
            if (k / 2 != 8 && o->holds_link) { L.in.pos = o->pos; }
        }
        L.in = ok; L.in.pos = v3(0, 0, 0); ray_nan = false; web_tune = (WebTune){ 1, 1, 1, 1, 1, 1 }; L.in.fire_held = false; last_held = false; for (int j = 0; j < 600; j++) { L.in.dt = 1 / 60.f; game_step(1 / 60.f); } check(!L.out.holds_link, "case %d: not down afterwards", k); last_held = false;
    }
    // over a void with nothing below: the game gets him back
    clear_world(); box(-5, 0, -5, 5, 1, 5); box(-20, 20, -60, 20, 60, -20); check(swing_from(v3(0, 1, 0), 1.3f, 0, 0.8f, 1 / 60.f), "no web"); L.in.stick_y = -1; run_for(1.2f, 1 / 60.f); L.in.fire_held = false; int f = 0;
    for (; f < 1200 && L.out.holds_link; f++) run(1 / 60.f); check(!L.out.holds_link && (L.in.pos.y > -400), "falls for ever, y %.0f", L.in.pos.y);
}
static void test_grating(void) { // beams 0.1 m wide every 0.4 m: the middle falls between them, the feet don't
    int fell = 0;
    for (int k = 0; k < 12; k++) {
        clear_world(); box(-60, -5, -60, 60, 0, 60); for (int b = -20; b < 20; b++) box((float)b * 0.4f, 19.9f, -20, (float)b * 0.4f + 0.1f, 20, 20); box(-2, 40, -12, 2, 44, -10);
        begin(v3((float)k * 0.037f, 26, 0), 1.8f); L.in.pos.y = 26; L.in.vel = v3(0, 0, 0); aim(0, 1.0f); L.in.fire_held = true; run(1 / 60.f); L.in.fire_held = false; run(1 / 60.f); check(L.out.holds_link, "no web");
        for (int f = 0; f < 600 && L.out.holds_link; f++) run(1 / 60.f); fell += L.out.pos.y < 19.5f;
    }
    check(!fell, "%d of 12 fell through the grating", fell);
}
static float lot(uint32_t *r) { *r = *r * 1664525u + 1013904223u; return (float)(*r >> 12) / 1048576.0f; }
static void test_monkey(int seed0, int seeds) { // anything pressed anywhere, in every place, at every size and frame time
    static void (*const PLACE[4])(void) = { field, village, canyon, room }; int flights = 0, down = 0;
    for (int seed = seed0; seed < seed0 + seeds; seed++) {
        uint32_t r = (uint32_t)seed * 2654435761u + 1;
#define RND() lot(&r)
        clear_world(); PLACE[seed % 4](); V3 feet = seed % 4 == 2 ? v3(0, -49.0f, 0) : v3(0, 0, 0); float ground = feet.y;
        begin(feet, seed & 4 ? 1.25f : 1.75f); web_tune.scale = 0.4f + 0.2f * (float)(seed / 8 % 4); web_tune.strength = 0.5f + RND(); web_tune.range = 0.5f + RND(); web_tune.wait = RND();
        for (int f = 0; f < 1500; f++) {
            if (RND() < 0.03f) L.in.fire_held = !L.in.fire_held;
            if (RND() < 0.03f) { float yaw = RND() * 6.28f; aim(yaw, RND() * 1.6f - 0.3f); }
            if (RND() < 0.02f) { L.in.stick_x = RND() * 2 - 1; L.in.stick_y = RND() * 2 - 1; }
            L.in.jump_pressed = RND() < 0.02f; L.in.toggle_pressed = RND() < 0.002f; L.in.camera_toggle_pressed = RND() < 0.002f; L.in.allowed = RND() > 0.002f;
            bool was = L.out.holds_link; run(RND() < 0.01f ? 0.5f : 0.008f + RND() * 0.03f); flights += !was && L.out.holds_link;
            if (failures) { printf("  (seed %d, frame %d)\n", seed, f); return; }
        }
        check(top < ground + 60 + 48 * 3, "%.0f m up", top); L.in.allowed = true; L.in.fire_held = false; L.in.stick_x = L.in.stick_y = 0; run_for(15, 1 / 60.f); down += !L.out.holds_link; check(!L.out.holds_link, "seed %d: never lands, mode %d", seed, L.out.mode);
    }
    printf("  anything pressed, seeds %d to %d: %d flights, all down again: %d of %d\n", seed0, seed0 + seeds - 1, flights, down, seeds); check(flights > seeds, "hardly any flights");
}

// ---- replay of what the original did: one line of inputs per frame ----
static int replay(const char *path) {
    FILE *f = fopen(path, "r"); static char line[2048]; if (!f) return 2;
    clear_world(); web_tune = (WebTune){ 1, 1, 1, 1, 1, 1 }; web_core_reset(); box(-500, -5, -900, 500, 0, 500);
    for (int i = 0; i <= 20; i++) { float z = -(float)i * 40; box(-42, 0, z - 34, -12, (float)(40 + i * 37 % 50), z); box(12, 0, z - 34, 42, (float)(35 + i * 23 % 60), z); }
    box(-12, 0, -830, 12, 60, -800); add_actor(v3(0, 0.9f, -14), v3(1, 0.6f, 1.8f)); WebIn in = { .body_h = 1.8f, .allowed = true }; WebOut o;
    while (fgets(line, sizeof line, f)) {
        float v[32]; int n = 0; for (char *t = strtok(line, " "); t && n < 32; t = strtok(0, " ")) v[n++] = strtof(t, 0);
        if (n < 28) continue;
        in.dt = v[0]; in.pos = v3(v[1], v[3] - 1, -v[2]); in.vel = v3(v[4], v[6], -v[5]); in.fwd = v3(-sinf(v[7]), 0, -cosf(v[7]));
        float p = v[11], y = v[12]; in.cam_pos = v3(v[8], v[10], -v[9]); in.cam_f = v3(-sinf(y) * cosf(p), sinf(p), -cosf(y) * cosf(p)); in.cam_r = v3(cosf(y), 0, -sinf(y)); in.cam_u = v_cross(in.cam_r, in.cam_f);
        in.cam_fov = 50 / WM_DEG; in.fire_held = v[13] > 0; in.stick_x = v[14]; in.stick_y = v[15]; in.toggle_pressed = v[16] > 0; in.jump_pressed = v[17] > 0;
        actor.p = v3(v[18], 0.9f, -v[19]); actor.yaw = v[20]; actor.there = v[21] > 0; place_actor();
        web_core_step(&in, &o); V3 c = v_add(in.cam_pos, o.cam_offset);
        printf("%d %.4f %.4f %.4f %.4f %.4f %.4f %s %.4f %.4f %.4f %.3f %.4f %.4f %.4f\n", o.mode, o.pos.x, -o.pos.z, o.pos.y + 1, o.vel.x, -o.vel.z, o.vel.y, clip_name(o.clip), c.x, -c.z, c.y, (o.cam_fov + in.cam_fov) * WM_DEG, o.up.x, -o.up.z, o.up.y);
    }
    fclose(f); return 0;
}

static int print_path(void) {
    static float out[PATH_FRAMES * PATH_WIDTH]; fly_path(out);
    for (int k = 0; k < PATH_FRAMES * PATH_WIDTH; k++) printf("%.9g\n", (double)out[k]);
    return 0;
}
int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1], "path")) return print_path();
    if (argc > 2 && !strcmp(argv[1], "replay")) return replay(argv[2]);
    loud = argc > 1 && !strcmp(argv[1], "log");
    int part = argc > 2 && !strcmp(argv[1], "monkey") ? atoi(argv[2]) : -1;
    int seeds = argc > 3 ? atoi(argv[3]) : 100;
#define TEST(t) test_name = #t; t; if (part < 0) printf("%s: %s\n", #t, failures ? "see above" : "ok")
    if (part >= 0) { TEST(test_monkey(part * 100, seeds)); }
    else {
        TEST(test_maths()); TEST(test_city()); TEST(test_hang()); TEST(test_taps()); TEST(test_ways_out()); TEST(test_skid()); TEST(test_actor()); TEST(test_scale()); TEST(test_robust()); TEST(test_grating());
    }
    printf("  clips not seen:"); for (int c = 0; c < WEB_CLIP_COUNT; c++) if (!clip_used[c]) printf(" %s", clip_name(c));
    printf("\n  rays in a frame of up to 1/30 s while flying: %.0f on average, at most %d; at most %d in the slowest frames\n", (double)held_rays / (double)(held_frames ? held_frames : 1), most_rays, most_slow);
    printf("%d checks, %d failed\n", checks, failures);
    return failures != 0;
}
