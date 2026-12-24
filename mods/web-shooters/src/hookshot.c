// SPDX-License-Identifier: GPL-3.0-only
// Web Shooters: the "Hookshot" look. The swing is the same; what is shown is the game's own hookshot in Link's right hand and its
// chain, with the hook in what he swings from. Only a look: the hookshot isn't given to him, nothing of his items or the save is touched.
//
// The game has two actors that are nothing but these models, made for its cutscenes and known everywhere:
//   Dm_Weapon_Range_Longshot   the body (as made it shows the plain hookshot, with the hook in its muzzle)
//   Dm_Shootable_HookLong      the hook and 23 m of chain on 60 bones in a row, and the sounds of the chain
// We ask the game for one body and two chains (46 m; a web reaches 48 m, and beyond the 46 the links are spaced wider), keep them with
// Link, and hide them by their root bone until they are needed. Read from the files and main; see tools/README.md.
//
// Where they are drawn. Like Link's body in anim.c, each model gets a copy of its function table with "work out the world matrices"
// changed: ours puts the bones where the hand and the hook are, then calls the game's. It runs three times:
//   on player_move       with the hand where it is going to be (the last pose, moved along with him)
//   after Link's bones   with the hand where it really is
//   when the game does it for the model itself, before or after Link's
// so whatever the order is, the newest answer stays. Two threads never work on one model: the second one leaves it to the first.
//
// Safety. An actor is only reached through the game's own link to it, which goes empty when the actor goes, and is held by a
// reference meanwhile. If anything is missing or refused, web_hook_tick says no and the webs are drawn as always.
#include <kaegae.h>

#include "clips.h"
#include "game.h"
#include "wmath.h"

int web_opt_hookshot = 0;                // settings.c: 0 webs, 1 hookshot

#define SHOOT_TIME 0.09f                 // the webs' own
#define RETURN_SPEED 100.0f              // m/s, the game's (GameParameter of the hookshot)
#define LINGER 0.25f                     // s it stays in his hand after he is on his feet again
#define MUZZLE 0.335f                    // m from the grip to where the hook sits (bone Tip_HookShot)
#define HOOK 0.16f                       // m from the hook's root to a little behind its point: the rest sticks in the wall
#define LAP 1.5f                         // links the second chain begins inside the first
enum { LINKS = 60, SLOT_FIND = 0x40, SLOT_SET_LOCAL = 0x58, SLOT_GET_LOCAL = 0x68, SLOT_SHOW = 0x90, SLOT_SET_INT = 0x108, SLOT_CALC = 0x298, TABLE_BYTES = 0x330,
       UNIT_IGNORES_ROOT = 0x48, UNIT_MATERIAL_COUNT = 0xF6, UNIT_MATERIALS = 0x108, UNIT_MATERIAL_LIST = 0x110, MATERIAL_BYTES = 0x80, FAILS = 4 };
#define ASK_LIMIT 10.0f                  // s a request may take
#define REST 30.0f                       // s of webs after FAILS failures in a row, then it is tried again

typedef struct { float m[12]; } Mtx;     // the game's 3x4: rows, the 4th column is the place
typedef struct { void *actor; uint8_t counted, pad[7]; uint64_t more; } Ref;      // more: over 16 bytes, so it comes back through x8 as the game's does
typedef struct { void *a, *b; int32_t slot; uint32_t c; } Link;
_Static_assert(sizeof(Link) == 24, "the game's link to an actor");
typedef struct { float pos[3], rot[9], scale[3], pad; const char *instance; char rest[0x50]; uint8_t flags, tail[7]; } CreateArg;
_Static_assert(offsetof(CreateArg, instance) == 0x40 && offsetof(CreateArg, flags) == 0x98 && sizeof(CreateArg) == 0xA0, "create argument");

// ---------------------------------------------------------------- the game's functions (1.1.1 only; how they were found: tools/README.md)
static struct {
    bool (*create)(void *mgr, const char *const *name, const CreateArg *, void **handle, uint32_t, void *, void *, void *, bool, uint32_t *, void *);
    void **mgr;
    bool (*done)(void **handle);
    bool (*failed)(void **handle);
    void (*drop)(void **handle);
    bool (*cancel)(void **handle, uint32_t);
    void (*to_link)(void **handle, Link *);
    Ref (*acquire)(Link *);
    void (*release)(Ref *);
    void (*unlink)(Link *);
    void (*remove)(Ref *, int);
    void (*transform)(void *actor, const float m[12], bool);
    int (*find)(void *unit, const char *const *name);
    void (*set_local)(void *unit, const Mtx *, int bone);
    void (*get_local)(void *unit, Mtx *, V3 *scale, int bone);
    void (*show)(void *unit, int bone, bool);
    void (*set_int)(void *unit, int material, int param, int value);
    void (*calc)(void *unit, const Mtx *root, const V3 *scale);
    int64_t components;
} fn;

// ---------------------------------------------------------------- what is to be seen, for whichever thread works out a model
typedef struct {
    bool held;                           // the hookshot is in his hand
    float out;                           // how far the hook is on its way: 0 in the muzzle, 1 in the wall
    float aim;                           // 1: it points at the target, 0: along his forearm
    V3 target, at;                       // at: Link
    Mtx wrist; bool adult;               // where his wrist is going to be
    uint32_t seen;                       // the pose that was worked out from
} Show;
typedef struct { Mtx wrist; V3 root; bool adult; uint32_t count; } Posed;     // his right wrist, from his last pose
// Two rings, each with one writer, so two threads never write the same place: shows only on player_move, poses only with Link's model
static Show shows[4];
static Posed poses[4];
static int newest, last_pose;
static uint32_t quiet;                   // times his bones or the body were worked out since the last tick: the mod may have been switched off

static const Posed *posed(void) { return &poses[__atomic_load_n(&last_pose, __ATOMIC_ACQUIRE)]; }
static const Show *now(void) { return &shows[__atomic_load_n(&newest, __ATOMIC_ACQUIRE)]; }
static void publish(const Show *s) {
    int next = (newest + 1) & 3;
    shows[next] = *s;
    __atomic_store_n(&newest, next, __ATOMIC_RELEASE);
}

// ---------------------------------------------------------------- numbers: also called by the tests
static Mtx frame_of(V3 x, V3 y, V3 z, V3 p) { return (Mtx){ { x.x, y.x, z.x, p.x, x.y, y.y, z.y, p.y, x.z, y.z, z.z, p.z } }; }

typedef struct { Mtx body, hook, rest; bool chain, two; float length, first, second, step; } Layout;
// Where everything goes. `spacing`: metres between two bones of the chain as it is made.
static void lay_out(const Show *s, float spacing, Layout *o) {
    const float *w = s->wrist.m;
    V3 x = v_unit(v3(w[0], w[4], w[8]), v3(1, 0, 0)), y = v_unit(v3(w[1], w[5], w[9]), v3(0, 1, 0)), z = v_cross(x, y);
    // The middle of his fist, in the wrist's own directions: -x runs along the hand, y from the first finger to the little one, -z is
    // the palm's side. Adult: his Weapon_R bone. Child: his Weapon_L bone mirrored, as his Weapon_R isn't in the hand
    V3 in = s->adult ? v3(-.092f, 0, -.035f) : v3(-.075f, 0, -.029f);
    V3 grip = v_add(v3(w[3], w[7], w[11]), v_add(v_mul(x, in.x), v_mul(z, in.z))), arm = v_mul(x, -1);
    V3 to = v_sub(s->target, grip), aim = v_unit(to, arm);
    V3 dir = s->aim >= 1 ? aim : v_unit(v_add(v_mul(arm, 1 - s->aim), v_mul(aim, s->aim)), arm);
    // the body: its muzzle is at -x, and the bar he holds runs along z, square to the shot and as near to his knuckles as that goes
    V3 bar = v_sub(y, v_mul(dir, v_dot(y, dir)));
    if (v_dot(bar, bar) < .01f) bar = v_sub(z, v_mul(dir, v_dot(z, dir)));
    V3 bx = v_mul(dir, -1), bz = v_unit(bar, v3(0, 0, 1)), by = v_cross(bz, bx);
    V3 muzzle = v_mad(grip, dir, MUZZLE);
    float full = LINKS * spacing, L = wm_max(v_len(to) - MUZZLE - HOOK, 0) * wm_01(s->out), wide = wm_max(1, L / (2 * full - LAP * spacing));
    *o = (Layout){ .body = frame_of(bx, by, bz, grip), .chain = s->out > 0, .length = L, .step = spacing * wide };
    o->first = wm_min(L, full * wide);
    o->two = o->chain && L > full;
    o->second = o->two ? L - full * wide + LAP * o->step : 0;        // it starts a little inside the first one, so there is no gap
    // the chain: the hook points along +z, the links follow behind it
    V3 cx = v_cross(by, dir);
    o->hook = frame_of(cx, by, dir, v_mad(muzzle, dir, L));
    o->rest = frame_of(cx, by, dir, v_mad(muzzle, dir, o->second));
}
// Bone i of the chain, from the one before it: the ones that aren't needed yet all wait in the muzzle.
static float link_step(int i, float step, float length) { return wm_min((float)(i + 1) * step, length) - wm_min((float)i * step, length); }

// ---------------------------------------------------------------- the three models
enum { BODY, CHAIN_HOOK, CHAIN_REST, PROPS };
typedef struct {
    const char *name;
    enum { NONE, ASKED, THERE } state;
    void *handle;                        // the game's request, while ASKED
    Link link;                           // to the actor, once THERE
    float since, wait;
    int quick;                           // times in a row it was gone soon after it came
    bool alive;                          // the link has led to it at least once
    void *unit;                          // its model, once it is ours
    int root, tip, link0[LINKS]; Mtx made[LINKS]; float spacing;
    int8_t shown, tip_shown;             // -1: not known yet
    uint8_t busy;                        // a thread is working on its bones
} Prop;
static Prop props[PROPS] = { [BODY] = { .name = "Dm_Weapon_Range_Longshot" }, [CHAIN_HOOK] = { .name = "Dm_Shootable_HookLong" },
                             [CHAIN_REST] = { .name = "Dm_Shootable_HookLong" } };
static struct { const uintptr_t *from; uintptr_t slot[TABLE_BYTES / 8 + 2]; } table;     // two words in front: offset to top, type
static bool usable, refused;             // refused: the models aren't what we know, so never
static int fails;                        // in a row; all three there: 0 again
static float rest;                       // s until it is tried again

static void set_shown(Prop *p, int8_t *is, int bone, bool on) {
    if (*is == on) return;
    *is = on;
    fn.show(p->unit, bone, on);
}

static void place(Prop *p) {
    void *unit = __atomic_load_n(&p->unit, __ATOMIC_ACQUIRE);
    if (!unit || __atomic_exchange_n(&p->busy, 1, __ATOMIC_ACQUIRE)) return;    // another thread is just doing it
    static const V3 one = { 1, 1, 1 };
    Show s = *now();
    Posed pose = *posed();
    if (pose.count != s.seen) s.wrist = pose.wrist, s.adult = pose.adult;        // his bones are done for this frame: no need to guess
    Layout o;
    lay_out(&s, props[CHAIN_HOOK].spacing, &o);
    bool held = s.held && __atomic_load_n(&quiet, __ATOMIC_RELAXED) < 40;
    bool on = held && (p == &props[BODY] || (p == &props[CHAIN_HOOK] ? o.chain : o.two));
    Mtx root = p == &props[BODY] ? o.body : p == &props[CHAIN_HOOK] ? o.hook : o.rest;
    if (!on) root = frame_of(v3(1, 0, 0), v3(0, 1, 0), v3(0, 0, 1), v3(s.at.x, s.at.y - 30, s.at.z));
    set_shown(p, &p->shown, p->root, on);
    if (p == &props[BODY]) set_shown(p, &p->tip_shown, p->tip, on && !o.chain);
    else if (on) for (int i = 0; i < LINKS; i++) {
        p->made[i].m[3] = link_step(i, o.step, p == &props[CHAIN_HOOK] ? o.first : o.second);
        fn.set_local(unit, &p->made[i], p->link0[i]);
    }
    fn.calc(unit, &root, &one);
    __atomic_store_n(&p->busy, 0, __ATOMIC_RELEASE);
}

static void calc(void *unit, const Mtx *root, const V3 *scale) {     // the game works out one of them
    for (int i = 0; i < PROPS; i++) {
        if (__atomic_load_n(&props[i].unit, __ATOMIC_ACQUIRE) != unit) continue;
        uint64_t start = web_ticks();
        if (i == BODY) __atomic_fetch_add(&quiet, 1, __ATOMIC_RELAXED);
        place(&props[i]);
        web_spent(WEB_T_MODEL, start);
        return;
    }
    fn.calc(unit, root, scale);                                       // one we have given up
}

static void place_all(void) {            // any thread
    for (int i = 0; i < PROPS; i++) {
        Prop *p = &props[i];
        if (!__atomic_load_n(&p->unit, __ATOMIC_ACQUIRE)) continue;
        Ref r = fn.acquire(&p->link);
        if (r.actor) place(p);
        fn.release(&r);
    }
}

// anim.c, on the thread that works out Link's model, right after his bones are final
void web_hook_posed(const float wrist[12], const V3 *root, bool adult) {
    int next = (last_pose + 1) & 3;
    Posed *p = &poses[next];
    for (int i = 0; i < 12; i++) p->wrist.m[i] = wrist[i];
    p->root = *root, p->adult = adult, p->count = poses[last_pose].count + 1;
    __atomic_store_n(&last_pose, next, __ATOMIC_RELEASE);
    if (!now()->held) return;
    __atomic_fetch_add(&quiet, 1, __ATOMIC_RELAXED);
    place_all();
}
bool web_hook_held(void) { return now()->held; }        // his right hand is closed round it

// ---------------------------------------------------------------- getting them, keeping them, giving them back (the game's thread)
static void *ptr_at(void *p, int offset) {
    char *a = (char *)p + offset;
    return p && kae_readable(a, 8) ? *(void **)a : 0;
}

// A name in a model file: its length in two bytes, then the text.
static bool named(const char *name, const char *is) {
    int n = 0;
    while (is[n]) n++;
    if (!kae_readable(name, (size_t)n + 3)) return false;
    for (int i = 0; i <= n; i++) if (name[2 + i] != is[i]) return false;
    return true;
}

// The chain's material hides all but its first 0.2 m: a mask lies along the chain, and the game's own animation of it ("ChainExtend")
// slides it from 0 to 0.5. We put it at the end. These numbers are this model's own copy, so the game's hookshot stays as it is.
static bool uncover(void *unit) {
    enum { MATRIX = 30 };                                             // the kind of number: a mode, scale x y, turn, slide x y
    void *list = ptr_at(unit, UNIT_MATERIAL_LIST);
    char *all = ptr_at(unit, UNIT_MATERIALS);
    for (int i = 0, n = *(uint16_t *)((char *)unit + UNIT_MATERIAL_COUNT); i < n && (list || all); i++) {
        void *material = list ? ptr_at(list, i * 8) : all + i * MATERIAL_BYTES, *made = ptr_at(material, 0);
        if (!named(ptr_at(made, 8), "Mt_Chain_Transparent")) continue;
        char *params = ptr_at(ptr_at(ptr_at(made, 0x10), 0), 0x20), *values = ptr_at(material, 0x48);
        int count = *(uint16_t *)((char *)material + 0x28);
        for (int k = 0; k < count; k++) {
            char *param = params + k * 24;                            // +8 name, +0x10 where its value is, +0x12 kind
            if (!named(ptr_at(param, 8), "ns_tex_mtx0")) continue;
            char *value = values + *(uint16_t *)(param + 0x10);
            if (param[0x12] != MATRIX || !values || !kae_readable(value, 24)) return false;
            ((float *)value)[4] = .5f;
            fn.set_int(unit, i, k, *(int *)value);                    // the mode stays as it is: this tells the game that they changed
            return true;
        }
    }
    return false;
}

static bool take_unit(Prop *p, void *actor) {        // true: its model is ours, now or already
    void *model = ptr_at(ptr_at(ptr_at(actor, (int)fn.components), 0x08), 0x18);    // as in anim.c
    void *unit = ptr_at(ptr_at(ptr_at(model, 0x28), 0), 0);
    if (unit && unit == p->unit) return true;
    __atomic_store_n(&p->unit, (void *)0, __ATOMIC_RELEASE);
    if (!unit || *(int32_t *)((char *)model + 0x20) < 1) return false;
    const uintptr_t *t = ptr_at(unit, 0);
    if (!t || !kae_readable(t - 2, TABLE_BYTES + 16)) return false;
    const struct { int slot; uintptr_t is; } want[] = { { SLOT_FIND, (uintptr_t)fn.find }, { SLOT_SET_LOCAL, (uintptr_t)fn.set_local },
        { SLOT_GET_LOCAL, (uintptr_t)fn.get_local }, { SLOT_SHOW, (uintptr_t)fn.show }, { SLOT_SET_INT, (uintptr_t)fn.set_int },
        { SLOT_CALC, (uintptr_t)fn.calc } };
    for (int i = 0; i < 6; i++) if (t[want[i].slot / 8] != want[i].is) return false;
    if ((table.from && table.from != t) || ptr_at(unit, UNIT_IGNORES_ROOT)) return false;

    static const char *const ROOT = "Root", *const TIP = "Tip_HookShot", *const HEAD = "Head";
    if ((p->root = fn.find(unit, &ROOT)) < 0) return false;
    if (p == &props[BODY]) {
        if ((p->tip = fn.find(unit, &TIP)) < 0) return false;
    } else {
        V3 scale;
        for (int i = 0; i < LINKS; i++) {
            char name[] = "MainLine_00", *n = name;
            name[9] = (char)('0' + i / 10), name[10] = (char)('0' + i % 10);
            if ((p->link0[i] = fn.find(unit, (const char *const *)&n)) < 0) return false;
            fn.get_local(unit, &p->made[i], &scale, p->link0[i]);
        }
        p->spacing = p->made[0].m[3];
        if (!(p->spacing > .1f && p->spacing < 1) || !uncover(unit)) return false;
        if (p == &props[CHAIN_REST]) {   // this one has no hook: its bone gets no size at all
            int head = fn.find(unit, &HEAD);
            if (head < 0) return false;
            static const Mtx nothing;
            fn.set_local(unit, &nothing, head);
        }
    }
    if (!table.from) {
        for (int i = 0; i < (int)(sizeof table.slot / sizeof *table.slot); i++) table.slot[i] = t[i - 2];
        table.slot[SLOT_CALC / 8 + 2] = (uintptr_t)calc;
        table.from = t;
    }
    p->shown = p->tip_shown = -1;
    __atomic_store_n(&p->unit, unit, __ATOMIC_RELEASE);
    __atomic_store_n((const uintptr_t **)unit, &table.slot[2], __ATOMIC_RELEASE);
    place(p);                            // out of sight from its first frame on
    return true;
}

static void lost(Prop *p) {              // back to the start
    __atomic_store_n(&p->unit, (void *)0, __ATOMIC_RELEASE);
    p->state = NONE, p->handle = 0, p->wait = 1;
}
static void failed(Prop *p, const char *why) {   // it never came. Too often in a row: webs for a while, then it is tried again
    static int told;
    lost(p);
    if (told < 24) told++, web_log("hookshot: %s: %s", p->name, why);
    if (++fails < FAILS || rest > 0) return;
    rest = REST;
    if (told < 24) told++, web_log("hookshot: it can't be had: webs instead, for %d s", (int)REST);
}

static void ask(Prop *p, V3 at) {
    void *mgr = *fn.mgr;
    if (!mgr) return;
    static CreateArg arg;
    arg = (CreateArg){ .pos = { at.x, at.y - 30, at.z }, .rot = { 1, 0, 0, 0, 1, 0, 0, 0, 1 }, .scale = { 1, 1, 1 }, .instance = "", .flags = 3 };
    p->handle = 0, p->since = 0, p->alive = false;
    bool yes = fn.create(mgr, &p->name, &arg, &p->handle, 1, 0, 0, 0, false, 0, 0);
    if (yes && p->handle) p->state = ASKED;
    else failed(p, "the game doesn't make it");
}

// One of them, once a frame. True: it can be used.
static bool tend(Prop *p, bool want, V3 at, float dt) {
    p->since += dt, p->wait -= dt;
    if (p->state == NONE && want && p->wait <= 0) ask(p, at);
    if (p->state == ASKED) {
        if (fn.failed(&p->handle)) fn.drop(&p->handle), failed(p, "the game couldn't make it");
        else if (fn.done(&p->handle)) {
            p->link = (Link){ .slot = -1 };
            fn.to_link(&p->handle, &p->link);
            p->state = THERE, p->since = 0;
        } else if (p->since > ASK_LIMIT) {       // neither made nor refused (somebody else called it off, say): the game's own way out
            fn.cancel(&p->handle, 1);
            failed(p, "the game never made it");
        }
    }
    if (p->state != THERE) return false;
    Ref r = fn.acquire(&p->link);
    bool ok = false;
    if (!r.actor) {
        if (p->alive) {                  // an area change takes them along: no failure. If it keeps going at once, it is asked for less often
            fn.unlink(&p->link), lost(p);
            p->quick = p->since < 3 ? p->quick + 1 : 0;
            if (p->quick > 4) p->wait = 10;
        } else if (p->since > 5) fn.unlink(&p->link), failed(p, "it came, but isn't there");
    } else if (!want) {
        __atomic_store_n(&p->unit, (void *)0, __ATOMIC_RELEASE);
        fn.remove(&r, 0);
        fn.release(&r);
        fn.unlink(&p->link);
        lost(p), p->wait = 0;
        return false;
    } else {
        p->alive = true;
        float m[12] = { 1, 0, 0, at.x, 0, 1, 0, at.y + 1, 0, 0, 1, at.z };          // with Link: so it is never too far away to be drawn or heard
        fn.transform(r.actor, m, false);
        ok = take_unit(p, r.actor);
        if (!ok && p->since > 5 && !refused) refused = true, web_log("hookshot: %s isn't built as expected: webs instead", p->name);
    }
    fn.release(&r);
    return ok;
}

bool web_hook_busy(void) {               // something of ours is still in the game though they are taken off
    for (int i = 0; i < PROPS; i++) if (props[i].state != NONE) return true;      // each state ends by itself
    return false;
}

static bool sound(const char *name) {    // from the chain's own list: for the child as well, whose own list has no hookshot
    Ref r = fn.acquire(&props[CHAIN_HOOK].link);
    bool ok = r.actor && web_actor_sound(r.actor, name);
    fn.release(&r);
    return ok;
}

static struct { void *link; bool live, on, sounds, told; float age, back, linger; uint32_t count; int unposed; Show s; } g;

bool web_hook_tick(const WebOut *out, void *link, V3 at, float dt, bool want, bool sounds) {
    if (!usable) return false;
    rest = wm_max(rest - dt, 0);
    want = want && web_opt_hookshot && !refused && rest <= 0 && (out->mode != WEB_OFF || (g.on && g.s.held));
    bool ready = true, had = g.on && g.s.held;
    for (int i = 0; i < PROPS; i++) ready &= tend(&props[i], want, at, dt);
    if (ready) fails = 0;
    Posed last = *posed();
    uint32_t count = last.count;
    g.unposed = count == g.count ? g.unposed + 1 : 0, g.count = count;
    if (link != g.link) g.link = link, g.live = false, g.linger = 0, g.unposed = 100, g.s = (Show){ 0 };      // another Link: nothing of the old one's shot
    g.on = want && ready && count && g.unposed < 5 && v_finite(at);
    if (g.on && !g.told) g.told = true, web_log("hookshot: ready");
    __atomic_store_n(&quiet, 0, __ATOMIC_RELAXED);

    const WebStrand *w = &out->strand[0];
    bool live = g.on && w->on && !w->loose && v_finite(w->to);
    Show *s = &g.s;
    s->at = at, s->adult = last.adult, s->wrist = last.wrist, s->seen = count;
    s->wrist.m[3] += at.x - last.root.x, s->wrist.m[7] += at.y - last.root.y, s->wrist.m[11] += at.z - last.root.z;
    if (live) {
        if (!g.live || w->age < g.age) g.sounds = sounds && sound("Dm_0150_HookChainMovement");
        s->target = w->to, s->out = wm_01((w->age + dt) / SHOOT_TIME), s->aim = 1, g.age = w->age;
    } else if (g.live) {                 // let go: it comes back
        V3 hand = v3(s->wrist.m[3], s->wrist.m[7], s->wrist.m[11]);
        g.back = wm_clamp(v_len(v_sub(s->target, hand)) / RETURN_SPEED, .12f, .35f);
        if (sounds) sound("Dm_0150_ChainReturn");
    }
    if (!live && s->out > 0) s->out = wm_max(s->out - dt / wm_max(g.back, .1f), 0);
    else if (!live) s->aim = wm_max(s->aim - dt / .15f, 0);
    g.live = live;
    if (g.on && (s->out > 0 || out->mode > WEB_READY)) g.linger = LINGER;
    else g.linger -= dt;
    s->held = g.on && g.linger > 0;
    if (!s->held) s->out = s->aim = 0;
    publish(s);
    if (had || s->held) place_all();
    return g.on;
}

bool web_hook_sounds(void) { return g.on && g.sounds; }

// One hand holds it, so a pose for two hands becomes the same one for his right hand. Nothing that moves him is changed.
void web_hook_one_hand(WebOut *out) {
    int c = out->clip;
    if (c >= WEB_CLIP_b1 && c <= WEB_CLIP_b5r) out->clip = c - WEB_CLIP_b1 + WEB_CLIP_a1;
    else if (c == WEB_CLIP_up2) out->clip = WEB_CLIP_up1;
    else if (c == WEB_CLIP_down2) out->clip = WEB_CLIP_down1;
    else if (c == WEB_CLIP_hang) out->clip = WEB_CLIP_a3;
    out->strand[0].hand = 0;
}

bool web_hook_init(void) {
    bool ok = true;
#define GET(to, name, offset) ok &= (*(void **)&fn.to = web_named(name, offset)) != 0
    GET(create, "ActorCreateRequest", 0x372A70);
    GET(mgr, "ActorCreateMgrPtr", 0x4E91888);
    GET(done, "ActorCreateHandleIsDone", 0x3AAEF60);
    GET(failed, "ActorCreateHandleIsFailed", 0xB2FB90);
    GET(drop, "ActorCreateHandleRelease", 0xB2FBC0);
    GET(cancel, "ActorCreateHandleCancel", 0xB2FA30);
    GET(to_link, "ActorCreateHandleToLink", 0x26E6500);
    GET(acquire, "ActorLinkAcquire", 0x13D130);
    GET(release, "ActorRefRelease", 0xC660);
    GET(unlink, "ActorLinkClear", 0x20B6F0);
    GET(remove, "ActorRefDelete", 0x945E80);
    GET(transform, "ActorSetTransform", 0xC6FD60);
    GET(find, "ModelUnitFindBone", 0x735430);
    GET(set_local, "ModelUnitSetLocal", 0x3596300);
    GET(get_local, "ModelUnitGetLocal", 0x903230);
    GET(show, "ModelUnitSetBoneVisible", 0x3595810);
    GET(set_int, "ModelUnitSetMaterialInt", 0x3595B40);
    GET(calc, "ModelUnitCalc", 0x2AE300);
#undef GET
    fn.components = kae_field("Actor.components");
    usable = ok && fn.components >= 0;
    return usable;
}
