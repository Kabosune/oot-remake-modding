# SPDX-License-Identifier: GPL-3.0-only
"""Shows the clips on Link's real model, child and adult, without the game: the mod's own src/anim.c, compiled for this PC, poses his whole
skeleton, and draw.c draws the player's own model files with it. The pictures show the game's model, so they don't belong in the repo.

    python look.py <romfs folder> <work folder> sheet [age, group or clip ...]        contact sheets: every clip from four sides, web drawn in
    python look.py <romfs folder> <work folder> strip <flight> <from s> <seconds> [child|adult]      a piece of a flight, frame by frame
    python look.py <romfs folder> <work folder> glance <age> <clip>                                  the look at the camera, seen by the camera
    python look.py <romfs folder> <work folder> one <age> <clip> <time> <view> <file.png>            one large picture

With --minimal it is Animations: Minimal. With --src <folder> --name <name> it is another version of src/ (for before and after); its pictures go to <work folder>/pictures-<name>.

Needs clang, numpy, pillow, zstandard and texture2ddecoder. measure.py takes the numbers from the same poses.

True to the game: bones, blends, arm reach, lean, skinning, helper bones (elbow, knee, wrist and shoulder skin). Not: cloth and hair. The skirt is
only turned along with the thighs and the cap hangs stiffly, so whether they cut into something can't be judged here. Light and colours are simple."""
import argparse
import ctypes
import math
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import bake  # noqa: E402
import model  # noqa: E402
from model import join  # noqa: E402
from rig import IX, JOINTS  # noqa: E402

MOD, REPO = HERE.parents[2], HERE.parents[4]
AGES = ("child", "adult")
HEIGHT = dict(child=1.25, adult=1.8)                    # game_body_height() in game.c
CLIPS = bake.listed()
NAMES = [c[0] for c in CLIPS]
VIEWS = dict(front=0, quarter=-45, side=-90, back=180, quarter_l=45, side_l=90)       # degrees the camera goes round him
FLIGHTS = ("street 1", "street 2", "street 3", "street 4", "hang", "skids", "field", "taps", "corners", "long fall")
# How sword, sheath and shield hang on the bone Pod_A (at rest in most of the game's clips): matched by eye with two pictures taken in the game,
# child from behind and adult from the front, so to a few centimetres and degrees. Where the game keeps these numbers wasn't found.
SLUNG = np.array([[.59, 0, -.81, 0], [0, -1, 0, 0], [-.81, 0, -.59, 0]])
ON_BACK = {k: join(SLUNG, np.concatenate([np.diag([x, 1, x]), [[0], [0], [z]]], 1)) for k, x, z in (("sheath", 1, -.40), ("sword", 1, -.40), ("shield", -1, 0))}     # z in hip heights
MINIMAL = bool(os.environ.get("WEB_LOOK_MINIMAL"))        # the setting Animations: Minimal (--minimal), also for the processes started from here
F = ctypes.c_float
fp = lambda a: a.ctypes.data_as(ctypes.POINTER(F))                       # noqa: E731
ip = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_int))            # noqa: E731


def minimal(on):
    global MINIMAL
    if on:
        MINIMAL, os.environ["WEB_LOOK_MINIMAL"] = True, "1"


def build(work, src=MOD / "src"):
    src = Path(src).resolve()
    out = Path(work) / ("look.dll" if sys.platform == "win32" else "look.so")
    out.parent.mkdir(parents=True, exist_ok=True)
    made_from = [q for d in (Path(src), HERE, REPO / "tests/web-shooters", REPO / "api/include") for q in d.glob("*.[ch]")]
    if out.exists() and out.stat().st_mtime > max(q.stat().st_mtime for q in made_from):
        return ctypes.CDLL(str(out))
    text = (src / "anim.c").read_text(encoding="utf8")
    more = [f"-DHAS_{k}" for k in ("CAMERA", "MINIMAL") if f"void web_anim_{k.lower()}(" in text]
    new = out.with_name(f"{os.getpid()}-{out.name}")
    subprocess.run(["clang", "-shared", "-O2", "-std=gnu11", "-w", *more, *([] if sys.platform == "win32" else ["-fPIC", "-lm"]), f"-I{REPO / 'api/include'}", f"-I{src}", f"-I{REPO / 'tests/web-shooters'}", f"-I{HERE}",
                    f'-DANIM_C="{(Path(src) / "anim.c").as_posix()}"', *(str(HERE / f) for f in ("look_anim.c", "look_fly.c", "draw.c")), str(Path(src) / "swing.c"), str(Path(src) / "clips_data.c"), "-o", str(new)], check=True)
    try:
        os.replace(new, out)                                # several of these may be running
    except PermissionError:
        return ctypes.CDLL(str(new))
    return ctypes.CDLL(str(out))


# ---- small turns, (..., 4) x y z w ----
def qmul(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.ndim == b.ndim == 1:
        (ax, ay, az, aw), (bx, by, bz, bw) = a.tolist(), b.tolist()
        return np.array([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz])
    ax, ay, az, aw, bx, by, bz, bw = (q[..., k] for q in (a, b) for k in range(4))
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], -1)


def qconj(q): return np.asarray(q) * [-1, -1, -1, 1]


def qmat(q):
    x, y, z, w = np.moveaxis(np.asarray(q, float), -1, 0)
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1), np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                     np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


def matq(m):
    m = np.asarray(m, float)[..., :3]
    m = m / np.maximum(np.linalg.norm(m, axis=-2, keepdims=True), 1e-9)
    c = np.stack([1 + m[..., 0, 0] - m[..., 1, 1] - m[..., 2, 2], 1 - m[..., 0, 0] + m[..., 1, 1] - m[..., 2, 2], 1 - m[..., 0, 0] - m[..., 1, 1] + m[..., 2, 2], 1 + m[..., 0, 0] + m[..., 1, 1] + m[..., 2, 2]], -1)
    s = m + np.swapaxes(m, -1, -2)
    a = np.swapaxes(m, -1, -2) - m                                      # a[1][2] = m21 - m12 ...
    wx, wy, wz = a[..., 1, 2], a[..., 2, 0], a[..., 0, 1]
    rows = np.stack([np.stack([c[..., 0], s[..., 0, 1], s[..., 0, 2], wx], -1), np.stack([s[..., 0, 1], c[..., 1], s[..., 1, 2], wy], -1), np.stack([s[..., 0, 2], s[..., 1, 2], c[..., 2], wz], -1), np.stack([wx, wy, wz, c[..., 3]], -1)], -2)
    q = np.take_along_axis(rows, c.argmax(-1)[..., None, None], -2)[..., 0, :]
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def about(axis, a):
    axis = np.asarray(axis, float)
    return np.concatenate([axis / np.linalg.norm(axis) * math.sin(a / 2), [math.cos(a / 2)]])


def bends(q):
    """A helper bone driver's turn (aim = x, up = y) -> BendH (about y), BendV (about z), Roll (about x). Radians."""
    q = q if q[3] >= 0 else -q
    roll = 2 * math.atan2(q[0], q[3])
    s = qmul(q, about((1, 0, 0), -roll))
    n = math.hypot(s[1], s[2])
    k = 2 * math.atan2(n, s[3]) / n if n > 1e-9 else 0
    return dict(h=s[1] * k, v=s[2] * k, roll=(roll + math.pi) % (2 * math.pi) - math.pi)


def curve(c, x):
    x = min(max(x, c[0, 0]), c[-1, 0])
    i = min(max(int(np.searchsorted(c[:, 0], x, "right")) - 1, 0), len(c) - 2)
    (x0, y0, _, m0), (x1, y1, m1, _) = c[i], c[i + 1]
    h = x1 - x0
    t = (x - x0) / h
    return y0 * (2 * t**3 - 3 * t * t + 1) + m0 * h * (t**3 - 2 * t * t + t) + y1 * (3 * t * t - 2 * t**3) + m1 * h * (t**3 - t * t)


class Link:
    """One of the two, with the mod's code in `lib`."""

    def __init__(self, romfs, work, age, lib=None):
        self.age, self.unit, self.work = age, AGES.index(age), Path(work)
        self.m = model.load(romfs, age.title(), self.work / "cache")
        self.lib = lib or build(self.work / "cache")
        self.names, self.parent = self.m["names"], self.m["parent"]
        self.ix = {b: i for i, b in enumerate(self.names)}
        self.lib.look_out_size.restype = ctypes.c_int
        self.out_size = self.lib.look_out_size()
        for i, b in enumerate(self.names):
            self.lib.look_bone(self.unit, i, b.encode(), self.parent[i], fp(self.m["local"][i].astype("f4").copy()))
        self.children = [[] for _ in self.names]
        for i, p in enumerate(self.parent):
            if p >= 0:
                self.children[p].append(i)
        self.helper = {q["bone"] for q in self.m["driven"]}
        W = []
        for i, p in enumerate(self.parent):
            W.append(self.m["local"][i] if p < 0 else join(W[p], self.m["local"][i]))
        self.rest = np.array(W)
        self.hip = self.rest[self.ix["Skl_Root"], 1, 3]
        self.meshes = self.prepare()

    # ---- posing ----
    def begin(self):
        assert self.lib.look_use(self.unit) == 1
        self.lib.look_minimal(int(MINIMAL))

    def out(self, clip, time, blend=.2, fwd=(0, 0, 1), up=(0, 1, 0), web=None, hand=0, holds=1, phase=None):
        o = ctypes.create_string_buffer(self.out_size)
        i = NAMES.index(clip) if clip else -1
        seconds, loops = CLIPS[i][1:] if clip else (1, False)
        at = time / seconds if phase is None else phase
        at = at % 1 if loops else min(at, 1)
        v = lambda a: fp(np.array(a, "f4"))              # noqa: E731
        self.lib.look_make(o, i, F(at), F(time), F(blend), int(loops), holds, v(fwd), v(up), int(web is not None), hand, v(web if web is not None else (0, 0, 0)))
        return o

    def step(self, out, dt=1 / 60, root=np.eye(3, 4)):
        w = np.zeros((len(self.names), 3, 4), "f4")
        self.lib.look_step(self.unit, F(dt), out, fp(np.asarray(root, "f4").copy()), fp(w))
        return w.astype(float)

    def settle(self, clip, time, **kw):
        """The pose of a clip at a time with all blends over, standing at 0 and looking along +z."""
        self.begin()
        for _ in range(12):
            w = self.step(self.out(clip, time, **kw), .1)
        return w

    def hands(self):
        a = np.zeros(6, "f4")
        self.lib.look_hands(fp(a))
        return a.reshape(2, 3).astype(float)             # right, left

    def flight(self, which):
        """[(WebOut, dict)] of one of look_fly.c's flights, 60 a second. Always the same one if it is the first in this process: the core's dice roll on."""
        room = 3000
        buf = ctypes.create_string_buffer(self.out_size * room)
        n = self.lib.fly(which, F(HEIGHT[self.age]), buf, room)
        frames = []
        for k in range(n):
            o = ctypes.create_string_buffer(ctypes.string_at(ctypes.addressof(buf) + k * self.out_size, self.out_size), self.out_size)
            i, f = np.zeros(5, "i4"), np.zeros(18, "f4")
            self.lib.look_read(o, ip(i), fp(f))
            frames.append((o, dict(clip=NAMES[i[0]] if i[0] >= 0 else None, mode=int(i[1]), holds=bool(i[2]), web=f[15:18].astype(float) if i[3] else None, hand=0 if MINIMAL else int(i[4]), phase=float(f[0]), time=float(f[1]), blend=float(f[2]),
                                   pos=f[3:6].astype(float), vel=f[6:9].astype(float), fwd=f[9:12].astype(float), up=f[12:15].astype(float))))
        return frames

    def play(self, frames, each=lambda: None):
        """The worlds of every frame of a flight; Link's actor stands upright and looks where he flies, as in the game."""
        self.begin()
        worlds, behind = [], None
        for o, f in frames:
            flat = np.array([f["fwd"][0], 0, f["fwd"][2]])
            z = flat / max(np.linalg.norm(flat), 1e-6)
            f["root"] = np.stack([np.cross([0, 1, 0], z), [0, 1, 0], z, f["pos"]], 1)
            behind = z if behind is None else behind + (z - behind) * .05                  # a camera that follows him
            self.lib.look_camera(*(F(x) for x in f["pos"] - behind * 5 + [0, 2.2, 0]))
            worlds.append(self.step(o, root=f["root"]))
            each()
        return worlds

    # ---- what the game adds after the pose ----
    def finish(self, W):
        W = W.copy()
        L = self.m["local"]
        at = []
        for q in self.m["drivers"]:
            r = qmul(qconj(matq(W[q["base"]])), matq(W[q["bone"]]))
            at.append(bends(qmul(qconj(q["turn"]), r)))
        moved = []
        for q in self.m["driven"]:
            v = {k: s + sum(curve(c, at[d][a]) if a in ("h", "v", "roll") else 0 for d, a, c in more) for k, (s, more) in q["curves"].items()}
            n = math.hypot(v["h"], v["v"])
            r = qmul(about((0, v["h"], v["v"]), n) if n > 1e-9 else (0, 0, 0, 1), about((1, 0, 0), v["roll"]))
            W[q["bone"]] = join(W[q["base"]], np.concatenate([qmat(qmul(q["turn"], r)), (np.array(q["at"]) + [v["tx"], v["ty"], v["tz"]])[:, None]], 1))
            moved.append(q["bone"])
        # the skirt isn't simulated: it turns along with the thighs, each strip with the nearer one
        side = {s: qmul(matq(W[self.ix["Leg_1_" + s]]), qconj(matq(self.rest[self.ix["Leg_1_" + s]]))) for s in "LR"}
        waist = qmul(matq(W[self.ix["Waist"]]), qconj(matq(self.rest[self.ix["Waist"]])))
        for i, b in enumerate(self.names):
            if b.startswith(("Ph_Skirt_1_", "Ph_SkirtAdult_1_")):
                x = self.rest[i][0, 3]
                w = np.clip(.5 + x / (.16 * self.hip / .58), 0, 1)
                l, r = side["L"], side["R"]
                leg = l * w + r * (1 - w) * (1 if np.dot(l, r) >= 0 else -1)
                leg = leg / np.linalg.norm(leg)
                q = waist * .2 + leg * .8 * (1 if np.dot(waist, leg) >= 0 else -1)
                W[i, :, :3] = qmat(qmul(q / np.linalg.norm(q), matq(self.rest[i])))
                moved.append(i)
        fixed, todo = set(moved), [c for i in moved for c in self.children[i]]
        while todo:
            i = todo.pop()
            if i not in fixed:
                W[i] = join(W[self.parent[i]], L[i])
            todo += self.children[i]
        return W

    # ---- the model ----
    def prepare(self):
        out = []
        skip = ("EyeShadow", "Eyelashe", "Eye_Outer", "AlphaMask", "Eyeshadow", "SoftEdge")
        for m, place in ((self.m, None), *((c, k) for k, c in self.m["carried"].items())):
            if place:
                w = []
                for i, p in enumerate(m["parent"]):
                    w.append(m["local"][i] if p < 0 else join(w[p], m["local"][i]))
                w = np.array(w)
            for s in m["shapes"]:
                if any(k in s["material"] or k in s["name"] for k in skip):
                    continue
                n = len(s["p"])
                if s["skin"]:
                    index, weight = s["index"], s["weight"]
                else:
                    index, weight = np.full((n, 1), -1), np.ones((n, 1))
                smooth = len(m["inverse"])
                pic = next((self.m["pictures"][t] for t in s["textures"] if t in self.m["pictures"]), None)
                tint, k = (1, 1, 1), s["material"] + s["name"]
                if pic is None:
                    tint = (.62, .40, .13) if "Hair" in k else (.8, .55, .4) if "Hand" in k or "Skin" in k else (.75, .85, .95) if "Eye_Inner" in k else (.5, .5, .5)
                if "Hair" in k:
                    pic, tint = None, (.62, .40, .13)               # its picture is black where it should be see-through
                if "Eyebrow" in k:
                    pic, tint = None, (.4, .25, .1)
                out.append(dict(name=s["name"], place=place, model=m, worlds=w if place else None, smooth=smooth, index=index.astype("i4"), weight=weight.astype("f4"), p=s["p"].astype("f4"), n=s["n"].astype("f4"),
                                u=s["u"].astype("f4").copy(), t=[q.astype("i4") for q in s["lods"]], bone=s["bone"], pic=pic, tint=np.array(tint, "f4")))
        return out

    def skinned(self, W, only=None):
        """[(mesh, places, normals)] for finished worlds"""
        res = []
        for m in self.meshes:
            if only and not only(m):
                continue
            w = W if m["place"] is None else join(join(W[self.ix["Pod_A"]], ON_BACK[m["place"]] * [1, 1, 1, self.hip]), m["worlds"])
            slots = m["model"]["slots"]
            if len(slots):
                mats = w[slots].copy()
                k = m["smooth"]
                if m["weight"].shape[1] > 1 or m["model"] is self.m and m["index"].max() < k:
                    mats[:k] = join(mats[:k], m["model"]["inverse"])
                mats = np.concatenate([mats, w[m["bone"]][None]])
            else:
                mats = w[m["bone"]][None]
            index = np.where(m["index"] < 0, len(mats) - 1, m["index"]).astype("i4")
            p, n = np.zeros_like(m["p"]), np.zeros_like(m["p"])
            self.lib.skin(len(p), index.shape[1], ip(index), fp(m["weight"]), fp(mats.astype("f4").copy()), fp(m["p"]), fp(m["n"]), fp(p), fp(n))
            res.append((m, p, n))
        return res

    # ---- a picture ----
    def picture(self, W, view=0., size=(420, 520), web=None, both=False, middle=None, span=None, pitch=0., ground=None, detail=1, facing=(0, 0, 1), back=(.80, .86, .90), over=2, finished=False):
        """W: worlds; view: degrees round him (0 = from the front); web: where the strand ends; ground: height of a floor to draw"""
        from PIL import Image
        if not finished:
            W = self.finish(W)
        w, h = size[0] * over, size[1] * over
        middle = np.array(middle if middle is not None else W[self.ix["Skl_Root"], :, 3] + [0, .32 * self.hip, 0])
        span = span or 3.0 * self.hip                       # metres from top to bottom
        yaw = math.atan2(facing[0], facing[2]) + math.radians(view)
        cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
        z = np.array([math.sin(yaw) * cp, sp, math.cos(yaw) * cp])                       # from him to the camera
        x = np.cross([0, 1, 0], z)
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        far = span * 3.2
        eye, focal = middle + z * far, h / span * far
        cam = np.stack([x, y, z])

        def flat(p):
            q = (np.asarray(p, float) - eye) @ cam.T
            d = np.maximum(-q[:, 2], 1e-3)
            return np.stack([w / 2 + q[:, 0] / d * focal, h / 2 - q[:, 1] / d * focal, -q[:, 2]], 1).astype("f4")
        rgb, depth = np.zeros((h, w, 3), "f4"), np.full((h, w), 1e9, "f4")
        rgb[:] = np.linspace(1.04, .80, h)[:, None, None] * np.array(back)
        light = (x * -.45 + y * .55 + z * .75).astype("f4")
        light /= np.linalg.norm(light)
        up = np.array([0, 1, 0], "f4")

        def put(p, n, t, u=None, pic=None, tint=(1, 1, 1), glow=0.):
            t = np.ascontiguousarray(t, "i4")
            self.lib.draw(w, h, fp(rgb), fp(depth), len(t), ip(t), fp(flat(p)), fp(np.ascontiguousarray(n, "f4")), fp(u) if u is not None else None,
                          np.ascontiguousarray(pic).ctypes.data_as(ctypes.c_void_p) if pic is not None else None, pic.shape[1] if pic is not None else 0, pic.shape[0] if pic is not None else 0, fp(np.array(tint, "f4")), fp(light), fp(up), F(glow))

        def tube(a, b, r, tint, glow):
            a, b = np.array(a, float), np.array(b, float)
            d = (b - a) / np.linalg.norm(b - a)
            s = np.cross(d, [0.3, .2, .9])
            s /= np.linalg.norm(s)
            c = np.cross(d, s)
            ring = np.array([math.cos(k * math.pi / 4) * s + math.sin(k * math.pi / 4) * c for k in range(8)])
            t = [q for k in range(8) for q in ((k, (k + 1) % 8, k + 8), ((k + 1) % 8, (k + 1) % 8 + 8, k + 8))]
            put(np.concatenate([a + ring * r, b + ring * r]), np.concatenate([ring, ring]), np.array(t), tint=tint, glow=glow)
        if ground is not None:
            g = span
            c = np.array([middle[0], ground, middle[2]])
            q = np.array([c + [i * g, 0, k * g] for i in (-1, 1) for k in (-1, 1)])
            put(q, np.tile([0, 1, 0], (4, 1)), [[0, 1, 2], [1, 3, 2]], tint=(.42, .50, .38), glow=.6)
        for m, p, n in self.skinned(W):
            put(p, n, m["t"][min(detail, len(m["t"]) - 1)], m["u"], m["pic"], m["tint"])
        if web is not None:
            hands = self.hands_of(W)
            start = hands.mean(0) if both else hands[0]
            to = np.array(web, float)
            far_ = np.linalg.norm(to - start)
            tube(start, start + (to - start) / far_ * min(far_, span * 1.5), .0055 * span / 1.75, (.98, .98, 1), .75)
        px = np.clip(rgb, 0, 1) ** (1 / 2.0)
        return Image.fromarray((px * 255).astype("u1")).resize(size, Image.LANCZOS)

    def hands_of(self, W):
        """anim.c's web_anim_hand from finished worlds: right, left"""
        r = []
        for b, k in (("Wrist_R", -.06), ("Wrist_L", .06)):
            m = W[self.ix[b]]
            r.append(m[:, 3] + m[:, 0] * k * self.hip)
        return np.array(r)


# ---------------------------------------------------------------- sheets
WEB_CLIPS = [n for n in NAMES if n[0] in "ab" and n[1] in "12345" or n in ("up1", "up2", "down1", "down2", "castskid", "low", "hang") or n[:2] in ("gl", "gr")]
GROUND = [n for n in NAMES if n[:2] in ("m_", "f_") or n == "castskid"]


def two_hands(clip): return not MINIMAL and (clip[0] == "b" or clip in ("up2", "down2", "hang"))


def web_for(link, clip):
    """Where the strand goes in a still picture: along his own up, as the body leans with it; ahead and up while he is thrown or slides"""
    if clip not in WEB_CLIPS:
        return None
    way = {"castskid": (0, .75, .65), "down1": (0, -.1, 1), "down2": (0, -.1, 1), "up1": (.1, .9, .4), "up2": (.1, .9, .4), "low": (0, .8, .6)}.get(clip, (0, 1, 0))
    if clip[:2] in ("gl", "gr"):
        way = ((.5 if clip[1] == "l" else -.5), .85, .1)
    return np.array([0, link.hip * 1.5, 0]) + np.array(way) / np.linalg.norm(way) * 20


def still(link, clip, time, **kw):
    web = web_for(link, clip)
    return link.settle(clip, time, web=web, hand=int(two_hands(clip))), web


def sheet(link, clips, out, times=(0, .25, .5, .75), views=("front", "quarter", "side", "back"), size=(230, 290)):
    """One row a clip: `times` (parts of its length) from the first view, then the middle one from the others."""
    from PIL import Image, ImageDraw
    cells = [(t, views[0]) for t in times] + [(.5, v) for v in views[1:]]
    img = Image.new("RGB", (size[0] * len(cells), (size[1] + 16) * len(clips)), "white")
    d = ImageDraw.Draw(img)
    jobs = []
    for r, clip in enumerate(clips):
        seconds = CLIPS[NAMES.index(clip)][1]
        for c, (t, view) in enumerate(cells):
            W, web = still(link, clip, seconds * t)
            jobs.append((r, c, clip, t, view, W, web))

    def one(j):
        r, c, clip, t, view, W, web = j
        return j, link.picture(W, VIEWS[view], size, web, two_hands(clip), ground=0. if clip in GROUND else None, detail=1)
    with ThreadPoolExecutor(3) as pool:
        for (r, c, clip, t, view, _, _), im in pool.map(one, jobs):
            img.paste(im, (c * size[0], r * (size[1] + 16) + 16))
            d.text((c * size[0] + 4, r * (size[1] + 16) + 2), f"{link.age} {clip} {t * CLIPS[NAMES.index(clip)][1]:.2f}s {view}", fill=(0, 0, 0))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def strip(link, which, start, seconds, out, every=2, size=(200, 270), view=("side", "back")):
    from PIL import Image, ImageDraw
    frames = link.flight(which)
    worlds = link.play(frames)
    pick = [k for k in range(round(start * 60), round((start + seconds) * 60), every) if k < len(frames)]
    img = Image.new("RGB", (size[0] * len(pick), (size[1] + 16) * len(view)), "white")
    d = ImageDraw.Draw(img)

    def one(j):
        r, c, k = j
        f = frames[k][1]
        return j, link.picture(worlds[k], VIEWS[view[r]], size, f["web"], f["hand"] == 1 or bool(f["clip"]) and two_hands(f["clip"]), facing=(f["root"][0, 2], 0, f["root"][2, 2]))
    with ThreadPoolExecutor(8) as pool:
        for (r, c, k), im in pool.map(one, [(r, c, k) for r in range(len(view)) for c, k in enumerate(pick)]):
            img.paste(im, (c * size[0], r * (size[1] + 16) + 16))
            d.text((c * size[0] + 4, r * (size[1] + 16) + 2), f"{k / 60:.2f}s {frames[k][1]['clip']} {view[r]}", fill=(0, 0, 0))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def glance(link, clip, out, angles=(180, 140, 90, 20), every=8, frames=150, size=(210, 260), closer=1.9):
    """The look at the camera, seen by that camera: a row for each place of it (degrees round him, 0 = in front)."""
    from PIL import Image, ImageDraw
    pick = range(6, frames, every)
    img = Image.new("RGB", (size[0] * len(pick), (size[1] + 16) * len(angles)), "white")
    d, jobs = ImageDraw.Draw(img), []
    for r, a in enumerate(angles):
        link.settle(clip, 0, web=web_for(link, clip), hand=int(two_hands(clip)))
        eye = np.array([math.sin(math.radians(a)) * 4, 2.2, math.cos(math.radians(a)) * 4])
        link.lib.look_camera(*(F(x) for x in eye))
        for k in range(frames):
            W = link.step(link.out(clip, k / 60, web=web_for(link, clip), hand=int(two_hands(clip))))
            if k in pick:
                jobs.append((r, pick.index(k), k, a, W))

    def one(j):
        r, c, k, a, W = j
        return j, link.picture(W, a, size, web_for(link, clip), two_hands(clip), pitch=12, span=closer * link.hip, middle=W[link.ix["Spine_2"], :, 3] + [0, .18 * link.hip, 0])
    with ThreadPoolExecutor(8) as pool:
        for (r, c, k, a, _), im in pool.map(one, jobs):
            img.paste(im, (c * size[0], r * (size[1] + 16) + 16))
            d.text((c * size[0] + 4, r * (size[1] + 16) + 2), f"{link.age} {clip} {k / 60:.2f}s camera at {a}", fill=(0, 0, 0))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def groups():
    g = {"one-hand": [n for n in NAMES if n[0] == "a" and n[1] in "12345"], "two-hands": [n for n in NAMES if n[0] == "b"], "throw-low-hang": ["up1", "down1", "up2", "down2", "castskid", "equip", "low", "hang"],
         "ground": [n for n in NAMES if n[:2] in ("gl", "gr")], "release": [n for n in NAMES if n[0] == "r"], "air": ["fallinto", "fallloop", "freefall", "wall"], "skid": [n for n in NAMES if n[:2] in ("m_", "f_")]}
    return g


def sheet_job(j):
    romfs, work, age, lib, clips, out = j
    return sheet(Link(romfs, work, age, ctypes.CDLL(lib)), clips, out)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("romfs"), p.add_argument("work", type=Path), p.add_argument("what"), p.add_argument("more", nargs="*"), p.add_argument("--src", default=str(MOD / "src")), p.add_argument("--name", default="now"), p.add_argument("--minimal", action="store_true")
    a = p.parse_args()
    minimal(a.minimal)
    romfs, work, what, more = a.romfs, a.work, a.what, a.more
    folder, cache = work / ("pictures-" + a.name), work / ("cache-" + a.name)
    if what == "sheet":                                     # more: ages, groups or clips
        lib = cache / ("look.dll" if sys.platform == "win32" else "look.so")
        build(cache, a.src)
        jobs = []
        for age in AGES:
            Link(romfs, work, age, ctypes.CDLL(str(lib)))    # the cache is made once, here
            for name, clips in groups().items():
                clips = [c for c in clips if not set(more) - set(AGES) or c in more or name in more]
                if clips and (not set(more) & set(AGES) or age in more):
                    jobs.append((romfs, work, age, str(lib), clips, folder / f"{age}-{name}.png"))
        with ProcessPoolExecutor(6) as pool:
            for f in pool.map(sheet_job, jobs):
                print(f, flush=True)
    elif what == "strip":
        link = Link(romfs, work, more[3] if len(more) > 3 else "child", build(cache, a.src))
        print(strip(link, int(more[0]), float(more[1]), float(more[2]), folder / f"{link.age}-flight{more[0]}-{more[1]}s.png"))
    elif what == "glance":                                  # more: age, clip
        link = Link(romfs, work, more[0], build(cache, a.src))
        print(glance(link, more[1], folder / f"{more[0]}-glance-{more[1]}.png"))
    elif what == "one":
        link = Link(romfs, work, more[0], build(cache, a.src))
        W, web = still(link, more[1], float(more[2]))
        link.picture(W, VIEWS[more[3]], (900, 1100), web, two_hands(more[1]), detail=0).save(more[4])


if __name__ == "__main__":
    main()
