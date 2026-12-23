#!/usr/bin/env python3
"""Web Shooters' game side in the module tests' fake game: the real module next to the real Core.

    python3 tests/test_web_shooters_game.py [1.1.1 | 1.0.0] [--plain | --console] [--log]

Needs what tests/test_kaegae_modules.py needs (clang, lld, llvm, Unicorn) and no game files. The physics ray is a stand-in
at the real one's address (tests/web-shooters-game/fake_rays.c). It checks how the mod treats the game, not the
swinging itself: that Link is taken and given back, what the game sees of the buttons, and every reason to let go.
"""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_kaegae_modules as tm  # noqa: E402

BASE = 0x80020000
RAY_CAST, RAY_VTABLE, FILTER_VTABLE, RIDING = (x - BASE for x in (0x80e86730, 0x8499fba0, 0x84c51470, 0x84e9cfa8))
TURN = 0x806d8910 - BASE
FAKE = 0x46000000
A, L, ZR, LEFT, RIGHT = 1 << 0, 1 << 6, 1 << 9, 1 << 12, 1 << 14
F8 = 0x41


def build_fake_rays(tmp):
    obj, elf, script = tmp / "fake_rays.o", tmp / "fake_rays.elf", tmp / "fake_rays.ld"
    tm.run("clang", "--target=aarch64-none-elf", "-O1", "-fno-pic", "-ffreestanding", "-fno-builtin", "-Wall", "-Werror",
           "-std=c11", "-c", HERE / "web-shooters-game" / "fake_rays.c", "-o", obj)
    script.write_text(f"""SECTIONS {{
  . = {FAKE:#x}; .text : {{ *(.text .text.*) }} .rodata : {{ *(.rodata .rodata.*) }}
  .data : {{ *(.data .data.*) }} .bss : {{ *(.bss .bss.* COMMON) }}
  . = {tm.MAIN_BASE + RAY_CAST:#x}; .fake_ray : {{ *(.fake_ray) }}
  /DISCARD/ : {{ *(.comment) *(.note*) }}
}}""")
    tm.run("ld.lld", "-static", "-e", "0", "-T", script, "-o", elf, obj)
    out = subprocess.run(["llvm-nm", str(elf)], check=True, capture_output=True, text=True).stdout
    syms = {line.split()[2]: int(line.split()[0], 16) for line in out.splitlines() if len(line.split()) == 3}
    assert syms["ray_cast"] == tm.MAIN_BASE + RAY_CAST
    return elf.read_bytes(), syms


class World:
    """A fake game with Link, a camera and boxes for the rays, and the mod started in it."""
    LINK, COMP, C1, C2, C3, CCT, RES, BODY = (0x40000000 + i * 0x1000 for i in range(8))
    PLAYER = 0x40010000                                         # his player object
    PARTP, PARTC, LIFE, FILTER, RESULTS, RESULT, MGR = (0x40020000 + i * 0x2000 for i in range(7))
    CART, CART_BODY, CART_USER, CART_FILTER, WALL_BODY, RIDE = (0x40030000 + i * 0x1000 for i in range(6))
    VIEW, CAMERA, CMGR, CAMERAS, CAM0, CELL, OUT = (0x41000000 + i * 0x1000 for i in range(7))

    def __init__(self, fakes, files, rays, settings=""):
        pack = tm.PACK
        self.g = g = tm.Game(fakes, files)
        main, vt = tm.MAIN_BASE, lambda n: tm.MAIN_BASE + pack["vtable"][n]["offset"]
        elf, self.sym = rays
        for at, size in ((0x40000000, 0x40000), (0x41000000, 0x10000), (FAKE, 0x10000)):
            g.p.uc.mem_map(at, size)
        for vaddr, data, memsz in tm.emu.elf_segments(elf):
            g.p.write(vaddr, data + bytes(memsz - len(data)))
        self.position = pack["field"]["Actor.position"]["offset"]
        self.velocity = self.BODY + pack["field"]["CctBody.velocity"]["offset"]
        change = main + pack["function"]["CctChangePosition"]["offset"]
        self.q(
            (self.RES + 0x58, int.from_bytes(b"Player\0\0", "little")), (self.COMP + 0x320, self.PLAYER + 0x1D50),
            (self.PLAYER, vt("Player")), (self.PLAYER + 0x10, self.RES),
            (self.COMP + 0x50, self.C1), (self.C1 + 0x20, self.C2), (self.C2 + 0x10, self.C3), (self.C3 + 8, self.CCT),
            (self.CCT, vt("Cct")), (self.CCT + 0x20, self.BODY), (self.CCT + 0x48, self.RESULTS), (self.BODY, vt("CctBody")),
            (self.BODY + 0x150, self.FILTER), (self.RESULTS + 0x40, self.RESULT),
            (self.COMP + 0x358, self.PARTP), (self.COMP + 0x2B8, self.PARTC), (self.PARTC + 0x1C10, self.LIFE),
            (vt("Cct") + 0xE8, change), (vt("Cct") + 0x110, main + TURN),
            (main + RAY_VTABLE, main + 0x1000), (main + FILTER_VTABLE, main + 0x1000),
            (main + RIDING, self.RIDE), (main + pack["global"]["EventMgrPtr"]["offset"], self.MGR),
            (self.VIEW, vt("View")), (self.CAMERA + 0x54, 1),
            (main + pack["global"]["CameraManagerSlot"]["offset"], self.CELL), (self.CELL, self.CMGR),
            (self.CMGR + 0x20, 1), (self.CMGR + 0x28, self.CAMERAS), (self.CAMERAS, self.CAM0), (self.CAM0 + 0x78, self.VIEW),
            (self.sym["ray_vtable"], main + RAY_VTABLE), (self.sym["ray_filter_vtable"], main + FILTER_VTABLE),
            # a cart: an actor with a body that moves
            (self.CART, vt("Actor")), (self.CART_BODY + 0x108, self.CART_USER), (self.CART_USER + 8, self.CART),
            (self.CART_BODY + 0x150, self.CART_FILTER), (self.WALL_BODY + 0x150, self.CART_FILTER))
        self.link_at(self.LINK)
        g.p.write(self.FILTER + 12, struct.pack("<I", 0x1234))
        g.p.write(self.FILTER + 9, b"\x10")
        g.p.write(self.LIFE + 8, struct.pack("<i", 12))
        g.p.write(self.CART + 0x2C, b"\4")
        g.p.write(self.CART + 0x458, struct.pack("<I", 77))
        g.p.write(self.WALL_BODY + 0x70, struct.pack("<I", 1 << 6))         # never moves
        # ldr q0, [x1] ; str q0, [x0, #0x100 / #0x200] ; ret
        g.p.write(change, struct.pack("<3I", 0x3DC00020, 0x3D804000, 0xD65F03C0))
        g.p.write(main + pack["function"]["BodySetLinearVelocity"]["offset"], struct.pack("<3I", 0x3DC00020, 0x3D808000, 0xD65F03C0))
        # his heading: ldp q0, q1, [x1] ; stp q0, q1, [x0, #0x300] ; ldr s0, [x1, #32] ; str s0, [x0, #0x320] ; ret
        g.p.write(main + TURN, struct.pack("<5I", 0xAD400420, 0xAD180400, 0xBD402020, 0xBD032000, 0xD65F03C0))
        g.p.write(main + pack["function"]["IsChildLink"]["offset"], struct.pack("<2I", 0x52800000, 0xD65F03C0))   # adult
        if settings:
            text = f"[kabosune.web-shooters]\n{settings}"
            g.p.write(g.sdk.exports["sdk_file"], text.encode())
            g.p.write(g.sdk.exports["sdk_file_len"], struct.pack("<i", len(text)))
        self.pos = [0.0, 0.0, 0.0]
        self.eye, self.back = (0.0, 2.0, 5.0), (0.0, 0.0, 1.0)              # behind him, looking along -z
        self.box(0, (-200, -1, -200), (200, 0, 200))                         # the floor
        g.game("game_boot")

    def q(self, *pairs):
        for at, value in pairs:
            self.g.p.write(at, struct.pack("<Q", value))

    def link_at(self, actor):
        self.link = actor
        self.q((actor, tm.MAIN_BASE + tm.PACK["vtable"]["Actor"]["offset"]), (actor + 0x270, self.COMP),
               (self.PLAYER + 0x1D50 + 0x18, actor), (self.PARTP + 0x18, actor), (self.PARTC + 0x1340, actor))
        self.g.p.write(actor + 0x328, struct.pack("<9f", 1, 0, 0, 0, 1, 0, 0, 0, 1))

    def box(self, i, lo, hi, body=0, material=0, on=1):
        self.g.p.write(self.sym["ray_boxes"] + 40 * i, struct.pack("<6fQII", *lo, *hi, body or self.WALL_BODY, material, on))

    def f(self, at, n=1):
        return struct.unpack(f"<{n}f", self.g.p.read(at, 4 * n))

    def frame(self, buttons=0, lx=0, ly=0, gone=False):
        """One frame of the game. Returns what the game saw: (buttons, lx, ly, rx, ry)."""
        g, p = self.g, self.g.p
        p.tick_step, p.ticks = 96, p.ticks + 640000                          # 30 frames a second, 5 us from one look to the next
        p.write(self.link + self.position, struct.pack("<3f", *self.pos))
        p.write(self.CCT + 0x100, struct.pack("<4f", *self.pos, 0))
        p.write(self.BODY + 0x200, struct.pack("<4f", 99, 99, 99, 0))        # not set
        p.write(g.sdk.exports["sdk_rect_count"], bytes(4))                   # it stays as it was when nothing is drawn
        g.set_controller(buttons, lx, ly, 1000, 0)
        g.frame(actor=0xABC000 if gone else self.link)
        self.pos = list(self.f(self.CCT + 0x100, 3))
        self.set_speed = self.f(self.BODY + 0x200, 3)
        b, e = self.back, self.eye
        r = (b[2], 0.0, -b[0]) if abs(b[1]) < 0.9 else (1.0, 0.0, 0.0)
        u = (b[1] * r[2] - b[2] * r[1], b[2] * r[0] - b[0] * r[2], b[0] * r[1] - b[1] * r[0])
        rows = [(*v, -sum(x * y for x, y in zip(v, e))) for v in (r, u, b)]
        p.write(self.VIEW + 8, struct.pack("<12f", *sum(rows, ())))
        p.write(self.VIEW + 0x38, struct.pack("<6f", *e, *(x - y for x, y in zip(e, b))))
        p.write(self.VIEW + 0x98, b"\0\0")
        p.write(self.VIEW + 0x9C, struct.pack("<f", 1.2))
        p.write(self.VIEW + 0xB0, struct.pack("<f", 2.1445))
        p.write(self.VIEW + 0x130, struct.pack("<5f", 0.87266463, 0.42261826, 0.90630779, 0.46630766, 16 / 9))
        p.write(self.CAMERA + 0x13C, struct.pack("<2f", 0.87266463, 16 / 9))
        g.game("game_view", self.CAMERA, self.VIEW, self.OUT)
        self.fov = self.f(self.CAMERA + 0x13C)[0]
        assert 0.7 < self.fov < 1.6, self.fov
        return g.states(0)[-1]

    def frames(self, n, buttons=0, **kw):
        for _ in range(n):
            seen = self.frame(buttons, **kw)
        return seen

    def held(self):
        return self.set_speed != (99.0, 99.0, 99.0)

    def said(self, part):
        return len(self.g.logged(part))

    def swing(self):
        """Web shooters on, a web on whatever is in front, and Link in the air."""
        if not self.said("put on"):
            self.frames(2)
            self.frame(L | RIGHT)
        n = self.said("a web holds")
        self.frames(60)                                                      # past the wait between two webs
        self.frames(4, ZR)
        assert self.said("a web holds") == n + 1, "\n".join(self.g.p.log[-15:])
        assert self.held(), "a web holds, but Link isn't"


def check_web_shooters(fakes, tmp):
    files = tm.kaemod.build([tm.kaemod.Mod(tm.REPO / "mods" / "web-shooters")], False, tmp / "web-shooters")
    if tm.PACK["version"] != "1.1.1":
        g = tm.Game(fakes, files)
        g.game("game_boot")
        g.set_controller(L | RIGHT | ZR)
        g.frame()
        g.expect("web shooters: game version '1.0.0' isn't supported yet")
        assert g.states(0)[-1][0] == L | RIGHT | ZR and not g.p.unresolved
        print("Web Shooters: ok (stays off on 1.0.0, the game keeps its buttons)")
        return
    rays = build_fake_rays(tmp)
    wall = ((-50, 0, -31), (50, 60, -30))

    w = World(fakes, files, rays)
    g, sym = w.g, w.sym
    g.expect("web shooters: rays ready, events ready, riding ready", "mod kabosune.web-shooters 0.1.0 started")
    seen = w.frames(3, ZR | A, lx=9000)
    g.expect("web shooters: Link found (adult), status ready, fall distance ready, turning ready")
    assert seen[0] == ZR | A and seen[1] == 9000 and not w.held(), "taken off, the mod must leave everything alone"
    # on and off, by buttons and by key; the game doesn't see the combination, but does see each button alone
    assert w.frame(L | RIGHT)[0] == 0 and w.said("put on") == 1
    assert w.frames(5, L | RIGHT)[0] == 0 and w.said("put on") == 1, "held on: counted more than once"
    assert w.frame(L)[0] == L and w.frame(RIGHT)[0] == RIGHT and w.frame(A)[0] == A
    assert w.frame(ZR)[0] == 0, "the game saw the shoot button"
    w.frame()
    g.p.write(g.sdk.exports["sdk_keys"], struct.pack("<4Q", 0, 1 << (F8 - 64), 0, 0))
    w.frames(2)
    g.p.write(g.sdk.exports["sdk_keys"], bytes(32))
    assert w.said("taken off") == 1 and w.frame(ZR)[0] == ZR, "F8 didn't take them off"
    assert g.sdk_int("sdk_keyboard_early_reads") == 0

    # a swing at a wall that doesn't move
    w = World(fakes, files, rays)
    g = w.g
    w.box(1, *wall)
    for at in (0x18D4, 0x18E0):
        g.p.write(w.PARTP + at, struct.pack("<f", 500))
    w.swing()
    before = len(g.rects())
    w.frames(3, ZR)
    assert before + len(g.rects()) > 20, "no web on the screen"
    assert g.p.u32(sym["ray_bad"]) == 0, "a query the game couldn't use"
    assert g.p.u32(sym["ray_ignore"]) == 0x1234 and g.p.u32(sym["ray_own"]) & 0x1000, "Link isn't left out of his own rays"
    assert g.p.u64(sym["ray_layers"]) == 0x802D5
    seen = w.frames(3, ZR | A | L, lx=9000)
    assert seen[0] == 0 and seen[1] == 0 and seen[3] == 1000, ("the game acts on his buttons in mid swing", seen)
    assert abs(w.f(w.PARTP + 0x18D4)[0]) < 60, "the fall distance wasn't cleared"
    m = w.f(w.CCT + 0x300, 9)
    assert abs(m[0] * m[4] * m[8] + m[1] * m[5] * m[6] + m[2] * m[3] * m[7] - m[2] * m[4] * m[6] - m[1] * m[3] * m[8]
               - m[0] * m[5] * m[7] - 1) < 1e-3 and m[1] == m[7] == 0 and m[4] == 1, ("not an upright rotation", m)
    # paused (no movement updates) and going on: still the same swing
    n = w.said("let go") + w.said("swing ->")
    w.frames(8, ZR, gone=True)
    w.frames(2, ZR)
    assert w.held() and w.said("let go") + w.said("swing ->") == n, "a pause ended the swing"
    # let go of the button and land: his again, and the game sees everything
    for _ in range(600):
        w.frame()
        if not w.held():
            break
    w.frames(150)                                                            # the threads on the wall go after 4 seconds
    w.eye, w.back = (0.0, 2.0, 5.0), (0.0, -1.0, 0.0)                         # nothing to aim at but the sky
    w.frames(6)
    assert not g.rects(), ("something is still drawn", len(g.rects()), g.rects()[:6], w.held(), g.p.log[-3:])
    w.back = (0.0, 0.0, 1.0)
    assert not w.held() and w.pos[1] < 2, ("he never landed", w.pos, g.p.log[-3:])
    assert w.frame(A | L, lx=9000)[:2] == (A | L, 9000)

    # every reason to let go in mid swing: he is the game's from that frame on, and can swing again afterwards
    status = lambda bits: (w.PARTP + 0xE4C, struct.pack("<I", bits), bytes(4))      # noqa: E731
    reasons = {"swimming": status(0x20000), "climbing": status(0x200), "on a ledge": status(0x400), "carrying": status(4),
               "hurt or grabbed": status(8), "an event or a talk": (w.MGR + 0x68, struct.pack("<Q", 1), bytes(8)),
               "riding": (w.RIDE + 0x58A, b"\x08\0", b"\0\0"), "dead": (w.LIFE + 8, bytes(4), struct.pack("<i", 12)),
               "the game holds him": (w.BODY + 0x70, struct.pack("<I", 1 << 11), bytes(4))}
    for why, (at, on, off) in reasons.items():
        w.pos = [0.0, 0.0, 0.0]
        w.swing()
        g.p.write(at, on)
        w.frame(ZR)
        assert not w.held(), f"{why}: still held"
        assert w.said(f"not now: {why}") == 1, f"{why}: not in the log"
        assert w.frames(3, ZR | A)[0] & A, f"{why}: the game doesn't get its buttons"
        g.p.write(at, off)
        w.frames(3)
    assert w.said("put on") == 1, "the web shooters came off"
    # the Mods menu
    w.pos = [0.0, 0.0, 0.0]
    w.swing()
    w.frames(3, 1 << 10 | 1 << 11)
    assert not w.held() and w.said("not now: the Mods menu is open") == 1
    w.frames(3)
    w.frames(3, 1 << 10 | 1 << 11)
    w.frames(3)
    # another area in mid swing: Link is another actor
    w.pos = [0.0, 0.0, 0.0]
    w.swing()
    w.frames(20, gone=True)
    w.link_at(w.LINK + 0x800)
    w.pos = [3.0, 0.0, 1.0]
    w.frame()
    assert not w.held() and w.pos == [3.0, 0.0, 1.0] and w.said("not now: Link was made again") == 1, w.pos
    w.frames(3)
    w.swing()                                                                # and it works there

    # a web on a cart: it goes where the cart goes, and lets go when the cart is gone
    w = World(fakes, files, rays)
    g = w.g
    w.box(1, (-3, 0, -20), (3, 8, -14), body=w.CART_BODY)
    g.p.write(w.CART + 0x328, struct.pack("<9f", 1, 0, 0, 0, 1, 0, 0, 0, 1))
    w.swing()
    assert g.logged("actor 1"), "the cart wasn't seen as an actor"
    w.frames(3, ZR)
    g.p.write(w.CART + 0x458, struct.pack("<I", 78))                         # the same memory, another actor
    w.frames(3, ZR)
    assert g.logged("swing -> "), "the web still holds on to an actor that is gone"

    # an invisible wall in front of the real one: a web goes through it
    w = World(fakes, files, rays)
    w.box(1, *wall)
    w.box(2, (-50, 0, -11), (50, 60, -10), material=27)
    w.swing()
    line = w.g.logged("web from")[-1]
    assert float(line.split(" to ")[1].split(",")[0].split()[2]) < -29, line

    # the settings: other buttons, moved by velocity, its overlay
    w = World(fakes, files, rays, "Shoot a web (hold) = 0x2\nLink is moved = 1\nDebug overlay = 1\nTurn Link = 0\n")
    w.box(1, *wall)
    w.frames(2)
    w.frame(L | RIGHT)
    w.frames(60)
    assert w.frames(3, 2)[0] == 0 and w.said("a web holds") == 1 and w.frame(2 | ZR)[0] == 0
    assert w.f(w.CCT + 0x300, 9) == (0.0,) * 9, "turned with Turn Link off"
    assert [r for r in w.g.rects() if r[4] == 0x101418], "no overlay"
    assert not w.g.p.unresolved, w.g.p.unresolved
    if "--log" in sys.argv:
        print("  " + "\n  ".join(w.g.p.log))
    print(f"Web Shooters: ok (on / off by buttons and F8, takes Link and gives him back, {len(reasons) + 2} reasons to let go, "
          "a pause, another area, a cart that vanishes, invisible walls, its settings)")


def main():
    versions = [v for v in ("1.1.1", "1.0.0") if v in sys.argv] or ["1.1.1", "1.0.0"]
    modes = [c for c, flag in ((False, "--plain"), (True, "--console")) if flag in sys.argv] or [False, True]
    for version in versions:
        for tm.CONSOLE in modes:
            tm.PACK = tm.PACKS[version]
            print(f"--- game version {version}{', strict console mode' if tm.CONSOLE else ''} ---")
            with tempfile.TemporaryDirectory() as tmp:
                check_web_shooters(tm.build_fakes(Path(tmp)), Path(tmp))
    print("all Web Shooters game side tests passed")


if __name__ == "__main__":
    main()
