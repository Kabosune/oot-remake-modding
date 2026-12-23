// SPDX-License-Identifier: GPL-3.0-only
// Web Shooters: the player's settings, for the parts that use them (web.h has no place for them).
// settings.c keeps the values inside their limits. Read them whenever they are needed.
#pragma once
#include <stdbool.h>

// For the swing core, which has the variable. The same struct as in swing.c; all 1 = as the original.
// scale = sizes, for a world smaller than a GTA city; wait = times the original's 1.5 s; camera = strength, 0 = off
#define WEB_TUNE_IN_WEB_H
typedef struct { float scale, range, strength, gravity, wait, camera; } WebTune;
extern WebTune web_tune;

// For the part that draws. look: 0 = the best way that works, 1 = simple lines, 2 = no webs
typedef struct { int look; bool marker; } WebLook;
extern WebLook web_look;
