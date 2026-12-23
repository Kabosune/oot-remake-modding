# SPDX-License-Identifier: GPL-3.0-only
"""poses.py -> src/clips_data.c: every clip as evenly spaced keys (turns relative to the T pose, one set for both ages) and the
two tables that fit them to child and adult Link. Run it after changing a pose:   python bake.py"""
import math
import re
from pathlib import Path

import poses
import rig
from rig import JOINTS, IX

SRC = Path(__file__).resolve().parents[2] / "src"


def listed():
    """[(id, seconds, loops)] of src/clips.h, in its order."""
    return [(a, float(b), c == "1") for a, b, c in re.findall(r"X\((\w+), ([\d.]+)f, ([01])\)", (SRC / "clips.h").read_text())]


def frame(clip, t, bodies):
    """The solved pose at t: ({joint: turn}, hips' offset, fingers)"""
    p = clip.at(t)
    J, move, grip = rig.solve(p)
    if clip.ground:             # the floor: the lowest of feet, hands and knees touches it, for the mean of both bodies
        low = [min(P[k][1] - r for k, r in (("Toe_L", .03), ("Toe_R", .03), ("Ankle_L", .07), ("Ankle_R", .07), ("Hand_L", .03), ("Hand_R", .03), ("Leg_2_L", .05), ("Leg_2_R", .05))) / b.hip
               for b in bodies for P in (b.fk(J, move),)]
        move = (move[0], move[1] - sum(low) / len(low), move[2])
    return J, move, grip


def bake(clip, bodies):
    n = max(2, round(clip.seconds * clip.rate))
    keys = [frame(clip, clip.seconds * k / n, bodies) for k in range(n if clip.loop else n + 1)]
    for a, b in zip(keys, keys[1:]):                   # neighbours on the same side of the sphere
        for j in JOINTS:
            if rig.dot(a[0][j], b[0][j]) < 0:
                b[0][j] = tuple(-v for v in b[0][j])
    return keys


def main():
    bodies = [rig.Body("child"), rig.Body("adult")]
    want = listed()
    assert {i for i, _, _ in want} == set(poses.CLIPS), {i for i, _, _ in want} ^ set(poses.CLIPS)
    rows, table, at = [], [], 0
    for name, seconds, loops in want:
        c = poses.CLIPS[name]
        assert c.seconds == seconds and c.loop == loops, name
        keys = bake(c, bodies)
        rows.append(f"    // {name}")
        for J, move, grip in keys:
            v = [round(x * 32767) for j in JOINTS for x in J[j]] + [round(x * 8192) for x in move] + [round(g * 8192) for g in grip]
            rows.append("    {" + ",".join(map(str, v)) + "},")
        table.append(f"    {{ {at}, {len(keys)}, {int(loops)}, {int(c.upper)} }}, // {name}")
        at += len(keys)
    f = lambda q: "{ " + ", ".join(f"{x:.6f}f" for x in q) + " }"
    fit = [f"    {{ .hip = {b.hip:.4f}f, .thigh = {abs(b.off[IX['Leg_2_L']][0]):.4f}f,\n      .a = {{ " + ", ".join(f(q) for q in b.A) + " },\n      .b = { " + ", ".join(f(q) for q in b.B) + " },\n      .fa = { " + ", ".join(f(q) for q in b.FA) + " },\n      .fb = { " + ", ".join(f(q) for q in b.FB) + " } }," for b in bodies]
    (SRC / "clips_data.c").write_text(f"""// SPDX-License-Identifier: GPL-3.0-only
// Made by tools/anim/bake.py from tools/anim/poses.py (our own poses) and link.json. Don't edit: change poses.py and run bake.py.
#include "anim_data.h"

const char *const web_anim_joint[WEB_JOINTS] = {{ {", ".join(f'"{j}"' for j in JOINTS)} }};
const char *const web_anim_finger[WEB_FINGERS] = {{ {", ".join(f'"{j}"' for j in rig.FINGERS)} }};
const int8_t web_anim_parent[WEB_JOINTS] = {{ {", ".join(map(str, rig.PARENT))} }};

// first key, keys, loops, upper body only
const WebAnimClip web_anim_clip[WEB_CLIP_COUNT] = {{
{chr(10).join(table)}
}};

// child, adult
const WebAnimFit web_anim_fit[2] = {{
{chr(10).join(fit)}
}};

// one key a line: a turn (x, y, z, w; 32767 = 1) per joint, the hips' offset in hip heights and the fingers left, right (8192 = 1)
const int16_t web_anim_key[{at}][WEB_KEY_VALUES] = {{
{chr(10).join(rows)}
}};
""", newline="\n")
    print(f"{len(want)} clips, {at} keys, {at * (len(JOINTS) * 4 + 5) * 2 // 1024} KB")


if __name__ == "__main__":
    main()
