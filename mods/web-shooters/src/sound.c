// SPDX-License-Identifier: GPL-3.0-only
// Web Shooters: the sounds. What sounds when, and how each loop follows the swing, is ported from GTA-6-Webshooters by
// dreddsy, GPL-3.0, https://github.com/dreddsy/GTA-6-Webshooters commit 59bf974 (swingSound() in its script).
// None of its sound files are used: every sound here is worked out sample by sample from noise and sines below.
//
// Two ways out: our own stereo stream next to the game's (nn::audio's output stream, which main imports itself), or,
// if that can't be opened, Link's own sounds by name through strand.c. tools/render_sounds.py writes these to .wav.
#include <kaegae.h>
#include "web.h"

enum { RATE = 48000, BUFFER = 4800, WANT = 2880, CHUNK = 480, VOICES = 12, LOOPS = 6 };   // frames; 60 ms are kept ready

int web_opt_own_sounds = 1;              // 0 = the game's sounds only

bool web_link_can_emit(void);            // strand.c
void web_link_emit(const char *name, int kind, void *keep);
bool web_link_loop_alive(const void *keep);
void web_link_stop(void *keep);
void web_link_handles_clear(void *keep);

// ---------------------------------------------------------------- the synthesiser: no game calls

typedef struct { uint32_t event; float delay, time, attack, from, to, q, gain; bool tone; } Layer;     // from .. to: Hz
static const Layer layers[] = {
    // shoot: a short bright spit, a falling chirp, a thin tail running away
    { WEB_EV_FIRE, 0, 0.13f, 0.002f, 5200, 1500, 0.45f, 0.95f, false }, { WEB_EV_FIRE, 0, 0.07f, 0.001f, 1900, 420, 0, 0.30f, true },
    { WEB_EV_FIRE, 0.03f, 0.26f, 0.04f, 2400, 4200, 0.30f, 0.30f, false },
    // the web takes the weight: a twang and a whoosh
    { WEB_EV_SWING_START, 0, 0.16f, 0.004f, 240, 150, 0, 0.32f, true }, { WEB_EV_SWING_START, 0, 0.55f, 0.16f, 420, 1500, 0.50f, 0.70f, false },
    // can't: two dull clicks
    { WEB_EV_CANNOT, 0, 0.05f, 0.001f, 330, 190, 0, 0.45f, true }, { WEB_EV_CANNOT, 0, 0.03f, 0.001f, 2400, 1200, 0.5f, 0.35f, false },
    { WEB_EV_CANNOT, 0.09f, 0.05f, 0.001f, 270, 150, 0, 0.40f, true }, { WEB_EV_CANNOT, 0.09f, 0.03f, 0.001f, 2000, 1000, 0.5f, 0.30f, false },
    // on: a strap, then a click up. off: the other way round
    { WEB_EV_EQUIP, 0, 0.17f, 0.03f, 1300, 3200, 0.45f, 0.50f, false }, { WEB_EV_EQUIP, 0.15f, 0.09f, 0.002f, 620, 940, 0, 0.32f, true },
    { WEB_EV_EQUIP, 0.15f, 0.03f, 0.001f, 4200, 2600, 0.5f, 0.45f, false },
    { WEB_EV_UNEQUIP, 0, 0.09f, 0.002f, 900, 560, 0, 0.30f, true }, { WEB_EV_UNEQUIP, 0, 0.03f, 0.001f, 3800, 2200, 0.5f, 0.40f, false },
    { WEB_EV_UNEQUIP, 0.05f, 0.19f, 0.03f, 3000, 1100, 0.45f, 0.45f, false },
    { WEB_EV_LAND, 0, 0.17f, 0.003f, 118, 52, 0, 0.75f, true }, { WEB_EV_LAND, 0, 0.22f, 0.004f, 900, 220, 0.7f, 0.60f, false },
    { WEB_EV_HIT, 0, 0.13f, 0.002f, 180, 68, 0, 0.80f, true }, { WEB_EV_HIT, 0, 0.16f, 0.002f, 1700, 300, 0.7f, 0.75f, false },
    { WEB_EV_RELEASE, 0, 0.12f, 0.004f, 3600, 1600, 0.4f, 0.28f, false },
};
enum { LAYERS = sizeof layers / sizeof *layers };

typedef struct { float low, band; } Filter;
typedef struct { const Layer *l; float t, pitch, phase, gain; Filter f; } Voice;
typedef struct { float vol, want; Filter a, b; float slow, grit, sway, pan; } Loop;

static struct { Voice voice[VOICES]; Loop loop[LOOPS]; uint32_t rnd; float t, dull; } s = { .rnd = 0x1234567 };

static float white(void) { s.rnd ^= s.rnd << 13; s.rnd ^= s.rnd >> 17; s.rnd ^= s.rnd << 5; return (float)(int32_t)s.rnd * (1 / 2147483648.0f); }
static float clamp(float v, float lo, float hi) { return !(v > lo) ? lo : v > hi ? hi : v; }
static float sine(float x) {             // x in turns
    x -= (float)(int)x; if (x < 0) x += 1;
    x = x < 0.25f ? x * 4 : x < 0.75f ? 2 - x * 4 : x * 4 - 4;
    return x * (1.5707963f - x * x * (0.6459641f - x * x * (0.0796926f - x * x * 0.0046818f)));
}
static float band(Filter *f, float in, float hz, float q) {      // q: 0 narrow .. 1 wide
    float k = clamp(6.2831853f * hz / RATE, 0, 0.8f);
    f->low += k * f->band;
    f->band += k * (in - f->low - (0.05f + q) * f->band);
    if (!(f->band < 100 && f->band > -100)) f->low = f->band = 0;
    return f->band * (0.05f + q);
}

void web_synth_event(uint32_t events, float volume) {
    float pitch = 1 + 0.07f * white();   // no two shots are quite the same
    for (int i = 0; i < LAYERS; i++) {
        if (!(events & layers[i].event)) continue;
        Voice *to = &s.voice[0];         // a free voice, or the one nearest its end
        for (int k = 0; k < VOICES; k++) {
            Voice *v = &s.voice[k];
            if (!v->l) { to = v; break; }
            if (v->l->delay + v->l->time - v->t < to->l->delay + to->l->time - to->t) to = v;
        }
        *to = (Voice){ .l = &layers[i], .pitch = pitch, .gain = volume };
    }
}

void web_synth_loops(const float want[LOOPS]) { for (int i = 0; i < LOOPS; i++) s.loop[i].want = clamp(want[i], 0, 1); }

static float voice(Voice *v) {
    const Layer *l = v->l;
    v->t += 1.0f / RATE;
    float t = v->t - l->delay, k = t / l->time;
    if (t < 0) return 0;
    if (k >= 1) { v->l = 0; return 0; }
    float hz = (l->from + (l->to - l->from) * k * (2 - k)) * v->pitch, e = (1 - k) * (1 - k) * clamp(t / l->attack, 0, 1);
    if (l->tone) { v->phase += hz / RATE; if (v->phase >= 1) v->phase -= 1; return sine(v->phase) * e * l->gain * v->gain; }
    return band(&v->f, white(), hz, l->q) * 2.2f * e * l->gain * v->gain;
}

// The slow swaying of a loop, worked out once for every SWAY samples: nothing in it is faster than three times a second
enum { SWAY = 32 };
static void sway(int i, Loop *l) {
    l->sway = 1 + 0.18f * sine(s.t * (0.31f + 0.13f * (float)i)) + 0.09f * sine(s.t * (1.13f + 0.21f * (float)i));
    l->pan = 0.35f * sine(s.t * (0.17f + 0.07f * (float)i) + 0.2f * (float)i);
}

// The loops in WebOut's order: rushing down, rushing along, rope, speed, the lowest point, skid. *wide is the stereo part.
static float loop(int i, Loop *l, float *wide) {
    l->vol += (l->want - l->vol) * (1.0f / (0.05f * RATE));
    if (l->vol < 0.0005f && l->want <= 0) { l->vol = 0; return 0; }
    float v = l->vol, n = white(), sway = l->sway, out;
    switch (i) {
    case 0: out = band(&l->a, n, (260 + 380 * v) * sway, 0.55f) * 2.6f; break;
    case 1: out = band(&l->a, n, (520 + 620 * v) * sway, 0.45f) * 2.4f; break;
    case 2: {                            // small strained creaks, at random times
        if (l->slow <= 0) { l->slow = 0.03f + 0.11f * (white() + 1); l->grit = 0.4f + 0.3f * (white() + 1); }
        l->slow -= 1.0f / RATE; l->grit *= 0.9997f;
        out = band(&l->a, n * l->grit, (210 + 90 * v) * sway, 0.03f) * 26 + band(&l->b, n * l->grit, 1350 * sway, 0.1f) * 1.6f;
        break;
    }
    case 3: out = band(&l->a, n, (800 + 1500 * v) * sway, 0.6f) * 2.0f; break;
    case 4: out = band(&l->a, n, 130 * sway, 0.5f) * 5.0f; break;
    default:                             // grit over a low scrape
        if (l->slow <= 0) { l->slow = 0.004f + 0.012f * (white() + 1); l->grit = white() * 0.5f + 0.6f; }
        l->slow -= 1.0f / RATE;
        out = band(&l->a, n * l->grit, 2100 * sway, 0.7f) * 1.7f + band(&l->b, n, 300, 0.5f) * 2.0f;
    }
    out *= v * 0.5f;
    *wide += out * l->pan;
    return out;
}

void web_synth_render(int16_t *out, int frames, float volume) {
    const float loud = 0.55f * clamp(volume, 0, 2);
    for (int n = 0; n < frames; n++) {
        float v = 0, wide = 0;
        s.t += 1.0f / RATE; if (s.t > 100) s.t -= 100;
        if (n % SWAY == 0) for (int i = 0; i < LOOPS; i++) if (s.loop[i].vol > 0 || s.loop[i].want > 0) sway(i, &s.loop[i]);
        for (int i = 0; i < VOICES; i++) if (s.voice[i].l) v += voice(&s.voice[i]);
        for (int i = 0; i < LOOPS; i++) v += loop(i, &s.loop[i], &wide);
        for (int side = 0; side < 2; side++) {
            float x = (side ? v - wide : v + wide) * loud;
            x = clamp(x, -1.5f, 1.5f); x -= x * x * x * (4.0f / 27);     // rounds off instead of clipping
            out[n * 2 + side] = (int16_t)(x * 32000);
        }
    }
}

// ---------------------------------------------------------------- our own stream
// Read from the two places in main that open one (main+0x1023CB0 and main+0x3B616F0): the default virtual output, format
// { type 2 = 16 bit, channels, rate }, the whole buffer in frames, and the same less 5 ms. The buffer size is the formula at
// main+0x36D65A0. OutputStreamType is at most 0x350 bytes there and the event starts right behind it.

#define WEAK __attribute__((weak))
typedef struct { uint32_t type, channels, rate; } StreamFormat;
extern WEAK int _ZN2nn5audio29GetDefaultVirtualOutputDeviceEPNS0_15AudioDeviceNameE(void *name);
extern WEAK int _ZN2nn5audio16OpenOutputStreamEPNS0_16OutputStreamTypeEPNS_2os11SystemEventEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEii(
    void *stream, void *event, void *buffer, size_t size, const void *name, const StreamFormat *format, int frames, int mark);
extern WEAK int _ZN2nn5audio17StartOutputStreamEPNS0_16OutputStreamTypeE(void *stream);
extern WEAK void _ZN2nn5audio17CloseOutputStreamEPNS0_16OutputStreamTypeE(void *stream);
extern WEAK int _ZN2nn5audio29GetOutputStreamFreeFrameCountEPKNS0_16OutputStreamTypeE(const void *stream);
extern WEAK int _ZN2nn5audio17WriteOutputStreamEPNS0_16OutputStreamTypeEPKvi(void *stream, const void *data, int frames);
extern WEAK void *aligned_alloc(size_t align, size_t size);

static enum { UNTRIED, OPEN, NONE } stream_state;
static _Alignas(64) uint8_t stream[0x400], event[0x100], device[0x200];
static _Alignas(16) uint8_t wind[16], skid[16];      // the game's own loops, as strand.c's handles

static void open_stream(void) {
    stream_state = NONE;
    if (!_ZN2nn5audio29GetDefaultVirtualOutputDeviceEPNS0_15AudioDeviceNameE || !_ZN2nn5audio17StartOutputStreamEPNS0_16OutputStreamTypeE ||
        !_ZN2nn5audio16OpenOutputStreamEPNS0_16OutputStreamTypeEPNS_2os11SystemEventEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEii ||
        !_ZN2nn5audio29GetOutputStreamFreeFrameCountEPKNS0_16OutputStreamTypeE || !_ZN2nn5audio17CloseOutputStreamEPNS0_16OutputStreamTypeE ||
        !_ZN2nn5audio17WriteOutputStreamEPNS0_16OutputStreamTypeEPKvi || !aligned_alloc) {
        web_log("sounds: the system's audio functions weren't found: the game's own sounds instead");
        return;
    }
    static const StreamFormat format = { 2, 2, RATE };
    size_t size = ((size_t)BUFFER * 4 + 0x217F) & ~(size_t)0xFFF;
    void *buffer = aligned_alloc(0x1000, size);      // from the game's heap: the audio service maps it
    if (!buffer) { web_log("sounds: no memory for the stream"); return; }
    _ZN2nn5audio29GetDefaultVirtualOutputDeviceEPNS0_15AudioDeviceNameE(device);
    int r = _ZN2nn5audio16OpenOutputStreamEPNS0_16OutputStreamTypeEPNS_2os11SystemEventEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEii(
        stream, event, buffer, size, device, &format, BUFFER, BUFFER - RATE / 200);
    if (r) { web_log("sounds: no stream of our own (%x): the game's own sounds instead", (unsigned)r); return; }
    r = _ZN2nn5audio17StartOutputStreamEPNS0_16OutputStreamTypeE(stream);
    if (r) {
        _ZN2nn5audio17CloseOutputStreamEPNS0_16OutputStreamTypeE(stream);
        web_log("sounds: the stream didn't start (%x): the game's own sounds instead", (unsigned)r);
        return;
    }
    stream_state = OPEN;
    web_log("sounds: own stream open");
}

static void feed(float volume) {
    static int16_t data[CHUNK * 2];
    int ready = BUFFER - _ZN2nn5audio29GetOutputStreamFreeFrameCountEPKNS0_16OutputStreamTypeE(stream);
    if (ready < 0 || ready > BUFFER) return;
    while (ready < WANT) {
        int n = WANT - ready < CHUNK ? WANT - ready : CHUNK;
        web_synth_render(data, n, volume);
        int wrote = _ZN2nn5audio17WriteOutputStreamEPNS0_16OutputStreamTypeEPKvi(stream, data, n);
        if (wrote < n) break;
        ready += n;
    }
}

// ---------------------------------------------------------------- the game's sounds, on Link

static void hold(void *keep, const char *name, bool on, bool *asked) {
    if (on && !*asked) { *asked = true; web_link_emit(name, 1, keep); }
    else if (!on && *asked) { *asked = false; web_link_stop(keep); }
}

static void game_sounds(const WebOut *out) {     // names from Link's list in slink2: read from the files, not heard yet
    static const struct { uint32_t event; const char *name; } own[] = {
        { WEB_EV_FIRE, "LiftThrow" }, { WEB_EV_SWING_START, "JumpAttack_ClothShake" }, { WEB_EV_CANNOT, "EquipmentNoise_Weak" },
        { WEB_EV_EQUIP, "Equip" }, { WEB_EV_UNEQUIP, "UnEquip" }, { WEB_EV_LAND, "EquipmentNoise_Land" }, { WEB_EV_HIT, "WallHit" },
    };
    static bool wind_on, skid_on;
    for (unsigned i = 0; i < sizeof own / sizeof *own; i++) if (out->events & own[i].event) web_link_emit(own[i].name, 1, 0);
    float rush = out->loop_speed > out->loop_vertical ? out->loop_speed : out->loop_vertical;
    hold(wind, "Falling_Wind", wind_on ? rush > 0.1f : rush > 0.25f, &wind_on);
    hold(skid, "Slide", skid_on ? out->loop_skid > 0.05f : out->loop_skid > 0.12f, &skid_on);
}

bool web_sound_init(void) {
    web_link_handles_clear(wind); web_link_handles_clear(skid);
    return true;
}

void web_sound_tick(const WebOut *out, float volume) {
    static bool quiet = true;
    bool busy = out->mode != WEB_OFF || out->events;
    if (busy && web_opt_own_sounds && stream_state == UNTRIED) open_stream();      // not before the first use
    bool own = web_opt_own_sounds && stream_state == OPEN;
    static const WebOut silence;
    game_sounds(own || volume <= 0 ? &silence : out);
    if (stream_state != OPEN) return;
    float want[LOOPS] = { 0 };
    if (own) {
        web_synth_event(out->events, 1);
        want[0] = out->loop_vertical; want[1] = out->loop_horizontal; want[2] = out->loop_rope;
        want[3] = out->loop_speed; want[4] = out->loop_lowest; want[5] = out->loop_skid;
    }
    web_synth_loops(want);
    bool sounding = busy;                // let everything ring out, then stop writing
    for (int i = 0; i < VOICES; i++) sounding |= s.voice[i].l != 0;
    for (int i = 0; i < LOOPS; i++) sounding |= s.loop[i].vol > 0;
    if (sounding || !quiet) feed(volume);
    quiet = !sounding;
}
