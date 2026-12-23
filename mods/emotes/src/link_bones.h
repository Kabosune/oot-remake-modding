// SPDX-License-Identifier: GPL-3.0-only
// Emotes: the bones of Link an emote moves, parents first; child and adult have the same names.
#pragma once
#include "emotes.h"
enum { JOINTS = 20, FINGERS = 30, BONES = JOINTS + FINGERS };
enum { J_SKL_ROOT, J_WAIST, J_SPINE_1, J_SPINE_2, J_NECK, J_HEAD, J_CLAVICLE_L, J_ARM_1_L, J_ARM_2_L, J_WRIST_L, J_CLAVICLE_R, J_ARM_1_R, J_ARM_2_R, J_WRIST_R, J_LEG_1_L, J_LEG_2_L, J_ANKLE_L, J_LEG_1_R, J_LEG_2_R, J_ANKLE_R };
static const char *const BONE_NAMES[BONES] = { "Skl_Root", "Waist", "Spine_1", "Spine_2", "Neck", "Head", "Clavicle_L", "Arm_1_L", "Arm_2_L", "Wrist_L", "Clavicle_R", "Arm_1_R", "Arm_2_R", "Wrist_R", "Leg_1_L", "Leg_2_L", "Ankle_L", "Leg_1_R", "Leg_2_R", "Ankle_R",
    "Finger_A_1_L", "Finger_A_2_L", "Finger_A_3_L", "Finger_B_1_L", "Finger_B_2_L", "Finger_B_3_L", "Finger_C_1_L", "Finger_C_2_L", "Finger_C_3_L", "Finger_D_1_L", "Finger_D_2_L", "Finger_D_3_L", "Finger_E_1_L", "Finger_E_2_L", "Finger_E_3_L", "Finger_A_1_R", "Finger_A_2_R", "Finger_A_3_R", "Finger_B_1_R", "Finger_B_2_R", "Finger_B_3_R", "Finger_C_1_R", "Finger_C_2_R", "Finger_C_3_R", "Finger_D_1_R", "Finger_D_2_R", "Finger_D_3_R", "Finger_E_1_R", "Finger_E_2_R", "Finger_E_3_R" };
static const signed char PARENT[JOINTS] = { -1, 0, 0, 2, 3, 4, 3, 6, 7, 8, 3, 10, 11, 12, 1, 14, 15, 1, 17, 18 };

// How they stand in a T pose, worked out by rest.c from the skeleton the game has loaded. Metres. hip_x: the left one's; ankle_y: over the
// floor; palm: the bones between wrist and fingers B to E, left then right, against the wrist
typedef struct { float root, hip_x, hip_z, ankle_y, thigh, shin; Quat q[BONES], palm[8]; } LinkRest;
const char *rest_read(void *unit, int (*find)(void *unit, const char *const *name), const int bone[BONES], LinkRest *out);  // null, or what is wrong
