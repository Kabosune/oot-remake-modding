"""src/link_rest.h from the player's own romfs: how child and adult Link's bones stand in a T pose, and the lengths the legs need.
Numbers only.        python3 make_rest.py <romfs folder>        only needed again if the game's skeleton changes"""
import sys
from pathlib import Path

from rig import FINGERS, JOINTS, Skeleton, between, norm, qm, qr, sub, unit

OUT = Path(__file__).resolve().parents[1] / "src" / "link_rest.h"


def rest(s):
    turn = {b: (0, 0, 0, 1) for b in JOINTS}                   # his own rest pose isn't exactly a T
    way = lambda a, b: unit(sub(s.world(b)[1], s.world(a)[1]))     # noqa: E731
    for h, side in (("L", 1), ("R", -1)):
        for a, b, to in (("Arm_1", "Arm_2", (side, 0, 0)), ("Arm_2", "Wrist", (side, 0, 0)), ("Leg_1", "Leg_2", (0, -1, 0)), ("Leg_2", "Ankle", (0, -1, 0))):
            turn[f"{a}_{h}"] = between(way(f"{a}_{h}", f"{b}_{h}"), to)
        turn[f"Wrist_{h}"] = turn[f"Arm_2_{h}"]
    for f in FINGERS:
        turn[f] = turn["Wrist_" + f[-1]]
    q = {b: unit(qm(turn[b], s.world(b)[0])) for b in JOINTS + FINGERS}
    hip, knee, ankle = (s.world(b)[1] for b in ("Leg_1_L", "Leg_2_L", "Ankle_L"))
    return q, dict(root=s.world("Skl_Root")[1][1], hip_x=hip[0], hip_z=hip[2], ankle_y=ankle[1], thigh=norm(sub(knee, hip)), shin=norm(sub(ankle, knee)))


def main():
    names = lambda v: ", ".join(f'"{b}"' for b in v)         # noqa: E731
    rows = []
    for age in ("Child", "Adult"):
        s = Skeleton(sys.argv[1], "Player_" + age)
        q, n = rest(s)
        f = lambda b: "{ " + ", ".join(f"{x:.6f}f" for x in q[b]) + " }"       # noqa: E731
        palms = [s.rot[f"Wrist_Finger_{k}_{h}"] for h in "LR" for k in "BCDE"]
        rows.append("    { " + ", ".join(f".{k} = {v:.4f}f" for k, v in n.items()) + ",\n      .q = {\n        " + ",\n        ".join(f(b) for b in JOINTS + FINGERS) + " },\n      .palm = {\n        " + ",\n        ".join("{ " + ", ".join(f"{x:.6f}f" for x in p) + " }" for p in palms) + " } },")
    parents = [JOINTS.index(p) if (p := s.parent[b]) in JOINTS else -1 for b in JOINTS]
    OUT.write_text(f"""// Made by tools/make_rest.py. Link's bones (parents first) and how they stand in a T pose, child and adult. Lengths in metres.
#pragma once
enum {{ JOINTS = {len(JOINTS)}, FINGERS = {len(FINGERS)}, BONES = JOINTS + FINGERS }};
enum {{ {", ".join("J_" + b.upper() for b in JOINTS)} }};
static const char *const BONE_NAMES[BONES] = {{ {names(JOINTS)},
    {names(FINGERS)} }};
static const signed char PARENT[JOINTS] = {{ {", ".join(map(str, parents))} }};
typedef struct {{ float root, hip_x, hip_z, ankle_y, thigh, shin; Quat q[BONES], palm[8]; }} LinkRest;
// hip_x: the left one's; ankle_y: over the floor; palm: the bones between wrist and fingers B to E, left then right, against the wrist
static const LinkRest LINK_REST[2] = {{
{chr(10).join(rows)}
}};
""", newline="\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
