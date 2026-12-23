// SPDX-License-Identifier: GPL-3.0-only
// The mod's own anim.c on a PC, posing all of Link's bones, not only the ones it knows. look.py drives it.
// The game's side is as short as it gets: locals, worlds and the five functions of a model unit that anim.c uses.
#ifndef ANIM_C                               // another version of it, for before and after
#define ANIM_C "../../../src/anim.c"
#endif
#include <math.h>
#include ANIM_C

#include "look_unit.h"

static uint64_t tick;
uint64_t web_ticks(void) { return tick; }
float web_seconds(uint64_t ticks) { return (float)ticks / 31250000.f; }
void web_spent(int account, uint64_t start) { (void)account; (void)start; }
void web_log(const char *fmt, ...) { (void)fmt; }

API int look_use(int unit) {                 // a new Link, standing in his rest pose
    static bool ready;
    if (!ready) {
        if (!web_anim_init() || way != BONES) return 0;
        want[0] = (uintptr_t)look_find, want[1] = (uintptr_t)look_set, want[2] = (uintptr_t)look_get, want[3] = (uintptr_t)look_world, want[4] = (uintptr_t)look_calc;
        find_bone = look_find, set_local = look_set, get_local = look_get, get_world = look_world, game_calc = look_calc;
        ready = true;
    }
    memset(&play, 0, sizeof play), play.clip = -1;
#ifdef HAS_CAMERA
    play.look.wait = 3, play.look.cut = 1;   // as the mod starts
#endif
    look_attach(&look_units[unit]);
    return 1;
}
API void look_again(int unit) { look_attach(&look_units[unit]); }      // Link made again (another area, the other age): what plays goes on
// One frame: what the swing core says, then his model worked out. worlds: 12 floats a bone.
API void look_step(int unit, float dt, const WebOut *out, const float *root, float *worlds) {
    Unit *u = &look_units[unit];
    V3 one = { 1, 1, 1 };
    tick += (uint64_t)(dt * 31250000.f + .5f);
    memcpy(u->local, u->rest, sizeof u->rest);
    web_anim_apply((uint64_t)(uintptr_t)look_actor, out);
    ((CalcFn)u->table[SLOT_CALC / 8])(u, (const Mtx *)root, &one);
    memcpy(worlds, u->world, sizeof(Mtx) * (size_t)u->bones);
}
API void look_hands(float *at) { for (int h = 0; h < 2; h++) web_anim_hand(h, (V3 *)(at + h * 3)); }
API void look_camera(float x, float y, float z) {      // where the picture is taken from
#ifdef HAS_CAMERA
    web_anim_camera((V3){ x, y, z });
#else
    (void)x, (void)y, (void)z;                       // an older anim.c
#endif
}
API void look_minimal(int on) {                        // Animations: Minimal
#ifdef HAS_MINIMAL
    web_anim_minimal(on);
#else
    (void)on;
#endif
}
API float look_glance(void) {                          // how far he looks round to the camera, 0..1
#ifdef HAS_CAMERA
    return play.f.look[1];
#else
    return 0;
#endif
}
// How far he is behind what he is meant to do, in degrees: [0] the whole body behind the direction it should have, [1] the joint that has most of a cross-fade left
API void look_behind(const WebOut *o, float *at) {
    at[0] = at[1] = 0;
    for (int j = 0; j < WEB_JOINTS; j++) {
#ifdef HAS_CAMERA
        float k = play.since < play.fade[j] ? smooth(1 - play.since / play.fade[j]) : 0;
#else
        float k = play.left > 0 ? smooth(play.left / play.blend) : 0;
#endif
        float a = 57.29578f * k * 2 * acosf(fminf(1, fabsf(play.off.j[j].w)));
        if (a > at[1]) at[1] = a;
    }
#ifdef HAS_CAMERA
    if (!o->holds_link) return;
    V3 z = unit3(sub(o->fwd, mul(o->up, dot(o->fwd, o->up))), (V3){ 0, 0, 1 }), x = cross(o->up, z), y = o->up;
    Mtx m = { { { x.x, y.x, z.x, 0 }, { x.y, y.y, z.y, 0 }, { x.z, y.z, z.z, 0 } } };
    at[0] = 57.29578f * len(way_from(play.f.lean, mquat(&m)));
#else
    (void)o;
#endif
}
API int look_out_size(void) { return (int)sizeof(WebOut); }
API void look_make(WebOut *o, int clip, float phase, float time, float blend, int loop, int holds, const float *fwd, const float *up, int strand, int hand, const float *to) {
    memset(o, 0, sizeof *o);
    o->mode = WEB_SWING, o->holds_link = holds, o->clip = clip, o->clip_phase = phase, o->clip_time = time, o->clip_blend = blend, o->clip_loop = loop;
    memcpy(&o->fwd, fwd, 12), memcpy(&o->up, up, 12);
    o->strand[0].on = strand, o->strand[0].hand = hand;
    memcpy(&o->strand[0].to, to, 12);
}
// clip, mode, holds, strand on, hand; phase, time, blend, pos, vel, fwd, up, to
API void look_read(const WebOut *o, int *i, float *f) {
    i[0] = o->clip, i[1] = o->mode, i[2] = o->holds_link, i[3] = o->strand[0].on && !o->strand[0].loose, i[4] = o->strand[0].hand;
    f[0] = o->clip_phase, f[1] = o->clip_time, f[2] = o->clip_blend;
    const V3 v[5] = { o->pos, o->vel, o->fwd, o->up, o->strand[0].to };
    memcpy(f + 3, v, sizeof v);
}
