#!/usr/bin/env python3
"""Make the forest course's own models and textures: a hard obstacle course for swinging, from tree to tree.

    python3 maps/forest/make.py            writes maps/forest/made/*, which maps/forest.toml uses

Everything is computed here, from formulas and seeded noise: no game files, no downloads. Same output every run. The shapes and the
noise come from the island's maker (maps/island/make.py). tests/test_course.py flies the course with the mod's own code:
change a number in COURSE, run this, then that. Needs: pip install numpy pillow

Metres; (0, 0, 0) is the ground under Link where he arrives, -z is ahead of him, y is up.
"""
import importlib.util
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "made"
spec = importlib.util.spec_from_file_location("island_make", HERE.parent / "island" / "make.py")
kit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kit)
kit.OUT = OUT
UP, smooth = kit.UP, kit.smooth
rng = np.random.default_rng(20261223)

# ---------------------------------------------------------------- the course: every number the flying depends on

KNOT = 1.4                                  # radius of an orange knot, the thing to shoot at
LOW, HIGH = np.array([-28.0, -196.0]), np.array([190.0, 18.0])   # x, z: the foot of the cliffs
RIM = 46.0                                  # how high the cliffs are
WALL_Z = (-98.0, -40.0)                     # the plain part of the east cliff
KING, KING_R = np.array([95.0, -78.0]), 5.0
HILL, HILL_TOP, HILL_R = np.array([40.0, -100.0]), 8.0, 25.0     # a landing slope of about 20 degrees

# platforms: name -> x, top, z, radius, the kind of tree it stands on, and where its ramp reaches it (degrees; None = no ramp)
PLATFORMS = {
    "A": (0, 3.0, -14, 4.0, "oak", 90), "B": (0, 4.0, -42, 4.0, "oak", 180), "C": (0, 5.0, -71, 3.6, "oak", 180),
    "D": (0, 7.0, -170, 3.2, "redwood", 180), "E": (64, 8.0, -167, 3.2, "violet", 90),
    "F": (86, 9.0, -163, 1.8, "birch", None), "F2": (102, 9.6, -161, 1.8, "birch", 90), "G": (135, 11.0, -160, 1.6, "birch", None),
    "H": (171, 9.0, -154, 2.2, "root", 0), "I": (170, 3.5, -108, 2.4, "root", 180),
    "J": (187.6, 14.0, -58, 1.5, None, None), "K": (KING[0] + 8.2, 16.0, KING[1] + 1, 1.7, None, None),
    "FINISH": (KING[0] - 8.4, 31.0, KING[1], 4.2, None, None),
}
# knots: name -> x, y, z, the kind of tree, and where its trunk stands (x, z)
KNOTS = {
    "a1": (1.0, 19.0, -28, "oak", (10, -30)), "b1": (-1.0, 20.0, -57, "oak", (-11, -55)),
    "c1": (0, 24.0, -89, "redwood", (-12, -91)), "c2": (0, 25.0, -121, "redwood", (12, -124)), "c3": (0, 25.0, -151, "redwood", (-12, -150)),
    "d1": (15, 25.0, -182, "violet", (6, -190)), "d2": (43, 25.0, -176, "violet", (46, -187)),
    "e1": (73.5, 23.0, -164, "birch", (74, -174)), "f1": (117.5, 26.0, -161, "birch", (117, -172)), "g1": (151, 29.0, -158, "birch", (150, -170)),
    "h1": (170, 23.5, -129.5, None, None), "i1": (178, 26.0, -80, "root", (172, -70)),
    "j1": (160, 34.0, -62, "redwood", (158, -51)), "j2": (127, 37.0, -70, "king", None),
    "k1": (64, 45.0, -72, "king", None), "x1": (0, 17.0, 0, "oak", (-10, 0)),
}
# on foot from F to F2: two mushrooms (x, top, z, radius), then a narrow beam (from, to). The gaps are half a metre, each step a bit lower: the game
# lets him drop there, he doesn't jump
HOPS = [(89.5, 8.75, -162.5, 1.2), (92.3, 8.5, -162.0, 1.1)]
BEAM = [(93.8, 8.3, -161.7), (100.6, 9.6, -161)]
# legs: name, from, knots, to, how hard; `to` is a platform or (x, y, z, radius)
LEGS = [
    ("1a Sprout Grove", "A", ["a1"], "B"), ("1b Sprout Grove", "B", ["b1"], "C"),
    ("2 Redwood Run", "C", ["c1", "c2", "c3"], "D"), ("3 The Elbow", "D", ["d1", "d2"], "E"),
    ("4a Goldcrown", "E", ["e1"], "F"), ("4b Goldcrown", "F2", ["f1"], "G"), ("4c Needle's Eye", "G", ["g1"], "H"),
    ("5 Rootgate", "H", ["h1"], "I"), ("6 Slate Wall", "I", ["i1"], "J"), ("7a King's Clearing", "J", ["j1", "j2"], "K"),
    ("7b The Long Drop", "FINISH", ["k1"], (40.0, 0.0, -66.0, 6.0)), ("0 Way out", "A", ["x1"], (0.0, 0.0, 8.0, 6.0)),
]
EYE = (151.5, 16.0, -158.0, 5.2)            # x, y, z of the hole's middle and its radius
ZONES = ("Oak", "Red", "Violet", "Gold", "Root", "King")


def zone(x, z):
    """Which section a spot belongs to: it decides the ground and the filling trees."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    return np.select([(x < 34) & (z > -79), (x < 34) & (z > -158), (x < 70) & (z <= -140), (z <= -134) & (x < 154), (x >= 148) & (z < -92)], range(5), 5)


def height(x, z):
    x, z = np.asarray(x, float), np.asarray(z, float)
    p = kit.flat3(x, z)
    y = 0.45 * kit.big(p * 0.7) + 0.18 * kit.mid(p)
    flat = 1 - smooth(9, 18, np.hypot(x, z - 3))                                     # arrival and way out
    flat = np.maximum(flat, 1 - smooth(7, 13, np.hypot(x - 40, z + 66)))             # the landing circle
    flat = np.maximum(flat, 1 - smooth(9, 14, np.hypot(x - KING[0], z - KING[1])))
    d = np.hypot(x - HILL[0], z - HILL[1])
    return y * (1 - flat) * smooth(HILL_R - 4, HILL_R + 4, d) + HILL_TOP * np.clip(1 - np.maximum(d - 3, 0) / (HILL_R - 3), 0, 1)


# ---------------------------------------------------------------- shapes

def limb(line, radii, sides=10, lobes=0, depth=0.0, twist=0.0, stretch=2.4):
    """A round beam along points; `lobes` ridges of `depth` run along it and turn by `twist`; the radii are spread along the line.
    Closed at the far end."""
    p = np.array(line, float)
    r = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(radii)), radii)
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    ref = np.array([0.31, 0.2, 0.93]) if abs(d[0][1]) > 0.5 else np.array([0.05, 1.0, 0.02])
    side = np.cross(d, ref)
    side /= np.linalg.norm(side, axis=1)[:, None]
    other = np.cross(d, side)
    a = np.arange(sides + 1) * 2 * np.pi / sides
    s = np.linspace(0, 1, len(p))[:, None]
    rr = r[:, None] * (1 + depth * np.cos(lobes * a[None] + twist * s))
    v = p[:, None] + rr[..., None] * (np.cos(a)[:, None] * side[:, None] + np.sin(a)[:, None] * other[:, None])
    t = kit.grid(len(p), sides + 1)[:, [0, 2, 1]]
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    around = max(round(2 * np.pi * r.max() / stretch), 1)
    uv = np.stack(np.broadcast_arrays(np.arange(sides + 1) / sides * around, along[:, None] / stretch), -1)
    v, uv = v.reshape(-1, 3), uv.reshape(-1, 2)[t]
    tip, row = len(v), (len(p) - 1) * (sides + 1)
    v = np.concatenate([v, p[-1:] + d[-1:] * 0.15 * r[-1]])
    fan = np.array([(row + k, row + k + 1, tip) for k in range(sides)])
    return v, np.concatenate([t, fan]), np.concatenate([uv, np.tile([[0, 0], [0.4, 0], [0.2, 0.2]], (sides, 1, 1))])


def curve(points, n=9):
    """A smooth line through a few points (Catmull-Rom)."""
    p = np.array(points, float)
    p = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    out = []
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, n, endpoint=i == len(p) - 3):
            out.append(0.5 * (2 * p[i] + (p[i + 1] - p[i - 1]) * t + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t ** 2
                              + (3 * p[i] - p[i - 1] - 3 * p[i + 1] + p[i + 2]) * t ** 3))
    return np.array(out)


def crown(looks, kind, at, size, blobs, flat=0.7):
    """A cloud of leaf balls. Only for looks: webs, Link and the camera go through."""
    v0, t0 = kit.ball(2)
    for k in range(blobs):
        a, f = k * 2.4 + at[0], np.sqrt((k + 0.4) / blobs)
        c = np.array(at) + [np.cos(a) * f * size, (1 - f) * size * 0.55 + rng.uniform(-0.1, 0.15) * size, np.sin(a) * f * size]
        r = size * rng.uniform(0.42, 0.6)
        v = v0 * [1, flat, 1] * (r * (1 + 0.16 * kit.fine(v0 * 1.4 + c)))[:, None] + c
        looks.add("leaf" + kind, v, t0, scale=3.5, crease=80)


STYLE = {   # bark, leaves, radius at the foot, height, ridges
    "oak": ("barkOak", "Oak", 1.5, 30, 5), "redwood": ("barkRed", "Red", 2.6, 50, 9), "violet": ("barkViolet", "Violet", 1.9, 31, 3),
    "birch": ("barkGold", "Gold", 1.1, 34, 4), "root": ("barkRoot", "Root", 1.8, 32, 5), "king": ("barkKing", "King", KING_R, 58, 9)}


def tree(solid, looks, kind, x, z, size=1.0, reach=(), full=True):
    """One tree of its section's kind. `reach`: knots its branches have to carry. No two are alike: lean, bends and crown differ."""
    bark, leaf, r0, tall, ridges = STYLE[kind]
    y, r0 = float(height(x, z)), r0 * size
    tall = max(tall * size * rng.uniform(0.92, 1.1), max((k[1] + 5 for k in reach), default=0))
    n = 13 if kind in ("violet", "redwood") else 10
    s = np.linspace(0, 1, n)
    lean, turn = rng.uniform(0, 6.28), rng.choice([-1, 1])
    bend = {"oak": 0.05, "redwood": 0.006, "violet": 0.0, "birch": 0.07, "root": 0.03}[kind] * tall
    line = np.array([x, y - 0.8, z]) + s[:, None] * [0, tall + 0.8, 0] + (s ** 2)[:, None] * np.array([np.cos(lean), 0, np.sin(lean)]) * bend
    if kind == "violet":                                                       # a corkscrew
        line += np.stack([np.cos(s * 9 * turn + lean), 0 * s, np.sin(s * 9 * turn + lean)], -1) * (1.5 * size * np.sin(np.pi * s) ** 0.7)[:, None]
    r = r0 * (1 - (0.72 if kind != "redwood" else 0.8) * s) + r0 * 0.75 * np.exp(-s * tall / 1.6)
    solid.add(bark, *limb(line, r, 12 if full else 8, ridges if full else 0, 0.1 if kind != "violet" else 0.2, 7.0 * turn if kind == "violet" else 0.6), crease=75)
    on = lambda h: np.array([np.interp(h, line[:, 1], line[:, k]) for k in range(3)])   # noqa: E731
    if kind == "root" and full:                                                # stilt roots to walk under
        for k in range(5):
            a = lean + k * 1.257
            q = on(y + 6.5)
            e = np.array([x + np.cos(a) * 5.2 * size, 0, z + np.sin(a) * 5.2 * size])
            e[1] = height(e[0], e[2]) - 0.6
            mid = (q + e) / 2 + [np.cos(a) * 1.3, 1.6, np.sin(a) * 1.3]
            solid.add(bark, *limb(curve([q, mid, e], 5), np.linspace(0.75, 0.45, 9) * size, 7), crease=75)
    for k in reach:                                                            # the branch over the route, with its knot
        end = np.array(k[:3], float) + UP * (KNOT + 0.1)
        q = on(max(k[1] - 2.5, y + 6))
        out = (end - q) * [1, 0, 1]
        mid = q + out * 0.55 + UP * (end[1] - q[1] + 2.2)
        solid.add(bark, *limb(curve([q, mid, end + UP * 0.6, end - UP * 0.6], 5), np.linspace(0.95, 0.42, 13) * max(size, 0.9), 8), crease=75)
        knot(solid, k[:3])
        crown(looks, leaf, mid + UP * 2.4, 2.8, 4)
    top = line[-1]
    if kind == "redwood":
        for k in range(6 if full else 4):
            f = k / (5 if full else 3)
            h, w = y + tall * (0.66 + 0.36 * f), (6.4 - 4.8 * f) * size
            v, t, uv = kit.lathe([(0.0, -0.4), (w, -1.5), (w * 0.8, 0.0), (0.3, 2.9 * size), (0.0, 3.0 * size)], 11, k * 0.7)
            v *= (1 + 0.13 * kit.fine(v + h))[:, None]
            looks.add("leafRed", v, kit.outward(v, t), scale=3.5, crease=60, at=on(min(h, line[-1, 1])) * [1, 0, 1] + [0, h, 0])
        return
    for k in range((4 if kind != "birch" else 5) if full else 2):              # its own branches, up in the crown
        a = lean + 1 + k * 2.2
        q = on(y + tall * (0.66 + 0.07 * k))
        e = q + np.array([np.cos(a), 0.55, np.sin(a)]) * (6.0 if kind != "birch" else 4.2) * size * rng.uniform(0.8, 1.15)
        looks.add(bark, *limb(curve([q, (q + e) / 2 - UP * 0.4, e], 4), np.linspace(0.5, 0.2, 7) * size, 6), crease=75)
        crown(looks, leaf, e + UP * 0.8, 3.0 * size, 4 if full else 2)
    crown(looks, leaf, top, 4.2 * size, 7 if full else 4)


def knot(solid, at):
    v, t = kit.ball(2)
    v = v * (1 + 0.07 * kit.fine(v * 2 + np.array(at)))[:, None] * KNOT
    solid.add("knot", v, t, scale=1.6, crease=60, at=at)


def disc(solid, bark, x, y, z, r, thick=0.9):
    """A cut slice of trunk to stand on: level top at y."""
    v, t, uv = kit.lathe([(r * 0.45, -thick * 1.7), (r * 0.94, -thick * 0.6), (r, -0.14), (r - 0.12, 0.0)], 20)
    solid.add(bark, v, t, uv, crease=35, at=(x, y, z))
    v, t, uv = kit.lathe([(r - 0.12, 0.0), (0.0, 0.0)], 20)
    solid.add("cut", v, t, v[t][..., [0, 2]] / (2 * r) + 0.5, crease=35, at=(x, y, z))


def ramp(solid, bark, x, z, r, top, end, slope=22.0, wide=1.8):
    """A ramp that winds up around a platform to its edge, reaching it at the angle `end` (degrees, 0 = +x, 90 = +z)."""
    mid = r + wide / 2
    low = float(height(x, z)) - 0.5
    turn = (top - low) / (np.tan(np.radians(slope)) * mid)
    n = int(np.ceil(turn / np.radians(14))) + 1
    f = np.linspace(0, 1, n)
    a, y = np.radians(end) - turn * (1 - f), low + (top - low) * f
    inner = r * 0.62 + (r * 0.38 - 0.25) * smooth(top - 3.4, top - 2.5, y)       # grown onto the trunk where there is headroom: no slit to fall into
    v = np.stack([np.stack([q * np.cos(a), y + h, q * np.sin(a)], -1) for q, h in ((inner, 0), (r + wide, 0), (r + wide, -0.5), (inner, -0.5))], 1)
    t = []
    for k in range(n - 1):
        for q in range(4):
            i, j = 4 * k + q, 4 * k + (q + 1) % 4
            t += [(i, i + 4, j), (j, i + 4, j + 4)]
    e = 4 * (n - 1)
    t += [(0, 1, 2), (0, 2, 3), (e, e + 2, e + 1), (e, e + 3, e + 2)]
    solid.add("plank", v.reshape(-1, 3), t, scale=1.8, crease=25, at=(x, 0, z))
    for k in range(3, n - 1, 4):                                               # what holds it
        if y[k] > low + 2.2:
            d = np.array([np.cos(a[k]), 0, np.sin(a[k])])
            solid.add(bark, *limb([d * 0.3 + UP * (y[k] - 1.9), d * (r + wide * 0.8) + UP * (y[k] - 0.55)], [0.3, 0.2], 6), crease=75, at=(x, 0, z))


def beam(solid, a, b, wide):
    """A fallen trunk with a flat walked-on top, from a to b."""
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    side = np.cross(d, UP)
    side /= np.linalg.norm(side)
    ring = [(-0.5, 0.0), (0.5, 0.0), (0.62, -0.3), (0.35, -0.75), (-0.35, -0.75), (-0.62, -0.3)]
    v = np.array([p + side * u * wide + UP * h * wide for p in (a, b) for u, h in ring])
    t = [q for k in range(6) for q in ((k, k + 6, (k + 1) % 6), ((k + 1) % 6, k + 6, (k + 1) % 6 + 6))]
    t += [(0, k, k + 1) for k in range(1, 5)] + [(6, k + 7, k + 6) for k in range(1, 5)]
    solid.add("barkGold", v, kit.outward(v, t), scale=1.8, crease=50)


def mushroom(solid, x, y, z, r):
    """A flat-topped giant mushroom to hop on."""
    g = float(height(x, z))
    solid.add("barkKing", *limb([(x, g - 0.5, z), (x + 0.2, (g + y) / 2, z), (x, y - 0.3, z)], [0.65, 0.4, 0.5], 9), crease=75)
    v, t, uv = kit.lathe([(0.4, -0.75), (r, -0.5), (r * 1.04, -0.22), (r * 0.9, 0.0), (0.0, 0.0)], 14)
    solid.add("cap", v, t, scale=1.5, crease=45, at=(x, y, z))


# ---------------------------------------------------------------- the big pieces

def ground(solid):
    x, z = np.arange(LOW[0] - 6, HIGH[0] + 7, 2.8), np.arange(LOW[1] - 6, HIGH[1] + 7, 2.8)
    zz, xx = np.meshgrid(z, x, indexing="ij")
    v = np.stack([xx, height(xx, zz), zz], -1).reshape(-1, 3)
    t = kit.grid(len(z), len(x))
    mid = v[t].mean(1)
    which = zone(mid[:, 0] + 2.2 * kit.mid(mid), mid[:, 2] + 2.2 * kit.mid(mid + 50))
    for k, name in enumerate(ZONES):
        solid.add("ground" + name, v, t[which == k], scale=4.5, crease=60)


def cliffs(solid, unseen):
    """Rock all around, climbing to a rim with a ledge behind it; an unseen fence stands at the back of the ledge."""
    c, half, R = (LOW + HIGH) / 2, (HIGH - LOW) / 2, 24.0
    walls = []
    for k, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):        # corner arcs, joined by straight runs
        for a in np.linspace(0, np.pi / 2, 7) + k * np.pi / 2:
            walls.append((c + [sx * (half[0] - R), sz * (half[1] - R)] + R * np.array([np.cos(a), np.sin(a)]), (np.cos(a), np.sin(a))))
    pts, outs = [], []
    for (p, o), (q, w) in zip(walls, walls[1:] + walls[:1]):
        n = max(int(np.linalg.norm(q - p) / 5.5), 1)
        for f in np.arange(n) / n:
            pts.append(p + (q - p) * f)
            outs.append(np.array(o) * (1 - f) + np.array(w) * f)
    p, o = np.array(pts), np.array(outs)
    n = len(p)
    plain = (p[:, 0] > HIGH[0] - 0.5) & (p[:, 1] > WALL_Z[0] - 3) & (p[:, 1] < WALL_Z[1] + 34)
    rows = []
    for y in (-3, 4, 10, 17, 24, 31, 38, RIM):
        q = np.stack([p[:, 0], np.full(n, float(y)), p[:, 1]], -1)
        f = np.clip(y / 12, 0, 1)
        bulge = np.where(plain, 0.0, f * (2.6 * kit.big(q * 0.8) + 1.2 * kit.mid(q * 0.7)) - 1.5 * f)
        q[:, [0, 2]] += o * (np.clip(-bulge, -2.0, 6.0) + np.where(plain, 0, max(y, 0) * 0.05))[:, None]
        rows.append(q)
    back = rows[-1].copy()
    back[:, [0, 2]] += o * 6
    back[:, 1] += 1.0
    v = np.concatenate(rows + [back])
    t = kit.grid(len(rows) + 1, n, True)
    smoothed = plain[t % n].all(1) & (t.max(1) < len(rows) * n)                # the plain part is slate, up to the rim
    solid.add("rock", v, t[~smoothed][:, ::-1], scale=7.0, crease=38)
    solid.add("slate", v, t[smoothed][:, ::-1], scale=7.0, crease=38)
    foot, head = back - [0, 3, 0], back + [0, 34, 0]
    unseen.add("rock", np.concatenate([foot, head]), kit.grid(2, n, True)[:, ::-1], scale=8.0)


def slate(solid):
    """The ledge high on the plain wall, and the way up to it along the rock."""
    x, top, z, r = PLATFORMS["J"][:4]
    v, t = kit.block((x - r, top - 1.1, z - r), (HIGH[0] + 0.6, top, z + r))
    solid.add("slate", v, t, scale=2.6, crease=20)
    run = (top + 0.5) / np.tan(np.radians(22))
    a, b = z + r, z + r + run                                              # the ramp's high and low end
    x0, x1 = HIGH[0] - 2.2, HIGH[0] + 0.6
    v = np.array([(x, y, w) for w, y0, y1 in ((a, top - 1.1, top), (b, -1.6, -0.5)) for x in (x0, x1) for y in (y0, y1)])
    solid.add("slate", v, kit.outward(v, [q for a, b, c, d in ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (1, 3, 7, 5), (0, 2, 6, 4))
                                          for q in ((a, b, c), (a, c, d))]), scale=2.6, crease=20)


def king(solid, looks):
    """The giant: hollow foot to walk through, a ramp from the ledge up to the nest, branches with two knots."""
    x, z = KING
    h = np.r_[np.linspace(7.5, 30, 6), 38, 47, 56]
    r = np.interp(h, [7.5, 12, 30, 56], [KING_R * 1.05, KING_R * 0.95, KING_R * 0.85, 1.6])
    solid.add("barkKing", *limb(np.stack([0 * h + x, h, 0 * h + z], -1), r, 20, 9, 0.05, 0.8, 4.0), crease=75)
    a = np.arange(21) * 2 * np.pi / 20
    under = np.stack([x + KING_R * 1.0 * np.cos(a), 0 * a + 7.5, z + KING_R * 1.0 * np.sin(a)], -1)       # the hollow's ceiling
    solid.add("barkKing", np.concatenate([[[x, 8.6, z]], under]), [(0, k + 1, k + 2) for k in range(20)], scale=3.0, crease=75)
    for k in range(7):                                                         # seven roots carry it; the gaps are doors
        a = 0.45 + k * 2 * np.pi / 7
        d = np.array([np.cos(a), 0, np.sin(a)])
        line = curve([np.array([x, 10, z]) + d * 3.6, np.array([x, 4.5, z]) + d * 5.0, np.array([x, 1.0, z]) + d * 7.6, np.array([x, -1.0, z]) + d * 11], 4)
        solid.add("barkKing", *limb(line, np.linspace(1.5, 0.7, len(line)), 9, 3, 0.1), crease=75)
    px, top, pz, pr = PLATFORMS["K"][:4]
    disc(solid, "barkKing", px, top, pz, pr)
    solid.add("barkKing", *limb([(x + 3, top - 3.4, z + 0.5), (px, top - 1.2, pz)], [1.2, 0.8], 8), crease=75)
    fx, high, fz, fr = PLATFORMS["FINISH"][:4]
    start, end = np.arctan2(pz - z, px - x) + 0.02, np.pi - 0.44 + 2 * np.pi   # up around the trunk to the edge of the finish, one and a third turns
    n = int((end - start) / np.radians(9))
    ang, y = np.linspace(start, end, n), np.linspace(top - 0.05, high, n)
    inner = np.interp(y, [16, 31], [4.0, 3.6])
    v = np.stack([np.stack([x + q * np.cos(ang), y + dy, z + q * np.sin(ang)], -1) for q, dy in ((inner, 0), (inner + 3.2, 0), (inner + 3.2, -0.6), (inner, -0.6))], 1)
    t = [q for k in range(n - 1) for c in range(4) for i, j in ((4 * k + c, 4 * k + (c + 1) % 4),) for q in ((i, i + 4, j), (j, i + 4, j + 4))]
    e = 4 * (n - 1)
    solid.add("plank", v.reshape(-1, 3), t + [(0, 1, 2), (0, 2, 3), (e, e + 2, e + 1), (e, e + 3, e + 2)], scale=1.8, crease=25)
    disc(solid, "barkKing", fx, high, fz, fr, 1.2)
    solid.add("barkKing", *limb([(x - 2, high - 5.5, z), (fx, high - 1.6, fz)], [1.6, 1.1], 8), crease=75)
    knot(solid, (fx - 1.2, high + 1.5, fz + 3.4))                              # the finish: a golden ball to touch
    for name in ("j2", "k1"):
        k = np.array(KNOTS[name][:3], float)
        end = k + UP * (KNOT + 0.1)
        out = (k - [x, 0, z]) * [1, 0, 1]
        q = np.array([x, k[1] - 1.0, z]) + out / np.linalg.norm(out) * 2.0
        solid.add("barkKing", *limb(curve([q, q + out * 0.45 + UP * 4.5, end + UP * 0.7, end - UP * 0.6], 6), np.linspace(1.6, 0.5, 16), 10, 3, 0.08), crease=75)
        knot(solid, k)
        crown(looks, "King", q + out * 0.5 + UP * 8, 5.5, 7)
    for k in range(7):
        a = k * 2 * np.pi / 7 + 0.3
        q = np.array([x, 44 + 1.5 * (k % 3), z])
        e = q + np.array([np.cos(a), 0.45, np.sin(a)]) * 15
        looks.add("barkKing", *limb(curve([q, (q + e) / 2 - UP, e], 5), np.linspace(1.3, 0.5, 9), 8), crease=75)
        crown(looks, "King", e + UP * 1.5, 7.0, 8)
    crown(looks, "King", (x, 60, z), 10, 14)


def needle(solid):
    """A trunk that grew into a ring: the way leads through the hole."""
    x, y, z, r = EYE
    a = np.linspace(0, 2 * np.pi, 27)
    line = np.stack([0 * a + x, y + (r + 1.1) * np.sin(a), z + (r + 1.1) * np.cos(a)], -1)
    v, t, uv = limb(line, np.full(27, 1.1), 9, 3, 0.1, 6.28)
    solid.add("barkGold", v, t[:-9], uv[:-9], crease=75)
    for s in (-1, 1):
        solid.add("barkGold", *limb(curve([(x, y - 4, z + s * (r + 0.4)), (x + s, 5, z + s * (r + 1.4)), (x, -1, z + s * (r + 3))], 4), [0.9, 0.95, 1.0, 1.05, 1.1, 1.3, 1.6, 1.9], 9), crease=75)


def rootgate(solid, looks):
    """Two walls of roots across the way with low openings: swing under them. The knot sits on the front of the first."""
    x, _, z = KNOTS["h1"][:3]
    for k, (d, low, wide, top) in enumerate(((z + 2.4, 15.0, 9.0, 28.0), (z + 10.5, 18.0, 8.0, 26.0))):
        for s in (-1, 1):                                                      # legs
            solid.add("barkRoot", *limb(curve([(x + s * 3, top, d), (x + s * (wide + 1.0), low + 3, d), (x + s * (wide + 2.4), -1, d)], 5), np.linspace(1.5, 1.9, 9), 9, 4, 0.12), crease=75)
        for j, y in enumerate(np.arange(low + 1.2, top, 2.3)):                 # the woven middle
            w = np.interp(y, [low, top], [wide + 1.5, 4.0])
            solid.add("barkRoot", *limb(curve([(x - w, y + 0.8 * (j % 2), d), (x, y - 0.1, d + 0.3 * (-1) ** j), (x + w, y + 0.8 * ((j + 1) % 2), d)], 5), np.full(9, 1.3), 8, 3, 0.1, 3), crease=75)
        crown(looks, "Root", (x, top + 1.5, d), 5.0, 8)
    knot(solid, (x, KNOTS["h1"][1], z))


def elbow(solid, looks):
    """The fat twisted trunk in the inside of the corner."""
    s = np.linspace(0, 1, 13)
    x, z = 28.0, -164.0
    line = np.stack([x + 1.6 * np.cos(s * 7), -1 + 36 * s, z + 1.6 * np.sin(s * 7)], -1)
    solid.add("barkViolet", *limb(line, 5.4 - 2.6 * s + 2.2 * np.exp(-s * 14), 16, 4, 0.16, 8, 3.2), crease=75)
    crown(looks, "Violet", line[-1], 9, 14)


def props(solid, looks):
    for name, (x, top, z, r, kind, end) in PLATFORMS.items():
        if not kind:
            continue
        bark = STYLE[kind][0]
        g = float(height(x, z))
        disc(solid, bark, x, top, z, r)
        s = np.linspace(0, 1, 6)
        solid.add(bark, *limb(np.stack([0 * s + x, g - 0.8 + (top - 0.4 - g) * s, 0 * s + z], -1), r * (0.5 + 0.35 * np.exp(-s * 6)), 12, 5, 0.12), crease=75)
        if end is not None:
            ramp(solid, bark, x, z, r, top, end)
    for x, top, z, r in HOPS:
        mushroom(solid, x, top, z, r)
    beam(solid, *BEAM, 0.7)
    needle(solid)
    rootgate(solid, looks)
    elbow(solid, looks)
    slate(solid)
    king(solid, looks)
    for s in (-1, 1):                                                          # the gate behind Link: the way out
        solid.add("barkOak", *limb(curve([(s * 0.2, 9.5, 10.6), (s * 4.5, 7.5, 10.6), (s * 5.6, 3, 10.6), (s * 6.4, -1, 10.6)], 4), np.linspace(0.8, 1.2, 10), 9, 4, 0.1), crease=75)
    v, t, uv = kit.lathe([(5.8, 0.02), (5.8, 0.06), (4.6, 0.06), (4.6, 0.02)], 40)     # the landing circle, to aim at
    looks.add("cap", v, t, scale=1.5, crease=30, at=(40, 0, -66))
    v, t, uv = kit.lathe([(1.4, 0.02), (1.4, 0.06), (0.0, 0.06)], 24)
    looks.add("cap", v, t, scale=1.5, crease=30, at=(40, 0, -66))


def route():
    """The ways through the air as points, about 1.5 m apart: nothing may grow there."""
    out = []
    for _, a, knots, b in LEGS:
        p = [PLATFORMS[a][:3]] + [KNOTS[k][:3] for k in knots] + [PLATFORMS[b][:3] if isinstance(b, str) else b[:3]]
        for u, w in zip(p, p[1:]):
            u, w = np.array(u, float)[[0, 2]], np.array(w, float)[[0, 2]]
            out += [u + (w - u) * f for f in np.linspace(0, 1, int(np.linalg.norm(w - u) / 1.5) + 2)]
    return np.array(out)


def forest(solid, looks):
    trunks = [(-10, 0)]
    kinds = {}
    for k in KNOTS.values():
        if k[4]:
            kinds.setdefault((k[3], k[4]), []).append(k)
    for (kind, (x, z)), reach in kinds.items():
        tree(solid, looks, kind, x, z, 1.0, reach)
        trunks.append((x, z))
    way, taken = route(), [(p[0], p[2]) for p in PLATFORMS.values()] + [(28, -164), tuple(KING)]
    kind_of = ("oak", "redwood", "violet", "birch", "root", "oak")
    left = 78
    for _ in range(6000):
        x, z = rng.uniform(LOW[0] + 5, HIGH[0] - 5), rng.uniform(LOW[1] + 5, HIGH[1] - 5)
        k = int(zone(x, z))
        room = 10.0 if k != 5 else 34.0                                        # the clearing stays open
        if (np.hypot(way[:, 0] - x, way[:, 1] - z).min() < (9.5 if k in (1, 4) else 8.0) or min(np.hypot(x - a, z - b) for a, b in taken) < room
                or min(np.hypot(x - a, z - b) for a, b in trunks) < 9 or np.hypot(x, z - 4) < 13 or np.hypot(x - 40, z + 66) < 18
                or np.hypot(x - HILL[0], z - HILL[1]) < HILL_R + 2 or (x > HIGH[0] - 14 and z > WALL_Z[0] - 4)):
            continue
        trunks.append((x, z))
        tree(solid, looks, kind_of[k], x, z, rng.uniform(0.7, 1.05), full=False)
        left -= 1
        if not left:
            break
    for x, z, r in ((12, 7, 1.0), (-12, 12, 1.3), (30, -40, 1.6), (62, -110, 1.4), (120, -40, 2.0), (150, -30, 1.5), (72, -30, 1.8), (-18, -100, 1.6), (130, -112, 1.7), (178, -120, 1.3)):
        v, t = kit.ball(2)
        v = v * (1 + 0.2 * kit.mid(v * 2.2 + [x, r * 7, z]))[:, None] * [r, r * 0.75, r * 0.9]
        solid.add("rock", v, t, scale=3.0, crease=32, at=(x, float(height(x, z)) + r * 0.2, z))


# ---------------------------------------------------------------- textures

def textures():
    ramp_, cloud, blades, cells, save, N = kit.ramp, kit.cloud, kit.blades, kit.cells, kit.save, kit.N
    patch, grain = cloud(150, 2.2, seed=31), cloud(9, 1.2, seed=32)
    h, w = blades(9000, 13, 2.0, 33, 0.55)
    litter, lw = blades(5200, 9, 4.0, 34, 3.0)                                  # fallen leaves
    for name, colours, leafy in (("Oak", ((36, 60, 22), (58, 88, 30), (86, 112, 40), (116, 132, 56)), 0.0), ("Red", ((62, 36, 24), (92, 54, 34), (118, 74, 46), (88, 84, 44)), 1.0),
                                 ("Violet", ((44, 40, 70), (70, 58, 104), (98, 80, 134), (74, 104, 110)), 0.3), ("Gold", ((96, 72, 24), (140, 104, 32), (172, 134, 46), (120, 112, 44)), 1.0),
                                 ("Root", ((24, 42, 36), (36, 62, 48), (50, 84, 62), (72, 78, 52)), 0.4), ("King", ((66, 92, 40), (92, 118, 50), (122, 142, 66), (150, 150, 84)), 0.0)):
        bump = h * (1 - leafy) + litter * leafy
        c = ramp_(0.45 * (w * (1 - leafy) + lw * leafy) + 0.35 * patch + 0.2 * grain, *colours) * (0.55 + 0.5 * bump)[..., None]
        save("ground" + name, c, bump, 3.0, 0.86 + 0.08 * grain)
    fibre, ridge = cloud(26, 1.3, (3.0, 0.22), seed=35), cloud(60, 1.5, (2.6, 0.16), seed=36)   # bark: the grain runs up the picture
    split = 1 - smooth(0.0, 0.2, np.abs(ridge - 0.5) * 2)
    marks = smooth(0.80, 0.9, cloud(26, 1.4, (0.3, 3.0), seed=37))
    for name, colours, dark in (("Oak", ((52, 40, 26), (82, 64, 42), (108, 88, 60), (90, 96, 56)), 0.5), ("Red", ((84, 34, 22), (126, 54, 34), (156, 78, 50), (176, 100, 68)), 0.55),
                                ("Violet", ((44, 34, 60), (68, 52, 90), (94, 74, 118), (122, 104, 140)), 0.5), ("Gold", ((176, 164, 136), (202, 192, 164), (220, 212, 188), (208, 190, 146)), 0.0),
                                ("Root", ((26, 34, 28), (42, 52, 40), (58, 72, 50), (70, 92, 58)), 0.5), ("King", ((150, 146, 140), (178, 174, 166), (200, 196, 188), (214, 206, 200)), 0.28)):
        c = ramp_(0.6 * fibre + 0.4 * ridge, *colours) * (1 - dark * split)[..., None]
        if name == "Gold":
            c = c * (1 - 0.72 * marks[..., None])
        save("bark" + name, c, 0.5 * ridge + 0.3 * fibre - 0.5 * split * (dark > 0) - 0.3 * marks * (name == "Gold"), 6.0, 0.82 + 0.1 * fibre)
    lh, lw = blades(2600, 17, 7.5, 38, 3.0)
    for name, colours in (("Oak", ((32, 62, 20), (54, 94, 28), (84, 122, 38), (120, 146, 54))), ("Red", ((18, 48, 38), (30, 70, 52), (46, 92, 66), (70, 112, 78))),
                          ("Violet", ((70, 36, 98), (104, 54, 136), (142, 80, 168), (176, 118, 190))), ("Gold", ((136, 88, 16), (180, 122, 22), (206, 152, 36), (222, 182, 70))),
                          ("Root", ((16, 52, 54), (24, 78, 76), (38, 104, 96), (78, 132, 110))), ("King", ((110, 18, 22), (150, 28, 30), (182, 44, 38), (204, 84, 56)))):
        c = ramp_(0.6 * lw + 0.4 * patch, *colours) * (0.35 + 0.75 * lh)[..., None]
        save("leaf" + name, c, lh, 6.0, 0.74 + 0.1 * lw)
    y, x = np.mgrid[0:N, 0:N] / N - 0.5
    ring = np.hypot(x, y) + 0.012 * (cloud(120, 2, seed=39) - 0.5)
    rings = 0.5 + 0.5 * np.sin(ring * 170)
    edge = smooth(0.44, 0.47, ring)
    save("cut", ramp_(0.5 * rings + 0.5 * grain, (150, 108, 64), (184, 140, 88), (206, 166, 110)) * (1 - 0.55 * edge)[..., None], 0.4 * rings, 2.0, 0.8 + 0 * ring)
    seam = 1 - smooth(0.0, 0.05, np.abs(((y + 0.5) * 4) % 1 - 0.5) * -1 + 0.5)
    fib = cloud(26, 1.3, (0.22, 3.0), seed=40)
    save("plank", ramp_(fib, (112, 76, 44), (146, 104, 62), (172, 128, 80)) * (1 - 0.6 * seam)[..., None], 0.5 * fib - 0.6 * seam, 4.0, 0.82 + 0.08 * fib)
    b, k = cells(26, 41, 1.4)
    crack, strata = 1 - smooth(0.0, 0.14, b), cloud(60, 1.6, (1.6, 0.35), seed=42)
    c = ramp_(0.5 * strata + 0.3 * grain + 0.2 * k, (72, 70, 66), (104, 100, 92), (130, 124, 112), (148, 142, 128)) * (1 - 0.45 * crack)[..., None]
    moss = smooth(0.6, 0.9, cloud(90, 1.8, seed=43))[..., None] * 0.6
    save("rock", c * (1 - moss) + np.array([62, 84, 40]) * moss, 0.5 * strata + 0.3 * k - 0.4 * crack, 8.0, 0.9 - 0.1 * k)
    save("slate", ramp_(0.6 * strata + 0.4 * grain, (54, 64, 82), (76, 88, 108), (98, 110, 130)), 0.6 * strata, 4.0, 0.7 + 0.1 * grain)
    f = cloud(60, 1.8, seed=44)
    save("knot", ramp_(0.6 * f + 0.4 * grain, (226, 92, 12), (246, 130, 22), (255, 172, 48)), 0.5 * f, 3.0, 0.45 + 0.1 * grain)
    b, k = cells(16, 45)
    spots = smooth(0.35, 0.5, b) * (k > 0.45)
    save("cap", ramp_(0.5 * f + 0.5 * grain, (30, 128, 150), (44, 158, 176), (76, 186, 196)) * (1 - spots[..., None]) + np.array([232, 236, 220]) * spots[..., None], 0.5 * spots, 2.0, 0.6 + 0.1 * grain)


def scene():
    solid, looks, unseen = kit.Model(), kit.Model(), kit.Model()
    ground(solid)
    cliffs(solid, unseen)
    props(solid, looks)
    forest(solid, looks)
    return solid, looks, unseen


def course():
    """What tests/test_course.py needs: every leg as numbers."""
    spot = lambda b: list(PLATFORMS[b][:4]) if isinstance(b, str) else list(b)   # noqa: E731
    return {"knot": KNOT, "platforms": {k: list(v[:4]) for k, v in PLATFORMS.items()}, "knots": {k: list(v[:3]) for k, v in KNOTS.items()},
            "ramps": ["J"] + [k for k, v in PLATFORMS.items() if v[5] is not None],
            "hops": [PLATFORMS["F"][:3]] + [h[:3] for h in HOPS] + BEAM + [PLATFORMS["F2"][:3]],
            "places": {"rim": [80.0, RIM + 1.5, HIGH[1] + 6], "hollow": [KING[0], 0.0, KING[1]], "hill": [HILL[0], HILL_TOP, HILL[1]], "ring": [40.0, 0.0, -66.0]},
            "legs": [{"name": n, "from": spot(a), "knots": [list(KNOTS[k][:3]) for k in ks], "to": spot(b)} for n, a, ks, b in LEGS]}


if __name__ == "__main__":
    import sys
    OUT.mkdir(exist_ok=True)
    solid, looks, unseen = scene()
    print("solid.obj:", solid.write(OUT / "solid.obj"), "triangles;  looks.obj:", looks.write(OUT / "looks.obj"), "triangles;  fence.obj:", unseen.write(OUT / "fence.obj"))
    (OUT / "course.json").write_text(json.dumps(course(), indent=1))
    if "--no-textures" not in sys.argv:
        textures()
