# SPDX-License-Identifier: GPL-3.0-only
"""link.json from the player's own romfs dump: rest turns and offsets of the bones the clips move. Numbers only.

    python make_link_json.py <romfs folder>          only needed again if the game's skeleton changes"""
import json
import math
import sys
from pathlib import Path

from rig import FINGERS, JOINTS, qm, rot
from skeleton import Skeleton

out = {}
for age in ("child", "adult"):
    s = Skeleton(sys.argv[1], "Player_" + age.title())
    d = out[age] = {}
    for b in JOINTS + ["Toe_L", "Toe_R"] + FINGERS + [f"Wrist_Finger_{f}_{h}" for h in "LR" for f in "BCDE"]:
        i = s.index[b]
        x, y, z = (math.degrees(v) for v in s.rot[i][:3])          # Euler, turned about x first, then y, then z
        d[b] = dict(rot=[round(v, 6) for v in qm(rot("z", z), qm(rot("y", y), rot("x", x)))], pos=[round(v, 4) for v in s.pos[i]], parent=s.names[s.parent[i]])
    d["Crown"] = dict(pos=[round(1.9 * d["Neck"]["pos"][0], 4), 0, 0], parent="Head")
    for h, k in (("L", 1), ("R", -1)):
        d["Hand_" + h] = dict(pos=[k * round(.5 * abs(d["Wrist_" + h]["pos"][0]), 4), 0, 0], parent="Wrist_" + h)
Path(__file__).with_name("link.json").write_text("{\n" + ",\n".join(f' "{a}": {{\n' + ",\n".join(f'  "{b}": {json.dumps(v)}' for b, v in d.items()) + "}" for a, d in out.items()) + "\n}\n")
