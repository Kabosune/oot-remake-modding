// SPDX-License-Identifier: GPL-3.0-only
// Emotes: how Link's bones stand at rest, read from the skeleton the running game has loaded for him, so the mod carries no numbers
// from the game's files. A clip is turns away from a T pose; his own rest pose isn't exactly one, so arms and legs are straightened first.
#include "link_bones.h"
#include "maths.h"

// The way to the model resource (FMDL) and its skeleton (FSKL; docs/assets-models.md): read in ModelUnitFindBone, 0x80755430 in 1.1.1
enum { UNIT_NAMES = 0xD8, NAMES_MODEL = 0x60, MODEL_RES = 0x10, RES_SKELETON = 0x18, RES_BONES = 0x10, RES_COUNT = 0x38, BONE_BYTES = 0x58, BONE_PARENT = 0x22,
       BONE_ANGLES = 0x3C, BONE_PLACE = 0x4C, MOST_BONES = 512 };

static const char *follow(const void *p, int offset) {
    const char *a = (const char *)p + offset;
    return p && kae_readable(a, 8) ? *(const char *const *)a : 0;
}

static Quat about(int axis, float angle) {  // half the angle is never over a quarter turn: a short series does
    float h = angle / 2, s2 = h * h;
    float s = h * (1 - s2 / 6 * (1 - s2 / 20 * (1 - s2 / 42 * (1 - s2 / 72 * (1 - s2 / 110)))));
    float c = 1 - s2 / 2 * (1 - s2 / 12 * (1 - s2 / 30 * (1 - s2 / 56 * (1 - s2 / 90 * (1 - s2 / 132)))));
    return (Quat){ axis == 0 ? s : 0, axis == 1 ? s : 0, axis == 2 ? s : 0, c };
}
static Quat bone_turn(const char *bone) {   // about x first, then y, then z
    const float *a = (const float *)(bone + BONE_ANGLES);
    return qunit(qmul(about(2, a[2]), qmul(about(1, a[1]), about(0, a[0]))));
}
static bool named(const char *bone, const char *name) {
    const char *text = follow(bone, 0);     // its length in two bytes, then the text
    int n = 0;
    while (name[n]) n++;
    if (!text || !kae_readable(text, (size_t)n + 3) || *(const uint16_t *)text != n)
        return false;
    for (int i = 0; i < n; i++)
        if (text[2 + i] != name[i])
            return false;
    return true;
}

const char *rest_read(void *model, int (*find)(void *, const char *const *), const int bone[BONES], LinkRest *out) {
    static struct { Quat q; V3 p; } at[MOST_BONES];         // only the game's thread comes here
    static const char *const PALM[8] = { "Wrist_Finger_B_L", "Wrist_Finger_C_L", "Wrist_Finger_D_L", "Wrist_Finger_E_L",
                                         "Wrist_Finger_B_R", "Wrist_Finger_C_R", "Wrist_Finger_D_R", "Wrist_Finger_E_R" };
    static const char WRONG[] = "his skeleton isn't laid out as expected";
    const char *res = follow(follow(follow(follow(model, UNIT_NAMES), NAMES_MODEL), MODEL_RES), RES_SKELETON);
    if (!res || !kae_readable(res, RES_COUNT + 2) || res[0] != 'F' || res[1] != 'S' || res[2] != 'K' || res[3] != 'L')
        return WRONG;
    int count = *(const uint16_t *)(res + RES_COUNT);
    const char *bones = follow(res, RES_BONES);
    if (count > MOST_BONES || !bones || !kae_readable(bones, (size_t)count * BONE_BYTES))
        return WRONG;
    for (int i = 0; i < count; i++) {
        const char *b = bones + i * BONE_BYTES;
        const float *a = (const float *)(b + BONE_ANGLES), *p = (const float *)(b + BONE_PLACE);
        int up = *(const int16_t *)(b + BONE_PARENT);
        for (int k = 0; k < 3; k++)
            if (!(a[k] > -7 && a[k] < 7 && p[k] > -10 && p[k] < 10))
                return WRONG;
        if (up >= i)
            return WRONG;
        Quat q = bone_turn(b);
        V3 v = { p[0], p[1], p[2] };
        at[i].q = up < 0 ? q : qunit(qmul(at[up].q, q));
        at[i].p = up < 0 ? v : add(at[up].p, turn(at[up].q, v));
    }
    for (int i = 0; i < BONES; i++)
        if (bone[i] < 0 || bone[i] >= count || !named(bones + bone[i] * BONE_BYTES, BONE_NAMES[i]))
            return WRONG;
    Quat to_t[JOINTS];
    for (int i = 0; i < JOINTS; i++)
        to_t[i] = (Quat){ 0, 0, 0, 1 };
    for (int s = 0; s < 2; s++) {
        int arm = s ? J_ARM_1_R : J_ARM_1_L, leg = s ? J_LEG_1_R : J_LEG_1_L;
        V3 side = { s ? -1.0f : 1.0f, 0, 0 }, down = { 0, -1, 0 };
        for (int k = 0; k < 2; k++) {
            to_t[arm + k] = between(unit(sub(at[bone[arm + k + 1]].p, at[bone[arm + k]].p), side), side);
            to_t[leg + k] = between(unit(sub(at[bone[leg + k + 1]].p, at[bone[leg + k]].p), down), down);
        }
        to_t[arm + 2] = to_t[arm + 1];      // the hand goes with the forearm
    }
    for (int i = 0; i < BONES; i++)
        out->q[i] = qunit(qmul(to_t[i < JOINTS ? i : i - JOINTS >= FINGERS / 2 ? J_WRIST_R : J_WRIST_L], at[bone[i]].q));
    for (int i = 0; i < 8; i++) {
        int b = find(model, &PALM[i]);
        if (b < 0 || b >= count || !named(bones + b * BONE_BYTES, PALM[i]))
            return WRONG;
        out->palm[i] = bone_turn(bones + b * BONE_BYTES);
    }
    V3 hip = at[bone[J_LEG_1_L]].p, knee = at[bone[J_LEG_2_L]].p, ankle = at[bone[J_ANKLE_L]].p, thigh = sub(knee, hip), shin = sub(ankle, knee);
    out->root = at[bone[J_SKL_ROOT]].p.y, out->hip_x = hip.x, out->hip_z = hip.z, out->ankle_y = ankle.y;
    out->thigh = root2(dot(thigh, thigh)), out->shin = root2(dot(shin, shin));
    return out->thigh > 0.1f && out->thigh < 0.8f && out->shin > 0.1f && out->shin < 0.8f ? 0 : WRONG;
}
