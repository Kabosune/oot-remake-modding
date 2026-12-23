// SPDX-License-Identifier: GPL-3.0-only
// PC test and picture maker for Web Shooters' webs (strand.c). Core, the game and the world are small fakes.
//   host test              checks; exit code 1 if one fails
//   host frames <folder>   raw 1280 x 720 RGB pictures of the drawn web in a made-up world of boxes
#include <kaegae.h>
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../mods/web-shooters/src/web.h"

extern int web_opt_wrist, web_opt_aim, web_opt_real, web_opt_dust, web_opt_lag;
float web_strand_slack(float *rope, float distance, float dt);
void web_strand_shape(V3 a, V3 b, float slack, V3 *out, int n);
void web_thread_matrix(V3 a, V3 b, float m[12], float *length);
bool web_clip_near(V3 *a, V3 *b, float near);
bool web_clip_rect(float x0, float y0, float x1, float y1, float w, float h, float edge, float *t0, float *t1);
V3 web_elbow_guess(V3 feet, V3 up, V3 fwd, V3 hand, int left, float size);
V3 web_fan_point(uint32_t seed, int t, float k, V3 out);
void web_link_emit(const char *name, int kind, void *keep);
bool web_link_loop_alive(const void *keep);
void web_link_stop(void *keep);
bool web_link_can_emit(void);

static int failed, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { failed++; printf("FAIL %d: %s  ", __LINE__, #c); printf(__VA_ARGS__); printf("\n"); } } while (0)

enum { W = 1280, H = 720 };
static V3 v3(float x, float y, float z) { return (V3){ x, y, z }; }
static V3 add(V3 a, V3 b) { return v3(a.x + b.x, a.y + b.y, a.z + b.z); }
static V3 sub(V3 a, V3 b) { return v3(a.x - b.x, a.y - b.y, a.z - b.z); }
static V3 mul(V3 a, float k) { return v3(a.x * k, a.y * k, a.z * k); }
static float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static float len(V3 a) { return sqrtf(dot(a, a)); }
static V3 norm(V3 a) { return mul(a, 1 / len(a)); }
static V3 cross(V3 a, V3 b) { return v3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }

// ---------------------------------------------------------------- the made-up world

typedef struct { V3 lo, hi; } Box;
static Box boxes[8];
static int box_count, rays;

static bool ray_box(V3 o, V3 d, const Box *b, float *t, V3 *n) {
    float t0 = 0, t1 = 1e9f; int axis = -1; float sign = 0;
    const float *O = &o.x, *D = &d.x, *L = &b->lo.x, *U = &b->hi.x;
    for (int i = 0; i < 3; i++) {
        if (fabsf(D[i]) < 1e-9f) { if (O[i] < L[i] || O[i] > U[i]) return false; continue; }
        float a = (L[i] - O[i]) / D[i], c = (U[i] - O[i]) / D[i], s = -1;
        if (a > c) { float x = a; a = c; c = x; s = 1; }
        if (a > t0) { t0 = a; axis = i; sign = s; }
        if (c < t1) t1 = c;
        if (t0 > t1) return false;
    }
    if (axis < 0) return false;
    *t = t0; *n = v3(axis == 0 ? sign : 0, axis == 1 ? sign : 0, axis == 2 ? sign : 0);
    return true;
}

static bool trace(V3 o, V3 d, float far, float *best, V3 *n) {
    bool hit = false; *best = far;
    if (d.y < -1e-6f && -o.y / d.y < *best && o.y > 0) { *best = -o.y / d.y; *n = v3(0, 1, 0); hit = true; }
    for (int i = 0; i < box_count; i++) { float t; V3 m; if (ray_box(o, d, &boxes[i], &t, &m) && t < *best) { *best = t; *n = m; hit = true; } }
    return hit;
}

bool web_ray(V3 from, V3 to, int kind, WebHit *hit) {
    (void)kind; rays++;
    V3 d = sub(to, from), n = { 0 }; float t;
    if (!trace(from, d, 1, &t, &n)) return false;
    *hit = (WebHit){ .pos = add(from, mul(d, t)), .normal = n, .dist = t * len(d) };
    return true;
}
// the animation part: measured hands, and with -DWITH_ELBOW the elbows it may give one day
static bool have_hands; static V3 wrist[2], elbow_[2];
bool web_anim_hand(int hand, V3 *world) { *world = wrist[hand]; return have_hands; }
#ifdef WITH_ELBOW
bool web_anim_elbow(int hand, V3 *world) { *world = elbow_[hand]; return have_hands; }
#endif
static char last_log[256];
uint64_t web_ticks(void) { return 0; }
void web_spent(int account, uint64_t start) { (void)account; (void)start; }
void web_log(const char *fmt, ...) { va_list a; va_start(a, fmt); vsnprintf(last_log, sizeof last_log, fmt, a); va_end(a); }

// ---------------------------------------------------------------- Core and the game

static KaeViewFn on_view; static KaeDrawFn on_draw; static KaePlayerFn on_player;
static bool no_draw, no_symbols, menu;
static int day_seconds = 43200;
typedef struct { int x, y, w, h; uint32_t rgb; } Rect;
static Rect rects[20000]; static int rect_count;

static struct { const char *name; int kind; void *xlink; } emitted[64]; static int emit_count;
static char pool[2][16 * 0x200]; static char *pools[2] = { pool[0], pool[1] }; static uint64_t strides[2] = { 0x200, 0x200 };
static uint32_t ids; static int faded_effects, faded_sounds; static bool emit_fails;
typedef struct { int8_t pool, pad; int16_t index; uint32_t id; } Handle;
static void fake_emit(void *xlink, const char *const *name, void *handles, int kind) {
    emitted[emit_count % 64].name = *name; emitted[emit_count % 64].kind = kind; emitted[emit_count++ % 64].xlink = xlink;
    if (emit_fails) return;
    Handle *h = (Handle *)handles + kind; int at = (int)(++ids % 16);
    *h = (Handle){ (int8_t)kind, 0, (int16_t)at, ids }; memset(pool[kind] + at * 0x200, 0, 0x200); memcpy(pool[kind] + at * 0x200 + 0x20, &ids, 4);
}
static void end_event(Handle *h) { uint32_t z = 0; memcpy(pool[h->pool] + h->index * 0x200 + 0x20, &z, 4); }
static void fake_fade_effect(Handle *h) { faded_effects++; end_event(h); }
static void fake_fade_sound(Handle *h, int a) { (void)a; faded_sounds++; end_event(h); }

// a player and the thread actor: + 0x270 components, + 0x68 xlink, + 0x70 / 0x78 its users
typedef struct { char actor[0x400], comps[0x100], xlink[0x100]; } FakeActor;
static FakeActor link_, web_actor;
static void make_actor(FakeActor *a, const char *name) {
    char *c = a->comps, *x = a->xlink; int alive = 4;
    memcpy(a->actor + 0x270, &c, 8); memcpy(a->actor + 0x20, &name, 8); memcpy(a->actor + 0x2C, &alive, 4);
    memcpy(c + 0x68, &x, 8); memcpy(x + 0x70, &x, 8); memcpy(x + 0x78, &x, 8);
}
static void *nodes[2][5]; static char tree[0x40]; static void *tree_ptr = tree, *create_mgr = tree;
static int created; static V3 created_at; static char created_name[64];
static bool fake_create(void *mgr, const char *const *name, const void *arg, void *a, uint32_t b, void *c, void *d, void *e, bool f, uint32_t *r, void *g) {
    (void)mgr; (void)a; (void)b; (void)c; (void)d; (void)e; (void)f; (void)g;
    created++; memcpy(&created_at, arg, 12); snprintf(created_name, 64, "%s", *name); *r = 0; return true;
}
static int locks;
void _ZN2nn2os9LockMutexEPNS0_9MutexTypeE(void *m) { (void)m; locks++; }
void _ZN2nn2os11UnlockMutexEPNS0_9MutexTypeE(void *m) { (void)m; locks--; }

static int fake_slot(void *state) { (void)state; return day_seconds; }
static void *vtable[2] = { 0, (void *)fake_slot }; static void *state_[1] = { vtable }; static void *world_mgr[2] = { 0, state_ }; static void *world_ptr = world_mgr;

void *kae_sym(const char *n) {
    if (no_symbols) return 0;
    static const struct { const char *n; void *p; } all[] = {
        { "XLinkSearchAndEmit", (void *)fake_emit }, { "ELinkHandleFade", (void *)fake_fade_effect }, { "SLinkHandleFade", (void *)fake_fade_sound },
        { "XLinkEventPools", pools }, { "XLinkEventPoolStrides", strides }, { "ActorCreateRequest", (void *)fake_create },
        { "ActorCreateMgrPtr", &create_mgr }, { "ActorTreeMgrPtr", &tree_ptr }, { "WorldMgrPtr", &world_ptr } };
    for (unsigned i = 0; i < sizeof all / sizeof *all; i++) if (!strcmp(all[i].n, n)) return all[i].p;
    return 0;
}
int64_t kae_field(const char *n) { return no_symbols ? -1 : !strcmp(n, "WorldMgr.state") || !strcmp(n, "WorldState.time_slot") ? 8 : -1; }
uintptr_t kae_game_base(void) { return 0x1000; }
const char *kae_game_build(void) { return "33FA6C2C00000000000000000000000000000000"; }
int kae_readable(const void *p, size_t n) { (void)n; return p != 0; }
int kae_has(const char *f) { (void)f; return !no_draw; }
int kae_menu_open(void) { return menu; }
int kae_on_view(KaeViewFn f, void *u, int p) { (void)u; (void)p; on_view = f; return 0; }
int kae_on_draw(KaeDrawFn f, void *u, int p) { (void)u; (void)p; on_draw = f; return 0; }
int kae_on_player_move(KaePlayerFn f, void *u, int p) { (void)u; (void)p; on_player = f; return 0; }
void kae_draw_rect(int x, int y, int w, int h, uint32_t rgb) { if (rect_count < 20000) rects[rect_count++] = (Rect){ x, y, w, h, rgb }; }

// ---------------------------------------------------------------- frames

typedef struct { V3 eye, r, u, b; float fovy; } Cam;
static Cam look(V3 eye, V3 at, float fovy) {
    Cam c = { .eye = eye, .fovy = fovy }; c.b = norm(sub(eye, at)); c.r = norm(cross(v3(0, 1, 0), c.b)); c.u = cross(c.b, c.r); return c;
}
static bool project(const Cam *c, V3 p, float *x, float *y) {
    V3 d = sub(p, c->eye); float z = -dot(d, c->b), f = H / 2.0f / tanf(c->fovy / 2);
    *x = W / 2.0f + dot(d, c->r) / z * f; *y = H / 2.0f - dot(d, c->u) / z * f;
    return z > 0.05f;
}
static void view(const Cam *c) {
    KaeView v = { .size = sizeof v, .fovy = c->fovy, .aspect = (float)W / H };
    V3 row[3] = { c->r, c->u, c->b };
    for (int i = 0; i < 3; i++) { v.matrix[i * 4] = row[i].x; v.matrix[i * 4 + 1] = row[i].y; v.matrix[i * 4 + 2] = row[i].z; v.matrix[i * 4 + 3] = -dot(row[i], c->eye); }
    on_view(&v, 0);
}
static void picture(void) { rect_count = 0; KaeFrame f = { .width = W, .height = H }; on_draw(&f, 0); }
static void player(void) { KaePlayer p = { .actor = link_.actor }; on_player(&p, 0); }
static void frame(const WebOut *o, const V3 hand[2], const Cam *c) { web_strand_draw(o, hand); player(); view(c); picture(); }
static void frames(int n, WebOut *o, const V3 hand[2], const Cam *c) {
    for (int i = 0; i < n; i++) { frame(o, hand, c); for (int k = 0; k < 2; k++) o->strand[k].age += 1 / 30.0f; o->events = 0; }
}
static WebOut web(V3 from, V3 to, V3 normal) {
    WebOut o = { .mode = WEB_SWING, .clip = -1, .up = { 0, 1, 0 }, .pos = { 0, -50, 0 } };
    o.strand[0] = (WebStrand){ .on = true, .from = from, .to = to, .normal = normal }; return o;
}
static void nothing(const V3 hand[2], const Cam *c) { WebOut o = { .mode = WEB_OFF }; web_opt_real = 0; box_count = 0; frames(200, &o, hand, c); }

// ---------------------------------------------------------------- the checks

static bool covered(float x, float y, float slop) {
    for (int i = 0; i < rect_count; i++)
        if (x >= (float)rects[i].x - slop && x <= (float)(rects[i].x + rects[i].w) + slop && y >= (float)rects[i].y - slop && y <= (float)(rects[i].y + rects[i].h) + slop) return true;
    return false;
}

static void test_numbers(void) {
    V3 a = { 0, 0, -1 }, b = { 0, 2, 3 };
    CHECK(web_clip_near(&a, &b, 1) && fabsf(a.z - 1) < 1e-5f && fabsf(a.y - 1) < 1e-5f && b.z == 3, "%f %f", a.y, a.z);
    a = v3(0, 0, 3); b = v3(0, 2, -1);
    CHECK(web_clip_near(&a, &b, 1) && fabsf(b.z - 1) < 1e-5f && fabsf(b.y - 1) < 1e-5f, "%f %f", b.y, b.z);
    a = v3(0, 0, -3); b = v3(0, 0, 0.05f);
    CHECK(!web_clip_near(&a, &b, 0.08f), "both behind");
    float t0, t1;
    CHECK(web_clip_rect(-100, 50, 300, 50, 200, 100, 0, &t0, &t1) && fabsf(t0 - 0.25f) < 1e-5f && fabsf(t1 - 0.75f) < 1e-5f, "%f %f", t0, t1);
    CHECK(!web_clip_rect(-100, -50, 300, -50, 200, 100, 0, &t0, &t1), "above");
    CHECK(!web_clip_rect(-100, 90, 10, 210, 200, 100, 0, &t0, &t1), "past the corner");
    CHECK(web_clip_rect(10, 10, 20, 20, 200, 100, 0, &t0, &t1) && t0 == 0 && t1 == 1, "inside");

    V3 p[25]; float l = 0;
    web_strand_shape(v3(0, 0, 0), v3(20, 0, 0), 0, p, 25);
    CHECK(p[0].x == 0 && fabsf(p[24].x - 20) < 1e-4f, "ends");
    for (int i = 0; i < 25; i++) CHECK(fabsf(p[i].y) < 1e-5f && (!i || p[i].x > p[i - 1].x), "straight and in order %d", i);
    web_strand_shape(v3(0, 0, 0), v3(20, 0, 0), 0.5f, p, 25);
    for (int i = 0; i < 24; i++) l += len(sub(p[i + 1], p[i]));
    CHECK(fabsf(l - 20.5f) < 0.06f, "a slack web is as long as its rope: %f", l);
    float rope = 0;
    CHECK(web_strand_slack(&rope, 10, 0.033f) == 0 && rope == 10, "new");
    float s = web_strand_slack(&rope, 9.8f, 0.033f); CHECK(s > 0.05f && s < 0.2f, "%f", s);
    for (int i = 0; i < 60; i++) s = web_strand_slack(&rope, 9.8f, 0.033f);
    CHECK(s == 0, "wound in: %f", s);
    CHECK(web_strand_slack(&rope, 5, 0.001f) <= 0.2501f, "never more than a twentieth");

    float m[12];
    V3 ends[4] = { { 1, 2, 3 }, { 1, 9, 3 }, { 5, 2, -7 }, { 1, 2, 3 } };
    for (int i = 0; i < 4; i++) {
        web_thread_matrix(ends[0], ends[i], m, &l);
        V3 x = { m[0], m[4], m[8] }, y = { m[1], m[5], m[9] }, z = { m[2], m[6], m[10] };
        CHECK(fabsf(len(x) - 1) < 1e-3f && fabsf(len(y) - 1) < 1e-3f && fabsf(len(z) - 1) < 1e-3f && fabsf(dot(x, y)) < 1e-3f && fabsf(dot(y, z)) < 1e-3f, "square %d", i);
        CHECK(dot(cross(x, y), z) > 0.99f, "right handed %d", i);
        CHECK(len(sub(add(ends[0], mul(y, l)), ends[i])) < 1e-3f && m[3] == 1 && m[7] == 2 && m[11] == 3, "reaches the end %d", i);
    }
    for (int t = 0; t < 9; t++) {
        V3 n = norm(v3(1, 0.3f, 0.2f)), q = web_fan_point(5, t, 1, n), again = web_fan_point(5, t, 1, n);
        float r = len(sub(q, mul(n, dot(q, n))));
        CHECK(dot(q, n) > 0 && r > 0.3f && r < 0.95f && !memcmp(&q, &again, sizeof q), "fan %d: %f", t, r);
    }
}

static void test_picture(void) {
    V3 hand[2] = { { 0.3f, 1.4f, 0 }, { -0.3f, 1.4f, 0 } };
    Cam c = look(v3(2, 3, 6), v3(0, 4, -10), 0.873f);
    nothing(hand, &c);
    CHECK(rect_count == 0, "nothing when off: %d", rect_count);
    V3 to = { 3, 25, -40 };
    WebOut o = web(hand[0], to, v3(0, 0, 1));
    frames(8, &o, hand, &c);
    CHECK(rect_count > 20 && rect_count <= 1400, "%d rectangles", rect_count);
    int missed = 0, outside = 0;
    for (int i = 0; i <= 400; i++) {
        float x, y; V3 p = add(hand[0], mul(sub(to, hand[0]), i / 400.0f));
        if (project(&c, p, &x, &y) && x > 0 && x < W && y > 0 && y < H && !covered(x, y, 1.5f)) missed++;
    }
    CHECK(missed == 0, "the drawn web follows the true line: %d misses", missed);
    for (int i = 0; i < rect_count; i++) outside += rects[i].x + rects[i].w < -60 || rects[i].x > W + 60 || rects[i].y + rects[i].h < -60 || rects[i].y > H + 60;
    CHECK(outside == 0, "%d far outside", outside);

    // a moving camera: the web belongs to the camera web_opt_lag updates ago
    for (int lag = 0; lag < 3; lag++) {
        web_opt_lag = lag;
        Cam past[8];
        for (int i = 0; i < 8; i++) { past[i] = look(v3(2 + 0.5f * (float)i, 3, 6), v3((float)i, 4, -10), 0.873f); frame(&o, hand, &past[i]); }
        float x, y; project(&past[7 - lag], add(hand[0], mul(sub(to, hand[0]), 0.3f)), &x, &y);
        CHECK(covered(x, y, 2), "lag %d", lag);
        project(&past[7 - (lag ? 0 : 2)], add(hand[0], mul(sub(to, hand[0]), 0.3f)), &x, &y);
        CHECK(!covered(x, y, 2), "lag %d: only that camera", lag);
    }
    web_opt_lag = 1;

    // shooting out: at first only a part of the way
    nothing(hand, &c); o = web(hand[0], to, v3(0, 0, 1));
    frame(&o, hand, &c); frame(&o, hand, &c);
    float x, y; project(&c, add(hand[0], mul(sub(to, hand[0]), 0.9f)), &x, &y);
    CHECK(rect_count > 0 && !covered(x, y, 2), "still on its way");
    frames(6, &o, hand, &c);
    CHECK(covered(x, y, 2), "there");

    // a wall across the middle hides that part, and only that
    boxes[0] = (Box){ { -20, 0, -20 }, { 20, 60, -18 } }; box_count = 1; rays = 0;
    frames(1, &o, hand, &c); CHECK(rays <= 8, "%d rays a frame", rays);
    frames(14, &o, hand, &c);
    CHECK(!covered(x, y, 3), "hidden behind the wall");
    project(&c, add(hand[0], mul(sub(to, hand[0]), 0.2f)), &x, &y);
    CHECK(covered(x, y, 2), "seen in front of it");
    // on the wall's front face, z = -18, the web ends: 0.45 of the way
    project(&c, add(hand[0], mul(sub(to, hand[0]), 0.44f)), &x, &y); CHECK(covered(x, y, 4), "seen up to the wall");
    project(&c, add(hand[0], mul(sub(to, hand[0]), 0.47f)), &x, &y); CHECK(!covered(x, y, 2), "and no further");
    box_count = 0;

    // both hands: from between them
    frames(14, &o, hand, &c); o.strand[0].hand = 1; frames(3, &o, hand, &c);
    project(&c, mul(add(hand[0], hand[1]), 0.5f), &x, &y); CHECK(covered(x, y, 3), "from between the hands");
    o.strand[0].hand = 0;

    // let go: the free end is where the core has it, and it is gone in time
    WebOut l = { .mode = WEB_AIR }; l.strand[1] = o.strand[0]; l.strand[1].loose = true; l.strand[1].age = 0.2f; l.strand[1].from = v3(1, 8, -12);
    frame(&l, hand, &c); frame(&l, hand, &c);
    project(&c, l.strand[1].from, &x, &y); CHECK(covered(x, y, 3), "the core's free end");
    project(&c, hand[0], &x, &y); CHECK(!covered(x, y, 5), "off the hand");
    l.strand[1].age = 0.56f; frame(&l, hand, &c); frame(&l, hand, &c);
    CHECK(!covered(x, y, 5) && rect_count < 200, "gone, only the fan stays: %d", rect_count);

    // the camera inside the web, looking along it, behind it, and a broken position
    Cam odd[4] = { look(v3(0.31f, 1.5f, 0.02f), to, 0.873f), look(v3(0.3f, 1.4f, 0.01f), v3(0, 1.4f, 9), 0.873f), look(to, hand[0], 1.6f), look(v3(0, 60, -20), v3(0, 0, -20.5f), 0.4f) };
    for (int i = 0; i < 4; i++) {
        frames(6, &o, hand, &odd[i]);
        CHECK(rect_count <= 1400, "%d: %d", i, rect_count);
        for (int k = 0; k < rect_count; k++) CHECK(rects[k].w > 0 && rects[k].h > 0 && rects[k].w <= W + 400 && rects[k].h <= H + 400 && abs(rects[k].x) < 4000 && abs(rects[k].y) < 4000, "%d %d %d %d", rects[k].x, rects[k].y, rects[k].w, rects[k].h);
    }
    V3 bad[2] = { { NAN, 0, 0 }, { 0, INFINITY, 0 } };
    o.strand[0].to.x = NAN; frames(3, &o, bad, &c); CHECK(rect_count <= 1400, "NaN");
    nothing(hand, &c);

    // the aim marker
    o = (WebOut){ .mode = WEB_READY, .aim_ok = true, .aim = to };
    frames(3, &o, hand, &c); project(&c, to, &x, &y);
    CHECK(rect_count == 8 && covered(x, y, 9), "marker: %d", rect_count);
    web_opt_aim = 0; frames(3, &o, hand, &c); CHECK(rect_count == 0, "marker off"); web_opt_aim = 1;
    menu = true; frames(3, &o, hand, &c); CHECK(rect_count == 0, "not over Core's menu"); menu = false;
    // the game stops updating the camera: the webs go away
    for (int i = 0; i < 70; i++) picture();
    CHECK(rect_count == 0, "gone when the picture stands still");

    // day, evening and night
    uint32_t rgb[3]; int hour[3] = { 12, 18, 1 };
    for (int i = 0; i < 3; i++) {
        nothing(hand, &c); day_seconds = hour[i] * 3600; o = web(hand[0], to, v3(0, 0, 1)); frames(38, &o, hand, &c);
        rgb[i] = rects[rect_count / 2].rgb >> 8 & 255;
    }
    CHECK(rgb[0] > rgb[1] && rgb[1] > rgb[2] && rgb[2] > 40, "%u %u %u", rgb[0], rgb[1], rgb[2]);
    day_seconds = 43200; nothing(hand, &c);
}

static void bounds(int *x0, int *y0, int *x1, int *y1) {
    *x0 = *y0 = 1 << 20; *x1 = *y1 = -(1 << 20);
    for (int i = 0; i < rect_count; i++) {
        const Rect *r = &rects[i];
        if (r->x < *x0) *x0 = r->x; if (r->y < *y0) *y0 = r->y; if (r->x + r->w > *x1) *x1 = r->x + r->w; if (r->y + r->h > *y1) *y1 = r->y + r->h;
    }
}

static void test_cuffs(void) {
    V3 up = { 0, 1, 0 }, fwd = { 0, 0, -1 }, feet = { 0, 8, 0 };
    for (int i = 0; i < 200; i++) {          // any reachable hand: both bones keep their length
        float a = (float)i * 0.7f, h = (float)(i % 20) / 20 - 0.5f, size = i & 1 ? 1 : 0.62f, r = 0.12f + 0.4f * (float)(i % 7) / 7;
        V3 s = add(feet, v3((i & 2 ? -0.18f : 0.18f) * size, 1.271f * size, 0)), hand = add(s, mul(norm(v3(cosf(a), h * 2, sinf(a))), r * size));
        V3 e = web_elbow_guess(feet, up, fwd, hand, i >> 1 & 1, size);
        CHECK(fabsf(len(sub(e, hand)) - 0.305f * size) < 2e-3f && fabsf(len(sub(e, s)) - 0.237f * size) < 2e-3f, "arm %d: %f %f", i, len(sub(e, hand)), len(sub(e, s)));
    }
    Cam c = look(v3(0.6f, 9.8f, 3.5f), v3(0, 9.4f, -4), 0.873f);
    wrist[0] = v3(0.45f, 9.2f, -0.15f); wrist[1] = v3(-0.35f, 9.75f, -0.2f);     // one half down, one up
    for (int i = 0; i < 2; i++) elbow_[i] = web_elbow_guess(feet, up, fwd, wrist[i], i, 1);
    nothing(wrist, &c);
    WebOut o = { .mode = WEB_READY, .pos = feet, .fwd = fwd, .up = up };
    have_hands = true; frames(4, &o, wrist, &c); CHECK(rect_count == 0, "off by default");
    web_opt_wrist = 1; have_hands = false; frames(4, &o, wrist, &c); CHECK(rect_count == 0, "no measured hands: no cuffs");
    have_hands = true; rays = 0; frames(4, &o, wrist, &c); CHECK(rays == 4, "one ray a frame: %d", rays);
    CHECK(rect_count > 20 && rect_count <= 400, "two cuffs, %d rectangles", rect_count);
    printf("  two cuffs at 3.6 m: %d rectangles\n", rect_count);
    for (int i = 0; i < 2; i++) {
        float x, y; V3 at = add(wrist[i], mul(norm(sub(elbow_[i], wrist[i])), 0.11f)); project(&c, at, &x, &y);
        CHECK(covered(x, y, 1), "cuff %d is on the forearm", i);
        project(&c, elbow_[i], &x, &y); CHECK(!covered(x, y, 1), "and not at the elbow %d", i);
    }
    o.mode = WEB_OFF; frames(4, &o, wrist, &c); CHECK(rect_count == 0, "gone when taken off"); o.mode = WEB_READY;
    boxes[0] = (Box){ { -4, 0, 1 }, { 4, 20, 2 } }; box_count = 1; frames(5, &o, wrist, &c); CHECK(rect_count == 0, "behind a wall"); box_count = 0;
    // his body between the camera and his hands, and a fist held out to the camera
    V3 keep[2] = { wrist[0], wrist[1] }; Cam behind = look(v3(0, 9.3f, 4), v3(0, 9.3f, -4), 0.873f);
    wrist[0] = v3(0.05f, 9.2f, -0.35f); wrist[1] = v3(-0.05f, 9.1f, -0.35f); elbow_[0] = v3(0.3f, 9.05f, -0.15f); elbow_[1] = v3(-0.3f, 9.0f, -0.15f);
    frames(5, &o, wrist, &behind); CHECK(rect_count == 0, "in front of his chest, seen from behind: %d", rect_count);
    Cam front = look(v3(0.18f, 9.27f, -4), v3(0.18f, 9.27f, 0), 0.873f);
    wrist[0] = v3(0.18f, 9.27f, -0.54f); wrist[1] = v3(-0.18f, 9.27f, -0.54f); elbow_[0] = v3(0.18f, 9.27f, -0.235f); elbow_[1] = v3(-0.18f, 9.27f, -0.235f);
    frames(5, &o, wrist, &front); CHECK(rect_count == 0, "fists to the camera: %d", rect_count);
    // measured far from him, too close, broken
    wrist[0] = wrist[1] = v3(30, 9, 0); frames(5, &o, wrist, &c); CHECK(rect_count == 0, "hands that aren't his");
    wrist[0] = keep[0]; wrist[1] = keep[1]; o.pos = add(feet, v3(0, 0, -0.8f)); frame(&o, wrist, &c); frame(&o, wrist, &c); CHECK(rect_count > 20, "his place a frame later");
    o.pos = feet; for (int i = 0; i < 6; i++) { Cam near = look(add(wrist[0], v3(0.05f, 0.1f, 0.1f + 0.2f * (float)i)), wrist[0], 0.873f); frames(3, &o, wrist, &near); CHECK(rect_count <= 500, "close: %d", rect_count); }
    wrist[1].x = NAN; frames(4, &o, wrist, &c); CHECK(rect_count == 0, "NaN");
    wrist[1] = keep[1]; int x0, y0, x1, y1; frames(4, &o, wrist, &c); bounds(&x0, &y0, &x1, &y1); CHECK(x1 - x0 < 330 && y1 - y0 < 330, "%d x %d", x1 - x0, y1 - y0);
    // the webs are the same with and without
    static Rect was[2000]; web_opt_wrist = 0; nothing(wrist, &c); o = web(wrist[0], v3(3, 25, -40), v3(0, 0, 1)); o.pos = feet; o.fwd = fwd; frames(8, &o, wrist, &c);
    int n = rect_count; memcpy(was, rects, sizeof(Rect) * (size_t)n);
    web_opt_wrist = 1; frame(&o, wrist, &c); frame(&o, wrist, &c); int same = 0;
    for (int i = 0; i < n; i++) for (int k = 0; k < rect_count; k++) if (!memcmp(&was[i], &rects[k], sizeof(Rect))) { same++; break; }
    CHECK(same >= n * 95 / 100 && rect_count > n, "%d of %d", same, n);
    web_opt_wrist = 0; have_hands = false; nothing(wrist, &c);
}

static void test_game_side(void) {
    V3 hand[2] = { { 0.3f, 1.4f, 0 }, { -0.3f, 1.4f, 0 } };
    Cam c = look(v3(2, 3, 6), v3(0, 4, -10), 0.873f);
    CHECK(web_link_can_emit(), "found by name");
    nothing(hand, &c); emit_count = 0;
    WebOut o = { .mode = WEB_AIR, .events = WEB_EV_LAND | WEB_EV_HIT };
    frames(2, &o, hand, &c);
    CHECK(emit_count == 2 && !strcmp(emitted[0].name, "LandGround") && !strcmp(emitted[1].name, "WallHit") && emitted[0].kind == 0 && emitted[0].xlink == link_.xlink, "%d", emit_count);
    web_opt_dust = 0; o.events = WEB_EV_LAND; frames(1, &o, hand, &c); CHECK(emit_count == 2, "dust off"); web_opt_dust = 1;
    o.mode = WEB_SKID; emit_count = 0; frames(30, &o, hand, &c); CHECK(emit_count >= 4 && emit_count <= 6, "skid dust %d", emit_count);
    Handle keep[2] = { { 0, 0, -1, 0 }, { 0, 0, -1, 0 } };
    web_link_emit("Slide", 1, keep); player();
    CHECK(web_link_loop_alive(keep), "loop runs"); web_link_stop(keep);
    CHECK(faded_sounds == 1 && !web_link_loop_alive(keep), "loop stopped"); web_link_stop(keep); CHECK(faded_sounds == 1, "once");
    emit_count = 0; web_link_emit("Slide", 1, keep); web_link_stop(keep); player(); CHECK(emit_count == 0, "stopped before it began");

    // the real thread: asked for once, drawn webs until it is there, then the event gets the ends
    o = web(hand[0], v3(3, 25, -40), v3(0, 0, 1)); web_opt_real = 1;
    frames(5, &o, hand, &c);
    CHECK(created == 1 && !strcmp(created_name, "KaeGae_WebThread") && rect_count > 0 && locks == 0, "%d", created);
    make_actor(&web_actor, "KaeGae_WebThread"); make_actor(&link_, "Player");
    nodes[0][4] = link_.actor; nodes[0][1] = nodes[1]; nodes[1][4] = web_actor.actor;
    void *top = nodes[0]; memcpy(tree + 0x38, &top, 8);
    emit_count = 0; frames(4, &o, hand, &c);
    char *ev = pool[0] + (ids % 16) * 0x200; float l; memcpy(&l, ev + 0x13C, 4);
    CHECK(emit_count == 1 && !strcmp(emitted[0].name, "HangingWeb") && emitted[0].xlink == web_actor.xlink, "%d", emit_count);
    CHECK(fabsf(l - len(sub(o.strand[0].to, hand[0]))) < 1e-3f, "length %f", l);
    float at; memcpy(&at, ev + 0xE0 + 12, 4); CHECK(at == hand[0].x, "start %f", at);
    CHECK(rect_count < 200, "only the fan is drawn: %d", rect_count);
    faded_effects = 0; o.strand[0].on = false; frames(1, &o, hand, &c); CHECK(faded_effects == 1, "ended %d", faded_effects);
    // the actor is unloaded (another area): drawn again, and no crash on its old handle
    memset(tree + 0x38, 0, 8); o = web(hand[0], v3(3, 25, -40), v3(0, 0, 1)); frames(160, &o, hand, &c);
    CHECK(rect_count > 0 && created == 2, "asked again: %d", created);
    memcpy(tree + 0x38, &top, 8); emit_fails = true; frames(40, &o, hand, &c);
    CHECK(rect_count > 20 && strstr(last_log, "drawn webs instead"), "refused: %s", last_log);
    emit_fails = false; web_opt_real = 0; nothing(hand, &c);
}

static void test_soft_failure(void) {       // last: starts the module again without its helpers
    no_symbols = true;
    CHECK(web_strand_init() && !web_link_can_emit(), "webs without symbols");
    V3 hand[2] = { { 0.3f, 1.4f, 0 }, { -0.3f, 1.4f, 0 } }; Cam c = look(v3(2, 3, 6), v3(0, 4, -10), 0.873f);
    WebOut o = web(hand[0], v3(3, 25, -40), v3(0, 0, 1)); o.events = WEB_EV_LAND; web_opt_real = 1; emit_count = 0;
    frames(8, &o, hand, &c); CHECK(rect_count > 20 && emit_count == 0, "drawn, no dust");
    no_draw = true; CHECK(!web_strand_init(), "no drawing: says so");
}

// ---------------------------------------------------------------- pictures

static struct { V3 a, b; float r; } limbs[8]; static int limb_count;      // his arms, for pictures of the cuffs
static uint8_t pixels[H][W][3];
static void shot(const char *folder, const char *name, WebOut *o, const V3 hand[2], V3 feet, const Cam *c, int n) {
    frames(n, o, hand, c);
    float light = day_seconds > 5 * 3600 && day_seconds < 19 * 3600 ? 1 : 0.22f, f = H / 2.0f / tanf(c->fovy / 2);
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
        V3 d = add(add(mul(c->r, ((float)x + 0.5f - W / 2.0f) / f), mul(c->u, (H / 2.0f - (float)y - 0.5f) / f)), mul(c->b, -1)), nn = { 0 }; float t;
        V3 sky = light > 0.5f ? v3(120, 165, 215) : v3(16, 22, 44), col = sky;
        if (trace(c->eye, d, 400, &t, &nn)) {
            V3 p = add(c->eye, mul(d, t)); int tile = ((int)floorf(p.x / 2 + 0.01f) + (int)floorf(p.y / 2 + 0.01f) + (int)floorf(p.z / 2 + 0.01f)) & 1;
            float lit = (0.55f + 0.35f * nn.y + 0.12f * nn.x + 0.1f * nn.z) * light * (tile ? 1 : 0.88f);
            col = nn.y > 0.5f ? v3(110 * lit, 150 * lit, 80 * lit) : v3(190 * lit, 170 * lit, 145 * lit);
            float fog = t / (t + 180); col = add(mul(col, 1 - fog), mul(sky, fog));
        }
        // Link: a dark capsule, 1.5 m high
        for (int k = 0; k < 8; k++) { V3 q = sub(add(feet, v3(0, 0.2f + 0.16f * (float)k, 0)), c->eye); float at = dot(q, d) / dot(d, d); if (at > 0 && len(sub(q, mul(d, at))) < 0.17f) col = mul(v3(50, 100, 50), light); }
        float nearest = 1e9f;
        V3 chest = sub(v3(0, 1, 0), c->eye);
        bool near_him = limb_count && len(sub(chest, mul(d, dot(chest, d) / dot(d, d)))) < 1.2f;
        for (int i = 0; near_him && i < limb_count; i++) for (int k = 0; k <= 24; k++) {
            V3 p = add(limbs[i].a, mul(sub(limbs[i].b, limbs[i].a), (float)k / 24)), q = sub(p, c->eye); float at = dot(q, d) / dot(d, d), off = len(sub(q, mul(d, at)));
            if (at > 0 && at < nearest && off < limbs[i].r) { nearest = at; float s = (0.6f + 0.4f * sqrtf(1 - off * off / limbs[i].r / limbs[i].r)) * light; col = i & 1 ? v3(215 * s, 170 * s, 135 * s) : v3(60 * s, 120 * s, 60 * s); }
        }
        pixels[y][x][0] = (uint8_t)col.x; pixels[y][x][1] = (uint8_t)col.y; pixels[y][x][2] = (uint8_t)col.z;
    }
    for (int i = 0; i < rect_count; i++) for (int y = rects[i].y; y < rects[i].y + rects[i].h; y++) for (int x = rects[i].x; x < rects[i].x + rects[i].w; x++)
        if (x >= 0 && y >= 0 && x < W && y < H) { pixels[y][x][0] = rects[i].rgb >> 16; pixels[y][x][1] = rects[i].rgb >> 8 & 255; pixels[y][x][2] = rects[i].rgb & 255; }
    char path[600]; snprintf(path, sizeof path, "%s/%s.rgb", folder, name);
    FILE *out = fopen(path, "wb"); if (!out) { printf("can't write %s\n", path); exit(1); }
    fwrite(pixels, 1, sizeof pixels, out); fclose(out); printf("%s: %d rectangles\n", name, rect_count);
}

static void pictures(const char *folder) {
    V3 feet = { 0, 8, 0 }, hand[2] = { { 0.35f, 9.6f, -0.2f }, { -0.35f, 9.6f, -0.2f } };
    Cam c = look(v3(1.2f, 9.6f, 4.5f), v3(1, 11.5f, -10), 0.873f), side = look(v3(16, 12, -8), v3(0, 14, -14), 0.873f), close = look(v3(4, 25, -16), v3(3, 24, -23), 0.873f);
    V3 wall = { 3, 24, -22.99f }, n = { 0, 0, 1 };
#define WORLD() do { nothing(hand, &c); boxes[0] = (Box){ { -9, 0, -34 }, { 6, 30, -23 } }; boxes[1] = (Box){ { 9, 0, -40 }, { 22, 40, -20 } }; boxes[2] = (Box){ { -40, 0, -110 }, { 40, 60, -90 } }; box_count = 3; } while (0)
    WebOut o; for (int night = 0; night < 2; night++) {
        day_seconds = night ? 3600 : 43200;
        WORLD(); o = web(hand[0], wall, n); shot(folder, night ? "swing-night" : "swing-day", &o, hand, feet, &c, 12);
        WORLD(); o = web(hand[0], v3(7, 48, -90), n); shot(folder, night ? "far-night" : "far-day", &o, hand, feet, &c, 12);
    }
    day_seconds = 43200;
    WORLD(); o = web(hand[0], wall, n); shot(folder, "shooting", &o, hand, feet, &c, 2);
    WORLD(); o = web(hand[0], wall, n); shot(folder, "fan", &o, hand, feet, &close, 12);
    WORLD(); o = web(hand[0], wall, n); shot(folder, "side", &o, hand, feet, &side, 12);
    V3 away[2] = { add(hand[0], v3(0, -3, 3)), hand[1] }; frames(10, &o, away, &side); shot(folder, "slack", &o, hand, feet, &side, 1);
    WORLD(); boxes[3] = (Box){ { -3, 0, -12 }, { 5, 17, -10 } }; box_count = 4; o = web(hand[0], wall, n); shot(folder, "behind", &o, hand, feet, &side, 20);
    WORLD(); o = web(hand[0], wall, n); frames(12, &o, hand, &side); o.mode = WEB_AIR; o.strand[1] = o.strand[0]; o.strand[0].on = false; o.strand[1].loose = true; o.strand[1].age = 0;
    for (int i = 0; i < 9; i++) {           // as swing.c moves it
        float t = o.strand[1].age, k = t / 0.55f; V3 e = add(hand[0], v3(0, -8 * t * t, 0));
        o.strand[1].from = add(wall, mul(sub(e, wall), 1 - k * k)); if (i < 8) frames(1, &o, hand, &side);
    }
    shot(folder, "loose", &o, hand, feet, &side, 1);
    WORLD(); o = (WebOut){ .mode = WEB_READY, .aim_ok = true, .aim = wall }; shot(folder, "aim", &o, hand, feet, &c, 3);
}

// His arms as they are, the cuffs where the mod puts them. swing: how far round the shoulder-hand line the true elbow is from the
// guess; late: metres his model has moved on since his hands were measured.
static void arms(const char *folder, const char *name, V3 r, V3 l, float size, float swing, float late, V3 eye, bool night) {
    V3 up = { 0, 1, 0 }, fwd = { 0, 0, -1 }, feet = { 0, 0, 0 }, truth[2] = { r, l }; Cam c = look(eye, v3(0, 1.1f * size, -0.1f), 0.6f);
    nothing(truth, &c); day_seconds = night ? 3600 : 43200; web_opt_wrist = 1; have_hands = true; limb_count = 0;
    for (int i = 0; i < 2; i++) {
        V3 s = v3(i ? -0.18f * size : 0.18f * size, 1.271f * size, 0), e = web_elbow_guess(feet, up, fwd, truth[i], i, size), ax = norm(sub(truth[i], s)), w = sub(e, s);
        e = add(s, add(add(mul(w, cosf(swing)), mul(cross(ax, w), sinf(swing))), mul(ax, dot(ax, w) * (1 - cosf(swing)))));
        elbow_[i] = e; wrist[i] = add(truth[i], v3(0, 0, late));
        V3 hand = add(truth[i], mul(norm(sub(truth[i], e)), 0.05f * size));
        limbs[limb_count].a = s; limbs[limb_count].b = e; limbs[limb_count++].r = 0.055f * size;
        limbs[limb_count].a = e; limbs[limb_count].b = hand; limbs[limb_count++].r = 0.046f * size;
    }
    limbs[limb_count].a = v3(0, 0.85f * size, 0); limbs[limb_count].b = v3(0, 1.2f * size, 0); limbs[limb_count].r = 0.16f * size; limb_count += 2;
    limbs[limb_count - 1] = limbs[limb_count - 2]; limbs[limb_count - 1].a = limbs[limb_count - 1].b = v3(0, 1.52f * size, 0); limbs[limb_count - 1].r = 0.13f * size;
    WebOut o = { .mode = WEB_READY, .pos = feet, .fwd = fwd, .up = up };
    shot(folder, name, &o, wrist, v3(0, -9, 0), &c, 6);
    limb_count = 0; web_opt_wrist = 0; have_hands = false; day_seconds = 43200;
}

int main(int argc, char **argv) {
    make_actor(&link_, "Player"); make_actor(&web_actor, "KaeGae_WebThread");
    if (!web_strand_init()) { printf("init failed: %s\n", last_log); return 1; }
    if (argc == 3 && !strcmp(argv[1], "frames")) { pictures(argv[2]);
        V3 back = { 0.5f, 1.8f, 3.2f }, side = { 2.6f, 1.6f, 1.2f }, ahead = { 1, 1.5f, -2.6f };
        arms(argv[2], "cuff-back", v3(0.45f, 1.25f, -0.2f), v3(-0.35f, 1.6f, -0.15f), 1, 0, 0, back, false);
        arms(argv[2], "cuff-side", v3(0.3f, 0.95f, -0.3f), v3(-0.25f, 1.6f, -0.25f), 1, 0, 0, side, false);
        arms(argv[2], "cuff-ahead", v3(0.35f, 1.0f, -0.25f), v3(-0.4f, 1.55f, -0.1f), 1, 0, 0, ahead, false);
        arms(argv[2], "cuff-child-night", v3(0.25f, 0.55f, -0.1f), v3(-0.2f, 1.0f, -0.1f), 0.62f, 0, 0, back, true);
        arms(argv[2], "cuff-elbow-off", v3(0.45f, 1.25f, -0.2f), v3(-0.35f, 1.6f, -0.15f), 1, 0.9f, 0, back, false);
        arms(argv[2], "cuff-late", v3(0.45f, 1.25f, -0.2f), v3(-0.35f, 1.6f, -0.15f), 1, 0, 0.3f, side, false);
        return 0; }
    test_numbers(); test_picture(); test_cuffs(); test_game_side(); test_soft_failure();
    printf("webs: %d checks, %d failed\n", checks, failed);
    return failed != 0;
}
