// SPDX-License-Identifier: GPL-3.0-only
// Web Shooters: stand-ins for the parts that aren't there. Every function is weak, so a part that is linked in replaces its
// own and this file never has to change. The swing here is a plain rope, only good for trying the game side.
#include "game.h"

#define WEAK __attribute__((weak))

WEAK bool web_anim_init(void) { return false; }
WEAK void web_anim_apply(uint64_t link_actor, const WebOut *o) { (void)link_actor, (void)o; }
WEAK void web_anim_camera(V3 at) { (void)at; }
WEAK void web_anim_minimal(bool on) { (void)on; }
WEAK bool web_anim_hand(int hand, V3 *world) { (void)hand, (void)world; return false; }
WEAK bool web_anim_root(V3 *world) { (void)world; return false; }
WEAK uint32_t web_anim_count(void) { return 0; }
WEAK void web_anim_release(uint64_t link_actor) { (void)link_actor; }
WEAK int web_opt_aim = 1, web_opt_real = 0, web_opt_dust = 1, web_opt_own_sounds = 1, web_opt_lag = 1, web_opt_wrist = 0;
WEAK bool web_no_cuffs;
WEAK uint32_t web_rects;
WEAK bool web_strand_init(void) { return false; }
WEAK void web_strand_draw(const WebOut *o, const V3 hand[2]) { (void)o, (void)hand; }
WEAK int web_opt_hookshot = 0;
WEAK bool web_hook_init(void) { return false; }
WEAK bool web_hook_tick(const WebOut *o, void *link, V3 at, float dt, bool want, bool sounds) { (void)o, (void)link, (void)at, (void)dt, (void)want, (void)sounds; return false; }
WEAK bool web_hook_sounds(void) { return false; }
WEAK void web_hook_one_hand(WebOut *o) { (void)o; }
WEAK bool web_hook_busy(void) { return false; }
WEAK bool web_sound_init(void) { return false; }
WEAK void web_sound_tick(const WebOut *o, float volume) { (void)o, (void)volume; }

WEAK WebTune web_tune = { 1, 1, 1, 1, 1, 1 };
static struct { WebMode mode; V3 pos, vel, fwd, local, at; uint64_t actor; float rope; bool fire; } s;

static V3 add(V3 a, V3 b, float k) { return (V3){ a.x + b.x * k, a.y + b.y * k, a.z + b.z * k }; }
static float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }

WEAK void web_core_reset(void) { __builtin_memset(&s, 0, sizeof s); }

WEAK void web_core_step(const WebIn *in, WebOut *o) {
    *o = (WebOut){ .clip = -1, .up = { 0, 1, 0 }, .fwd = in->fwd, .pos = in->pos, .vel = in->vel };
    if (in->toggle_pressed && in->allowed) {
        o->events |= s.mode == WEB_OFF ? WEB_EV_EQUIP : WEB_EV_UNEQUIP;
        s.mode = s.mode == WEB_OFF ? WEB_READY : WEB_OFF;
    }
    if (!in->allowed && s.mode > WEB_READY)
        s.mode = WEB_READY;
    float reach = 48 * web_tune.scale * web_tune.range;
    WebHit h;
    if (in->allowed && (s.mode == WEB_READY || s.mode == WEB_AIR)) {
        o->aim_ok = web_ray(in->cam_pos, add(in->cam_pos, in->cam_f, reach), WEB_RAY_TARGET, &h);
        if (o->aim_ok)
            o->aim = h.pos;
        if (in->fire_held && !s.fire) {
            o->events |= o->aim_ok ? WEB_EV_FIRE | WEB_EV_SWING_START : WEB_EV_CANNOT;
            if (o->aim_ok) {
                if (s.mode == WEB_READY)
                    s.pos = in->pos, s.vel = in->vel;
                V3 d = add(h.pos, s.pos, -1);
                s.mode = WEB_SWING, s.at = h.pos, s.fwd = in->fwd, s.rope = web_sqrt(dot(d, d)) * 0.8f, s.actor = h.actor;
                if (s.actor && !web_actor_to_local(s.actor, h.pos, &s.local))
                    s.actor = 0;
            }
        }
    }
    s.fire = in->fire_held;
    if (s.mode == WEB_SWING && (!in->fire_held || (s.actor && !web_actor_to_world(s.actor, s.local, &s.at))))
        s.mode = WEB_AIR, o->events |= WEB_EV_RELEASE;
    if (s.mode == WEB_SWING || s.mode == WEB_AIR) {
        float dt = in->dt > 0.05f ? 0.05f : in->dt;
        s.vel.y -= 18 * web_tune.gravity * dt;
        s.vel = add(add(s.vel, in->cam_r, in->stick_x * 9 * dt), in->cam_f, in->stick_y * 9 * web_tune.strength * dt);
        if (s.mode == WEB_SWING) {
            V3 d = add(s.pos, s.at, -1);
            float n = web_sqrt(dot(d, d));
            if (n > s.rope && n > 0.1f) {
                V3 away = { d.x / n, d.y / n, d.z / n };
                float speed = dot(s.vel, away);
                s.vel = add(s.vel, away, -(speed > 0 ? speed : 0) - 4 * (n - s.rope > 1 ? 1 : n - s.rope));
            }
        }
        float speed = web_sqrt(dot(s.vel, s.vel));
        if (speed > 26)
            s.vel = (V3){ s.vel.x * 26 / speed, s.vel.y * 26 / speed, s.vel.z * 26 / speed };
        V3 chest = add(s.pos, (V3){ 0, in->body_h * 0.5f, 0 }, 1), way = { s.vel.x * dt, s.vel.y * dt, s.vel.z * dt };
        float len = web_sqrt(dot(way, way));
        if (len > 1e-4f && web_ray(chest, add(chest, way, (len + 0.4f) / len), WEB_RAY_SOLID, &h)) {
            float into = dot(s.vel, h.normal);
            s.vel = add(s.vel, h.normal, into < 0 ? -into : 0);
            way = (V3){ s.vel.x * dt, s.vel.y * dt, s.vel.z * dt };
            o->events |= into < -5 ? WEB_EV_HIT : 0;
        }
        s.pos = add(s.pos, way, 1);
        V3 feet = add(s.pos, (V3){ 0, 0.6f, 0 }, 1);
        if (s.vel.y <= 0 && web_ray(feet, add(feet, (V3){ 0, -0.7f, 0 }, 1), WEB_RAY_SOLID, &h)) {
            s.pos.y = h.pos.y;
            if (s.mode == WEB_AIR)
                s.mode = WEB_READY, o->events |= WEB_EV_LAND;
            s.vel.y = 0;
        }
        o->pos = s.pos, o->vel = s.vel, o->fwd = s.fwd;
    }
    o->mode = s.mode, o->holds_link = s.mode > WEB_READY, o->safe_fall = o->holds_link;
    if (s.mode == WEB_SWING)
        o->strand[0] = (WebStrand){ .on = true, .from = add(s.pos, (V3){ 0, 1.3f, 0 }, 1), .to = s.at };
}
