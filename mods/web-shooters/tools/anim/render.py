# SPDX-License-Identifier: GPL-3.0-only
"""Draws clips on Link's bare skeleton, one row a clip, to look at the poses. The pictures don't belong in the repo.

    python render.py <out folder> [child|adult] [clip id or start of one ...]        needs Pillow"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

import poses
import rig
from bake import frame, listed

BONES = [("Skl_Root", "Spine_2", "k"), ("Spine_2", "Neck", "k"), ("Neck", "Head", "k"), ("Head", "Crown", "k")]
for s, c in (("L", "b"), ("R", "r")):
    BONES += [(a + (s if "_" == a[-1] else ""), b + s, c) for a, b in (("Neck", "Arm_1_"), ("Arm_1_", "Arm_2_"), ("Arm_2_", "Wrist_"), ("Wrist_", "Hand_"),
                                                                    ("Skl_Root", "Leg_1_"), ("Leg_1_", "Leg_2_"), ("Leg_2_", "Ankle_"), ("Ankle_", "Toe_"))]
COLOR = dict(k=(40, 40, 40), b=(30, 90, 220), r=(215, 60, 40))          # his left is blue, his right red
W, H, N = 150, 190, 9


def draw(d, P, ox, oy, view, scale, ground):
    yaw = rig.rot("y", {"front": -28, "side": 90}[view])               # front: seen from ahead and a little aside; side: he faces right
    Q = {k: rig.qr(yaw, v) for k, v in P.items() if isinstance(v, tuple) and len(v) == 3}
    at = lambda k: (ox + W / 2 + Q[k][0] * scale, oy + H * .84 - Q[k][1] * scale)
    if ground:
        d.line((ox + 8, oy + H * .84, ox + W - 8, oy + H * .84), fill=(150, 190, 150), width=2)
    for a, b, c in sorted(BONES, key=lambda x: Q[x[0]][2] + Q[x[1]][2]):
        d.line((*at(a), *at(b)), fill=COLOR[c], width=5 if c == "k" else 4)
    x, y = at("Crown")
    x0, y0 = at("Head")
    r = scale * .075
    d.ellipse(((x + x0) / 2 - r, (y + y0) / 2 - r, (x + x0) / 2 + r, (y + y0) / 2 + r), outline=(40, 40, 40), width=3)
    nose = rig.add(P["Head"], rig.qr(P["q"], (0, 0, .14 * P["h"])))
    n = rig.qr(yaw, nose)
    d.line(((x + x0) / 2, (y + y0) / 2, ox + W / 2 + n[0] * scale, oy + H * .84 - n[1] * scale - (y0 - y) / 2), fill=(240, 160, 0), width=3)


def main():
    out, age, want = Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "child", sys.argv[3:]
    out.mkdir(parents=True, exist_ok=True)
    body = rig.Body(age)
    ids = [i for i, _, _ in listed() if not want or any(i.startswith(w) for w in want)]
    img = Image.new("RGB", (W * N, H * 2 * len(ids)), "white")
    d = ImageDraw.Draw(img)
    for r, name in enumerate(ids):
        c = poses.CLIPS[name]
        for k in range(N):
            t = c.seconds * k / (N if c.loop else N - 1)
            J, move, _ = frame(c, t, [body])
            P = body.fk(J, move)
            P["h"], q = body.hip, (0, 0, 0, 1)
            for j in ("Skl_Root", "Spine_1", "Spine_2", "Neck", "Head"):
                q = rig.qm(q, J[j])
            P["q"] = q
            for v, view in enumerate(("front", "side")):
                draw(d, P, k * W, (2 * r + v) * H, view, 66 / body.hip, c.ground)
            d.text((k * W + 4, 2 * r * H + 4), f"{name} {t:.2f}", fill=(0, 0, 0))
        d.line((0, 2 * r * H, W * N, 2 * r * H), fill=(200, 200, 200))
    f = out / f"{age}-{'-'.join(want) or 'all'}.png"
    img.save(f)
    print(f)


if __name__ == "__main__":
    main()
