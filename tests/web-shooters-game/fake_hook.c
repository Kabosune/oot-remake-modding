// Stand-ins for the game's side of the hookshot look (mods/web-shooters/src/hookshot.c), for tests/test_web_shooters_game.py: making
// an actor by request, the game's links and references to it, and the two models with their real bone names. The test puts jumps to
// these where the real ones sit in main. Field offsets are the real ones.
#include <stdint.h>

typedef struct { float m[12]; } Mtx;
enum { MAX_BONES = 128, ACTORS = 48, UNIT = 0x200 };
typedef struct {
    int bones, parent[MAX_BONES];
    char name[MAX_BONES][24];
    Mtx local[MAX_BONES], world[MAX_BONES];
} Skeleton;
typedef struct {
    uint64_t actor[0x500 / 8], comps[0x100 / 8], xlink[0x100 / 8], model[8], gsys[8], unit[UNIT / 8];
    void *units[1], *entry[1];
    int state, refs, chain, id;               // state: 0 gone, 4 alive
    float at[3];
    uint8_t shown[MAX_BONES];
    Skeleton sk;
    // two materials of 0x80 bytes and what they were made from: a texture matrix hides the chain until its 5th number is .5
    uint64_t materials[2][0x80 / 8], made[2][0x20 / 8], info[1], shading[0x28 / 8], params[2][3];
    float values[2][12];
    uint32_t told;                            // times the game was told of a change: a bit for each material and number
} Actor;
typedef struct { uint32_t state; Actor *actor; } Request;
typedef struct { Actor *actor; uint8_t counted; } Ref;
typedef struct { Actor *actor; void *b; int32_t slot; uint32_t id; } Link;

Actor hook_actors[ACTORS];
Request hook_requests[64];
uint32_t hook_asked, hook_made, hook_deleted, hook_bad, hook_ids, hook_sounds, hook_shows, hook_cancelled;
uint32_t hook_stuck;                                                // requests end as called off by somebody: neither done nor failed
uint32_t hook_fail, hook_refuse, hook_slow = 5;                    // fail: requests end badly; refuse: not even a request; slow: looks until it is done
const char *hook_sound[64];
extern char hook_unit_table[];                                      // set by the test's linker script: main's ModelUnit table

static int same(const char *a, const char *b) { while (*a && *a == *b) a++, b++; return *a == *b; }

static int bone(Skeleton *s, const char *name, int number, int parent, float x) {
    int i = s->bones++, n = 0;
    for (; name[n]; n++) s->name[i][n] = name[n];
    if (number >= 0) s->name[i][n] = (char)('0' + number / 10), s->name[i][n + 1] = (char)('0' + number % 10), n += 2;
    s->name[i][n] = 0;
    s->parent[i] = parent;
    s->local[i] = (Mtx){ { 1, 0, 0, x, 0, 1, 0, 0, 0, 0, 1, 0 } };
    return i;
}

static void build(Actor *a) {
    for (uint32_t i = 0; i < sizeof *a; i++) ((volatile char *)a)[i] = 0;
}
static Actor *make(const char *name) {
    for (int i = 0; i < ACTORS; i++) {
        Actor *a = &hook_actors[i];
        if (a->id) continue;                                        // never the same memory twice: an old pointer must show
        build(a);
        a->id = (int)++hook_ids, a->state = 4, a->chain = same(name, "Dm_Shootable_HookLong");
        Skeleton *s = &a->sk;
        int root = bone(s, "Root", -1, -1, 0), up = bone(s, "Skl_Root", -1, root, 0);
        if (a->chain) {
            s->local[up] = (Mtx){ { 0, 0, 1, 0, 0, 1, 0, 0, -1, 0, 0, 0 } };
            bone(s, "Head", -1, up, 0);
            int last = up;
            for (int k = 0; k < 60; k++) last = bone(s, "MainLine_", k, last, 0.38333f);
        } else bone(s, "Tip_HookShot", -1, root, -.335f);
        for (int k = 0; k < MAX_BONES; k++) a->shown[k] = 1;
        ((int *)a->actor)[0x2C / 4] = 4;
        a->actor[0x270 / 8] = (uint64_t)a->comps, a->comps[1] = (uint64_t)a->model, a->comps[0x68 / 8] = a->chain ? (uint64_t)a->xlink : 0;
        a->xlink[0x78 / 8] = 1;
        a->model[3] = (uint64_t)a->gsys, a->gsys[4] = 1, a->gsys[5] = (uint64_t)a->units, a->units[0] = a->entry, a->entry[0] = a->unit;
        a->unit[0] = (uint64_t)hook_unit_table, a->unit[0xD8 / 8] = a->unit[0xF8 / 8] = (uint64_t)s;
        if (a->chain) {
            static const struct { uint16_t length; char text[24]; } names[] = { { 7, "Mt_Body" }, { 20, "Mt_Chain_Transparent" }, { 11, "ns_tex_mtx1" }, { 11, "ns_tex_mtx0" } };
            ((uint16_t *)a->unit)[0xF6 / 2] = 2, a->unit[0x108 / 8] = (uint64_t)a->materials;
            a->info[0] = (uint64_t)a->shading, a->shading[0x20 / 8] = (uint64_t)a->params;
            for (int k = 0; k < 2; k++) {
                a->params[k][1] = (uint64_t)&names[2 + k], a->params[k][2] = (uint64_t)(24 * k) | 30u << 16;
                a->made[k][1] = (uint64_t)&names[k], a->made[k][2] = (uint64_t)a->info;
                a->materials[k][0] = (uint64_t)a->made[k], a->materials[k][5] = 2, a->materials[k][0x48 / 8] = (uint64_t)a->values[k];
                for (int m = 0; m < 2; m++) a->values[k][6 * m + 1] = a->values[k][6 * m + 2] = 1;
            }
        }
        hook_made++;
        return a;
    }
    hook_bad++;
    return 0;
}

int hook_create(void *mgr, const char *const *name, const char *arg, Request **handle, uint32_t w4) {
    if (!mgr || w4 != 1 || *handle || *(uint8_t *)(arg + 0x98) != 3) hook_bad++;
    if (!same(*name, "Dm_Shootable_HookLong") && !same(*name, "Dm_Weapon_Range_Longshot")) hook_bad++;
    hook_asked++;
    if (hook_refuse) return 0;
    Request *r = &hook_requests[(hook_asked - 1) % 64];
    r->state = hook_stuck ? 5000 : 1, r->actor = hook_fail || hook_stuck ? 0 : make(*name);
    *handle = r;
    return 1;
}
static uint32_t step(Request *r) {
    if (r->state < 100 && ++r->state > hook_slow) r->state = 100;
    return r->state;
}
int hook_done(Request **h) { return *h && step(*h) == 100 && (*h)->actor; }
int hook_failed(Request **h) { return *h && (*h)->state == 100 && !(*h)->actor; }
int hook_cancel(Request **h, uint32_t how) {
    if (!*h || how != 1) hook_bad++;
    hook_cancelled++, *h = 0;
    return 1;
}
void hook_drop(Request **h) { *h = 0; }
void hook_to_link(Request **h, Link *l) {
    if (l->slot != -1 || !(*h)->actor) hook_bad++;
    l->actor = (*h)->actor, l->id = (uint32_t)(*h)->actor->id, l->slot = 0, *h = 0;
}
// over 16 bytes, so it goes back through x8, as the real one's answer does
typedef struct { Actor *actor; uint8_t counted, pad[7]; uint64_t more; } BigRef;
BigRef hook_acquire(Link *l) {
    if (l->slot == -1 || !l->actor || l->actor->id != (int)l->id || l->actor->state != 4) return (BigRef){ 0 };
    l->actor->refs++;
    return (BigRef){ .actor = l->actor, .counted = 1 };
}
void hook_release(Ref *r) {
    if (r->actor && r->counted == 1 && --r->actor->refs < 0) hook_bad++;
    r->actor = 0, r->counted = 0;
}
void hook_unlink(Link *l) { l->slot = -1; }
void hook_remove(Ref *r, int how) {
    if (!r->actor || how) hook_bad++;
    else r->actor->state = 0, hook_deleted++;
}
void hook_transform(Actor *a, const Mtx *m, int how) {
    if (a->state != 4 || how) hook_bad++;
    for (int i = 0; i < 3; i++) a->at[i] = m->m[i * 4 + 3];
}
void hook_show(void *unit, int bone, int on) {
    Actor *a = (Actor *)((char *)unit - __builtin_offsetof(Actor, unit));
    if (a->state != 4 || bone < 0 || bone >= a->sk.bones) hook_bad++;
    a->shown[bone] = (uint8_t)on, hook_shows++;
}
void hook_set_int(void *unit, int material, int param, int value) {
    Actor *a = (Actor *)((char *)unit - __builtin_offsetof(Actor, unit));
    if (a->state != 4 || !a->chain || material < 0 || material > 1 || param < 0 || param > 1) { hook_bad++; return; }
    *(int *)&a->values[material][6 * param] = value, a->told |= 1u << (material * 2 + param);
}
typedef struct { int8_t pool, pad; int16_t index; uint32_t id; } Handle;
void hook_emit(void *xlink, const char *const *name, Handle *handles, int kind) {
    (void)xlink;
    if (kind == 1) hook_sound[hook_sounds++ % 64] = *name;
    handles[kind] = (Handle){ (int8_t)kind, 0, 1, 1 };
}
uint32_t hook_size = sizeof(Actor), hook_at_unit = __builtin_offsetof(Actor, unit), hook_at_state = __builtin_offsetof(Actor, state),
         hook_at_shown = __builtin_offsetof(Actor, shown), hook_at_sk = __builtin_offsetof(Actor, sk), hook_at_values = __builtin_offsetof(Actor, values),
         hook_at_told = __builtin_offsetof(Actor, told);
