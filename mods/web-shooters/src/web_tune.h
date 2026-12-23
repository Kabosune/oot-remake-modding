// SPDX-License-Identifier: GPL-3.0-only
// Web Shooters: the player's settings, for the parts that use them (web.h has no place for them).
// settings.c owns the values and keeps them inside their limits. Read them whenever they are needed.
#pragma once
#include <stdbool.h>

typedef struct {
    float scale;      // 1 = the original's sizes (a GTA city); smaller = shorter webs, slower, for a smaller world
    float range;      // times the original's web range
    float swing;      // times the original's push on a swing
    float gravity;    // times the original's gravity
    float wait;       // seconds from one web to the next (the original: 1.5)
    int look;         // 0 = the best way that works, 1 = simple lines, 2 = no webs drawn
    bool marker;      // the aim marker
} WebTune;
extern WebTune web_tune;
