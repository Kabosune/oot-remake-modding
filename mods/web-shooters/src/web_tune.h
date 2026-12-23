// SPDX-License-Identifier: GPL-3.0-only
// Web Shooters: the player's settings for the part that draws (the swing core's are web_tune in web.h). settings.c has the variable.
#pragma once
#include <stdbool.h>

// look: 0 = the best way that works, 1 = simple lines, 2 = no webs
typedef struct { int look; bool marker; } WebLook;
extern WebLook web_look;
