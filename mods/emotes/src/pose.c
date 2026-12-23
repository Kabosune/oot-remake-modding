// Emotes: a clip on Link's bones, child and adult.
//
// Link's body is a model unit (gsys) with a local and a world matrix per bone. Every frame the game's animation writes the locals and then
// calls the unit's virtual function that works out the worlds; cloth, helper bones, equipment and drawing go on from those
// (docs/physics-rays.md, "Link's bones"). While an emote runs, his one unit has a copy of its function table with that slot changed: calc()
// writes the emote into the locals, then calls the game's function. No code is patched and no other model is touched.
//
// Safe because: the copied table is in this module, which is never unloaded, and has the game's other functions in it, destructors
// included; bone numbers are only used while the unit has the skeleton they were looked up in; and when nobody calls pose_show any more
// (the mod is switched off, Link is gone) calc() goes back to the game's pose by itself.
#include "emotes.h"
#include "link_rest.h"

_Static_assert((int)BONES == (int)CLIP_BONES, "the clip has Link's bones");

// ---- numbers ----
static float root2(float v) {               // __builtin_sqrtf would become an import
    float out;
    __asm__("fsqrt %s0, %s1" : "=w"(out) : "w"(v > 0 ? v : 0));
    return out;
}
static V3 add(V3 a, V3 b) { return (V3){ a.x + b.x, a.y + b.y, a.z + b.z }; }
static V3 sub(V3 a, V3 b) { return (V3){ a.x - b.x, a.y - b.y, a.z - b.z }; }
static V3 mul(V3 a, float k) { return (V3){ a.x * k, a.y * k, a.z * k }; }
static float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static V3 cross(V3 a, V3 b) { return (V3){ a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x }; }
static V3 unit(V3 a, V3 otherwise) { float n = root2(dot(a, a)); return n > 1e-5f ? mul(a, 1 / n) : otherwise; }
static float qdot(Quat a, Quat b) { return a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w; }
static Quat qunit(Quat q) { float n = root2(qdot(q, q)); return n > 1e-6f ? (Quat){ q.x / n, q.y / n, q.z / n, q.w / n } : (Quat){ 0, 0, 0, 1 }; }
static Quat qconj(Quat q) { return (Quat){ -q.x, -q.y, -q.z, q.w }; }
static Quat qmul(Quat a, Quat b) {
    return (Quat){ a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y, a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x,
                   a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w, a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z };
}
static V3 turn(Quat q, V3 v) { V3 u = { q.x, q.y, q.z }, t = mul(cross(u, v), 2); return add(add(v, mul(t, q.w)), cross(u, t)); }
static Quat qmix(Quat a, Quat b, float t) {
    float k = qdot(a, b) < 0 ? -t : t, r = 1 - t;
    return qunit((Quat){ a.x * r + b.x * k, a.y * r + b.y * k, a.z * r + b.z * k, a.w * r + b.w * k });
}
static Quat between(V3 a, V3 b) {           // the smallest turn from one direction to another; they are never opposite here
    V3 c = cross(a, b);
    return qunit((Quat){ c.x, c.y, c.z, 1 + dot(a, b) });
}

typedef struct { float m[3][4]; } Mtx;      // the game's: rows, the place in the 4th column
static V3 place(const Mtx *t) { return (V3){ t->m[0][3], t->m[1][3], t->m[2][3] }; }
static Quat turn_of(const Mtx *t) {         // without the scale
    V3 c[3];
    for (int k = 0; k < 3; k++)
        c[k] = unit((V3){ t->m[0][k], t->m[1][k], t->m[2][k] }, (V3){ k == 0, k == 1, k == 2 });
    float xx = c[0].x, yy = c[1].y, zz = c[2].z;
    if (xx + yy + zz > 0) return qunit((Quat){ c[1].z - c[2].y, c[2].x - c[0].z, c[0].y - c[1].x, 1 + xx + yy + zz });
    if (xx > yy && xx > zz) return qunit((Quat){ 1 + xx - yy - zz, c[1].x + c[0].y, c[2].x + c[0].z, c[1].z - c[2].y });
    if (yy > zz) return qunit((Quat){ c[1].x + c[0].y, 1 + yy - xx - zz, c[2].y + c[1].z, c[2].x - c[0].z });
    return qunit((Quat){ c[2].x + c[0].z, c[2].y + c[1].z, 1 + zz - xx - yy, c[0].y - c[1].x });
}
static Mtx matrix(Quat q, V3 p) {
    float x = q.x, y = q.y, z = q.z, w = q.w;
    return (Mtx){ { { 1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), p.x },
                    { 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), p.y },
                    { 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), p.z } } };
}

// ---- the game's model unit ----
enum { SLOT_FIND = 0x40, SLOT_SET_LOCAL = 0x58, SLOT_GET_LOCAL = 0x68, SLOT_GET_WORLD = 0x78, SLOT_CALC = 0x298, TABLE_BYTES = 0x330,
       UNIT_NAMES = 0xD8, UNIT_SKELETON = 0xF8, COMPONENTS_MODEL = 0x08, MODEL_GSYS = 0x18, GSYS_COUNT = 0x20, GSYS_UNITS = 0x28 };
static const struct { int slot; const char *name; uint32_t offset; } NEEDED[5] = {      // offsets in 1.1.1, for a Core without the names
    { SLOT_FIND, "ModelUnitFindBone", 0x735430 }, { SLOT_SET_LOCAL, "ModelUnitSetLocal", 0x3596300 }, { SLOT_GET_LOCAL, "ModelUnitGetLocal", 0x903230 },
    { SLOT_GET_WORLD, "ModelUnitGetWorld", 0x381360 }, { SLOT_CALC, "ModelUnitCalcWorld", 0x2AE300 },
};
static struct {
    uintptr_t want[5];
    int (*find)(void *unit, const char *const *name);
    void (*set)(void *unit, const Mtx *m, int bone);
    void (*get)(void *unit, Mtx *m, V3 *scale, int bone);
    void (*world)(void *unit, Mtx *m, int bone);
    void (*calc)(void *unit, const Mtx *root, const V3 *scale);
    int64_t components;
} game;

typedef struct {
    void *unit, *names, *skeleton;
    int age, bone[BONES], toe[2];
    struct { Mtx theirs, ours; bool in; } kept[BONES];      // in: our local is in there, and what the game had is `theirs`. calc() only
} Body;
static Body bodies[2];                      // the newest one, and the one before it, which a calc() may still be using
static Body *body;
static struct { const uintptr_t *from; uintptr_t slot[TABLE_BYTES / 8 + 2]; } table;    // two words in front of it: offset to top, type

static uint64_t shown;                      // seconds and weight in one piece, for calc() on whatever thread it runs
static uint32_t unseen;                     // calc() calls since the last pose_show
static uint32_t clean;                      // calc() calls in a row that left the game's pose alone
volatile PoseSeen pose_seen;

static void *ptr_at(const void *p, int offset) {
    const char *a = (const char *)p + offset;
    return p && kae_readable(a, 8) ? *(void *const *)a : 0;
}
static bool same_bones(const Body *b) { return *(void **)((char *)b->unit + UNIT_NAMES) == b->names && *(void **)((char *)b->unit + UNIT_SKELETON) == b->skeleton; }

// ---- the pose ----
static bool same(const Mtx *a, const Mtx *b) {
    for (int i = 0; i < 12; i++)
        if (a->m[i / 4][i % 4] != b->m[i / 4][i % 4])
            return false;
    return true;
}
static Mtx get_theirs(Body *b, int i) {     // the game's own local, also when it hasn't written a new one over ours
    Mtx m;
    V3 scale;
    game.get(b->unit, &m, &scale, b->bone[i]);
    if (b->kept[i].in && same(&m, &b->kept[i].ours))
        return b->kept[i].theirs;
    b->kept[i].theirs = m, b->kept[i].in = false;
    return m;
}
static void put_ours(Body *b, int i, Quat q, V3 p) {
    Mtx m = matrix(q, p);
    V3 scale;
    game.set(b->unit, &m, b->bone[i]);
    game.get(b->unit, &b->kept[i].ours, &scale, b->bone[i]);   // as the game keeps it, to know it again
    b->kept[i].in = true;
}
static void put_back(Body *b) {
    for (int i = 0; i < BONES; i++)
        if (b->kept[i].in) {
            Mtx m = get_theirs(b, i);
            if (b->kept[i].in)
                game.set(b->unit, &m, b->bone[i]);
            b->kept[i].in = false;
        }
}

static Quat clip_turn(int a, int b, float mix, int bone) {
    const int16_t *p = clip.frame[a].turn[bone], *q = clip.frame[b].turn[bone];
    return qmix((Quat){ p[0], p[1], p[2], p[3] }, (Quat){ q[0], q[1], q[2], q[3] }, mix);
}
static V3 clip_place(const float a[3], const float b[3], float mix, float size) {
    return (V3){ (a[0] + (b[0] - a[0]) * mix) * size, (a[1] + (b[1] - a[1]) * mix) * size, (a[2] + (b[2] - a[2]) * mix) * size };
}

static Quat asked[JOINTS];                  // each joint in the character's space, for the check afterwards

static void put_pose(Body *b, float seconds, float weight) {
    const LinkRest *rest = &LINK_REST[b->age];
    int fa, fb;
    float mix;
    clip_at(seconds, &fa, &fb, &mix);
    Quat q[BONES];
    Mtx theirs[BONES];
    V3 lp[JOINTS];
    for (int i = 0; i < BONES; i++) {
        theirs[i] = get_theirs(b, i);
        q[i] = qunit(qmul(clip_turn(fa, fb, mix, i), rest->q[i]));
        if (i < JOINTS)
            lp[i] = place(&theirs[i]);
    }
    // hips and feet: the clip's movement in Link's leg lengths; each foot under its own hip, so narrow or wide hips don't matter
    float a = root2(dot(lp[J_LEG_2_L], lp[J_LEG_2_L])), c = root2(dot(lp[J_ANKLE_L], lp[J_ANKLE_L])), legs = rest->thigh + rest->shin, most = (a + c) * 0.998f;
    V3 hips = add((V3){ 0, rest->root, 0 }, clip_place(clip.frame[fa].move, clip.frame[fb].move, mix, legs)), foot[2], joint[2];
    float down = 0;
    for (int s = 0; s < 2; s++) {
        foot[s] = add((V3){ s ? -rest->hip_x : rest->hip_x, rest->ankle_y, rest->hip_z }, clip_place(clip.frame[fa].foot[s], clip.frame[fb].foot[s], mix, legs));
        joint[s] = add(hips, turn(q[J_WAIST], lp[s ? J_LEG_1_R : J_LEG_1_L]));
        V3 way = sub(joint[s], foot[s]);                  // hips so far off that the leg can't reach: they come down
        float flat = way.x * way.x + way.z * way.z, high = root2(most * most - flat);
        if (way.y - high > down)
            down = way.y - high;
    }
    hips.y -= down;
    for (int s = 0; s < 2; s++) {
        int thigh = s ? J_LEG_1_R : J_LEG_1_L, shin = thigh + 1, ankle = thigh + 2;
        V3 hip = { joint[s].x, joint[s].y - down, joint[s].z }, way = sub(foot[s], hip), one = unit(way, (V3){ 0, -1, 0 });
        float d = root2(dot(way, way)), least = (a > c ? a - c : c - a) + 0.01f;
        d = d < least ? least : d > most ? most : d;
        V3 t0 = unit(turn(q[thigh], lp[shin]), one), s0 = unit(turn(q[shin], lp[ankle]), one);  // where the clip has them
        V3 knee = add(sub(mul(t0, a), mul(one, a * dot(t0, one))), mul(turn(q[J_WAIST], turn(qconj(rest->q[J_WAIST]), (V3){ 0, 0, 1 })), 0.05f * a));
        knee = unit(sub(knee, mul(one, dot(knee, one))), (V3){ 0, 0, 1 });
        float along = (a * a + d * d - c * c) / (2 * d), out = root2(a * a - along * along);
        V3 k = add(mul(one, along), mul(knee, out));
        q[thigh] = qunit(qmul(between(t0, unit(k, one)), q[thigh]));
        q[shin] = qunit(qmul(between(s0, unit(sub(mul(one, d), k), one)), q[shin]));
    }
    for (int i = 0; i < JOINTS; i++) {
        asked[i] = q[i];
        Quat local = PARENT[i] < 0 ? q[i] : qunit(qmul(qconj(q[(int)PARENT[i]]), q[i]));
        V3 p = i == J_SKL_ROOT ? add(mul(lp[i], 1 - weight), mul(hips, weight)) : lp[i];
        put_ours(b, i, qmix(turn_of(&theirs[i]), local, weight), p);
    }
    for (int i = JOINTS; i < BONES; i++) {
        int n = i - JOINTS, wrist = n >= FINGERS / 2 ? J_WRIST_R : J_WRIST_L;
        Quat up = n % 3 ? q[i - 1] : q[wrist];
        if (n % 3 == 0 && n % 15 >= 3)      // fingers B to E hang on a bone of the palm
            up = qmul(up, rest->palm[n / 15 * 4 + n % 15 / 3 - 1]);
        put_ours(b, i, qmix(turn_of(&theirs[i]), qunit(qmul(qconj(up), q[i])), weight), place(&theirs[i]));
    }
}

static float degrees(Quat a, Quat b) {      // small angles: twice the sine of half of it
    Quat d = qmul(qconj(a), b);
    return 2 * 57.29578f * root2(d.x * d.x + d.y * d.y + d.z * d.z);
}

static void look(Body *b, const Mtx *root, uint64_t took) {
    V3 at = place(root);
    Quat r = turn_of(root);
    Mtx w;
    PoseSeen s = { .us = (float)took * tick_seconds * 1e6f };
    for (int i = 0; i < JOINTS; i++) {
        game.world(b->unit, &w, b->bone[i]);
        V3 p = turn(qconj(r), sub(place(&w), at));
        float d = degrees(qmul(r, asked[i]), turn_of(&w));
        s.wrong = d > s.wrong ? d : s.wrong;
        if (i == J_ANKLE_L || i == J_ANKLE_R) s.ankle[i == J_ANKLE_R] = p;
        if (i == J_SKL_ROOT) s.hips = p;
        if (i == J_HEAD) s.head = p;
    }
    for (int i = 0; i < 2; i++)
        if (b->toe[i] >= 0) {
            game.world(b->unit, &w, b->toe[i]);
            s.toe[i] = place(&w).y - at.y;
        }
    s.count = pose_seen.count + 1;
    *(PoseSeen *)&pose_seen = s;            // only for the log: a torn one is no harm
}

static void calc(void *unit, const Mtx *root, const V3 *scale) {
    Body *b = __atomic_load_n(&body, __ATOMIC_ACQUIRE);
    bool link = b && b->unit == unit && same_bones(b), posed = false;
    uint64_t start = os_tick(), took = 0;
    if (link) {
        union { uint64_t both; float f[2]; } now = { __atomic_load_n(&shown, __ATOMIC_ACQUIRE) };
        posed = __atomic_fetch_add(&unseen, 1, __ATOMIC_RELAXED) < 20 && now.f[1] > 0 && clip.frame;
        if (posed) {
            put_pose(b, now.f[0], now.f[1] > 1 ? 1 : now.f[1]);
            __atomic_store_n(&clean, 0, __ATOMIC_RELEASE);
        } else {
            put_back(b);
        }
        took = os_tick() - start;
    }
    game.calc(unit, root, scale);
    if (posed)
        look(b, root, took);
    else if (link)
        __atomic_fetch_add(&clean, 1, __ATOMIC_RELEASE);
}

// ---- Link's unit ----
static bool is_unit(const uintptr_t *t) {
    if (!t || !kae_readable(t - 2, TABLE_BYTES + 16))
        return false;
    for (int i = 0; i < 5; i++)
        if (t[NEEDED[i].slot / 8] != game.want[i])
            return false;
    return true;
}
static int units(void *actor, void ***list) {
    void *model = ptr_at(ptr_at(ptr_at(actor, (int)game.components), COMPONENTS_MODEL), MODEL_GSYS);
    *list = ptr_at(model, GSYS_UNITS);
    int n = *list ? *(int32_t *)((char *)model + GSYS_COUNT) : 0;
    return n < 0 ? 0 : n > 16 ? 16 : n;
}

const char *pose_take(void *actor) {
    void **list;
    int count = units(actor, &list);
    bool strange = false;
    for (int u = 0; u < count; u++) {
        void *unit = ptr_at(ptr_at(list, u * 8), 0);
        const uintptr_t *from = ptr_at(unit, 0);
        if (body && unit == body->unit && from == &table.slot[2] && same_bones(body))
            return 0;                       // still in place
        if (!is_unit(from)) {
            strange |= from != 0;
            continue;
        }
        static int which;
        Body *b = &bodies[which ^ 1];
        int i;
        for (i = 0; i < BONES && (b->bone[i] = game.find(unit, &BONE_NAMES[i])) >= 0; i++)
            b->kept[i].in = false;
        if (i < BONES || (table.from && table.from != from))
            continue;                       // not his body (his face, say)
        static const char *const TOES[2] = { "Toe_L", "Toe_R" };
        for (i = 0; i < 2; i++)
            b->toe[i] = game.find(unit, &TOES[i]);
        Mtx m;
        V3 scale;
        game.get(unit, &m, &scale, b->bone[J_LEG_2_L]);
        float thigh = root2(dot(place(&m), place(&m)));     // child or adult: the length of the thigh
        if (thigh < 0.1f || thigh > 0.8f)
            continue;
        b->age = thigh > (LINK_REST[0].thigh + LINK_REST[1].thigh) / 2;
        b->unit = unit, b->names = *(void **)((char *)unit + UNIT_NAMES), b->skeleton = *(void **)((char *)unit + UNIT_SKELETON);
        if (!table.from) {
            for (i = 0; i < TABLE_BYTES / 8 + 2; i++)
                table.slot[i] = from[i - 2];
            table.slot[SLOT_CALC / 8 + 2] = (uintptr_t)calc;
            table.from = from;
        }
        which ^= 1;
        pose_show(0, 0);
        clean = 0;
        __atomic_store_n(&body, b, __ATOMIC_RELEASE);
        __atomic_store_n((const uintptr_t **)unit, &table.slot[2], __ATOMIC_RELEASE);
        KAE_LOG("emotes: on Link's bones (%s, unit %d of %d)", b->age ? "adult" : "child", u, count);
        return 0;
    }
    return strange ? "his model isn't free (another mod poses him?)" : "his bones weren't found";
}

void pose_show(float seconds, float weight) {
    union { float f[2]; uint64_t both; } now = { { seconds, weight } };
    __atomic_store_n(&shown, now.both, __ATOMIC_RELEASE);
    __atomic_store_n(&unseen, 0, __ATOMIC_RELAXED);
}

bool pose_release(void *actor) {
    if (!body)
        return true;
    if (!__atomic_load_n(&clean, __ATOMIC_ACQUIRE))
        return false;                       // his own locals aren't back yet
    void **list;
    int count = units(actor, &list);
    for (int u = 0; u < count; u++) {       // only a unit he still has
        void *unit = ptr_at(ptr_at(list, u * 8), 0);
        if (unit == body->unit && ptr_at(unit, 0) == &table.slot[2])
            __atomic_store_n((const uintptr_t **)unit, table.from, __ATOMIC_RELEASE);
    }
    pose_forget();
    KAE_LOG("emotes: Link's bones are the game's again");
    return true;
}

void pose_forget(void) { __atomic_store_n(&body, (Body *)0, __ATOMIC_RELEASE); }

bool pose_init(void) {
    char *base = (char *)kae_game_base();
    for (int i = 0; i < 5; i++) {
        void *named = kae_sym(NEEDED[i].name);
        game.want[i] = named ? (uintptr_t)named : (uintptr_t)(base + NEEDED[i].offset);
    }
    game.find = (int (*)(void *, const char *const *))game.want[0];
    game.set = (void (*)(void *, const Mtx *, int))game.want[1];
    game.get = (void (*)(void *, Mtx *, V3 *, int))game.want[2];
    game.world = (void (*)(void *, Mtx *, int))game.want[3];
    game.calc = (void (*)(void *, const Mtx *, const V3 *))game.want[4];
    game.components = kae_field("Actor.components");
    return base && game.components >= 0;
}
