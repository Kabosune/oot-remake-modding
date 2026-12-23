// SPDX-License-Identifier: GPL-3.0-only
// One fixed flight (web, hang, let go, skid, tap), written down as numbers: run on the PC and as AArch64 code, the two must agree.
#pragma once
#include "world.h"
enum { PATH_FRAMES = 600, PATH_WIDTH = 8 };
static void fly_path(float *out) {
    clear_world(); city(1); start(v3(0, 0, 0), 1.3f); L.in.toggle_pressed = true;
    for (int f = 0; f < PATH_FRAMES; f++, out += PATH_WIDTH) {
        aim(0.35f, 0.5f); L.in.fire_held = (f > 100 && f < 170) || (f > 400 && f < 410); L.in.stick_y = f < 200 ? 1 : 0; L.in.stick_x = f > 120 && f < 140 ? 0.5f : 0;
        game_step(f % 3 ? 1 / 60.f : 1 / 30.f);
        V3 p = L.in.pos, c = L.out.cam_offset; out[0] = p.x; out[1] = p.y; out[2] = p.z; out[3] = (float)L.out.mode; out[4] = (float)L.out.clip; out[5] = c.x; out[6] = c.y; out[7] = c.z;
    }
}
