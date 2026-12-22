#!/usr/bin/env python3
"""Make the island map's own models and textures: a small floating island with a ruined shrine.

    python3 maps/island/make.py            writes maps/island/made/*.obj and *.png, which maps/island.toml uses

Everything is computed here, from formulas and seeded noise: no game files, no downloads. Same output every run.
Change a number, run it again, then build the map with tools/kaemap.py. Needs: pip install numpy pillow

Metres; (0, 0, 0) is the ground under Link where he arrives, -z is ahead of him, y is up.
"""
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent / "made"
CENTRE = np.array([0.0, -17.0])             # x, z of the island's middle
SHRINE = np.array([0.0, -29.0])
HILL, HILL_TOP = np.array([-14.0, -17.0]), 4.2
UP = np.array([0.0, 1.0, 0.0])
rng = np.random.default_rng(20261222)


# ---------------------------------------------------------------- noise

def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Bumps:
    """Smooth noise at any 3D point: a sum of random waves, about -1 to 1."""
    def __init__(self, size, waves=24):
        d = rng.normal(size=(waves, 3))
        self.k = d / np.linalg.norm(d, axis=1)[:, None] * 2 * np.pi / size * rng.uniform(0.6, 1.6, (waves, 1))
        self.f = rng.uniform(0, 2 * np.pi, waves)

    def __call__(self, p):
        return np.sin(np.asarray(p) @ self.k.T + self.f).sum(-1) / np.sqrt(len(self.f) * 0.5) * 0.6


big, mid, fine = Bumps(14), Bumps(5), Bumps(1.6)


def flat3(x, z, y=0.0):
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    return np.stack([x, np.full_like(x, y), z], -1)


# ---------------------------------------------------------------- the ground

def edge(angle):
    """The island's radius at an angle (0 = +x, 90 degrees = +z, behind Link)."""
    c, s = np.cos(angle), np.sin(angle)
    r = 25 + 2.2 * big(np.stack([9 * c, 0 * c + 3, 9 * s], -1)) + 1.0 * mid(np.stack([12 * c, 0 * c + 7, 12 * s], -1))
    back = np.exp(-((np.angle(np.exp(1j * (angle - np.pi / 2)))) / 0.35) ** 2)     # room for the way out at z 9.5
    return r * (1 - back) + 30.5 * back


def path_x(z):
    """The path's middle: straight at both ends, a slow bend between."""
    return 1.6 * np.sin(np.clip((np.asarray(z, float) + 6) / -16, 0, 1) * np.pi * 2)


def height(x, z):
    """The grass. Level along the path, behind Link and around the shrine, 5 cm below the paving (which is at 0)."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    p = flat3(x, z)
    r, a = np.hypot(x - CENTRE[0], z - CENTRE[1]), np.arctan2(z - CENTRE[1], x - CENTRE[0])
    level = np.maximum.reduce([1 - smooth(2.2, 6.5, np.abs(x - path_x(z))) * 1.0,
                               1 - smooth(8.6, 12.5, np.hypot(x - SHRINE[0], z - SHRINE[1])),
                               smooth(0.5, 3.5, z) * (1 - smooth(4.2, 8, np.abs(x)))])
    y = 0.55 * big(p) + 0.25 * mid(p) + 0.35
    d = np.hypot(x - HILL[0], z - HILL[1])
    y = y * smooth(3.4, 7, d) + HILL_TOP * (1 - smooth(3.2, 9.5, d))
    y = y + 2.0 * np.exp(-((x - 15) ** 2 + (z + 13) ** 2) / 26)
    lip = 1.1 * np.clip((r - edge(a) + 1.6) / 1.6, 0, 1) ** 2                      # rounded rim
    rim = smooth(1.6, 5, edge(a) - r)
    return y * (1 - level) * (0.35 + 0.65 * rim) - 0.05 - lip * (1 - smooth(4.5, 7.5, z) * (np.abs(x) < 3.4))


# ---------------------------------------------------------------- collecting triangles

class Model:
    def __init__(self):
        self.parts = {}

    def add(self, material, verts, tris, uv=None, scale=2.0, crease=50, turn=0.0, at=(0, 0, 0)):
        """uv: None = projected along each face's main axis (one picture = `scale` metres), or (corners, 2) per
        triangle corner. Edges sharper than `crease` degrees stay hard."""
        v = np.asarray(verts, float)
        c, s = np.cos(turn), np.sin(turn)
        v = v @ np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]]) + np.asarray(at, float)
        t = np.asarray(tris, int)
        p = v[t]
        g = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        area = np.linalg.norm(g, axis=1)
        keep = area > 1e-8
        t, p, g, area = t[keep], p[keep], g[keep], area[keep]
        g = g / area[:, None]
        n = normals(p, g, area, np.cos(np.radians(crease)))
        if uv is None:
            uv = project(p, g, scale)
        else:
            uv = np.asarray(uv, float)[keep]
        self.parts.setdefault(material, []).append((p, n, uv))

    def write(self, path):
        lines, k = [], 1
        for m, parts in self.parts.items():
            lines.append(f"usemtl {m}")
            for p, n, u in parts:
                for a, b, c in zip(p.reshape(-1, 3), u.reshape(-1, 2), n.reshape(-1, 3)):
                    lines.append("v %.4f %.4f %.4f\nvt %.5f %.5f\nvn %.4f %.4f %.4f" % (*a, *b, *c))
                for i in range(len(p)):
                    lines.append("f " + " ".join(f"{q}/{q}/{q}" for q in (k, k + 1, k + 2)))
                    k += 3
        path.write_text("\n".join(lines) + "\n")
        return k // 3


def normals(p, g, area, limit):
    """Each corner's normal: the average of the faces at that spot that are within the crease angle of its own."""
    _, spot = np.unique(np.round(p.reshape(-1, 3), 4), axis=0, return_inverse=True)
    spot = spot.reshape(-1)
    face = np.repeat(np.arange(len(p)), 3)
    order = np.argsort(spot, kind="stable")
    start = np.flatnonzero(np.r_[True, np.diff(spot[order]) > 0, True])
    out = np.zeros((len(spot), 3))
    for a, b in zip(start[:-1], start[1:]):
        c = order[a:b]
        f = face[c]
        near = (g[f] @ g[f].T >= limit) * area[f]
        out[c] = near @ g[f]
    out /= np.linalg.norm(out, axis=1)[:, None]
    return out.reshape(-1, 3, 3)


def project(p, g, scale):
    axis = np.abs(g).argmax(1)
    u = np.where((axis == 0)[:, None], -np.sign(g[:, :1]) * p[:, :, 2],
                 np.where((axis == 2)[:, None], np.sign(g[:, 2:]) * p[:, :, 0], p[:, :, 0]))
    v = np.where((axis == 1)[:, None], np.sign(g[:, 1:2]) * -p[:, :, 2], p[:, :, 1])
    return np.stack([u, v], -1) / scale


# ---------------------------------------------------------------- shapes (verts, tris); faces point outwards

def grid(n, m, wrap=False):
    """Triangles of an n x m sheet of points, row by row (wrap: the last column joins the first)."""
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m if wrap else m - 1), indexing="ij")
    a, b = i * m + j, i * m + (j + 1) % m
    return np.concatenate([np.stack([a, a + m, b], -1).reshape(-1, 3), np.stack([b, a + m, b + m], -1).reshape(-1, 3)])


def block(lo, hi):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    v = np.array([[(lo, hi)[i][0], (lo, hi)[j][1], (lo, hi)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)])
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return v, [t for a, b, c, d in f for t in ((a, b, c), (a, c, d))]


def outward(v, t, uv=None):
    """The triangles of a convex shape, turned so they all face out (with their UVs)."""
    v, t = np.asarray(v, float), np.array(t)
    p = v[t]
    wrong = (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * (p.mean(1) - v.mean(0))).sum(1) < 0
    t[wrong] = t[wrong][:, ::-1]
    if uv is None:
        return t
    uv = np.array(uv)
    uv[wrong] = uv[wrong][:, ::-1]
    return t, uv


def lathe(profile, sides, phase=0.0):
    """Turned shape: profile [(radius, y)] from the bottom up; ends with radius 0 close it. -> verts, tris, uv."""
    pr = np.array(profile, float)
    a = phase + np.arange(sides + 1) * 2 * np.pi / sides
    v = np.stack([pr[:, :1] * np.cos(a), np.repeat(pr[:, 1:], sides + 1, 1), pr[:, :1] * np.sin(a)], -1)
    t = grid(len(pr), sides + 1)
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))]
    r = max(pr[:, 0].max(), 0.1)
    uv = np.stack(np.broadcast_arrays(-np.arange(sides + 1) / sides * max(round(2 * np.pi * r / 2), 1), along[:, None] / 2), -1)
    return v.reshape(-1, 3), t, uv.reshape(-1, 2)[t]


def ball(level):
    v = [np.array(p, float) for p in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    t = [(2, 4, 0), (2, 0, 5), (2, 5, 1), (2, 1, 4), (3, 0, 4), (3, 5, 0), (3, 1, 5), (3, 4, 1)]
    for _ in range(level):
        mids, new = {}, []

        def half(a, b):
            k = (min(a, b), max(a, b))
            if k not in mids:
                q = v[a] + v[b]
                v.append(q / np.linalg.norm(q))
                mids[k] = len(v) - 1
            return mids[k]
        for a, b, c in t:
            d, e, f = half(a, b), half(b, c), half(c, a)
            new += [(a, d, f), (d, b, e), (f, e, c), (d, e, f)]
        t = new
    return np.array(v), np.array(t)


def tube(points, radii, sides=9):
    """A bent round beam along points. -> verts, tris, uv."""
    p = np.array(points, float)
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    side = np.cross(d, [0.31, 0.2, 0.93])
    side /= np.linalg.norm(side, axis=1)[:, None]
    other = np.cross(d, side)
    a = np.arange(sides + 1) * 2 * np.pi / sides
    r = np.asarray(radii, float)[:, None, None]
    v = p[:, None] + r * (np.cos(a)[:, None] * side[:, None] + np.sin(a)[:, None] * other[:, None])
    t = grid(len(p), sides + 1)[:, [0, 2, 1]]
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    uv = np.stack(np.broadcast_arrays(np.arange(sides + 1) / sides * 1.0, along[:, None] / 2), -1)
    return v.reshape(-1, 3), t, uv.reshape(-1, 2)[t]


# ---------------------------------------------------------------- the island's pieces

def ground(solid):
    """Grass on top, rock below, as one closed skin: rings from the middle out to the edge, then down to a point."""
    sides, a = 120, np.arange(120) * 2 * np.pi / 120
    r = edge(a)
    f = np.r_[np.linspace(0.015, 0.93, 44), 0.955, 0.98, 1.0]
    x, z = CENTRE[0] + f[:, None] * r * np.cos(a), CENTRE[1] + f[:, None] * r * np.sin(a)
    top = np.stack([x, height(x, z), z], -1)
    v = np.concatenate([[[CENTRE[0], float(height(*CENTRE)), CENTRE[1]]], top.reshape(-1, 3)])
    t = grid(len(f), sides, True) + 1
    fan = [(0, 1 + (k + 1) % sides, 1 + k) for k in range(sides)]
    solid.add("grass", v, np.concatenate([fan, t[:, [0, 2, 1]]]), scale=3.0, crease=70)
    rows = [top[-1]]
    for g in np.linspace(0, 1, 23)[1:]:
        w = (1 - g ** 1.25) ** 0.72 if g < 1 else 0.0
        y = -1.1 * smooth(0, 0.08, g) - 17.5 * g ** 1.15
        q = np.stack([CENTRE[0] + w * r * np.cos(a), np.full(sides, y), CENTRE[1] + w * r * np.sin(a)], -1)
        out = np.stack([np.cos(a), 0 * a, np.sin(a)], -1)
        rough = min(g * 9, 1) * (w > 0)
        q += out * (rough * w * (2.4 * mid(q * [1, 0.45, 1]) + 0.8 * fine(q * [1, 0.6, 1])))[:, None]
        q[:, 1] += rough * (1.6 * big(q) + 0.9 * mid(q + 40)) * (1 if g < 1 else 0)
        rows.append(q)
    solid.add("rock", np.concatenate(rows), grid(len(rows), sides, True)[:, [0, 2, 1]], scale=5.0, crease=38)


def path(solid):
    """Flat paving stones, 5 cm proud of the grass, from behind Link to the shrine."""
    z = 9.4
    while z > SHRINE[1] + 7.6:
        d = rng.uniform(0.75, 1.05)
        bend = np.arctan(float(path_x(z - d) - path_x(z)) / d)
        cuts = np.sort(np.r_[-1.25, rng.uniform(-0.5, -0.2), rng.uniform(0.25, 0.55), 1.25])
        for lo, hi in zip(cuts[:-1], cuts[1:]):
            if rng.random() < 0.09 and z < -2:
                continue                                                # a missing stone
            g = 0.035
            v, t = block((lo + g, -0.35, -d + g), (hi - g, rng.uniform(-0.02, 0.0), -g))
            v[[2, 3, 6, 7], 0] += np.sign(-v[[2, 3, 6, 7], 0] + (lo + hi) / 2) * 0.03
            solid.add("brick", v, t, scale=2.4, crease=20, turn=rng.uniform(-0.025, 0.025) - bend, at=(float(path_x(z)), 0, z))
        z -= d


COLUMN = [(0.0, 0.0), (0.62, 0.0), (0.62, 0.18), (0.5, 0.3), (0.42, 0.36), (0.40, 1.6), (0.36, 3.3), (0.42, 3.42), (0.56, 3.6),
          (0.56, 3.8), (0.0, 3.8)]


def column(solid, x, y, z, tall=1.0, turn=0.0):
    """tall < 1: broken off at that part of its height, with a slanted break."""
    prof = [(r, h) for r, h in COLUMN if h <= 3.8 * tall] if tall < 1 else COLUMN
    if tall < 1:
        prof += [(0.39, 3.8 * tall), (0.0, 3.8 * tall + 0.02)]
    v, t, uv = lathe(prof, 14)
    if tall < 1:
        top = v[:, 1] > 3.8 * tall - 0.01
        v[top, 1] += 0.45 * v[top, 0] + 0.12 * fine(v[top] * 3)
    solid.add("marble", v, t, uv, crease=35, turn=turn, at=(x, y, z))


def ring(solid, material, at, r0, r1, y0, y1, a0, a1, steps, scale=2.0):
    """Part of a round beam: radii r0 to r1, heights y0 to y1, angles a0 to a1."""
    a = np.linspace(a0, a1, steps + 1)
    c, s = np.cos(a), np.sin(a)
    v = np.stack([np.stack([r * c, 0 * a + y, r * s], -1) for r, y in ((r1, y0), (r1, y1), (r0, y1), (r0, y0))], 1)
    t = []
    for k in range(steps):
        for q in range(4):
            a_, b_ = 4 * k + q, 4 * k + (q + 1) % 4
            t += [(a_, b_, a_ + 4), (b_, b_ + 4, a_ + 4)]
    e = 4 * steps
    t += [(0, 2, 1), (0, 3, 2), (e, e + 1, e + 2), (e, e + 2, e + 3)]
    solid.add(material, v.reshape(-1, 3), t, scale=scale, crease=25, at=at)


def shrine(solid):
    x, z = SHRINE
    for k in range(3):                                                  # three round steps of 0.25 m
        y, r = 0.25 * (k + 1), 7.4 - 0.55 * k
        v, t, uv = lathe([(r, y - 0.6), (r, y - 0.03), (r - 0.03, y), (0.0, y)], 48)
        solid.add("brick", v, t, scale=2.4, crease=30, at=(x, 0, z))
    turn = np.pi / 2 + np.pi / 8                                         # the entrance gap faces the path
    tall = [1, 1, 1, 0.42, 1, 1, 0.66, 1]
    for k in range(8):
        a = turn + k * np.pi / 4
        column(solid, x + 5.3 * np.cos(a), 0.75, z + 5.3 * np.sin(a), tall[k], -a)
    for k, n in ((4, 1), (7, 3)):                                        # the beam survives where whole columns stand
        a = turn + k * np.pi / 4
        ring(solid, "marble", (x, 0, z), 4.95, 5.7, 4.55, 5.05, a - 0.1, a + n * np.pi / 4 + 0.1, 5 * n)
        ring(solid, "marble", (x, 0, z), 4.85, 5.85, 5.05, 5.25, a - 0.12, a + n * np.pi / 4 + 0.12, 5 * n)
    v, t, uv = lathe([(1.35, 0.6), (1.35, 0.95), (1.1, 1.0), (1.0, 1.05), (0.85, 1.55), (1.05, 1.65), (1.05, 1.8), (0.0, 1.8)], 8, np.pi / 8)
    solid.add("marble", v, t, scale=2.0, crease=25, at=(x, 0, z))
    # a fallen piece of column, and rubble
    v, t, uv = lathe([(0.0, 0.0), (0.4, 0.0), (0.38, 1.7), (0.0, 1.75)], 14)
    v = np.stack([v[:, 1], v[:, 0] + 0.36, v[:, 2]], -1) * [1, 1, -1]
    solid.add("marble", v, t, uv, crease=35, turn=0.7, at=(x + 7.9, float(height(x + 7.9, z + 3.6)), z + 3.6))


def crystal(m):
    """A tall six-sided crystal standing on the pedestal, with small ones around it."""
    x, z = SHRINE
    for dx, dz, y, tall, r, lean, turn in ((0, 0, 1.7, 2.7, 0.52, 0.0, 0.2), (0.52, 0.2, 1.75, 1.15, 0.22, 0.3, 1.0),
                                           (-0.45, 0.35, 1.75, 0.95, 0.2, -0.35, 0.4), (0.05, -0.55, 1.75, 1.25, 0.23, 0.12, 2.2),
                                           (-0.42, -0.38, 1.75, 0.7, 0.17, -0.3, 1.5)):
        v, t, uv = lathe([(0.0, 0.0), (r * 0.7, 0.0), (r, tall * 0.55), (r * 0.82, tall * 0.74), (0.0, tall)], 6)
        v[:, 0] += v[:, 1] * lean * 0.6
        m.add("crystal", v, t, uv, crease=5, turn=turn, at=(x + dx, y, z + dz))


def arch(solid):
    """A stone arch over the path; its right side has fallen."""
    z, x = -9.5, float(path_x(-9.5))
    for sx, tall in ((-1, 3.0), (1, 2.05)):
        y = 0.0
        n = 0
        while y < tall:
            h = 0.5
            w = 0.62 + 0.03 * (n % 2)
            v, t = block((-w, y if y else -0.6, -w), (w, y + h - 0.02, w))
            v += 0.03 * fine(v * 2 + sx * 9)[:, None] * [1, 0, 1]
            solid.add("marble", v, t, scale=2.0, crease=20, turn=rng.uniform(-0.03, 0.03), at=(x + sx * 2.3, 0, z))
            y, n = y + h, n + 1
    for k in range(5):                                                   # wedge stones, from the left pillar over the top
        a0, a1 = np.pi - k * np.pi / 8 - 0.012, np.pi - (k + 1) * np.pi / 8 + 0.012
        pts = [(2.3 + s * 0.6, a) for a in (a0, a1) for s in (-1, 1)]
        v = np.array([(r * np.cos(a), 3.0 + r * np.sin(a) * 0.78, d) for d in (-0.55, 0.55) for r, a in pts])
        t = [q for a, b, c, d in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 4, 6, 2), (1, 3, 7, 5), (0, 1, 5, 4), (2, 6, 7, 3)) for q in ((a, b, c), (a, c, d))]
        solid.add("marble", v, outward(v, t), scale=2.0, crease=20, at=(x, 0, z))
    for dx, dz, r in ((3.6, 0.9, 0.5), (3.9, -0.7, 0.4), (3.1, 1.7, 0.3)):   # what fell down
        v, t = block((-r, -0.3, -r * 0.8), (r, r * 0.9, r * 0.8))
        solid.add("marble", v, t, scale=2.0, crease=20, turn=dx * 3, at=(x + dx, float(height(x + dx, z + dz)), z + dz))


def beam(m, a, b, w, h, material="wood", scale=1.6):
    """A straight beam from a to b, w wide and h high."""
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    s = np.cross(d, UP if abs(d[1]) < 0.9 else [1.0, 0, 0])
    s /= np.linalg.norm(s)
    u = np.cross(s, d)
    n = np.linalg.norm(b - a)
    v = np.array([p + s * i * w / 2 + u * j * h / 2 for p in (a, b) for i in (-1, 1) for j in (-1, 1)])
    sides = (((0, 1, 5, 4), h), ((2, 6, 7, 3), h), ((1, 3, 7, 5), w), ((0, 4, 6, 2), w), ((0, 2, 3, 1), 0), ((4, 5, 7, 6), 0))
    t, uv = [], []
    for (p, q, r, o), across in sides:
        t += [(p, q, r), (p, r, o)]
        if across:                                                       # the grain runs along the beam
            c = {i: np.array([(i >> 1 & 1 if across == w else i & 1) * across / scale, (i >> 2) * n / scale]) for i in (p, q, r, o)}
        else:
            c = {i: np.array([(i >> 1 & 1) * w, (i & 1) * h]) / scale for i in (p, q, r, o)}
        uv += [[c[p], c[q], c[r]], [c[p], c[r], c[o]]]
    t, uv = outward(v, t, uv)
    m.add(material, v, t, uv, crease=20)


def lookout(solid, extra):
    """A wooden ramp from the path up to a deck on the hill."""
    deck_y = HILL_TOP + 0.55
    foot, head = np.array([-3.4, 0.02, -13.0]), np.array([-11.6, deck_y, -16.4])
    d = head - foot
    flat = np.array([d[0], 0, d[2]]) / np.hypot(d[0], d[2])
    side = np.cross(flat, UP)
    n = 26
    for k in range(n):                                                   # planks across the slope
        a, b = foot + d * (k + 0.06) / n, foot + d * (k + 0.94) / n
        c = (a + b) / 2 + UP * -0.05
        w = 1.15 + rng.uniform(-0.06, 0.06)
        half = d / n * 0.44
        v = np.array([c + i * half + j * side * w + UP * q for i in (-1, 1) for j in (-1, 1) for q in (-0.05, 0.05)])
        v = v[[0, 2, 1, 3, 4, 6, 5, 7]]                                  # block()'s corners: along, up, across
        t = outward(v, block((0, 0, 0), (1, 1, 1))[1])
        grain = np.stack([(v[t] @ flat) / 1.6, (v[t] @ side) / 1.6 + 0.37 * k], -1)
        solid.add("wood", v, t, grain, crease=20)
    for s in (-1, 1):
        o = side * 0.85 * s
        beam(solid, foot + o + [0, -0.22, 0], head + o + [0, -0.22, 0], 0.16, 0.24)
        for f in (0.12, 0.5, 0.88):                                      # posts and rail
            q = foot + d * f + side * 1.12 * s
            beam(solid, [q[0], float(height(q[0], q[2])) - 0.5, q[2]], q + UP * 1.0, 0.16, 0.16)
        beam(solid, foot + d * 0.12 + side * 1.12 * s + UP * 0.95, foot + d * 0.88 + side * 1.12 * s + UP * 0.95, 0.1, 0.12)
    cx, cz = head[0] - 2.3, head[2] - 0.75                               # the deck, 4.8 x 4.8 m, planks along x
    for k in range(12):
        z = cz - 2.4 + 0.4 * k
        beam(solid, [cx - 2.4 - rng.uniform(0, 0.12), deck_y - 0.06, z + 0.2], [cx + 2.4 + rng.uniform(0, 0.08), deck_y - 0.06, z + 0.2], 0.37, 0.11)
    for i, j in ((-1, -1), (-1, 1), (1, -1), (1, 1), (-1, 0)):
        q = np.array([cx + 2.25 * i, 0, cz + 2.25 * j])
        beam(solid, [q[0], float(height(q[0], q[2])) - 0.7, q[2]], [q[0], deck_y + 1.05, q[2]], 0.18, 0.18)
    for a, b in (((-1, -1), (-1, 1)), ((-1, -1), (1, -1)), ((-1, 1), (1, 1))):
        for y in (0.5, 0.98):
            beam(solid, [cx + 2.25 * a[0], deck_y + y, cz + 2.25 * a[1]], [cx + 2.25 * b[0], deck_y + y, cz + 2.25 * b[1]], 0.09, 0.12)


def tree(solid, leaves, x, z, tall, lean, size):
    y = float(height(x, z))
    s = np.linspace(0, 1, 9)
    bend = np.array([np.cos(lean), 0, np.sin(lean)])
    line = np.array([x, y - 0.5, z]) + s[:, None] * [0, tall + 0.5, 0] + (s ** 2)[:, None] * bend * 0.16 * tall
    r = 0.34 * size * (1 - 0.62 * s) + 0.30 * size * np.exp(-s * 11)
    v, t, uv = tube(line, r, 10)
    solid.add("wood", v, t, uv, crease=80)
    top = line[-1]
    for k in range(3):                                                   # branches into the crown
        a = lean + 1.0 + k * 2.1
        q = line[5 + k % 2]
        e = q + np.array([np.cos(a) * 1.0, 0.85, np.sin(a) * 1.0]) * size
        v, t, uv = tube([q, (q + e) / 2 + UP * 0.05, e], np.array([0.12, 0.09, 0.05]) * size, 6)
        leaves.add("wood", v, t, uv, crease=80)
    v0, t0 = ball(3)
    for k, (dx, dy, dz, r) in enumerate(((0, 0.35, 0, 1.55), (1.05, -0.25, 0.35, 1.1), (-0.8, -0.15, 0.85, 1.15), (-0.25, -0.3, -1.1, 1.1), (0.25, 1.15, -0.15, 1.0))):
        c = top + np.array([dx, dy, dz]) * size
        v = v0 * [1, 0.8, 1]
        bump = 1 + 0.12 * fine(v0 * 1.5 + c + k) + 0.07 * fine(v0 * 3.3 + c * 2)
        v = v * (bump * r * size)[:, None] + c
        leaves.add("leaves", v, t0, scale=1.8, crease=80)


def boulder(solid, x, z, r, sink=0.35, squash=0.75, y=None):
    v, t = ball(3)
    seed = np.array([x, r * 7, z])
    v = v * (1 + 0.20 * mid(v * 2.2 + seed) + 0.09 * fine(v * 1.3 + seed))[:, None] * [r, r * squash, r * 0.88]
    v = np.where(np.abs(v) > 0, v, 0)
    solid.add("rock", v, t, scale=3.0, crease=32, turn=x, at=(x, (float(height(x, z)) if y is None else y) + r * squash * (1 - 2 * sink), z))


def islets(looks):
    """Small rocks floating around the island, out of reach."""
    for x, y, z, r in ((34, -3, -4, 3.2), (39, 4, -26, 2.2), (-37, 1, -31, 2.8), (-33, -6, 2, 2.0), (12, 3, -55, 3.0), (-14, -4, -52, 1.8)):
        a = np.arange(28) * 2 * np.pi / 28
        w = r * (1 + 0.16 * mid(np.stack([4 * np.cos(a) + x, 0 * a, 4 * np.sin(a) + z], -1)))
        top = [np.stack([f * w * np.cos(a), 0.25 * r * (1 - f ** 2) * (0.8 + 0.2 * np.cos(3 * a)) - 0.12 * f ** 8, f * w * np.sin(a)], -1)
               for f in (0.02, 0.35, 0.65, 0.88, 1.0)]
        looks.add("grass", np.concatenate(top), grid(len(top), 28, True)[:, [0, 2, 1]], scale=3.0, crease=70, at=(x, y, z))
        rows = [top[-1]]
        for g in np.linspace(0, 1, 9)[1:]:
            f = (1 - g ** 1.4) ** 0.8 if g < 1 else 0
            q = np.stack([f * w * np.cos(a), 0 * a - 0.12 - 1.7 * r * g, f * w * np.sin(a)], -1)
            q[:, [0, 2]] *= (1 + 0.16 * mid(q * 1.6 + [x, y, z]))[:, None]
            rows.append(q)
        looks.add("rock", np.concatenate(rows), grid(len(rows), 28, True)[:, [0, 2, 1]], scale=4.0, crease=38, at=(x, y, z))


def scene():
    solid, looks = Model(), Model()
    ground(solid)
    path(solid)
    shrine(solid)
    crystal(solid)
    arch(solid)
    lookout(solid, looks)
    for x, z, tall, lean, size in ((8.2, -4.5, 4.4, 0.6, 1.15), (15.5, -14, 5.2, 2.5, 1.35), (-8.0, -3.0, 3.7, 3.6, 0.95), (12.5, -23.5, 4.1, 5.2, 1.05),
                                   (-13.5, -30.5, 4.8, 1.8, 1.25), (-18.5, -10.5, 3.9, 4.0, 1.0)):
        tree(solid, looks, x, z, tall, lean, size)
    for x, z, r in ((6.8, -1.0, 0.75), (7.9, -0.4, 0.45), (-5.8, 1.6, 0.6), (18.6, -9.6, 1.25), (17.2, -7.9, 0.6), (-9.5, -34.5, 1.1), (-19.2, -22.5, 1.35),
                    (-17.7, -24.2, 0.7), (10.8, -33.0, 0.95), (5.8, -14.6, 0.5), (-6.9, -8.8, 0.65)):
        boulder(solid, x, z, r)
    islets(looks)
    return solid, looks


# ---------------------------------------------------------------- textures: tiles that repeat without a seam

N = 512


def cloud(size, power=1.8, stretch=(1, 1), seed=0):
    """Repeating noise, 0 to 1: random waves, weaker the finer they are. size: rough blob size in pixels."""
    q = np.random.default_rng(seed)
    fy, fx = np.meshgrid(np.fft.fftfreq(N) * N * stretch[1], np.fft.rfftfreq(N) * N * stretch[0], indexing="ij")
    f = np.hypot(fx, fy)
    amp = 1 / (1 + (f / (N / size)) ** 2) ** (power / 2 + 0.5)
    a = np.fft.irfft2(amp * np.exp(2j * np.pi * q.random(f.shape)), (N, N))
    r = np.argsort(np.argsort(a, axis=None)).reshape(N, N) / (N * N - 1)
    return r


def cells(count, seed=0, squash=1.0):
    """Repeating Voronoi cells: (distance to the nearest border 0 to 1, a random number per cell)."""
    q = np.random.default_rng(seed)
    p = np.concatenate([(q.random((count, 2)) + o) for o in np.ndindex(3, 3)]) - 1
    who = np.tile(q.random(count), 9)
    near = (np.abs(p - 0.5) < 0.95).all(1)
    p, who = p[near], who[near]
    y, x = np.meshgrid((np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")
    d1, d2, w = np.full((N, N), 9.0), np.full((N, N), 9.0), np.zeros((N, N))
    for (px, py), k in zip(p, who):
        d = np.hypot(x - px, (y - py) * squash)
        first = d < d1
        d2 = np.where(first, d1, np.minimum(d2, d))
        w = np.where(first, k, w)
        d1 = np.where(first, d, d1)
    return np.clip((d2 - d1) * np.sqrt(count), 0, 1), w


def ramp(t, *colours):
    c = np.array(colours, float)
    x = np.clip(t, 0, 1) * (len(c) - 1)
    i = np.minimum(x.astype(int), len(c) - 2)
    return c[i] + (c[i + 1] - c[i]) * (x - i)[..., None]


def save(name, colour, bumps, depth, rough):
    """colour: (N, N, 3) 0-255; bumps: height 0 to 1; depth: how strong the bumps are; rough: (N, N) 0 to 1."""
    Image.fromarray(np.clip(colour, 0, 255).astype("u1")).save(OUT / f"{name}_albedo.png")
    dx = (np.roll(bumps, -1, 1) - np.roll(bumps, 1, 1)) * depth
    dy = (np.roll(bumps, 1, 0) - np.roll(bumps, -1, 0)) * depth          # green points up the picture
    n = np.stack([-dx, -dy, np.ones((N, N))], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray(np.round((n * 0.5 + 0.5) * 255).astype("u1")).save(OUT / f"{name}_normal.png")
    Image.fromarray(np.round(np.clip(rough, 0, 1) * 255).astype("u1")).save(OUT / f"{name}_rough.png")


def blades(count, long, wide, seed, lean=0.5):
    """Many small strokes, newest on top: (height 0 to 1, random number per stroke). For grass and leaves."""
    q = np.random.default_rng(seed)
    h, w = np.zeros((N, N)), np.zeros((N, N))
    for k in range(count):
        a, l = q.normal(np.pi / 2, lean), long * q.uniform(0.6, 1.3)
        x, y, v = q.random() * N, q.random() * N, q.random()
        r = int(l) + 2
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
        s, o = xx * np.cos(a) - yy * np.sin(a), xx * np.sin(a) + yy * np.cos(a)
        on = (np.abs(s) < l) & (np.abs(o) < wide * (1 - (s / l) ** 2))
        iy, ix = (yy[on] + int(y)) % N, (xx[on] + int(x)) % N
        h[iy, ix] = 0.35 + 0.65 * (k / count) * (0.7 + 0.3 * s[on] / l) - 0.12 * np.abs(o[on]) / wide
        w[iy, ix] = v
    return h, w


def textures():
    patch, grain = cloud(150, 2.2, seed=1), cloud(9, 1.2, seed=2)
    h, w = blades(9000, 13, 2.0, 3, 0.55)
    c = ramp(0.45 * w + 0.35 * patch + 0.2 * grain, (38, 58, 20), (58, 84, 27), (84, 108, 36), (112, 126, 50)) * (0.55 + 0.5 * h)[..., None]
    save("grass", c, h, 3.0, 0.86 + 0.08 * grain)

    b, k = cells(26, 4, 1.4)
    crack, strata = 1 - smooth(0.0, 0.14, b + 0.10 * (cloud(20, 1.6, seed=5) - 0.5)), cloud(60, 1.6, (1.6, 0.35), seed=6)
    f = cloud(24, 1.3, seed=7)
    hgt = 0.45 * strata + 0.3 * k + 0.25 * f - 0.4 * crack
    c = ramp(0.45 * strata + 0.3 * f + 0.25 * k, (62, 54, 46), (92, 82, 70), (118, 107, 92), (138, 128, 112)) * (1 - 0.5 * crack)[..., None]
    moss = smooth(0.62, 0.9, cloud(90, 1.8, seed=8)) * 0.55
    save("rock", c * (1 - moss[..., None]) + np.array([66, 84, 38]) * moss[..., None], hgt, 9.0, 0.9 - 0.12 * k)

    y, x = np.mgrid[0:N, 0:N]                                            # paving: rows of stones, every other row shifted
    row = y // 128
    wx = (x + (row % 2) * 85) % N
    stone = wx // 171 + 7 * row
    ex, ey = np.minimum(wx % 171, 170 - wx % 171), np.minimum(y % 128, 127 - y % 128)
    e = np.minimum(np.where(wx >= 342, np.minimum(wx - 342, 511 - wx), ex), ey) + 5 * (cloud(30, 1.6, seed=9) - 0.5)
    face, tone = smooth(1.5, 8, e), np.random.default_rng(10).random(64)[stone]
    f, spots = cloud(14, 1.1, seed=11), cloud(80, 2.0, seed=12)
    c = ramp(0.4 * tone + 0.35 * f + 0.25 * spots, (98, 86, 70), (124, 110, 90), (146, 132, 108), (160, 148, 124))
    c = c * face[..., None] + np.array([52, 50, 34]) * (1 - face[..., None])
    save("brick", c, 0.7 * face + 0.2 * f + 0.1 * tone, 7.0, 0.82 - 0.1 * face + 0.08 * f)

    v = cloud(110, 1.7, (1, 0.55), seed=13)                              # pale stone with soft veins
    vein = np.exp(-((np.abs(v - 0.5)) / 0.018) ** 2) * cloud(60, 2, seed=14)
    f = cloud(18, 1.2, seed=15)
    pits = smooth(0.88, 0.97, cloud(8, 1.0, seed=16))
    c = ramp(0.55 * v + 0.45 * f, (132, 126, 112), (150, 145, 131), (166, 161, 147)) * (1 - 0.35 * vein - 0.3 * pits)[..., None]
    stain = smooth(0.6, 0.95, cloud(120, 2, (0.5, 1.6), seed=17)) * 0.4
    save("marble", c * (1 - stain[..., None]) + np.array([92, 98, 66]) * stain[..., None], 0.5 * f - 0.5 * pits - 0.25 * vein, 3.0, 0.62 + 0.2 * f)

    g = cloud(26, 1.3, (0.22, 3.2), seed=18)                             # wood: the grain runs up the picture
    ringy = 0.5 + 0.5 * np.sin(2 * np.pi * (6 * cloud(200, 2.4, (0.3, 1.6), seed=19) + 5 * x / N))
    split = smooth(0.9, 0.98, cloud(16, 1.2, (0.12, 4), seed=20))
    c = ramp(0.6 * g + 0.4 * ringy, (62, 42, 26), (92, 64, 40), (118, 86, 55), (134, 102, 68)) * (1 - 0.5 * split)[..., None]
    save("wood", c, 0.6 * g + 0.25 * ringy - 0.5 * split, 5.0, 0.78 + 0.1 * g)

    h, w = blades(2600, 17, 7.5, 21, 3.0)
    patch = cloud(120, 2, seed=22)
    c = ramp(0.6 * w + 0.4 * patch, (30, 56, 20), (48, 82, 26), (74, 108, 34), (112, 130, 46)) * (0.35 + 0.75 * h)[..., None]
    save("leaves", c, h, 6.0, 0.74 + 0.1 * w)

    b, k = cells(14, 23, 0.45)
    shine, f = 1 - smooth(0.0, 0.10, b), cloud(60, 1.8, seed=24)
    c = ramp(0.55 * k + 0.45 * f, (18, 96, 120), (34, 140, 158), (86, 186, 194), (150, 222, 222)) + 45 * shine[..., None]
    save("crystal", c, 0.6 * k + 0.4 * shine, 2.0, 0.12 + 0.12 * f)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    solid, looks = scene()
    print("solid.obj:", solid.write(OUT / "solid.obj"), "triangles;  looks.obj:", looks.write(OUT / "looks.obj"), "triangles")
    textures()
