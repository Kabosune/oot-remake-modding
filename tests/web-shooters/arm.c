// SPDX-License-Identifier: GPL-3.0-only
// The fixed flight for Unicorn: built with the mods' own flags, no libc.
#include "path.h"
float arm_out[PATH_FRAMES * PATH_WIDTH];
void web_log(const char *f, ...) { (void)f; }
void arm_start(void) { fly_path(arm_out); }
