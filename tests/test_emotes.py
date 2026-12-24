#!/usr/bin/env python3
"""Emotes in the module tests' fake game: the real module next to the real Core, with made-up dances and songs.

    python3 tests/test_emotes.py [--plain | --console] [child] [adult] [rest] [wheel] [pair] [files] [music] [song] [off] [--clip <file.json>] [--log]

Needs what tests/test_kaegae_modules.py needs (clang, lld, llvm, Unicorn) and no game files. The clip is made by
mods/emotes/tools/make_test_clip.py; --clip takes another one (which stays on your PC). Parts can run at the same time."""
import itertools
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

A, B, X, Y, L, R, R3, PLUS, MINUS, COMBO = (1 << k for k in (0, 1, 2, 3, 6, 7, 5, 10, 11, 15))     # the wheel: D-pad down
FOLDER = "kaeemote:/kaegae/emotes/"
LOOK = "Detailed log = 1\n"
UP, FULL = (0, 32000), 1 << 14
WAY = [(round(32000 * math.sin(k * math.pi / 4)), round(32000 * math.cos(k * math.pi / 4))) for k in range(8)]     # the stick, slot by slot
RATE, FILES = 48000, 0x42000000
SOUND_SYSTEM, REQUEST, RELEASE = (x - wg.BASE for x in (0x84ca06d0, 0x80d41a00, 0x81019230))


def song(frames, before=b"", rate=RATE, channels=2, bits=16, tag=1):
    """A WAV whose samples say where they are: frame = left + 16384 * right."""
    data = b"".join(struct.pack("<hh", k % FULL, k // FULL) for k in range(frames))
    fmt = struct.pack("<4sIHHIIHH", b"fmt ", 16, tag, channels, rate, rate * channels * bits // 8, channels * bits // 8, bits)
    body = b"WAVE" + fmt + before + struct.pack("<4sI", b"data", len(data)) + data
    return struct.pack("<4sI", b"RIFF", len(body)) + body


def build_fakes(tmp):
    """The module tests' fakes, with threads and an audio stream in the sdk."""
    main, sdks = tm.build_fakes(tmp)
    obj, elf = tmp / "sdk-streams.o", tmp / "sdk-streams.elf"
    tm.run("clang", *tm.FAKE_FLAGS, "-DWITH_STREAMS", "-c", HERE / "kaegae" / "fake_sdk.c", "-o", obj)
    tm.run("ld.lld", "-shared", "-Bsymbolic", "--hash-style=both", "--build-id=sha1", "-z", "norelro", "-z", "max-page-size=4096",
           "-T", tm.kaemod.CORE / "module.ld", "-o", elf, tmp / "crt0.S.o", obj, tmp / "sdk-libc.o")
    return main, dict(sdks, sdk=elf.read_bytes())


class World(wg.World):
    """The fake game with an SD card, the mod's own threads, an audio stream that plays, and the sound system's way to be quiet."""
    LIFTER, SOUND, NAMES = 0x4003C000, 0x4003D000, 0x4003E000
    FSKL = {True: 0x41008000, False: 0x4100C000}

    def __init__(self, fakes, files, rays, card, child=True, settings=LOOK, broken=None):
        self.card, self.broken = card, broken or {}
        self.threads, self.sound, self.heard, self.quiet_heard, self.stuck, self.jammed, self.half = [], [], 0, 0, False, False, 0
        super().__init__(fakes, files, rays, settings, child, "kabosune.emotes", World.before)
        self.dt = 1 / 60

    def before(self):
        g, main = self.g, tm.MAIN_BASE
        self.q((self.COMP + 0x2C8, self.LIFTER), (main + SOUND_SYSTEM, self.SOUND), (self.SOUND, self.SOUND + 0x100), (self.SOUND + 0x160, self.SOUND + 0x200))
        g.p.write(self.SOUND + 0x200, struct.pack("<i", 0x1234))
        for at, name in ((REQUEST, "duck_request"), (RELEASE, "duck_release")):
            to = self.sym[name]
            g.p.write(main + at, struct.pack("<3I", 0xD2800010 | (to & 0xFFFF) << 5, 0xF2A00010 | (to >> 16) << 5, 0xD61F0200))
        g.p.uc.mem_map(FILES, 0x2000000)
        self.put_card(self.card)
        for name, value in self.broken.items():
            g.p.write(g.sdk.exports[name], struct.pack("<i", value))

    def put_card(self, card):
        g, at, table = self.g, FILES, b""
        for name, data in card.items():
            data = data.encode() if isinstance(data, str) else data
            table += struct.pack("<96sQq", (FOLDER + name).encode(), at, len(data))
            g.p.write(at, data)
            at += len(data) + 15 & ~15
        g.p.write(g.sdk.exports["sdk_extra"], table)
        g.p.write(g.sdk.exports["sdk_extra_count"], struct.pack("<i", len(card)))

    def model(self, child, unit=wg.World.UNIT):
        """His skeleton as the game loads it, next to the base class's: 0x58 bytes a bone, turns as angles about x, y and z."""
        super().model(child, unit)
        g, res, d = self.g, self.FSKL[bool(child)], wg.SKELETONS["child" if child else "adult"]
        names = self.NAMES + (0 if child else 0x100)
        rows, text, at = b"", b"", res + 0x40 + 0x58 * len(self.bones)
        for b in self.bones:
            x, y, z, w = d[b]["rot"] if b != "Root" else (0, 0, 0, 1)
            p = d[b]["pos"] if b != "Root" else (0, 0, 0)
            tilt = max(-1, min(1, 2 * (w * y - x * z)))
            angles = (2 * math.atan2(x, w), math.asin(tilt), 0) if abs(tilt) > .99999 else (math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)), math.asin(tilt),
                      math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))
            rows += (struct.pack("<Q", at + len(text)) + bytes(0x1A) + struct.pack("<h", -1 if b == "Root" else self.bones[d[b]["parent"]])).ljust(0x3C, b"\0")
            rows += struct.pack("<3f", *angles) + bytes(4) + struct.pack("<3f", *p)
            text += (struct.pack("<H", len(b)) + b.encode() + b"\0").ljust(len(b) + 4 & ~1, b"\0")
        assert len(rows) == 0x58 * len(self.bones) and len(rows) + len(text) < 0x3F00
        g.p.write(res, b"FSKL" + bytes(12) + struct.pack("<Q", res + 0x40) + bytes(0x20) + struct.pack("<H", len(self.bones)))
        g.p.write(res + 0x40, rows + text)
        self.q((unit + 0xD8, names), (names + 0x60, names + 0x80), (names + 0x90, names + 0xA0), (names + 0xB8, res))

    # ---- the mod's threads: each runs until it sleeps ----
    def thread(self, k):
        g, uc = self.g, self.g.p.uc
        out = g.sdk.exports
        while len(self.threads) < g.sdk_int("sdk_thread_count"):
            self.threads.append(None)
        if k >= len(self.threads):
            return
        fn, arg, stack, size, _, started = struct.unpack("<4Qii", g.p.read(out["sdk_threads"] + 48 * k, 40))
        if not started:
            return
        game, sleep = uc.context_save(), out["_ZN2nn2os11SleepThreadENS_8TimeSpanE"]
        if self.threads[k] is None:
            uc.reg_write(tm.emu.UC_ARM64_REG_X0, arg)
            uc.reg_write(tm.emu.UC_ARM64_REG_SP, stack + size)
            uc.reg_write(tm.emu.UC_ARM64_REG_X30, tm.emu.RETURN_AT)
            at = fn
        else:
            uc.context_restore(self.threads[k])
            at = uc.reg_read(tm.emu.UC_ARM64_REG_X30)
        uc.emu_start(at, sleep, count=30_000_000)
        assert uc.reg_read(tm.emu.UC_ARM64_REG_PC) == sleep, "a thread that doesn't sleep"
        self.threads[k] = uc.context_save()
        uc.context_restore(game)

    def play(self, seconds):
        """The audio system: it plays what is queued; what was written since the last time is kept in self.sound."""
        if self.jammed:
            return
        g, out = self.g, self.g.sdk.exports
        self.half += seconds * RATE
        n, queued = int(self.half), g.sdk_int("sdk_stream_queued")
        self.half -= n
        g.p.write(out["sdk_stream_queued"], struct.pack("<i", max(0, queued - n)))
        self.heard += min(n, queued)

    def feed(self):
        g, out = self.g, self.g.sdk.exports
        self.thread(1)
        count = g.p.u32(out["sdk_sound_count"])
        assert count - len(self.sound) < 1 << 14
        while len(self.sound) < count:
            at = len(self.sound) % (1 << 14)
            n = min(count - len(self.sound), (1 << 14) - at)
            raw = struct.unpack(f"<{2 * n}h", g.p.read(out["sdk_sound"] + 4 * at, 4 * n))
            self.sound += zip(raw[::2], raw[1::2])

    def frame(self, *a, **kw):
        got = super().frame(*a, **kw)
        if not self.stuck:
            self.thread(0)
        for _ in range(3):
            self.play(self.dt / 3)
            self.feed()
        return got

    def quiet(self):
        """How often the game's music is asked to be quiet right now."""
        assert self.g.p.u32(self.sym["duck_bad"]) == 0, "a wrong request to the sound system"
        return self.g.p.u32(self.sym["duck_count"])

    def state(self, value):
        self.g.p.write(self.LIFTER + 0x2B0, struct.pack("<I", value))

    combo = COMBO

    def pick(self, slot=0, pages=0):
        """The wheel as a player uses it: hold, page, point, let go. What the game saw of it: nothing."""
        self.frames(3, self.combo)
        for _ in range(pages):
            self.frames(2, self.combo | R)
            self.frames(2, self.combo)
        x, y = WAY[slot]
        saw = [self.frame(self.combo, lx=x, ly=y) for _ in range(3)] + [self.frame(0, lx=x, ly=y) for _ in range(2)] + [self.frame()]
        assert all(v[:3] == (0, 0, 0) for v in saw), ("the game saw the wheel being used", saw)

    def dance(self, slot=0, pages=0):
        k = self.said("' starts at")
        self.pick(slot, pages)
        self.frames(24)
        assert self.said("' starts at") == k + 1 and self.taken() and self.posed > .02, self.g.p.log[-6:]

    def clean(self):
        assert self.quiet() == 0, "the game's own music stays quiet"
        assert not self.held() and not self.g.p.unresolved and self.g.p.u32(self.sym["model_bad"]) == 0
        assert self.g.sdk_int("sdk_auto_abort") == 1 and self.g.sdk_int("sdk_never_aborts") == 1 and self.g.sdk_int("sdk_aborts") == 0


def world_of(fakes, files, rays, data, child=True, settings=LOOK):
    return World(fakes, files, rays, {"list.txt": "test | Test swing\n", "test.kemote": data}, child, settings)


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
    """How his bones stand in a T pose, worked out here once more: ({bone: turn}, {root, hip_x, ...})"""
    d = wg.SKELETONS[age]

    def world(b):
        if b == "Root":
            return (0, 0, 0, 1), (0, 0, 0)
        q, p = world(d[b]["parent"])
        return rig.qm(q, d[b]["rot"]), rig.add(p, rig.qr(q, d[b]["pos"]))
    at = {b: world(b) for b in rig.JOINTS + rig.FINGERS}
    turn = {b: (0, 0, 0, 1) for b in rig.JOINTS}
    for h, side in (("L", 1), ("R", -1)):
        for a, b, to in (("Arm_1", "Arm_2", (side, 0, 0)), ("Arm_2", "Wrist", (side, 0, 0)), ("Leg_1", "Leg_2", (0, -1, 0)), ("Leg_2", "Ankle", (0, -1, 0))):
            turn[f"{a}_{h}"] = rig.between(rig.sub(at[f"{b}_{h}"][1], at[f"{a}_{h}"][1]), to)
        turn[f"Wrist_{h}"] = turn[f"Arm_2_{h}"]
    for f in rig.FINGERS:
        turn[f] = turn["Wrist_" + f[-1]]
    hip, knee, ankle = (at[b][1] for b in ("Leg_1_L", "Leg_2_L", "Ankle_L"))
    return ({b: rig.unit(rig.qm(turn[b], at[b][0])) for b in at},
            dict(root=at["Skl_Root"][1][1], hip_x=hip[0], hip_z=hip[2], ankle_y=ankle[1], thigh=math.dist(hip, knee), shin=math.dist(knee, ankle)))


def check_pose(fakes, files, rays, clip, age):
    """The whole way on one age: the emote as the tool made it, on his bones, his feet where the clip has them, and back."""
    data, frames = bake.pack(clip), bake.bake(clip)
    w = world_of(fakes, files, rays, data, age == "child")
    g, (rest, n) = w.g, rest_of(age)
    w.frames(5)
    assert not w.taken() and w.posed == 0 and not g.logged("on Link's bones"), "his model was touched before an emote"
    before = bones(w)
    w.pick()
    while not w.taken():
        w.frame()
        assert len(g.p.log) < 200, g.p.log[-5:]
    assert g.logged(f"emotes: on Link's bones ({age}"), g.p.log[-4:]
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
    w.frames(60)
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


def wheel(w):
    """The wheel on the picture: {its colours: squares}; empty when it is closed."""
    out = {}
    for x, y, wide, high, rgb in w.g.rects():
        if rgb in (0x1B2622, 0x2C4238, 0x3A2826, 0xE8B83C) and high == 4:
            out[rgb] = out.get(rgb, 0) + wide * high
    return out


def check_wheel(fakes, files, rays, data):
    other = bake.pack(dict(make_test_clip.make(20), name="Other"))
    names = [f"e{k}" for k in range(11)]
    card = {"list.txt": "\ufeff# a comment\r\n\r\n" + "".join(f"{n} | Emote {k} \u00e9\r\n" for k, n in enumerate(names)) + "gone | Gone\r\n",
            **{f"{n}.kemote": other if k % 2 else data for k, n in enumerate(names)}}
    w = World(fakes, files, rays, card)
    g = w.g
    w.frames(3)
    g.expect("12 in the list, 0 lines not understood", "'gone': its .kemote file is missing")
    # held: open, everything hidden, Link doesn't walk; nothing chosen: closed without a dance
    w.frames(2, COMBO)
    for kw in (dict(lx=32000), dict(ly=-32000), dict()):
        assert w.frames(4, COMBO | A | Y, **kw)[:5] == (0, 0, 0, 0, 0), "the game saw something while choosing"
    seen = wheel(w)
    assert len(seen) == 2 and 0xE8B83C in seen and abs(seen[0x2C4238] / seen[0xE8B83C] - 7) < .4, seen
    assert w.g.sdk_int("sdk_rect_count") < 2500, w.g.sdk_int("sdk_rect_count")
    assert w.frames(2, COMBO | A | Y | B)[0] == 0 and not wheel(w), "B doesn't close it"
    assert w.frames(3, A | Y)[0] == 0 and w.frame()[0] == 0 and w.frame(A)[0] == A, "buttons the wheel had are pressed for the game"
    w.frames(3)
    w.frames(4, COMBO)
    assert wheel(w)
    w.frames(30)
    assert not wheel(w) and not w.said("' starts at"), "nothing was chosen, and he dances"
    # the stick still pushed after letting go isn't a wish to walk, but one second later it is
    w.frames(4, COMBO, lx=32000)
    assert w.frames(40, 0, lx=32000)[1] == 0 and w.said("'e2' starts at") == 1
    assert w.frames(40, 0, lx=32000)[1] == 32000 and "something else" in g.logged("stopped after")[-1]
    # every slot, both pages, an empty one and one that is missing
    w.frames(20)
    for k in range(11):
        w.dance(k % 8, k // 8 if k in (0, 8) else 0)                        # the page stays where it was
        assert f"'e{k}' starts" in g.logged("' starts at")[-1], (k, g.logged("' starts at")[-1])
        w.frame(A)
        w.frames(15)
    n = w.said("' starts at")
    w.pick(3)
    assert "Gone: its .kemote file is missing" in g.logged("on the screen")[-1]
    w.pick(6)
    w.frames(20)
    assert w.said("' starts at") == n, "an empty slot was danced"
    # over a dance: cancelled it goes on, another one takes its place
    w.dance(1)
    k = w.said("stopped after")
    w.frames(5, COMBO)
    w.frames(3, COMBO | B)
    w.frames(30)
    assert w.said("stopped after") == k and w.posed > .02, g.p.log[-5:]
    w.dance(0)
    assert w.said("stopped after") == k + 1 and "'e8'" in g.logged("' starts at")[-1]
    w.frame(A)
    # hurt, or something else begins, while the wheel is open; then a pause
    w.frames(20)
    w.frames(4, COMBO, lx=32000)
    g.p.write(w.PARTP + 0xE4C, struct.pack("<I", 8))
    w.frames(3, COMBO, lx=32000)
    assert not wheel(w) and "hurt" in g.logged("Not now")[-1]
    g.p.write(w.PARTP + 0xE4C, bytes(4))
    n = w.said("' starts at")
    w.frames(30)
    w.frames(4, COMBO, lx=32000)
    w.frames(8, COMBO, gone=True, lx=32000)
    assert not wheel(w)
    w.frames(30)
    assert w.said("' starts at") == n
    # the right stick picks too, and the camera stays where it is until it has been let go
    w.right = 32000, 0
    assert w.frames(4, COMBO)[3:] == (0, 0) and w.frames(3)[3:] == (0, 0)
    w.right = 1000, 0
    assert w.frame()[3:] == (1000, 0)
    w.frames(24)
    assert w.said("' starts at") == n + 1, g.p.log[-5:]
    w.frame(A)
    w.frames(20)
    # part of something bigger: that isn't for the wheel
    n = w.said("' starts at")
    assert w.frames(3, R)[0] == R and w.frames(10, R | COMBO)[0] == R | COMBO and not wheel(w) and w.frames(10, COMBO)[0] == COMBO and not wheel(w)
    w.frames(5)
    # a new emote on the card shows up the next time it is opened
    w.put_card({"list.txt": "new | New one | volume=50\n", "new.kemote": data})
    w.dance(0)
    assert "'new' starts" in g.logged("' starts at")[-1]
    w.frame(A)
    w.frames(20)
    w.clean()
    assert g.sdk_int("sdk_extra_open") == 0, "a file was left open"
    print("Emotes: ok (the wheel: 8 slots, pages, cancelled, over a dance, nothing of it reaches the game)")


def check_pair(fakes, files, rays, data):
    """Two buttons as the wheel's binding, which the player can set."""
    w = World(fakes, files, rays, {"list.txt": "test | Test swing\n", "test.kemote": data}, True, LOOK + "Emote wheel = 0x44\n")
    w.combo = L | X
    w.frames(3)
    assert w.frame(L)[0] == L and w.frame(X)[0] == X and w.frames(5)[0] == 0
    # one button of the pair while he dances: the game gets it a moment later, and it ends the dance; so does tapping it
    for tap in (False, True):
        w.dance()
        if tap:
            w.frames(3, L)
            w.frames(2)
        else:
            assert w.frame(L)[0] == 0 and w.frames(20, L)[0] == L
        assert "something else" in w.g.logged("stopped after")[-1] and w.said("stopped after") == tap + 1
        w.frames(20)
        assert not w.taken()


def check_files(fakes, files, rays, data):
    """An empty pack, a missing one, and everything that can be wrong with a file: a clear message, and the game goes on."""
    for card, why in (({}, "list.txt can't be opened"), ({"list.txt": ""}, "0 in the list, 0 lines"), ({"list.txt": "# nothing\n"}, "0 in the list, 0 lines"),
                      ({"list.txt": "\0\xff|||\n../x | Up\n"}, "0 in the list, 2 lines")):
        w = World(fakes, files, rays, card)
        w.frames(3)
        w.frames(4, COMBO, lx=32000)
        assert w.said(why), (why, w.g.p.log[-3:])
        assert set(wheel(w)) == {0x1B2622, 0xE8B83C} or set(wheel(w)) == {0x1B2622}, wheel(w)
        w.frames(20)
        assert not w.said("' starts at") and not w.taken()
        w.clean()
    lines = {"ok": True, "ok | A name that is far too long to fit on it": True, "ok|Fine|music=a.wav|loop=0.000000-25.200000|volume=80": True, "ok | x |": True,
             "UP | Up": False, "a/b | No": False, "abcdefghijklmnopqrstuvwxy | 25": False, "ok | x | music=../a.wav": False, "ok | x | music=": False,
             "ok | x | loop=5-2": False, "ok | x | loop=nan-2": False, "ok | x | loop=1": False, "ok | x | volume=loud": False, "ok | x | wrong=1": False,
             "ok | x | loop=0-99999": False, " | x": False, "ok | x | loop=0-1x": False}
    w = World(fakes, files, rays, {"list.txt": "\n".join(lines), "ok.kemote": data})
    w.frames(3)
    good = sum(lines.values())
    w.g.expect(f"{good} in the list, {len(lines) - good} lines not understood")
    w = World(fakes, files, rays, {"list.txt": "ok | x\n" * 5000, "ok.kemote": data})
    w.frames(3)
    w.g.expect("64 in the list", "too long")
    # damage found in the head (grey on the wheel) or only when it is danced
    broken = {"empty": b"", "cut off": data[:-4], "too long": data + bytes(4), "other version": data[:4] + b"\2" + data[5:],
              "no frames": data[:8] + bytes(4) + data[12:56], "a loop from nowhere": data[:12] + b"\xff\xff" + data[14:],
              "not a number": data[:-4] + struct.pack("<f", math.nan), "no turn": data[:56] + bytes(8) + data[64:]}
    w = World(fakes, files, rays, {"list.txt": "".join(f"b{k} | {n}\n" for k, n in enumerate(broken)), **{f"b{k}.kemote": v for k, v in enumerate(broken.values())}})
    w.frames(3)
    for k, name in enumerate(broken):
        w.pick(k)
        w.frames(20)
        assert f"{name}: its .kemote file is damaged" in w.g.logged("on the screen")[-1] and not w.taken(), (name, w.g.p.log[-3:])
    w.clean()
    assert w.g.sdk_int("sdk_extra_open") == 0
    # a card that fails while it is read, and one that never answers
    w = world_of(fakes, files, rays, data)
    w.frames(3)
    w.g.p.write(w.g.sdk.exports["sdk_extra_broken"], struct.pack("<i", 1))
    w.pick()
    w.frames(20)
    assert not w.taken() and not w.said("' starts at")
    w.g.p.write(w.g.sdk.exports["sdk_extra_broken"], bytes(4))
    w.dance()
    w.frame(A)
    w.frames(20)
    w.frames(3, COMBO, lx=0, ly=32000)
    w.stuck = True
    w.frames(400)
    assert not w.taken() and w.said("' starts at") == 1
    # no threads at all: the mod stays off and says so
    w = World(fakes, files, rays, {}, broken={"sdk_thread_result": 0x1C03})
    w.frames(3, COMBO)
    w.g.expect("no thread for the SD card (0x1c03)", "doing nothing")
    print(f"Emotes: ok (no pack, {len(lines)} kinds of lines, {len(broken)} broken dances, a card that fails or hangs)")


def check_music(fakes, files, rays, data):
    dance = 40 / 30                                                         # seconds of the made-up one
    wav, start, end = song(5 * RATE, b"LIST" + struct.pack("<I", 5) + b"hello\0"), round(.2 * RATE), round((.2 + 2 * dance) * RATE)
    card = {"list.txt": f"a | With | music=a.wav | loop=0.200000-{.2 + 2 * dance:.6f}\nb | Without\nc | Missing | music=c.wav\nd | Wrong rate | music=d.wav\n"
                        "e | Not a song | music=e.wav\nf | Cut | music=f.wav\ng | Quiet | music=a.wav | volume=25\nh | All of it | music=h.wav\n",
            "a.wav": wav, "d.wav": song(9000, rate=44100), "e.wav": b"hello" * 20, "f.wav": wav[:30], "h.wav": song(RATE), **{f"{n}.kemote": data for n in "abcdefgh"}}
    w = World(fakes, files, rays, card, settings=LOOK + "Music volume = 100\n")
    g = w.g

    def rests(why):
        """The dance is over: the song fades within 0.1 s (and what is queued), and the game's music is asked back exactly once."""
        assert w.quiet() == 0, f"{why}: the game's music isn't back"
        w.frames(12)
        n = len(w.sound)
        w.frames(5)
        assert not any(any(v) for v in w.sound[n:]), f"{why}: the song goes on"

    w.frames(5)
    assert g.sdk_int("sdk_stream_opens") == 0, "a stream before anything is played"
    w.dance()
    assert w.quiet() == 1
    w.frames(600)
    # every sample, in order, round and round where the list says, none lost and none twice
    at = [a + FULL * b for a, b in w.sound]
    first = next(i for i, v in enumerate(at) if v > 2000)
    want = at[first]
    for i, v in enumerate(at[first:]):
        assert v == want, ("the song isn't as written", i, v, want)
        want = want + 1 if want + 1 < end else start
    assert len(at) - first > 3 * (end - start)
    apart = [abs(float(x.split("dance ")[1].split()[0])) for x in g.logged("s heard, dance")]
    assert len(apart) > 30 and max(apart[4:]) < 12, apart
    assert " 0 holes" in g.logged("s heard, dance")[-1]
    # the dance and what is heard agree: the clip's frame on his bones, against the sample that is playing
    w.frame(A)
    rests("a button")
    # every other way it ends
    status = w.PARTP + 0xE4C
    def hurt(): g.p.write(status, struct.pack("<I", 8)); w.frame(); g.p.write(status, bytes(4))                 # noqa: E702
    def event(): g.p.write(w.MGR + 0x68, struct.pack("<Q", 1)); w.frame(); g.p.write(w.MGR + 0x68, bytes(8))    # noqa: E702
    def menu(): w.frames(3, PLUS | MINUS); w.frames(2); w.frames(3, PLUS | MINUS)                              # noqa: E702
    def other(): w.dance(1); assert g.logged("no music") and w.quiet() == 0; w.frame(A)                         # noqa: E702
    for why, do in dict(stick=lambda: w.frame(lx=30000), hurt=hurt, event=event, menu=menu, pause=lambda: w.frames(6, gone=True), other=other).items():
        w.frames(20)
        w.dance()
        assert w.quiet() == 1, why
        w.frames(10)
        do()
        rests(why)
    # the mod stops being called at all: the song ends by itself
    w.frames(20)
    w.dance()
    n = len(w.sound)
    for _ in range(60):
        g.p.ticks += round(31250000 / 60)
        for _ in range(3):
            w.play(1 / 180)
            w.feed()
    assert not any(any(v) for v in w.sound[-RATE // 5:]) and len(w.sound) > n
    w.frames(3)
    w.frame(A)
    rests("no beat")
    # songs that can't be played: a message, and he dances all the same. A quiet one, and one that goes round as a whole
    for slot, why in ((2, "missing"), (3, "48000 Hz"), (4, "WAV"), (5, "damaged")):
        w.frames(20)
        w.dance(slot)
        assert why in g.logged("on the screen")[-1] and w.quiet() == 0, g.p.log[-3:]
        w.frame(A)
        rests(why)
    w.frames(20)
    n = len(w.sound)
    w.dance(6)
    w.frames(60)
    assert 3500 < max(a for a, _ in w.sound[n:]) < 4097, max(a for a, _ in w.sound[n:])
    w.frame(A)
    w.frames(20)
    n = len(w.sound)
    w.dance(7)
    w.frames(150)
    at = [a + FULL * b for a, b in w.sound[n:]]
    assert any(p == RATE - 1 and q == 0 for p, q in zip(at, at[1:])), "the whole song doesn't go round"
    # a card that is slow for two seconds isn't heard
    w.stuck = True
    w.frames(120)
    w.stuck = False
    w.frames(120)
    assert w.quiet() == 1 and not w.said("the song is lost")
    w.frame(A)
    rests("a slow card")
    w.frames(200)
    w.clean()
    assert g.sdk_int("sdk_extra_open") == 0 and g.sdk_int("sdk_stream_opens") == 1
    # switched off in the settings, one at a time; a system without an audio stream
    for settings, broken, plays, quiet in (("Music = 0\n", {}, 0, 0), ("Music volume = 0\n", {}, 0, 0), ("Quieten the game's music = 0\n", {}, 1, 0), ("", {"sdk_stream_result": 0x99}, 0, 0)):
        w = World(fakes, files, rays, card, settings=LOOK + settings, broken=broken)
        w.frames(5)
        w.dance()
        w.frames(90)
        assert w.posed > .02 and bool(any(any(v) for v in w.sound)) == bool(plays) and w.quiet() == quiet, (settings, broken, w.quiet())
        w.frame(A)
        rests(settings or "no stream")
        w.clean()
    print(f"Emotes: ok (the song sample by sample over {len(at)} samples and more, the dance within {max(apart[4:]):.1f} ms of it, 8 ways to end it, songs that can't be played)")


def check_song(fakes, files, rays, data):
    """The wheel over a dance with a song, and songs that stop coming: he always dances on, and the game's music always comes back."""
    wav = song(9 * RATE)
    card = {"list.txt": "a | One | music=a.wav\nb | Two | music=b.wav\nc | A loop of nothing | music=a.wav | loop=0-0.00003\n",
            "a.wav": wav, "b.wav": wav[:44] + wav[44 + 4 * RATE:], **{f"{n}.kemote": data for n in "abc"}}

    def start(slot=0):
        w = World(fakes, files, rays, card, settings=LOOK + "Music volume = 100\n")
        w.frames(5)
        w.dance(slot)
        w.frames(30)
        assert w.quiet() == 1
        return w

    def heard(w, since=0):
        return [a + FULL * b for a, b in w.sound[since:]]

    def dances(w, frames):
        """He moves all the time, evenly: the pose never stands still or jumps back."""
        steps, was = [], bones(w)["Wrist_L"][1]
        for _ in range(frames):
            w.frame()
            now = bones(w)["Wrist_L"][1]
            steps.append(math.dist(was, now))
            was = now
        still = max((sum(1 for _ in g) for k, g in itertools.groupby(steps, lambda v: v < 1e-4) if k), default=0)
        assert still < 6 and max(steps) < .06, ("he hangs or jitters", still, max(steps))

    def lost(w, why):
        assert w.said("the song is lost") == 1 and why in w.g.logged("the song is lost")[0] and w.quiet() == 0, w.g.p.log[-5:]
        assert w.said("dancing without it") == 1 and not w.said("stopped after")
        dances(w, 120)
        n = len(w.sound)
        w.frames(5)
        assert not any(any(v) for v in w.sound[n:]) and w.quiet() == 0 and w.posed > .02

    # opened and cancelled, twice: every sample of the song still comes, in order, far beyond what was in the buffer
    w = start()
    for _ in range(2):
        w.frames(20, COMBO)
        assert wheel(w)
        w.frames(3, COMBO | B)
        w.frames(5)
        assert not wheel(w)
    n = len(w.sound)
    dances(w, 300)
    at = heard(w, n)
    assert w.quiet() == 1 and all(q == (p + 1) % (9 * RATE) for p, q in zip(at, at[1:])) and len(at) > 4 * RATE, "the song doesn't go on"
    assert not w.said("stopped after") and " 0 holes" in w.g.logged("s heard, dance")[-1]
    # let go of on another dance: the first song ends, the second one begins at its beginning
    w.dance(1)
    w.frames(60)
    at = [v for v in heard(w, len(w.sound) - RATE // 2) if v]
    assert w.quiet() == 1 and "'b' starts" in w.g.logged("' starts at")[-1] and RATE < at[-1] < 4 * RATE, at[-1:]
    w.frame(A)
    w.frames(30)
    w.clean()
    # the card fails in the middle of a song; it is taken out for good, or only for so long that the buffer is empty; the audio stream stops
    w = start()
    w.g.p.write(w.g.sdk.exports["sdk_extra_broken"], struct.pack("<i", 1))
    w.frames(330)
    assert w.said("the music can't be read any more")
    lost(w, "SD card")
    w.g.p.write(w.g.sdk.exports["sdk_extra_broken"], bytes(4))
    w.dance(1)                                                              # and the next one has its song again
    w.frames(60)
    assert w.quiet() == 1 and any(heard(w, len(w.sound) - 4000))
    w.frame(A)
    w.frames(30)
    w.clean()
    w = start()
    w.stuck = True
    w.frames(330)
    lost(w, "SD card")
    w.stuck = False
    lost(w, "SD card")
    w.frame(A)
    w.frames(200)
    w.clean()
    assert w.g.sdk_int("sdk_extra_open") == 0
    w = start()
    w.jammed = True
    w.frames(330)
    assert w.said("the audio stream takes nothing") == 1 and w.quiet() == 0 and not w.said("stopped after")
    w.pick(1)                                                               # the next one doesn't wait for it for ever
    w.frames(100)
    assert "'b' starts" in w.g.logged("' starts at")[-1] and w.posed > .02 and w.quiet() == 0
    w.jammed = False
    w.frame(A)
    w.frames(60)
    w.dance(0)
    w.frames(60)
    assert w.quiet() == 1 and any(heard(w, len(w.sound) - 4000)), "the stream runs again, and the music doesn't"
    w.frame(A)
    w.frames(30)
    w.clean()
    # a loop of one sample is no loop
    w = start(2)
    w.frames(60)
    assert max(heard(w)) > RATE // 2
    # the wheel opened again while a dance is still being read: nothing starts under it
    w = start()
    w.pick(1)
    w.stuck = True
    w.frames(20)
    n = w.said("' starts at")
    w.frames(5, COMBO)
    w.stuck = False
    w.frames(30, COMBO)
    assert wheel(w) and w.said("' starts at") == n and w.said("opened again") == 1 and w.quiet() == 0
    x, y = WAY[1]
    w.frames(3, COMBO, lx=x, ly=y)
    w.frames(40)
    assert w.said("' starts at") == n + 1 and "'b'" in w.g.logged("' starts at")[-1] and w.quiet() == 1
    w.frame(A)
    w.frames(30)
    w.clean()
    print("Emotes: ok (the wheel over a dance with a song: cancelled, another one; a card that fails or stops mid song, a stream that stops)")


def check_off(tmp, files):
    """Where it can't run it says so and does nothing at all: on Longshot, and on game version 1.0.0."""
    for version, longshot, why in (("1.1.1", True, "emotes: this is Longshot"), ("1.0.0", False, "emotes: game version '1.0.0' isn't supported yet"),
                                   ("1.0.0", True, "emotes: this is Longshot")):
        was, tm.PACK = tm.PACK, tm.PACKS[version]
        try:
            g = tm.Game(build_fakes(tmp / f"off-{version}-{longshot}"), files, longshot=longshot)
            g.game("game_boot")
            for buttons in (0, COMBO, COMBO | A, 0):
                g.set_controller(buttons, 32000)
                g.frame()
                assert g.states(0)[-1][:2] == (buttons, 32000), "the game doesn't get its buttons"
            g.expect(why, "doing nothing")
            assert g.sdk_int("sdk_thread_count") == 0 and g.sdk_int("sdk_never_aborts") == 0 and not g.p.unresolved and not g.logged("emotes 0.3.0: ready")
            assert g.sdk_int("sdk_stream_opens") == 0 and (not longshot or g.sdk_int("sdk_mounts") + g.sdk_int("sdk_sd_card_mounts") == 0), "the SD card was asked for"
        finally:
            tm.PACK = was
    print("Emotes: ok (off on Longshot, without a look at the SD card, and off on 1.0.0; the game keeps its buttons)")


def check_rest(fakes, files, rays, data):
    w = world_of(fakes, files, rays, data)
    g = w.g
    w.frames(3)
    g.expect("emotes 0.3.0: ready")

    def begin(w=w):
        w.frames(20)
        w.dance()

    def ended(why, w=w):
        assert w.said("stopped after") and why in w.g.logged("stopped after")[-1], (why, w.g.logged("stopped after")[-1:], w.g.p.log[-3:])
        w.frames(20)
        assert not w.taken() and w.posed == 0, f"{why}: his model isn't the game's again"

    # the buttons: each alone is the game's; the pair isn't, nor what is left of it
    assert w.frame(L)[0] == L and w.frame(X)[0] == X and not w.said("' starts at")
    begin()
    w.frames(5, R3)
    w.frames(200)
    assert not w.said("stopped"), "looking round ended it"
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
               "carrying something": (w.LIFTER + 0x2B0, struct.pack("<I", 3), bytes(4)), "is carrying": (w.LIFTER + 0x2B0, struct.pack("<I", 2), bytes(4)),
               "isn't on the ground": (w.RESULT + 0x10, struct.pack("<I", 1), bytes(4))}
    for why, (at, on, off) in reasons.items():
        begin()
        g.p.write(at, on)
        w.frame()
        ended(why)
        k, said = w.said("' starts at"), w.said("on the screen")
        saw = [w.frame(COMBO)[0] for _ in range(20)]
        assert saw == [COMBO] * 20, (f"{why}: the wheel's button is kept from the game", saw)
        assert not wheel(w) and why in g.logged("ot now:")[-1], f"{why}: the wheel opens all the same"
        assert w.said("on the screen") == said + ("talk" not in why), f"{why}: words on the screen"
        g.p.write(at, off)
        assert w.frames(5, COMBO)[0] == COMBO and not wheel(w), f"{why}: over, and the wheel opens by itself"
        w.frames(30)
        assert w.said("' starts at") == k
        # it begins in the very frame of the press: a frame later the game has the button
        g.p.write(at, on)
        w.frame(COMBO)
        assert w.frames(3, COMBO)[0] == COMBO and not wheel(w), why
        g.p.write(at, off)
        w.frames(5)
    # the Mods menu
    begin()
    w.frames(3, PLUS | MINUS)
    w.frames(20)
    assert not w.taken() and w.posed == 0
    w.frames(3, PLUS | MINUS)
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
    # other bones in the same unit (a change of clothes): he dances on with them, and his model is the game's afterwards
    for dancing in (True, False):
        begin()
        n, unit = w.said("stopped after"), w.unit
        child, ours = not g.logged("on Link's bones")[-1].count("child"), g.p.u64(unit)
        assert ours != tm.MAIN_BASE + wg.UNIT_TABLE
        if not dancing:
            w.frame(A)                                                      # just as it ends
        w.model(child, unit)
        w.q((unit, ours))
        w.frames(30)
        assert w.said("other bones now") == 1 and w.said("stopped after") == n + (not dancing)
        if dancing:
            assert w.posed > .02 and ("child" if child else "adult") in g.logged("on Link's bones")[-1]
            w.frame(A)
            w.frames(20)
        assert not w.taken() and w.posed == 0, "his model with other bones isn't given back"
    w.model(True)
    w.frames(3)
    # the mod switched off by Core: calc() alone goes back to the game's pose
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
    w.pick()
    w.frames(20)
    assert "another mod" in g.logged("Not now:")[-1] and g.p.u64(w.unit) == w.OUT + 0x1010
    w.clean()
    print(f"Emotes: ok (its buttons, {len(reasons) + 9} ways to end it, another area, a model that isn't free)")

    # one that ends by itself, one with a beginning
    once = dict(make_test_clip.make(), loop=False)
    w = world_of(fakes, files, rays, bake.pack(once))
    begin(w)
    w.frames(90)
    ended("it is over", w)
    intro = dict(make_test_clip.make(), loop_start_frame=30)
    w = world_of(fakes, files, rays, bake.pack(intro))
    begin(w)
    w.frames(400)
    assert not w.said("stopped"), "a loop with a beginning ended"
    print("Emotes: ok (a dance that ends, one with a beginning)")


def main():
    args = sys.argv
    clip = json.loads(Path(args[args.index("--clip") + 1]).read_text()) if "--clip" in args else make_test_clip.make()
    every = ("child", "adult", "rest", "wheel", "pair", "files", "music", "song", "off")
    parts = [p for p in every if p in args] or every
    for tm.CONSOLE in [c for c, flag in ((False, "--plain"), (True, "--console")) if flag in args] or [False, True]:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            fakes, rays = build_fakes(tmp), wg.build_fake_rays(tmp)
            files = tm.kaemod.build([tm.kaemod.Mod(tm.REPO / "mods" / "emotes")], False, tmp / "emotes")
            for age in ("child", "adult"):
                if age in parts:
                    check_pose(fakes, files, rays, clip, age)
            for part, check in (("rest", check_rest), ("wheel", check_wheel), ("pair", check_pair), ("files", check_files), ("music", check_music), ("song", check_song)):
                if part in parts:
                    check(fakes, files, rays, bake.pack(clip))
            if "off" in parts:
                check_off(tmp, files)
    print("all Emotes tests passed")


if __name__ == "__main__":
    main()
