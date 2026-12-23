#!/usr/bin/env python3
"""Turn a character animation you already have into a neutral JSON clip, and check one by numbers.

    python3 tools/emoteclip.py convert <clip.vian> <out.json> [--name Floss] [--leg 0.86]
    python3 tools/emoteclip.py check <clip.json>
    python3 tools/emoteclip.py info <clip.vian> [more.vian ...]

Input: VI-Emotes pose clips (.vian), version 4 only. Bring your own: this repo has no clips, and converted emotes
must not be committed or shared. Output format, method and limits: docs/emote-clips.md.

Standard library only. The file layout was read from VI-Emotes' source (MIT, skicarver522); no code is copied.
"""
import argparse
import json
import math
import struct
import sys
from pathlib import Path

FORMAT_VERSION = 1
FPS = (1, 240)              # what the Emotes mod plays
# what a file that isn't what it says it is can raise on the way through
UNUSABLE = (OSError, ValueError, TypeError, AttributeError, LookupError, ArithmeticError, RecursionError)


def why(error):
    return str(error) if isinstance(error, (OSError, ValueError)) else "not a usable clip (%s: %s)" % (type(error).__name__, error)


# ---------------------------------------------------------------- quaternions [x, y, z, w] and vectors


def qmul(p, q):
    """The product p q (q turns first), from its vector and scalar parts."""
    x, y, z = cross(p, q)
    s, t = p[3], q[3]
    return (s * q[0] + t * p[0] + x, s * q[1] + t * p[1] + y, s * q[2] + t * p[2] + z, s * t - (p[0] * q[0] + p[1] * q[1] + p[2] * q[2]))


def qconj(q):
    return (-q[0], -q[1], -q[2], q[3])


def qnorm(q):
    n = math.sqrt(sum(c * c for c in q))
    if not n > 1e-6:
        raise ValueError("zero-length or broken quaternion")
    return tuple(c / n for c in q)


def qdot(p, q):
    return p[0] * q[0] + p[1] * q[1] + p[2] * q[2] + p[3] * q[3]


def qrot(q, v):
    r = qmul(qmul(q, (v[0], v[1], v[2], 0.0)), qconj(q))
    return r[:3]


def qangle(a, b):
    """Degrees between two unit quaternions."""
    # atan2 stays exact for tiny angles, where acos of the dot product doesn't
    d = qmul(qconj(a), b)
    return math.degrees(2 * math.atan2(math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2), abs(d[3])))


def add(v, w):
    return v[0] + w[0], v[1] + w[1], v[2] + w[2]


def sub(v, w):
    return v[0] - w[0], v[1] - w[1], v[2] - w[2]


def mul(v, s):
    """Also for quaternions."""
    return tuple(s * c for c in v)


def cross(v, w):
    """At right angles to both. Only the first three numbers count, so quaternions may be passed too."""
    (a, b, c), (d, e, f) = v[:3], w[:3]
    return b * f - c * e, c * d - a * f, a * e - b * d


def length(a):
    return math.sqrt(sum(x * x for x in a))


def unit(a):
    n = length(a)
    if n < 1e-6:
        raise ValueError("zero-length direction")
    return mul(a, 1 / n)


# ---------------------------------------------------------------- the bones a .vian names (by hash) and ours

def joaat(text):
    """The name hash .vian files use (Jenkins one-at-a-time, lower case)."""
    h = 0
    for c in text.lower().encode():
        h = (h + c) & 0xFFFFFFFF
        h = (h + (h << 10)) & 0xFFFFFFFF
        h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF
    h ^= h >> 11
    return (h + (h << 15)) & 0xFFFFFFFF


def bone_names():
    """[(name in the .vian, our name)]"""
    out = [("SKEL_Pelvis", "hips"), ("SKEL_Spine_Root", "spine_root")]
    out += [("SKEL_Spine%d" % i, "spine_%d" % i) for i in range(7)]
    out += [("SKEL_Neck0", "neck_0"), ("SKEL_Neck2", "neck_1"), ("SKEL_Head", "head")]
    for s, side in (("L", "l"), ("R", "r")):
        for a, b in (("Clavicle", "clavicle"), ("UpperArm", "upperarm"), ("Forearm", "forearm"), ("Hand", "hand"),
                     ("Thigh", "thigh"), ("Calf", "calf"), ("Foot", "foot"), ("Toe0", "toe")):
            out.append(("SKEL_%s_%s" % (s, a), "%s_%s" % (b, side)))
        for f, finger in enumerate(("thumb", "index", "middle", "ring", "pinky")):
            for j in range(3 if f == 0 else 4):  # joint 0 of the four long fingers is the bone inside the palm
                out.append(("SKEL_%s_Finger%d%d" % (s, f, j), "%s_%d_%s" % (finger, j, side)))
    return out


OUR_NAME = {joaat(a): b for a, b in bone_names()}
NEEDED = ["hips", "head"] + ["%s_%s" % (b, s) for s in "lr" for b in
                             ("clavicle", "upperarm", "forearm", "hand", "thigh", "calf", "foot", "toe")]

# ---------------------------------------------------------------- reading .vian


class Vian:
    """version, fps, loop, loop_start, body (right, forward, up), entries, offsets [frame], rotations [frame][entry]"""


def read_vian(data):
    if len(data) < 24 or data[:4] != b"VIAN":
        raise ValueError("not a .vian file")
    c = Vian()
    c.version = struct.unpack_from("<I", data, 4)[0]
    if c.version != 4:
        raise ValueError("this is .vian version %d; only version 4 stores turns from a known rest pose" % c.version)
    if len(data) < 68:
        raise ValueError("the file is cut off")
    c.fps, frames, count, loop, c.loop_start, c.flags = struct.unpack_from("<f5I", data, 8)
    if not (FPS[0] <= c.fps <= FPS[1] and 0 < frames < 100000 and 0 < count < 256 and c.loop_start < frames):
        raise ValueError("the header makes no sense")
    if not c.flags & 1:
        raise ValueError("body offsets are not in metres")
    c.loop = loop != 0
    size = 68 + 44 * count + 4 * frames * (3 + 4 * count)
    if len(data) != size:
        raise ValueError("%d bytes, expected %d" % (len(data), size))
    b = struct.unpack_from("<9f", data, 32)
    if not all(map(math.isfinite, b)):
        raise ValueError("the body frame has a value that is not a number")
    c.body = (b[0:3], b[3:6], b[6:9])
    c.entries = []
    for i in range(count):
        tag, _alt, parent, child, _flags, *v = struct.unpack_from("<IIiiI6f", data, 68 + 44 * i)
        if not (-1 <= parent < i and -1 <= child < count):
            raise ValueError("entry %d has a bad parent or child" % i)
        if not all(map(math.isfinite, v)):
            raise ValueError("entry %d has a rest direction that is not a number" % i)
        c.entries.append(dict(name=OUR_NAME.get(tag, "bone_%08x" % tag), parent=parent, child=child,
                              dir=tuple(v[:3]), palm=tuple(v[3:])))
    names = [e["name"] for e in c.entries]
    if len(set(names)) != count:
        raise ValueError("a bone is there twice")
    missing = [n for n in NEEDED if n not in names]
    if missing:
        raise ValueError("bones missing: " + ", ".join(missing))
    c.offsets, c.rotations = [], []
    stride, start = 3 + 4 * count, 68 + 44 * count
    for f in range(frames):
        row = struct.unpack_from("<%df" % stride, data, start + 4 * stride * f)
        if not all(map(math.isfinite, row)):
            raise ValueError("frame %d has a value that is not a number" % f)
        c.offsets.append(row[:3])
        c.rotations.append([qnorm(row[3 + 4 * i:7 + 4 * i]) for i in range(count)])
    return c


# ---------------------------------------------------------------- .vian -> neutral clip


def axes(body):
    """Clip space -> Y up, facing +Z, left on +X. The clip says where its right, forward and up are; that is snapped
    to whole axes, because the stored forward leans about a degree with the source's spine."""
    def snap(v):
        k = max(range(3), key=lambda i: abs(v[i]))
        if abs(v[k]) < 0.95 * length(v) or length(v) < 0.5:
            raise ValueError("the clip's body frame isn't lined up with its axes")
        return tuple(math.copysign(1.0, v[k]) if i == k else 0.0 for i in range(3))
    right, forward, up = map(snap, body)
    if cross(right, forward) != tuple(x + 0.0 for x in up):
        raise ValueError("the clip's body frame is left-handed or skewed")
    rows = (mul(right, -1), up, forward)
    turn = lambda v: tuple(sum(a * b for a, b in zip(r, v)) for r in rows)  # noqa: E731
    return turn, lambda q: turn(q[:3]) + (q[3],)


def rest_offsets(clip, turn, leg):
    """Each bone's place relative to its parent at rest. A .vian has rest DIRECTIONS for the limbs and hands but no
    lengths and nothing for the spine and fingers, so those are ordinary human proportions, scaled by the leg."""
    k = leg / 0.86
    entry = {e["name"]: e for e in clip.entries}
    d = lambda n: unit(turn(entry[n]["dir"]))  # noqa: E731
    out = {"spine_root": (0, 0, 0), "neck_0": (0, .07, 0), "neck_1": (0, .05, .01), "head": (0, .05, .01)}
    for i in range(7):
        out["spine_%d" % i] = (0, .06, 0)
    for s, x in (("l", 1), ("r", -1)):
        out["clavicle_" + s] = (.03 * x, .02, 0)
        out["thigh_" + s] = (.09 * x, -.02, 0)
        for a, b, n in (("clavicle", "upperarm", .15), ("upperarm", "forearm", .28), ("forearm", "hand", .25),
                        ("thigh", "calf", .43), ("calf", "foot", .43), ("foot", "toe", .14)):
            out["%s_%s" % (b, s)] = mul(d("%s_%s" % (a, s)), n)
        along = d("hand_" + s)
        palm = turn(entry["hand_" + s]["palm"])
        # palm = (pinky to index) x (wrist to middle finger), so this points from the pinky to the index finger
        side = unit(cross(along, palm)) if length(palm) > .5 else (0, 0, 1)
        for i, f in enumerate(("index", "middle", "ring", "pinky")):
            across = mul(side, .02 * (1 - i))
            out["%s_0_%s" % (f, s)] = add(mul(along, .03), mul(across, .5))
            out["%s_1_%s" % (f, s)] = add(mul(along, .06), mul(across, .5))
            out["%s_2_%s" % (f, s)] = mul(along, .035)
            out["%s_3_%s" % (f, s)] = mul(along, .025)
        out["thumb_0_" + s] = add(mul(along, .02), mul(side, .02))
        out["thumb_1_" + s] = out["thumb_2_" + s] = add(mul(along, .025), mul(side, .02))
    return {n: mul(v, k) for n, v in out.items()}


def convert(clip, name, leg=0.86):
    turn, turn_q = axes(clip.body)
    index = {e["name"]: i for i, e in enumerate(clip.entries)}
    parents = [e["parent"] for e in clip.entries]
    hips = index["hips"]
    # some skeletons hang the spine beside the hips; the output has one root
    parents = [hips if p < 0 and i != hips else p for i, p in enumerate(parents)]
    if hips != 0:
        raise ValueError("the hips are not the first bone")
    offsets = rest_offsets(clip, turn, leg)
    unknown = [e["name"] for e in clip.entries if e["name"] not in offsets and e["name"] != "hips"]
    if unknown:
        raise ValueError("bones this tool doesn't know: " + ", ".join(unknown))
    # A .vian stores how far each bone has turned from rest, in clip space. With every rest rotation at zero turn
    # (all bones share the character's axes at rest), that turn IS the bone's rotation in character space.
    place = {}
    for i, e in enumerate(clip.entries):
        place[i] = (0, 0, 0) if i == hips else add(place[parents[i]], offsets[e["name"]])
    hip_height = -min(p[1] for p in place.values())
    bones = [dict(name=e["name"], parent=parents[i],
                  rest_translation=[round(x, 6) + 0.0 for x in ((0, hip_height, 0) if i == hips else offsets[e["name"]])],
                  rest_rotation=[0.0, 0.0, 0.0, 1.0]) for i, e in enumerate(clip.entries)]
    frames, before = [], None
    for off, rot in zip(clip.offsets, clip.rotations):
        world = [turn_q(q) for q in rot]
        local = [world[i] if p < 0 else qnorm(qmul(qconj(world[p]), world[i])) for i, p in enumerate(parents)]
        if before:  # q and -q are the same turn; keep neighbours on the same side so they can be blended
            local = [q if qdot(q, b) >= 0 else mul(q, -1) for q, b in zip(local, before)]
        before = local
        root = add((0, hip_height, 0), mul(turn(off), leg / 0.86))
        frames.append(dict(root_translation=[round(x, 6) + 0.0 for x in root],
                           rotations=[[round(x, 7) + 0.0 for x in q] for q in local]))
    out = dict(version=FORMAT_VERSION, name=name, fps=clip.fps, frame_count=len(frames), loop=clip.loop,
               bones=bones, frames=frames)
    if clip.loop and clip.loop_start:
        out["loop_start_frame"] = clip.loop_start
    return out


# ---------------------------------------------------------------- checking a neutral clip


def pose(clip, frame):
    """{bone name: (place, rotation)} in character space"""
    rot, pos = [], []
    for i, b in enumerate(clip["bones"]):
        q, p = clip["frames"][frame]["rotations"][i], b["parent"]
        if p < 0:
            rot.append(tuple(q))
            pos.append(tuple(clip["frames"][frame]["root_translation"]))
        else:
            rot.append(qmul(rot[p], q))
            pos.append(add(pos[p], qrot(rot[p], b["rest_translation"])))
    return {b["name"]: (pos[i], rot[i]) for i, b in enumerate(clip["bones"])}


def rest_pose(clip):
    f = dict(root_translation=clip["bones"][0]["rest_translation"], rotations=[b["rest_rotation"] for b in clip["bones"]])
    return pose(dict(bones=clip["bones"], frames=[f]), 0)


def structure_errors(c):
    """Things that make a clip unreadable. Empty list = fine."""
    bad = []
    n = len(c["bones"])
    if c["version"] != FORMAT_VERSION:
        bad.append("version %r" % c["version"])
    if not FPS[0] <= c["fps"] <= FPS[1]:
        bad.append("fps %g is outside %d to %d" % ((c["fps"],) + FPS))
    for k in ("frame_count", "loop_start_frame"):
        if not isinstance(c.get(k, 0), int):
            bad.append("%s is not a whole number" % k)
    if not c["frames"]:
        bad.append("no frames")
    if c["frame_count"] != len(c["frames"]):
        bad.append("frame_count says %d, there are %d" % (c["frame_count"], len(c["frames"])))
    if not 0 <= c.get("loop_start_frame", 0) < max(1, len(c["frames"])):
        bad.append("loop_start_frame is outside the clip")
    if len({b["name"] for b in c["bones"]}) != n:
        bad.append("a bone name is there twice")
    for i, b in enumerate(c["bones"]):
        if not (b["parent"] == -1 if i == 0 else 0 <= b["parent"] < i):
            bad.append("bone %d: parent %d (one root first, parents before children)" % (i, b["parent"]))
        if len(b["rest_translation"]) != 3 or len(b["rest_rotation"]) != 4 or \
                not all(map(math.isfinite, b["rest_translation"])) or \
                not abs(math.sqrt(sum(x * x for x in b["rest_rotation"])) - 1) < 1e-4:
            bad.append("bone %d: bad rest pose" % i)
    for k, f in enumerate(c["frames"]):
        if len(f["rotations"]) != n or len(f["root_translation"]) != 3 or \
                any(len(q) != 4 for q in f["rotations"]):
            bad.append("frame %d: wrong number of values" % k)
        elif not all(math.isfinite(x) for q in f["rotations"] + [f["root_translation"]] for x in q):
            bad.append("frame %d: a value that is not a number" % k)
        elif any(abs(math.sqrt(sum(x * x for x in q)) - 1) > 1e-4 for q in f["rotations"]):
            bad.append("frame %d: a rotation that is not unit length" % k)
    return bad


def measure(c):
    """Numbers about a clip that has no structure errors."""
    names = [b["name"] for b in c["bones"]]
    F, n = c["frames"], len(c["frames"])
    first = c.get("loop_start_frame", 0)

    def step(a, b):
        turns = [qangle(x, y) for x, y in zip(F[a]["rotations"], F[b]["rotations"])]
        i = max(range(len(turns)), key=turns.__getitem__)
        return turns[i], names[i], length(sub(F[a]["root_translation"], F[b]["root_translation"]))
    steps = [step(i, i + 1) + (i,) for i in range(n - 1)]
    m = dict(bones=len(names), frames=n, fps=c["fps"], seconds=n / c["fps"])
    m["unit_error"] = max(abs(math.sqrt(sum(x * x for x in q)) - 1) for f in F for q in f["rotations"])
    m["sign_flips"] = sum(qdot(a, b) < 0 for x, y in zip(F, F[1:]) for a, b in zip(x["rotations"], y["rotations"]))
    if steps:
        m["max_turn"] = max(steps)
        m["max_root_step"] = max(s[2] for s in steps)
        # a jump is one step far bigger than the steps before and after it, however fast the dance is
        turns = [[qangle(a, b) for a, b in zip(x["rotations"], y["rotations"])] for x, y in zip(F, F[1:])]
        spike = (0.0, "", 0)
        for i in range(1, len(turns) - 1):
            for k, name in enumerate(names):
                spike = max(spike, (turns[i][k] - 2 * max(turns[i - 1][k], turns[i + 1][k]), name, i + 1))
        for i in range(2, n - 2):  # or one odd frame: far out and straight back, between calm neighbours
            for k, name in enumerate(names):
                out = min(turns[i - 1][k], turns[i][k])
                if out > spike[0]:
                    across = qangle(F[i - 1]["rotations"][k], F[i + 1]["rotations"][k])
                    spike = max(spike, (out - 2 * max(turns[i - 2][k], turns[i + 1][k], across), name, i))
        m["spike"] = spike
    if c["loop"]:
        m["seam"] = step(n - 1, first)[:3]
    rest = rest_pose(c)
    P = [pose(c, i) for i in range(n)]
    if all(k in rest for k in NEEDED):
        m["left_is_plus_x"] = all(rest[b + "_l"][0][0] > 0 > rest[b + "_r"][0][0] for b in ("hand", "foot", "thigh"))
        m["toes_forward"] = all(rest["toe_" + s][0][2] > rest["foot_" + s][0][2] for s in "lr")
        m["upright"] = min(p["head"][0][1] - p["hips"][0][1] for p in P) > 0

        def bend(p, a, b, d, s):  # how far the middle joint sits in front of the line between the outer two, by the hips
            lo, mid, hi = p[a + s][0], p[b + s][0], p[d + s][0]
            line = unit(sub(hi, lo))
            v = sub(mid, lo)
            v = sub(v, mul(line, sum(x * y for x, y in zip(v, line))))
            return qrot(qconj(p["hips"][1]), v)[2]
        m["knee_forward"] = min(bend(p, "thigh_", "calf_", "foot_", s) for p in P for s in "lr")
        low = [min(p[k + s][0][1] for k in ("toe_", "foot_") for s in "lr") for p in P]
        m["lowest_foot"] = (min(low), max(low))
        slide = 0.0
        for a, b in zip(P, P[1:]):  # the slower foot: at least one should stand still in an on-the-spot dance
            slide = max(slide, min(length(sub(a["toe_" + s][0], b["toe_" + s][0])) for s in "lr"))
        m["planted_slide"] = slide
        # both feet hold their place and only the names tell them apart, so this catches crossed-over names
        m["feet_x"] = tuple(sum(p["foot_" + s][0][0] for p in P) / n for s in "lr")
    return m


def report(c):
    """(lines, problems)"""
    bad = structure_errors(c)
    if bad:
        return [], bad
    m = measure(c)
    out = ["%s: %d bones, %d frames at %g fps (%.2f s), %s" % (
        c["name"], m["bones"], m["frames"], m["fps"], m["seconds"],
        "loops from frame %d" % c.get("loop_start_frame", 0) if c["loop"] else "plays once")]
    out.append("rotations: length off by at most %.1e, %d sign flips" % (m["unit_error"], m["sign_flips"]))
    if m["sign_flips"]:
        bad.append("neighbouring frames have rotations with opposite signs")
    if "max_turn" in m:
        t = m["max_turn"]
        out.append("biggest turn in one frame: %.1f degrees (%s, frame %d); root moves at most %.1f cm a frame"
                   % (t[0], t[1], t[3], 100 * m["max_root_step"]))
        if m["spike"][0] > 45:  # sharp dance hits reach about 40
            bad.append("%s jumps at frame %d" % m["spike"][1:])
    if "seam" in m and "max_turn" in m:
        s = m["seam"]
        out.append("last frame back to the loop start: %.1f degrees (%s), %.1f cm" % (s[0], s[1], 100 * s[2]))
        if s[0] > 1.35 * m["max_turn"][0] + 6 or s[2] > 1.35 * m["max_root_step"] + .012:
            bad.append("the loop doesn't close: the step back is bigger than any step inside the clip")
    if "lowest_foot" in m:
        out.append("at rest: left on +X %s, toes on +Z %s; head above hips in every frame: %s"
                   % (m["left_is_plus_x"], m["toes_forward"], m["upright"]))
        out.append("average place of the feet: left x %+.2f m, right x %+.2f m; knees bend forward by at least %.1f cm"
                   % (m["feet_x"] + (100 * m["knee_forward"],)))
        out.append("lowest foot joint: %.1f to %.1f cm above the floor; the stiller foot slides at most %.1f cm a frame"
                   % (100 * m["lowest_foot"][0], 100 * m["lowest_foot"][1], 100 * m["planted_slide"]))
        if not (m["left_is_plus_x"] and m["toes_forward"]):
            bad.append("left and right, or front and back, are swapped at rest")
        if m["lowest_foot"][0] < -.1 or m["lowest_foot"][0] > .1:
            bad.append("the feet never reach the floor, or go through it")
    return out, bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub_ = ap.add_subparsers(dest="cmd", required=True)
    p = sub_.add_parser("convert", help="a .vian to a neutral clip")
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--name")
    p.add_argument("--leg", type=float, default=0.86, help="thigh + shin of the rest pose in metres (default 0.86)")
    p = sub_.add_parser("check", help="check a neutral clip")
    p.add_argument("clip", type=Path)
    p = sub_.add_parser("info", help="which .vian files can be converted")
    p.add_argument("source", type=Path, nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "info":
        failed = 0
        for path in a.source:
            try:
                _, bad = report(convert(read_vian(path.read_bytes()), path.stem))
                print("%s: %s" % (path.name, "ok" if not bad else "converts, but: " + "; ".join(bad)))
            except UNUSABLE as e:
                failed += 1
                print("%s: no (%s)" % (path.name, why(e)))
        return 1 if failed else 0
    try:
        if a.cmd == "convert":
            if not 0.2 <= a.leg <= 2:
                raise ValueError("--leg is in metres, 0.2 to 2")
            if a.out.suffix.lower() == ".vian" or a.out.exists() and a.source.exists() and a.out.samefile(a.source):
                raise ValueError("the output would replace a clip: give it a name ending in .json")
            clip = convert(read_vian(a.source.read_bytes()), a.name or a.source.stem, a.leg)
        else:
            clip = json.loads(a.clip.read_text(encoding="utf-8"))
        lines, bad = report(clip)
    except UNUSABLE as e:
        print("error: %s" % why(e), file=sys.stderr)
        return 2
    print("\n".join(lines + ["PROBLEM: " + b for b in bad]))
    if a.cmd == "convert":
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(clip, separators=(",", ":")), encoding="utf-8")
        print("wrote %s" % a.out)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
