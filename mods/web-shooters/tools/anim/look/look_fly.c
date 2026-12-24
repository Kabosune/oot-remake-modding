// SPDX-License-Identifier: GPL-3.0-only
// Flights for looking at the animations: the mod's own swing.c in the fake places of tests/web-shooters/world.h, always the same ones.
#include "world.h"
#if defined(_WIN32)
#define API __declspec(dllexport)
#else
#define API __attribute__((visibility("default")))
#endif

static WebOut *to; static int n, most;
static void frame(void) { game_step(1 / 60.f); if (n < most) to[n++] = L.out; }
static void frames(float seconds) { for (int k = (int)(seconds * 60 + .5f); k > 0; k--) frame(); }
static void begin(V3 feet, float body_h) {
    web_tune = (WebTune){ 1, 1, 1, 1, 1, 1 }; start(feet, body_h); L.in.toggle_pressed = true; frames(1.6f);
}
static void swings(int count, float side, float up, float hold, float gap) {
    for (int k = 0; k < count; k++) { aim(k % 2 ? side : -side, up); L.in.fire_held = true; frames(hold); L.in.fire_held = false; frames(gap); }
}

// Flight `which` as frames of 1/60 s; returns how many. 0-3 down the street, 4 one swing until he hangs still, 5 skids and throwing while
// he slides, 6 a field, 7 short taps, 8 round corners, 9 a long fall
API int fly(int which, float body_h, WebOut *out, int room) {
    to = out, n = 0, most = room; clear_world();
    if (which == 6) field(); else city(1);
    begin(v3(which < 4 ? (float)which * 2 - 3 : 0, 0, which < 4 ? -(float)which * 5 : 0), body_h);
    switch (which) {
    case 0: case 1: case 2: case 3: L.in.stick_y = 1; swings(7, .35f, .45f, 1.3f, .45f); L.in.stick_y = 0; frames(6); break;
    case 4: aim(.35f, .8f); L.in.fire_held = true; frames(12); L.in.fire_held = false; frames(3); break;
    case 5: L.in.stick_y = 1; for (int k = 0; k < 4; k++) { swings(1, .35f, .3f, 1.0f, 1.9f); L.in.stick_x = k % 2 ? 1 : -1; frames(.6f); L.in.stick_x = 0; } L.in.stick_y = 0; frames(4); break;
    case 6: L.in.stick_y = 1; swings(6, .6f, .35f, 1.2f, .6f); L.in.stick_y = 0; frames(5); break;
    case 7: aim(.35f, .55f); for (int k = 0; k < 30; k++) { L.in.fire_held = k % 2 == 0; frames(.2f); } L.in.fire_held = false; frames(4); break;
    case 8: L.in.stick_y = 1; for (int k = 0; k < 7; k++) { aim(k % 2 ? 1.1f : -1.1f, .4f); L.in.stick_x = k % 2 ? -.8f : .8f; L.in.fire_held = true; frames(1.2f); L.in.fire_held = false; frames(.4f); } L.in.stick_x = L.in.stick_y = 0; frames(6); break;
    case 9: L.in.stick_y = 1; for (int k = 0; k < 5; k++) { aim(k % 2 ? .3f : -.3f, .9f); L.in.fire_held = true; frames(1.7f); L.in.fire_held = false; frames(.45f); } frames(8); break;
    }
    return n;
}
