#!/usr/bin/env python3
"""Emotes in the module tests' fake game: the real module next to the real Core, with a made-up clip on Link's bones.

    python3 tests/test_emotes.py [--plain | --console] [child] [adult] [rest] [--clip <file.json>] [--log]

Needs what tests/test_kaegae_modules.py needs (clang, lld, llvm, Unicorn) and no game files. The clip is made by
mods/emotes/tools/make_test_clip.py; --clip takes another one (which stays on your PC)."""
import json
import math
import struct
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent / "mods" / "emotes" / "tools"
sys.path[:0] = [str(HERE), str(TOOLS)]
import bake  # noqa: E402
import make_test_clip  # noqa: E402
import rig  # noqa: E402
import test_kaegae_modules as tm  # noqa: E402
import test_web_shooters_game as wg  # noqa: E402

A, X, L, R3, PLUS = 1 << 0, 1 << 2, 1 << 6, 1 << 5, 1 << 10
COMBO = L | X
PATH = b"kaeemote:/kaegae/emotes/emote.kemote"
LOOK = "Detailed log = 1\n"


def world_of(fakes, files, rays, data, child=True, settings=LOOK):
    def card(w):
        out = w.g.sdk.exports
        if data is not None:
            w.g.p.write(out["sdk_extra"], data)
            w.g.p.write(out["sdk_extra_path"], PATH + b"\0")
            w.g.p.write(out["sdk_extra_len"], struct.pack("<i", len(data)))
    w = wg.World(fakes, files, rays, settings, child, "kabosune.emotes", card)
    w.dt = 1 / 60
    return w


def bones(w):
    """{bone: (turn, place)} as the game worked them out, relative to where Link stands."""
    raw = struct.unpack(f"<{12 * len(w.bones)}f", w.g.p.read(w.sk + 4 + 4 * 128 + 24 * 128 + 48 * 128, 48 * len(w.bones)))
    out = {}
    for b, i in w.bones.items():
        m = raw[12 * i:12 * i + 12]
        out[b] = ([m[0:3], m[4:7], m[8:11]], (m[3] - w.drawn[0], m[7] - w.drawn[1], m[11] - w.drawn[2]))
    return out


def apart(m, q):
    """Degrees between a 3 x 3 and a turn."""
    c = sum(sum(rig.qr(q, e)[i] * m[i][k] for i in range(3)) for k, e in enumerate(((1, 0, 0), (0, 1, 0), (0, 0, 1))))
    return math.degrees(math.acos(max(-1, min(1, (c - 1) / 2))))


def rest_of(age):
    """link_rest.h's numbers of one age: ({bone: turn}, {root, hip_x, ...})"""
    import re
    text = (TOOLS.parent / "src" / "link_rest.h").read_text().split("LINK_REST[2] = {")[1].split(".root = ")[1 + (age == "adult")]
    n = dict(zip(("root", "hip_x", "hip_z", "ankle_y", "thigh", "shin"), (float(x) for x in re.findall(r"(-?[\d.]+)f", text)[:6])))
    q = [tuple(float(x) for x in r) for r in re.findall(r"\{ (-?[\d.]+)f, (-?[\d.]+)f, (-?[\d.]+)f, (-?[\d.]+)f \}", text)]
    return dict(zip(rig.JOINTS + rig.FINGERS, q)), n


def check_pose(fakes, files, rays, clip, age):
    """The whole way on one age: the emote as the tool made it, on his bones, his feet where the clip has them, and back."""
    data, frames = bake.pack(clip), bake.bake(clip)
    w = world_of(fakes, files, rays, data, age == "child")
    g, (rest, n) = w.g, rest_of(age)
    w.frames(5)
    assert not w.taken() and w.posed == 0 and not g.logged("on Link's bones"), "his model was touched before an emote"
    before = bones(w)
    assert w.frame(COMBO)[0] == 0, "the game saw the combination"
    assert w.taken() and g.logged(f"emotes: on Link's bones ({age}"), g.p.log[-4:]
    steps, was, worst, low, high, slide = [], bones(w), {}, 9, -9, {"L": [], "R": []}
    legs = n["thigh"] + n["shin"]
    for k in range(int(2.2 * len(clip["frames"]) / clip["fps"] * 60)):
        w.frame()
        now = bones(w)
        steps.append(max(math.dist(now[b][1], was[b][1]) for b in ("Wrist_L", "Wrist_R", "Head", "Ankle_L", "Ankle_R")))
        was = now
        t = (g.p.ticks * 0 + (k + 1)) / 60
        if t < .25:
            continue
        # which moment of the clip this is, from the mod's own words (its clock is the system's)
        for h in "LR":
            slide[h].append(now[f"Ankle_{h}"][1])
            low, high = min(low, now[f"Ankle_{h}"][1][1]), max(high, now[f"Ankle_{h}"][1][1])
    # one frame against the tool's own answer: the clip's frame that fits best must fit in every bone
    best = None
    for turn, move, feet in frames:
        off = {b: apart(now[b][0], rig.unit(rig.qm(turn[i], rest[b]))) for i, b in enumerate(rig.JOINTS + rig.FINGERS) if not b.startswith("Leg")}
        if best is None or sum(off.values()) < sum(best[0].values()):
            best = off, move, feet
    off, move, feet = best
    name = max(off, key=off.get)
    assert off[name] < 6, ("a bone isn't where the clip has it", name, off[name])       # up to half a step between two frames
    for i, h in enumerate("LR"):
        goal = (n["hip_x"] * (1 - 2 * i) + feet[i][0] * legs, n["ankle_y"] + feet[i][1] * legs, n["hip_z"] + feet[i][2] * legs)
        gap = math.dist(goal, now[f"Ankle_{h}"][1])
        assert gap < .02, ("a foot isn't where the clip has it", h, goal, now[f"Ankle_{h}"][1])
        for a, b, want in ((f"Leg_1_{h}", f"Leg_2_{h}", n["thigh"]), (f"Leg_2_{h}", f"Ankle_{h}", n["shin"])):
            assert abs(math.dist(now[a][1], now[b][1]) - want) < 1e-3, "a leg changed its length"
        knee, line = now[f"Leg_2_{h}"][1], [(p + q) / 2 for p, q in zip(now[f"Leg_1_{h}"][1], now[f"Ankle_{h}"][1])]
        assert knee[2] > line[2] - .02, "a knee bends backwards"
    moved = {h: max(math.dist(p[::2], slide[h][0][::2]) for p in slide[h]) for h in "LR"}
    said = [float(x.split("off by ")[1].split()[0]) for x in g.logged("off by")]
    assert said and max(said[1:]) < .2, ("the mod's own check: his bones aren't as asked for", said)
    assert not w.held() and w.pos == [0.0, 0.0, 0.0], "the mod moved Link himself"
    # and back: the player walks, the game sees it, and a moment later his model is the game's, table included
    assert w.frame(0, ly=30000)[2] == 30000 and g.logged("the player does something else")
    w.frames(30)
    after = bones(w)
    assert not w.taken() and w.posed == 0 and g.logged("Link's bones are the game's again")
    assert max(math.dist(before[b][1], after[b][1]) for b in before) < 1e-6
    assert not g.p.unresolved and g.p.u32(w.sym["model_bad"]) == 0
    print(f"Emotes: ok ('{clip['name']}' on the {age}'s bones: ankles {low:.3f} to {high:.3f} m high (standing {n['ankle_y']:.3f}), they move {max(moved.values()) * 100:.1f} cm at "
          f"most, no joint more than {max(steps) * 100:.1f} cm a frame, off by {max(said[1:]):.2f} degrees at most)")
    if "--log" in sys.argv:
        print("  " + "\n  ".join(x for x in g.p.log if "emotes" in x))


def check_rest(fakes, files, rays, data):
    w = world_of(fakes, files, rays, data)
    g = w.g
    w.frames(3)
    g.expect("emotes 0.2.0: ready")

    def begin(w=w):
        w.frames(20)
        k = w.said("' starts at")
        w.frame(COMBO)
        w.frames(20)
        assert w.said("' starts at") == k + 1 and w.taken() and w.posed > .05, w.g.p.log[-4:]

    def ended(why, w=w):
        assert w.said("stopped after") and why in w.g.logged("stopped after")[-1], (why, w.g.logged("stopped after")[-1:], w.g.p.log[-3:])
        w.frames(20)
        assert not w.taken() and w.posed == 0, f"{why}: his model isn't the game's again"

    # the buttons: each alone is the game's; the pair isn't, nor what is left of it; pressed again it stops
    assert w.frame(L)[0] == L and w.frame(X)[0] == X and not w.said("' starts at")
    w.frames(2)
    w.frame(COMBO)
    assert w.frame(X)[0] == 0 and w.frames(3, X)[0] == 0 and w.frame(0)[0] == 0
    w.frames(20)
    assert w.said("' starts at") == 1 and not w.said("stopped"), "letting go of the buttons ended it"
    w.frames(5, R3)
    w.frames(200)
    assert not w.said("stopped"), "looking round ended it"
    assert w.frame(COMBO)[0] == 0
    ended("pressed it again")
    begin()
    assert w.frame(A)[0] == A, "the game didn't get the button that ends it"
    ended("something else")
    for kw in (dict(lx=-20000), dict(ly=20000)):
        begin()
        w.frame(**kw)
        ended("something else")
    begin()
    w.pos = [0.4, 0.0, 0.0]
    w.frames(2)
    ended("he moved")
    w.pos = [0.0, 0.0, 0.0]
    begin()
    g.p.write(w.LIFE + 8, struct.pack("<i", 8))
    w.frame()
    ended("he lost health")
    g.p.write(w.LIFE + 8, struct.pack("<i", 12))

    status = lambda bits: (w.PARTP + 0xE4C, struct.pack("<I", bits), bytes(4))      # noqa: E731
    reasons = {"hurt": status(8), "carrying": status(4), "climbing": status(0x200), "on a ledge": status(0x400), "in the water": status(0x20000),
               "an event or a talk": (w.MGR + 0x68, struct.pack("<Q", 1), bytes(8)), "riding": (w.RIDE + 0x58A, b"\x08\0", b"\0\0"),
               "dead": (w.LIFE + 8, bytes(4), struct.pack("<i", 12)), "the game holds him": (w.BODY + 0x70, struct.pack("<I", 1 << 11), bytes(4)),
               "isn't on the ground": (w.RESULT + 0x10, struct.pack("<I", 1), bytes(4))}
    for why, (at, on, off) in reasons.items():
        begin()
        g.p.write(at, on)
        w.frame()
        ended(why)
        k = w.said("' starts at")
        w.frame(COMBO)
        w.frames(3)
        assert w.said("' starts at") == k and why in g.logged("not now:")[-1], f"{why}: it starts all the same"
        g.p.write(at, off)
    # the Mods menu
    begin()
    w.frames(3, PLUS | 1 << 11)
    w.frames(20)
    assert not w.taken() and w.posed == 0
    w.frames(3, PLUS | 1 << 11)
    w.frames(3)
    # paused: no movement updates. His pose goes at once, and his model is given back when the game goes on
    begin()
    w.frames(6, gone=True)
    w.pose()
    assert w.posed == 0 and g.logged("paused or loading"), "still posed in a pause"
    w.frames(5)
    assert not w.taken()
    # another area while he dances: the old model's memory is something else by then
    begin()
    old = w.unit
    w.frames(2, gone=True)
    g.p.write(old, b"\xA5" * 0x330)
    w.frames(20, gone=True)
    w.link_at(w.LINK + 0x800)
    w.model(False, w.UNIT + 0x1000)
    w.frames(5)
    assert g.p.read(old, 0x330) == b"\xA5" * 0x330, "something was written to a model that is gone"
    assert not w.taken()
    begin()
    assert g.logged("on Link's bones (adult")
    # straight from one Link to the next, without a pause between
    w.link_at(w.LINK)
    w.model(True)
    w.frames(3)
    assert "Link was made again" in g.logged("stopped after")[-1] and w.posed == 0
    # other bones in the same unit (a change of clothes) and the mod switched off by Core: calc() alone goes back to the game's pose
    begin()
    for _ in range(25):
        w.pose()
    assert w.posed == 0, "nobody asks for the pose any more, and it is still there"
    w.frame(A)
    w.frames(20)
    # somebody else's function in the table: hands off
    table = g.p.read(tm.MAIN_BASE + wg.UNIT_TABLE - 16, 0x340)
    g.p.write(w.OUT + 0x1000, table)
    g.p.write(w.OUT + 0x1010 + 0x298, struct.pack("<Q", w.sym["model_calc"]))
    w.q((w.unit, w.OUT + 0x1010))
    w.frame(COMBO)
    assert "another mod" in g.logged("not now:")[-1] and g.p.u64(w.unit) == w.OUT + 0x1010
    assert not w.held() and not g.p.unresolved and g.p.u32(w.sym["model_bad"]) == 0
    print(f"Emotes: ok (its buttons, {len(reasons) + 9} ways to end it, another area, a model that isn't free)")

    # an emote that isn't there, or isn't one; one that ends by itself, one with a beginning
    broken = {"none": None, "empty": b"", "cut off": data[:-4], "too long": data + bytes(4), "other version": data[:4] + b"\2" + data[5:],
              "no frames": data[:8] + bytes(4) + data[12:56], "a loop from nowhere": data[:12] + b"\xff\xff" + data[14:],
              "not a number": data[:-4] + struct.pack("<f", math.nan), "no turn": data[:56] + bytes(8) + data[64:]}
    for name, bad in broken.items():
        w = world_of(fakes, files, rays, bad)
        w.frames(3)
        w.frame(COMBO)
        w.frames(3)
        assert "there is no emote file" in w.g.logged("not now:")[-1] and not w.taken(), name
    once = dict(make_test_clip.make(), loop=False)
    w = world_of(fakes, files, rays, bake.pack(once))
    begin(w)
    w.frames(80)
    ended("it is over", w)
    intro = dict(make_test_clip.make(), loop_start_frame=30)
    w = world_of(fakes, files, rays, bake.pack(intro))
    begin(w)
    w.frames(400)
    assert not w.said("stopped"), "a loop with a beginning ended"
    print(f"Emotes: ok ({len(broken)} broken files refused, an emote that ends, one with a beginning)")


def main():
    args = sys.argv
    clip = json.loads(Path(args[args.index("--clip") + 1]).read_text()) if "--clip" in args else make_test_clip.make()
    parts = [p for p in ("child", "adult", "rest") if p in args] or ["child", "adult", "rest"]
    for tm.CONSOLE in [c for c, flag in ((False, "--plain"), (True, "--console")) if flag in args] or [False, True]:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            fakes, rays = tm.build_fakes(tmp), wg.build_fake_rays(tmp)
            files = tm.kaemod.build([tm.kaemod.Mod(tm.REPO / "mods" / "emotes")], False, tmp / "emotes")
            for age in ("child", "adult"):
                if age in parts:
                    check_pose(fakes, files, rays, clip, age)
            if "rest" in parts:
                check_rest(fakes, files, rays, bake.pack(clip))
    print("all Emotes tests passed")


if __name__ == "__main__":
    main()
