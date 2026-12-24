// SPDX-License-Identifier: GPL-3.0-only
// The real anim.c on a PC, with a stand-in for the game's model unit. test_anim.py drives it.
#include "../../mods/web-shooters/src/anim.c"

#include <stdarg.h>
#if defined(BARE)                       // built for the console's processor, run in Unicorn: no C library there
void *memset(void *d, int v, size_t n) { for (volatile char *p = d; n--;) *p++ = (char)v; return d; }
void *memcpy(void *d, const void *s, size_t n) { const char *q = s; for (volatile char *p = d; n--;) *p++ = *q++; return d; }
static int strcmp(const char *a, const char *b) { while (*a && *a == *b) a++, b++; return *a - *b; }
static char *strcpy(char *d, const char *s) { memcpy(d, s, __builtin_strlen(s) + 1); return d; }
size_t strlen(const char *s) { size_t n = 0; while (s[n]) n++; return n; }
static char *strdup(const char *s) { static char pool[1 << 16]; static size_t used; char *d = pool + used; used += strlen(s) + 1; return strcpy(d, s); }
#define snprintf(d, n, f, s) strcpy(d, s)
#define vsnprintf(d, n, f, a) strcpy(d, f)
#else
#include <stdio.h>
#include <string.h>
#endif
#if defined(_WIN32)
#define API __declspec(dllexport)
#else
#define API __attribute__((visibility("default")))
#endif

static uint64_t test_tick;
uint64_t web_ticks(void) { return test_tick; }
float web_seconds(uint64_t ticks) { return (float)ticks / 31250000.f; }
void web_spent(int account, uint64_t start) { (void)account; (void)start; }
enum { MAX_BONES = 128 };
typedef struct { uintptr_t *table; char pad[0x40]; void *ignores_root; char pad2[0x100]; int bones; const char *name[MAX_BONES]; int parent[MAX_BONES]; Mtx local[MAX_BONES], world[MAX_BONES]; } Unit;
_Static_assert(offsetof(Unit, ignores_root) == 0x48, "field");

static int fake_find(void *u, const char *const *name) {
    Unit *x = u;
    for (int i = 0; i < x->bones; i++) if (!strcmp(x->name[i], *name)) return i;
    return -1;
}
static void fake_set(void *u, const Mtx *m, int b) { ((Unit *)u)->local[b] = *m; }
static void fake_get(void *u, Mtx *m, V3 *s, int b) { *m = ((Unit *)u)->local[b]; *s = (V3){ 1, 1, 1 }; }
static void fake_world(void *u, Mtx *m, int b) { *m = ((Unit *)u)->world[b]; }
static Mtx times(const Mtx *a, const Mtx *b) {
    Mtx r;
    for (int i = 0; i < 3; i++) for (int k = 0; k < 4; k++) r.m[i][k] = a->m[i][0] * b->m[0][k] + a->m[i][1] * b->m[1][k] + a->m[i][2] * b->m[2][k] + (k == 3 ? a->m[i][3] : 0);
    return r;
}
static void fake_calc(void *u, const Mtx *root, const V3 *s) {
    Unit *x = u;
    Mtx r = *root;
    for (int i = 0; i < 3; i++) for (int k = 0; k < 3; k++) r.m[i][k] *= k == 0 ? s->x : k == 1 ? s->y : s->z;
    for (int b = 0; b < x->bones; b++) x->world[b] = times(x->parent[b] < 0 ? &r : &x->world[x->parent[b]], &x->local[b]);
}

static uintptr_t game_table[TABLE_BYTES / 8 + 2], wrong_table[TABLE_BYTES / 8 + 2];
static Unit units[3];
static struct { void *unit; } entry[1];
static void *entries[1] = { entry };
static struct { char pad[0x20]; int count; int zero; void **units; } gsys = { .count = 1, .units = entries };
static struct { char pad[0x18]; void *gsys; } component = { .gsys = &gsys };
static struct { void *zero; void *component; } components = { 0, &component };
static struct { char pad[0x270]; void *components; } actor = { .components = &components };
static char last_log[256];
static int asked;
static char asked_for[64];

const char *kae_game_version(void) { return "1.1.1"; }
uintptr_t kae_game_base(void) { return 0x1000; }
int64_t kae_field(const char *n) { return strcmp(n, "Actor.components") ? -1 : 0x270; }
int kae_readable(const void *p, size_t n) { (void)n; return p != 0 && (uintptr_t)p > 0xFFFF; }
static void fake_play(void *r) { asked++; snprintf(asked_for, sizeof asked_for, "%s", *(const char **)((char *)r + 8)); }
void *kae_sym(const char *n) { return strcmp(n, "AsPlay") ? 0 : (void *)fake_play; }
void web_log(const char *f, ...) { va_list a; va_start(a, f); vsnprintf(last_log, sizeof last_log, f, a); va_end(a); }

API int t_init(void) {
    int ok = web_anim_init();
    // web_anim_init works out the game's addresses; here they are the stand-ins'
    find_bone = fake_find, set_local = fake_set, get_local = fake_get, get_world = fake_world, game_calc = fake_calc;
    want[0] = (uintptr_t)fake_find, want[1] = (uintptr_t)fake_set, want[2] = (uintptr_t)fake_get, want[3] = (uintptr_t)fake_world, want[4] = (uintptr_t)fake_calc;
    uintptr_t *t = game_table + 2;
    t[SLOT_FIND / 8] = want[0], t[SLOT_SET_LOCAL / 8] = want[1], t[SLOT_GET_LOCAL / 8] = want[2], t[SLOT_GET_WORLD / 8] = want[3], t[SLOT_CALC / 8] = want[4];
    memcpy(wrong_table, game_table, sizeof game_table);
    (wrong_table + 2)[SLOT_SET_LOCAL / 8] = (uintptr_t)fake_get;      // a class this mod doesn't know
    return ok;
}
API void t_bone(int unit, int bone, const char *name, int parent) {
    Unit *u = &units[unit];
    u->name[bone] = strdup(name), u->parent[bone] = parent;
    if (u->bones <= bone) u->bones = bone + 1;
}
API void t_use(int unit, int right_table) { units[unit].table = right_table ? game_table + 2 : wrong_table + 2; entry[0].unit = &units[unit]; }
API void t_local(int unit, const float *m) { memcpy(units[unit].local, m, sizeof(Mtx) * units[unit].bones); }      // the game's animation of this frame
API void t_get(int unit, float *local, float *world) { memcpy(local, units[unit].local, sizeof(Mtx) * units[unit].bones); memcpy(world, units[unit].world, sizeof(Mtx) * units[unit].bones); }
API void t_calc(int unit, const float *root, float size) { V3 s = { size, size, size }; ((CalcFn)units[unit].table[SLOT_CALC / 8])(&units[unit], (const Mtx *)root, &s); }
static uint32_t say_events; static V3 say_vel;            // for the next t_apply only
API void t_say(uint32_t events, float down) { say_events = events, say_vel = (V3){ 0, -down, 0 }; }
API void t_apply(float dt, int clip, float phase, float time, float blend, int loop, int holds, const float *fwd, const float *up, int strand, int hand, const float *to) {
    WebOut o;
    memset(&o, 0, sizeof o);
    o.events = say_events, o.vel = say_vel, say_events = 0, say_vel = (V3){ 0, 0, 0 };
    o.mode = WEB_SWING, o.holds_link = holds, o.clip = clip, o.clip_phase = phase, o.clip_time = time, o.clip_blend = blend, o.clip_loop = loop;
    memcpy(&o.fwd, fwd, 12), memcpy(&o.up, up, 12);
    o.strand[0].on = strand, o.strand[0].hand = hand;
    memcpy(&o.strand[0].to, to, 12);
    test_tick += (uint64_t)(dt * 31250000.f + .5f);
    web_anim_apply((uint64_t)(uintptr_t)&actor, &o);
}
API void t_minimal(int on) { web_anim_minimal(on); }
API void t_camera(const float *at) { V3 c; memcpy(&c, at, 12); web_anim_camera(c); }
API int t_hand(int hand, float *at) { return web_anim_hand(hand, (V3 *)at); }
API int t_elbow(int hand, float *at) { return web_anim_elbow(hand, (V3 *)at); }
API int t_state(void) { return way; }
API int t_asked(char *out) { strcpy(out, asked_for); return asked; }
API int t_clip(const char *name, float *seconds, int *loops, int *keys) {
    static const struct { const char *n; float s; int l; } C[] = {
#define X(id, seconds, loops) { #id, seconds, loops },
        WEB_CLIPS(X)
#undef X
    };
    _Static_assert(LEN(C) == WEB_CLIP_COUNT, "count");
    for (int i = 0; i < LEN(C); i++) if (!strcmp(C[i].n, name)) { *seconds = C[i].s, *loops = web_anim_clip[i].loops == C[i].l ? C[i].l : -1, *keys = web_anim_clip[i].keys; return i; }
    return -1;
}
