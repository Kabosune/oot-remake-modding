// SPDX-License-Identifier: GPL-3.0-only
// A stand-in for the game's model unit with all of Link's bones: locals, worlds and the five functions a mod uses. Included after a mod's
// code (its Mtx, V3 and SLOT_ numbers).
#pragma once
#include <stdio.h>
#include <string.h>
#if defined(_WIN32)
#define API __declspec(dllexport)
#else
#define API __attribute__((visibility("default")))
#endif

enum { LOOK_BONES = 400 };
typedef struct { uintptr_t *table; char pad[0x40]; void *ignores_root; char pad2[0x100]; int bones; const char *name[LOOK_BONES]; int parent[LOOK_BONES]; Mtx rest[LOOK_BONES], local[LOOK_BONES], world[LOOK_BONES]; } Unit;
_Static_assert(offsetof(Unit, ignores_root) == 0x48, "field");
static Unit look_units[2];
static struct { uintptr_t gap[2], slot[TABLE_BYTES / 8]; } look_table;
static void *unit_at[1], *unit_list[1], *model[16], *components[4], *look_actor[4];

static int look_find(void *u, const char *const *name) {
    Unit *x = u;
    for (int i = 0; i < x->bones; i++) if (!strcmp(x->name[i], *name)) return i;
    return -1;
}
static void look_set(void *u, const Mtx *m, int bone) { ((Unit *)u)->local[bone] = *m; }
static void look_get(void *u, Mtx *m, V3 *scale, int bone) { *m = ((Unit *)u)->local[bone]; *scale = (V3){ 1, 1, 1 }; }
static void look_world(void *u, Mtx *m, int bone) { *m = ((Unit *)u)->world[bone]; }
static Mtx after(const Mtx *a, const Mtx *b) {
    Mtx r;
    for (int i = 0; i < 3; i++)
        for (int k = 0; k < 4; k++) r.m[i][k] = a->m[i][0] * b->m[0][k] + a->m[i][1] * b->m[1][k] + a->m[i][2] * b->m[2][k] + (k == 3 ? a->m[i][3] : 0);
    return r;
}
static void look_calc(void *u, const Mtx *root, const V3 *scale) {
    Unit *x = u;
    (void)scale;
    for (int i = 0; i < x->bones; i++) x->world[i] = after(x->parent[i] < 0 ? root : &x->world[x->parent[i]], &x->local[i]);
}
int kae_readable(const void *p, size_t n) { (void)n; return p != 0; }
const char *kae_game_version(void) { return "1.1.1"; }
uintptr_t kae_game_base(void) { return 0x10000; }
int64_t kae_field(const char *name) { (void)name; return 8; }
void *kae_sym(const char *name) { (void)name; return 0; }

API void look_bone(int unit, int i, const char *name, int parent, const float *local) {
    Unit *u = &look_units[unit];
    u->name[i] = strdup(name), u->parent[i] = parent, u->bones = i + 1;
    memcpy(&u->rest[i], local, sizeof(Mtx));
}
// Link's actor with this unit as his only model.
static void look_attach(Unit *u) {
    static int skeletons;                    // another one each time, so that nothing of the last Link is kept
    static void *holder[8];
    static const int slots[5] = { SLOT_FIND, SLOT_SET_LOCAL, SLOT_GET_LOCAL, SLOT_GET_WORLD, SLOT_CALC };
    void *const with[5] = { (void *)look_find, (void *)look_set, (void *)look_get, (void *)look_world, (void *)look_calc };
    for (int i = 0; i < 5; i++) look_table.slot[slots[i] / 8] = (uintptr_t)with[i];
    u->table = look_table.slot, *(void **)((char *)u + UNIT_SKELETON) = (void *)(uintptr_t)++skeletons;
    unit_at[0] = u, unit_list[0] = unit_at, model[GSYS_UNITS / 8] = unit_list, *(int32_t *)((char *)model + GSYS_COUNT) = 1;
    holder[MODEL_GSYS / 8] = model, components[COMPONENTS_MODEL / 8] = holder, look_actor[1] = components;
    memcpy(u->local, u->rest, sizeof u->rest);
}
