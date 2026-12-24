// SPDX-License-Identifier: GPL-3.0-only
// Web Shooters: what game.c (Link, rays, actors) and settings.c offer to main.c. Nothing here is for the other parts.
#pragma once
#include <kaegae.h>

#include "web.h"

static inline float web_sqrt(float v) {   // __builtin_sqrtf would become an import
    float out;
    __asm__("fsqrt %s0, %s1" : "=w"(out) : "w"(v));
    return out;
}

// ---- game.c ----
typedef struct {
    bool rays, turn, falls, status, events, riding;   // which of the game's things were found at start
} GameParts;
extern GameParts game_parts;

typedef struct {
    int count;            // rays since the last game_rays_begin
    uint64_t ticks;       // what they took, on the system's clock
    bool hit;             // the newest ray
    WebHit last;
    int layer, material;  // of what it hit
    struct { WebHit hit; int layer, material; } web;   // the newest thing a web could stick to
} RayStats;
extern RayStats ray_stats;

bool game_start(void);                                        // false: not a game version this mod knows
void game_link(const KaePlayer *link);                        // Link this frame (game's thread), before anything below
void game_rays_begin(void);                                   // a new frame's rays, on the game's thread
bool game_grounded(void);
float game_body_height(void);
V3 game_facing(void);
void game_turn(V3 fwd);                                       // only his heading
void game_clear_fall(void);                                   // what he has fallen so far counts as nothing
const char *game_busy(void);                                  // why Link isn't free, or null
void game_forget(void);                                       // Link was rebuilt: drop the actors webs hold on to

// ---- strand.c, sound.c: their settings ----
extern int web_opt_aim, web_opt_real, web_opt_dust, web_opt_own_sounds, web_opt_lag, web_opt_wrist, web_opt_hookshot;
extern bool web_no_cuffs;                                     // strand.c: the hookshot is there instead of web shooters

// ---- settings.c ----
bool settings_start(void);
void settings_read_keys(bool allowed, bool worn);             // once a frame, on the game's thread; the mouse only while worn
void settings_hide(KaeInput *seen, const KaeInput *real, bool worn, bool held);
enum { WEB_IN_TOGGLE = 1, WEB_IN_CAMERA = 2, WEB_IN_JUMP = 4, WEB_IN_FIRE = 8 };
unsigned settings_pressed(const KaeInput *seen, const KaeInput *real);   // toggle, camera, jump: just now; fire: held
float settings_volume(void);
bool settings_move_by_velocity(void), settings_turn(void), settings_poses(void), settings_minimal(void), settings_webs(void), settings_overlay(void), settings_details(void);
