// SPDX-License-Identifier: GPL-3.0-only
// Web Shooters: the webs, the threads that hold on to the wall, the aim marker and the dust.
// The look (a wound strand, the fan on the wall, a shot of 0.09 s, a loose web that is gone after 0.55 s) is ported from
// GTA-6-Webshooters by dreddsy, GPL-3.0, https://github.com/dreddsy/GTA-6-Webshooters commit 59bf974
// (webs/meshes.py, webWorld() in script/web_swing.template.luau). No model, texture or number table of it is used.
//
// Two ways to show a web:
//   drawn  a projected line in rectangles over the picture (KaeGae Core). Always there. Rays hide it behind walls.
//   real   the thread a Skulltula hangs from (the effect "HangingWeb"), owned by a small actor of ours without a model
//          (tools/make_web_actor.py makes it from the player's own game files). The game draws, lights and hides it.
//
// Threads: web_strand_draw is called on the game's thread, once a frame, also when no web is out. It only builds a scene.
// Core's view event pairs the scene with the camera it belongs to; Core's draw event draws that pair.
#include <kaegae.h>
#include "web.h"

// For the settings page (game.c). web_opt_real: 0 = drawn, 1 = the real thread where it works, drawn elsewhere.
int web_opt_aim = 1, web_opt_real = 0, web_opt_dust = 1;
int web_opt_wrist = 0;   // the cuffs on his wrists; off until the game has shown that they stay on the arm (tools/README.md)
bool web_no_cuffs;       // the hookshot is there instead: main.c says so every frame, as it knows whether there really is one
int web_opt_lag = 1;     // how many camera updates the picture is behind; a guess until it has been seen in the game

enum { POINTS = 25, FANS = 3, SCENES = 8, RECT_BUDGET = 1400 };
#define SHOOT_TIME 0.09f
#define LOOSE_TIME 0.55f
#define FAN_STAYS  4.0f
#define NEAR_Z     0.08f
#define PI         3.14159265f

// ---------------------------------------------------------------- numbers

static float root(float v) {
    if (!(v > 0)) return 0;
#ifdef __aarch64__
    __asm__("fsqrt %s0, %s0" : "+w"(v));
    return v;
#else
    return __builtin_sqrtf(v);
#endif
}
static float absf(float v) { return v < 0 ? -v : v; }
static float minf(float a, float b) { return a < b ? a : b; }
static float maxf(float a, float b) { return a > b ? a : b; }
static float clamp(float v, float lo, float hi) { return v < lo ? lo : v > hi ? hi : v; }
static float mix(float a, float b, float k) { return a + (b - a) * k; }
static bool finite3(V3 v) { float s = v.x * 0 + v.y * 0 + v.z * 0; return s == 0; }
static int roundi(float v) { return (int)(v < 0 ? v - 0.5f : v + 0.5f); }
static float minus_cos(float x) {       // radians; within 0.0001
    x *= 1 / (2 * PI);
    x -= (float)(int)x; if (x < 0) x += 1;
    x = x < 0.5f ? x * 4 - 1 : 3 - x * 4;       // -cos as a triangle, then its curve
    return x * (1.5707963f - x * x * (0.6459641f - x * x * (0.0796926f - x * x * 0.0046818f)));
}
static float cos_(float a) { return -minus_cos(a); }
static float sin_(float a) { return minus_cos(a + PI / 2); }
static float tan_(float a) { return sin_(a) / cos_(a); }

static V3 add(V3 a, V3 b) { return (V3){ a.x + b.x, a.y + b.y, a.z + b.z }; }
static V3 sub(V3 a, V3 b) { return (V3){ a.x - b.x, a.y - b.y, a.z - b.z }; }
static V3 mul(V3 a, float k) { return (V3){ a.x * k, a.y * k, a.z * k }; }
static float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static V3 cross(V3 a, V3 b) { return (V3){ a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x }; }
static float len(V3 a) { return root(dot(a, a)); }
static V3 lerp(V3 a, V3 b, float k) { return add(a, mul(sub(b, a), k)); }
static V3 unit(V3 a, V3 other) { float l = len(a); return l > 1e-5f ? mul(a, 1 / l) : other; }
static void sides(V3 d, V3 *a, V3 *b) {  // two directions square to d
    *a = unit(cross(d, absf(d.y) < 0.9f ? (V3){ 0, 1, 0 } : (V3){ 1, 0, 0 }), (V3){ 1, 0, 0 });
    *b = cross(d, *a);
}
static float noise(uint32_t seed) {      // 0..1, always the same for a seed
    seed = (seed ^ 61) ^ (seed >> 16); seed *= 9; seed ^= seed >> 4; seed *= 0x27d4eb2d; seed ^= seed >> 15;
    return (float)(seed & 0xffff) / 65536.0f;
}

// ---------------------------------------------------------------- the scene, made on the game's thread

typedef struct { V3 p[POINTS]; uint8_t seen[POINTS]; float edge[POINTS]; bool on; float thin; } Strand;   // thin: 1 = full, 0 = gone
typedef struct { V3 p, out; uint32_t seed; float grown, fade; bool on, seen; } Fan;
typedef struct { V3 along, top; float size; bool on; } Cuff;      // along the forearm, to the hand; size 1 = adult Link
typedef struct { Strand strand[2]; Fan fan[FANS]; Cuff cuff[2]; bool aim_on; V3 aim; float light; } Scene;
typedef struct { float m[12], fovy, aspect; uint32_t scene; V3 hand[2]; bool hands; } Shot;     // a camera and the scene that goes with it

static Scene scenes[SCENES];
static uint32_t scene_now;               // the newest finished scene
static Shot shots[SCENES];
static uint32_t shot_count;
static bool ready;

static struct {
    float rope[2];                       // how long the web is thought to be: see slack()
    uint32_t next[2];                    // which points get their rays this time
    uint8_t seen[2][POINTS];
    float edge[2][POINTS];
    uint32_t turn;
    bool was_on, was_loose;
    V3 fan_wall;
    int fan_next;
    uint32_t seed;
    float fan_age[FANS];
    bool fan_held[FANS];
    float skid_dust;
} g;

// The interface has no rope length. A web that gets shorter hangs through a little, then is wound in at 2.5 m/s.
float web_strand_slack(float *rope, float distance, float dt) {
    if (distance >= *rope || *rope <= 0) *rope = distance;
    else *rope = maxf(distance, *rope - 2.5f * dt);
    return minf(*rope - distance, distance * 0.05f);
}

// A line from a to b that is `slack` metres longer than the straight way: a flat parabola.
void web_strand_shape(V3 a, V3 b, float slack, V3 *out, int n) {
    float l = len(sub(b, a)), deep = root(0.375f * l * maxf(slack, 0));
    for (int i = 0; i < n; i++) {
        // points sit closer together at the hand, where the web is near the camera
        float t = (float)i / (float)(n - 1); t = t * (0.35f + 0.65f * t);
        out[i] = lerp(a, b, t);
        out[i].y -= deep * 4 * t * (1 - t);
    }
}

static bool behind_link(V3 eye, V3 p, const WebOut *out) {      // rays never hit Link: a capsule stands in for him
    if (!out->holds_link) return false;
    V3 up = unit(out->up, (V3){ 0, 1, 0 }), a = add(out->pos, mul(up, 0.25f)), d = sub(p, eye);
    float best = 1e9f, at = 0;
    for (int i = 0; i < 6; i++) {
        V3 c = add(a, mul(up, 0.2f * (float)i)), w = sub(c, eye);
        float t = clamp(dot(w, d) / maxf(dot(d, d), 1e-6f), 0, 1), q = len(sub(w, mul(d, t)));
        if (q < best) { best = q; at = t; }
    }
    return best < 0.15f && at < 0.97f;
}

static bool can_see(V3 eye, V3 p) {
    WebHit hit;
    V3 d = sub(p, eye); float l = len(d);
    if (l < 0.3f) return true;
    return !web_ray(eye, add(eye, mul(d, (l - 0.12f) / l)), WEB_RAY_SOLID, &hit);
}

static bool newest_eye(V3 *eye) {
    uint32_t n = __atomic_load_n(&shot_count, __ATOMIC_ACQUIRE);
    if (!n) return false;
    const float *m = shots[(n - 1) % SCENES].m;
    *eye = (V3){ -(m[0] * m[3] + m[4] * m[7] + m[8] * m[11]), -(m[1] * m[3] + m[5] * m[7] + m[9] * m[11]),
                 -(m[2] * m[3] + m[6] * m[7] + m[10] * m[11]) };
    return finite3(*eye);
}

// ---------------------------------------------------------------- the game's effects and sounds by name ("XLink")
// actor + 0x270 -> components; + 0x68 -> its XLink; + 0x70 the effect user, + 0x78 the sound user. Read from
// OneShotXLinkSearchAndEmit (main+0xC0DBD0). XLinkSearchAndEmit(xlink, &name, handles, kind) is what
// ExecuteSkulltulaSpiderThread (main+0xE8A6E0) calls for its thread, with "HangingWeb" and kind 2.

typedef struct { int8_t pool, pad; int16_t index; uint32_t id; } Handle;
typedef struct { Handle effect, sound; } Handles;
typedef struct { float pos[3], rot[9], scale[3], pad; const char *instance; char rest[0x50]; uint8_t flags, tail[7]; } CreateArg;
_Static_assert(offsetof(CreateArg, scale) == 0x30 && offsetof(CreateArg, instance) == 0x40 && offsetof(CreateArg, flags) == 0x98 &&
               sizeof(CreateArg) == 0xA0, "create argument");
enum { EMIT_EFFECT = 0, EMIT_SOUND = 1 };

static struct {
    void (*emit)(void *xlink, const char *const *name, Handles *handles, int kind);
    void (*fade_effect)(Handle *);
    void (*fade_sound)(Handle *, int);
    char *const *pools; const uint64_t *strides;
    bool (*create)(void *mgr, const char *const *name, const CreateArg *, void *, uint32_t, void *, void *, void *, bool, uint32_t *, void *);
    void **actor_mgr, **tree_mgr, **world;
    int64_t world_state, time_slot;
} fn;

// Core's symbol pack first. The packs get these names with Core's next release; until then 1.1.1's own offsets.
static void *named(const char *name, uintptr_t offset) {
    void *p = kae_sym(name);
    if (p) return p;
    const char *build = kae_game_build(), *want = "E0F3CCFA";
    for (int i = 0; i < 8; i++) if (!build || (build[i] & ~0x20) != (want[i] & ~0x20)) return 0;
    uintptr_t base = kae_game_base();
    return base ? (void *)(base + offset) : 0;
}

void *web_named(const char *name, uintptr_t offset) { return named(name, offset); }

static char *xlink_of(void *actor) {
    if (!actor || !kae_readable((char *)actor + 0x270, 8)) return 0;
    char *components = *(char **)((char *)actor + 0x270);
    if (!components || !kae_readable(components + 0x68, 8)) return 0;
    char *xlink = *(char **)(components + 0x68);
    return xlink && kae_readable(xlink + 0x70, 16) ? xlink : 0;
}

static const Handles NOTHING = { { 0, 0, -1, 0 }, { 0, 0, -1, 0 } };

static char *event_of(const Handle *h) {        // null once the effect or sound has ended
    if (!fn.pools || h->index < 0 || h->pool < 0 || h->pool > 1) return 0;
    char *base = fn.pools[h->pool];
    if (!base) return 0;
    char *event = base + fn.strides[h->pool] * (uint64_t)h->index;
    return *(uint32_t *)(event + 0x20) == h->id ? event : 0;
}

// Sounds and dust on Link wait here until his own update, where his actor is known to be alive.
typedef struct { const char *name; int kind; Handles *keep; } Wish;
static Wish wishes[16];
static int wish_count;

bool web_link_can_emit(void) { return fn.emit != 0; }

void web_link_emit(const char *name, int kind, void *keep) {     // keep: 16 bytes for a loop that is stopped later, or null
    if (fn.emit && wish_count < 16) wishes[wish_count++] = (Wish){ name, kind, keep };
}

bool web_link_loop_alive(const void *keep) { return event_of(&((const Handles *)keep)->sound) != 0; }

void web_link_stop(void *keep) {
    Handles *h = keep;
    for (int i = 0; i < wish_count; i++) if (wishes[i].keep == h) wishes[i].name = 0;
    if (event_of(&h->sound) && fn.fade_sound) fn.fade_sound(&h->sound, -1);
    *h = NOTHING;
}

void web_link_handles_clear(void *keep) { *(Handles *)keep = NOTHING; }

static void link_update(const KaePlayer *link, void *user) {
    (void)user;
    int n = wish_count; wish_count = 0;
    if (!n || !fn.emit) return;
    uint64_t start = web_ticks();
    char *xlink = xlink_of(link->actor);
    if (!xlink) return;
    for (int i = 0; i < n; i++) {
        if (!wishes[i].name || !*(void **)(xlink + (wishes[i].kind == EMIT_SOUND ? 0x78 : 0x70))) continue;
        Handles h = NOTHING;
        fn.emit(xlink, &wishes[i].name, &h, wishes[i].kind);
        if (wishes[i].keep) *wishes[i].keep = h;
    }
    web_spent(WEB_T_MOVE, start);
}

bool web_actor_sound(void *actor, const char *name) {
    char *xlink = fn.emit ? xlink_of(actor) : 0;
    if (!xlink || !*(void **)(xlink + 0x78)) return false;
    Handles h = NOTHING;
    fn.emit(xlink, &name, &h, EMIT_SOUND);
    return h.sound.index >= 0;
}

// ---------------------------------------------------------------- the real thread

#define WEB_ACTOR "KaeGae_WebThread"
extern void _ZN2nn2os9LockMutexEPNS0_9MutexTypeE(void *) __attribute__((weak));
extern void _ZN2nn2os11UnlockMutexEPNS0_9MutexTypeE(void *) __attribute__((weak));

static struct {
    bool usable, seen_once, refused;
    int requests, failed;
    float since, cooldown;
    Handles h[2];
    void *actor;
} real;

static bool same(const char *a, const char *b) { while (*a && *a == *b) a++, b++; return *a == *b; }

// The live actors are a tree in the actor manager: node + 0 left, + 8 right, the actor at node + 0x20.
static void *find_actor(const char *name) {
    char *mgr = fn.tree_mgr ? *fn.tree_mgr : 0;
    if (!mgr || !_ZN2nn2os9LockMutexEPNS0_9MutexTypeE || !_ZN2nn2os11UnlockMutexEPNS0_9MutexTypeE) return 0;
    void *found = 0, **stack[64];
    int depth = 0, walked = 0;
    _ZN2nn2os9LockMutexEPNS0_9MutexTypeE(mgr);
    void **node = *(void ***)(mgr + 0x38);
    while ((node || depth) && !found && walked++ < 8192) {
        if (!node) node = stack[--depth];
        char *actor = node[4];
        if (actor) {
            const char *own = *(const char **)(actor + 0x20);
            int state = *(int *)(actor + 0x2C);
            if (own && state >= 2 && state <= 6 && same(own, name)) found = actor;
        }
        if (node[1] && depth < 64) stack[depth++] = node[1];
        node = node[0];
    }
    _ZN2nn2os11UnlockMutexEPNS0_9MutexTypeE(mgr);
    return found;
}

// Asks for the actor. A name the game doesn't know costs it a template slot for good, so if the first one never
// comes (the romfs part isn't installed) it is not asked for again.
static void request_actor(V3 at) {
    void *mgr = fn.actor_mgr ? *fn.actor_mgr : 0;
    if (!mgr || !fn.create) return;
    static CreateArg arg;
    static const char *const name = WEB_ACTOR;
    arg = (CreateArg){ .pos = { at.x, at.y, at.z }, .rot = { 1, 0, 0, 0, 1, 0, 0, 0, 1 }, .instance = "", .flags = 3 };
    uint32_t result = 0;
    bool asked = fn.create(mgr, &name, &arg, 0, 0, 0, 0, 0, false, &result, 0);
    real.requests++; real.since = 0; real.cooldown = 5;
    if (!real.seen_once) web_log("webs: asked for " WEB_ACTOR ": %s, result %u", asked ? "yes" : "no", result);
}

// The matrix the game itself makes for its thread: x and z square to it, y along it, the start in the last column;
// its length goes next to it. (main+0xE8A860..0xE8AA98)
void web_thread_matrix(V3 a, V3 b, float m[12], float *length) {
    V3 d = sub(b, a), x, z; *length = len(d); d = unit(d, (V3){ 0, 1, 0 });
    sides(d, &z, &x); x = cross(d, z);
    float r[12] = { x.x, d.x, z.x, a.x, x.y, d.y, z.y, a.y, x.z, d.z, z.z, a.z };
    for (int i = 0; i < 12; i++) m[i] = r[i];
}

static bool real_thread(int i, V3 a, V3 b) {
    static const char *const thread = "HangingWeb";
    char *event = event_of(&real.h[i].effect);
    if (!event) {
        char *xlink = xlink_of(real.actor);
        if (!xlink || !*(void **)(xlink + 0x70)) return false;
        real.h[i] = NOTHING;
        fn.emit(xlink, &thread, &real.h[i], EMIT_EFFECT);
        event = event_of(&real.h[i].effect);
        static bool told;
        if (event && !told) { told = true; web_log("webs: the game's own thread is on"); }
        if (!event) {
            if (++real.failed == 30) { real.refused = true; web_log("webs: the game's own thread doesn't start: drawn webs instead"); }
            return false;
        }
        real.failed = 0;
    }
    float m[12], length;
    web_thread_matrix(a, b, m, &length);
    for (int k = 0; k < 12; k++) *(float *)(event + 0xE0 + 4 * k) = m[k];
    for (int k = 0; k < 3; k++) *(float *)(event + 0xD4 + 4 * k) = 1;
    *(float *)(event + 0x138) = 1; *(float *)(event + 0x13C) = length;
    *(uint32_t *)(event + 0x1AC) |= 0x1028;
    return true;
}

static void real_stop(int i) {
    if (real.h[i].effect.index < 0) return;
    if (event_of(&real.h[i].effect)) fn.fade_effect(&real.h[i].effect);
    real.h[i] = NOTHING;
}

static bool real_ready(const WebOut *out, V3 near, float dt) {
    if (!real.usable || !web_opt_real || real.refused) return false;
    real.since += dt; real.cooldown -= dt;
    if (out->mode == WEB_OFF) return false;
    real.actor = find_actor(WEB_ACTOR);
    if (real.actor) { real.seen_once = true; return true; }
    real.h[0] = real.h[1] = NOTHING;
    if (!real.requests || (real.seen_once && real.cooldown <= 0 && real.requests < 200)) request_actor(near);
    else if (!real.seen_once && real.since > 10) {
        real.refused = true;
        web_log("webs: " WEB_ACTOR " never came (its romfs files aren't installed?): drawn webs instead");
    }
    return false;
}

// ---------------------------------------------------------------- the arm that carries a cuff

// The animation part's function is used if it is there; without it the elbow is worked out below.
__attribute__((weak)) bool web_anim_elbow(int hand, V3 *world) { (void)hand; (void)world; return false; }

// Link's own measures (adult; a child's are about 0.6 of them), from his skeleton: shoulder height and half width, upper
// arm, and elbow to where the web leaves the wrist.
enum { MM_SHOULDER = 1271, MM_SIDE = 180, MM_UPPER = 237, MM_FORE = 305 };
#define CHILD 0.62f

// Where the elbow must be, with the hand at a known place: it hangs down, a little out and back.
V3 web_elbow_guess(V3 feet, V3 up, V3 fwd, V3 hand, int left, float size) {
    V3 right = unit(cross(fwd, up), (V3){ 1, 0, 0 }), out = mul(right, left ? -1 : 1);
    V3 shoulder = add(feet, add(mul(up, MM_SHOULDER * 0.001f * size), mul(out, MM_SIDE * 0.001f * size)));
    V3 d = sub(hand, shoulder); float l = len(d), a = MM_UPPER * 0.001f * size, b = MM_FORE * 0.001f * size;
    d = unit(d, mul(up, -1));
    if (l >= a + b) return sub(hand, mul(d, b));         // stretched
    l = maxf(l, absf(a - b) + 0.01f);
    float at = (a * a - b * b + l * l) / (2 * l);        // along the line from the shoulder to the hand
    V3 pole = add(mul(up, -1), add(mul(out, 0.4f), mul(fwd, -0.4f)));
    pole = unit(sub(pole, mul(d, dot(pole, d))), out);
    return add(shoulder, add(mul(d, at), mul(pole, root(a * a - at * at))));
}

static struct { V3 pos; float size; bool wall[2]; uint32_t turn; } arms = { .size = 1 };

static void cuffs(const WebOut *out, V3 eye, bool have_eye, Cuff to[2]) {
    V3 last = arms.pos, hand[2]; arms.pos = out->pos;
    if (!web_opt_wrist || web_no_cuffs || out->mode == WEB_OFF || !have_eye || !web_anim_hand(0, &hand[0]) || !web_anim_hand(1, &hand[1])) return;
    // the hands were measured while his model was updated, so they may belong to his place a frame ago
    V3 mid = lerp(hand[0], hand[1], 0.5f), feet = len(sub(mid, out->pos)) <= len(sub(mid, last)) ? out->pos : last;
    V3 up = unit(out->up, (V3){ 0, 1, 0 }), fwd = unit(out->fwd, (V3){ 0, 0, -1 });
    if (!finite3(mid) || !finite3(feet) || len(sub(mid, feet)) > 2.2f) return;
    for (int i = 0; i < 2; i++) {        // hands this low or this high belong to only one of his two sizes
        float h = dot(sub(hand[i], feet), up);
        if (h < 0.62f) arms.size = CHILD; else if (h > 1.25f) arms.size = 1;
    }
    int look = (int)(arms.turn++ & 1);   // one ray a frame, for each arm in turn
    for (int i = 0; i < 2; i++) {
        V3 elbow; float size = arms.size;
        if (web_anim_elbow(i, &elbow) && finite3(elbow)) size = clamp(len(sub(hand[i], elbow)) / (MM_FORE * 0.001f), 0.4f, 1.3f);
        else elbow = web_elbow_guess(feet, up, fwd, hand[i], i, size);
        V3 along = unit(sub(hand[i], elbow), up), at = sub(hand[i], mul(along, 0.1f * size));
        if (i == look) arms.wall[i] = !can_see(eye, at);
        // his body: a post from the hips to the head
        V3 d = sub(at, eye); float best = 1e9f, where = 0;
        for (int k = 0; k < 5; k++) {
            V3 w = sub(add(feet, mul(up, (0.75f + 0.2f * (float)k) * size)), eye);
            float t = dot(w, d) / maxf(dot(d, d), 1e-6f), q = len(sub(w, mul(d, t)));
            if (q < best) { best = q; where = t; }
        }
        bool body = best < 0.15f * size && where > 0 && where * len(d) < len(d) - 0.1f * size;
        // his own hand, when it points at the camera
        bool fist = -dot(along, unit(d, along)) > 0.88f;
        V3 top = sub(up, mul(along, dot(up, along))), other = mul(fwd, -1);
        if (len(top) < 0.25f) top = sub(other, mul(along, dot(other, along)));
        to[i] = (Cuff){ .along = along, .top = unit(top, other), .size = size, .on = !arms.wall[i] && !body && !fist };
    }
}

// ---------------------------------------------------------------- once a frame, on the game's thread

uint32_t web_rects;

static float read_daylight(void) {       // 0 night .. 1 day; 1 if the clock can't be read
    char *wm = fn.world && kae_readable(fn.world, 8) ? *fn.world : 0;
    if (!wm || fn.world_state < 0 || fn.time_slot < 0 || !kae_readable(wm + fn.world_state, 8)) return 1;
    char *state = *(char **)(wm + fn.world_state);
    if (!state || !kae_readable(state, 8)) return 1;
    char *vtable = *(char **)state;
    if (!kae_readable(vtable + fn.time_slot, 8)) return 1;
    int seconds = (*(int (**)(void *))(vtable + fn.time_slot))(state);
    if (seconds < 0) return 1;
    float hour = (float)(seconds % 86400) / 3600;
    return clamp(minf(hour - 4, 19 - hour) / 2, 0, 1);
}
static float daylight(void) {            // looked at twice a second: it takes four system calls
    static float light; static uint32_t turn;
    if (turn++ % 30 == 0) light = read_daylight();
    return light;
}

// The swing core needs most of the rays, so only a few here: 4 points of the live web a frame, 2 of the loose one, spread
// along it, and 3 rays for one of the places where the live web goes behind something.
static void look_along(int i, V3 eye, Strand *s, const WebOut *out) {
    for (int k = 0; k < (i ? 2 : 4); k++) {
        int at = (int)(g.next[i]++ * 7 % POINTS);
        g.seen[i][at] = !behind_link(eye, s->p[at], out) && can_see(eye, s->p[at]);
    }
    int edges = 0, pick = -1;
    for (int k = 0; k + 1 < POINTS; k++) if (g.seen[i][k] != g.seen[i][k + 1]) edges++; else g.edge[i][k] = 0.5f;
    if (!i && edges) pick = (int)(g.turn++ % (uint32_t)edges);
    for (int k = 0; k + 1 < POINTS && pick >= 0; k++) {
        if (g.seen[i][k] == g.seen[i][k + 1] || pick--) continue;
        float lo = 0, hi = 1;
        for (int n = 0; n < 3; n++) {
            V3 p = lerp(s->p[k], s->p[k + 1], (lo + hi) / 2);
            if ((!behind_link(eye, p, out) && can_see(eye, p)) == (g.seen[i][k] != 0)) lo = (lo + hi) / 2; else hi = (lo + hi) / 2;
        }
        g.edge[i][k] = (lo + hi) / 2;
    }
    for (int k = 0; k < POINTS; k++) { s->seen[k] = g.seen[i][k]; s->edge[k] = g.edge[i][k]; }
}

static void dust(const WebOut *out, float dt) {
    if (!web_opt_dust) return;
    if (out->events & WEB_EV_LAND) web_link_emit("LandGround", EMIT_EFFECT, 0);
    if (out->events & WEB_EV_HIT) web_link_emit("WallHit", EMIT_EFFECT, 0);
    g.skid_dust = out->mode == WEB_SKID ? g.skid_dust - dt : 0;
    if (out->mode == WEB_SKID && g.skid_dust <= 0) { g.skid_dust = 0.2f; web_link_emit("Rolling", EMIT_EFFECT, 0); }
}

static V3 grip(const WebStrand *w, const V3 hand[2]) {     // hand 1: both hands hold it
    return w->hand ? lerp(hand[0], hand[1], 0.5f) : hand[0];
}

void web_strand_draw(const WebOut *out, const V3 hand[2]) {
    if (!ready || !out) return;
    const float dt = 1 / 30.0f;          // only for slow things (slack, fans); ages come from the core
    uint32_t next = scene_now + 1;
    Scene *s = &scenes[next % SCENES];
    *s = (Scene){ 0 };
    V3 eye; bool have_eye = newest_eye(&eye);
    s->light = daylight();
    dust(out, dt);
    bool use_real = real_ready(out, hand[0], dt);

    for (int i = 0; i < 2; i++) {
        const WebStrand *w = &out->strand[i];
        Strand *to = &s->strand[i];
        bool on = w->on && finite3(w->from) && finite3(w->to) && len(sub(w->from, w->to)) < 120;
        V3 a = w->from, b = w->to; float slack = 0, thin = 1;
        if (on && w->loose) {            // the core lets its free end fall and run back to the wall
            on = w->age < LOOSE_TIME; thin = 1 - 0.7f * clamp(w->age / LOOSE_TIME, 0, 1); slack = len(sub(a, b)) * 0.03f;
        }
        else if (on) {
            a = grip(w, hand); if (!finite3(a)) a = w->from;
            if (!g.was_on || w->age < dt) g.rope[i] = 0;
            slack = web_strand_slack(&g.rope[i], len(sub(b, a)), dt);
            b = lerp(a, b, clamp((w->age + dt) / SHOOT_TIME, 0, 1));
            if (w->age < SHOOT_TIME) slack = 0;
        }
        if (on && use_real && real_thread(i, a, b)) continue;
        real_stop(i);
        if (!on) continue;
        web_strand_shape(a, b, slack, to->p, POINTS);
        to->on = true; to->thin = thin;
        if (i == 0 && w->age < 2 * dt) for (int k = 0; k < POINTS; k++) g.seen[i][k] = 1;
        if (i == 1 && !g.was_loose) for (int k = 0; k < POINTS; k++) g.seen[1][k] = g.seen[0][k];
        if (have_eye) look_along(i, eye, to, out); else for (int k = 0; k < POINTS; k++) to->seen[k] = 1;
    }

    // the threads on the wall: up to three, each stays a while after the web is let go
    const WebStrand *live = &out->strand[0];
    static Fan fans[FANS];
    if (live->on && !live->loose && live->age + dt >= SHOOT_TIME && finite3(live->to)) {
        int cur = (g.fan_next + FANS - 1) % FANS;
        if (!g.was_on) {
            cur = g.fan_next; g.fan_next = (cur + 1) % FANS;
            fans[cur] = (Fan){ .p = live->to, .seed = ++g.seed * 977, .on = true, .seen = true };
            g.fan_age[cur] = 0;
        }
        fans[cur].p = live->to;          // the wall may move
        fans[cur].out = unit(add(mul(live->normal, 0.8f), mul(unit(sub(grip(live, hand), live->to), live->normal), 0.35f)), live->normal);
        g.fan_held[cur] = true;
        g.was_on = true;
    } else if (!live->on || live->loose) {
        g.was_on = false;
        for (int i = 0; i < FANS; i++) g.fan_held[i] = false;
    }
    for (int i = 0; i < FANS; i++) {
        if (!fans[i].on) continue;
        g.fan_age[i] = g.fan_held[i] ? minf(g.fan_age[i] + dt, 1) : maxf(g.fan_age[i], 1) + dt;
        if (g.fan_age[i] > 1 + FAN_STAYS) { fans[i].on = false; continue; }
        fans[i].grown = clamp(g.fan_age[i] / 0.12f, 0.2f, 1);
        fans[i].fade = 1 - clamp((g.fan_age[i] - FAN_STAYS) / 1, 0, 1);
        if (have_eye && (next + (uint32_t)i) % 3 == 0) fans[i].seen = can_see(eye, add(fans[i].p, mul(fans[i].out, 0.15f)));
        s->fan[i] = fans[i];
    }
    g.was_loose = out->strand[1].on;

    cuffs(out, eye, have_eye, s->cuff);
    s->aim_on = web_opt_aim && out->mode != WEB_OFF && out->aim_ok && !(live->on && !live->loose) && finite3(out->aim);
    s->aim = out->aim;
    __atomic_store_n(&scene_now, next, __ATOMIC_RELEASE);
}

// ---------------------------------------------------------------- the camera

static void seen_from(KaeView *view, void *user) {
    (void)user;
    uint64_t start = web_ticks();
    uint32_t n = shot_count;
    Shot *s = &shots[n % SCENES];
    for (int i = 0; i < 12; i++) s->m[i] = view->matrix[i];
    s->fovy = view->fovy > 0.1f && view->fovy < 3 ? view->fovy : 0.873f;     // 50 degrees, the game's own
    // his wrists as late as they can be had: at a swing's speed a frame is more than half a metre
    s->hands = web_opt_wrist && web_anim_hand(0, &s->hand[0]) && web_anim_hand(1, &s->hand[1]) && finite3(s->hand[0]) && finite3(s->hand[1]);
    s->aspect = view->aspect; s->scene = __atomic_load_n(&scene_now, __ATOMIC_ACQUIRE);
    __atomic_store_n(&shot_count, n + 1, __ATOMIC_RELEASE);
    web_spent(WEB_T_VIEW, start);
}

// ---------------------------------------------------------------- lines on the picture

typedef struct { const float *m; float focal, cx, cy; int w, h, rects; float light; } Pic;

static V3 to_view(const Pic *c, V3 p) {  // right, up, forward
    const float *m = c->m;
    return (V3){ m[0] * p.x + m[1] * p.y + m[2] * p.z + m[3], m[4] * p.x + m[5] * p.y + m[6] * p.z + m[7],
                 -(m[8] * p.x + m[9] * p.y + m[10] * p.z + m[11]) };
}

// Cuts the part of a line in front of the camera; false if none is.
bool web_clip_near(V3 *a, V3 *b, float near) {
    if (a->z < near && b->z < near) return false;
    if (a->z < near) *a = lerp(*a, *b, (near - a->z) / (b->z - a->z));
    else if (b->z < near) *b = lerp(*b, *a, (near - b->z) / (a->z - b->z));
    return true;
}

// Cuts a line to a rectangle (Liang-Barsky); t0..t1 is what is left of it.
bool web_clip_rect(float x0, float y0, float x1, float y1, float w, float h, float edge, float *t0, float *t1) {
    float dx = x1 - x0, dy = y1 - y0, p[4] = { -dx, dx, -dy, dy }, q[4] = { x0 + edge, w + edge - x0, y0 + edge, h + edge - y0 };
    *t0 = 0; *t1 = 1;
    for (int i = 0; i < 4; i++) {
        if (p[i] == 0) { if (q[i] < 0) return false; continue; }
        float t = q[i] / p[i];
        if (p[i] < 0) { if (t > *t1) return false; if (t > *t0) *t0 = t; }
        else { if (t < *t0) return false; if (t < *t1) *t1 = t; }
    }
    return true;
}

static uint32_t colour(const Pic *c, float shade, float away) {
    static const float day[3] = { 236, 240, 245 }, night[3] = { 92, 104, 128 }, haze_day[3] = { 186, 200, 214 }, haze_night[3] = { 38, 46, 64 };
    float fog = away / (away + 140);     // half way to the haze at 140 m
    uint32_t rgb = 0;
    for (int i = 0; i < 3; i++) {
        float v = mix(mix(night[i], day[i], c->light) * shade, mix(haze_night[i], haze_day[i], c->light), fog);
        rgb = rgb << 8 | (uint32_t)clamp(v, 0, 255);
    }
    return rgb;
}

static void rect(Pic *c, int x, int y, int w, int h, uint32_t rgb) {
    if (c->rects >= RECT_BUDGET || w <= 0 || h <= 0) return;
    c->rects++;
    kae_draw_rect(x, y, w, h, rgb);
}

// A piece of thread, `radius` metres thick, both ends in view space.
static void thread(Pic *c, V3 a, V3 b, float radius, float shade) {
    if (!web_clip_near(&a, &b, NEAR_Z)) return;
    float ax = c->cx + a.x / a.z * c->focal, ay = c->cy - a.y / a.z * c->focal;
    float bx = c->cx + b.x / b.z * c->focal, by = c->cy - b.y / b.z * c->focal;
    float thinnest = maxf(1, (float)c->h / 900);
    float wa = maxf(thinnest, 2 * radius * c->focal / a.z), wb = maxf(thinnest, 2 * radius * c->focal / b.z);
    float t0, t1;
    if (!web_clip_rect(ax, ay, bx, by, (float)c->w, (float)c->h, maxf(wa, wb), &t0, &t1)) return;
    float dx = bx - ax, dy = by - ay;
    float x0 = ax + dx * t0, y0 = ay + dy * t0, x1 = ax + dx * t1, y1 = ay + dy * t1, w0 = mix(wa, wb, t0), w1 = mix(wa, wb, t1);
    dx = x1 - x0; dy = y1 - y0;
    bool flat = absf(dx) >= absf(dy);
    float along = flat ? absf(dx) : absf(dy), lean = root(dx * dx + dy * dy) / maxf(along, 0.01f);
    float step = maxf(maxf(1, minf(w0, w1) / 2), along / 300);
    int steps = (int)(along / step) + 1;
    uint32_t rgb = colour(c, shade, (a.z + b.z) / 2);
    int run_at = 0, run_side = 0, run_wide = 0, dir = (flat ? dx : dy) < 0 ? -1 : 1;
    for (int i = 0; i <= steps; i++) {   // stretches with the same row (or column) and width become one rectangle
        float t = minf(((float)i + 0.5f) / (float)steps, 1);
        int wide = roundi(maxf(thinnest, mix(w0, w1, t)) * lean); if (wide < 1) wide = 1;
        int side = roundi((flat ? y0 + dy * t : x0 + dx * t) - (float)wide / 2);
        int at = roundi((flat ? x0 : y0) + (float)dir * along * minf((float)i / (float)steps, 1));
        if (i == 0) { run_at = at; run_side = side; run_wide = wide; continue; }
        if (i < steps && side == run_side && wide == run_wide) continue;
        int from = dir > 0 ? run_at : at, size = dir > 0 ? at - run_at : run_at - at;
        if (size < 1) size = 1;
        if (flat) rect(c, from, run_side, size, run_wide, rgb); else rect(c, run_side, from, run_wide, size, rgb);
        run_at = at; run_side = side; run_wide = wide;
    }
}

static void draw_strand(Pic *c, const Strand *s) {
    float done = 0;                      // metres from the hand
    for (int i = 0; i + 1 < POINTS; i++) {
        V3 a = s->p[i], b = s->p[i + 1]; float l = len(sub(b, a));
        if (l < 1e-4f) continue;
        float from = s->seen[i] ? 0 : s->seen[i + 1] ? s->edge[i] : 1, to = s->seen[i + 1] ? 1 : s->seen[i] ? s->edge[i] : 0;
        if (from < to) {
            V3 va = to_view(c, lerp(a, b, from)), vb = to_view(c, lerp(a, b, to));
            float nearest = minf(va.z, vb.z), R = (0.0165f + 0.0002f * done) * s->thin;
            if (nearest < 4 && nearest > -1 && l < 20 && c->rects < RECT_BUDGET / 2) {
                // near the camera the wound threads can be told apart
                V3 d = mul(sub(b, a), 1 / l), u, v; sides(d, &u, &v);
                int parts = (int)(l * (to - from) / 0.05f) + 1; if (parts > 60) parts = 60;
                static const float at[4][4] = { { .0095f, .0065f, 14, 0 }, { .0095f, .0065f, 14, 2.1f }, { .0095f, .0065f, 14, 4.2f }, { .0155f, .003f, -8.7f, 1 } };
                for (int t = 0; t < 4; t++) {
                    V3 last = { 0 };
                    for (int k = 0; k <= parts; k++) {
                        float z = l * mix(from, to, (float)k / (float)parts), an = (done + z) * at[t][2] + at[t][3];
                        V3 q = add(add(a, mul(d, z)), add(mul(u, cos_(an) * at[t][0] * s->thin), mul(v, sin_(an) * at[t][0] * s->thin)));
                        V3 qv = to_view(c, q);
                        if (k) thread(c, last, qv, at[t][1] * s->thin, 0.80f + 0.2f * sin_(an));
                        last = qv;
                    }
                }
            } else thread(c, va, vb, R, (i & 1) ? 0.96f : 0.9f);
        }
        done += l;
    }
}

// Point `k` of thread `t` of a fan, metres from its middle. They run over the wall and bow out a little.
V3 web_fan_point(uint32_t seed, int t, float k, V3 out) {
    V3 u, v; sides(out, &u, &v);
    float an = ((float)t + 0.7f * noise(seed + (uint32_t)t * 7)) * (2 * PI / 9), r = (0.35f + 0.55f * noise(seed + (uint32_t)t * 7 + 1)) * k;
    float lift = 0.02f + 0.16f * (1 - k) * (1 - k);
    return add(mul(out, lift), add(mul(u, cos_(an) * r), mul(v, sin_(an) * r)));
}

static void draw_fan(Pic *c, const Fan *f) {
    if (!f->on || !f->seen || f->fade <= 0) return;
    float thin = f->fade, away = to_view(c, f->p).z;
    if (away < 0 || away > 90) return;
    for (int t = 0; t < 9; t++) {
        V3 last = to_view(c, add(f->p, web_fan_point(f->seed, t, 0, f->out)));
        for (int k = 1; k <= 4; k++) {
            V3 q = to_view(c, add(f->p, web_fan_point(f->seed, t, (float)k / 4 * f->grown, f->out)));
            thread(c, last, q, 0.006f * thin, 0.95f);
            last = q;
        }
        if (away < 25 && f->grown >= 1 && noise(f->seed + (uint32_t)t * 31) > 0.25f)     // cross threads to the next one
            for (int ring = 0; ring < 2; ring++) {
                float k = ring ? 0.72f : 0.42f;
                V3 a = add(f->p, web_fan_point(f->seed, t, k, f->out)), b = add(f->p, web_fan_point(f->seed, (t + 1) % 9, k, f->out));
                V3 m = lerp(lerp(a, b, 0.5f), f->p, 0.12f);
                thread(c, to_view(c, a), to_view(c, m), 0.0035f * thin, 0.85f);
                thread(c, to_view(c, m), to_view(c, b), 0.0035f * thin, 0.85f);
            }
    }
}

// A flat, convex piece with its corners in view space, filled row by row.
static void face(Pic *c, const V3 *p, int n, uint32_t rgb) {
    float x[8], y[8], lo = 1e9f, hi = -1e9f;
    for (int i = 0; i < n; i++) {
        x[i] = c->cx + p[i].x / p[i].z * c->focal; y[i] = c->cy - p[i].y / p[i].z * c->focal;
        lo = minf(lo, y[i]); hi = maxf(hi, y[i]);
    }
    if (hi < 0 || lo > (float)c->h) return;
    int top = roundi(maxf(lo, 0)), end = roundi(minf(hi, (float)c->h)), step = (end - top) / 20 + 1;
    for (int row = top; row < end; row += step) {
        int high = end - row < step ? end - row : step;
        float at = (float)row + (float)high / 2, l = 1e9f, r = -1e9f;
        for (int i = 0; i < n; i++) {
            int j = (i + 1) % n;
            if ((y[i] <= at) == (y[j] <= at)) continue;
            float v = x[i] + (x[j] - x[i]) * (at - y[i]) / (y[j] - y[i]);
            l = minf(l, v); r = maxf(r, v);
        }
        int a = roundi(maxf(l, 0)), b = roundi(minf(r, (float)c->w));
        if (b > a) rect(c, a, row, b - a, high, rgb);
    }
}

// A round piece from a to b (view space) with eight sides; only the sides that face the camera. up: where light comes from.
static void barrel(Pic *c, V3 a, V3 b, float ra, float rb, V3 up, uint32_t rgb, uint32_t cap) {
    V3 d = unit(sub(b, a), (V3){ 0, 0, 1 }), u, v, ring[2][8]; sides(d, &u, &v);
    for (int i = 0; i < 8; i++) {
        V3 out = add(mul(u, cos_((float)i * PI / 4)), mul(v, sin_((float)i * PI / 4)));
        ring[0][i] = add(a, mul(out, ra)); ring[1][i] = add(b, mul(out, rb));
    }
    for (int i = 0; i < 10; i++) {       // eight sides, then the two ends if they are closed
        V3 q[8], n; int count = i < 8 ? 4 : 8;
        if (i < 8) {
            int j = (i + 1) % 8;
            q[0] = ring[0][i]; q[1] = ring[0][j]; q[2] = ring[1][j]; q[3] = ring[1][i];
            float an = ((float)i + 0.5f) * PI / 4; n = add(mul(u, cos_(an)), mul(v, sin_(an)));
        } else {
            if (!cap) break;
            for (int k = 0; k < 8; k++) q[k] = ring[i - 8][k];
            n = i == 8 ? mul(d, -1) : d;
        }
        if (dot(n, q[0]) >= 0) continue;                 // the camera is at 0
        float lit = (0.72f + 0.28f * dot(n, up)) * mix(0.3f, 1, c->light);
        uint32_t base = i < 8 ? rgb : cap, shown = 0;
        for (int k = 16; k >= 0; k -= 8) shown = shown << 8 | (uint32_t)((float)(base >> k & 255) * lit);
        face(c, q, count, shown);
    }
}

// Our own design: a leather cuff between two brass rings, with a small spool of thread on top.
static void draw_cuff(Pic *c, const Cuff *w, V3 hand) {
    if (!w->on) return;
    const float *m = c->m, k = w->size;
    V3 o = to_view(c, hand);
    if (o.z < 0.4f || o.z > 25) return;
#define TURN(p) ((V3){ m[0] * (p).x + m[1] * (p).y + m[2] * (p).z, m[4] * (p).x + m[5] * (p).y + m[6] * (p).z, -(m[8] * (p).x + m[9] * (p).y + m[10] * (p).z) })
    V3 d = TURN(w->along), t = TURN(w->top), up = { m[1], m[5], -m[9] }, x = cross(d, t);
#undef TURN
    V3 rear = sub(o, mul(d, 0.150f * k)), front = sub(o, mul(d, 0.070f * k)), spool = add(sub(o, mul(d, 0.110f * k)), mul(t, 0.068f * k));
    enum { LEATHER = 0x7A5232, BRASS = 0xC49A4C, THREAD = 0xE6EAEE };
    bool spool_first = dot(t, spool) > 0, front_first = dot(d, o) > 0;
    for (int part = 0; part < 5; part++) {               // the far ones first
        if (part == (spool_first ? 0 : 4))
            barrel(c, sub(spool, mul(x, 0.026f * k)), add(spool, mul(x, 0.026f * k)), 0.022f * k, 0.022f * k, up, THREAD, BRASS);
        else {
            int at = part - (spool_first ? 1 : 0);
            if (at == 1) barrel(c, rear, front, 0.056f * k, 0.050f * k, up, LEATHER, 0);
            else if ((at == 0) == front_first) barrel(c, sub(front, mul(d, 0.008f * k)), add(front, mul(d, 0.006f * k)), 0.055f * k, 0.054f * k, up, BRASS, 0);
            else if (at < 3) barrel(c, sub(rear, mul(d, 0.006f * k)), add(rear, mul(d, 0.008f * k)), 0.061f * k, 0.060f * k, up, BRASS, 0);
        }
    }
}

static void draw_aim(Pic *c, V3 at) {    // four small dots around the spot
    V3 v = to_view(c, at);
    if (v.z < 0.5f) return;
    int x = roundi(c->cx + v.x / v.z * c->focal), y = roundi(c->cy - v.y / v.z * c->focal), d = c->h / 270, r = c->h / 80;
    if (d < 2) d = 2;
    static const int8_t side[4][2] = { { 0, -1 }, { 1, 0 }, { 0, 1 }, { -1, 0 } };
    for (int i = 0; i < 4; i++) rect(c, x + side[i][0] * r - d / 2 - 1, y + side[i][1] * r - d / 2 - 1, d + 2, d + 2, 0x303840);
    for (int i = 0; i < 4; i++) rect(c, x + side[i][0] * r - d / 2, y + side[i][1] * r - d / 2, d, d, 0xE6EEF6);
}

static void draw(const KaeFrame *frame, void *user) {
    (void)user;
    uint32_t n = __atomic_load_n(&shot_count, __ATOMIC_ACQUIRE), lag = (uint32_t)clamp((float)web_opt_lag, 0, 3);
    if (!n || kae_menu_open()) return;
    const Shot *shot = &shots[(n > lag ? n - 1 - lag : 0) % SCENES];
    const Scene *s = &scenes[shot->scene % SCENES];
    Pic c = { .m = shot->m, .w = frame->width, .h = frame->height, .cx = (float)frame->width / 2, .cy = (float)frame->height / 2, .light = s->light };
    c.focal = c.cy / tan_(shot->fovy / 2);
    if (__atomic_load_n(&scene_now, __ATOMIC_ACQUIRE) - shot->scene >= SCENES - 2) return;      // written again meanwhile
    static uint32_t last_scene, still;   // nothing new for a second: the game stands still or has gone elsewhere
    still = shot->scene == last_scene ? still + 1 : 0; last_scene = shot->scene;
    if (still > 60) return;
    uint64_t start = web_ticks();
    for (int i = 0; i < 2; i++) if (s->strand[i].on) draw_strand(&c, &s->strand[i]);
    for (int i = 0; i < FANS; i++) draw_fan(&c, &s->fan[i]);
    int rects = c.rects;
    if (shot->hands) for (int i = 0; i < 2; i++) {
        c.rects = RECT_BUDGET - 250;     // each has its own room: 1900 in one picture at the very most
        draw_cuff(&c, &s->cuff[i], shot->hand[i]);
        rects += c.rects - (RECT_BUDGET - 250); c.rects = 0;
    }
    c.rects = 0;
    if (s->aim_on) draw_aim(&c, s->aim);
    web_rects += (uint32_t)(rects + c.rects);
    web_spent(WEB_T_DRAW, start);
}

bool web_strand_init(void) {
    fn.emit = named("XLinkSearchAndEmit", 0x43FD50);
    fn.fade_effect = named("ELinkHandleFade", 0x7BD920);
    fn.fade_sound = named("SLinkHandleFade", 0x7CC800);
    fn.pools = named("XLinkEventPools", 0x4E841B0);
    fn.strides = named("XLinkEventPoolStrides", 0x4E841C0);
    fn.create = named("ActorCreateRequest", 0x372A70);
    fn.actor_mgr = named("ActorCreateMgrPtr", 0x4E91888);
    fn.tree_mgr = named("ActorTreeMgrPtr", 0x4E90D90);
    fn.world = kae_sym("WorldMgrPtr");
    fn.world_state = kae_field("WorldMgr.state"); fn.time_slot = kae_field("WorldState.time_slot");
    if (!fn.fade_effect || !fn.fade_sound || !fn.pools || !fn.strides) fn.emit = 0;
    real.usable = fn.emit && fn.create && fn.actor_mgr && fn.tree_mgr;
    real.h[0] = real.h[1] = NOTHING;
    if (!fn.emit) web_log("webs: the game's effects and sounds by name aren't known on this version: no dust");
    else if (kae_on_player_move(link_update, 0, 10)) { fn.emit = 0; real.usable = false; web_log("webs: no player event: no dust"); }
    if (!kae_has("event.view") || !kae_has("draw.rect") || kae_on_view(seen_from, 0, 100) || kae_on_draw(draw, 0, 0)) {
        web_log("webs: no camera or drawing from Core: webs stay invisible");
        return false;
    }
    ready = true;
    return true;
}
