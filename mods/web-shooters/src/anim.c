// SPDX-License-Identifier: GPL-3.0-only
// Web Shooters, the animations: our own clips on Link's bones, child and adult.
// A port of dreddsy's GTA-6-Webshooters (commit 59bf974, GPL-3.0): its clip ids and when they play. The movement is our own.
//
// How it gets onto Link. His model is made of units (gsys); a unit has the skeleton, with a local and a world matrix per bone.
// Each frame the game's animation writes the locals, then calls the unit's virtual function "work out the world matrices" (slot
// 0x298), and cloth, equipment and drawing go on from those. web_anim_apply gives Link's one unit a copy of its function table with
// that slot changed: calc() below writes our pose into the locals first, then calls the game's function. No code is patched, no
// other model is touched, and a new Link (area load, child / adult) is simply found again.
// If the mod stops calling web_anim_apply, calc() puts the game's own pose back after a few frames.
//
// Nothing here may outlive what it points to:
// - The copied tables are in this module, which is never unloaded, so a unit can keep one for as long as it lives. The game's
//   destructors are in the copy too. web_anim_release gives the unit its own table back.
// - web_anim_apply and web_anim_release follow pointers from Link's actor, so they are only for Core's player_move: there he exists.
// - What belongs to one unit (bones, the game's locals) is in a Body. A new unit gets another one, so a calc() that is still
//   running for the old unit never sees the new one's bone numbers. Bones are only used while the unit has the skeleton they came from.
#include <kaegae.h>

#include "anim_data.h"
#include "web.h"

#define LEN(a) ((int)(sizeof(a) / sizeof((a)[0])))

// ---------------------------------------------------------------- numbers
static inline float root2(float x) {
    if (x <= 0) return 0;
#if defined(__aarch64__)
    float r;
    __asm__("fsqrt %s0, %s1" : "=w"(r) : "w"(x));
    return r;
#else
    return __builtin_sqrtf(x);
#endif
}
static inline float clampf(float x, float lo, float hi) { return x < lo ? lo : x > hi ? hi : x; }
static inline float mix(float a, float b, float t) { return a + (b - a) * t; }
static inline float smooth(float t) { return t * t * (3 - 2 * t); }
static inline float toward(float x, float goal, float step) { return x < goal ? (x + step > goal ? goal : x + step) : (x - step < goal ? goal : x - step); }

static inline V3 add(V3 a, V3 b) { return (V3){ a.x + b.x, a.y + b.y, a.z + b.z }; }
static inline V3 sub(V3 a, V3 b) { return (V3){ a.x - b.x, a.y - b.y, a.z - b.z }; }
static inline V3 mul(V3 a, float k) { return (V3){ a.x * k, a.y * k, a.z * k }; }
static inline float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline V3 cross(V3 a, V3 b) { return (V3){ a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x }; }
static inline float len(V3 a) { return root2(dot(a, a)); }
static inline V3 unit3(V3 a, V3 otherwise) { float l = len(a); return l > 1e-5f ? mul(a, 1 / l) : otherwise; }

static const Quat ONE = { 0, 0, 0, 1 };
static inline Quat qmul(Quat a, Quat b) {
    return (Quat){ a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y, a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x,
                   a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w, a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z };
}
static inline Quat qconj(Quat q) { return (Quat){ -q.x, -q.y, -q.z, q.w }; }
static inline float qdot(Quat a, Quat b) { return a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w; }
static inline Quat qunit(Quat q) {
    float l = root2(qdot(q, q));
    return l > 1e-6f ? (Quat){ q.x / l, q.y / l, q.z / l, q.w / l } : ONE;
}
static inline V3 qrot(Quat q, V3 v) {
    V3 u = { q.x, q.y, q.z }, t = mul(cross(u, v), 2);
    return add(add(v, mul(t, q.w)), cross(u, t));
}
static inline Quat qmix(Quat a, Quat b, float t) {      // the short way
    if (t <= 0) return a;
    if (t >= 1) return b;
    float s = qdot(a, b) < 0 ? -t : t, r = 1 - t;
    return qunit((Quat){ a.x * r + b.x * s, a.y * r + b.y * s, a.z * r + b.z * s, a.w * r + b.w * s });
}

typedef struct { float m[3][4]; } Mtx;                  // the game's 3x4: rows, the 4th column is the place
static Quat mquat(const Mtx *t) {                       // without the scale
    V3 c[3];
    for (int k = 0; k < 3; k++) c[k] = unit3((V3){ t->m[0][k], t->m[1][k], t->m[2][k] }, (V3){ k == 0, k == 1, k == 2 });
    float tr = c[0].x + c[1].y + c[2].z;
    Quat q;
    if (tr > 0) q = (Quat){ c[1].z - c[2].y, c[2].x - c[0].z, c[0].y - c[1].x, 1 + tr };
    else if (c[0].x > c[1].y && c[0].x > c[2].z) q = (Quat){ 1 + c[0].x - c[1].y - c[2].z, c[1].x + c[0].y, c[2].x + c[0].z, c[1].z - c[2].y };
    else if (c[1].y > c[2].z) q = (Quat){ c[1].x + c[0].y, 1 + c[1].y - c[0].x - c[2].z, c[2].y + c[1].z, c[2].x - c[0].z };
    else q = (Quat){ c[2].x + c[0].z, c[2].y + c[1].z, 1 + c[2].z - c[0].x - c[1].y, c[0].y - c[1].x };
    return qunit(q);
}
static inline V3 mpos(const Mtx *t) { return (V3){ t->m[0][3], t->m[1][3], t->m[2][3] }; }
static Mtx mmake(Quat q, V3 p) {
    float x = q.x, y = q.y, z = q.z, w = q.w;
    return (Mtx){ { { 1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), p.x }, { 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), p.y },
                    { 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), p.z } } };
}
static bool same(const Mtx *a, const Mtx *b) {
    for (int i = 0; i < 12; i++)
        if (a->m[i / 4][i % 4] != b->m[i / 4][i % 4]) return false;
    return true;
}

// ---------------------------------------------------------------- the clips
typedef struct { Quat j[WEB_JOINTS]; V3 move; float grip[2]; } Pose;

static const float SECONDS[WEB_CLIP_COUNT] = {
#define X(id, seconds, loops) seconds,
    WEB_CLIPS(X)
#undef X
};

static Quat key_turn(const int16_t *k, int j) { return (Quat){ k[j * 4], k[j * 4 + 1], k[j * 4 + 2], k[j * 4 + 3] }; }

// The clip's pose t seconds in: a smooth curve through the keys. A clip that doesn't loop stays on its last pose.
static void clip_pose(int clip, float t, Pose *p) {
    const WebAnimClip *c = &web_anim_clip[clip];
    int n = c->keys, spans = c->loops ? n : n - 1;
    float x = t / SECONDS[clip];
    x = c->loops ? x - (float)(int)x : clampf(x, 0, 1);
    if (x < 0) x += 1;
    x *= spans;
    int i = (int)x;
    if (i >= spans) i = spans - 1;
    x -= i;
    const int16_t *k[4];
    for (int d = 0; d < 4; d++) {
        int at = i + d - 1;
        at = c->loops ? (at + n) % n : at < 0 ? 0 : at >= n ? n - 1 : at;
        k[d] = web_anim_key[c->first + at];
    }
    float x2 = x * x, x3 = x2 * x;
    float w[4] = { (-x3 + 2 * x2 - x) / 2, (3 * x3 - 5 * x2 + 2) / 2, (-3 * x3 + 4 * x2 + x) / 2, (x3 - x2) / 2 };
    for (int j = 0; j < WEB_JOINTS; j++) {
        Quat a = key_turn(k[1], j), s = { 0, 0, 0, 0 };
        for (int d = 0; d < 4; d++) {
            Quat q = key_turn(k[d], j);
            float f = qdot(a, q) < 0 ? -w[d] : w[d];
            s = (Quat){ s.x + q.x * f, s.y + q.y * f, s.z + q.z * f, s.w + q.w * f };
        }
        p->j[j] = qunit(s);
    }
    float v[5] = { 0, 0, 0, 0, 0 };
    for (int m = 0; m < 5; m++)
        for (int d = 0; d < 4; d++) v[m] += k[d][WEB_JOINTS * 4 + m] * w[d] / 8192.f;
    p->move = (V3){ v[0], v[1], v[2] };
    p->grip[0] = clampf(v[3], 0, 1), p->grip[1] = clampf(v[4], 0, 1);
}

// ---------------------------------------------------------------- what plays: only touched by web_anim_apply (the game's thread)
typedef struct Body Body;
typedef struct {
    const Body *body;                   // Link's body
    int age;                            // 0 child, 1 adult
    Pose pose;
    float upper, lower;                 // how much of our pose, 0..1: from the waist up; the hips and legs
    float tilt;                         // how much the body follows fwd / up
    V3 fwd, up;
    float reach[2];                     // how much each arm follows the strand; [0] right, [1] left, as in WebStrand
    float both;                         // how much the other hand holds it too
    float rest;                         // he hangs still (or it is Minimal): a web that runs down from him is held low, 0..1
    V3 anchor;
    Quat lean;                          // fwd / up as a turn, evened out
    float look[4], look_yaw, look_pitch;    // the look at the camera: eyes, head, chest and hips, 0..1; where it is, radians, + = to his left, down
    float look_free;                    // 1: nothing holds his hips, the whole of him turns to the camera (hanging on his web)
    bool calm;                          // Animations: Minimal
    float dip, floor;                   // how far his hips sink into a landing, in their own height; how much his feet are kept on the floor, 0..1
    float twist;                        // turned round towards a web beside or behind him, radians, + = to his left
    V3 sway;                            // where legs and the free arm are thrown by a change of speed, 0..1 long
    float dt;
    uint32_t number;
} Frame;

static struct {
    int clip;
    float clip_time;                    // as the core gave it last
    float upper, lower, tilt, reach[2]; // straight ramps; eased when used
    float borrow;                       // both hands hold the web in a clip for one: the left arm goes up as the right one does
    V3 to;                              // the end of the strand
    V3 slip;                            // a new strand: from its end to where the arm still points; it fades to nothing
    float slip_left;
    float fade[WEB_JOINTS], since;      // the running cross-fade: its length for every joint, and how long it has been going
    float blend, left;                  // the same for the rest: its length, what is left of it
    V3 lean_v;                          // how fast f.lean turns, besides lean_to
    Quat lean_to;                       // where it should have been a frame ago
    struct { V3 at; bool known; float wait, left, v[4], kept[4], cut, side, clock; } look;     // the look at the camera, see look_on
    V3 sway, sway_v, vel;
    float sway_on;
    float dip_v, twist_v, twist_to;     // how fast f.dip and f.twist change; where f.twist goes
    bool skid;                          // he slid until now
    bool moved;
    bool minimal;                       // the setting as the last frame had it
    bool missed;                        // a trick whose beginning wasn't shown
    float calm_time, settle;            // where the calm pose is in its loop; how long the change of that setting still holds the body back
    V3 heading;                         // Minimal: where he faces, level
    Pose off, now;                      // off: what the last pose had more than the new clip when it began; it fades to nothing
    Frame f;
} play = { .clip = -1, .look = { .wait = 3, .cut = 1 } };

static float dt_since_last(void) {
    static uint64_t last;
    uint64_t now = web_ticks();
    float dt = last ? web_seconds(now - last) : 1 / 60.f;
    last = now;
    return clampf(dt, 0, .1f);
}

static Quat between(V3 a, V3 b) {                        // the shortest turn from one direction to the other
    V3 x = unit3(a, (V3){ 0, 1, 0 }), y = unit3(b, (V3){ 0, 1, 0 }), c = cross(x, y);
    return qunit((Quat){ c.x, c.y, c.z, 1 + dot(x, y) + 1e-6f });
}

// An angle from its sine and cosine, in any scale; good to about .3 degrees.
static float angle_of(float s, float c) {
    float a = __builtin_fabsf(s), b = __builtin_fabsf(c), hi = a > b ? a : b;
    if (hi < 1e-6f) return 0;
    float q = (a > b ? b : a) / hi, r = q * (.9953f + q * q * (-.2887f + q * q * .0793f));
    if (a > b) r = 1.5708f - r;
    if (c < 0) r = 3.1416f - r;
    return s < 0 ? -r : r;
}

// The core may turn him round from one frame to the next (letting go, a wall). A body has weight: it follows like a damped spring,
// about 1 / LEAN s behind. Turns are twice the sine of half the angle here, which is as good and needs no trigonometry.
#define LEAN 26.f
static V3 way_from(Quat to, Quat from) {                // the turn from `to` to `from`
    Quat d = qmul(from, qconj(to));
    return mul((V3){ d.x, d.y, d.z }, d.w < 0 ? -2 : 2);
}
static Quat way_on(V3 e, Quat to) {
    float l = len(e);
    if (l > 1.99f) e = mul(e, 1.99f / l), l = 1.99f;
    return qunit(qmul((Quat){ e.x / 2, e.y / 2, e.z / 2, root2(1 - l * l / 4) }, to));
}
static bool minimal;                    // the setting
static void lean_on(Frame *f, float dt) {
    Quat before = f->lean;
    V3 up = unit3(f->up, (V3){ 0, 1, 0 }), side = unit3(cross(up, f->fwd), qrot(f->lean, (V3){ 1, 0, 0 })), ahead = cross(side, up);
    Mtx m = { { { side.x, up.x, ahead.x, 0 }, { side.y, up.y, ahead.y, 0 }, { side.z, up.z, ahead.z, 0 } } };
    Quat to = mquat(&m);
    if (play.tilt <= 0) { f->lean = play.lean_to = to, play.lean_v = (V3){ 0, 0, 0 }; return; }
    V3 on = way_from(play.lean_to, to);                  // an even turn goes straight through, only what is faster than that is smoothed: else he'd always be late
    float turn = len(on), most = 7 * dt;
    if (turn > most) on = mul(on, most / turn);
    f->lean = way_on(on, f->lean), play.lean_to = to;
    float x = LEAN * dt, k = 1 / (1 + x + .48f * x * x + .235f * x * x * x);
    V3 e = way_from(to, f->lean), t = mul(add(play.lean_v, mul(e, LEAN)), dt);
    play.lean_v = mul(sub(play.lean_v, mul(t, LEAN)), k);
    f->lean = way_on(mul(add(e, t), k), to);
    if (minimal || play.settle > 0) {                    // calmly, whatever happens: never more than about 6 degrees in 1/60 s
        float far = len(way_from(f->lean, before)), step = 6 * dt;
        if (far > step) f->lean = qmix(before, f->lean, step / far);
    }
}

// Minimal: he stays upright. He leans less than half as far as the swing says and never over 25 degrees, also upside down, and faces
// where he goes; when that is straight up or down, he keeps facing where he did.
static void upright(const WebOut *out, float dt) {
    V3 up = unit3(out->up, (V3){ 0, 1, 0 }), to = { out->fwd.x, 0, out->fwd.z }, was = play.heading;
    if (up.y < 0) to = (V3){ 0, 0, 0 };                  // head over heels in the swing itself: that isn't a way to face
    if (dot(was, was) < .5f || play.tilt <= 0) was = unit3(to, (V3){ 0, 0, 1 });
    if (len(to) > .3f) {
        to = unit3(to, was);
        float a = angle_of(dot(cross(was, to), (V3){ 0, 1, 0 }), dot(was, to)), step = clampf(a, -4 * dt, 4 * dt);
        was = unit3(add(was, mul(cross((V3){ 0, 1, 0 }, was), step)), was);
    }
    play.heading = was;
    play.f.up = unit3((V3){ up.x * .46f, 1, up.z * .46f }, (V3){ 0, 1, 0 }), play.f.fwd = was;
}

// Now and then he looks at whoever is watching: near the top of a swing on one hand, or while he hangs still. The eyes go first, then
// the head, then chest and hips; when it is over they come back the same way. With the camera behind him it is a look over the shoulder.
// Anything else that happens ends it at once.
static bool one_hand(int clip) { return clip >= WEB_CLIP_a1 && clip <= WEB_CLIP_a5r; }
static bool calm(int clip, float rising) {               // to begin with; it may then last for the rest of the swing
    if (clip == WEB_CLIP_a3 || clip == WEB_CLIP_a3l || clip == WEB_CLIP_a3r) return rising > 0;
    return clip == WEB_CLIP_hang || clip == WEB_CLIP_a4 || clip == WEB_CLIP_a5 || clip == WEB_CLIP_a4l || clip == WEB_CLIP_a5l || clip == WEB_CLIP_a4r || clip == WEB_CLIP_a5r;
}
static void look_on(const WebOut *out, int clip, bool one, float dt) {
    static const float FAST[4] = { 24, 12, 7.5f, 5.5f };
    Frame *f = &play.f;
    play.look.clock += dt;
    if (out->holds_link) play.look.wait -= dt;
    bool may = play.look.known && out->holds_link && ((one && one_hand(clip)) || clip == WEB_CLIP_hang);
    V3 d = qrot(qconj(f->lean), sub(play.look.at, add(out->pos, mul(f->up, 1.f))));
    float dice = play.look.clock * 7.3f;
    dice -= (float)(int)dice;
    if (may && calm(clip, out->vel.y) && play.look.wait <= 0 && play.look.cut >= 1 && play.look.left <= 0 && out->clip_time > (clip == WEB_CLIP_hang ? .7f : .06f)) {
        play.look.left = clip == WEB_CLIP_hang ? 2.2f + .8f * dice : .95f + .3f * dice;
        play.look.wait = 7 + 8 * dice;
        play.look.side = d.x < 0 && (d.z > 0 || -d.x > -d.z * .4f) ? -1 : 1;       // straight behind him: over the left shoulder, the right arm is up
        f->look_yaw = play.look.side * .3f, f->look_pitch = 0, f->look_free = clip == WEB_CLIP_hang;
    }
    float *now = play.look.kept;
    bool going = play.look.left > 0 || now[1] > .001f || now[3] > .001f;
    if (!going) {
        play.look.cut = 1;
        for (int i = 0; i < 4; i++) f->look[i] = now[i] = 0;
        return;
    }
    if (!may && play.look.cut >= 1 && play.look.left > .7f) play.look.wait = 3;      // hardly seen: another one soon
    if (!may) play.look.cut = toward(play.look.cut, 0, dt / (f->look_free > 0 ? .4f : .15f));
    if (play.look.cut <= 0) {
        play.look.left = 0, play.look.cut = 1;
        for (int i = 0; i < 4; i++) f->look[i] = now[i] = play.look.v[i] = 0;
        return;
    }
    float yaw = angle_of(d.x, d.z), high = root2(d.x * d.x + d.z * d.z), side = play.look.side, near = 1 - 1 / (1 + dt * 14);
    if (yaw * side < -.6f) yaw += side * 6.2832f;
    float goal = side * clampf(yaw * side, -.6f, f->look_free > 0 ? 3.3f : 2.45f);
    f->look_yaw = toward(f->look_yaw, f->look_yaw + (goal - f->look_yaw) * near, 9 * dt);
    f->look_pitch += (clampf(-angle_of(d.y, high), -.5f, .45f) - f->look_pitch) * near;
    for (int i = 0; i < 4; i++) {
        float w = i == 3 && f->look_free > 0 ? 5 : FAST[i], x = w * dt, k = 1 / (1 + x + .48f * x * x + .235f * x * x * x), to = play.look.left > 0, e = now[i] - to, t = (play.look.v[i] + w * e) * dt;
        play.look.v[i] = (play.look.v[i] - w * t) * k;
        now[i] = to + (e + t) * k;
        f->look[i] = now[i] * smooth(play.look.cut);
    }
    play.look.left -= dt;
}

// Legs and the free arm have weight: when he speeds up or is braked they lag, swing past and settle.
static void sway_on(const WebOut *out, int clip, float dt) {
    bool loose = out->holds_link && clip >= 0 && (clip <= WEB_CLIP_b5r || (clip >= WEB_CLIP_low && clip <= WEB_CLIP_gr4) || clip == WEB_CLIP_fallinto || clip == WEB_CLIP_fallloop || clip == WEB_CLIP_calm);
    V3 to = { 0, 0, 0 };
    if (out->holds_link && play.moved && dt > .001f) {
        to = mul(sub(play.vel, out->vel), 1 / (dt * 32));
        float l = len(to);
        if (l > 1) to = mul(to, 1 / l);
    }
    play.vel = out->vel, play.moved = out->holds_link;
    play.sway_on = toward(play.sway_on, loose, dt / .3f);
    float h = dt > .034f ? .034f : dt;
    play.sway_v = add(play.sway_v, mul(sub(mul(sub(to, play.sway), 64), mul(play.sway_v, 7)), h));
    play.sway = add(play.sway, mul(play.sway_v, h));
    float l = len(play.sway);
    if (l > 1.2f) play.sway = mul(play.sway, 1.2f / l);
    play.f.sway = mul(play.sway, smooth(play.sway_on) * (minimal ? .4f : 1));
}

static bool sliding(int clip) { return clip == WEB_CLIP_castskid || (clip >= WEB_CLIP_m_fast && clip <= WEB_CLIP_f_rightt); }
static float spring(float x, float *v, float to, float w, float dt) {     // critically damped; the same whatever the frame rate
    float y = w * dt, k = 1 / (1 + y + .48f * y * y + .235f * y * y * y), e = x - to, t = (*v + w * e) * dt;
    *v = (*v - w * t) * k;
    return to + (e + t) * k;
}

// Coming down has weight: the harder he lands, the deeper hips and knees give way, and up again. put_pose keeps the feet where they are.
// `fall`: his speed one frame ago; on the frame he lands it is already gone from `out`.
static void land_on(const WebOut *out, int clip, float fall, float dt) {
    Frame *f = &play.f;
    bool skid = sliding(clip) && out->holds_link;
    if (out->events & WEB_EV_LAND) play.dip_v += clampf(fall * .018f, .05f, .24f) * (minimal ? .45f : 1) * 2.718f * 12, f->floor = f->floor > .01f ? f->floor : .01f;
    f->dip = spring(f->dip, &play.dip_v, 0, 12, dt);
    if (f->dip < .0005f && play.dip_v < .01f) f->dip = play.dip_v = 0;
    if (f->dip > .3f) f->dip = .3f;
    bool down = f->floor > 0 && (skid || f->dip > .02f);                      // only once he has really landed
    f->floor = toward(f->floor, down, dt / (down ? .1f : .3f));
    if (out->holds_link && !skid) f->floor = minimal ? toward(f->floor, 0, dt / .15f) : 0;                                // in the air there is none
}

// A web beside or behind him: he turns towards it from the hips up, or the arm would have to reach through his back.
static void twist_on(const WebOut *out, bool on, float dt) {
    Frame *f = &play.f;
    float goal = 0;
    if (on && out->holds_link) {
        V3 d = qrot(qconj(f->lean), sub(f->anchor, add(out->pos, mul(f->up, web_anim_fit[f->age].hip * 1.4f))));
        float flat = root2(d.x * d.x + d.z * d.z), l = len(d), a = angle_of(d.x, d.z), side = a < 0 ? -1 : 1;
        if (__builtin_fabsf(a) > 2.6f && play.twist_to * side < 0) a += 6.2832f * -side, side = -side;     // straight behind: stay on the side he turned to
        float free = side > 0 ? minimal ? .1f : .7f : 1.1f;                   // it is the right arm: there it reaches further round
        float from = minimal ? .2f : .5f;                                     // Minimal has no other hand and no lean to help: he faces a web on his left
        if (a * side > free) goal = side * clampf(a * side - free, 0, minimal ? 2.6f : 2.1f) * smooth(clampf((flat / (l + 1e-3f) - from) / .35f, 0, 1));
    }
    play.twist_to = goal;
    float was = f->twist, most = (minimal ? 4.5f : 6) * dt;
    f->twist = spring(was, &play.twist_v, goal, 13, dt);
    if (__builtin_fabsf(f->twist - was) > most) f->twist = toward(was, f->twist, most), play.twist_v = clampf(play.twist_v, -6, 6);
}

#define SLIP .2f
#define QUICK 7.f                       // of a cross-fade: about 9 degrees a frame at 60, at its fastest half as much again
static bool two_hands(int clip) { return (clip >= WEB_CLIP_b1 && clip <= WEB_CLIP_b5r) || clip == WEB_CLIP_up2 || clip == WEB_CLIP_down2 || clip == WEB_CLIP_hang; }

static void advance(const WebOut *out, float dt) {
    int clip = out->clip >= 0 && out->clip < WEB_CLIP_COUNT ? out->clip : -1;
    float blend = out->clip_blend > .02f ? out->clip_blend : clip < 0 ? .25f : .1f;
    bool shown = play.upper > 0 || play.lower > 0;
    float phase = out->clip_phase, time = out->clip_time;
    const int asked = clip;
    if (minimal) {                                                               // one pose for everything, on its own clock: so there is nothing to fade between
        if (clip == WEB_CLIP_equip && !out->holds_link) clip = -1;               // no performance
        if (clip >= 0) clip = WEB_CLIP_calm;
        play.calm_time += dt;
        if (play.calm_time >= SECONDS[WEB_CLIP_calm]) play.calm_time -= SECONDS[WEB_CLIP_calm];
        phase = play.calm_time / SECONDS[WEB_CLIP_calm], time = play.clip == WEB_CLIP_calm ? play.clip_time : 0;
        if (blend < .3f) blend = .3f;
    }
    bool trick = clip >= WEB_CLIP_r0 && clip <= WEB_CLIP_r90b;
    play.missed = trick && (play.missed || (!shown && time > .1f));
    if (play.missed) clip = WEB_CLIP_fallloop, phase = time / SECONDS[clip];      // switched on in the middle of a somersault: there is no way into it, he just falls
    if (minimal != play.minimal) play.minimal = minimal, play.settle = .6f;       // changed in mid swing: over to the other in his own time
    if (play.settle > 0) {
        play.settle -= dt;
        if (blend < .3f) blend = .3f;
    }
    if (clip >= 0) {
        Pose next;
        clip_pose(clip, phase * SECONDS[clip], &next);
        if (clip != play.clip || time < play.clip_time - .001f) {      // another clip, or the same one again
            if (shown) {
                for (int j = 0; j < WEB_JOINTS; j++) {
                    play.off.j[j] = qmul(play.now.j[j], qconj(next.j[j]));
                    float turn = len(way_from(play.now.j[j], next.j[j]));       // a long way round takes longer (a somersault cut short)
                    bool hinge = (j >= J_ARM2_L && j <= J_ARM2_R) || (j >= J_LEG2_L && j <= J_LEG2_R);    // fading longer, these would bend the wrong way
                    play.fade[j] = turn / QUICK > blend && !hinge ? turn / QUICK : blend;
                }
                play.since = 0;
                play.off.move = sub(play.now.move, next.move);
                for (int h = 0; h < 2; h++) play.off.grip[h] = play.now.grip[h] - next.grip[h];
                play.blend = play.left = blend;
            } else {
                play.left = 0, play.since = 9;                                   // from the game's own pose: the ramps below do it
            }
        }
        play.left = play.left > dt ? play.left - dt : 0;
        play.since += dt;
        float k = play.left > 0 ? smooth(play.left / play.blend) : 0;
        for (int j = 0; j < WEB_JOINTS; j++) {
            float k = play.since < play.fade[j] ? smooth(1 - play.since / play.fade[j]) : 0;
            play.now.j[j] = k > 0 ? qunit(qmul(qmix(ONE, play.off.j[j], k), next.j[j])) : next.j[j];
        }
        play.now.move = add(next.move, mul(play.off.move, k));
        for (int h = 0; h < 2; h++) play.now.grip[h] = clampf(next.grip[h] + play.off.grip[h] * k, 0, 1);
        play.clip_time = time;
    }
    play.clip = clip;
    play.upper = toward(play.upper, clip >= 0, dt / blend);
    play.lower = toward(play.lower, clip >= 0 && !web_anim_clip[clip].upper, dt / blend);
    if (out->holds_link) {
        play.f.fwd = out->fwd, play.f.up = out->up;
        if (minimal) upright(out, dt);
        lean_on(&play.f, dt);
    }
    play.tilt = toward(play.tilt, clip >= 0 && out->holds_link, dt / .2f);
    bool on = clip >= 0 && out->strand[0].on && !out->strand[0].loose;
    bool two = !minimal && (two_hands(clip) || out->strand[0].hand == 1);                      // hand 1: both hold it, the right one is the upper one
    Frame *f = &play.f;
    play.slip_left = play.slip_left > dt ? play.slip_left - dt : 0;
    if (on) {
        V3 to = out->strand[0].to;
        if (play.reach[0] <= 0 && play.reach[1] <= 0) play.slip_left = 0;
        else if (len(sub(to, play.to)) > 1) play.slip = sub(f->anchor, to), play.slip_left = SLIP;     // another strand: the arm swings over to it
        play.to = to;
        f->anchor = add(to, mul(play.slip, smooth(play.slip_left / SLIP)));
    }
    for (int h = 0; h < 2; h++) play.reach[h] = toward(play.reach[h], on && (h == 0 || two), dt / (minimal ? on ? .2f : .4f : !on ? .18f : two ? .3f : .1f));
    if (on) f->both = play.reach[0] <= 0 && play.reach[1] <= 0 ? two : toward(f->both, two, dt / .2f);

    f->calm = minimal;
    f->rest = minimal ? 1 : toward(f->rest, clip == WEB_CLIP_hang, dt / .3f);
    f->pose = play.now;
    play.borrow = toward(play.borrow, on && two && !two_hands(clip), dt / .3f);
    for (int j = J_CLAV_L; play.borrow > 0 && j <= J_WRIST_L; j += 2) {
        Quat r = play.now.j[j + 1];
        f->pose.j[j] = qmix(play.now.j[j], (Quat){ r.x, -r.y, -r.z, r.w }, smooth(play.borrow));
    }
    f->pose.grip[0] = mix(play.now.grip[0], play.now.grip[1], smooth(play.borrow));
    if (minimal) {
        static const V3 Y = { 0, 1, 0 };
        static const Quat FLAT[2] = { { -.105f, 0, 0, .9945f }, { -.165f, 0, 0, .9863f } };      // the ankles with both soles level
        f->pose.grip[1] = mix(f->pose.grip[1], 1, smooth(play.reach[0]));
        Quat level = qmix(ONE, between(Y, qrot(qconj(f->lean), Y)), .7f * smooth(play.tilt));     // the head stays up when he leans: he looks ahead
        f->pose.j[J_HEAD] = qmul(level, f->pose.j[J_HEAD]);
        for (int s = 0; s < 2; s++) f->pose.j[J_ANKLE_L + s] = qmix(f->pose.j[J_ANKLE_L + s], FLAT[s], smooth(f->floor));
    }
    f->upper = smooth(play.upper), f->lower = smooth(play.lower), f->tilt = smooth(play.tilt);
    for (int h = 0; h < 2; h++) f->reach[h] = smooth(play.reach[h]);
    look_on(out, clip, !two, dt);
    float fall = -play.vel.y;
    sway_on(out, clip, dt);
    land_on(out, asked, fall, dt);
    twist_on(out, on, dt);
    f->dt = dt, f->number++;
}

// ---------------------------------------------------------------- Link's unit
// gsys::ModelUnit: function table slots (bytes) and fields. The same in 1.0.0 and 1.1.1. Found from the script query
// ModelGetBoneLocalMatrix (its run function f_82a82420): how it reaches the model, FindBone and GetLocal. The others are their
// neighbours in the table 0x84b41960, told apart by what they do with the skeleton at unit + 0xf8 (+0x18 locals, +0x20 worlds).
enum { SLOT_FIND = 0x40, SLOT_SET_LOCAL = 0x58, SLOT_GET_LOCAL = 0x68, SLOT_GET_WORLD = 0x78, SLOT_CALC = 0x298, TABLE_BYTES = 0x330,
       UNIT_IGNORES_ROOT = 0x48,        // set: the unit's root is the identity, not the actor
       UNIT_NAMES = 0xD8, UNIT_SKELETON = 0xF8,     // what FindBone looks in; what the matrices are in
       COMPONENTS_MODEL = 0x08, MODEL_GSYS = 0x18, GSYS_COUNT = 0x20, GSYS_UNITS = 0x28 };
typedef int (*FindFn)(void *unit, const char *const *name);
typedef void (*SetLocalFn)(void *unit, const Mtx *m, int bone);
typedef void (*GetLocalFn)(void *unit, Mtx *m, V3 *scale, int bone);
typedef void (*GetWorldFn)(void *unit, Mtx *m, int bone);
typedef void (*CalcFn)(void *unit, const Mtx *root, const V3 *scale);

// What those slots must hold (offsets in main), so a table that isn't a ModelUnit's is never touched.
static const struct { const char *version; uint32_t find, set_local, get_local, get_world, calc; } KNOWN[] = {
    { "1.1.1", 0x735430, 0x3596300, 0x903230, 0x381360, 0x2AE300 },
    { "1.0.0", 0x3534440, 0x3535270, 0x8F6BB0, 0x296BB0, 0x184E80 },    // the same code, found by comparing with 1.1.1
};

typedef struct { const uintptr_t *from; uintptr_t slot[TABLE_BYTES / 8 + 2]; } Table;   // two words in front: offset to top, type
static Table tables[3];
static FindFn find_bone;
static SetLocalFn set_local;
static GetLocalFn get_local;
static GetWorldFn get_world;
static CalcFn game_calc;
static int64_t at_components = -1;
static uintptr_t want[5];

static enum { NOT_READY, BONES, SEQUENCER, NOTHING } way;
enum { ARM = J_WRIST_R - J_ARM1_L + 1 };
struct Body {
    void *unit, *names, *skeleton;
    int age, root, bone[WEB_JOINTS], finger[WEB_FINGERS], eye[2], eye_root[2];
    struct { Mtx theirs, ours; bool set; } kept[WEB_JOINTS + WEB_FINGERS + 2];   // to tell the game's pose from ours; calc() only
    struct { Quat was[ARM], now[ARM]; uint32_t number; bool set; } arm;       // the arms of the last two frames; calc() only
};
static Body bodies[3];                  // the newest and the ones before it
static Body *body;                      // Link's, or 0

// The frame for calc(), which runs on whatever thread updates models. Three buffers: the one being read isn't the next one written.
static Frame frames[3];
static int newest = -1;                 // the last one finished
static uint32_t unseen;                 // calc() calls since the last web_anim_apply
static uint32_t idle;                   // web_anim_apply calls since the last calc(): his model isn't being worked out
static struct { V3 at[2], elbow[2], root; uint32_t count, since; } hands;   // of the last calc(); since: count when this body was found

static bool same_bones(const Body *b) {                  // the unit still has the skeleton b's bone numbers are for
    return *(void **)((char *)b->unit + UNIT_NAMES) == b->names && *(void **)((char *)b->unit + UNIT_SKELETON) == b->skeleton;
}

static void *ptr_at(void *p, int offset) {
    char *a = (char *)p + offset;
    return p && kae_readable(a, 8) ? *(void **)a : 0;
}

static const uintptr_t *table_of(void *unit) {          // the game's own table of a unit, also when ours is in place; 0: not a unit
    const uintptr_t *t = ptr_at(unit, 0);
    if (!t) return 0;
    for (int i = 0; i < LEN(tables); i++)
        if (tables[i].from && t == &tables[i].slot[2]) return tables[i].from;
    if (!kae_readable(t - 2, TABLE_BYTES + 16)) return 0;
    static const int slots[5] = { SLOT_FIND, SLOT_SET_LOCAL, SLOT_GET_LOCAL, SLOT_GET_WORLD, SLOT_CALC };
    for (int i = 0; i < 5; i++)
        if (t[slots[i] / 8] != want[i]) return 0;
    return t;
}

// ---------------------------------------------------------------- the pose onto the bones
static Quat turn_about(V3 axis, float a) {              // |a| <= about 2.5
    float h = a / 2, h2 = h * h;
    float s = h * (1 - h2 / 6 * (1 - h2 / 20 * (1 - h2 / 42))), c = 1 - h2 / 2 * (1 - h2 / 12 * (1 - h2 / 30 * (1 - h2 / 56)));
    return qunit((Quat){ axis.x * s, axis.y * s, axis.z * s, c });
}

static void bone_get(Body *b, int slot, int bone, Mtx *m) {       // the game's own pose, also when ours is still in there
    V3 scale;
    get_local(b->unit, m, &scale, bone);
    if (b->kept[slot].set && same(m, &b->kept[slot].ours)) *m = b->kept[slot].theirs;
    else b->kept[slot].theirs = *m, b->kept[slot].set = false;
}
static void bone_set(Body *b, int slot, int bone, Quat q, V3 p) {
    Mtx m = mmake(q, p);
    V3 scale;
    set_local(b->unit, &m, bone);
    get_local(b->unit, &b->kept[slot].ours, &scale, bone);
    b->kept[slot].set = true;
}
static void bone_back(Body *b, int slot, int bone) {
    if (bone < 0 || !b->kept[slot].set) return;
    Mtx m;
    bone_get(b, slot, bone, &m);
    if (b->kept[slot].set) set_local(b->unit, &m, bone);
    b->kept[slot].set = false;
}

// Where hands can be round his head, in heights of the hips, from the head's joint: x his left, y up, z ahead, as his chest is turned.
// Measured on the two models: the child's head is big and his arms only just get past it, so his numbers are his own.
// r, top: half as wide as hair and hat with a wrist beside it, and as high. hold: right and left wrist with both hands on a strand.
// back: how far those may go back over the head with the strand.
static const struct { float r, top; V3 hold[2]; float back; } HEAD[2] = {
    { .22f, .45f, { { -.10f, .29f, .20f }, { .11f, .23f, .22f } }, .25f },     // child
    { .17f, .30f, { { -.08f, .34f, .09f }, { .07f, .25f, .14f } }, .6f },      // adult
};
typedef struct { Quat q[WEB_JOINTS]; V3 p[WEB_JOINTS]; Quat lq[WEB_JOINTS]; V3 lp[WEB_JOINTS]; Quat q0; V3 p0; float size; } Chain;

static void chain_from(Chain *c, int from) {
    for (int j = from; j < WEB_JOINTS; j++) {
        int up = web_anim_parent[j];
        Quat q = up < 0 ? c->q0 : c->q[up];
        c->q[j] = qmul(q, c->lq[j]);
        c->p[j] = add(up < 0 ? c->p0 : c->p[up], mul(qrot(q, c->lp[j]), c->size));
    }
}

// Two-bone reach: the wrist goes to `goal`, or as far towards it as the arm is long, the elbow to the side of `out`.
// Built from nothing, not turned on from the clip's arm: so the arm can't be wrung, whatever the clip does.
static void reach(Chain *c, const WebAnimFit *fit, int right, V3 goal, V3 out, V3 line, float how) {
    int a1 = J_ARM1_L + right, a2 = J_ARM2_L + right, wr = J_WRIST_L + right;
    float a = len(c->lp[a2]) * c->size, b = len(c->lp[wr]) * c->size;
    if (a < 1e-4f || b < 1e-4f) return;
    V3 s = c->p[a1], way_to = sub(goal, s), dir = unit3(way_to, (V3){ 0, 1, 0 });
    float d = clampf(len(way_to), __builtin_fabsf(a - b) + .15f * (a < b ? a : b), (a + b) * .995f);
    float along = (a * a - b * b + d * d) / (2 * d), high = root2(a * a - along * along);
    V3 aside = unit3(sub(out, mul(dir, dot(out, dir))), cross(dir, (V3){ 0, 0, 1 }));
    V3 x = unit3(add(mul(dir, along), mul(aside, high)), dir), fore = unit3(sub(mul(dir, d), mul(x, a)), dir);
    // in the T pose the arm points to his side (x), and the elbow bends it ahead (z)
    float cosine = clampf(dot(x, fore), -1, 1), ch = root2((1 + cosine) / 2), sh = root2((1 - cosine) / 2);
    V3 z = unit3(sub(fore, mul(x, cosine)), mul(aside, -1));
    if (right) x = mul(x, -1);
    V3 y = cross(z, x);
    Mtx m = { { { x.x, y.x, z.x, 0 }, { x.y, y.y, z.y, 0 }, { x.z, y.z, z.z, 0 } } };
    Quat upper = mquat(&m), bend = { 0, right ? sh : -sh, 0, ch };
    c->lq[a1] = qmix(c->lq[a1], qunit(qmul(qconj(c->q[web_anim_parent[a1]]), qmul(upper, fit->b[a1]))), how);
    c->lq[a2] = qmix(c->lq[a2], qunit(qmul(qmul(fit->a[a2], bend), fit->b[a2])), how);
    // the fist: turned so that the strand runs out on the thumb's side, as far as a forearm turns
    Quat arm = qmul(upper, bend);
    V3 l = qrot(qconj(arm), line);
    float m2 = root2(l.y * l.y + l.z * l.z);
    if (m2 > .15f && l.y > 0) {
        float co = clampf(l.z / m2, -.85f, 1), w = how * smooth(clampf((m2 - .15f) / .4f, 0, 1)) * (l.z > 0 ? 1 : clampf(l.y / m2 * 3, 0, 1));
        Quat roll = { -root2((1 - co) / 2), 0, 0, root2((1 + co) / 2) };
        c->lq[wr] = qmix(c->lq[wr], qunit(qmul(qmul(fit->a[wr], roll), fit->b[wr])), w);
    }
    chain_from(c, a1);
}

// Keeps the web hand out of his face and hair: near the head it goes round to `side` (-1 right, 1 left) and to the front.
// From the far side there is no way round: there the arm lets go of the line (*how) and stays where the clip has it.
// `o` and what it gives back: as in HEAD.
static V3 clear_of_head(int age, V3 o, float side, float front, float *how) {
    float r = HEAD[age].r, out = root2(o.x * o.x + o.z * o.z);
    float level = smooth(clampf((o.y + .3f) / .2f, 0, 1)) * smooth(clampf((HEAD[age].top + .3f - o.y) / .2f, 0, 1));
    float w = level * smooth(clampf((1.6f * r - out) / (.9f * r), 0, 1));
    if (out > .75f * r) *how *= 1 - level * smooth(clampf((out / r - .75f) / .25f, 0, 1)) * smooth(clampf(-.25f - (o.x * side + o.z * front) / out * 2.5f, 0, 1));
    return add(o, (V3){ (side * r * 1.1f - o.x) * w, 0, (front * r * 1.1f - o.z) * w });
}

// Both hands on it: in front of his hat or forehead, where they leave his eyes free. A strand well ahead of him is held out ahead.
static V3 both_hold(int age, int left, V3 line, float arm, float rest) {
    V3 at = HEAD[age].hold[left], chest = { 0, -.15f, 0 }, from = sub(at, chest);
    float f = root2(line.y * line.y + line.z * line.z), ahead = line.z <= 0 ? 0 : line.y <= 0 ? 1 : smooth(clampf((line.z / (f + 1e-5f) - .64f) / .3f, 0, 1));
    V3 far = add(mul(line, arm * (left ? .72f : .9f)), (V3){ left ? .05f : -.05f, 0, 0 });
    if (line.y < 0 && rest > 0) {                                    // a web that runs down from him (he stands above it): held in front of his belly, not up at his face
        float w = rest * smooth(clampf(line.y * -2.5f, 0, 1));
        V3 low = { left ? .05f : -.05f, -.5f, .34f };
        from = add(mul(from, 1 - w), mul(sub(low, chest), w)), ahead = mix(ahead, smooth(clampf(line.z / .6f, 0, 1)), w);
    }
    from.x += line.x * .35f;
    if (line.z < 0) from.z += line.z * .47f * HEAD[age].back;
    return add(chest, add(mul(from, 1 - ahead), mul(far, ahead)));
}

// The arms from one frame to the next: a little behind while they follow a strand, and never faster than an arm can be
static void arms_on(Body *b, Chain *c, const Frame *f, const float how[2]) {
    if (b->arm.number != f->number) {
        b->arm.set = b->arm.set && f->number - b->arm.number == 1;
        for (int i = 0; i < ARM; i++) b->arm.was[i] = b->arm.now[i];
        b->arm.number = f->number;
    }
    for (int i = 0; i < ARM; i++) {
        Quat to = c->lq[J_ARM1_L + i];
        if (b->arm.set) {
            float x = f->dt / .03f, w = mix(1, 1 - 1 / (1 + x + .48f * x * x), how[!(i & 1)]);
            V3 e = way_from(to, b->arm.was[i]);
            float l = len(e), most = (i < 4 ? 20 : 12) * f->dt;      // radians, near enough: 19 degrees in 1/60 s, the hand 11
            if (l * w > most) w = most / l;
            to = qmix(b->arm.was[i], to, w);
        }
        c->lq[J_ARM1_L + i] = b->arm.now[i] = to;
    }
    b->arm.set = true;
    chain_from(c, J_ARM1_L);
}

// Hips down by f->dip, the lowest foot on the floor, and the legs bent to match: his feet turn as they did, and don't slide.
// SOLE: heel and toes from the ankle, in heights of the hips, as he stands.
static const V3 SOLE[2][2] = { { { 0, -.101f, -.06f }, { 0, -.101f, .15f } }, { { 0, -.113f, -.05f }, { 0, -.113f, .15f } } };
static void legs_on(Chain *c, const WebAnimFit *fit, const Frame *f, float ground) {
    float hip = fit->hip * c->size, low = 9, sink = f->dip * hip;
    V3 goal[2];
    Quat foot[2];
    for (int s = 0; s < 2; s++) {
        goal[s] = c->p[J_ANKLE_L + s], foot[s] = c->q[J_ANKLE_L + s];
        for (int i = 0; i < 2; i++) {
            float y = goal[s].y + qrot(qmul(foot[s], qconj(fit->b[J_ANKLE_L + s])), mul(SOLE[f->age][i], hip)).y - ground;
            if (y < low) low = y;
        }
    }
    for (int s = 0; s < 2 && low > 0; s++) {               // a hand on the floor: no lower than that
        float y = c->p[J_WRIST_L + s].y - ground - .07f * hip;
        if (y < low) low = y > 0 ? y : 0;
    }
    float lift = -low * smooth(f->floor);
    for (int s = 0; s < 2; s++) {
        goal[s].y += lift;
        float leg = len(c->lp[J_LEG2_L + s]) + len(c->lp[J_ANKLE_L + s]), far = len(sub(goal[s], add(c->p[J_LEG1_L + s], (V3){ 0, lift - sink, 0 })));
        float least = leg * c->size * .36f;                // a knee bends no further
        if (far < least) sink = sink > least - far ? sink - (least - far) : 0;
    }
    c->lp[J_ROOT] = add(c->lp[J_ROOT], mul(qrot(qconj(c->q0), (V3){ 0, lift - sink, 0 }), 1 / c->size));
    chain_from(c, 0);
    if (sink < 1e-4f) return;
    for (int s = 0; s < 2; s++) {
        int j1 = J_LEG1_L + s, j2 = J_LEG2_L + s, j3 = J_ANKLE_L + s;
        V3 h = c->p[j1], k = c->p[j2], a = c->p[j3], to = sub(goal[s], h);
        float la = len(sub(k, h)), lb = len(sub(a, k)), d = clampf(len(to), __builtin_fabsf(la - lb) + .01f * la, (la + lb) * .999f);
        if (la < 1e-4f || lb < 1e-4f) continue;
        V3 dir = unit3(to, (V3){ 0, -1, 0 }), was = unit3(sub(a, h), dir), out = sub(sub(k, h), mul(was, dot(sub(k, h), was)));
        V3 ahead = qrot(qmul(c->q[J_ROOT], qconj(fit->b[J_ROOT])), (V3){ 0, 0, .02f * la });      // a straight leg bends ahead
        out = add(out, ahead);
        out = unit3(sub(out, mul(dir, dot(out, dir))), ahead);
        float along = (la * la - lb * lb + d * d) / (2 * d), high = root2(la * la - along * along);
        V3 knee = add(mul(dir, along), mul(out, high));
        Quat q1 = qmul(between(sub(k, h), knee), c->q[j1]), q2 = qmul(between(sub(a, k), sub(mul(dir, d), knee)), c->q[j2]);
        c->lq[j1] = qunit(qmul(qconj(c->q[web_anim_parent[j1]]), q1));
        c->lq[j2] = qunit(qmul(qconj(q1), q2));
        c->lq[j3] = qunit(qmul(qconj(q2), foot[s]));
    }
    chain_from(c, J_LEG1_L);
}

// The child's arms are short: with both hands on the web they would cross his face. So he looks out below them: chin down, and turned a
// little to the side the web is on.
static void free_eyes(Chain *c, const WebAnimFit *fit, const Frame *f, float w) {
    static const V3 X = { 1, 0, 0 }, Y = { 0, 1, 0 }, Z = { 0, 0, 1 };
    Quat chest = qmul(c->q[J_SPINE2], qconj(fit->b[J_SPINE2])), now = qmul(qconj(chest), qmul(c->q[J_HEAD], qconj(fit->b[J_HEAD])));
    V3 web = qrot(qconj(chest), unit3(sub(f->anchor, c->p[J_HEAD]), (V3){ 0, 1, 0 }));
    float side = clampf(web.x / .3f, -1, 1);
    w *= smooth(clampf(web.y * 2.5f, 0, 1));             // a web below him: the arms aren't up there
    Quat to = qmul(qmul(turn_about(Y, side * .3f), qmul(turn_about(X, .22f), turn_about(Z, side * -.2f))), qmix(ONE, now, .3f)), neck = qmix(ONE, to, .15f), head = qmul(qconj(neck), to);
    c->lq[J_NECK] = qmix(c->lq[J_NECK], qunit(qmul(qmul(fit->a[J_NECK], neck), fit->b[J_NECK])), w);
    c->lq[J_HEAD] = qmix(c->lq[J_HEAD], qunit(qmul(qmul(fit->a[J_HEAD], head), fit->b[J_HEAD])), w);
}

// How the look at the camera is shared out, in radians: hips and chest only help when it is far round. Hanging on the web he swivels on
// it, or his own raised arms would be in front of his face.
typedef struct { float hips, chest, head, eyes; } Look;
static Look look_shares(const Frame *f) {
    float s = f->look_yaw < 0 ? -1 : 1, y = f->look_yaw * s;
    float hips = f->look_free > 0 ? clampf(y * 1.03f, 0, 3.3f) : clampf((y - .8f) * .5f, 0, .45f), chest = clampf((y - hips - .5f) * .6f, 0, .45f);
    hips *= f->look[3] * f->tilt, chest *= f->look[2] * f->tilt;
    float head = clampf(y, -.6f, 1.2f + hips + chest);                       // never further than the neck can follow by now
    return (Look){ s * hips, s * chest, s * head, s * clampf(y - head, 0, .35f) };
}
static float chin(const Frame *f) { return f->look_free > 0 ? f->age ? .1f : .3f : 0; }     // hanging he looks from under his hair: the head so far down, the eyes up again
static void turn_head(Chain *c, const WebAnimFit *fit, const Frame *f, const Look *l) {
    float side = f->look_yaw < 0 ? -1 : 1, w = f->look[1];
    static const V3 X = { 1, 0, 0 }, Y = { 0, 1, 0 }, Z = { 0, 0, 1 };
    Quat to = qmul(f->lean, qmul(turn_about(Y, l->head), qmul(turn_about(X, f->look_pitch + chin(f)), turn_about(Z, -side * .13f))));   // the head a little on one side
    Quat chest = qmul(c->q[J_SPINE2], qconj(fit->b[J_SPINE2])), turn = qmul(qconj(chest), to);
    float far = len(way_from(turn, ONE));
    if (far > 1.23f) turn = qmix(ONE, turn, 1.23f / far);                    // 76 degrees is as far as a neck goes
    Quat neck = qmix(ONE, turn, .42f), head = qmul(qconj(neck), turn);
    c->lq[J_NECK] = qmix(c->lq[J_NECK], qunit(qmul(qmul(fit->a[J_NECK], neck), fit->b[J_NECK])), w);
    c->lq[J_HEAD] = qmix(c->lq[J_HEAD], qunit(qmul(qmul(fit->a[J_HEAD], head), fit->b[J_HEAD])), w);
    chain_from(c, J_NECK);
}

static void put_pose(Body *b, const Frame *f, const Mtx *root, float size) {
    void *unit = b->unit;
    const WebAnimFit *fit = &web_anim_fit[f->age];
    Chain c;
    Mtx m[WEB_JOINTS], base = mmake(ONE, (V3){ 0, 0, 0 }), top;
    V3 scale;
    if (b->root >= 0) get_local(unit, &base, &scale, b->root);
    if (*(void **)((char *)unit + UNIT_IGNORES_ROOT)) top = mmake(ONE, (V3){ 0, 0, 0 });
    else top = *root;
    Quat tq = mquat(&top);
    c.size = size;
    c.q0 = qmul(tq, mquat(&base));
    c.p0 = add(mpos(&top), mul(qrot(tq, mpos(&base)), size));

    Look l = look_shares(f);
    V3 sway = qrot(qconj(f->lean), f->sway);
    for (int j = 0; j < WEB_JOINTS; j++) {
        bool low = j == J_ROOT || j == J_WAIST || j >= J_LEG1_L;
        float w = low ? f->lower : f->upper;
        bone_get(b, j, b->bone[j], &m[j]);
        Quat turn = f->pose.j[j];
        if (j == J_ROOT) turn = qmul(turn_about((V3){ 0, 1, 0 }, l.hips + f->twist * .64f), turn);
        else if (j == J_SPINE1 || j == J_SPINE2) turn = qmul(turn_about((V3){ 0, 1, 0 }, l.chest / 2 + f->twist * .18f), turn);
        else if (j == J_LEG1_L || j == J_LEG1_R || (j == J_ARM1_L && f->both < 1)) {
            float much = j == J_LEG1_L ? .32f : j == J_LEG1_R ? .24f : .3f * (1 - f->both);
            turn = qmul(turn_about((V3){ 1, 0, 0 }, -sway.z * much), qmul(turn_about((V3){ 0, 0, 1 }, sway.x * much * .7f), turn));
        }
        Quat ours = qmul(qmul(fit->a[j], turn), fit->b[j]);
        c.lp[j] = mpos(&m[j]);
        if (j == J_ROOT) {                               // the whole body: leaning with the web, about the hips
            Quat fix = qmix(ONE, qmul(qconj(c.q0), f->lean), f->tilt);
            ours = qmul(fix, ours);
            V3 p = add((V3){ 0, fit->hip, 0 }, qrot(fix, mul(f->pose.move, fit->hip)));
            c.lp[j] = add(mul(c.lp[j], 1 - w), mul(p, w));
        }
        c.lq[j] = qmix(mquat(&m[j]), qunit(ours), w);
        if (f->dip > 0 && (j == J_SPINE1 || j == J_HEAD || j == J_ARM1_L || j == J_ARM1_R)) {      // the chest goes down with it, the arms go out
            Quat e = j == J_SPINE1 ? turn_about((V3){ 1, 0, 0 }, f->dip * 1.3f) : j == J_HEAD ? turn_about((V3){ 1, 0, 0 }, -f->dip * .8f) : turn_about((V3){ 0, 0, j == J_ARM1_L ? 1 : -1 }, f->dip * 1.7f);
            c.lq[j] = qmul(qmul(qmul(fit->a[j], e), qconj(fit->a[j])), c.lq[j]);
        }
    }
    chain_from(&c, 0);
    if (f->dip > 0 || f->floor > 0) legs_on(&c, fit, f, root->m[1][3]);
    if (f->look[0] > 0 || f->look[1] > 0) turn_head(&c, fit, f, &l);

    float hand_w[2] = { f->reach[0] * f->upper, f->reach[1] * f->upper }, used[2] = { 0, 0 };    // right, left
    float hip = fit->hip * c.size;
    Quat chest = qmul(c.q[J_SPINE2], qconj(fit->b[J_SPINE2])), out_of = qconj(chest);   // turns x left, y up, z ahead into the world
    for (int k = 0; k < 2; k++) {
        int right = !k;                                      // joints come left, right; the right arm first
        float how = hand_w[k];
        if (how <= 0) continue;
        int a1 = J_ARM1_L + right;
        float arm = (len(c.lp[a1 + 2]) + len(c.lp[a1 + 4])) * c.size, side = right ? -1 : 1;
        V3 s = c.p[a1], to = sub(f->anchor, s);
        float far = len(to);
        how *= clampf(far / arm * 2 - 1, 0, 1);          // too near to point at
        if (how <= 0) continue;
        V3 dir = mul(to, 1 / far), line = qrot(out_of, dir), at = c.p[J_HEAD];
        V3 one = mul(qrot(out_of, sub(add(s, mul(dir, arm * .97f)), at)), 1 / hip);
        one.x += side * .16f * f->rest * smooth(clampf((-.45f - line.y) / .4f, 0, 1));      // straight down: beside his hip, not in it
        float one_how = how;
        one = clear_of_head(f->age, one, side * .97f, .22f, &one_how);
        V3 goal = add(one, mul(sub(both_hold(f->age, k, line, arm / hip, f->rest), one), k ? 1 : f->both));
        how = k ? how : mix(one_how, how, f->both);
        // behind his back or under him: let go of the line a little instead of twisting round
        how *= mix(clampf((line.z + line.y * .6f + .85f) / .5f, 0, 1), 1, f->rest * f->both * smooth(clampf((-.2f - line.y) / .3f, 0, 1)));
        V3 elbow = { side, -.8f * clampf(line.z, 0, 1), mix(-.45f, -.1f, f->both) };
        if (k) {                                             // the second hand is below the first one, seen along the strand
            float over = dot(sub(goal, mul(qrot(out_of, sub(c.p[J_WRIST_R], at)), 1 / hip)), line) + .04f;
            if (over > 0) goal = sub(goal, mul(line, over * f->both));
        }
        if (f->calm) {                                       // Minimal: up to the web and down again in front of him, not the short way behind his back
            V3 from = mul(qrot(out_of, sub(s, at)), 1 / hip), up = sub(goal, from), hang = sub(mul(qrot(out_of, sub(c.p[a1 + 4], at)), 1 / hip), from);
            float a = len(up), b = len(hang), w = how, bow = (1 - dot(up, hang) / (a * b + 1e-5f)) * w * (1 - w);
            V3 way = add(add(mul(up, w * w / (a + 1e-5f)), mul(hang, (1 - w) * (1 - w) / (b + 1e-5f))), (V3){ side * .5f * bow, 0, bow * 1.2f });
            goal = add(from, mul(unit3(way, (V3){ 0, 0, 1 }), mix(b, a, w)));
            how = smooth(clampf(w * 4, 0, 1));
        }
        V3 ball = { 0, .1f, 0 }, off = sub(goal, ball);      // wherever that is: not in his head
        float room = HEAD[f->age].r * 1.28f, l = len(off);
        if (l < room) goal = add(ball, mul(unit3(off, (V3){ 0, 0, 1 }), room));
        reach(&c, fit, right, add(at, qrot(chest, mul(goal, hip))), qrot(chest, elbow), dir, how);
        used[k] = how;
    }
    arms_on(b, &c, f, used);
    if (!f->age && f->both > 0 && f->reach[1] > 0) free_eyes(&c, fit, f, f->both * f->reach[1] * f->upper * (1 - f->look[1]));     // last: his hands stay where they are

    for (int j = 0; j < WEB_JOINTS; j++) bone_set(b, j, b->bone[j], c.lq[j], c.lp[j]);

    // The eyes: the game's own fall looks 24 degrees down, so they start from straight ahead (no turn at all in both models), and go
    // further round than the head when he looks at the camera: about the head's own up
    for (int h = 0; h < 2; h++) {
        int slot = WEB_JOINTS + WEB_FINGERS + h;
        float a = l.eyes * f->look[0], up = chin(f) * f->look[0];
        if (b->eye[h] < 0 || b->eye_root[h] < 0) continue;
        if (f->lower <= 0) { bone_back(b, slot, b->eye[h]); continue; }
        Mtx e, in, head;
        Quat to = ONE;
        bone_get(b, slot, b->eye[h], &e);
        if ((__builtin_fabsf(a) > .001f || up > .001f) && hands.count != hands.since) {
            get_world(unit, &in, b->eye_root[h]), get_world(unit, &head, b->bone[J_HEAD]);      // of the last frame: how the eye sits in the head
            Quat seat = qmul(qconj(mquat(&head)), mquat(&in)), turn = qmul(qconj(fit->b[J_HEAD]), qmul(qmul(turn_about((V3){ 0, 1, 0 }, a), turn_about((V3){ 1, 0, 0 }, -up)), fit->b[J_HEAD]));
            to = qunit(qmul(qconj(seat), qmul(turn, seat)));
        }
        bone_set(b, slot, b->eye[h], qmix(mquat(&e), to, f->lower), mpos(&e));
    }

    // fingers: closed as far as the clip says, but a hand the game has closed further (a sword, a shield) stays closed
    static const float CURL[5][3] = { { .5f, .5f, .6f }, { 1.25f, 1.5f, 1.0f }, { 1.3f, 1.55f, 1.0f }, { 1.3f, 1.55f, 1.0f }, { 1.3f, 1.5f, 1.0f } };
    static const V3 THUMB = { .59f, .47f, -.65f };
    for (int i = 0; i < WEB_FINGERS && f->upper > 0; i++) {
        if (b->finger[i] < 0) continue;
        int right = i >= 15, finger = i % 15 / 3, part = i % 3, slot = WEB_JOINTS + i;
        float a = CURL[finger][part] * f->pose.grip[right];
        V3 axis = finger ? (V3){ 0, 0, right ? 1 : -1 } : (V3){ THUMB.x, right ? -THUMB.y : THUMB.y, right ? -THUMB.z : THUMB.z };
        Mtx g;
        bone_get(b, slot, b->finger[i], &g);
        Quat rest = qmul(fit->fa[i], fit->fb[i]), theirs = mquat(&g), curl = turn_about(axis, a);
        if (__builtin_fabsf(qdot(theirs, rest)) < curl.w && finger) { bone_back(b, slot, b->finger[i]); continue; }
        bone_set(b, slot, b->finger[i], qmix(theirs, qunit(qmul(qmul(fit->fa[i], curl), fit->fb[i])), f->upper), mpos(&g));
    }
}

// hookshot.c's, if it is there: it wants his wrist as soon as that is known, and his hand closed
__attribute__((weak)) bool web_hook_held(void) { return false; }
__attribute__((weak)) void web_hook_posed(const float wrist[12], const V3 *root, bool adult) { (void)wrist; (void)root; (void)adult; }

static void calc(void *unit, const Mtx *root, const V3 *scale) {
    Body *b = __atomic_load_n(&body, __ATOMIC_ACQUIRE);
    int n = __atomic_load_n(&newest, __ATOMIC_ACQUIRE);
    uint64_t start = web_ticks();
    bool link = b && n >= 0 && frames[n].body == b && b->unit == unit && same_bones(b);
    if (link) {
        static Frame f;                                   // one unit, one thread at a time
        f = frames[n];
        if (web_hook_held()) f.pose.grip[1] = 1;
        bool here = __atomic_fetch_add(&unseen, 1, __ATOMIC_RELAXED) < 20;
        if (here && (f.upper > 0 || f.lower > 0 || f.dip > 0)) {
            put_pose(b, &f, root, scale ? scale->x : 1);
        } else {
            b->arm.set = false;
            for (int j = 0; j < WEB_JOINTS; j++) bone_back(b, j, b->bone[j]);
            for (int i = 0; i < WEB_FINGERS; i++) bone_back(b, WEB_JOINTS + i, b->finger[i]);
            for (int i = 0; i < 2; i++) bone_back(b, WEB_JOINTS + WEB_FINGERS + i, b->eye[i]);
        }
    }
    if (link) web_spent(WEB_T_MODEL, start);
    game_calc(unit, root, scale);
    if (link) {
        start = web_ticks();
        for (int h = 0; h < 2; h++) {                     // [0] right, [1] left: the end of the forearm, a little into the hand
            Mtx w;
            get_world(unit, &w, b->bone[h ? J_WRIST_L : J_WRIST_R]);
            V3 along = { w.m[0][0], w.m[1][0], w.m[2][0] };
            hands.at[h] = add(mpos(&w), mul(along, (h ? .06f : -.06f) * web_anim_fit[b->age].hip));
            get_world(unit, &w, b->bone[h ? J_ARM2_L : J_ARM2_R]);
            hands.elbow[h] = mpos(&w);
        }
        hands.root = mpos(root);
        __atomic_store_n(&idle, 0, __ATOMIC_RELAXED);
        __atomic_fetch_add(&hands.count, 1, __ATOMIC_RELEASE);
        Mtx wrist;
        get_world(unit, &wrist, b->bone[J_WRIST_R]);
        web_hook_posed(wrist.m[0], &hands.root, b->age);
        web_spent(WEB_T_MODEL, start);
    }
}

// ---------------------------------------------------------------- the interface
// The next best thing if the bones can't be reached: ask the game's own animation sequencer for something that fits. Known from the
// Emotes mod: the game asks for its own again every frame, so on the ground this only twitches; in the air it was never tried.
static struct { void (*play)(void *request); int clip; } seq = { 0, -1 };

static const char *command_for(int clip) {
    if (clip >= WEB_CLIP_m_fast) return "Slide";
    if (clip >= WEB_CLIP_fallinto) return clip == WEB_CLIP_wall ? "WallHit" : clip == WEB_CLIP_freefall ? "ParasailGlide" : "Fall";
    if (clip >= WEB_CLIP_r0) return clip >= WEB_CLIP_r45 ? "Rolling" : "Jump";
    if (clip == WEB_CLIP_equip) return 0;
    if (clip == WEB_CLIP_castskid || (clip >= WEB_CLIP_gl1 && clip <= WEB_CLIP_gr4)) return "Slide";
    return "HookshotMove";
}

static void sequencer(void *actor, int clip) {
    if (clip == seq.clip) return;
    seq.clip = clip;
    const char *command = clip < 0 ? "Wait" : command_for(clip);
    if (!command) return;
    static uint64_t no_node[64];                          // the request's caller; only handed on to a profiler
    struct { void *actor; const char *command; int32_t partial; float rate, minus[2]; uint8_t same, rest[7]; void *node; } r = { actor, command, 0, 1, { -1, -1 }, 1, { 0 }, no_node };
    _Static_assert(sizeof r == 0x30, "the request of f_802222a0");
    seq.play(&r);
}

static bool take_unit(void *actor) {                      // finds Link's body and puts our table in; true once it is in place
    void *model = ptr_at(ptr_at(ptr_at(actor, (int)at_components), COMPONENTS_MODEL), MODEL_GSYS);
    void **units = ptr_at(model, GSYS_UNITS);
    if (!units) return false;
    int count = *(int32_t *)((char *)model + GSYS_COUNT);
    for (int u = 0; u < count && u < 16; u++) {
        void *unit = ptr_at(ptr_at(units, u * 8), 0);
        const uintptr_t *from = unit ? table_of(unit) : 0;
        if (!from) continue;
        Body *was = body;
        if (was && unit == was->unit && *(const uintptr_t **)unit != from && same_bones(was)) return true;     // still ours

        int bone[WEB_JOINTS], j;
        for (j = 0; j < WEB_JOINTS && (bone[j] = find_bone(unit, &web_anim_joint[j])) >= 0; j++) {}
        if (j < WEB_JOINTS) continue;                     // not the body (a face, say), or a model with other bones
        Mtx m;
        V3 scale;
        get_local(unit, &m, &scale, bone[J_LEG2_L]);      // child or adult: by the length of the thigh
        float thigh = __builtin_fabsf(m.m[0][3]);
        if (!(thigh > web_anim_fit[0].thigh / 2)) continue;      // the game hasn't posed him yet: next frame
        Table *t = 0;
        for (int i = 0; i < LEN(tables) && !t; i++)
            if (tables[i].from == from || !tables[i].from) t = &tables[i];
        if (!t) return false;
        __atomic_store_n(&body, (Body *)0, __ATOMIC_RELEASE);
        if (!t->from) {
            for (int i = 0; i < LEN(t->slot); i++) t->slot[i] = from[i - 2];
            t->slot[SLOT_CALC / 8 + 2] = (uintptr_t)calc;
            t->from = from;
        }
        static const char *const root = "Root";
        static int turn;
        Body *b = &bodies[turn = (turn + 1) % LEN(bodies)];
        b->unit = unit, b->names = *(void **)((char *)unit + UNIT_NAMES), b->skeleton = *(void **)((char *)unit + UNIT_SKELETON);
        b->root = find_bone(unit, &root);
        for (int i = 0; i < WEB_JOINTS; i++) b->bone[i] = bone[i];
        for (int i = 0; i < WEB_FINGERS; i++) b->finger[i] = find_bone(unit, &web_anim_finger[i]);
        static const char *const eyes[4] = { "Eyeball_L", "Eyeball_R", "Eyeball_Root_L", "Eyeball_Root_R" };
        for (int i = 0; i < 2; i++) b->eye[i] = find_bone(unit, &eyes[i]), b->eye_root[i] = find_bone(unit, &eyes[i + 2]);
        for (int i = 0; i < LEN(b->kept); i++) b->kept[i].set = false;
        b->arm.set = false;
        b->age = thigh > (web_anim_fit[0].thigh + web_anim_fit[1].thigh) / 2;
        play.upper = play.lower = play.tilt = play.left = play.reach[0] = play.reach[1] = 0;
        play.clip = -1;
        hands.since = hands.count;
        __atomic_store_n(&body, b, __ATOMIC_RELEASE);
        __atomic_store_n((const uintptr_t **)unit, &t->slot[2], __ATOMIC_RELEASE);
        web_log("anim: on Link's bones (%s, unit %d)", b->age ? "adult" : "child", u);
        return true;
    }
    return false;
}

void web_anim_release(uint64_t link_actor) {              // after the poses have blended out: calc() has put his own locals back
    Body *b = body;
    if (way != BONES || !b) return;
    void *model = ptr_at(ptr_at(ptr_at((void *)(uintptr_t)link_actor, (int)at_components), COMPONENTS_MODEL), MODEL_GSYS);
    void **units = ptr_at(model, GSYS_UNITS);
    int count = units ? *(int32_t *)((char *)model + GSYS_COUNT) : 0;
    for (int u = 0; u < count && u < 16; u++) {           // only a unit he still has: another may be gone
        void *unit = ptr_at(ptr_at(units, u * 8), 0);
        const uintptr_t *from = unit == b->unit ? table_of(unit) : 0;
        if (from) __atomic_store_n((const uintptr_t **)unit, from, __ATOMIC_RELEASE);
    }
    __atomic_store_n(&body, (Body *)0, __ATOMIC_RELEASE);
    web_log("anim: Link's bones are the game's again");
}

bool web_anim_init(void) {
    const char *v = kae_game_version();
    uintptr_t base = kae_game_base();
    at_components = kae_field("Actor.components");
    seq.play = (void (*)(void *))kae_sym("AsPlay");
    way = seq.play ? SEQUENCER : NOTHING;
    for (int i = 0; i < LEN(KNOWN) && base && at_components >= 0; i++) {
        const char *k = KNOWN[i].version;
        int c = 0;
        while (k[c] && k[c] == v[c]) c++;
        if (k[c] || v[c]) continue;
        want[0] = base + KNOWN[i].find, want[1] = base + KNOWN[i].set_local, want[2] = base + KNOWN[i].get_local;
        want[3] = base + KNOWN[i].get_world, want[4] = base + KNOWN[i].calc;
        find_bone = (FindFn)want[0], set_local = (SetLocalFn)want[1], get_local = (GetLocalFn)want[2];
        get_world = (GetWorldFn)want[3], game_calc = (CalcFn)want[4];
        way = BONES;
    }
    if (way != BONES) web_log("anim: this game version's bones aren't known: %s", way == SEQUENCER ? "using the game's own animations" : "no animations");
    return way != NOTHING;
}

void web_anim_minimal(bool on) { minimal = on; }

void web_anim_camera(V3 at) { play.look.at = at, play.look.known = true; }

void web_anim_apply(uint64_t link_actor, const WebOut *out) {
    void *actor = (void *)(uintptr_t)link_actor;
    float dt = dt_since_last();
    if (!actor || way == NOT_READY || way == NOTHING) return;
    if (way == BONES) {
        static int missing;
        if (take_unit(actor)) {
            missing = 0;
            advance(out, dt);
            int n = newest < 0 ? 0 : (newest + 1) % LEN(frames);
            play.f.body = body, play.f.age = body->age;
            frames[n] = play.f;
            __atomic_store_n(&newest, n, __ATOMIC_RELEASE);
            __atomic_store_n(&unseen, 0, __ATOMIC_RELAXED);
            __atomic_fetch_add(&idle, 1, __ATOMIC_RELAXED);
            return;
        }
        if (++missing < 300) return;                       // he may still be loading
        way = seq.play ? SEQUENCER : NOTHING;
        web_log("anim: Link's bones weren't found: %s", seq.play ? "using the game's own animations" : "no animations");
        if (way == NOTHING) return;
    }
    sequencer(actor, out->clip);
}

// Both are written when the model is worked out, after Link has moved: read before that (player_move), they are a frame old.
// web_anim_root is his place they belong to. Unknown as well when his model isn't worked out at all (hidden).
static bool hands_known(void) { return way == BONES && body && __atomic_load_n(&hands.count, __ATOMIC_ACQUIRE) != hands.since && unseen < 20 && idle < 5; }
uint32_t web_anim_count(void) { return __atomic_load_n(&hands.count, __ATOMIC_ACQUIRE); }
bool web_anim_root(V3 *world) {
    if (!hands_known()) return false;
    *world = hands.root;
    return true;
}
bool web_anim_hand(int hand, V3 *world) {
    if (!hands_known()) return false;
    *world = hands.at[hand == 1];
    return true;
}
bool web_anim_elbow(int hand, V3 *world) {
    if (!hands_known()) return false;
    *world = hands.elbow[hand == 1];
    return true;
}
