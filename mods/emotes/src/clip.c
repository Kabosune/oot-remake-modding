// SPDX-License-Identifier: GPL-3.0-only
// Emotes: a dance as tools/bake.py writes it (.kemote).
#include "emotes.h"

typedef struct { char magic[4]; uint16_t version, bones; uint32_t frames, loop_from; float fps; uint32_t loops; char name[32]; } Head;
_Static_assert(sizeof(Head) == CLIP_HEAD && sizeof(ClipFrame) == 436, "as tools/bake.py writes them");

Clip clip;

static bool near0(float v, float most) { return v > -most && v < most; }     // false for NaN

bool clip_head(const void *data, int64_t size) {
    const Head *h = data;
    return h->magic[0] == 'K' && h->magic[1] == 'E' && h->magic[2] == 'M' && h->magic[3] == 'O' && h->version == 1 && h->bones == CLIP_BONES &&
           h->frames && h->frames <= CLIP_MOST / sizeof(ClipFrame) && size == (int64_t)(sizeof *h + h->frames * sizeof(ClipFrame)) &&
           h->fps >= 1 && h->fps <= 240 && h->loops <= 1 && h->loop_from < h->frames;
}

bool clip_parse(const void *data, size_t size) {
    const Head *h = data;
    clip.frame = 0;
    if (size < sizeof *h || !clip_head(data, (int64_t)size))
        return false;
    const ClipFrame *f = (const ClipFrame *)(h + 1);
    for (uint32_t i = 0; i < h->frames; i++) {
        for (int k = 0; k < 9; k++)
            if (!near0(k < 3 ? f[i].move[k] : f[i].foot[(k - 3) / 3][k % 3], 3))
                return false;
        for (int b = 0; b < CLIP_BONES; b++) {
            float n = 0;
            for (int k = 0; k < 4; k++)
                n += (float)f[i].turn[b][k] * (float)f[i].turn[b][k] / (32767.0f * 32767.0f);
            if (!(n > 0.98f && n < 1.02f))
                return false;
        }
    }
    clip = (Clip){ .frames = (int)h->frames, .loop_from = (int)h->loop_from, .fps = h->fps, .loops = h->loops };
    __atomic_store_n(&clip.frame, f, __ATOMIC_RELEASE);
    return true;
}

bool clip_at(float seconds, int *a, int *b, float *mix) {
    float x = seconds * clip.fps;
    if (!(x >= 0))
        x = 0;
    int i = x < 1e9f ? (int)x : 1000000000, span = clip.frames - clip.loop_from;
    *mix = x - (float)i;
    if (clip.loops) {
        if (i >= clip.frames)
            i = clip.loop_from + (i - clip.loop_from) % span;
        *a = i, *b = i + 1 < clip.frames ? i + 1 : clip.loop_from;
        return true;
    }
    bool over = i >= clip.frames - 1;
    *a = over ? clip.frames - 1 : i, *b = over ? *a : i + 1;
    return !over;
}
