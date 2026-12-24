// SPDX-License-Identifier: GPL-3.0-only
// Movement Styles, the game side: rays against the game's physics, the actors they hit, Link's heading, his fall
// distance, and whether he is free. Web Shooters' game.c (mods/web-shooters, seen working in the game), with other names.
//
// Everything with an address or offset of its own here was read out of the 1.1.1 dump (docs/physics-rays.md says how) and is
// used only on that build. What Core knows is asked by name.
#include <kae_svc.h>
#include <stdarg.h>

#include "game.h"

int vsnprintf(char *out, size_t size, const char *format, va_list args);

#define AT(p, off, type) (*(type *)((char *)(p) + (off)))

#define BUILD_111 "E0F3CCFA"
#define BASE 0x80020000u

// ---- found in the 1.1.1 dump ----
enum {
    RAY_CAST       = 0x80e86730 - BASE,   // bool (query *, int 0): casts, fills the answer in. Locks the physics world itself
    RAY_VTABLE     = 0x8499fba0 - BASE,   // the query object's
    FILTER_VTABLE  = 0x84c51470 - BASE,   // its collision filter's
    RIDING_PTR     = 0x84e9cfa8 - BASE,   // -> an object whose u16 +0x58A has bit 3 while Link rides
};
enum {
    ACTOR_NAME = 0x20, ACTOR_STATE = 0x2C, ACTOR_ID = 0x458, ACTOR_SIZE = 0x460,
    PARTS_BASE = 0x2B8, PARTS_PLAYER = 0x358,                    // components -> the character's and Link's own part
    PLAYER_STATUS = 0xE4C, PLAYER_KIND = 0xE50, KIND_OWN_WAY = 0x200, BASE_LIFE = 0x1C10,
    BODY_FLAGS = 0x70, BODY_USER = 0x108, BODY_FILTER = 0x150,
    CCT_SLOT_MOVE = 0xE8, CCT_SLOT_TURN = 0x110,
    EVENT_RUNNING = 0x68,
    CCT_WATER = 0x38, WATER_SURFACE = 0xEC, WATER_KNOWN = 0x190, WATER_IN = 0x1D0,  // what his controller knows about the water he is in
};
// bits of PLAYER_STATUS: what his main action is
static const struct { uint32_t bits; const char *why; } STATUS[] = {
    { 0x00000004, "carrying" },
    { 0x00000008 | 0x20000000, "hurt or grabbed" },
    { 0x00000200 | 0x00004000, "climbing" },
    { 0x00000400 | 0x00000800 | 0x00002000, "on a ledge" },
    { 0x00008000 | 0x00010000 | 0x00020000 | 0x00040000 | 0x00080000 | 0x00100000 | 0x00800000 | 0x01000000 | 0x02000000,
      "swimming" },
    { 0x40000000, "gliding or diving" },
};

// layers a ray hits: Object, GroundObject, Character, GroundHighRes, GroundHighResSmooth, GroundStaticTree, LowTree.
// It is the game's own mask CheckEnoughSpaceForPlayer without CustomReceiver (bit 15), which its ray callers clear too.
#define RAY_LAYERS 0x802D5ull
#define RAY_SUBLAYERS 0x07FFFFFFEEFFFFFFull
// for what is ahead of him: also HitOnlyGround, GroundHighResRough and CustomReceiver, in case a ladder is one of them
#define LOOK_LAYERS (RAY_LAYERS | 1u << 8 | 1u << 10 | 1u << 15)
enum { TAG_LADDER = 1, TAG_LADDER_SIDE = 3, TAG_CLIMB = 39 };
enum { LAYER_PLAYER = 3, SUBLAYER_HOOKSHOT = 35, MATERIAL_AIRWALL = 27 };

typedef struct {
    void *vtable;
    float from[3], to[3];
    uint8_t hit, pad21[3];
    float pos[3], normal[3], fraction, distance;
    uint32_t pad44, material, x4c;
    uint64_t tags, shape;          // tags: the shape's, a bit each, in the order of PhiveConfig's UserShapeTagCollection
    void *filter;
    uint64_t x68[5];
    uint32_t x90, group;
    uint8_t group_on, x99[0x7B];
    uint32_t x114;
    uint8_t flags, pad119[7];
    uint64_t body_id;
    struct {
        void *vtable;
        uint32_t own, ignore;
        uint64_t layers, sublayers, layers2, sublayers2, x30;
        uint64_t x38[3];
    } f;
    void *body;
    uint64_t end;
} Query;
_Static_assert(__builtin_offsetof(Query, hit) == 0x20 && __builtin_offsetof(Query, fraction) == 0x3C, "Query");
_Static_assert(__builtin_offsetof(Query, material) == 0x48 && __builtin_offsetof(Query, filter) == 0x60, "Query");
_Static_assert(__builtin_offsetof(Query, x114) == 0x114 && __builtin_offsetof(Query, body_id) == 0x120, "Query");
_Static_assert(__builtin_offsetof(Query, f) == 0x128 && __builtin_offsetof(Query, body) == 0x178, "Query");

GameParts game_parts;
RayStats ray_stats;

static struct {
    char *base;
    bool (*cast)(Query *q, int zero);
    int (*is_child)(void *actor);
    void *actor_vtable, *move_fn;
    void **event_mgr;
    int64_t position, rotation, components;
} g;

static struct { char *actor, *parts, *player, *character, *controller, *body; bool grouped; uint32_t group; } link;

static bool readable(const void *p, size_t size) {
    return (uintptr_t)p > 0x10000 && !((uintptr_t)p & 3) && kae_readable(p, size);
}
static bool finite1(float v) { return v > -1e6f && v < 1e6f; }
static bool finite3(V3 v) { return finite1(v.x) && finite1(v.y) && finite1(v.z); }

// The clock as the game reads it. Its speed is the system's to say: 31.25 MHz here (sdk+0x1663A0 returns 0x1DCD650), where the
// first Switch has 19.2. 0.1.0 assumed the latter and ran 1.63 times too fast.
uint64_t os_tick(void) __asm__("_ZN2nn2os13GetSystemTickEv");
int64_t os_tick_frequency(void) __asm__("_ZN2nn2os22GetSystemTickFrequencyEv");
static float tick_s;

uint64_t mv_ticks(void) { return os_tick(); }
float mv_seconds(uint64_t ticks) { return (float)ticks * tick_s; }

static uintptr_t this_thread(void) {
    uintptr_t tls;
    __asm__("mrs %0, tpidrro_el0" : "=r"(tls));
    return tls;
}

void mv_log(const char *format, ...) {
    char line[240];
    va_list args;
    va_start(args, format);
    vsnprintf(line, sizeof line, format, args);
    va_end(args);
    KAE_LOG("%s", line);
}

// ---- start ----
bool game_start(void) {
    int64_t hz = os_tick_frequency();
    if (hz < 1000000) {
        mv_log("movement: the system's clock has no usable speed (%d): doing nothing", (int)hz);
        return false;
    }
    tick_s = 1.0f / (float)hz;
    mv_log("movement: the system's clock runs at %d Hz", (int)hz);
    const char *build = kae_game_build();
    for (int i = 0; i < 8; i++)
        if ((build[i] & ~0x20) != (BUILD_111[i] & ~0x20)) {   // same letter, either case; a digit stays the same digit
            mv_log("movement: game version '%s' isn't supported yet (only 1.1.1): doing nothing", kae_game_version());
            return false;
        }
    g.base = (char *)kae_game_base();
    g.position = kae_field("Actor.position"), g.rotation = kae_field("Actor.rotation");
    g.components = kae_field("Actor.components");
    g.actor_vtable = kae_sym("vtable.Actor");
    if (!g.base || g.position < 0 || g.rotation < 0 || g.components < 0 || !g.actor_vtable) {
        mv_log("movement: Core doesn't know this game's actors: doing nothing");
        return false;
    }
    g.is_child = (int (*)(void *))kae_sym("IsChildLink");
    g.move_fn = kae_sym("CctChangePosition");
    g.event_mgr = (void **)kae_sym("EventMgrPtr");
    g.cast = (bool (*)(Query *, int))(g.base + RAY_CAST);
    // The vtables' first entries must point into main: a cheap look at whether this really is the build
    void **a = (void **)(g.base + RAY_VTABLE), **b = (void **)(g.base + FILTER_VTABLE);
    game_parts.rays = readable(a, 16) && readable(b, 16) && (char *)a[0] > g.base && (char *)a[0] < g.base + 0x5000000 &&
                      (char *)b[0] > g.base && (char *)b[0] < g.base + 0x5000000;
    game_parts.turn = game_parts.falls = game_parts.status = true;   // proven on Link himself, see game_link
    game_parts.events = g.event_mgr != 0;
    game_parts.riding = readable(g.base + RIDING_PTR, 8);
    mv_log("movement: rays %s, events %s, riding %s", game_parts.rays ? "ready" : "NOT FOUND, so he stays the game's",
            game_parts.events ? "ready" : "not found", game_parts.riding ? "ready" : "not found");
    return true;
}

// Link's pieces, looked up again every frame: he is rebuilt when an area loads
void game_link(const KaePlayer *who) {
    bool other = link.actor != (char *)who->actor;
    link.actor = who->actor, link.controller = who->controller, link.body = who->body;
    link.parts = AT(link.actor, g.components, char *);
    char *player = 0, *character = 0;
    if (readable(link.parts, PARTS_PLAYER + 8)) {
        player = AT(link.parts, PARTS_PLAYER, char *), character = AT(link.parts, PARTS_BASE, char *);
        if (!readable(player, 0x1910) || AT(player, 0x18, char *) != link.actor)
            player = 0;
        if (!readable(character, 0x1C18) || AT(character, 0x1340, char *) != link.actor)
            character = 0;
    }
    link.player = player, link.character = character;
    char *own = link.body && readable(link.body, BODY_FILTER + 8) ? AT(link.body, BODY_FILTER, char *) : 0;
    bool known = readable(own, 16);
    link.group = known ? AT(own, 12, uint32_t) : 0, link.grouped = known && AT(own, 9, uint8_t) & 0xF0;
    void **vt = AT(link.controller, 0, void **);
    game_parts.turn = readable(vt, CCT_SLOT_TURN + 8) && g.move_fn && vt[CCT_SLOT_MOVE / 8] == g.move_fn;
    game_parts.status = player != 0;
    game_parts.falls = player && character;
    if (other)
        mv_log("movement: Link found (%s), status %s, fall distance %s, turning %s", game_body_height() < 1.5f ? "child" : "adult",
                player ? "ready" : "NOT FOUND", game_parts.falls ? "ready" : "NOT FOUND", game_parts.turn ? "ready" : "NOT FOUND");
}

// ---- actors he can stand on or be pulled to ----
// A handle is the slot's number + 1 and the slot's turn, never a pointer: a slot is given to another actor only
// after a new turn, so an old handle can't reach it.
enum { ACTORS = 32 };
static struct { char *actor; uint32_t id, turn, used; } held[ACTORS];
static uint32_t clock_;

static bool alive(const char *actor, uint32_t id) {
    if (!readable(actor, ACTOR_SIZE) || AT(actor, 0, void *) != g.actor_vtable || AT(actor, ACTOR_ID, uint32_t) != id)
        return false;
    uint8_t state = AT(actor, ACTOR_STATE, uint8_t);
    return state >= 2 && state <= 6;
}

static uint64_t handle_of(char *actor) {
    uint32_t id = AT(actor, ACTOR_ID, uint32_t);
    int at = 0;
    for (int i = 0; i < ACTORS; i++) {
        if (held[i].actor == actor && held[i].id == id) {
            held[i].used = ++clock_;
            return (uint64_t)held[i].turn << 8 | (uint32_t)(i + 1);
        }
        if (held[i].used < held[at].used)
            at = i;
    }
    held[at].actor = actor, held[at].id = id, held[at].turn++, held[at].used = ++clock_;
    return (uint64_t)held[at].turn << 8 | (uint32_t)(at + 1);
}

static char *actor_of(uint64_t handle) {
    uint32_t i = (uint32_t)(handle & 0xFF) - 1;
    if (i >= ACTORS || held[i].turn != (uint32_t)(handle >> 8) || !alive(held[i].actor, held[i].id))
        return 0;
    held[i].used = ++clock_;
    return held[i].actor;
}

void game_forget(void) {
    for (int i = 0; i < ACTORS; i++)
        held[i].actor = 0, held[i].turn++;
}

bool mv_actor_to_world(uint64_t handle, V3 l, V3 *world) {
    const char *actor = actor_of(handle);
    if (!actor)
        return false;
    const float *p = &AT(actor, g.position, float), *r = &AT(actor, g.rotation, float);
    V3 out = { p[0] + r[0] * l.x + r[1] * l.y + r[2] * l.z, p[1] + r[3] * l.x + r[4] * l.y + r[5] * l.z,
               p[2] + r[6] * l.x + r[7] * l.y + r[8] * l.z };
    if (!finite3(out))
        return false;
    *world = out;
    return true;
}

bool mv_actor_to_local(uint64_t handle, V3 w, V3 *local) {
    const char *actor = actor_of(handle);
    if (!actor)
        return false;
    const float *p = &AT(actor, g.position, float), *r = &AT(actor, g.rotation, float);
    float x = w.x - p[0], y = w.y - p[1], z = w.z - p[2];
    V3 out = { r[0] * x + r[3] * y + r[6] * z, r[1] * x + r[4] * y + r[7] * z, r[2] * x + r[5] * y + r[8] * z };
    if (!finite3(out))
        return false;
    *local = out;
    return true;
}

// The actor of a body that can move, else 0. Bodies that never move (houses, trees, rocks that are actors) count as
// the fixed world: like a wall or a floor.
static uint64_t mover_of(char *body) {
    if (AT(body, BODY_FLAGS, uint32_t) & 1u << 6)
        return 0;
    char *user = AT(body, BODY_USER, char *);
    if (!readable(user, 16))
        return 0;
    char *actor = AT(user, 8, char *);
    if (actor == link.actor || !readable(actor, ACTOR_SIZE) || AT(actor, 0, void *) != g.actor_vtable ||
        !alive(actor, AT(actor, ACTOR_ID, uint32_t)))
        return 0;
    return handle_of(actor);
}

// ---- rays ----
enum { RAY_LOOK = 17 };                     // this file's own kind, next to MV_RAY_
static uint64_t tags_hit;                   // of the newest ray's shape

static bool cast(V3 from, V3 to, int kind, MvHit *hit) {
    Query q;
    __builtin_memset(&q, 0, sizeof q);
    q.vtable = g.base + RAY_VTABLE;
    q.from[0] = from.x, q.from[1] = from.y, q.from[2] = from.z;
    q.to[0] = to.x, q.to[1] = to.y, q.to[2] = to.z;
    q.fraction = -1.0f;
    q.filter = &q.f;
    q.x90 = q.x114 = 1;
    q.f.vtable = g.base + FILTER_VTABLE;
    // asked as Link himself, so walls made only for him count; the grapple asks as the Hookshot, which flies through those
    q.f.own = LAYER_PLAYER | (kind == MV_RAY_TARGET ? SUBLAYER_HOOKSHOT << 6 : 0);
    q.f.layers = kind == RAY_LOOK ? LOOK_LAYERS : RAY_LAYERS, q.f.layers2 = 0x3FFFFF;
    q.f.sublayers = q.f.sublayers2 = RAY_SUBLAYERS;
    q.f.x30 = 1;
    // leave out Link: his controller's body names the group his bodies are in
    q.group = q.f.ignore = link.group;
    if (link.grouped)
        q.group_on = 1, q.f.own |= 0x1000;
    bool got = g.cast(&q, 0) && q.hit;
    V3 pos = { q.pos[0], q.pos[1], q.pos[2] }, normal = { q.normal[0], q.normal[1], q.normal[2] };
    if (!got || !finite3(pos) || !finite3(normal))
        return false;
    float dx = pos.x - from.x, dy = pos.y - from.y, dz = pos.z - from.z;
    hit->pos = pos, hit->normal = normal, hit->dist = mv_sqrt(dx * dx + dy * dy + dz * dz);
    ray_stats.material = (int)q.material, ray_stats.layer = -1, tags_hit = q.tags;
    hit->actor = 0;
    if (q.body) {   // fresh from the physics: no need to look whether it is mapped (a system call each, for up to 90 rays)
        char *filter = AT(q.body, BODY_FILTER, char *);
        if (filter)
            ray_stats.layer = (int)(AT(filter, 8, uint32_t) & 0x3F);
        hit->actor = mover_of(q.body);
    }
    return true;
}

static uintptr_t game_thread;

void game_rays_begin(void) {
    game_thread = this_thread();
    ray_stats.count = 0, ray_stats.ticks = 0;
}

// Only on the game's thread: the query needs several kB of stack, and the render thread's size isn't known
bool mv_ray(V3 from, V3 to, int kind, MvHit *hit) {
    if (!game_parts.rays || !finite3(from) || !finite3(to) || this_thread() != game_thread)
        return false;
    float dx = to.x - from.x, dy = to.y - from.y, dz = to.z - from.z, len = mv_sqrt(dx * dx + dy * dy + dz * dz);
    if (len < 1e-4f)
        return false;
    uint64_t start = mv_ticks();
    MvHit h = { 0 };
    bool got = false;
    float gone = 0;
    // an invisible wall in the grapple's way: go on just behind it, a few times at most
    for (int i = 0; i < 4; i++) {
        V3 at = { from.x + dx * gone / len, from.y + dy * gone / len, from.z + dz * gone / len };
        got = cast(at, to, kind, &h);
        ray_stats.count++;
        if (!got || kind != MV_RAY_TARGET || ray_stats.material != MATERIAL_AIRWALL)
            break;
        gone += h.dist + 0.05f;
        got = false;
        if (gone >= len)
            break;
    }
    h.dist += gone;
    ray_stats.ticks += mv_ticks() - start;
    ray_stats.hit = got;
    if (got) {
        *hit = ray_stats.last = h;
        if (kind == MV_RAY_TARGET)
            ray_stats.target.hit = h, ray_stats.target.layer = ray_stats.layer, ray_stats.target.material = ray_stats.material;
    }
    return got;
}

// Water he would swim in. The game only lets him swim while it moves him, but his controller goes on looking for water: QueryPhysicsCctGetWaterDepth
// (0x8084fc00 on 1.1.1) and its neighbours read it there. `was`: he is in it already, so it has to get a bit shallower to be over.
bool game_deep_water(V3 feet, bool was) {
    static int said = -1;
    char *water = readable(link.controller, 0x40) ? AT(link.controller, CCT_WATER, char *) : 0;
    if (!readable(water, 0x1D4))
        return false;
    bool in = AT(water, WATER_IN, uint16_t) & 1, known = AT(water, WATER_KNOWN, uint8_t) & 1;
    float surface = AT(water, WATER_SURFACE, float), depth = surface - feet.y;
    bool deep = in && known && finite1(surface) && depth > (was ? 0.45f : 0.6f) * game_body_height();
    int now = in | known << 1 | deep << 2;
    if (settings_details() && now != said)
        mv_log("movement: water: in %d, known %d, surface %.2f, his feet %.2f under it, the game's number %.2f", in, known, (double)surface, (double)depth, (double)AT(water, 0x120, float));
    said = now;
    return deep;
}

// A ladder or a wall to climb, ahead of him within `reach` metres. Its shape is as open as it looks, so one ray can go between two rungs.
bool game_ladder(V3 feet, V3 way, float reach) {
    static const struct { float up, side; } AT_[] = { { 0.6f, 0 }, { 0.45f, 0 }, { 0.75f, 0 }, { 0.9f, 0 }, { 0.3f, 0 }, { 0.55f, 0.15f }, { 0.55f, -0.15f }, { 0.7f, 0.15f }, { 0.7f, -0.15f } };
    static bool said;
    float tall = game_body_height();
    for (unsigned i = 0; i < sizeof AT_ / sizeof *AT_; i++) {
        MvHit h;
        V3 from = { feet.x - way.z * AT_[i].side, feet.y + AT_[i].up * tall, feet.z + way.x * AT_[i].side };
        V3 to = { from.x + way.x * reach, from.y, from.z + way.z * reach };
        if (mv_ray(from, to, RAY_LOOK, &h) && tags_hit & (1ull << TAG_LADDER | 1ull << TAG_LADDER_SIDE | 1ull << TAG_CLIMB)) {
            if (settings_details() && !said)
                mv_log("movement: something to climb %.2f m ahead: layer %d, material %d, tags %08x %08x", (double)h.dist, ray_stats.layer, ray_stats.material,
                        (unsigned)(tags_hit >> 32), (unsigned)tags_hit);
            return said = true;
        }
    }
    return said = false;
}

// He is in one of the game's actions that move him their own way: on a ladder (nothing in PLAYER_STATUS says so), a ledge, in water. Walking,
// standing and falling have 0x100 there instead. Seen in the game on the ladder of his house: 0x40200, and 0x40100 before and after.
bool game_moves_him(void) {
    return link.player && AT(link.player, PLAYER_KIND, uint32_t) & KIND_OWN_WAY;
}

// ---- the game's options ----
// Swap Jump Controls is the bool IsChangeJumpButton of the save data's struct OptionData, by the hashes of their names. The game asks for it like this
// (0x827bd5b0 on 1.1.1), and where it turns buttons into actions (0x80594cbc) X and B change places when it is set.
int game_jump_swapped(void) {
    typedef struct { void *at; int32_t index; uint8_t list; } Key;
    typedef uint32_t FindFn(void *mgr, Key *out, uint32_t hash);
    typedef uint32_t GetBoolFn(void *mgr, uint8_t *out, const Key *key, uint32_t hash);
    static FindFn *find;
    static GetBoolFn *get;
    static void **slot;
    static bool asked;
    if (!asked) {
        asked = true;
        find = (FindFn *)kae_sym("GameDataFindStruct"), get = (GetBoolFn *)kae_sym("GameDataGetBool"), slot = (void **)kae_sym("GameDataMgrPtr");
    }
    if (!find || !get || !slot || !*slot || !kae_readable(*slot, 0xC30))
        return -1;
    Key key = { 0 };
    uint8_t swapped = 0;
    if (!(find(*slot, &key, 0x834D9D9E) & 1) || !(get(*slot, &swapped, &key, 0x3B0FC63F) & 1))
        return -1;
    return swapped & 1;
}

// ---- Link ----
float game_body_height(void) {   // guessed from where the game's camera looks: 1.68 m up on the adult, 1.17 m on the child
    return g.is_child && link.actor && (g.is_child(link.actor) & 1) ? 1.25f : 1.8f;
}

V3 game_facing(void) {
    const float *r = &AT(link.actor, g.rotation, float);
    V3 f = { r[2], 0, r[8] };
    float n = mv_sqrt(f.x * f.x + f.z * f.z);
    if (!(n > 1e-3f) || !finite1(n))
        return (V3){ 0, 0, 1 };
    return (V3){ f.x / n, 0, f.z / n };
}

void game_turn(V3 f) {
    float n = mv_sqrt(f.x * f.x + f.z * f.z);
    if (!game_parts.turn || !finite3(f) || !(n > 1e-3f))
        return;
    f = (V3){ f.x / n, 0, f.z / n };
    float m[9] = { f.z, 0, f.x, 0, 1, 0, -f.x, 0, f.z };    // right (= up x forward), up and forward are the columns
    void (*turn)(void *controller, const float *rotation) =
        (void (*)(void *, const float *))AT(link.controller, 0, void **)[CCT_SLOT_TURN / 8];
    turn(link.controller, m);
}

void game_clear_fall(void) {
    if (!game_parts.falls)
        return;
    float y = AT(link.actor, g.position + 4, float);
    AT(link.player, 0x18D4, float) = y, AT(link.player, 0x18E0, float) = y, AT(link.player, 0x190C, float) = 0;
    AT(link.character, 0x1898, float) = y, AT(link.character, 0x189C, float) = 0;
}

const char *game_busy(void) {
    if (kae_menu_open())
        return "the Mods menu is open";
    if (!link.body)
        return "no body";
    if (AT(link.body, BODY_FLAGS, uint32_t) & (1u << 11 | 1u << 6))
        return "the game holds him";
    if (link.character) {
        char *life = AT(link.character, BASE_LIFE, char *);
        if (readable(life, 12) && AT(life, 8, int32_t) <= 0)
            return "dead";
    }
    if (game_parts.events && readable(g.event_mgr, 8)) {
        char *mgr = *g.event_mgr;
        if (readable(mgr, EVENT_RUNNING + 8) && AT(mgr, EVENT_RUNNING, uint64_t))
            return "an event or a talk";
    }
    if (game_parts.riding) {
        char *ride = AT(g.base, RIDING_PTR, char *);
        if (readable(ride, 0x58C) && AT(ride, 0x58A, uint16_t) & 8)
            return "riding";
    }
    if (link.player) {
        uint32_t now = AT(link.player, PLAYER_STATUS, uint32_t);
        for (unsigned i = 0; i < sizeof STATUS / sizeof *STATUS; i++)
            if (now & STATUS[i].bits)
                return STATUS[i].why;
    }
    return 0;
}
