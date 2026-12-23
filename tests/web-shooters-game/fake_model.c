// A stand-in for Link's model unit (gsys::ModelUnit), for tests/test_web_shooters_game.py. The test puts jumps to these five
// functions where the real ones sit in main, and fills in the bones from tools/anim/link.json. Field offsets are the real ones.
#include <stdint.h>

typedef struct { float m[12]; } Mtx;
enum { MAX_BONES = 128 };
typedef struct {
    int bones, parent[MAX_BONES];
    char name[MAX_BONES][24];
    Mtx local[MAX_BONES], world[MAX_BONES];
} Skeleton;
Skeleton model_skeleton[2];                 // child, adult
int model_calcs, model_bad;                 // bad: a bone that doesn't exist, as real code would write past the end

#define SKELETON(unit) (*(Skeleton **)((char *)(unit) + 0xF8))

static Mtx times(const Mtx *a, const Mtx *b) {
    Mtx r;
    for (int i = 0; i < 3; i++)
        for (int k = 0; k < 4; k++)
            r.m[i * 4 + k] = a->m[i * 4] * b->m[k] + a->m[i * 4 + 1] * b->m[4 + k] + a->m[i * 4 + 2] * b->m[8 + k] + (k == 3 ? a->m[i * 4 + 3] : 0);
    return r;
}
static int right(void *unit, int bone) {
    if (bone >= 0 && bone < SKELETON(unit)->bones)
        return 1;
    model_bad++;
    return 0;
}

int model_find(void *unit, const char *const *name) {
    Skeleton *s = *(Skeleton **)((char *)unit + 0xD8);
    for (int i = 0; i < s->bones; i++) {
        const char *a = s->name[i], *b = *name;
        while (*a && *a == *b) a++, b++;
        if (*a == *b)
            return i;
    }
    return -1;
}
void model_set_local(void *unit, const Mtx *m, int bone) { if (right(unit, bone)) SKELETON(unit)->local[bone] = *m; }
void model_get_local(void *unit, Mtx *m, float scale[3], int bone) {
    if (right(unit, bone)) *m = SKELETON(unit)->local[bone];
    scale[0] = scale[1] = scale[2] = 1;
}
void model_get_world(void *unit, Mtx *m, int bone) { if (right(unit, bone)) *m = SKELETON(unit)->world[bone]; }
void model_calc(void *unit, const Mtx *root, const float scale[3]) {
    (void)scale;
    Skeleton *s = SKELETON(unit);
    model_calcs++;
    for (int b = 0; b < s->bones; b++)
        s->world[b] = times(s->parent[b] < 0 ? root : &s->world[s->parent[b]], &s->local[b]);
}
