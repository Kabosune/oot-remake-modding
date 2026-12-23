# SPDX-License-Identifier: GPL-3.0-only
"""A made-up emote in the neutral format, for tests and for trying the mod without anyone's animation: hips and straight arms swing
against each other, the feet stay where they are.        python3 make_test_clip.py <out.json>"""
import json
import math
import sys
from pathlib import Path

from rig import about, add, between, norm, qc, qm, qr, sub, unit

THIGH, SHIN = (.03, -.43, 0), (.02, -.43, -.02)


def bones():
    out = [("hips", None, (0, .93, 0)), ("spine_root", "hips", (0, 0, 0))]
    out += [(f"spine_{i}", f"spine_{i - 1}" if i else "spine_root", (0, .06, 0)) for i in range(7)]
    out += [("neck_0", "spine_6", (0, .07, 0)), ("neck_1", "neck_0", (0, .05, 0)), ("head", "neck_1", (0, .05, 0))]
    for h, x in (("l", 1), ("r", -1)):
        m = lambda v, x=x: (v[0] * x, v[1], v[2])       # noqa: E731
        out += [(f"clavicle_{h}", "spine_6", m((.03, .02, 0))), (f"upperarm_{h}", f"clavicle_{h}", m((.15, 0, 0))),
                (f"forearm_{h}", f"upperarm_{h}", m((.14, -.24, 0))), (f"hand_{h}", f"forearm_{h}", m((.12, -.21, .06)))]
        for f, z in (("thumb", .03), ("index", .02), ("middle", .01), ("ring", 0), ("pinky", -.01)):
            for k in range(3 if f == "thumb" else 4):
                out.append((f"{f}_{k}_{h}", f"{f}_{k - 1}_{h}" if k else f"hand_{h}", m((.015, -.03, 0 if k else z))))
        out += [(f"thigh_{h}", "hips", m((.09, -.02, 0))), (f"calf_{h}", f"thigh_{h}", m(THIGH)), (f"foot_{h}", f"calf_{h}", m(SHIN)), (f"toe_{h}", f"foot_{h}", (0, -.05, .13))]
    names = [b[0] for b in out]
    return [dict(name=n, parent=names.index(p) if p else -1, rest_translation=list(t), rest_rotation=[0, 0, 0, 1]) for n, p, t in out]


def leg(hip, foot, thigh, shin):
    """Turns of thigh and shin that put the foot there, the knee to the front."""
    way = sub(foot, hip)
    d, a, b = norm(way), norm(thigh), norm(shin)
    u = unit(way)
    ahead = unit(sub((0, 0, 1), tuple(x * u[2] for x in u)))
    along = (a * a + d * d - b * b) / (2 * d)
    knee = add(hip, add(tuple(x * along for x in u), tuple(x * math.sqrt(max(0, a * a - along * along)) for x in ahead)))
    return between(thigh, sub(knee, hip)), between(shin, sub(foot, knee))


def make(frames=40, fps=30.0):
    B = bones()
    ix = {b["name"]: i for i, b in enumerate(B)}
    out = []
    for k in range(frames):
        s = math.sin(2 * math.pi * k / frames)
        root = (.08 * s, .885, 0)
        turn = {b["name"]: (0, 0, 0, 1) for b in B}
        hips = about((0, 0, 1), -.12 * s)
        turn["hips"], turn["spine_3"] = hips, about((0, 0, 1), .16 * s)
        for h, x in (("l", 1), ("r", -1)):
            turn[f"upperarm_{h}"] = about((0, 0, 1), -.7 * s - .1 * x)
            for f in ("index", "middle", "ring", "pinky"):
                for j in (1, 2, 3):
                    turn[f"{f}_{j}_{h}"] = about((0, 0, 1), -.7 * x)
            foot = (x * .14, .05, -.02)
            hip = add(root, qr(hips, B[ix[f"thigh_{h}"]]["rest_translation"]))
            t, c = leg(hip, foot, B[ix[f"calf_{h}"]]["rest_translation"], B[ix[f"foot_{h}"]]["rest_translation"])
            turn[f"thigh_{h}"], turn[f"calf_{h}"], turn[f"foot_{h}"] = qm(qc(hips), t), qm(qc(t), c), qc(c)
        out.append(dict(root_translation=list(root), rotations=[list(turn[b["name"]]) for b in B]))
    return dict(version=1, name="Test swing", fps=fps, frame_count=frames, loop=True, bones=B, frames=out)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(make()))
