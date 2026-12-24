# SPDX-License-Identifier: GPL-3.0-only
"""An emote as neutral data (.json, the format is in ../README.md) -> a .kemote file the mod plays on Link.

    python3 bake.py <clip.json> <out.kemote>

What it does: 66 source bones become Link's 20 body bones and 30 finger bones, as turns away from a T pose; the hips' movement and the
places of both feet are kept in leg lengths, so the mod can put them on a child's legs or an adult's. Made from someone's animation, the
output is still theirs: keep it off the repo."""
import json
import struct
import sys
from pathlib import Path

from rig import FINGERS, JOINTS, add, between, mul, norm, qm, qr, sub, unit

FROM = {"Skl_Root": "hips", "Waist": "hips", "Spine_1": "spine_2", "Spine_2": "spine_6", "Neck": "neck_1", "Head": "head"}
for h in "LR":
    for a, b in (("Clavicle", "clavicle"), ("Arm_1", "upperarm"), ("Arm_2", "forearm"), ("Wrist", "hand"), ("Leg_1", "thigh"), ("Leg_2", "calf"), ("Ankle", "foot")):
        FROM[f"{a}_{h}"] = f"{b}_{h.lower()}"
    for f, name in zip("ABCDE", ("thumb", "index", "middle", "ring", "pinky")):
        for k in (1, 2, 3):
            FROM[f"Finger_{f}_{k}_{h}"] = f"{name}_{k - (f == 'A')}_{h.lower()}"
HEAD = struct.Struct("<4sHHIIfI")           # magic, version, bones, frames, first frame of the loop, frames a second, loops; then 32 bytes of name
VERSION = 1


def world(bones, index, turns, root):
    q, p = [], []
    for i, b in enumerate(bones):
        up = b["parent"]
        q.append(unit(turns[i]) if up < 0 else unit(qm(q[up], turns[i])))
        p.append(tuple(root) if up < 0 else add(p[up], qr(q[up], b["rest_translation"])))
    return {n: q[i] for n, i in index.items()}, {n: p[i] for n, i in index.items()}


def bake(clip):
    if clip["version"] != 1:
        raise ValueError(f"clip format version {clip['version']}: this tool knows version 1")
    bones, index = clip["bones"], {b["name"]: i for i, b in enumerate(clip["bones"])}
    missing = sorted(set(FROM.values()) - set(index))
    if missing or len(clip["frames"]) != clip["frame_count"] or not clip["frames"]:
        raise ValueError(f"not a usable clip: missing bones {missing}, {len(clip['frames'])} of {clip['frame_count']} frames")
    rq, rp = world(bones, index, [b["rest_rotation"] for b in bones], bones[0]["rest_translation"])
    leg = norm(sub(rp["calf_l"], rp["thigh_l"])) + norm(sub(rp["foot_l"], rp["calf_l"]))
    # from the T pose to the clip's own rest pose, a bone at a time
    to = {b: (0, 0, 0, 1) for b in JOINTS}
    for h, side in (("L", 1), ("R", -1)):
        s = h.lower()
        for bone, a, b, t in ((f"Arm_1_{h}", f"upperarm_{s}", f"forearm_{s}", (side, 0, 0)), (f"Arm_2_{h}", f"forearm_{s}", f"hand_{s}", (side, 0, 0)),
                              (f"Wrist_{h}", f"hand_{s}", f"middle_1_{s}", (side, 0, 0)), (f"Leg_1_{h}", f"thigh_{s}", f"calf_{s}", (0, -1, 0)),
                              (f"Leg_2_{h}", f"calf_{s}", f"foot_{s}", (0, -1, 0))):
            to[bone] = between(t, sub(rp[b], rp[a]))
    for f in FINGERS:
        to[f] = to["Wrist_" + f[-1]]
    out, last = [], None
    for frame in clip["frames"]:
        q, p = world(bones, index, frame["rotations"], frame["root_translation"])
        turn = [unit(qm(qm(q[FROM[b]], (-rq[FROM[b]][0], -rq[FROM[b]][1], -rq[FROM[b]][2], rq[FROM[b]][3])), to[b])) for b in JOINTS + FINGERS]
        if last:
            turn = [mul(t, -1) if sum(x * y for x, y in zip(t, u)) < 0 else t for t, u in zip(turn, last)]
        last = turn
        move = mul(sub(p["hips"], rp["hips"]), 1 / leg)
        feet = [mul(sub(p[f"foot_{s}"], (rp[f"thigh_{s}"][0], rp[f"foot_{s}"][1], rp[f"thigh_{s}"][2])), 1 / leg) for s in "lr"]
        out.append((turn, move, feet))
    return out


def pack(clip):
    frames = bake(clip)
    loops = bool(clip.get("loop"))
    start = int(clip.get("loop_start_frame", 0)) if loops else 0
    if not 0 <= start < len(frames):
        raise ValueError("loop_start_frame is outside the clip")
    data = HEAD.pack(b"KEMO", VERSION, len(JOINTS + FINGERS), len(frames), start, float(clip["fps"]), int(loops)) + clip["name"].encode()[:31].decode(errors="ignore").encode().ljust(32, b"\0")
    for turn, move, feet in frames:
        data += struct.pack(f"<{4 * len(turn)}h", *(max(-32767, min(32767, round(v * 32767))) for q in turn for v in q))
        data += struct.pack("<9f", *move, *feet[0], *feet[1])
    return data


if __name__ == "__main__":
    data = pack(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    Path(sys.argv[2]).write_bytes(data)
    print(f"{sys.argv[2]}: {len(data)} bytes")
