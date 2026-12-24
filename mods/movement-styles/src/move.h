// SPDX-License-Identifier: GPL-3.0-only
// Movement Styles: the core, which has no game calls but the four below, so the PC tests can run it.
// Out here: metres, seconds, y up, Link's position at his feet. Inside (move.c) it is portable-mods' frame: z up, at its own size.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#include "portable/grapple_physics.h"
#include "portable/qm_physics.h"

typedef struct { float x, y, z; } V3;

// ---- supplied by the game side (game.c), faked by the PC tests ----
enum { MV_RAY_SOLID = 1, MV_RAY_TARGET = 2 };           // what a body collides with / what the grapple can stick to
typedef struct { V3 pos, normal; float dist; uint64_t actor; } MvHit;   // actor: 0 = the fixed world, else one that can move
bool mv_ray(V3 from, V3 to, int kind, MvHit *hit);      // never hits Link himself
bool mv_actor_to_world(uint64_t actor, V3 local, V3 *world);    // false: the actor is gone
bool mv_actor_to_local(uint64_t actor, V3 world, V3 *local);
void mv_log(const char *format, ...);

#define MV_TICK (1.0f / 120)                             // portable-mods' own default step: the same physics at any frame rate
enum { MV_MAX_TICKS = 16 };                              // in one frame: below 7.5 frames a second he is slower than the clock

typedef struct {
    int style;                  // a qm_preset_id_t
    float size, top;            // 1 = portable-mods' metres are the game's; top speed along the ground, in the game's m/s
    float glide_help;           // superglide: seconds the crouch may come after the jump
    int auto_hop;               // holding jump hops on: 1 yes, 0 no, -1 as the style has it
    float jump;                 // height of the jumps, 1 = the style's own
    bool strafe_help;           // turns a virtual view for the stick in the air
    bool stick_taps;            // a flick of the stick counts as a fresh key press (tap strafing)
    bool climb, grapple, fall_damage, details;
} MvTune;
extern MvTune mv_tune;                                   // the settings page writes it
const qm_params_t *mv_params(void);                      // what the solver runs with

enum { MV_TOUCH_JUMP = 1, MV_TOUCH_CROUCH = 2, MV_TOUCH_SPECIAL = 4 };
typedef struct {
    float dt;
    V3 pos, vel;                // Link as the game has him
    float body_h;
    V3 cam_pos, cam_f;
    float stick_x, stick_y;     // -1..1, right and forward
    bool keys;                  // the stick is a keyboard's: on or off, so its edges are key presses
    bool jump, crouch, special; // held
    unsigned pressed;           // MV_TOUCH_ bits: pressed since the last frame
    bool jump_theirs;           // the game saw that jump press too, so it may start its own jump
    int taps;                   // the mouse wheel: this many taps of the forward key
    bool act, target;           // the game's action button / its targeting button is held
    bool on;
    const char *busy;           // why he can't be taken, or null
} MvIn;

typedef enum { MV_OFF, MV_READY, MV_GROUND, MV_AIR, MV_SLIDE, MV_DASH, MV_CLIMB, MV_GRAPPLE } MvMode;
typedef struct {
    bool holds;                 // the mod moves Link this frame: put him at pos
    bool let_go;                // it did until this frame: give him vel once, unless something else has him
    V3 pos, vel, face;
    bool light;                 // he touched something after no real fall: the game may start counting again
    bool turn;                  // face him that way (else the game turns him)
    MvMode mode;
    float speed, top;           // along the ground now, and the most since he was taken
    int hops;                   // jumps in a row without standing
    float stamina;              // Deadlock's dashes that are left; -1: the style has none
    bool rope; V3 hook;         // the grapple's end
    int aim;                    // 0 no grapple, 1 nothing in range, 2 in range
} MvOut;
void mv_reset(void);
void mv_step(const MvIn *in, MvOut *out);
