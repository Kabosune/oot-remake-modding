// SPDX-License-Identifier: GPL-3.0-only
// PC test for Web Shooters' sounds (sound.c): the made samples, and the stream with a fake of the system's audio out.
#include <kaegae.h>
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../mods/web-shooters/src/web.h"

enum { RATE = 48000 };
extern int web_opt_own_sounds;
void web_synth_event(uint32_t events, float volume);
void web_synth_loops(const float want[6]);
void web_synth_render(int16_t *out, int frames, float volume);

static int failed, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { failed++; printf("FAIL %d: %s  ", __LINE__, #c); printf(__VA_ARGS__); printf("\n"); } } while (0)

static char last_log[256];
void web_log(const char *fmt, ...) { va_list a; va_start(a, fmt); vsnprintf(last_log, sizeof last_log, fmt, a); va_end(a); }

static char emitted[64][40]; static int emit_count, stops;
bool web_link_can_emit(void) { return true; }
void web_link_emit(const char *name, int kind, void *keep) { (void)keep; if (kind == 1) snprintf(emitted[emit_count++ % 64], 40, "%s", name); }
bool web_link_loop_alive(const void *keep) { (void)keep; return true; }
void web_link_stop(void *keep) { (void)keep; stops++; }
void web_link_handles_clear(void *keep) { memset(keep, 0, 16); }

// the system's audio out: holds up to 4800 frames, plays what it is told to
static int held, wrote, opens, open_result, size_seen, late; static int16_t loudest;
int _ZN2nn5audio29GetDefaultVirtualOutputDeviceEPNS0_15AudioDeviceNameE(void *n) { memcpy(n, "out", 4); return 0; }
int _ZN2nn5audio16OpenOutputStreamEPNS0_16OutputStreamTypeEPNS_2os11SystemEventEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEii(
    void *s, void *e, void *b, size_t size, const void *n, const void *f, int frames, int mark) {
    const uint32_t *format = f; opens++; size_seen = (int)size; (void)s; (void)e;
    CHECK(((uintptr_t)b & 0xFFF) == 0 && !strcmp(n, "out") && format[0] == 2 && format[1] == 2 && format[2] == RATE && frames == 4800 && mark == 4560, "how it is opened");
    return open_result;
}
int _ZN2nn5audio17StartOutputStreamEPNS0_16OutputStreamTypeE(void *s) { (void)s; return 0; }
void _ZN2nn5audio17CloseOutputStreamEPNS0_16OutputStreamTypeE(void *s) { (void)s; }
int _ZN2nn5audio29GetOutputStreamFreeFrameCountEPKNS0_16OutputStreamTypeE(const void *s) { (void)s; return 4800 - held; }
int _ZN2nn5audio17WriteOutputStreamEPNS0_16OutputStreamTypeEPKvi(void *s, const void *d, int n) {
    (void)s; const int16_t *v = d; for (int i = 0; i < n * 2; i++) if (abs(v[i]) > loudest) loudest = (int16_t)abs(v[i]);
    CHECK(held + n <= 4800, "never too much"); held += n; wrote += n; return n;
}
#ifdef _WIN32
void *_aligned_malloc(size_t, size_t);
void *aligned_alloc(size_t a, size_t n) { return _aligned_malloc(n, a); }
#endif

static int16_t pcm[RATE * 4 * 2];
static float level(int from, int n, float *peak) {
    double sum = 0; *peak = 0;
    for (int i = from * 2; i < (from + n) * 2; i++) { double v = pcm[i] / 32768.0; sum += v * v; if (fabs(v) > *peak) *peak = (float)fabs(v); }
    return (float)sqrt(sum / (n * 2));
}
static float pitch(int from, int n) {        // crossings of zero a second, over two: low sounds low, high sounds high
    int c = 0; for (int i = from + 1; i < from + n; i++) c += (pcm[i * 2] < 0) != (pcm[i * 2 - 2] < 0);
    return (float)c * RATE / 2 / (float)n;
}

static void test_samples(void) {
    static const struct { uint32_t e; const char *n; } ev[] = { { WEB_EV_FIRE, "shoot" }, { WEB_EV_SWING_START, "swing" }, { WEB_EV_CANNOT, "cannot" },
        { WEB_EV_EQUIP, "on" }, { WEB_EV_UNEQUIP, "off" }, { WEB_EV_LAND, "land" }, { WEB_EV_HIT, "hit" }, { WEB_EV_RELEASE, "release" } };
    float peak, zero[6] = { 0 };
    for (unsigned i = 0; i < sizeof ev / sizeof *ev; i++) {
        web_synth_event(ev[i].e, 1); web_synth_render(pcm, RATE, 1);
        float r = level(0, RATE / 5, &peak);
        printf("  %-8s peak %.2f  level %.3f  %5.0f Hz\n", ev[i].n, peak, r, pitch(0, RATE / 10));
        CHECK(peak > 0.05f && peak < 0.97f && r > 0.005f, "%s", ev[i].n);
        CHECK(abs(pcm[0]) < 3000, "%s starts without a click: %d", ev[i].n, pcm[0]);
        level(RATE * 7 / 10, RATE / 10, &peak); CHECK(peak == 0, "%s ends: %f", ev[i].n, peak);
    }
    static const char *const loops[6] = { "down", "along", "rope", "speed", "lowest", "skid" };
    for (int i = 0; i < 6; i++) {
        float want[6] = { 0 }, half, full;
        want[i] = 0.4f; web_synth_loops(want); web_synth_render(pcm, RATE * 2, 1); half = level(RATE, RATE, &peak);
        want[i] = 1; web_synth_loops(want); web_synth_render(pcm, RATE * 2, 1); full = level(RATE, RATE, &peak);
        printf("  %-8s peak %.2f  level %.3f, at 0.4: %.3f  %5.0f Hz\n", loops[i], peak, full, half, pitch(RATE, RATE));
        CHECK(full > 0.015f && full < 0.35f && peak < 0.98f, "%s", loops[i]); CHECK(half < full * 0.75f && half > 0, "%s follows its volume", loops[i]);
        web_synth_loops(zero); web_synth_render(pcm, RATE * 2, 1); level(RATE, RATE, &peak); CHECK(peak == 0, "%s stops: %f", loops[i], peak);
    }
    float all[6] = { 1, 1, 1, 1, 1, 1 };
    web_synth_loops(all); web_synth_event(~0u, 1); web_synth_render(pcm, RATE, 2); level(0, RATE, &peak); CHECK(peak <= 0.98f, "all at once: %f", peak);
    float bad[6] = { NAN, -5, 9, NAN, 0, 0 };
    web_synth_loops(bad); web_synth_render(pcm, RATE, 1); web_synth_loops(zero); web_synth_render(pcm, RATE * 3, 1); level(RATE * 2, RATE, &peak); CHECK(peak == 0, "recovers from bad volumes: %f", peak);
}

static void test_stream(void) {
    WebOut o = { .mode = WEB_OFF };
    web_sound_init();
    for (int i = 0; i < 30; i++) web_sound_tick(&o, 1);
    CHECK(opens == 0, "nothing is opened before the first use");
    o.mode = WEB_READY; o.events = WEB_EV_EQUIP;
    for (int i = 0; i < 60; i++) {           // 30 frames a second
        web_sound_tick(&o, 1); o.events = 0;
        if (held < 1600) late++;
        held = held > 1600 ? held - 1600 : 0;
    }
    CHECK(opens == 1 && size_seen == 0x6000 && late == 0, "opened %d, size %x, ran dry %d", opens, size_seen, late);
    CHECK(loudest > 2000 && emit_count == 0, "own sound: %d", loudest);
    o.mode = WEB_OFF; for (int i = 0; i < 90; i++) { web_sound_tick(&o, 1); held = held > 1600 ? held - 1600 : 0; }
    int before = wrote; for (int i = 0; i < 10; i++) web_sound_tick(&o, 1);
    CHECK(wrote == before, "quiet when off");
    // switched to the game's sounds
    web_opt_own_sounds = 0; o.mode = WEB_SWING; o.events = WEB_EV_FIRE; o.loop_speed = 0.8f;
    web_sound_tick(&o, 1); o.events = 0; for (int i = 0; i < 5; i++) web_sound_tick(&o, 1);
    CHECK(emit_count == 2 && !strcmp(emitted[0], "LiftThrow") && !strcmp(emitted[1], "Falling_Wind"), "%d", emit_count);
    o.loop_speed = 0; web_sound_tick(&o, 1); CHECK(stops == 1, "wind stops");
    o.events = WEB_EV_LAND; web_sound_tick(&o, 0); CHECK(emit_count == 2, "volume 0 is silent");
}

static void test_no_stream(void) {
    WebOut o = { .mode = WEB_READY, .events = WEB_EV_EQUIP };
    open_result = 0x1234; web_sound_init();
    web_sound_tick(&o, 1);
    CHECK(opens == 1 && strstr(last_log, "1234") && emit_count == 1 && !strcmp(emitted[0], "Equip"), "falls back: %s", last_log);
    web_sound_tick(&o, 1); CHECK(opens == 1 && wrote == 0, "tried once");
}

int main(int argc, char **argv) {
    (void)argv;
    if (argc > 1) test_no_stream(); else { test_samples(); test_stream(); }
    printf("sounds%s: %d checks, %d failed\n", argc > 1 ? " without a stream" : "", checks, failed);
    return failed != 0;
}
