// SPDX-License-Identifier: GPL-3.0-only
// The clips as numbers: made by tools/anim/bake.py (clips_data.c), played by anim.c.
#pragma once
#include <stdint.h>

#include "clips.h"

// Link's bones the clips turn, parents first. The order is tools/anim/rig.py's.
enum { J_ROOT, J_SPINE1, J_SPINE2, J_NECK, J_HEAD, J_WAIST, J_CLAV_L, J_CLAV_R, J_ARM1_L, J_ARM1_R, J_ARM2_L, J_ARM2_R,
       J_WRIST_L, J_WRIST_R, J_LEG1_L, J_LEG1_R, J_LEG2_L, J_LEG2_R, J_ANKLE_L, J_ANKLE_R, WEB_JOINTS };
enum { WEB_FINGERS = 30 };                       // A (thumb) to E, three bones each, left then right
enum { WEB_KEY_VALUES = WEB_JOINTS * 4 + 3 + 2 };

typedef struct { float x, y, z, w; } Quat;
typedef struct { uint16_t first, keys; uint8_t loops, upper; } WebAnimClip;
typedef struct {                                 // one of Link's two bodies: a bone's local turn = a * (turn from the T pose) * b
    float hip, thigh;
    Quat a[WEB_JOINTS], b[WEB_JOINTS];
    Quat fa[WEB_FINGERS], fb[WEB_FINGERS];
} WebAnimFit;

extern const char *const web_anim_joint[WEB_JOINTS];
extern const char *const web_anim_finger[WEB_FINGERS];
extern const int8_t web_anim_parent[WEB_JOINTS];
extern const WebAnimClip web_anim_clip[WEB_CLIP_COUNT];
extern const WebAnimFit web_anim_fit[2];         // child, adult
extern const int16_t web_anim_key[][WEB_KEY_VALUES];
