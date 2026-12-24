#!/usr/bin/env python3
"""Web Shooters' game side in the module tests' fake game: the real module next to the real Core.

    python3 tests/test_web_shooters_game.py [1.1.1 | 1.0.0] [--plain | --console] [child] [adult] [cost] [rest] [hook-child] [hook-adult] [hook-gone] [hook-webs] [--log]

Needs what tests/test_kaegae_modules.py needs (clang, lld, llvm, Unicorn) and no game files. The physics ray is a stand-in
at the real one's address (tests/web-shooters-game/fake_rays.c). It checks how the mod treats the game, not the
swinging itself: that Link is taken and given back, what the game sees of the buttons, and every reason to let go.
"""
import json
import math
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_HOOK_BLOCK

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_kaegae_modules as tm  # noqa: E402

BASE = 0x80020000
RAY_CAST, RAY_VTABLE, FILTER_VTABLE, RIDING = (x - BASE for x in (0x80e86730, 0x8499fba0, 0x84c51470, 0x84e9cfa8))
TURN = 0x806d8910 - BASE
FAKE = 0x46000000
A, L, ZR, LEFT, RIGHT = 1 << 0, 1 << 6, 1 << 9, 1 << 12, 1 << 14
F8 = 0x41
# Link's model unit: its function table, the slots the mod knows and what is in them
UNIT_TABLE = 0x84b41960 - BASE
UNIT_SLOTS = {0x40: ("model_find", 0x735430), 0x58: ("model_set_local", 0x3596300), 0x68: ("model_get_local", 0x903230),
              0x78: ("model_get_world", 0x381360), 0x298: ("model_calc", 0x2AE300)}
# The hookshot look: what is put where in main. Read from main and written down in mods/web-shooters/tools/README.md
HOOK = {"hook_create": 0x372A70, "hook_done": 0x3AAEF60, "hook_failed": 0xB2FB90, "hook_drop": 0xB2FBC0, "hook_cancel": 0xB2FA30, "hook_to_link": 0x26E6500,
        "hook_acquire": 0x13D130, "hook_release": 0xC660, "hook_unlink": 0x20B6F0, "hook_remove": 0x945E80, "hook_transform": 0xC6FD60,
        "hook_show": 0x3595810, "hook_set_int": 0x3595B40, "hook_emit": 0x43FD50}
CREATE_MGR = 0x4E91888
SKELETONS = json.loads((tm.REPO / "mods" / "web-shooters" / "tools" / "anim" / "link.json").read_text())


def build_fake_rays(tmp):
    objs, elf, script = [], tmp / "fake_rays.elf", tmp / "fake_rays.ld"
    for name in ("fake_rays", "fake_model", "fake_hook"):
        objs.append(tmp / f"{name}.o")
        tm.run("clang", "--target=aarch64-none-elf", "-O1", "-fno-pic", "-ffreestanding", "-fno-builtin", "-Wall", "-Werror",
               "-std=c11", "-c", HERE / "web-shooters-game" / f"{name}.c", "-o", objs[-1])
    script.write_text(f"""hook_unit_table = {tm.MAIN_BASE + UNIT_TABLE:#x};
SECTIONS {{
  . = {FAKE:#x}; .text : {{ *(.text .text.*) }} .rodata : {{ *(.rodata .rodata.*) }}
  .data : {{ *(.data .data.*) }} .bss : {{ *(.bss .bss.* COMMON) }}
  . = {tm.MAIN_BASE + RAY_CAST:#x}; .fake_ray : {{ *(.fake_ray) }}
  /DISCARD/ : {{ *(.comment) *(.note*) }}
}}""")
    tm.run("ld.lld", "-static", "-e", "0", "-T", script, "-o", elf, *objs)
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

    MODEL, GSYS, UNITS, ENTRY = (0x40036000 + i * 0x100 for i in range(4))
    UNIT = 0x40037000                                           # and 0x1000 on: the next Link's

    def __init__(self, fakes, files, rays, settings="", child=False, mod="kabosune.web-shooters", before=None):
        pack = tm.PACK
        self.g = g = tm.Game(fakes, files)
        main, vt = tm.MAIN_BASE, lambda n: tm.MAIN_BASE + pack["vtable"][n]["offset"]
        elf, self.sym = rays
        for at, size in ((0x40000000, 0x40000), (0x41000000, 0x10000), (FAKE, 0x100000)):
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
        g.p.write(main + pack["function"]["IsChildLink"]["offset"], struct.pack("<2I", 0x52800000 | child << 5, 0xD65F03C0))
        self.model(child)
        self.calc_late = False
        self.behind = False                                                  # his model a frame behind him, as the real game has it
        self.dt = 1 / 30
        if settings:
            text = f"[{mod}]\n{settings}"
            g.p.write(g.sdk.exports["sdk_file"], text.encode())
            g.p.write(g.sdk.exports["sdk_file_len"], struct.pack("<i", len(text)))
        self.pos = [0.0, 0.0, 0.0]
        self.old = self.drawn = self.pos                                     # where he was a frame ago; where his model is
        self.follow = None                                                   # a camera that stays this far from his model
        self.eye, self.back = (0.0, 2.0, 5.0), (0.0, 0.0, 1.0)              # behind him, looking along -z
        self.box(0, (-200, -1, -200), (200, 0, 200))                         # the floor
        if before:
            before(self)                                                     # the last moment before the mods start
        g.game("game_boot")

    def q(self, *pairs):
        for at, value in pairs:
            self.g.p.write(at, struct.pack("<Q", value))

    def link_at(self, actor):
        self.link = actor
        self.q((actor, tm.MAIN_BASE + tm.PACK["vtable"]["Actor"]["offset"]), (actor + 0x270, self.COMP),
               (self.PLAYER + 0x1D50 + 0x18, actor), (self.PARTP + 0x18, actor), (self.PARTC + 0x1340, actor))
        self.g.p.write(actor + 0x328, struct.pack("<9f", 1, 0, 0, 0, 1, 0, 0, 0, 1))

    def model(self, child, unit=UNIT):
        """Link's body: a unit with the bones of that age, reached from his components as in the game."""
        g, main, sk = self.g, tm.MAIN_BASE, self.sym["model_skeleton"] + (0 if child else self.sym_size)
        self.unit, self.sk = unit, sk
        for slot, (name, at) in UNIT_SLOTS.items():
            to = self.sym[name]                                              # movz x16 ; movk x16, lsl #16 ; br x16
            g.p.write(main + at, struct.pack("<3I", 0xD2800010 | (to & 0xFFFF) << 5, 0xF2A00010 | (to >> 16) << 5, 0xD61F0200))
            self.q((main + UNIT_TABLE + slot, main + at))
        self.q((self.COMP + 8, self.MODEL), (self.MODEL + 0x18, self.GSYS), (self.GSYS + 0x28, self.UNITS), (self.UNITS, self.ENTRY),
               (self.ENTRY, unit), (unit, main + UNIT_TABLE), (unit + 0xD8, sk), (unit + 0xF8, sk))
        g.p.write(self.GSYS + 0x20, struct.pack("<i", 1))
        d = SKELETONS["child" if child else "adult"]
        order = ["Root"]
        def put(b):                                                          # noqa: E306
            if b not in order:
                put(d[b]["parent"])
                order.append(b)
        for b in d:
            if "rot" in d[b]:
                put(b)
        self.bones = {b: i for i, b in enumerate(order)}
        self.locals = b""
        for b in order:
            x, y, z, w = d[b]["rot"] if b != "Root" else (0, 0, 0, 1)
            p = d[b]["pos"] if b != "Root" else (0, 0, 0)
            self.locals += struct.pack("<12f", 1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), p[0],
                                       2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), p[1],
                                       2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), p[2])
        g.p.write(sk, struct.pack("<i", len(order)) + b"".join(
            struct.pack("<i", -1 if b == "Root" else self.bones[d[b]["parent"]]) for b in order))
        for i, b in enumerate(order):
            g.p.write(sk + 4 + 4 * 128 + 24 * i, b.encode().ljust(24, b"\0"))

    sym_size = 4 + 4 * 128 + 24 * 128 + 2 * 48 * 128

    def hook(self):
        """What the hookshot look needs of the game: its functions, and somebody who makes actors."""
        main = tm.MAIN_BASE
        for name, at in HOOK.items():
            to = self.sym[name]
            self.g.p.write(main + at, struct.pack("<3I", 0xD2800010 | (to & 0xFFFF) << 5, 0xF2A00010 | (to >> 16) << 5, 0xD61F0200))
        self.q((main + UNIT_TABLE + 0x90, main + HOOK["hook_show"]), (main + UNIT_TABLE + 0x108, main + HOOK["hook_set_int"]), (main + CREATE_MGR, self.OUT))
        self.props_first = None

    def var(self, name, value=None):
        if value is None:
            return self.g.p.u32(self.sym[name])
        self.g.p.write(self.sym[name], struct.pack("<I", value))

    def props(self):
        """The hookshot's models that are in the game: [{chain, root (12 floats), bones (their places), shown, tip, at (their address)}]"""
        g, out = self.g.p, []
        size, unit, state, shown, sk = (self.var(f"hook_{n}") for n in ("size", "at_unit", "at_state", "at_shown", "at_sk"))
        for i in range(48):
            at = self.sym["hook_actors"] + i * size
            alive, refs, chain, made = struct.unpack("<4i", g.read(at + state, 16))
            if not made or alive != 4:
                continue
            assert refs == 0, "a reference to an actor was never given back"
            n = g.u32(at + sk)
            world = struct.unpack(f"<{12 * n}f", g.read(at + sk + 4 + 4 * 128 + 24 * 128 + 48 * 128, 48 * n))
            vis = g.read(at + shown, 128)
            out.append({"chain": bool(chain), "root": world[:12], "bones": [world[k * 12 + 3:k * 12 + 12:4] for k in range(n)],
                        "head": world[24:36], "shown": bool(vis[0]), "tip": bool(vis[2]), "unit": at + unit, "at": at,
                        "slides": struct.unpack("<24f", g.read(at + self.var("hook_at_values"), 96)), "told": g.u32(at + self.var("hook_at_told"))})
        return out

    def game_props(self):
        """The game works the hookshot's models out by itself too: with its own idea of where they are."""
        root = self.OUT + 0x900
        self.g.p.write(root, struct.pack("<15f", 1, 0, 0, 500, 0, 1, 0, 500, 0, 0, 1, 500, 1, 1, 1))
        for p in self.props():
            self.g.p.call(self.g.p.u64(self.g.p.u64(p["unit"]) + 0x298), p["unit"], root, root + 48)

    look_time = 156
    props_first = None                                                       # True / False: before / after Link's model

    def pose(self):
        if self.props_first is True:
            self.game_props()
        self.pose_link()
        if self.props_first is False:
            self.game_props()

    def pose_link(self):
        """What the game does with his model each frame: its own animation, then the matrices through the unit's table."""
        g, at = self.g, self.sk + 4 + 4 * 128 + 24 * 128
        g.p.write(at, self.locals)
        root = self.OUT + 0x800
        m, at_ = self.f(self.CCT + 0x300, 9) if any(self.f(self.CCT + 0x300, 9)) else (1, 0, 0, 0, 1, 0, 0, 0, 1), self.drawn
        g.p.write(root, struct.pack("<15f", *m[:3], at_[0], *m[3:6], at_[1], *m[6:], at_[2], 1, 1, 1))
        g.p.call(g.p.u64(g.p.u64(self.unit) + 0x298), self.unit, root, root + 48)
        now = struct.unpack(f"<{len(self.locals) // 4}f", g.p.read(at, len(self.locals)))
        world = struct.unpack(f"<{len(self.locals) // 4}f", g.p.read(at + 48 * 128, len(self.locals)))
        assert all(math.isfinite(v) for v in now + world), "a bone without a place"
        assert g.p.u32(self.sym["model_bad"]) == 0, "a bone he doesn't have"
        self.posed = max(abs(a - b) for a, b in zip(now, struct.unpack(f"<{len(now)}f", self.locals)))
        self.wrist = tuple(world[self.bones["Wrist_R"] * 12 + 4 * i + 3] for i in range(3))

    def taken(self):
        return self.g.p.u64(self.unit) != tm.MAIN_BASE + UNIT_TABLE

    def box(self, i, lo, hi, body=0, material=0, on=1):
        self.g.p.write(self.sym["ray_boxes"] + 40 * i, struct.pack("<6fQII", *lo, *hi, body or self.WALL_BODY, material, on))

    def f(self, at, n=1):
        return struct.unpack(f"<{n}f", self.g.p.read(at, 4 * n))

    right = 1000, 0             # its right stick

    def frame(self, buttons=0, lx=0, ly=0, gone=False):
        """One frame of the game. Returns what the game saw: (buttons, lx, ly, rx, ry)."""
        g, p = self.g, self.g.p
        p.tick_step, p.ticks = self.look_time, p.ticks + round(self.dt * 31250000)       # 5 us from one look at the clock to the next
        was = self.pos
        p.write(self.link + self.position, struct.pack("<3f", *(self.old if self.behind else was)))
        p.write(self.CCT + 0x100, struct.pack("<4f", *self.pos, 0))
        p.write(self.BODY + 0x200, struct.pack("<4f", 99, 99, 99, 0))        # not set
        p.write(g.sdk.exports["sdk_rect_count"], bytes(4))                   # it stays as it was when nothing is drawn
        g.set_controller(buttons, lx, ly, *self.right)
        g.frame(actor=0xABC000 if gone else self.link)
        self.pos = list(self.f(self.CCT + 0x100, 3))
        self.set_speed = self.f(self.BODY + 0x200, 3)
        self.old, self.drawn = was, was if self.behind else self.pos
        if not gone and not self.calc_late:
            self.pose()
        if self.follow:
            self.eye = tuple(a + b for a, b in zip(self.drawn, self.follow))
        b, e = self.back, self.eye
        flat = math.hypot(b[0], b[2])
        r = (b[2] / flat, 0.0, -b[0] / flat) if flat > 0.4 else (1.0, 0.0, 0.0)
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
        if not gone and self.calc_late:
            self.pose()
        self.fov = self.f(self.CAMERA + 0x13C)[0]
        v = self.f(self.VIEW + 8, 12)                                        # the camera as it is drawn, from his model
        self.seen = tuple(-sum(v[r * 4 + i] * v[r * 4 + 3] for r in range(3)) - self.drawn[i] for i in range(3))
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


def check_map_ground(fakes, files, rays):
    """A custom map's ground is on actors whose bodies could move: a web holds on to them as to a wall. Every other actor is a mover."""
    builder = (tm.REPO / "tools" / "kaemap.py").read_text(encoding="utf-8")
    assert all(f'name = f"{{tag}}_{kind}_{{i:02d}}"' in builder for kind in ("Host", "Mesh")), "the map builder names its ground differently now"
    page = 0x40038000                                                        # nothing is mapped from 0x40040000 on
    names = (("KaeGae_Forest_Mesh_07", page + 1, True), ("KaeGae_Arena_Host_00", page + 0xFF7, True), ("My_map_Mesh_123", 0x40040000 - 16, True),
             ("Obj_Lift_A_01", page + 1, False), ("Obj_Flag_A_01", page, False), ("Enemy_Host_A", page, False), ("KaeGae_Forest_M_cap", page, False),
             ("KaeGae_Forest_Mesh_07_Lift", page, False), ("Forest_Mesh_7", page, False), ("_Mesh_00", page, False), ("Mesh_00", page, False), ("", page, False),
             ("x" * 80 + "_Mesh_00", page, False), ("x" * 16, 0x40040000 - 16, False), (None, 0, False), (None, 0x50000001, False))
    w = World(fakes, files, rays)
    g, p = w.g, w.g.p
    w.box(1, (-50, 0, -31), (50, 6, -30), body=w.CART_BODY)                    # low: a web on a mover here drags him
    p.write(w.CART + 0x328, struct.pack("<9f", 1, 0, 0, 0, 1, 0, 0, 0, 1))
    for name, at, ground in names:
        if name is not None:
            p.write(at, (name.encode() + b"\0")[:0x40040000 - at])
        w.q((w.CART + 0x20, at))
        w.pos = [0.0, 0.0, 0.0]
        seen, pulled = len(g.logged("web from")), w.said("pulled by an actor")
        w.swing()
        w.frames(10, ZR)
        lines = g.logged("web from")[seen:]
        assert lines and all(("actor 0" in x) == ground for x in lines), (name, hex(at), lines)
        assert (w.said("pulled by an actor") == pulled) == ground, (name, g.p.log[-5:])
        for _ in range(600):
            w.frame()
            if not w.held():
                break
        w.frames(30)
    assert not p.unresolved, p.unresolved
    print(f"Web Shooters: ok (a custom map's ground is a wall to a web, every other actor a mover: {len(names)} names)")


def check_journey(fakes, files, rays, child, late):
    """Put on, shoot, swing, let go, land, skid, a new area in mid swing, take off, with his bones looked at all the way."""
    w = World(fakes, files, rays, "Cuffs on his wrists = 1\n", child)
    w.calc_late = late                                                       # his model worked out after the camera
    w.behind = child                                                         # and on the child a frame behind him, as in the real game
    g, age = w.g, "child" if child else "adult"
    w.box(0, (-900, -1, -900), (900, 0, 900))
    w.box(1, (-900, 0, -31), (900, 90, -30))
    g.expect("web shooters: poses ready", "web shooters: webs ready", "web shooters: sounds ready")
    w.frames(5, ZR)
    assert not w.taken() and w.posed == 0 and not g.logged("anim:"), "his model was touched before they were put on"
    w.frame(L | RIGHT)
    assert w.taken() and g.logged(f"anim: on Link's bones ({age}, unit 0)"), g.p.log[-3:]
    w.frames(30)
    w.swing()
    w.frames(12, ZR)
    assert w.held() and w.posed > 0.05, "a swing without a pose"
    step = math.dist(w.drawn, w.wrist)
    assert 0.2 < step < 2.5, ("his hand isn't where he is", step)
    seen, w.follow, places = len(g.logged("his model")), (0.0, 1.6, 4.0), []
    for _ in range(40):
        w.frame(ZR)
        places.append(w.seen)
    w.follow = None
    # the swing camera goes back from him with speed, and never runs ahead of the picture of him or shakes
    assert all(3.7 < p[2] < 9 and abs(p[0]) < 2 for p in places), places
    assert max(math.dist(a, b) for a, b in zip(places[2:], places[3:])) < 0.35, places
    lines = g.logged("his model")[seen:]
    want = "worked out 1 times a frame, %d before the camera; %d frames behind him, 0.00 m from there" % (not late, child)
    assert lines and all(want in x for x in lines), lines
    gap = max(float(x.split("hand ")[1].split()[0]) for x in lines)
    assert gap < 0.45, ("the web doesn't start at his hand", gap)
    # let go: flying, then the floor
    for _ in range(900):
        w.frame()
        if not w.held():
            break
    assert not w.held() and w.pos[1] < 2, w.pos
    ways = " ".join(g.logged(" -> "))
    # again from something high up ahead, let go in full swing: he lands fast and skids
    for hold in (30, 40, 50, 60):
        if "-> skid" in ways:
            break
        w.pos, w.eye, w.back = [0.0, 0.0, 200.0], (0.0, 2.0, 205.0), (0.0, -0.6, 0.8)
        w.box(1, (-900, 15, 170), (900, 90, 171))
        w.frames(60)
        w.frames(hold, ZR, ly=32767)
        for _ in range(400):
            w.frame()
            if not w.held():
                break
        ways = " ".join(g.logged(" -> "))
    assert "-> skid" in ways and g.logged("landed"), ways[-600:]
    w.frames(90)
    assert w.taken() and w.posed == 0, "on the ground the game's own pose must be there again"
    # another area in mid swing: his model goes, and the memory is used for something else; he comes back with another one
    w.pos, w.eye, w.back = [0.0, 0.0, 200.0], (0.0, 2.0, 205.0), (0.0, 0.0, 1.0)
    w.box(1, (-900, 0, 170), (900, 90, 171))
    w.swing()
    w.frames(5, ZR)
    old = w.unit
    w.frames(2, gone=True)
    g.p.write(old, b"\xA5" * 0x330)
    w.frames(20, gone=True)
    w.link_at(w.LINK + 0x800)
    w.model(not child, w.UNIT + 0x1000)                                      # and the other age, as at the Master Sword
    w.pos = [3.0, 0.0, 1.0]
    w.frame()
    assert not w.held() and w.pos == [3.0, 0.0, 1.0]
    assert g.p.read(old, 0x330) == b"\xA5" * 0x330, "something was written to a model that is gone"
    w.frames(3)
    assert w.taken() and g.logged(f"anim: on Link's bones ({'adult' if child else 'child'}, unit 0)")
    # the same unit with other bones in it (a change of clothes): never the old numbers
    w.pos, w.eye = [0.0, 0.0, 200.0], (0.0, 2.0, 205.0)
    w.swing()
    w.frames(5, ZR)
    assert w.posed > 0.05
    table = g.p.u64(w.unit)
    w.model(child, w.unit)
    w.q((w.unit, table))                                                     # only the skeleton changed, not the unit
    w.pose()
    assert w.posed == 0
    w.frames(3, ZR)
    assert g.p.u32(w.sym["model_bad"]) == 0
    # taken off: his model is the game's alone again, table included
    w.frame(L | RIGHT)
    assert w.said("taken off") == 1
    for _ in range(400):                                                     # in the air: he still gets down safely
        w.frame()
        if not w.held():
            break
    w.frames(70)
    assert not w.taken() and w.posed == 0 and g.logged("anim: Link's bones are the game's again")
    # and with the mod's events gone (Core switches a mod off) the pose fades by itself
    w.frame(L | RIGHT)
    w.swing()
    w.frames(5, ZR)
    for _ in range(25):
        w.pose()
    assert w.taken() and w.posed == 0, "a mod that is off still poses him"
    assert not g.p.unresolved, g.p.unresolved


def check_hook(fakes, files, rays, child):
    """The hookshot look: the same flight, with the game's own hookshot, chain and sounds; and webs whenever that can't be."""
    wall = ((-90, 0, -61), (90, 90, -60))
    dist, sub = math.dist, lambda a, b: tuple(x - y for x, y in zip(a, b))

    def flight(settings, work=True, look=None, before=None, child=False):
        w = World(fakes, files, rays, settings, child)
        w.look_time = 0                                                      # looks at the clock take no time: both looks fly by the same clock
        if work:
            w.hook()
            w.props_first = before
        w.box(1, *wall)
        w.box(2, (-90, 24, -90), (90, 26, 90))                               # something above, to swing from
        w.eye, w.back = (0.0, 2.0, 5.0), (0.0, -0.75, 0.66)
        way = []
        def go(n, buttons=0, **kw):                                          # noqa: E306
            for _ in range(n):
                w.frame(buttons, **kw)
                way.append((*w.pos, *w.set_speed, w.fov, *w.seen, *w.f(w.CCT + 0x300, 9)))
                if look:
                    look(w, buttons)
        go(4)
        go(1, L | RIGHT)
        go(60)
        go(45, ZR, ly=20000)
        go(20)
        go(60, ZR, lx=20000)
        go(240)
        go(1, L | RIGHT)
        go(90)
        return w, way

    seen = {"held": 0, "two": 0, "return": 0, "loaded": 0}

    def look(w, buttons):
        props = w.props()
        assert len(props) <= 3 and w.var("hook_bad") == 0, (len(props), w.var("hook_bad"))
        if not w.said("the hookshot instead of webs") or w.said("taken off"):
            return
        assert seen["last"] < 4 or not w.g.rects(), "a web or a marker is drawn as well"
        (body,), chains = [p for p in props if not p["chain"]], [p for p in props if p["chain"]]
        for c in chains:                                                     # as made only the first 0.2 m of a chain can be seen
            assert c["slides"] == (0, 1, 1, 0, 0, 0) * 3 + (0, 1, 1, 0, .5, 0) and c["told"] == 8, ("the chain's mask", c["slides"], c["told"])
        if not body["shown"]:
            assert not any(c["shown"] for c in chains) and body["root"][7] < w.drawn[1] - 20, "hidden, but not out of sight"
            return
        seen["held"] += 1
        root = body["root"]
        grip, ahead = root[3::4], tuple(-root[k * 4] for k in range(3))
        assert dist(grip, w.wrist) < 0.11, ("not in his hand", dist(grip, w.wrist))
        for m in [root] + [c["root"] for c in chains if c["shown"]]:
            x, y, z = (tuple(m[k * 4 + i] for k in range(3)) for i in range(3))
            d = x[0] * (y[1] * z[2] - y[2] * z[1]) - x[1] * (y[0] * z[2] - y[2] * z[0]) + x[2] * (y[0] * z[1] - y[1] * z[0])
            assert abs(d - 1) < 1e-3 and abs(sum(a * b for a, b in zip(x, y))) < 1e-3, "bent out of shape"
        muzzle = tuple(g + 0.335 * a for g, a in zip(grip, ahead))
        out = [c for c in chains if c["shown"]]
        assert body["tip"] == (not out), "two hooks, or none"
        if not out:
            seen["loaded"] += 1
            return
        first = next(c for c in out if abs(c["head"][0]) + abs(c["head"][1]) + abs(c["head"][2]) > 0.1)     # the one with a hook
        hook, length = first["root"][3::4], dist(first["root"][3::4], muzzle)
        if buttons and w.said("a web holds"):
            to = tuple(float(v) for v in w.g.logged("web from")[-1].split(" to ")[1].split(",")[0].split())
            assert dist(to, hook) < length + 60
            if length > 5 and seen["last"] > 6:
                assert abs(dist(hook, to) - 0.16) < 0.12, ("the hook isn't in the wall", hook, to)
        seen["last"] = seen.get("last", 0) + 1 if buttons else 0
        if not buttons:
            seen["return"] += 1
        # every link on the line from the muzzle to the hook, the last one of it at the muzzle
        ends = []
        for c in out:
            line = c["bones"][3:63]
            for p in line:
                rel = sub(p, muzzle)
                along = sum(a * b for a, b in zip(rel, ahead))
                assert -0.01 < along < length + 0.01 and dist(rel, tuple(a * along for a in ahead)) < 0.02, ("off the line", along, length)
            ends.append(sum(a * b for a, b in zip(sub(line[-1], muzzle), ahead)))
        assert abs(min(ends)) < 0.01, ("the chain doesn't reach his hand", ends, length)
        if len(out) == 2:
            seen["two"] += 1
            rest = next(c for c in out if c is not first)
            start = sum(a * b for a, b in zip(sub(rest["root"][3::4], muzzle), ahead))
            assert max(ends) < start, "a gap in the chain"

    seen["last"] = 0
    plain, want = flight("Swing with = 0\n", child=child)
    assert plain.var("hook_asked") == 0 and len(plain.g.rects()) == 0, "asked for though the look is off"
    w, there = flight("Swing with = 1\n", True, look, child, child)              # on one the game works its models out before Link's, on one after
    off = next((i for i, (a, b) in enumerate(zip(there, want)) if a != b), None)
    assert off is None and len(there) == len(want), ("the hookshot look flies differently", off, there[off or 0], want[off or 0])
    assert w.var("hook_made") == 3 == w.var("hook_deleted") and not w.props(), "its models were left in the game"
    names = [w.g.p.read(w.g.p.u64(w.sym["hook_sound"] + 8 * i), 32).split(b"\0")[0].decode() for i in range(w.var("hook_sounds"))]
    assert names == ["Dm_0150_HookChainMovement", "Dm_0150_ChainReturn"] * (len(names) // 2) and names, names
    assert not w.g.p.unresolved, w.g.p.unresolved
    assert min(seen[k] for k in ("held", "two", "return", "loaded")) > 3, seen

    print(f"Web Shooters: ok (the hookshot look: the same flight to the last digit, {'child' if child else 'adult'}, {seen['held']} frames with it in his hand, "
          f"{seen['two']} with the long chain, {seen['return']} reeling in, and taken away again)")


def check_hook_gone(fakes, files, rays):
    """The hookshot look when its models go away or never come."""
    # another area in mid swing: its models go too, their memory is used again, and they are asked for once more
    w = World(fakes, files, rays, "Swing with = 1\n")
    w.hook()
    w.box(1, (-50, 0, -31), (50, 60, -30))
    w.swing()
    old = w.props()
    assert len(old) == 3 and old[0]["shown"]
    size = w.var("hook_at_sk")                                               # all but its number
    for p in old:
        w.g.p.write(p["at"] + w.var("hook_at_state"), bytes(4))
        w.g.p.write(p["at"], b"\xA5" * w.var("hook_at_state"))
    w.frames(6, gone=True)
    w.link_at(w.LINK + 0x800)
    w.pos = [3.0, 0.0, 1.0]
    w.frames(90)
    assert size and all(w.g.p.read(p["at"], w.var("hook_at_state")) == b"\xA5" * w.var("hook_at_state") for p in old), "written to a model that is gone"
    assert len(w.props()) == 3 and w.var("hook_made") == 6 and w.var("hook_bad") == 0
    w.swing()
    assert any(p["shown"] for p in w.props()), "no hookshot in the new area"
    # Core switches the mod off in mid swing: it doesn't stay in the air
    for _ in range(45):
        w.pose()
        w.game_props()
    assert not any(p["shown"] for p in w.props()), "left hanging"

    # area after area, each only a moment after the last: it always comes back
    w = World(fakes, files, rays, "Swing with = 1\n")
    w.hook()
    w.frames(2)
    w.frame(L | RIGHT)
    for k in range(8):
        for _ in range(400):
            if len(w.props()) == 3:
                break
            w.frame()
        assert len(w.props()) == 3, f"not there after {k} quick area changes"
        w.frames(20)
        for p in w.props():
            w.g.p.write(p["at"] + w.var("hook_at_state"), bytes(4))
        w.link_at(w.LINK + 0x800 * (k % 2 ^ 1))
        w.frame()
    w.frames(400)
    w.box(1, (-50, 0, -31), (50, 60, -30))
    w.swing()
    assert any(p["shown"] for p in w.props()) and w.var("hook_bad") == 0 and w.var("hook_asked") == 27, w.var("hook_asked")

    # a web longer than both chains (46 m): the links are spaced wider, from his hand to the wall without a gap
    w = World(fakes, files, rays, "Swing with = 1\nWeb range (%) = 300\nSize of the world (%) = 200\n")
    w.hook()
    w.box(1, (-200, 0, -101), (200, 200, -100))
    w.frames(2)
    w.frame(L | RIGHT)
    w.frames(60)
    w.frames(6, ZR)
    chains = [p for p in w.props() if p["chain"] and p["shown"]]
    assert len(chains) == 2, w.g.p.log[-5:]
    gaps = [math.dist(a, b) for c in chains for a, b in zip(c["bones"][3:], c["bones"][4:])]
    hook = min(c["root"][11] for c in chains)
    places = [p for c in chains for p in c["bones"][3:63]]
    assert hook < -99.7 and 0.6 < max(gaps) < 1.2 and min(math.dist(p, w.wrist) for p in places) < 0.6, (hook, max(gaps))
    ways = sorted(math.dist(p, w.wrist) for p in places)
    assert max(b - a for a, b in zip(ways, ways[1:])) < 1.2, "a gap in the long chain"

    print("Web Shooters: ok (the hookshot look: another area in mid swing, eight quick ones in a row, the mod switched off in mid swing, a web of 95 m)")


def check_hook_webs(fakes, files, rays):
    """The hookshot look when it can't be had."""
    # what can go wrong: the webs are there, and it isn't asked for without end
    for what, settings in (("hook_fail", ""), ("hook_refuse", ""), (None, ""), ("off", "Animations = 0\n"), ("webs", "Webs = 0\n")):
        w = World(fakes, files, rays, "Swing with = 1\n" + settings)
        if what:
            w.hook()
        if what and what.startswith("hook"):
            w.var(what, 1)
        w.box(1, (-50, 0, -31), (50, 60, -30))
        w.swing()
        w.frames(20, ZR)
        assert (len(w.g.rects()) > 20) == (what != "webs"), (what, "webs", len(w.g.rects()))
        w.frames(400)
        assert w.var("hook_asked") <= 8 and not w.said("the hookshot instead") and w.var("hook_bad") == 0, (what, w.var("hook_asked"))
        assert not w.g.p.unresolved, w.g.p.unresolved

    # the game refuses, fails or forgets the requests for a while (loading, say): a limit, a rest, and then the hookshot after all
    for what in ("hook_refuse", "hook_fail", "hook_stuck"):
        w = World(fakes, files, rays, "Swing with = 1\n")
        w.hook()
        w.var(what, 1)
        w.dt = 0.25
        w.frames(2)
        w.frame(L | RIGHT)
        w.frames(200)                                                        # 50 s
        asked = w.var("hook_asked")
        assert 4 <= asked <= 12 and not w.said("the hookshot instead"), (what, asked)
        assert w.said("webs instead, for 30 s") and w.var("hook_bad") == 0, what
        assert w.var("hook_cancelled") >= 3 or what != "hook_stuck", "a request that never ends was kept"
        if what == "hook_stuck":                                             # taken off: nothing is waited for without end
            w.frame(L | RIGHT)
            w.frames(60)
            assert w.var("hook_cancelled") == w.var("hook_asked") == asked, (w.var("hook_cancelled"), asked)
            w.frame(L | RIGHT)
        w.var(what, 0)
        w.frames(200)
        assert w.said("the hookshot instead") == 1 and len(w.props()) == 3 and w.var("hook_bad") == 0, (what, len(w.props()))

    # the cuffs are there whenever the hookshot isn't, whatever the setting says
    def cuffs(settings, hook):
        w = World(fakes, files, rays, "Swing with = 1\nAim marker = 0\n" + settings)
        if hook:
            w.hook()
        w.frames(2)
        w.frame(L | RIGHT)
        w.frames(60)
        return sum(len(w.g.rects()) for _ in range(10) if w.frame())
    assert cuffs("Cuffs on his wrists = 1\n", False) > 20, "no cuffs though there is no hookshot"
    assert cuffs("Cuffs on his wrists = 1\nWebs = 0\n", True) > 20, "no cuffs though there is no hookshot"
    assert cuffs("Cuffs on his wrists = 1\n", True) == 0 == cuffs("", False), "cuffs next to the hookshot, or without the setting"
    print("Web Shooters: ok (the hookshot look: five ways to end up with webs, back after 50 s of trouble, cuffs only without it)")


def check_cost(fakes, files, rays):
    """Off: next to nothing is done, and the line every 10 seconds says so. On: the frame rate, our part and the rays are in it."""
    w = World(fakes, files, rays)
    g, p = w.g, w.g.p
    mod = [x for x in p.modules if x.name.startswith("subsdk") and x.name != "subsdk1"][-1]
    done = [0]
    p.uc.hook_add(UC_HOOK_BLOCK, lambda uc, at, size, _: done.__setitem__(0, done[0] + size // 4), None, mod.base, mod.base + mod.size - 1)
    every = "web shooters: 10 s"
    w.dt = 0.1
    w.box(1, (-50, 0, -31), (50, 60, -30))
    w.frames(10)
    done[0] = 0
    w.frames(92)
    off = done[0] / 92
    lines = g.logged(every)
    assert len(lines) == 1 and "10 s, off, at work in 1 of 100 frames: 100." in lines[0] and "0.0 rays, most 0; 0 rectangles" in lines[0], lines
    assert len(g.logged("ours, us a frame: frame ")) == 1 and off < 1500, f"{off:.0f} instructions a frame while off"
    # on and swinging at 10 frames a second
    w.swing()
    n, done[0] = len(g.logged(every)), 0
    w.frames(102, ZR)
    on, line = done[0] / 102, g.logged(every)[n]
    assert "10 s, swing, at work in" in line and int(line.split("work in ")[1].split()[0]) > 90 and 1 < int(line.split("most ")[1].split(";")[0]) <= 130, line
    detail = g.logged(" step ")[-1]
    assert "dt 100." in detail, detail
    # and off again: after a while it is as if they had never been on
    w.frame(L | RIGHT)
    w.frames(260)
    done[0] = 0
    w.frames(10)
    assert done[0] / 10 < off * 1.2, f"{done[0] / 10:.0f} instructions a frame after taking them off, {off:.0f} before"
    assert not p.unresolved, p.unresolved
    print(f"Web Shooters: ok (what it takes at 10 frames a second: {off:.0f} instructions a frame while off, {on:.0f} in a swing)")


def check_web_shooters(fakes, tmp, parts=("child", "adult", "cost", "rest", "hook-child", "hook-adult", "hook-gone", "hook-webs")):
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

    for age in ("child", "adult"):                                           # on one his model is worked out before the camera, on one after
        if age in parts:
            check_journey(fakes, files, rays, age == "child", age == "child")
            print(f"Web Shooters: ok (a whole journey on the {age}'s bones: on, a swing, landing, a skid, another area in mid swing, off)")
    if "cost" in parts:
        check_cost(fakes, files, rays)
    for age in ("child", "adult"):
        if f"hook-{age}" in parts:
            check_hook(fakes, files, rays, age == "child")
    if "hook-webs" in parts:
        check_hook_webs(fakes, files, rays)
    if "hook-gone" in parts:
        check_hook_gone(fakes, files, rays)
    if "rest" not in parts:
        return
    w = World(fakes, files, rays)
    g, sym = w.g, w.sym
    g.expect("web shooters: the system's clock runs at 31250000 Hz", "web shooters: rays ready, events ready, riding ready", "mod kabosune.web-shooters 0.1.2 started")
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

    check_map_ground(fakes, files, rays)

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

    # Animations was a switch once: 0 is still off and 1 on, 2 is the calm pose, without the performance when he puts them on
    for text, taken, performs in (("", True, True), ("Animations = 1\n", True, True), ("Animations = 0\n", False, False), ("Animations = 2\n", True, False)):
        w = World(fakes, files, rays, text + "Webs = 1\n")
        w.box(1, *wall)
        w.frames(2)
        w.frame(L | RIGHT)
        w.frames(12)
        assert (w.posed > 0.1) == performs and w.taken() == taken, (text, w.posed, w.taken())
        w.swing()
        w.frames(20, ZR)
        assert (w.posed > 0.1) == taken, (text, w.posed)
        w.frame(L | RIGHT)
        w.frames(120)
        assert w.posed == 0 and not w.taken(), (text, w.posed, w.taken(), w.g.p.log[-6:])

    # every risky piece off: he swings, but nothing is drawn, his model isn't touched and the game sees the shoot button
    w = World(fakes, files, rays, "Animations = 0\nWebs = 0\nAim marker = 0\nDust = 0\nOwn sounds = 0\nSwing camera = 0\n"
              "Keep the shoot button from the game = 0\n")
    w.box(1, *wall)
    w.swing()
    assert w.frames(20, ZR | A, lx=9000)[:2] == (ZR, 0) and w.held()
    assert not w.g.rects() and not w.taken() and w.posed == 0 and abs(w.fov - 0.87266463) < 1e-6
    assert not w.g.p.unresolved, w.g.p.unresolved
    if "--log" in sys.argv:
        print("  " + "\n  ".join(w.g.p.log))
    print(f"Web Shooters: ok (on / off by buttons and F8, takes Link and gives him back, {len(reasons) + 2} reasons to let go, "
          "a pause, another area, a cart that vanishes, invisible walls, its settings)")


def main():
    versions = [v for v in ("1.1.1", "1.0.0") if v in sys.argv] or ["1.1.1", "1.0.0"]
    parts = [p for p in ("child", "adult", "cost", "rest", "hook-child", "hook-adult", "hook-gone", "hook-webs") if p in sys.argv] or ["child", "adult", "cost", "rest", "hook-child", "hook-adult", "hook-gone", "hook-webs"]
    modes = [c for c, flag in ((False, "--plain"), (True, "--console")) if flag in sys.argv] or [False, True]
    for version in versions:
        for tm.CONSOLE in modes:
            tm.PACK = tm.PACKS[version]
            print(f"--- game version {version}{', strict console mode' if tm.CONSOLE else ''} ---")
            with tempfile.TemporaryDirectory() as tmp:
                check_web_shooters(tm.build_fakes(Path(tmp)), Path(tmp), parts)
    print("all Web Shooters game side tests passed")


if __name__ == "__main__":
    main()
