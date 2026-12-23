#!/usr/bin/env python3
"""Where enemies can walk on blocks: level ground and 1 m steps, for tools/kaemap.py's `[enemy_hills]`.

Every column of blocks with 2 m free above it is ground. Over a 1 m step the ground gets an invisible slope that only
enemies touch, one block long (45 degrees, seen to work in H6). It lies on the lower block:

  one side higher          a ramp
  two sides, a corner      an inner corner: two slopes that meet in a valley
  only a corner higher     an outer corner: two slopes that meet in a ridge
  opposite corners         a saddle: four slopes that meet in the middle
  all four corners higher  a lid: a ditch one block wide, or a hole, is walked over

So all slopes are 45 degrees. Ground that would need more (a hillside that climbs both ways at once) is left out, and so are
steps of 2 m.

**Width: at least two blocks.** The Wolfos's body has a radius of 1 m, so between two walls it needs 2 m. Its middle has to
fit on a corner between four blocks that are all ground and joined; it goes from one such corner to the next. Where there is
no such way, the mesh is cut. The mesh itself ends 0.4 m from walls and drops, as in 66 of the game's 77 meshes.

Everything is in blocks, x east, y up, z towards the camera; kaemap.py adds where the grid lies.
"""
import numpy as np

SUB = (0.0, 0.4, 0.6, 1.0)     # each block is cut here, so the 0.4 m margin and the slopes' diagonals fall on corners
SIDES = ((1, 0), (0, 1), (-1, 0), (0, -1))                 # +x, +z, -x, -z
CORNERS = ((0, 0), (1, 0), (1, 1), (0, 1))
ENDS = ((1, 2), (2, 3), (3, 0), (0, 1))                    # the corners at the ends of each side
ROOM = 2                # blocks free above the ground: a Wolfos is 1.82 m tall, its body 2 m
LONGEST = 16            # blocks a face may be long
MOST_EDGES = 24         # the game's faces have up to 36
SMALLEST = 25           # blocks: smaller pieces of ground are left out


def voxels(boxes):
    """[(low corner, high corner)] in blocks -> (full, touched, origin): grids [x, y, z] of the blocks that are filled and of
    those a box touches at all. Boxes needn't lie on the grid; a block they only fill partly is in the way, but no ground."""
    lo, hi = np.array([b[0] for b in boxes], float), np.array([b[1] for b in boxes], float)
    origin = np.floor(lo.min(0) + 1e-6).astype(int) - 1
    size = np.ceil(hi.max(0) - 1e-6).astype(int) - origin + 5
    full, touched = np.zeros(size, bool), np.zeros(size, bool)
    inner = np.ceil(lo - 1e-6).astype(int) - origin, np.floor(hi + 1e-6).astype(int) - origin
    outer = np.floor(lo + 1e-6).astype(int) - origin, np.ceil(hi - 1e-6).astype(int) - origin
    for grid, (a, b) in ((full, inner), (touched, outer)):
        for (x0, y0, z0), (x1, y1, z1) in zip(a, b):
            grid[x0:max(x1, x0), y0:max(y1, y0), z0:max(z1, z0)] = True
    return full, touched, origin


class Ground:
    """The ground enemies can use. cells: [n, 3], the block of air right above each piece of ground."""

    def __init__(self, full, touched, inside=None):
        """inside: [x, z] columns that count, or None for all."""
        free = ~touched
        top = np.zeros_like(full)
        top[:, 1:-ROOM] = full[:, :-ROOM - 1]
        for k in range(ROOM):
            top[:, 1:-ROOM] &= free[:, 1 + k:-ROOM + k]
        if inside is not None:
            top &= inside[:, None, :]
        top[[0, -1]] = False
        top[:, :, [0, -1]] = False
        self.touched = touched
        self.cells = np.argwhere(top)
        n = len(self.cells)
        self.number = np.full(full.shape, -1)
        self.number[top] = np.arange(n)
        x, y, z = self.cells.T
        self.high_room = free[x, np.minimum(y + ROOM, full.shape[1] - 1), z]           # room for a slope on it
        self.beside = np.full((n, 4), -1)                                               # the ground on each side, up to 1 m off
        for s, (dx, dz) in enumerate(SIDES):
            for step in (0, 1, -1):
                other = self.number[x + dx, np.clip(y + step, 0, full.shape[1] - 1), z + dz]
                ok = other >= 0
                if step == 1:
                    ok &= self.high_room
                if step == -1:
                    ok &= self.high_room[other]
                self.beside[ok, s] = other[ok]
        self._settle()

    def _settle(self):
        """Take ground away until all that is left has slopes of 45 degrees and is wide enough."""
        n = len(self.cells)
        keep = np.ones(n, bool)
        while True:
            self.beside[~keep] = -1
            self.beside[(self.beside >= 0) & ~keep[self.beside]] = -1
            self._corners()
            good = keep & (self.raised <= 1).all(1) & (self.high_room | (self.raised == 0).all(1))
            if (good != keep).any():
                keep = good
                continue
            # a side is only a way if the body's middle fits at one of its ends
            cut = np.stack([(self.beside[:, s] >= 0) & ~self.open[:, a] & ~self.open[:, b] for s, (a, b) in enumerate(ENDS)], 1)
            good = keep & self.open.any(1)
            if not cut.any() and (good == keep).all():
                break
            self.beside[cut] = -1
            keep = good
        self.keep = keep

    def _corners(self):
        """corner: the height at each block's four corners is that of the highest ground joined there. open: does the
        body's middle fit there, with ground joined all round?"""
        n, y = len(self.cells), self.cells[:, 1]
        group = np.arange(4 * n).reshape(n, 4)
        # going round a corner: corner k of a block is reached over side s, where it is corner k2
        links = []
        for s, ends in enumerate(ENDS):
            have = np.flatnonzero(self.beside[:, s] >= 0)
            for k in ends:
                x, z = np.subtract(CORNERS[k], SIDES[s])
                k2 = CORNERS.index((int(x), int(z)))
                links.append((4 * have + k, 4 * self.beside[have, s] + k2))
        a, b = (np.concatenate(v) for v in zip(*links))
        flat = group.ravel().copy()
        while True:
            low = np.minimum(flat[a], flat[b])
            new = flat.copy()
            np.minimum.at(new, a, low)
            np.minimum.at(new, b, low)
            new = new[new]
            if (new == flat).all():
                break
            flat = new
        height = np.full(4 * n, -1)
        np.maximum.at(height, flat, np.repeat(y, 4))
        self.raised = (height[flat].reshape(n, 4) - y[:, None])
        ways = np.zeros(4 * n, int)                        # four blocks round a corner, each joined to the next: 8 half links
        np.add.at(ways, flat[a], 1)
        self.open = (ways[flat] == 8).reshape(n, 4)

    def pieces(self):
        """Each block's piece: the lowest number of the ground it is joined to."""
        n = len(self.cells)
        a, s = np.nonzero(self.beside >= 0)
        p, b = np.arange(n), self.beside[a, s]
        while True:
            low, q = np.minimum(p[a], p[b]), p.copy()
            np.minimum.at(q, a, low)
            np.minimum.at(q, b, low)
            q = q[q]
            if (q == p).all():
                return p
            p = q

    def drop_small(self, smallest=SMALLEST):
        p = self.pieces()
        size = np.bincount(p[self.keep], minlength=len(p))
        gone = self.keep & (size[p] < smallest)
        self.keep &= ~gone
        self.beside[gone] = -1

    # ------------------------------------------------------------ the surface

    def kind(self, i):
        """The slopes on block i: [(which part, dx, dz, height at (0, 0))], see `part`."""
        up = tuple(int(v) for v in self.raised[i])
        return SURFACES[up]

    def heights(self):
        """The lowest point of each block and its highest, for checks."""
        return self.cells[:, 1] + self.raised.min(1), self.cells[:, 1] + self.raised.max(1)


def _surface(up):
    """The slopes over a block whose corners are raised by `up` (0 or 1 each) -> (how it is cut, [(dx, dz, c)] per part), where a
    part's height is dx * x + dz * z + c. Cuts: "" none, "/" along x = z, "\\" along x + z = 1, "x" both."""
    n = sum(up)
    if n in (0, 4):
        return "", [(0, 0, n // 4)]
    if n == 2 and up[0] != up[2]:                          # two neighbours: a ramp
        dx, dz = (up[1] + up[2] - up[0] - up[3]) // 2, (up[2] + up[3] - up[0] - up[1]) // 2
        return "", [(dx, dz, up[0])]
    if n == 2:                                             # opposite corners: parts below, right, above and left of the middle
        a = up[0]
        return "x", [(1 - 2 * a, 0, a), (0, 2 * a - 1, 1 - a), (2 * a - 1, 0, 1 - a), (0, 1 - 2 * a, a)]
    odd = up.index(1 if n == 1 else 0)                     # one corner differs: the ridge or valley starts there
    side = 1 if n == 1 else -1                             # seen from that corner: 1 - max(x, z), or max(x, z)
    x, z = CORNERS[odd]
    sx, sz, base = (1 - 2 * x) * -side, (1 - 2 * z) * -side, 1 if n == 1 else 0
    along_x, along_z = (sx, 0, base - sx * x), (0, sz, base - sz * z)
    if odd in (0, 2):                                      # cut "/": first the part with x > z, then x < z
        return "/", [along_x, along_z] if odd == 0 else [along_z, along_x]
    # cut "\": first the part with x + z < 1, then x + z > 1. Corner 1 is (1, 0), corner 3 (0, 1)
    return "\\", [along_x, along_z] if odd == 1 else [along_z, along_x]


SURFACES = {tuple(k >> i & 1 for i in range(4)): _surface(tuple(k >> i & 1 for i in range(4))) for k in range(16)}


def height(up, x, z):
    """How far the slope over a block with these raised corners is above the block, at x, z (0 to 1)."""
    cut, parts = SURFACES[tuple(up)]
    k = {"": 0, "/": 0 if x >= z else 1, "\\": 0 if x + z <= 1 else 1,
         "x": (0 if x + z <= 1 else 1) if x >= z else (3 if x + z <= 1 else 2)}[cut]
    a, b, c = parts[k]
    return a * x + b * z + c


def _cut(kind, i, j, last):
    """The pieces of square (i, j) of a last x last raster on a block that is cut like `kind`: [(corners in raster steps, part)],
    counter-clockwise seen from above. A saddle's middle square also has the point "m"."""
    a, b, c, d = (i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)
    if kind == "/" and i == j:
        return [((a, c, b), 0), ((a, d, c), 1)]
    if kind == "\\" and i + j == last - 1:
        return [((a, d, b), 0), ((b, d, c), 1)]
    if kind == "x":
        if i == j and i + j == last - 1:
            return [((a, "m", b), 0), ((b, "m", c), 1), ((c, "m", d), 2), ((d, "m", a), 3)]
        if i == j:
            low = i + j < last - 1
            return [((a, c, b), 0 if low else 1), ((a, d, c), 3 if low else 2)]
        if i + j == last - 1:
            right = i > j
            return [((a, d, b), 0 if right else 3), ((b, d, c), 1 if right else 2)]
        return [((a, d, c, b), (0 if i + j < last - 1 else 1) if i > j else (3 if i + j < last - 1 else 2))]
    part = 0 if kind == "" else (0 if i > j else 1) if kind == "/" else (0 if i + j < last - 1 else 1)
    return [((a, d, c, b), part)]


def _joined_rectangles(squares, longest):
    """{(plane, i, j)} of a raster -> rectangles [(plane, i0, j0, i1, j1)] that cover each square once."""
    left, out = set(squares), []
    for plane, i, j in sorted(squares):
        if (plane, i, j) not in left:
            continue
        sizes = []
        for first in (0, 1):                               # try along z first, then along x, and keep the larger
            w = h = 1
            if first == 0:
                while h < longest and (plane, i, j + h) in left:
                    h += 1
                while w < longest and all((plane, i + w, j + k) in left for k in range(h)):
                    w += 1
            else:
                while w < longest and (plane, i + w, j) in left:
                    w += 1
                while h < longest and all((plane, i + k, j + h) in left for k in range(w)):
                    h += 1
            sizes.append((w * h, min(w, h), w, h))
        _, _, w, h = max(sizes)
        left -= {(plane, i + p, j + q) for p in range(w) for q in range(h)}
        out.append((plane, i, j, i + w, j + h))
    return out


def _at(step):
    """A raster number of the mesh -> blocks."""
    return step // 3 + SUB[step % 3]


def faces(ground):
    """The walking mesh: (points [(x, y, z)] in blocks, faces as lists of point numbers, counter-clockwise from above)."""
    squares, odd = set(), []                               # planes are (dx, dz, height at x = z = 0)
    for i in np.flatnonzero(ground.keep):
        x, y, z = (int(v) for v in ground.cells[i])
        cut, parts = ground.kind(i)
        planes = [(a, b, y + c - a * x - b * z) for a, b, c in parts]
        gone = set()
        for s, ends in enumerate(ENDS):
            if ground.beside[i, s] < 0:
                gone |= {((2, k), (k, 2), (0, k), (k, 0))[s] for k in range(3)}
        room = [bool(v) for v in ground.open[i]]
        gone |= {(2 * CORNERS[k][0], 2 * CORNERS[k][1]) for k in range(4) if not room[k]}
        if sum(room) == 2 and room[0] == room[2]:          # two corners across from each other: the body can't get from one to the other
            gone.add((1, 1))
        for p in range(3):
            for q in range(3):
                if (p, q) not in gone:
                    for shape, part in _cut(cut, p, q, 3):
                        if len(shape) == 4:
                            squares.add((planes[part], 3 * x + p, 3 * z + q))
                        else:
                            odd.append((planes[part], [v if v == "m" else (3 * x + v[0], 3 * z + v[1]) for v in shape], (x + .5, z + .5)))
    points, number, shapes = [], {}, []

    def point(plane, u, w, where=None):
        px, pz = where or (_at(u), _at(w))
        key = (px, round(plane[0] * px + plane[1] * pz + plane[2], 3), pz)
        if key not in number:
            number[key] = len(points)
            points.append(key)
        return number[key]

    flat = []                                              # each shape's plane
    for plane, i0, j0, i1, j1 in _joined_rectangles(squares, 3 * LONGEST):
        flat.append(plane)
        shapes.append([point(plane, *v) for v in ((i0, j0), (i0, j1), (i1, j1), (i1, j0))])
    for plane, shape, middle in odd:
        flat.append(plane)
        shapes.append([point(plane, 0, 0, middle) if v == "m" else point(plane, *v) for v in shape])
    return _tidy(points, _merged(points, *_whole(points, shapes, flat)))


def _straight(a, b, c):
    """Seen from above, going a -> b -> c: above 0 a left turn on the map as faces go round, 0 straight on."""
    return (b[2] - a[2]) * (c[0] - b[0]) - (b[0] - a[0]) * (c[2] - b[2])


def _merged(points, shapes, planes):
    """Joins neighbours in the same plane wherever the two together are still convex, along their longest edges first."""
    owner = {(a, b): f for f, v in enumerate(shapes) for a, b in zip(v, v[1:] + v[:1])}
    length = lambda e: abs(points[e[0]][0] - points[e[1]][0]) + abs(points[e[0]][2] - points[e[1]][2])     # noqa: E731
    shared = sorted((e for e, f in owner.items() if e[0] < e[1] and e[::-1] in owner and planes[f] == planes[owner[e[::-1]]]),
                    key=lambda e: (-length(e), e))
    for a, b in shared:
        f, g = owner.get((a, b)), owner.get((b, a))
        if f is None or g is None or f == g:
            continue
        one, two = shapes[f], shapes[g]
        i, j = one.index(a), two.index(b)
        one, two = one[i:] + one[:i], two[j:] + two[:j]    # a b ... and b a ...
        first, last = 0, 1                                 # the shared way in `one`: from one[first] to one[last], first counts back
        while last < min(len(one), len(two)) - 1 and one[last + 1] == two[-last]:
            last += 1
        while last - first < min(len(one), len(two)) - 1 and one[first - 1] == two[2 - first]:
            first -= 1
        rest = one[last:] + one[:1] if first == 0 else one[last:first + len(one) + 1]
        gone = set(one) - set(rest)
        start, end = rest[-1], rest[0]                     # the face goes on from `start` through `two` to `end`
        k = two.index(start)
        other = (two[k:] + two[:k])
        other = other[1:other.index(end)]
        new = rest + other
        if gone & set(new) or len(new) != len(set(new)) or len(new) > MOST_EDGES or set(rest[1:-1]) & set(two):
            continue
        n, at = len(new), [new.index(start), new.index(end)]
        if any(_straight(points[new[t - 1]], points[new[t]], points[new[(t + 1) % n]]) < -1e-9 for t in at):
            continue
        for v in (one, two):
            for e in zip(v, v[1:] + v[:1]):
                del owner[e]
        shapes[f], shapes[g] = new, None
        for e in zip(new, new[1:] + new[:1]):
            owner[e] = f
    return [v for v in shapes if v]


def _tidy(points, shapes):
    """Leaves out corners no face turns at, and points no face has. -> (points, shapes)"""
    turns = [False] * len(points)
    for v in shapes:
        for a, b, c in zip(v[-1:] + v[:-1], v, v[1:] + v[:1]):
            if _straight(points[a], points[b], points[c]) > 1e-9:
                turns[b] = True
    number, new, out = {}, [], []
    for v in shapes:
        for k in v:
            if turns[k] and k not in number:
                number[k] = len(new)
                new.append(points[k])
        out.append([number[k] for k in v if turns[k]])
    return new, out


def _whole(points, shapes, planes):
    """Give every face a corner wherever another face's corner touches its side, and split faces that get too many."""
    rows, columns = {}, {}
    for k, (x, y, z) in enumerate(points):
        rows.setdefault(z, []).append((x, y, k))
        columns.setdefault(x, []).append((z, y, k))
    for lines in (rows, columns):
        for v in lines.values():
            v.sort()
    from bisect import bisect_left, bisect_right

    def between(a, b):
        p, q = points[a], points[b]
        if p[2] == q[2]:
            line, s, t = rows[p[2]], p[0], q[0]
        elif p[0] == q[0]:
            line, s, t = columns[p[0]], p[2], q[2]
        else:
            return []                                      # a diagonal: as short as they get
        lo, hi = min(s, t), max(s, t)
        own = line[bisect_right(line, (lo, np.inf, 0)):bisect_left(line, (hi, -np.inf, 0))]
        own = [k for u, y, k in own if abs(p[1] + (q[1] - p[1]) * (u - s) / (t - s) - y) < 1e-3]
        return own if t > s else own[::-1]

    out, flat = [], []
    for shape, plane in zip(shapes, planes):
        full = [k for a, b in zip(shape, shape[1:] + shape[:1]) for k in (a, *between(a, b))]
        if len(full) > MOST_EDGES and len(shape) == 4:
            out += _halved(points, shape, between)
        else:
            out.append(full)
        flat += [plane] * (len(out) - len(flat))
    return out, flat


def _halved(points, shape, between):
    """A rectangle with many corners as a fan of convex strips between corners of its two longer sides."""
    a, b, c, d = shape
    if len(between(a, b)) + len(between(c, d)) < len(between(b, c)) + len(between(d, a)):
        a, b, c, d = b, c, d, a
    one, two = [a, *between(a, b), b], [d, *between(d, c), c]             # two sides, both running the same way
    ends = {0: [*between(d, a)], 1: [*between(b, c)]}
    out, i, j = [], 0, 0
    while i < len(one) - 1 or j < len(two) - 1:
        i2, j2 = min(i + MOST_EDGES // 2 - 2, len(one) - 1), min(j + MOST_EDGES // 2 - 2, len(two) - 1)
        face = one[i:i2 + 1] + (ends[1] if i2 == len(one) - 1 and j2 == len(two) - 1 else []) + two[j:j2 + 1][::-1]
        if i == j == 0:
            face += ends[0]
        out.append(face)
        i, j = i2, j2
    return out


def ramps(ground):
    """What the enemies' slopes are made of: triangles [n, 3, 3] in blocks, facing up, with sides down to the blocks that face
    out. Level ground needs none: there the blocks themselves carry them."""
    squares, out = set(), []

    def flat_shape(plane, corners):
        v = [(x, plane[0] * x + plane[1] * z + plane[2], z) for x, z in corners]
        out.extend((v[0], v[k], v[k + 1]) for k in range(1, len(v) - 1))

    for i in np.flatnonzero(ground.keep & ground.raised.any(1)):
        x, y, z = (int(v) for v in ground.cells[i])
        cut, parts = ground.kind(i)
        planes = [(a, b, y + c - a * x - b * z) for a, b, c in parts]
        for shape, part in _cut(cut, 0, 0, 1):
            if len(shape) == 4:
                squares.add((planes[part], x, z))
            else:
                flat_shape(planes[part], [(x + .5, z + .5) if v == "m" else (x + v[0], z + v[1]) for v in shape])
        for s, (a, b) in enumerate(ENDS):
            up = ground.raised[i, a], ground.raised[i, b]
            dx, dz = SIDES[s]
            if ground.beside[i, s] >= 0 or not any(up) or ground.touched[x + dx, y, z + dz]:
                continue                                   # the slope goes on there, or a block closes it
            p, q = ((x + CORNERS[k][0], z + CORNERS[k][1]) for k in (a, b))
            side = [(p[0], y, p[1]), (q[0], y, q[1])] + [(v[0], y + 1, v[1]) for v, h in ((q, up[1]), (p, up[0])) if h]
            normal = np.cross(np.subtract(side[1], side[0]), np.subtract(side[2], side[0]))
            if normal[0] * dx + normal[2] * dz < 0:
                side = side[::-1]
            out.extend((side[0], side[k], side[k + 1]) for k in range(1, len(side) - 1))
    for plane, i0, j0, i1, j1 in _joined_rectangles(squares, LONGEST):
        flat_shape(plane, ((i0, j0), (i0, j1), (i1, j1), (i1, j0)))
    return np.array(out, float).reshape(-1, 3, 3)


def slope_at(ground, i, x, z):
    """The height enemies stand at on block i, at x, z (0 to 1) on it."""
    return ground.cells[i, 1] + height(ground.raised[i], x, z)
