#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Movement Styles' game side in the module tests' fake game: the real module next to the real Core.

    python3 tests/test_movement_styles_game.py [1.1.1 | 1.0.0] [--plain | --console] [manners] [button] [handover] [action] [speed] [both] [--log]

Needs what tests/test_kaegae_modules.py needs (clang, lld, llvm, Unicorn) and no game files. The fake game is the one of
tests/test_web_shooters_game.py. manners: Link is taken and given back, and what the game sees. button: the game's jump button. handover: a press while the game has him. speed: the module's own speeds at several
frame rates, against the PC build of the same core. both: with Web Shooters installed too.
"""
import math
import re
import struct
import sys
import tempfile
from pathlib import Path

from unicorn import UC_HOOK_BLOCK

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_kaegae_modules as tm  # noqa: E402
import test_movement_styles as core  # noqa: E402
import test_web_shooters_game as ws  # noqa: E402

A, B, L, R, ZL, ZR = (1 << i for i in (0, 1, 6, 7, 8, 9))
LEFT, UP, RIGHT, DOWN = (1 << i for i in (12, 13, 14, 15))
MENU = 1 << 10 | 1 << 11
FULL = 32767
SPACE, F3, W_KEY = 0x2C, 0x3C, 0x1A
X, Y, L3 = 4, 8, 16
MOD = "[kabosune.movement-styles]\n"


class World(ws.World):
    """Web Shooters' fake game with this mod in it, and a game that lets Link fall when nobody holds him."""
    def __init__(self, fakes, files, rays, settings="", child=False, gravity=False):
        super().__init__(fakes, files, rays, "", child)
        self.gravity, self.vy = gravity, 0.0
        self.jumps_with, self.saw, self.game_jumps, self.own_way = X, 0, 0, True
        if settings:                                              # before the first frame, as Core reads the file then or at start
            raise AssertionError("use start()")

    def frame(self, *a, **kw):
        self.g.p.write(self.velocity, struct.pack("<3f", *getattr(self, "speed", (0, self.vy, 0))) if self.gravity and hasattr(self, "set_speed") and not self.held() else bytes(12))
        seen = super().frame(*a, **kw)
        # the game's own jump: whenever it sees its button pressed, whoever moves him, as Adventure Log counted 47 of them that nobody saw
        if seen[0] & ~self.saw & self.jumps_with:
            self.game_jumps += 1
            if self.gravity and not self.held() and self.pos[1] <= 0:
                self.vy, self.pos[1] = 5.0, 0.001
        self.saw = seen[0]
        if self.held():
            self.vy = 0.0
        elif self.gravity:
            self.vy = self.vy - 20 * self.dt if self.pos[1] > 0 else 0.0
            self.pos[1] = max(0.0, self.pos[1] + self.vy * self.dt)
            if self.own_way:
                self.g.p.write(self.PARTP + 0xE50, struct.pack("<I", 0x40200 if self.pos[1] > 0 and self.game_jumps else 0x40100))
        return seen

    def keys(self, *keys):
        words = [0] * 4
        for k in keys:
            words[k >> 6] |= 1 << (k & 63)
        self.g.p.write(self.g.sdk.exports["sdk_keys"], struct.pack("<4Q", *words))

    def on(self):
        self.frames(3)
        n = self.said("movement: on")
        self.frame(L | DOWN)
        assert self.said("movement: on") == n + 1, self.g.p.log[-5:]
        self.frames(2)


def option(w, swapped):
    """The save data's option as the game's two functions give it: find(mgr, key, OptionData) and get(mgr, out, key, IsChangeJumpButton)."""
    main, f = tm.MAIN_BASE, tm.PACK["function"]
    mgr = 0x40038000
    w.q((main + tm.PACK["global"]["GameDataMgrPtr"]["offset"], mgr))
    w.g.p.write(mgr + 0x10, bytes([swapped]) + bytes(3) + struct.pack("<2I", core_hash("OptionData"), core_hash("IsChangeJumpButton")))
    # find: ldr w8, [x0, #0x14] ; cmp w8, w2 ; cset w0, eq ; ret.  get: ldrb w9, [x0, #0x10] ; strb w9, [x1] ; ldr w8, [x0, #0x18] ; cmp w8, w3 ; cset w0, eq ; ret
    w.g.p.write(main + f["GameDataFindStruct"]["offset"], struct.pack("<4I", 0xB9401408, 0x6B02011F, 0x1A9F17E0, 0xD65F03C0))
    w.g.p.write(main + f["GameDataGetBool"]["offset"], struct.pack("<6I", 0x39404009, 0x39000029, 0xB9401808, 0x6B03011F, 0x1A9F17E0, 0xD65F03C0))


def core_hash(name):
    """MurmurHash3, seed 0: how the save data names its fields."""
    rol, h, b = lambda x, k: (x << k | x >> 32 - k) & 0xFFFFFFFF, 0, name.encode()
    whole = len(b) & ~3
    for at in range(0, whole, 4):
        k = rol(int.from_bytes(b[at:at + 4], "little") * 0xCC9E2D51 & 0xFFFFFFFF, 15) * 0x1B873593 & 0xFFFFFFFF
        h = (rol(h ^ k, 13) * 5 + 0xE6546B64) & 0xFFFFFFFF
    if b[whole:]:
        h ^= rol(int.from_bytes(b[whole:], "little") * 0xCC9E2D51 & 0xFFFFFFFF, 15) * 0x1B873593 & 0xFFFFFFFF
    h ^= len(b)
    h = (h ^ h >> 16) * 0x85EBCA6B & 0xFFFFFFFF
    h = (h ^ h >> 13) * 0xC2B2AE35 & 0xFFFFFFFF
    return h ^ h >> 16


def world(fakes, files, rays, settings="", **kw):
    """The settings have to be in the file before the game starts, so they go through the parent's hook for them."""
    if not settings:
        return World(fakes, files, rays, **kw)
    text, init = MOD + settings, tm.Game.game

    def boot(self, name, *args):
        if name == "game_boot":
            self.p.write(self.sdk.exports["sdk_file"], text.encode())
            self.p.write(self.sdk.exports["sdk_file_len"], struct.pack("<i", len(text)))
        return init(self, name, *args)
    tm.Game.game = boot
    try:
        return World(fakes, files, rays, **kw)
    finally:
        tm.Game.game = init


def check_manners(fakes, files, rays):
    w = world(fakes, files, rays, child=True)
    g = w.g
    g.expect("movement: the system's clock runs at 31250000 Hz", "movement: rays ready, events ready, riding ready", "mod kabosune.movement-styles 0.2.1 started")
    # off: nothing of Link's, nothing of the buttons', no rays, and hardly any work
    mod = [x for x in g.p.modules if x.name.startswith("subsdk") and x.name != "subsdk1"][-1]
    done = [0]
    g.p.uc.hook_add(UC_HOOK_BLOCK, lambda uc, at, size, _: done.__setitem__(0, done[0] + size // 4), None, mod.base, mod.base + mod.size - 1)
    w.frames(3)
    done[0] = 0
    for buttons in (X, X | A, R, L, ZL, L | RIGHT, L | UP, B, ZR):
        seen = w.frame(buttons, lx=9000, ly=-20000)
        assert seen[:3] == (buttons, 9000, -20000) and not w.held() and w.pos == [0, 0, 0], ("off, the mod must leave everything alone", buttons, seen)
    off = done[0] / 8
    assert off < 1200 and g.p.u32(w.sym["ray_calls"]) == 0 and not g.rects(), f"{off:.0f} instructions a frame while off"
    assert not any(w.f(w.CCT + 0x300, 9)), "turned while off"
    # on and off by buttons, by key and from the page
    assert w.frames(4, L | DOWN)[0] == 0 and w.said("movement: on, Bhop (Half-Life)") == 1, "the combination was seen by the game or counted twice"
    w.frames(2)
    g.expect("movement: Link found (child), status ready, fall distance ready, turning ready", "movement: the game jumps with X (its option can't be read)")
    w.keys(F3)
    w.frames(3)
    w.keys()
    assert w.said("movement: off") == 1 and w.frame(X)[0] == X
    w.on()
    # standing he is the game's, and so is every button that isn't the style's
    assert not w.held() and w.frame(A | B)[0] == A | B and w.frame(R | ZR)[0] == R | ZR
    w.frames(20)
    assert w.frame(X)[0] == 0 and w.held(), "the jump doesn't take him"
    seen = w.frames(5, X | Y | R | ZR, ly=FULL)
    assert seen[0] == Y | R | ZR and seen[2] == FULL and w.held() and w.pos[1] > 0.3, ("in a jump the game still gets the stick and its own buttons", seen, w.pos)
    assert w.frame(B)[0] == 0, "crouch isn't his while he flies"
    assert w.frame(L)[0] == L, "bunny hopping has no third button, so L is the game's"
    w.frames(60)
    assert not w.held() and w.said("Link is the game's: standing") == 1 and abs(w.pos[1]) < 0.02, (w.pos, g.p.log[-3:])

    # the ground: talking and doors (A) and targeting (ZL) are the game's
    w.frames(20, ly=FULL)
    assert w.held() and w.pos[2] < -2, w.pos
    assert w.frame(A, ly=FULL)[0] == A and w.said("the game's: the action button") == 1 and math.hypot(*w.set_speed) > 5, "his speed isn't handed on"
    where = w.pos
    w.frame(ly=FULL)
    assert not w.held() and w.pos == where
    w.frames(30, ly=FULL)
    assert w.held()
    w.frames(2, ZL, ly=FULL)
    assert not w.held() and w.said("the game's: targeting") == 1
    assert w.frame(ZL | R | B)[0] == ZL | R | B, "the shield is gone while he targets"
    w.frames(5, ly=FULL)
    w.frames(5)

    # every reason to give him back in the middle of a hop, and he can be taken again afterwards
    status = lambda bits: (w.PARTP + 0xE4C, struct.pack("<I", bits), bytes(4))      # noqa: E731
    reasons = {"swimming": status(0x20000), "climbing": status(0x200), "on a ledge": status(0x400), "carrying": status(4),
               "hurt or grabbed": status(8), "gliding or diving": status(0x40000000), "an event or a talk": (w.MGR + 0x68, struct.pack("<Q", 1), bytes(8)),
               "riding": (w.RIDE + 0x58A, b"\x08\0", b"\0\0"), "dead": (w.LIFE + 8, bytes(4), struct.pack("<i", 12)),
               "the game holds him": (w.BODY + 0x70, struct.pack("<I", 1 << 11), bytes(4))}
    for why, (at, on, off_) in reasons.items():
        w.pos = [0.0, 0.0, 0.0]
        w.frames(20)
        w.frames(6, X, ly=FULL)
        assert w.held(), why
        g.p.write(at, on)
        where = w.pos
        w.frame(X, ly=FULL)
        assert not w.held() and w.pos == where, f"{why}: still held"
        assert w.said(f"not now: {why}") == 1, f"{why}: not in the log"
        assert w.frames(3, X | A | R, ly=FULL)[0] == A | R, f"{why}: the game doesn't get its buttons, or takes the held jump for a new press"
        w.frame(ly=FULL)
        assert w.frames(3, X | A | R, ly=FULL)[0] == X | A | R, f"{why}: the jump button stays hidden"
        g.p.write(at, off_)
        w.frames(3)
    assert w.said("movement: on") == 2, "it switched itself off"
    # the Mods menu, with a button held while it closes
    w.pos = [0.0, 0.0, 0.0]
    w.frames(20)
    w.frames(6, X, ly=FULL)
    w.frames(3, MENU)
    assert not w.held() and w.said("not now: the Mods menu is open") == 1
    w.frames(3)
    w.frames(3, MENU)
    w.frames(3)
    # a pause: the hop goes on where it was
    w.pos = [0.0, 0.0, 0.0]
    w.frames(20)
    w.frames(6, X, ly=FULL)
    n, where = w.said("the game's:"), w.pos
    w.frames(40, X, ly=FULL, gone=True)
    w.pos = where
    w.frames(2, X, ly=FULL)
    assert w.held() and w.said("the game's:") == n and math.dist(w.pos, where) < 1, "a pause ended or moved the hop"
    # another area in the middle of a hop
    w.frames(20, gone=True)
    w.link_at(w.LINK + 0x800)
    w.pos = [3.0, 0.0, 1.0]
    w.frame(X)
    assert not w.held() and w.pos == [3.0, 0.0, 1.0] and w.said("not now: Link was made again") == 1, w.pos
    w.frames(3)
    w.frames(4, X, ly=FULL)
    assert w.held(), "it doesn't work in the next area"
    # put elsewhere by the game (a door, a void-out): he stays there
    w.pos = [50.0, 0.0, 50.0]
    w.frame(X, ly=FULL)
    assert not w.held() and w.pos == [50.0, 0.0, 50.0] and "the game moved him" in g.p.log[-1], (w.pos, w.set_speed, g.p.log[-6:])
    # switched off in the air: his own again, with the speed he had
    w.frames(30)
    w.frames(12, ly=FULL)
    w.frames(8, X, ly=FULL)
    assert w.held()
    w.frame(L | DOWN, ly=FULL)
    speed = w.set_speed
    assert w.held() and math.hypot(speed[0], speed[2]) > 3, ("his speed isn't handed on", speed)
    where = w.pos
    w.frames(3, X)
    assert not w.held() and w.pos == where and not g.rects()
    # falls: none counted while hopping
    w.pos = [0.0, 0.0, 0.0]
    w.on()
    for at in (0x18D4, 0x18E0):
        g.p.write(w.PARTP + at, struct.pack("<f", 500))
    w.frames(40, X, ly=FULL)
    assert abs(w.f(w.PARTP + 0x18D4)[0]) < 3, "the fall distance wasn't cleared"
    m = w.f(w.CCT + 0x300, 9)
    assert abs(m[8] + 1) < 1e-3 and m[4] == 1, ("he doesn't face where he flies", m)
    # the readout, and the mouse wheel and keyboard: a jump by Space
    assert [r for r in g.rects() if r[4] == 0x101418], "no readout"
    w.frames(60)
    w.keys(SPACE)
    w.frames(2)
    w.keys()
    assert w.held() and w.pos[1] > 0.1
    assert g.sdk_int("sdk_keyboard_early_reads") == 0 and g.p.u32(w.sym["ray_bad"]) == 0, "a query the game couldn't use"
    assert g.p.u32(w.sym["ray_ignore"]) == 0x1234, "Link isn't left out of his own rays"
    # deep water is the game's until he is out of it; a shallow pool isn't
    w.frames(60)
    water = w.CCT + 0x800                                       # what his controller knows about it: the surface's height, known, in it
    def surface(y):                                             # noqa: E306
        g.p.write(water + 0xEC, struct.pack("<f", y))
        g.p.write(water + 0x190, b"\1")
        g.p.write(water + 0x1D0, b"\1\0")
    g.p.write(w.CCT + 0x38, struct.pack("<Q", water))
    w.pos = [0.0, 0.0, 0.0]
    surface(0.5)
    w.frames(20, ly=FULL)
    assert w.held() and w.said("not now: deep water") == 0, "a pool he can stand in isn't his"
    surface(1.0)
    w.frames(5, ly=FULL)
    assert w.said("not now: deep water") == 1 and not w.held(), (w.pos, g.p.log[-4:])
    surface(0.6)
    w.frames(5, ly=FULL)
    assert not w.held(), "in and out of the water at one depth"
    g.p.write(water + 0x1D0, b"\0")
    w.frames(5, ly=FULL)
    assert w.held(), "out of the water, but not taken again"
    # a ladder: given back in front of it, taken again when he turns away
    w.box(0, (-200, -1, -200), (200, 0, 200))
    w.box(1, (-1, 0, -4.2), (1, 6, -4))
    g.p.write(w.sym["ray_tags"] + 8, struct.pack("<Q", 2))
    w.pos = [0.0, 0.0, 0.0]
    w.frames(40, ly=FULL)
    assert w.said("not now: a ladder") == 1 and not w.held() and -4 < w.pos[2] < -2, (w.pos, g.p.log[-4:])
    w.frames(5, ly=-FULL)
    assert w.held(), "he can't leave the ladder"
    # on it: the game's own way of moving him, whatever the stick does
    w.pos = [0.0, 0.0, 0.0]
    w.frames(40, ly=FULL)
    g.p.write(w.PARTP + 0xE50, struct.pack("<I", 0x40200))
    w.frames(20, ly=-FULL)
    w.frames(5, X)
    assert not w.held() and w.said("not now: a jump or climb of the game's") == 1, "pulled off the ladder"
    g.p.write(w.PARTP + 0xE50, struct.pack("<I", 0x40100))
    w.frames(5)
    w.frames(5, ly=-FULL)
    assert w.held(), "down from the ladder, but not taken again"
    g.p.write(w.PARTP + 0xE50, struct.pack("<I", 0x40200))
    w.frames(5, ly=-FULL)
    assert w.held(), "what the status says about a held Link counts"
    g.p.write(w.PARTP + 0xE50, bytes(4))
    g.p.write(w.sym["ray_tags"] + 8, bytes(8))
    w.box(1, (0, 0, 0), (0, 0, 0), on=0)
    # off the map: after three seconds the game's fall takes over
    w.frames(60)
    w.box(0, (-1, -1, -1), (1, 0, 1), on=0)
    w.pos = [0.0, 50.0, 0.0]
    w.frames(130, ly=FULL)
    assert w.said("not now: off the map") == 1 and not w.held(), (w.pos, g.p.log[-6:])
    w.box(0, (-200, -1, -200), (200, 0, 200))
    w.pos = [0.0, 0.0, 0.0]
    w.frames(30, ly=FULL)
    assert w.held(), "he stays lost"
    assert not g.p.unresolved, g.p.unresolved

    # Apex: the grapple and its rope, the next style by buttons, moved by velocity, fall damage off
    w = world(fakes, files, rays, "Style = 3\nSpeed readout = 2\n", gravity=True)
    g = w.g
    w.box(1, (-50, 0, -21), (50, 60, -20))
    w.on()
    w.frames(3, ly=FULL)
    assert w.frame(L, ly=FULL)[0] == 0, "the game sees the grapple button"
    w.frames(14, L, ly=FULL)
    assert w.said("the grapple holds") == 1, g.p.log[-4:]
    ropes = [r for r in g.rects() if r[4] in (0xD8DCE4, 0x9AA2B0)]
    assert len(ropes) > 20, "no rope on the screen"
    w.frames(120)
    w.frame(L | UP)
    assert w.said("movement: style Deadlock") == 1 and w.said("the grapple holds") == 1, "the combination shot the grapple"
    w = world(fakes, files, rays, "Link is moved = 1\nFall damage = 0\nJump (hold to hop on) = 0x200\nJump is on = 1\nTurn Link in the air = 0\n")
    w.on()
    assert w.frame(Y | ZR)[0] == Y and w.held() and w.set_speed[1] > 1, ("moved by velocity", w.set_speed)
    assert not any(w.f(w.CCT + 0x300, 9))
    if "--log" in sys.argv:
        print("  " + "\n  ".join(w.g.p.log))
    print(f"Movement Styles: ok (off: {off:.0f} instructions a frame and nothing touched; on / off by buttons and F3; {len(reasons) + 3} reasons to give him back, "
          "a pause, a warp, the grapple, its settings)")


def run_speed(fakes, files, rays, style, fps, seconds=5.0):
    """Jump held, the stick straight ahead for a second and then from side to side. Returns the speed after each second."""
    w = world(fakes, files, rays, f"Style = {style}\nDetailed log = {int('--log' in sys.argv)}\nTop speed (m/s) = 60\n")
    w.box(0, (-900, -1, -900), (900, 0, 900))
    w.dt = 1 / fps
    w.on()
    w.frames(max(1, fps // 4), ly=FULL)
    speeds, start = [], w.g.p.ticks
    for i in range(round(seconds * fps)):
        t, last = i / fps, w.pos
        side = 0 if t < 1 else (1 if int(t / 0.5) % 2 else -1)
        w.dt = (i + 1) / fps - (w.g.p.ticks - start) / 31250000         # every look at the clock takes time too: no drift
        w.frame(X, lx=round(side * FULL * 0.866), ly=round(FULL * (0.5 if side else 1)))
        w.eye = (w.pos[0], w.pos[1] + 2, w.pos[2] + 5)
        if (i + 1) % fps == 0:
            speeds.append(math.hypot(w.pos[0] - last[0], w.pos[2] - last[2]) * fps)
    assert w.held() and not w.g.p.unresolved
    if "--log" in sys.argv:
        print("  " + "\n  ".join(w.g.p.log))
    return speeds


def check_speed(fakes, files, rays, tmp):
    """The real module at different frame rates, next to the PC build of the same core (which test_movement_styles.py compares with the original)."""
    pc = tmp / "move.exe"
    core.build(pc)
    for style, name in ((0, "Quake"), (2, "Half-Life"), (3, "Apex")):
        for fps in (20, 30, 60):
            got = run_speed(fakes, files, rays, style, fps)
            want = [float(x) for x in core.run(pc, "trace", style, fps, 5).stdout.split()]
            print(f"  {name:10}{fps} fps: " + " ".join(f"{s:5.2f}" for s in got) + "   PC: " + " ".join(f"{s:5.2f}" for s in want) + " m/s, second by second")
            assert len(want) == 5 and all(abs(a - b) < 0.03 * b for a, b in zip(got, want)), "the module moves him differently"
    # the line every ten seconds
    w = world(fakes, files, rays)
    w.dt = 0.1
    w.box(0, (-900, -1, -900), (900, 0, 900))
    w.on()
    w.frames(10, ly=FULL)                                                    # from standing, a held jump gains next to nothing in Half-Life
    w.frames(210, X, ly=FULL)
    line = w.g.logged("movement: 10 s")[-1]
    m = re.search(r"moved Link in (\d+) of (?:99|100) frames: 10[01]\.\d ms a frame.*top speed (\d+\.\d) m/s", line)
    assert m and int(m[1]) >= 99 and abs(float(m[2]) - 8.5) < 0.2, line
    print("Movement Styles: ok (the module's speeds at 20, 30 and 60 frames a second, its line in the log)")


def flight(w, plan, seconds=1.5):
    """Runs a plan (frame -> buttons, stick), returns how often he left the ground and the most he was above it."""
    count, most, was = 0, 0, w.pos[1] > 0.02
    for i in range(round(seconds / w.dt)):
        buttons, ly = plan(i)
        w.frame(buttons, ly=ly)
        up = w.pos[1] > 0.02
        count, most, was = count + (up and not was), max(most, w.pos[1]), up
    return count, most


OLD = "Style = 3\nJump (hold to hop on) = 0x200\nCrouch / slide = 0x80\nHold jump to hop on = 0\n"      # as 0.1.3 and 0.2.0 wrote it


def tap(button, at=0, n=4, ly=0):
    return lambda i: (button if at <= i < at + n else 0, ly)


def with_option(fakes, files, rays, settings="", swapped=0):
    w = world(fakes, files, rays, settings, gravity=True, child=True)
    w.box(0, (-900, -1, -900), (900, 0, 900))
    option(w, swapped)
    w.jumps_with = B if swapped else X
    return w


def check_jump_button(fakes, files, rays):
    """The mod jumps with the game's own button, whatever an older version saved, unless the player picked one."""
    new, old = lambda *a: with_option(fakes, files, rays, *a), OLD              # noqa: E731
    for name, settings, swapped, jump, crouch in (("nothing saved", "", 0, X, B), ("the old defaults", old, 0, X, B), ("the old defaults, swapped", old, 1, B, X),
                                                  ("picked Y", old.replace("0x200", "0x8"), 0, Y, B), ("picked Y, swapped", old.replace("0x200", "0x8"), 1, Y, X),
                                                  ("picked the crouch button", old.replace("0x200", "0x2"), 0, B, X), ("picked L3 to crouch", old.replace("0x80", "0x10"), 0, X, 0x10),
                                                  ("ZR picked again in 0.2.1", old + "Jump is on = 1\n", 0, ZR, B), ("R picked again in 0.2.1", old + "Crouch is on = 1\n", 0, X, R)):
        w = new(settings, swapped)
        w.frames(5)
        assert w.said(f"the game jumps with {'B (Swap Jump Controls)' if swapped else 'X'}") == 1, (name, w.g.p.log[-4:])
        n, high = flight(w, tap(w.jumps_with), 1)                      # off: the game's own jump
        assert n == 1 and w.game_jumps == 1 and not w.said("takes Link"), f"{name}: off, the game's jump isn't its own"
        w.on()
        for i in range(2):                                             # from standing, twice
            n, high = flight(w, tap(jump))
            assert n == 1 and 0.9 < high < 1.4, f"{name}: {n} jumps from standing, {high:.2f} m high"
        assert w.game_jumps == (jump != w.jumps_with) * 0 + 1, f"{name}: the game jumped as well"
        w.frames(20, ly=FULL)
        for button in (X, B, Y, R, ZR, L3):
            seen = w.frame(button, ly=FULL)[0]
            assert (seen == 0) == (button in (jump, crouch)), f"{name}: while he runs, button {button:#x} reaches the game as {seen:#x}"
            w.frames(40, ly=FULL)
        w.frames(60)
        assert w.frame(crouch)[0] == crouch, f"{name}: standing, the crouch button isn't the game's"
    # the option changed while playing
    w = new()
    w.on()
    option(w, 1)
    w.jumps_with = B
    w.frames(70)
    assert w.said("the game jumps with B (Swap Jump Controls)") == 1 and flight(w, tap(B))[0] == 1 and not w.game_jumps
    print("Movement Styles: ok (jumps with the game's own button, X or B; old settings files; the crouch button is the game's while he stands)")


def check_handover(fakes, files, rays):
    """One press is one jump whoever has Link at that moment."""
    new, old = lambda *a: with_option(fakes, files, rays, *a), OLD              # noqa: E731
    # the hand-over: he is the game's until frame 8, and the press comes before, at and after that. The game's jump moves him its own way, or not.
    for own_way in (True, False):
        for ly in (0, FULL):
            for what in ("targeting", "a talk"):
                for at in (0, 3, 5, 6, 7, 8, 9, 11):
                    w = new(old) if at == 0 else w
                    w.own_way = own_way
                    if at == 0:
                        w.on()
                    w.g.p.write(w.PARTP + 0xE50, struct.pack("<I", 0x40100))
                    w.frames(25)
                    before = w.game_jumps
                    def plan(i):                                         # noqa: E306
                        if what == "a talk":
                            w.g.p.write(w.MGR + 0x68, struct.pack("<Q", i < 8))
                            w.jumps_with = 0 if i < 8 else X             # nobody jumps in a talk, so the press is ours to keep
                        return (ZL if what == "targeting" and i < 8 else 0) | (X if at <= i < at + 3 else 0), ly
                    n, high = flight(w, plan)
                    if what == "a talk" and at == 0:                     # more than a quarter of a second before its end: that press was the talk's
                        assert n == 0, "a press from the beginning of a talk"
                        continue
                    assert n == 1, f"X {at - 8:+d} frames from the end of {what}, stick {ly}: {n} jumps, the game's {w.game_jumps - before}, {w.g.p.log[-6:]}"
                    assert high < 1.4, f"X {at - 8:+d} frames from the end of {what}: {high:.2f} m, two jumps in one"
    # the game has just begun its jump and is done with him in mid air: he goes on as fast as he was, up and ahead
    w = new(old)
    w.own_way = False
    w.on()
    w.speed = (0, 0, -4.0)
    w.frame(ZL | X, ly=FULL)
    w.speed = (0, 4.3, -4.0)
    w.frame(ly=FULL)
    assert w.said("goes on with the game's jump, up 4.") == 1 and w.said("jump, 1") == 0, w.g.p.log[-4:]
    assert w.held() and w.pos[2] < -0.1 and flight(w, tap(0, ly=FULL), 0.3)[1] > 0.3, w.pos
    print("Movement Styles: ok (one press is one jump at every hand-over, the game's or ours)")


def check_action(fakes, files, rays):
    """A: talking, doors and rolls are the game's, holding it to dash isn't."""
    new, old = lambda *a: with_option(fakes, files, rays, *a), OLD              # noqa: E731
    # the action button: a tap gives him to the game, held to dash he is only its until he runs
    w = new(old)
    w.on()
    w.frames(20, ly=FULL)
    w.speed = (0, 0, -6.0)
    w.frames(2, A, ly=FULL)                                        # the first of them hands his speed on
    assert not w.held() and w.said("the game's: the action button") == 1, w.g.p.log[-4:]
    lost = sum(not (w.frame(A, ly=FULL), w.held())[1] for _ in range(90))
    assert lost * w.dt < 0.4 and w.said("the game's: the action button") == 1, f"holding A he is the game's for {lost * w.dt:.1f} s of 3"
    assert flight(w, lambda i: (A | (X if i < 3 else 0), FULL))[0] == 1, "no jump while A is held"
    w.frames(20, ly=FULL)
    w.speed = (0, 0, -1.0)                                         # slowly: he pulls or pushes something
    w.frames(40, A, ly=FULL)
    assert not w.held(), "what he does slowly with A isn't the game's"
    print("Movement Styles: ok (the action button, tapped and held)")


def check_shots(fakes, tmp, rays, files):
    """Web Shooters worn and no web: ZR shoots, X jumps, and a shot at nothing doesn't stop him."""
    w = world(fakes, files, rays, "Style = 3\nHold jump to hop on = 0\n", gravity=True, child=True)
    g = w.g
    w.box(0, (-900, -1, -900), (900, 0, 900))
    w.on()
    w.frames(180, X, ly=FULL)
    assert w.said("hop, 3 in a row") == 1, ("Apex, jump held: he doesn't hop on", g.p.log[-4:])
    w.frames(60)
    w.frame(L | RIGHT)
    w.frames(35, ly=FULL)
    w.frames(12, ZR, ly=FULL)
    slowest = 99
    for _ in range(20):
        last = w.pos
        w.frame(ly=FULL)
        slowest = min(slowest, math.dist(w.pos, last) / w.dt)
    assert w.held() and slowest > 7 and not w.said("web shooters: a web holds"), ("a shot at nothing stopped him", slowest, g.p.log[-5:])
    for buttons in (0, ZR):                                        # running, also with the shoot button down; then from standing
        w.frames(12, buttons, ly=FULL)
        assert w.frame(buttons | X, ly=FULL)[0] == 0 and flight(w, lambda i: (buttons | (X if i < 3 else 0), FULL))[1] > 0.8, g.p.log[-5:]
    w.frames(60)
    assert flight(w, lambda i: (ZR | X if i < 3 else 0, FULL))[0] == 1, ("shot and jump in one moment", g.p.log[-5:])
    before = w.game_jumps
    w.frames(60)
    assert flight(w, lambda i: (X if i < 3 else 0, 0))[0] == 1 and w.game_jumps == before, g.p.log[-5:]
    assert not w.said("jumps now"), "nothing clashes, so nothing switches"

    # the player has set jump to ZR: the first shot makes X the jump button, and it goes back when they are taken off
    w = world(fakes, files, rays, "Style = 3\nJump (hold to hop on) = 0x200\nJump is on = 1\n", gravity=True, child=True)
    g = w.g
    w.box(0, (-900, -1, -900), (900, 0, 900))
    jump = lambda b, **kw: flight(w, lambda i: (b if i < 3 else 0, kw.get("ly", 0)))      # noqa: E731
    w.on()
    assert jump(ZR)[0] == 1 and w.frame(X)[0] == X, g.p.log[-4:]
    w.frames(60)
    before = w.game_jumps
    w.frame(L | RIGHT)
    w.frames(35, ly=FULL)
    w.frames(12, ZR, ly=FULL)
    assert w.said("X jumps now: another mod has the jump button") == 1 and [r for r in g.rects() if r[4] == 0xFFE08A], ("no notice", g.p.log[-5:])
    w.frames(10, ly=FULL)
    assert w.held() and w.frame(X, ly=FULL)[0] == 0 and jump(X, ly=FULL)[1] > 0.8, g.p.log[-5:]
    w.frames(60)
    assert jump(X)[0] == 1 and w.game_jumps == before, g.p.log[-5:]
    w.frame(L | RIGHT)
    w.frames(20)
    assert jump(ZR)[0] == 1 and w.said("ZR jumps now again") == 1 and w.frame(X)[0] == X, g.p.log[-5:]


def check_both(fakes, tmp, rays):
    """Web Shooters installed too: whoever has Link, the other one leaves him alone."""
    files = tm.kaemod.build([tm.kaemod.Mod(tm.REPO / "mods" / n) for n in ("movement-styles", "web-shooters")], False, tmp / "both")
    check_shots(fakes, tmp, rays, files)
    w = world(fakes, files, rays, gravity=True)
    g = w.g
    w.box(0, (-900, -1, -900), (900, 0, 900))
    w.box(1, (-900, 0, -31), (900, 90, -30))
    ours, theirs = "movement: takes Link", "web shooters: a web holds"
    # both worn; without a web the hops are ours, by the key, because the shoot button is the web's
    w.on()
    w.frame(L | RIGHT)
    assert w.said("web shooters: put on") == 1 and w.said("movement: off") == 0
    w.frames(5)
    w.keys(SPACE)
    w.frames(12, ly=FULL // 2)
    assert w.held() and w.said(ours) == 1 and w.pos[1] > 0.1, g.p.log[-4:]
    # a web in the middle of the hop: ours lets go in that same frame, and stays away until he has landed
    w.keys()
    w.frame(ZR, ly=FULL // 2)
    assert w.said("movement: not now: another mod has the controls") == 1, g.p.log[-4:]
    for i in range(60):
        w.frame(ZR, ly=FULL // 2 if i % 20 < 10 else 0)
    assert w.said(theirs) == 1 and w.held() and w.said(ours) == 1, ("both had him", g.p.log[-6:])
    w.keys(SPACE)
    w.frames(10, ZR)
    w.keys()
    w.frames(5, ZR | X)
    assert w.said(ours) == 1, "a jump key took him out of a web"
    for _ in range(900):
        w.frame()
        if not w.held():
            break
    assert not w.held() and w.said(ours) == 1, "taken in the fall after a web"
    w.frames(60)
    w.keys(SPACE)
    w.frames(4, ly=FULL // 2)
    w.keys()
    assert w.held() and w.said(ours) == 2, ("he isn't ours again after landing", g.p.log[-6:])
    # web shooters off: X still jumps, and ZR is the game's
    w.frames(60)
    w.frame(L | RIGHT)
    w.frames(60)
    seen = w.frame(ZR)[0]
    assert seen == ZR and not w.held(), (seen, w.held(), w.set_speed, g.p.log[-8:])
    w.frames(3, X)
    assert w.held() and w.said(ours) == 3 and w.said(theirs) == 1, g.p.log[-4:]
    assert not g.p.unresolved, g.p.unresolved
    assert not w.said("jumps now"), "a web that had Link took his jump button too"
    print("Movement Styles: ok (with Web Shooters: X jumps, ZR shoots; a web takes over in mid hop, never both, and back after landing)")


def check_movement_styles(fakes, tmp, parts=("manners", "button", "handover", "action", "speed", "both")):
    files = tm.kaemod.build([tm.kaemod.Mod(tm.REPO / "mods" / "movement-styles")], False, tmp / "movement-styles")
    if tm.PACK["version"] != "1.1.1":
        g = tm.Game(fakes, files)
        g.game("game_boot")
        g.set_controller(L | DOWN | ZR)
        g.frame()
        g.expect("movement: game version '1.0.0' isn't supported yet")
        assert g.states(0)[-1][0] == L | DOWN | ZR and not g.p.unresolved
        print("Movement Styles: ok (stays off on 1.0.0, the game keeps its buttons)")
        return
    ws.tm = tm
    rays = ws.build_fake_rays(tmp)
    if "manners" in parts:
        check_manners(fakes, files, rays)
    if "button" in parts:
        check_jump_button(fakes, files, rays)
    if "handover" in parts:
        check_handover(fakes, files, rays)
    if "action" in parts:
        check_action(fakes, files, rays)
    if "speed" in parts:
        check_speed(fakes, files, rays, tmp)
    if "both" in parts:
        check_both(fakes, tmp, rays)


def main():
    versions = [v for v in ("1.1.1", "1.0.0") if v in sys.argv] or ["1.1.1", "1.0.0"]
    parts = [p for p in ("manners", "button", "handover", "action", "speed", "both") if p in sys.argv] or ["manners", "button", "handover", "action", "speed", "both"]
    modes = [c for c, flag in ((False, "--plain"), (True, "--console")) if flag in sys.argv] or [False, True]
    for version in versions:
        for tm.CONSOLE in modes:
            tm.PACK = tm.PACKS[version]
            print(f"--- game version {version}{', strict console mode' if tm.CONSOLE else ''} ---")
            with tempfile.TemporaryDirectory() as tmp:
                check_movement_styles(tm.build_fakes(Path(tmp)), Path(tmp), parts)
    print("all Movement Styles game side tests passed")


if __name__ == "__main__":
    main()
