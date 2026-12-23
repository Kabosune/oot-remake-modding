"""tools/emoteclip.py: reading .vian, turning it into a neutral clip, and noticing broken ones. No game files or real
emotes: the clips here are built by hand.

    python3 tests/test_emoteclip.py

Standard library only.
"""
import contextlib
import copy
import io
import json
import math
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import emoteclip as ec  # noqa: E402

NAMES = [a for a, _ in ec.bone_names()]
AT = {n: i for i, n in enumerate(NAMES)}
FRAMES = 40


def parent(n):
    if n in ("SKEL_Pelvis", "SKEL_Spine_Root"):
        return -1
    fixed = {"SKEL_Spine0": "SKEL_Spine_Root", "SKEL_Neck0": "SKEL_Spine6", "SKEL_Neck2": "SKEL_Neck0", "SKEL_Head": "SKEL_Neck2"}
    if n in fixed:
        return AT[fixed[n]]
    if n.startswith("SKEL_Spine"):
        return AT["SKEL_Spine%d" % (int(n[-1]) - 1)]
    s, part = n[:7], n[7:]
    if part.startswith("Finger"):
        return AT[s + "Hand"] if part[-1] == "0" else AT[n[:-1] + str(int(n[-1]) - 1)]
    up = {"UpperArm": "Clavicle", "Forearm": "UpperArm", "Hand": "Forearm", "Calf": "Thigh", "Foot": "Calf", "Toe0": "Foot"}
    return AT[s + up[part]] if part in up else AT["SKEL_Spine6" if part == "Clavicle" else "SKEL_Pelvis"]


# rest directions in clip space: Z up, facing -Y, so the character's left is +X
DIRS = {"Clavicle": ("UpperArm", (1, 0, 0)), "UpperArm": ("Forearm", (.6, 0, -.8)), "Forearm": ("Hand", (.6, 0, -.8)),
        "Hand": ("Finger20", (.6, 0, -.8)), "Thigh": ("Calf", (0, 0, -1)), "Calf": ("Foot", (0, 0, -1)), "Foot": ("Toe0", (0, -.9, -.43589))}


def turn(axis, deg):
    h = math.radians(deg) / 2
    return tuple(a * math.sin(h) for a in axis) + (math.cos(h),)


def wave(f):
    return math.sin(2 * math.pi * f / FRAMES)


def world(name, f):
    """The turn from rest, clip space. The left arm swings forward and back about the clip's X axis, the hips lean."""
    lean = turn((0, 1, 0), 10 * wave(f))
    if any(k in name for k in ("Thigh", "Calf", "Foot", "Toe")):
        return (0, 0, 0, 1)
    if name.startswith("SKEL_L_") and "Clavicle" not in name:
        return ec.qmul(turn((1, 0, 0), 40 * wave(f)), lean)
    return lean


def vian(version=4, loop=1, start=0, body=(-1, 0, 0, 0, -1, 0, 0, 0, 1), edit=None, scale=1.0):
    out = b"VIAN" + struct.pack("<If5I", version, 30.0, FRAMES, len(NAMES), loop, start, 1) + struct.pack("<9f", *body)
    for n in NAMES:
        child, d, palm = -1, (0, 0, 0), (0, 0, 0)
        if n[7:] in DIRS:
            c, d = DIRS[n[7:]]
            child, x = AT[n[:7] + c], 1 if n[5] == "L" else -1
            d = (d[0] * x, d[1], d[2])
            if c == "Finger20":  # (pinky to index = forward, -Y) x along
                palm = ec.cross((0, -1, 0), d)
        out += struct.pack("<IIiiI6f", ec.joaat(n), 0, parent(n), child, 0, *d, *palm)
    for f in range(FRAMES):
        out += struct.pack("<3f", .1 * wave(f), 0, 0)
        for n in NAMES:
            q = world(n, f)
            if edit:
                q = edit(n, f, q)
            out += struct.pack("<4f", *(c * scale for c in q))
    return out


def fails(fn, text):
    try:
        fn()
    except ValueError as e:
        assert text in str(e), "%r is not in %r" % (text, str(e))
        return
    raise AssertionError("no error, expected: " + text)


def near(a, b, eps=1e-4):
    assert len(a) == len(b) and all(abs(x - y) < eps for x, y in zip(a, b)), (a, b)


def clip(**kw):
    return ec.convert(ec.read_vian(vian(**kw)), "Test")


def test_convert():
    c = clip()
    assert ec.report(c)[1] == []
    assert (c["version"], c["name"], c["fps"], c["frame_count"], c["loop"]) == (1, "Test", 30, FRAMES, True)
    assert "loop_start_frame" not in c and len(c["bones"]) == len(NAMES)
    assert c["bones"][0]["name"] == "hips" and [b["parent"] for b in c["bones"]].count(-1) == 1
    # every bone ends up where the source turned it: clip (x, y, z) is (x, z, -y) here
    for f in (0, 10, 33):
        p = ec.pose(c, f)
        for old, new in ec.bone_names():
            x, y, z, w = world(old, f)
            assert ec.qangle(p[new][1], (x, z, -y, w)) < .01, (new, f)


def test_directions():
    c = clip()
    rest = ec.rest_pose(c)
    assert rest["hand_l"][0][0] > .3 and rest["hand_r"][0][0] < -.3       # left is +X
    assert rest["toe_l"][0][2] > .1 and rest["head"][0][1] > 1.3          # faces +Z, Y up
    assert abs(min(p[1] for p, _ in rest.values())) < 1e-5                # stands on the floor
    near(ec.sub(rest["foot_l"][0], rest["calf_l"][0]), (0, -.43, 0))
    for s in "lr":                                                        # index in front of the pinky
        assert rest["index_1_" + s][0][2] > rest["pinky_1_" + s][0][2] + .02
    # turning by +40 degrees about the clip's X (the character's left) moves a hanging arm forward: (0,0,-1) -> (0,+,-)
    # in clip space is backwards, since the clip faces -Y; only the left hand may move that way
    quarter, start = ec.pose(c, FRAMES // 4), ec.pose(c, 0)
    assert quarter["hand_l"][0][2] < start["hand_l"][0][2] - .15
    assert abs(quarter["hand_r"][0][2] - start["hand_r"][0][2]) < .05
    near([quarter["hips"][0][0]], [.1])


def test_other_axes():
    """The same dance stored facing +Y (left on -X) must give the same clip."""
    flip = lambda n, f, q: (-q[0], -q[1], q[2], q[3])  # noqa: E731
    data = bytearray(vian(body=(1, 0, 0, 0, 1, 0, 0, 0, 1), edit=flip))
    for i in range(len(NAMES)):
        at = 68 + 44 * i + 20
        v = struct.unpack_from("<6f", data, at)
        struct.pack_into("<6f", data, at, -v[0], -v[1], v[2], -v[3], -v[4], v[5])
    for f in range(FRAMES):
        at = 68 + 44 * len(NAMES) + 4 * f * (3 + 4 * len(NAMES))
        struct.pack_into("<f", data, at, -struct.unpack_from("<f", data, at)[0])
    a, b = clip(), ec.convert(ec.read_vian(bytes(data)), "Test")
    for x, y in zip(a["bones"], b["bones"]):
        near(x["rest_translation"], y["rest_translation"])
    for x, y in zip(a["frames"], b["frames"]):
        near(x["root_translation"], y["root_translation"])
        assert all(ec.qangle(p, q) < .01 for p, q in zip(x["rotations"], y["rotations"]))


def test_signs_and_lengths():
    # q and -q are the same turn, and a source may store unnormalised values: neither may reach the output
    c = clip(edit=lambda n, f, q: tuple(-x for x in q) if f % 3 == 1 else q, scale=1.5)
    m = ec.measure(c)
    assert m["sign_flips"] == 0 and m["unit_error"] < 1e-5 and m["max_turn"][0] < 15


def test_loops():
    assert clip(start=8)["loop_start_frame"] == 8
    c = clip(loop=0)
    assert c["loop"] is False and "seam" not in ec.measure(c) and ec.report(c)[1] == []


def test_leg():
    a, b = clip(), ec.convert(ec.read_vian(vian()), "Test", leg=.43)
    near(ec.mul(a["bones"][0]["rest_translation"], .5), b["bones"][0]["rest_translation"])
    near(ec.mul(a["frames"][10]["root_translation"], .5), b["frames"][10]["root_translation"])


def test_bad_files():
    good = vian()
    for data, text in ((b"RIFF" + good[4:], "not a .vian"), (good[:40], "cut off"), (good[:-4], "expected"), (good + b"\0", "expected"),
                       (vian(version=3), "version 3"), (vian(start=FRAMES), "header"),
                       (vian(edit=lambda n, f, q: (0, 0, 0, 0)), "quaternion"),
                       (vian(edit=lambda n, f, q: (math.nan,) * 4), "not a number"),
                       (good[:68] + struct.pack("<I", 1) + good[72:], "bones missing: hips")):
        fails(lambda: ec.read_vian(data), text)

    def patched(at, form, *values):
        d = bytearray(good)
        struct.pack_into(form, d, at, *values)
        return lambda: ec.read_vian(bytes(d))
    head = AT["SKEL_Head"]
    fails(patched(8, "<f", 300.0), "header")
    fails(patched(8, "<f", math.nan), "header")
    fails(patched(28, "<I", 0), "metres")
    fails(patched(32, "<f", math.nan), "body frame")
    fails(patched(68 + 44 * 3 + 8, "<i", 3), "bad parent")                  # its own parent
    fails(patched(68 + 44 * 3 + 12, "<i", len(NAMES)), "bad parent or child")
    fails(patched(68 + 44 * head, "<I", ec.joaat("SKEL_Neck0")), "twice")
    for at in (20, 32):                                                     # rest direction, palm
        fails(patched(68 + 44 * AT["SKEL_L_Hand"] + at, "<f", math.nan), "rest direction")
    fails(lambda: clip(body=(1, 0, 0, 0, -1, 0, 0, 0, 1)), "left-handed")
    fails(lambda: clip(body=(.7, .7, 0, -.7, .7, 0, 0, 0, 1)), "lined up")


def test_check_finds_problems():
    good = clip()

    def problem(change, text):
        c = copy.deepcopy(good)
        change(c)
        bad = ec.report(c)[1]
        assert any(text in b for b in bad), (text, bad)

    def crossed(c):
        for b in c["bones"]:
            if b["name"][-2:] in ("_l", "_r"):
                b["name"] = b["name"][:-1] + ("r" if b["name"][-1] == "l" else "l")
    hand = [b["name"] for b in good["bones"]].index("hand_l")
    problem(crossed, "swapped")
    problem(lambda c: c["frames"][20]["rotations"].__setitem__(hand, [1.0, 0.0, 0.0, 0.0]), "hand_l jumps")
    problem(lambda c: (c["frames"].__delitem__(slice(FRAMES // 4, None)), c.update(frame_count=FRAMES // 4)), "loop doesn't close")
    problem(lambda c: c.update(frame_count=3), "frame_count")
    problem(lambda c: c["frames"][5]["rotations"].__setitem__(3, [0, 0, 0, 2]), "unit length")
    problem(lambda c: c["frames"][5]["rotations"].pop(), "wrong number")
    problem(lambda c: c["frames"][7]["rotations"].__setitem__(0, [-x for x in c["frames"][7]["rotations"][0]]), "opposite signs")
    problem(lambda c: c["bones"][4].update(parent=9), "parent 9")
    problem(lambda c: c["bones"][4].update(name="hips"), "twice")
    problem(lambda c: c["bones"][4].update(rest_translation=[0, math.nan, 0]), "bad rest pose")
    problem(lambda c: c["frames"][5]["root_translation"].__setitem__(0, math.inf), "not a number")
    problem(lambda c: c.update(loop_start_frame=1.5), "whole number")
    for fps in (0, .9, 241, math.inf, math.nan):
        problem(lambda c: c.update(fps=fps), "outside 1 to 240")
    problem(lambda c: [f["root_translation"].__setitem__(1, 3.0) for f in c["frames"]], "floor")


def test_command_line():
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        src, old, out = Path(d, "a.vian"), Path(d, "old.vian"), Path(d, "sub", "a.json")
        src.write_bytes(vian())
        old.write_bytes(vian(version=3))
        assert ec.main(["convert", str(src), str(out), "--name", "Wave"]) == 0
        assert json.loads(out.read_text())["name"] == "Wave"
        assert ec.main(["check", str(out)]) == 0
        assert ec.main(["convert", str(old), str(out)]) == 2
        assert ec.main(["info", str(src)]) == 0 and ec.main(["info", str(src), str(old)]) == 1
        # never over a clip, its own or another
        before = src.read_bytes()
        assert ec.main(["convert", str(src), str(src)]) == 2 == ec.main(["convert", str(src), str(old)])
        same = Path(d, "clip.dat")
        same.write_bytes(before)
        assert ec.main(["convert", str(same), str(same)]) == 2
        assert src.read_bytes() == before == same.read_bytes() and old.read_bytes() == vian(version=3)
        gone = str(Path(d, "gone.vian"))
        assert ec.main(["convert", gone, str(out)]) == 2 == ec.main(["check", gone]) and ec.main(["info", str(src), gone]) == 1
        for text in ("{}", "[]", "7", "[" * 100000):
            out.write_text(text)
            assert ec.main(["check", str(out)]) == 2, text[:9]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all passed")
