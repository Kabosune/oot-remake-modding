// SPDX-License-Identifier: GPL-3.0-only
// Movement Styles: the core. portable-mods' own solvers (portable/, unchanged) decide his speed; this file gives them what their sandbox
// gives them (fixed steps, buttons, a view, the ground, walls, ledges) and moves him through the game's world with rays.
//
// What follows portable-mods' sandbox (commit 2c80611, MIT): the order in tick() is SandboxApp::step_fps_physics, climb_step() is
// ApexTraversal::step and find_ledge() is PhysicsWorld::probe_ledge. What is ours: taking and giving back Link, body(), strafe().
//
// Frame in here: portable-mods' (z up, right-handed), so a V3 is x right, y forward, z up at yaw 0. to_game / from_game are the only bridge.
#include <math.h>
#include <string.h>

#include "move.h"
#include "portable/qm_traversal.h"

#define DEG 57.2957795f
#define TICK MV_TICK

MvTune mv_tune = { .style = QM_PRESET_HALF_LIFE, .size = 1, .top = 30, .glide_help = 0.08f, .auto_hop = 1, .jump = 1, .strafe_help = true, .stick_taps = true,
                   .climb = true, .grapple = true, .fall_damage = true, .details = true };

// The sandbox's body: 1.8 m high, 0.35 m wide, steps of 0.35 m, slopes up to 48 degrees. Lengths shrink with Link (S.k).
static const struct { float height, radius, step, eye, floor, wall, crouched; } B = {
    .height = 1.8f, .radius = 0.35f, .step = 0.35f, .eye = 1.62f, .floor = 0.669f, .wall = 0.65f, .crouched = 1.10f };
// Ours: when he is the game's again.
static const struct { float still_speed, still_time, act_time, dash_time, dash_speed, push_time, push_speed, off_far, off_near, pushed_time, hard, hard_time; } G = {
    .still_speed = 0.4f, .still_time = 0.12f, .act_time = 0.7f, .dash_time = 0.3f, .dash_speed = 2.5f, .push_time = 0.25f, .push_speed = 0.6f, .off_far = 3, .off_near = 0.5f, .pushed_time = 2, .hard = 6, .hard_time = 0.3f };
// Ours: jumping has to be easy. A press is kept this long (portable-mods: 0.10 to 0.12 s), whoever has Link; off an edge he can still jump that long.
static const struct { float keep, coyote; } J = { .keep = 0.25f, .coyote = 0.15f };
static const struct { float grace, reach, forward, up; } MANTLE_JUMP = { 0.28f, 2.6f, 11.5f, 9.2f };   // ApexTraversalConfig

static struct {
    bool holds;
    int style;
    float size, k;              // game metres per unit in here; his body against the sandbox's
    qm_params_t p;
    float jump_speed;           // the style's own
    qm_state_t q;
    gr_params_t gp;
    gr_state_t g;
    qt_params_t tp;
    qt_state_t t;
    V3 wall_n, last_wall_n, last_lip;
    double armed_at;            // superglide: when the jump came; < 0 not yet
    float mantle_jump, regrab;
    V3 was, at;                 // his feet one step ago and now
    float left;                 // time that didn't make a whole step yet
    float yaw, pitch, yaw_was;
    float aim_yaw, aim_pitch;
    bool ground;
    V3 n;                       // the ground's normal
    uint64_t mover; V3 mover_at;    // the actor he stands on, and where on it
    bool wall;                  // a wall stopped him in this step
    float still, push, landed, off;  // seconds; off is frames
    bool pushing; float push_x, push_y;         // he leans on a wall, so he is the game's until the stick does something else
    V3 push_at; bool push_wall;                 // where he was when it began to look like leaning, and whether a wall was in it
    bool stick_low;
    unsigned pressed; int taps; bool flick;
    float glide_from;
    float high;                 // the highest since he last touched something
    bool light, hard;           // see fall()
    float pushed;               // seconds a second push out of his place counts as somebody else's doing
    int hops;
    float top;
    V3 put[4]; int puts;
} S;
// What outlives taking him and giving him back
static struct {
    float jump;                 // seconds a jump press still counts; 0: none is waiting
    const char *why;            // what kept it from being one
    float act, wait;            // seconds he stays the game's: after its action button; after a hard landing, a warp and the like
    float act_held;             // seconds the action button is down
    bool act_over;              // that press of it is over, though it is still down: he jumped, or it is held to dash
    bool theirs;                // the game saw the waiting jump press as well
} P;

static V3 v3(float x, float y, float z) { return (V3){ x, y, z }; }
static V3 add(V3 a, V3 b) { return v3(a.x + b.x, a.y + b.y, a.z + b.z); }
static V3 mad(V3 a, V3 d, float s) { return v3(a.x + d.x * s, a.y + d.y * s, a.z + d.z * s); }
static V3 sub(V3 a, V3 b) { return v3(a.x - b.x, a.y - b.y, a.z - b.z); }
static float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static float len(V3 a) { return sqrtf(dot(a, a)); }
static float clamp(float v, float lo, float hi) { return v > lo ? v < hi ? v : hi : lo; }   // NaN gives lo
static bool good(V3 a) { return isfinite(a.x) && isfinite(a.y) && isfinite(a.z); }
static V3 to_game(V3 a) { return v3(a.x * S.size, a.z * S.size, -a.y * S.size); }
static V3 from_game(V3 a) { return v3(a.x / S.size, -a.z / S.size, a.y / S.size); }
static V3 turned(V3 a) { return v3(a.x, -a.z, a.y); }       // a direction, from the game
static V3 vel(void) { return v3(S.q.vel[0], S.q.vel[1], S.q.vel[2]); }
static void set_vel(V3 v) { S.q.vel[0] = v.x, S.q.vel[1] = v.y, S.q.vel[2] = v.z; }
static float speed(void) { return hypotf(S.q.vel[0], S.q.vel[1]); }
static float shown(float v) { return v * S.size; }
#define SAY(...) do { if (mv_tune.details) mv_log("movement: " __VA_ARGS__); } while (0)

typedef struct { V3 p, n; float d; uint64_t actor; } Hit;
static bool ray(V3 a, V3 b, int kind, Hit *out) {
    MvHit h = { 0 };
    if (!good(a) || !good(b) || !mv_ray(to_game(a), to_game(b), kind, &h) || !good(h.pos) || !good(h.normal))
        return false;
    out->p = from_game(h.pos), out->n = turned(h.normal), out->d = len(sub(out->p, a)), out->actor = h.actor;
    return true;
}
static bool ray_to(V3 a, V3 dir, float far, Hit *out) { return ray(a, mad(a, dir, far), MV_RAY_SOLID, out); }
static V3 above(V3 feet, float h) { return v3(feet.x, feet.y, feet.z + h); }

// ---------------------------------------------------------------- his body in the world

// The ground under his feet between `up` above and `down` below: the middle first, then four places around it, so that he can stand on an edge.
static bool floor_at(V3 p, float up, float down, bool wide, Hit *out) {
    if (ray(above(p, up), above(p, -down), MV_RAY_SOLID, out))
        return true;
    if (!wide)
        return false;
    bool any = false;
    float r = B.radius * 0.6f * S.k;
    for (int i = 0; i < 4; i++) {
        V3 c = v3(p.x + (i == 0 ? r : i == 1 ? -r : 0), p.y + (i == 2 ? r : i == 3 ? -r : 0), p.z);
        Hit h;
        if (ray(above(c, up), above(c, -down), MV_RAY_SOLID, &h) && h.n.z > B.floor && (!any || h.p.z > out->p.z))
            *out = h, any = true;
    }
    return any;
}

// One step of his body: along walls, up steps, down slopes, onto the ground. Takes the speed out that goes into what it hits, as
// PhysicsWorld::step_character does. `jumping`: he leaves the ground in this step. `loose`: only the ground right under him holds him.
static void body(float dt, bool jumping, bool loose) {
    V3 v = vel(), p = S.at, move = v3(v.x * dt, v.y * dt, 0);
    float r = B.radius * S.k, low = S.ground ? B.step * S.k + 0.05f : 0.2f * S.k;
    float heights[3] = { low, 0.55f * B.height * S.k, 0.93f * B.height * S.k };
    S.wall = false;
    for (int pass = 0; pass < 4; pass++) {
        float l = hypotf(move.x, move.y);
        if (l < 1e-6f)
            break;
        if (pass == 3) {                                        // a corner: nothing fits
            move = v3(0, 0, 0);
            break;
        }
        V3 dir = v3(move.x / l, move.y / l, 0), side = v3(-dir.y, dir.x, 0), best_n = v3(0, 0, 0);
        float best = 1e-5f;
        for (int i = 0; i < 5; i++) {
            V3 from = above(mad(p, side, i == 3 ? 0.75f * r : i == 4 ? -0.75f * r : 0), heights[i > 2 ? 1 : i]);
            Hit h;
            if (!ray_to(from, dir, l + r, &h) || h.n.z > B.wall || h.n.z < -B.wall)
                continue;
            float nl = hypotf(h.n.x, h.n.y);
            V3 n = v3(h.n.x / nl, h.n.y / nl, 0);
            if (dot(n, dir) > -0.01f)
                continue;
            float d = (p.x - h.p.x) * n.x + (p.y - h.p.y) * n.y, need = r - (d + dot(move, n));
            if (need > best)
                best = need, best_n = n;
        }
        if (best <= 1e-5f)
            break;
        move = mad(move, best_n, clamp(best, 0, l + 0.05f));    // no more than out of the wall and a little back
        float into = v.x * best_n.x + v.y * best_n.y;
        if (into < 0)
            v = mad(v, best_n, -into);
        S.wall = true;
    }
    p = add(p, move);

    float dz = v.z * dt;
    Hit h;
    if (dz > 0 && ray(above(p, 0.6f * B.height * S.k), above(p, B.height * S.k + dz), MV_RAY_SOLID, &h) && h.n.z < -0.3f) {
        dz = clamp(h.p.z - B.height * S.k - p.z, 0, dz);
        v.z = 0;
    }
    // rising, but the hill rises faster: he is on it, not in it
    if (v.z > 0.25f && !S.wall && hypotf(move.x, move.y) > 1e-4f && ray(above(p, 0.6f * B.height * S.k), p, MV_RAY_SOLID, &h) && h.n.z > B.floor && h.p.z > p.z + dz) {
        float climb = -(h.n.x * v.x + h.n.y * v.y) / h.n.z;
        p.z = h.p.z, dz = 0;
        if (climb > v.z)
            v.z = 0;
    }
    bool was = S.ground;
    uint64_t mover = 0;
    S.ground = false, S.n = v3(0, 0, 1);
    if (jumping && dz < 0 && floor_at(p, 0.3f * S.k, -dz, false, &h)) {    // pulled down or along the ground: it still stops him
        p.z = h.p.z, dz = 0, v.z = 0;
    } else if (!jumping && v.z <= 0.25f) {
        float moved = hypotf(move.x, move.y), up = (was ? B.step + 0.05f : 0.3f) * S.k;
        float down = 0.02f - fminf(dz, 0) + (!was ? 0 : loose ? fminf(B.step * S.k, 1.2f * moved + 0.03f) : B.step * S.k);
        if (floor_at(p, up, down, true, &h)) {
            if (h.n.z > B.floor) {
                p.z = h.p.z, dz = 0, v.z = 0;
                S.ground = true, S.n = h.n, mover = h.actor;
            } else if (h.p.z > p.z + dz) {                      // too steep to stand on: he slips along it
                p.z = h.p.z, dz = 0;
                float into = dot(v, h.n);
                if (into < 0)
                    v = mad(v, h.n, -into);
            }
        }
    }
    p.z += dz;
    if (S.ground && !was)
        S.landed = 0;
    S.mover = mover;
    S.at = p;
    set_vel(v);
    S.q.pos[0] = p.x, S.q.pos[1] = p.y, S.q.pos[2] = p.z;
    S.q.horiz_speed = speed();
}

// ---------------------------------------------------------------- the solvers' questions

static int wall_probe(const float pos[3], const float dir[3], float far, qm_wall_probe_result_t *out, void *user) {
    (void)user;
    Hit h;
    V3 d = v3(dir[0], dir[1], dir[2]);
    float reach = (far - B.radius) + B.radius * S.k;            // measured from his middle, and Link may be thinner
    if (!ray_to(above(v3(pos[0], pos[1], pos[2]), 0.5f * B.height * S.k), d, reach, &h))
        return 0;
    out->hit = 1, out->normal[0] = h.n.x, out->normal[1] = h.n.y, out->normal[2] = h.n.z, out->distance_m = h.d;
    return 1;
}

static int hook_ray(const float o[3], const float d[3], float far, gr_raycast_hit_t *out, void *wide) {
    V3 from = v3(o[0], o[1], o[2]), dir = v3(d[0], d[1], d[2]);
    Hit h, c;
    bool got = ray(from, mad(from, dir, far), MV_RAY_TARGET, &h);
    if (!got && wide) {                                         // thin poles: four more around it, as in the sandbox
        V3 side = fabsf(dir.z) < 0.95f ? v3(dir.y, -dir.x, 0) : v3(1, 0, 0);
        side = mad(v3(0, 0, 0), side, 1 / fmaxf(len(side), 1e-5f));
        V3 up = v3(side.y * dir.z - side.z * dir.y, side.z * dir.x - side.x * dir.z, side.x * dir.y - side.y * dir.x);
        for (int i = 0; i < 4; i++) {
            V3 a = mad(from, i < 2 ? side : up, i & 1 ? -0.14f : 0.14f);
            if (ray(a, mad(a, dir, far), MV_RAY_TARGET, &c) && (!got || c.d < h.d))
                h = c, got = true;
        }
    }
    out->hit = got;
    if (!got)
        return 0;
    out->point[0] = h.p.x, out->point[1] = h.p.y, out->point[2] = h.p.z;
    out->normal[0] = h.n.x, out->normal[1] = h.n.y, out->normal[2] = h.n.z;
    out->distance_m = h.d;
    return 1;
}

// ---------------------------------------------------------------- climbing: PhysicsWorld::probe_ledge and ApexTraversal

static bool clear_top(V3 top, V3 lip) {
    V3 pull = v3(top.x - lip.x, top.y - lip.y, 0);
    float l = len(pull);
    Hit h;
    if (l <= 0.1f || !ray(above(top, 0.25f), above(top, -0.20f), MV_RAY_SOLID, &h) || h.n.z <= 0.70f || fabsf(h.p.z - top.z) > 0.12f)
        return false;
    pull = mad(v3(0, 0, 0), pull, 1 / l);
    if (ray_to(above(lip, 0.35f * S.k), pull, l, &h) || ray_to(above(lip, 0.90f * S.k), pull, l, &h))
        return false;
    float r = B.radius * 0.8f * S.k, high = B.height * S.k;     // the sandbox lets him crouch up there; Link can't
    for (int i = 0; i < 5; i++) {
        V3 c = v3(top.x + (i == 1 ? r : i == 2 ? -r : 0), top.y + (i == 3 ? r : i == 4 ? -r : 0), top.z);
        if (ray(above(c, 0.08f), above(c, high), MV_RAY_SOLID, &h))
            return false;
    }
    r = (B.radius - 0.03f) * S.k;
    for (int i = 0; i < 16; i++) {
        float a = (float)(i & 7) * 0.785398163f;
        if (ray_to(above(top, (i < 8 ? 0.38f : 0.90f) * S.k), v3(cosf(a), sinf(a), 0), r, &h))
            return false;
    }
    return true;
}

static bool find_ledge(V3 dir, qt_path_t *path, V3 *normal) {
    V3 p = S.at, n = v3(0, 0, 0);
    Hit wall = { 0 }, h;
    bool any = false;
    float r = B.radius * S.k, rise_max = S.tp.max_rise;
    for (int i = 0; i < 2; i++) {
        if (!ray_to(above(p, (i ? 1.15f : 0.55f) * S.k), dir, r + 0.50f * S.k, &h) || fabsf(h.n.z) >= 0.35f)
            continue;
        float nl = hypotf(h.n.x, h.n.y);
        V3 flat = v3(h.n.x / nl, h.n.y / nl, 0);
        if (dot(flat, dir) > -0.25f || (any && h.d >= wall.d))
            continue;
        wall = h, n = flat, any = true;
    }
    if (!any || wall.actor)                                     // ours: he doesn't climb what can move (people, blocks, enemies)
        return false;
    float away = (p.x - wall.p.x) * n.x + (p.y - wall.p.y) * n.y;
    if (away < 0.05f * S.k || away > r + 0.55f * S.k)
        return false;
    V3 plane = v3(p.x - n.x * away, p.y - n.y * away, p.z);
    float from = p.z + rise_max + 0.35f, least = p.z + 0.30f * S.k;
    if (ray(above(p, 0.55f * S.k), above(p, rise_max + 0.35f), MV_RAY_SOLID, &h))
        from = fminf(from, h.p.z - 0.05f);
    V3 in = mad(plane, n, -0.42f * S.k);
    float top_z = 0;
    bool found = false;
    for (int i = 0; i < 3 && !found && from > least + 0.05f; i++) {
        if (!ray(v3(in.x, in.y, from), v3(in.x, in.y, least), MV_RAY_SOLID, &h))
            break;
        float rise = h.p.z - p.z;
        if (h.n.z > 0.70f && rise > 0.35f * S.k && rise <= rise_max)
            found = true, top_z = h.p.z;
        from = h.p.z - 0.06f;
    }
    if (!found)
        return false;
    V3 lip = mad(plane, n, fmaxf(away, r + 0.03f));
    lip.z = top_z;
    float start = p.z + 0.55f * S.k, end = top_z + (B.crouched - 0.05f) * S.k;
    for (int i = 0; i < 3 && end > start + 0.05f; i++) {
        float s = (i == 1 ? 0.26f : i == 2 ? -0.26f : 0) * S.k;
        V3 a = v3(lip.x - n.y * s, lip.y + n.x * s, start);
        if (ray(a, v3(a.x, a.y, end), MV_RAY_SOLID, &h))
            return false;
    }
    for (int i = 0; i < 2; i++) {
        V3 top = mad(plane, n, i ? -0.42f * S.k : -0.55f * S.k);
        top.z = top_z;
        if (!clear_top(top, lip))
            continue;
        *path = (qt_path_t){ { p.x, p.y, p.z }, { lip.x, lip.y, lip.z }, { top.x, top.y, top.z } };
        *normal = n;
        return true;
    }
    return false;
}

// Hopping he touches the ground for one step, which the game never sees: it would count a whole hillside as one fall. So a landing is passed on,
// and the game's count starts again. After a real drop the landing itself is the game's, with everything it does to him then.
static void fall(void) {
    if (S.ground && (S.high - S.at.z) * S.size > G.hard && mv_tune.fall_damage)
        S.hard = true;
    if (S.ground || S.t.active || gr_is_attached(&S.g))
        S.light = !S.hard, S.high = S.at.z;
    else
        S.high = fmaxf(S.high, S.at.z);
}

typedef struct { float f, r, yaw; bool jump, crouch, special, jump_hit, crouch_hit, special_hit, tap, flick; } Tick;

static void after_climb(float dt, V3 v, bool lurch) {
    set_vel(v);
    S.q.sliding = 0;
    S.q.coyote_timer = S.q.jump_buffer_timer = 0;
    S.q.tap_strafe_timer = lurch && S.p.tap_strafe_enabled ? fmaxf(0, S.p.tap_strafe_window_sec - dt) : 0;
    S.armed_at = -1;
}

enum { CLIMB_NO, CLIMB_ON, CLIMB_DONE, CLIMB_LAUNCH };
static int climb_step(const Tick *in, float dt) {
    S.regrab = fmaxf(0, S.regrab - dt);
    float f[2], r[2];
    qm_yaw_basis(in->yaw, f, r);
    V3 wish = v3(f[0] * in->f + r[0] * in->r, f[1] * in->f + r[1] * in->r, 0);
    float wl = len(wish);
    bool fresh = false;
    if (!S.t.active) {
        if (S.mantle_jump > 0) {
            if (in->jump_hit && len(sub(S.at, S.last_lip)) <= MANTLE_JUMP.reach) {
                V3 d = wl > 0.15f ? mad(v3(0, 0, 0), wish, 1 / wl) : S.last_wall_n;
                S.mantle_jump = 0, P.jump = 0;
                after_climb(dt, v3(d.x * MANTLE_JUMP.forward, d.y * MANTLE_JUMP.forward, MANTLE_JUMP.up), true);
                SAY("mantle jump, %.1f m/s", (double)shown(speed()));
                return CLIMB_LAUNCH;
            }
            S.mantle_jump = fmaxf(0, S.mantle_jump - dt);
        }
        if (!S.p.wall_bounce_enabled || S.regrab > 0 || in->f < -0.25f)
            return CLIMB_NO;
        // The sandbox also climbs when he only walks at a wall. Link walks at blocks, ladders and doors for the game, so on the ground it takes a jump.
        bool hint = S.g.post_detach_mantle_timer > 0;
        if (!hint && (S.ground ? !in->jump_hit || in->crouch || S.q.sliding : !(in->f > 0.25f || in->jump)))
            return CLIMB_NO;
        V3 dir = wl > 0.1f ? mad(v3(0, 0, 0), wish, 1 / wl) : v3(f[0], f[1], 0);
        qt_path_t path;
        if (!find_ledge(dir, &path, &S.wall_n) || !qt_begin(&S.t, &S.tp, path))
            return CLIMB_NO;
        // ours: an edge this jump clears anyway is jumped over, not climbed
        float up = S.ground && in->jump_hit ? S.p.jump_speed : S.q.vel[2], rise = path.lip[2] - path.start[2];
        if (!hint && up > 0 && up * up / (2 * S.p.gravity) > rise + 0.1f) {
            S.t.active = 0;
            return CLIMB_NO;
        }
        S.last_wall_n = S.wall_n, S.mantle_jump = 0, S.armed_at = -1, fresh = true;
        SAY("climbs %.1f m", (double)shown(path.lip[2] - path.start[2]));
    }
    double end = S.t.lift_sec + (double)S.tp.pull_sec, left = end - S.t.elapsed;
    bool pull = S.t.elapsed + 1e-7 >= S.t.lift_sec, eligible = pull && left <= (double)S.tp.window_sec + 1e-7;
    bool jump = in->jump_hit && !fresh, crouch = in->crouch_hit && !fresh, armed = S.armed_at >= 0;
    bool back = !fresh && in->f < -0.5f, drop = crouch && !jump && !armed && !S.t.armed && (!pull || in->f <= 0.2f);
    qt_input_t q = { .dt = dt, .wish_x = wish.x, .wish_y = wish.y, .sprint = 1, .jump_pressed = jump, .crouch_pressed = crouch,
                     .boost_pressed = in->special_hit && !fresh };
    if (back || drop) {
        q.cancel = 1;
        qt_step(&S.t, &S.tp, q);
        S.regrab = 0.22f, S.mantle_jump = MANTLE_JUMP.grace, S.last_lip = v3(S.t.path.lip[0], S.t.path.lip[1], S.t.path.lip[2]);
        after_climb(dt, v3(0, 0, 0), false);
        return CLIMB_LAUNCH;
    }
    if (armed && !S.t.armed && crouch && S.t.elapsed - S.armed_at <= (double)mv_tune.glide_help + 1e-6)
        S.t.armed = 1;                                          // the sandbox's "practice assist": as if the crouch had come in the very next step
    if (eligible && jump && !crouch)
        S.armed_at = S.t.elapsed;
    V3 before = v3(S.t.pos[0], S.t.pos[1], S.t.pos[2]);
    qt_event_t ev = qt_step(&S.t, &S.tp, q);
    V3 to = v3(S.t.pos[0], S.t.pos[1], S.t.pos[2]), v = v3(S.t.vel[0], S.t.vel[1], S.t.vel[2]);
    if (ev == QT_SUPERGLIDE || ev == QT_BOOST) {
        after_climb(dt, v, true);
        SAY("%s, %.1f m/s", ev == QT_BOOST ? "ledge boost" : "superglide", (double)shown(speed()));
        return CLIMB_LAUNCH;
    }
    Hit h;
    float mid = 0.6f * B.height * S.k;
    if (ray(above(before, mid), above(to, mid + (to.z > before.z ? 0.4f * B.height * S.k : 0)), MV_RAY_SOLID, &h)) {
        S.t.active = S.t.armed = 0, S.regrab = 0.25f;
        after_climb(dt, v3(0, 0, 0), false);
        SAY("climbing: something is in the way");
        return CLIMB_LAUNCH;
    }
    S.at = to;
    S.q.pos[0] = to.x, S.q.pos[1] = to.y, S.q.pos[2] = to.z;
    if (ev == QT_FINISH) {
        after_climb(dt, v, false);
        S.ground = true, S.landed = 0;
        return CLIMB_DONE;
    }
    set_vel(v);
    S.ground = false, S.mover = 0;
    S.q.sliding = 0, S.q.coyote_timer = S.q.jump_buffer_timer = 0;
    S.q.tap_strafe_timer = fmaxf(0, S.q.tap_strafe_timer - dt), S.q.slide_cooldown = fmaxf(0, S.q.slide_cooldown - dt);
    S.q.wall_bounce_timer = fmaxf(0, S.q.wall_bounce_timer - dt);
    return CLIMB_ON;
}

// ---------------------------------------------------------------- strafing with a stick

// Air strafing is steering across the way he flies while the view turns with him. A stick and a camera behind Link can't do that well: the
// thumb would have to hold an angle that changes every step. So the stick says where he should end up going, and this plays the keys and the
// view a good player would: sideways at the angle that adds the most speed, on the side the stick is on. The solver doesn't know the
// difference, and it adds no speed by itself: once he flies where the stick points, that's it, and he has to swing the other way for more.
static void strafe(const Tick *in, qm_input_t *q, float dt) {
    float f[2], r[2], s = speed(), mag = fminf(1, hypotf(in->f, in->r));
    if (s < 3 || mag < 0.3f)
        return;
    qm_yaw_basis(in->yaw, f, r);
    float tx = f[0] * in->f + r[0] * in->r, ty = f[1] * in->f + r[1] * in->r, vx = S.q.vel[0] / s, vy = S.q.vel[1] / s;
    float angle = atan2f(vx * ty - vy * tx, vx * tx + vy * ty), off = fabsf(angle);     // + = to his left
    if (S.p.air_control > 0 && off < 20 / DEG) {                // CPMA: forward and looking there turns him without a loss
        q->cam_yaw_rad = atan2f(-tx, ty), q->wish_forward = mag, q->wish_right = 0;
        return;
    }
    if (off < 12 / DEG || off > 135 / DEG)                      // straight on, or braking: as the stick says
        return;
    bool cpm = S.p.cpm_strafe_accel > 0 && off > 75 / DEG;      // its sideways strafe turns fast, both keys together gain more
    float cap = fminf(S.p.max_speed, cpm ? S.p.cpm_strafe_wish_cap : S.p.air_wish_cap);
    float a = (cpm ? S.p.cpm_strafe_accel : S.p.air_accel) * dt * S.p.max_speed;
    float c = clamp((cap - a) / s, 0, 1), phi = acosf(c), most = 300 / DEG * dt * s, m = mag;
    if (c <= 0 && fminf(cap, a) > most)                         // a turn no faster than 300 degrees a second
        m = clamp(most / S.p.max_speed, 0.002f, mag);
    phi = fminf(phi + (c > 0 ? 10 / DEG : 0), 1.5707963f), c = cosf(phi);   // a good player, not a perfect one
    float left = angle > 0 ? 1.0f : -1.0f, sn = sinf(phi) * left, wx = vx * c - vy * sn, wy = vx * sn + vy * c;
    q->wish_forward = 0, q->wish_right = -left * m;
    q->cam_yaw_rad = atan2f(-left * wy, -left * wx);            // the view whose left or right that is
    if (S.p.cpm_strafe_accel > 0 && !cpm)                       // the same way, but with forward held too: the view is 45 degrees further
        q->wish_forward = 0.70710678f * m, q->wish_right *= 0.70710678f, q->cam_yaw_rad += left * 0.78539816f;
}

// ---------------------------------------------------------------- one step of 1/120 s

static void say_jump(void) {
    S.hops = S.hops && S.landed <= 0.2f ? S.hops + 1 : 1;
    const char *how = S.q.slide_jumped ? "slide jump" : S.q.dash_jumped ? "dash jump" : S.hops > 1 ? "hop" : "jump";
    SAY("%s, %d in a row, %.1f m/s", how, S.hops, (double)shown(speed()));
}

static void tick(const Tick *in, float dt) {
    S.landed += dt;
    qm_input_t q = { .dt_sec = dt, .wish_forward = in->f, .wish_right = in->r, .cam_yaw_rad = in->yaw, .jump_held = in->jump, .jump_pressed = in->jump_hit,
                     .crouch_held = in->crouch, .crouch_pressed = in->crouch_hit, .dash_pressed = in->special_hit, .on_ground = S.ground,
                     .slope_normal = { S.n.x, S.n.y, S.n.z }, .wall_probe = wall_probe, .move_press = -1 };
    // A: the grapple
    if (S.style == QM_PRESET_APEX_LEGENDS && mv_tune.grapple) {
        bool idle = !gr_is_attached(&S.g);
        gr_input_t g = { .dt_sec = dt, .pos = { S.at.x, S.at.y, S.at.z }, .vel = { S.q.vel[0], S.q.vel[1], S.q.vel[2] }, .wish_forward = in->f,
                         .wish_right = in->r, .cam_yaw_rad = idle ? S.aim_yaw : in->yaw, .cam_pitch_rad = idle ? S.aim_pitch : S.pitch,
                         .eye_height_m = B.eye * S.k, .qm_gravity = S.p.gravity, .qm_jump_speed = S.p.jump_speed, .on_ground = S.ground,
                         .grapple_pressed = in->special_hit && !S.t.active, .grapple_held = in->special, .jump_pressed = in->jump_hit,
                         .crouch_pressed = in->crouch_hit, .crouch_held = in->crouch, .raycast = hook_ray, .raycast_ctx = in->special_hit ? &S : 0 };
        gr_step(&S.gp, &g, &S.g, &S.g);
        if (S.g.request_lurch_window && S.p.tap_strafe_enabled)
            S.q.tap_strafe_timer = S.p.tap_strafe_window_sec;
        if (S.g.just_attached)
            SAY("the grapple holds, %.1f m", (double)shown(S.g.attach_dist_m));
        if (S.g.grapple_jumped)
            SAY("grapple jump (%s)", gr_jump_grade_name(S.g.last_jump_grade));
        if (S.g.just_detached) {
            SAY("the grapple let go (%s), %.1f m/s", gr_detach_reason_name(S.g.last_detach_reason), (double)shown(qm_horiz_speed(S.g.vel)));
            if (S.g.vel_modified) {
                set_vel(v3(S.g.vel[0], S.g.vel[1], S.g.vel[2]));
                S.q.sliding = 0, S.q.coyote_timer = S.q.jump_buffer_timer = 0;
            }
        }
        if (gr_is_attached(&S.g)) {
            memset(&S.t, 0, sizeof S.t);
            set_vel(v3(S.g.vel[0], S.g.vel[1], S.g.vel[2]));
            S.q.sliding = 0, S.q.coyote_timer = S.q.jump_buffer_timer = 0;
            S.q.slide_cooldown = fmaxf(0, S.q.slide_cooldown - dt), S.q.wall_bounce_timer = fmaxf(0, S.q.wall_bounce_timer - dt);
            S.q.tap_strafe_timer = fmaxf(0, S.q.tap_strafe_timer - dt);
            body(dt, true, true);
            return;
        }
    }
    // B: climbing
    if (S.style == QM_PRESET_APEX_LEGENDS && (mv_tune.climb || S.t.active)) {
        int c = climb_step(in, dt);
        if (c == CLIMB_ON || c == CLIMB_DONE)
            return;
        if (c == CLIMB_LAUNCH) {
            q.on_ground = q.jump_pressed = q.crouch_pressed = q.dash_pressed = 0;
            q.jump_held = 0;
            qm_step(&S.p, &q, &S.q, &S.q);
            body(dt, true, true);
            return;
        }
    }
    // C: on foot
    if (in->tap)
        q.wish_forward = 1, q.move_press = 1;
    else if (in->flick)
        q.move_press = 1;
    else if (!S.ground && mv_tune.strafe_help && !(S.pushing))
        strafe(in, &q, dt);
    float before = speed(), way = atan2f(S.q.vel[1], S.q.vel[0]);
    float uphill = S.ground ? -(S.n.x * S.q.vel[0] + S.n.y * S.q.vel[1]) / fmaxf(S.n.z, B.floor) : 0;
    qm_step(&S.p, &q, &S.q, &S.q);
    float now = speed(), top = mv_tune.top / S.size;
    if (now > top && now > before)                              // ours: a limit the player sets
        S.q.vel[0] *= fmaxf(top, before) / now, S.q.vel[1] *= fmaxf(top, before) / now;
    if (S.q.jumped) {
        // ours: running uphill he is on his way up already. The solver's speed along the ground is flat, so without this the hill
        // eats the jump: at 20 degrees two thirds of it, at 30 he ends up in the ground.
        S.q.vel[2] += fmaxf(uphill, 0);
        say_jump();
    }
    if (S.q.slide_started)
        SAY("slide, %.1f to %.1f m/s", (double)shown(before), (double)shown(speed()));
    if (S.q.dashed)
        SAY("dash, %.1f m/s, %.1f left", (double)shown(speed()), (double)S.q.stamina);
    if (S.q.wall_bounced)
        SAY("wall bounce, %.1f m/s", (double)shown(speed()));
    if (S.q.tap_strafed) {
        float turn = (atan2f(S.q.vel[1], S.q.vel[0]) - way) * DEG;
        SAY("tap strafe, turned %.0f degrees, %.1f m/s", (double)(turn > 180 ? turn - 360 : turn < -180 ? turn + 360 : turn), (double)shown(speed()));
    }
    body(dt, S.q.jumped || S.q.wall_bounced, S.q.sliding && speed() > 6);
}

// ---------------------------------------------------------------- Link

const qm_params_t *mv_params(void) { return &S.p; }

static void set_style(void) {
    S.style = mv_tune.style >= 0 && mv_tune.style < QM_PRESET_COUNT ? mv_tune.style : QM_PRESET_HALF_LIFE;
    qm_preset_defaults((qm_preset_id_t)S.style, &S.p);
    S.jump_speed = S.p.jump_speed;
    gr_params_defaults(GR_PRESET_APEX_PLAYGROUND, &S.gp);       // the sandbox's own choice
    S.tp = qt_defaults();
}

static void set_body(float body_h) {
    S.size = clamp(mv_tune.size, 0.25f, 4);
    S.k = clamp(body_h, 0.7f, 3) / S.size / B.height;
    if (mv_tune.auto_hop >= 0)
        S.p.auto_bhop = mv_tune.auto_hop;
    S.p.jump_speed = S.jump_speed * sqrtf(clamp(mv_tune.jump, 0.25f, 4));
    S.p.jump_buffer_sec = fmaxf(S.p.jump_buffer_sec, J.keep), S.p.coyote_time_sec = fmaxf(S.p.coyote_time_sec, J.coyote);
    S.tp.max_rise = qt_defaults().max_rise * S.k;               // three metres for a man of 1.8 m, less for a child
    S.gp.chest_height_m = 1.0f * S.k, S.gp.eye_height_m = 1.6f * S.k;
}

static void afresh(void) {
    memset(&S, 0, sizeof S);
    S.armed_at = -1, S.size = 1, S.k = 1;
    set_style();
    qm_state_init(&S.q, &S.p);
    gr_state_init(&S.g, &S.gp);
}

void mv_reset(void) {
    memset(&P, 0, sizeof P);
    afresh();
}

static void take(const MvIn *in) {
    afresh();
    set_body(in->body_h);
    S.holds = true, S.stick_low = true;
    S.at = S.was = from_game(in->pos);
    V3 v = good(in->vel) ? from_game(in->vel) : v3(0, 0, 0);
    float s = hypotf(v.x, v.y);
    if (s > 25)                                                 // no game walk: numbers from something else
        v = v3(0, 0, 0);
    Hit h;
    S.n = v3(0, 0, 1);
    if (v.z < 1 && floor_at(S.at, 0.4f * S.k, 0.2f * S.k, true, &h) && h.n.z > B.floor)
        S.ground = true, S.n = h.n, S.at.z = S.was.z = h.p.z, S.mover = h.actor, v.z = 0;
    else if (v.z < 1 && v.z > -3 && floor_at(S.at, 0.4f * S.k, 0.5f * S.k, true, &h) && h.n.z > B.floor)
        S.q.coyote_timer = S.p.coyote_time_sec;                 // the game holds him a little over a step or a slope: he can jump from there
    S.landed = 1, S.high = S.at.z;
    set_vel(v);
    S.q.pos[0] = S.at.x, S.q.pos[1] = S.at.y, S.q.pos[2] = S.at.z;
    SAY("takes Link %s, %.1f m/s", S.ground ? "on the ground" : "in the air", (double)shown(s));
}

static void give_back(const char *why, MvOut *out) {
    if (!S.holds)
        return;
    out->let_go = true, out->vel = to_game(vel()), out->face = v3(0, 0, 0);
    SAY("Link is the game's: %s, %.1f m/s, top %.1f", why, (double)shown(speed()), (double)shown(S.top));
    S.holds = false;
    memset(&S.t, 0, sizeof S.t);
    gr_state_init(&S.g, &S.gp);
}

static void look(const MvIn *in, bool first) {                  // the view, and what the grapple aims at from his eyes
    V3 f = turned(in->cam_f);
    if (!good(f) || len(f) < 0.5f)
        f = v3(0, 1, 0);
    if (hypotf(f.x, f.y) > 0.02f)                               // straight up or down: it stays as it was
        S.yaw = atan2f(-f.x, f.y);
    S.pitch = atan2f(f.z, hypotf(f.x, f.y));
    if (first)
        S.yaw_was = S.yaw;
    S.aim_yaw = S.yaw, S.aim_pitch = S.pitch;
    if (S.style != QM_PRESET_APEX_LEGENDS || !mv_tune.grapple || gr_is_attached(&S.g))
        return;
    V3 cam = from_game(in->cam_pos), eye = above(S.at, B.eye * S.k);
    float skip = fmaxf(dot(sub(eye, cam), f), 0), far = S.gp.max_length_m;
    V3 from = mad(cam, f, skip), to = mad(from, f, far);
    Hit h;
    if (ray(from, to, MV_RAY_TARGET, &h))
        to = h.p;
    V3 d = sub(to, eye);
    if (len(d) > 1)
        S.aim_yaw = atan2f(-d.x, d.y), S.aim_pitch = atan2f(d.z, hypotf(d.x, d.y));
}

static bool moved_by_game(const MvIn *in, MvOut *out) {
    S.pushed = fmaxf(0, S.pushed - in->dt);
    if (!S.puts)
        return false;
    float off = 1e9f;
    for (int i = 0; i < 4 && i < S.puts; i++)
        off = fminf(off, len(sub(in->pos, S.put[i])));
    if (off > G.off_far) {
        set_vel(v3(0, 0, 0));
        P.wait = 0.3f;
        give_back("the game moved him", out);
        out->let_go = false;                                    // and his speed is the game's too
        return true;
    }
    S.off = off > G.off_near ? S.off + 1 : 0;
    if (S.off >= 3) {                                           // out of a wall, by something that pushes: that is where he is
        S.off = 0, S.puts = 0;
        S.at = S.was = from_game(in->pos);
        if (S.pushed > 0) {                                     // and again: another mod moves him, or the game insists
            P.wait = 1;
            give_back("something else moves him", out);
            return true;
        }
        S.pushed = G.pushed_time;
        SAY("the game put him %.1f m away", (double)off);
    }
    return false;
}

// One line for each jump press that came to nothing, and why: what the player felt and nobody could see in the log
static void ignored(void) {
    if (P.jump > 0)
        SAY("%s: %s", P.theirs ? "jump left to the game" : "jump ignored", P.why ? P.why : "?");
    P.jump = 0;
}

static void jump_done(void) {
    if (S.q.jumped || S.q.wall_bounced || S.t.active || S.g.grapple_jumped)
        P.jump = 0;
}

void mv_step(const MvIn *in, MvOut *out) {
    memset(out, 0, sizeof *out);
    out->stamina = -1;
    out->mode = in->on ? MV_READY : MV_OFF;
    float dt = clamp(in->dt, 0, 0.5f), stick = hypotf(in->stick_x, in->stick_y);
    bool hit = in->pressed & MV_TOUCH_JUMP;
    if (P.jump > 0 && (hit || (P.jump -= dt) <= 0))             // its time is over, or the next press is here
        P.jump = 1, ignored();
    if (!in->on)
        P.jump = 0;
    else if (hit)
        P.jump = J.keep, P.why = 0, P.theirs = in->jump_theirs;
    bool asked = P.jump > 0 || (in->jump && mv_tune.auto_hop == 1) || (in->pressed & MV_TOUCH_SPECIAL && (S.p.dash_enabled || (S.style == QM_PRESET_APEX_LEGENDS && mv_tune.grapple)));
    if (S.style != mv_tune.style || !S.size) {
        give_back("another style", out);
        bool let = out->let_go;
        afresh();
        if (let)
            return;
    }
    if (hit)                                                    // a jump ends the wait after the action button
        P.act = 0, P.act_over = in->act;
    P.act_held = in->act ? P.act_held + dt : 0;
    P.act_over &= in->act;
    // The game dashes while its action button is held. That is no reason to be without the style's movement.
    // Slower than a run it may be something he pulls or lifts, and stays the game's.
    if (in->act && !S.holds && P.act_held > G.dash_time && hypotf(in->vel.x, in->vel.z) > G.dash_speed)
        P.act_over = true, P.act = 0;
    P.act = in->act && !P.act_over ? G.act_time : fmaxf(0, P.act - dt);
    P.wait = fmaxf(0, P.wait - dt);
    if (S.pushing && (stick < 0.3f || in->stick_x * S.push_x + in->stick_y * S.push_y < 0.7f * stick || in->pressed & MV_TOUCH_JUMP))
        S.pushing = false;                                      // he looks for another way than into the wall
    const char *why = !in->on ? "off" : in->busy ? in->busy : 0;
    bool ground = !S.holds || (S.ground && !S.q.jumped);
    if (!why && ground)                                         // what he does standing is the game's: talking, doors, lifting, rolling, targeting
        why = in->target ? "targeting" : P.act > 0 ? "the action button" : P.wait > 0 ? "a moment after the game moved him" : S.pushing ? "at a wall" : 0;
    if (why) {
        give_back(why, out);
        P.why = why;
        return;
    }
    if (!S.holds) {
        if (!asked && stick < 0.15f)
            return;
        take(in);
        look(in, true);
        if (P.jump > 0 && P.theirs && !S.ground && S.q.vel[2] > 0.5f) {
            P.jump = 0, S.hops = 1;                             // the game has begun that very jump: he flies on with it, no second one
            SAY("goes on with the game's jump, up %.1f m/s", (double)shown(S.q.vel[2]));
        }
        if (P.jump > 0)                                         // pressed while he was the game's
            S.pressed |= MV_TOUCH_JUMP;
    } else {
        if (moved_by_game(in, out))
            return;
        look(in, false);
    }
    if (S.mover) {                                              // what he stands on moved
        V3 now;
        if (mv_actor_to_world(S.mover, S.mover_at, &now)) {
            V3 by = sub(from_game(now), S.at);
            if (S.puts && len(by) < 2)
                S.at = add(S.at, by), S.was = add(S.was, by), S.push_at = add(S.push_at, by);
        } else {
            S.mover = 0;
        }
    }
    set_body(in->body_h);

    // a flick: from the middle to the edge
    if (stick < 0.4f)
        S.stick_low = true;
    if (S.stick_low && stick > 0.7f) {
        S.stick_low = false;
        S.flick = in->keys || mv_tune.stick_taps;
    }
    S.light = false;
    S.pressed |= in->pressed, S.taps += in->taps;
    S.taps = S.taps < 8 ? S.taps : 8;

    float turn = S.yaw - S.yaw_was;
    turn = turn > 3.14159265f ? turn - 6.28318531f : turn < -3.14159265f ? turn + 6.28318531f : turn;
    S.left += dt;
    int n = (int)(S.left / TICK + 1e-3f);
    if (n > MV_MAX_TICKS)
        n = MV_MAX_TICKS, S.left = (float)n * TICK;             // the rest is lost: a slow frame must not make the next one slower
    for (int i = 0; i < n; i++) {
        // jump and crouch in one frame: the jump first and the crouch a step later, as the sandbox's InputEdgeLatch hands them on
        bool wait = S.pressed & MV_TOUCH_JUMP && S.pressed & MV_TOUCH_CROUCH && S.t.active;
        unsigned hit = wait ? S.pressed & ~(unsigned)MV_TOUCH_CROUCH : S.pressed;
        Tick t = { .f = in->stick_y, .r = in->stick_x, .yaw = S.yaw_was + turn * (float)(i + 1) / (float)n, .jump = in->jump, .crouch = in->crouch,
                   .special = in->special, .jump_hit = hit & MV_TOUCH_JUMP, .crouch_hit = hit & MV_TOUCH_CROUCH, .special_hit = hit & MV_TOUCH_SPECIAL,
                   .tap = S.taps > 0, .flick = S.flick };
        S.pressed &= ~hit, S.taps -= t.tap, S.flick = false;
        S.was = S.at;
        V3 falling = vel();
        tick(&t, TICK);
        jump_done();
        fall();
        if (S.hard) {
            P.wait = G.hard_time;
            set_vel(falling);                                   // he still falls: the game puts him down
            give_back("a hard landing", out);
            return;
        }
        S.left -= TICK;
        if (!good(S.at) || !good(vel())) {
            mv_log("movement: no usable numbers");
            S.at = S.was = from_game(in->pos);
            set_vel(v3(0, 0, 0));
            give_back("no usable numbers", out);
            return;
        }
        float s = speed();
        S.top = fmaxf(S.top, s);
        S.still = S.ground && s < G.still_speed && stick < 0.15f && !in->jump && S.g.phase == GR_IDLE ? S.still + TICK : 0;
        // leaning on something: by the way he really makes, as the solver keeps some speed while he is wedged in
        if (!S.ground || stick < 0.5f || S.push <= 0 || len(sub(S.at, S.push_at)) > G.push_speed * G.push_time)
            S.push_at = S.at, S.push_wall = false, S.push = 0;
        S.push += TICK, S.push_wall |= S.wall;
    }
    if (P.jump > 0)
        P.why = gr_is_attached(&S.g) ? "on the grapple" : S.ground ? "on the ground (this should not be)" : "in the air";
    if (n)
        S.yaw_was = S.yaw;
    if (S.left < 0)
        S.left = 0;
    if (S.ground && S.landed > 0.3f)
        S.hops = 0;
    if (S.mover && !mv_actor_to_local(S.mover, to_game(S.at), &S.mover_at))
        S.mover = 0;

    if (S.push > G.push_time && S.push_wall) {
        S.pushing = true, S.push = 0, S.push_x = in->stick_x / stick, S.push_y = in->stick_y / stick;
        give_back("at a wall", out);
        return;
    }
    if (S.still > G.still_time) {
        give_back("standing", out);
        return;
    }
    out->holds = true, out->light = S.light;
    float part = clamp(S.left / TICK, 0, 1);                    // between the last two steps, so an uneven frame doesn't show
    out->pos = to_game(add(S.was, mad(v3(0, 0, 0), sub(S.at, S.was), part)));
    out->vel = to_game(vel());
    for (int i = 3; i > 0; i--)
        S.put[i] = S.put[i - 1];
    S.put[0] = out->pos;
    S.puts = S.puts < 4 ? S.puts + 1 : 4;
    out->speed = shown(speed()), out->top = shown(S.top), out->hops = S.hops;
    out->mode = gr_is_attached(&S.g) ? MV_GRAPPLE : S.t.active ? MV_CLIMB : S.q.dash_timer > 0 ? MV_DASH : S.q.sliding ? MV_SLIDE : S.ground ? MV_GROUND : MV_AIR;
    out->stamina = S.p.dash_enabled ? S.q.stamina : -1;
    if (out->mode == MV_CLIMB) {
        out->turn = true, out->face = v3(-S.wall_n.x, 0, S.wall_n.y);
    } else if (out->mode != MV_GROUND && speed() > 1) {
        out->turn = true, out->face = v3(S.q.vel[0], 0, -S.q.vel[1]);
    }
    if (S.style == QM_PRESET_APEX_LEGENDS && mv_tune.grapple) {
        out->aim = gr_is_attached(&S.g) ? 0 : S.g.preview_in_range ? 2 : 1;
        out->rope = S.g.phase != GR_IDLE;
        V3 hook = v3(S.g.hook_pos[0], S.g.hook_pos[1], S.g.hook_pos[2]);
        out->hook = to_game(hook);
    }
}
