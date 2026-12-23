// Emotes: the clip file, sd:/kaegae/emotes/emote.kemote, made by tools/bake.py.
#include "emotes.h"

typedef struct { void *handle; } File;
uint32_t fs_mount(const char *name) __asm__("_ZN2nn2fs19MountSdCardForDebugEPKc");
uint32_t fs_open(File *out, const char *path, int mode) __asm__("_ZN2nn2fs8OpenFileEPNS0_10FileHandleEPKci");
uint32_t fs_read(size_t *got, File f, int64_t at, void *to, size_t size) __asm__("_ZN2nn2fs8ReadFileEPmNS0_10FileHandleElPvm");
void fs_close(File f) __asm__("_ZN2nn2fs9CloseFileENS0_10FileHandleE");
void fs_abort_on_error(bool on) __asm__("_ZN2nn2fs19SetEnabledAutoAbortEb");

typedef struct { char magic[4]; uint16_t version, bones; uint32_t frames, loop_from; float fps; uint32_t loops; char name[32]; } Head;
_Static_assert(sizeof(Head) == 56 && sizeof(ClipFrame) == 436, "as tools/bake.py writes them");
enum { MOST = 1 << 20 };                    // a megabyte is over a minute at 30 frames a second
static _Alignas(16) uint8_t file[MOST];

Clip clip;

static bool near0(float v, float most) { return v > -most && v < most; }     // false for NaN

bool clip_parse(const void *data, size_t size) {
    const Head *h = data;
    clip.frame = 0;
    if (size < sizeof *h || h->magic[0] != 'K' || h->magic[1] != 'E' || h->magic[2] != 'M' || h->magic[3] != 'O' || h->version != 1 ||
        h->bones != CLIP_BONES || !h->frames || h->frames > MOST / sizeof(ClipFrame) || size != sizeof *h + h->frames * sizeof(ClipFrame) ||
        !(h->fps >= 1 && h->fps <= 240) || h->loops > 1 || h->loop_from >= h->frames)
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
    for (int i = 0; i < 31; i++)
        clip.name[i] = h->name[i] >= 32 && h->name[i] < 127 ? h->name[i] : 0;
    clip.frame = f;
    return true;
}

bool clip_load(void) {
    static int tried;                       // the SD card is only asked once
    if (tried++)
        return clip.frame != 0;
    File f;
    size_t got = 0;
    fs_abort_on_error(false);
    uint32_t mounted = fs_mount("kaeemote"), opened = mounted ? 1 : fs_open(&f, "kaeemote:/kaegae/emotes/emote.kemote", 1), read = 1;
    if (!opened) {
        read = fs_read(&got, f, 0, file, sizeof file);
        fs_close(f);
    }
    fs_abort_on_error(true);
    if (mounted || opened || read)
        KAE_LOG("emotes: no emote: kaegae/emotes/emote.kemote on the SD card couldn't be read (mount 0x%x, open 0x%x, read 0x%x)", mounted, opened, read);
    else if (!clip_parse(file, got))
        KAE_LOG("emotes: kaegae/emotes/emote.kemote isn't an emote this version can play (%d bytes)", (int)got);
    else
        KAE_LOG("emotes: '%s', %d frames at %.1f a second%s", clip.name, clip.frames, (double)clip.fps, clip.loops ? ", loops" : "");
    return clip.frame != 0;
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
