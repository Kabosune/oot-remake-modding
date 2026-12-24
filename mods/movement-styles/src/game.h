// SPDX-License-Identifier: GPL-3.0-only
// Movement Styles: what game.c (Link, rays, actors) and settings.c offer to main.c. Nothing here is for the core (move.c).
#pragma once
#include <kaegae.h>

#include "move.h"

static inline float mv_sqrt(float v) {   // __builtin_sqrtf would become an import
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
    MvHit last;
    int layer, material;  // of what it hit
    struct { MvHit hit; int layer, material; } target;   // the newest thing the grapple could stick to
} RayStats;
extern RayStats ray_stats;

uint64_t mv_ticks(void);                                      // the system's clock
float mv_seconds(uint64_t ticks);                             // ticks of it as time: its speed is asked for, never assumed

bool game_start(void);                                        // false: not a game version this mod knows
void game_link(const KaePlayer *link);                        // Link this frame (game's thread), before anything below
void game_rays_begin(void);                                   // a new frame's rays, on the game's thread
float game_body_height(void);
bool game_deep_water(V3 feet, bool was);                      // water he would swim in
bool game_moves_him(void);                                    // climbing and the like; means nothing while the mod holds him
bool game_ladder(V3 feet, V3 way, float reach);               // something to climb ahead of him
V3 game_facing(void);
void game_turn(V3 fwd);                                       // only his heading
void game_clear_fall(void);                                   // what he has fallen so far counts as nothing
const char *game_busy(void);                                  // why Link isn't free, or null
int game_jump_swapped(void);                                  // the option Swap Jump Controls: 0 or 1, -1 = can't be read
void game_forget(void);                                       // Link was rebuilt: drop the actors he stood on

// ---- settings.c ----
enum { KEY_JUMP = 1, KEY_CROUCH = 2, KEY_SPECIAL = 4, KEY_TOGGLE = 8, KEY_STYLE = 16, KEY_WHEEL_UP = 32, KEY_WHEEL_DOWN = 64, KEY_WALK = 128, KEY_ACT = 256, KEY_TARGET = 512 };
bool settings_start(void);
void settings_read_keys(bool allowed);                        // once a frame, on the game's thread
unsigned settings_held(const KaeInput *seen, const KaeInput *real, bool his_own);  // KEY_ bits that are down, buttons and keys together; his_own: no other mod has Link
unsigned settings_asked(void);                                // KEY_TOGGLE from the page's "now" line, once
void settings_hide(KaeInput *seen, const KaeInput *real, bool on, bool style_buttons, bool holding, bool targeting);
const char *settings_next_style(void);                        // the next one in the list; its name
const char *settings_style_name(void);
void settings_game_buttons(bool swapped);                     // the game's option Swap Jump Controls: jump on B and put away on X
bool settings_jump_moved(void);                               // another mod keeps the jump button, so another one jumps
const char *settings_jump_name(void);                         // the one that jumps now
bool settings_jump_seen(const KaeInput *seen);                // the jump button is among what the game sees
bool settings_has_special(void);                              // the style does something with the third button
bool settings_move_by_velocity(void), settings_turn(void), settings_fall_damage(void), settings_details(void);
int settings_readout(void);                                   // 0 off, 1 speed, 2 with details
