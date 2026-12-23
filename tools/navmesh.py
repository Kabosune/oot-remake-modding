#!/usr/bin/env python3
"""A small navigation mesh (.bphnm, where enemies can walk) for a custom map: up to 12 joined faces.

The game's smallest room mesh, SageRoom's, is cut down in place. Its size, types and offsets stay as they are; only the
values below and the item counts change, so no Havok writer is needed. It's read from the user's own dump. The offsets
are for game version 1.1.1 and are checked first. In the game (21 and 22 Dec 2026) a Wolfos and Stalchildren walk on
one level face and reach Link in the arena, a Wolfos on the island, and both on a block world, 6 m above the arrival's
height and 30 m away from it. Three joined faces work too, the middle one a slope of 26.6 or 45 degrees: the
Wolfos goes up and down it (H1, H3, H5, H6).

Layout, read from the game's files (22 Dec 2026): a 0x30-byte Phive header, then a Havok tagfile. Its ITEM section is
a list of (type and flags, offset in DATA, count), 12 bytes each. Joined faces, as in the game's meshes: both have an edge
between the same two points, in opposite directions, and each edge names the other one and its face. The search tree has
6 bytes per node: how far its box is inside its parent's (4 bits a side, squares of 1/226 of the parent's size), then the
face, or for a branch 0x80 and half the way to its second child (the first one follows it).
"""
import math
import struct

SAGE_ROOM = "Phive/NavMesh/SageRoom.Nin_Ounce_NVN2.bphnm.zs"
SIZE, DATA, ITEMS = 6964, 0x50, 0x1940
# item number: (offset in the file, bytes per element, SageRoom's count)
MESH, FACES, EDGES, VERTICES, FACE_DATA, EDGE_DATA, CLUSTER, FACE_CLUSTER, TREE, NODES = 3, 10, 11, 12, 13, 14, 16, 18, 20, 21
LAYOUT = {MESH: (0xF0, None, 1),
          FACES: (0x1D0, 12, 12),
          EDGES: (0x260, 24, 51),
          VERTICES: (0x730, 16, 27),
          FACE_DATA: (0x8E0, 4, 24),         # two numbers per face, all 0
          EDGE_DATA: (0x940, 4, 51),         # one number per edge, all 0
          CLUSTER: (0xAB0, None, 1),         # the one point of the coarse route map: the middle of one of its faces
          FACE_CLUSTER: (0xAD0, 4, 12),      # each face's node in the coarse route map: 0
          TREE: (0xB40, None, 1),
          NODES: (0xB90, 6, 23)}
AT = {i: v[0] for i, v in LAYOUT.items()}
MAX_FACES, MAX_EDGES, MAX_VERTICES = (LAYOUT[i][2] for i in (FACES, EDGES, VERTICES))
MAX_SLOPE = 45.0        # degrees: enemies slide from 50 on (LimitAngleDeg, Enemy_Wolfos's CharacterControllerParam)
FLAT = 0.02             # metres a corner may be off its face's plane


# ---------------------------------------------------------------- the shape

def normal(points):
    """A face's normal, as long as twice its area: up (y above 0) if its corners go counter-clockwise seen from above."""
    n = [0.0, 0.0, 0.0]
    for (x0, y0, z0), (x1, y1, z1) in zip(points, points[1:] + points[:1]):
        n = [n[0] + y0 * z1 - z0 * y1, n[1] + z0 * x1 - x0 * z1, n[2] + x0 * y1 - y0 * x1]
    return n


def face_problems(points):
    """What is wrong with one face, a list of (x, y, z): it has to be flat, convex, face up and be no steeper than MAX_SLOPE."""
    if len(points) < 3:
        return ["needs 3 corners or more"]
    n = normal(points)
    size = math.hypot(*n)
    if size < 1e-6 or n[1] <= 0:
        return ["doesn't face up: its corners have to go counter-clockwise seen from above"]
    n, bad = [v / size for v in n], []
    slope = math.degrees(math.acos(min(n[1], 1.0)))
    if slope > MAX_SLOPE + 0.01:
        bad.append(f"is {slope:.0f} degrees steep, over {MAX_SLOPE:.0f}")
    mid = [sum(p[i] for p in points) / len(points) for i in range(3)]
    if max(abs(sum((p[i] - mid[i]) * n[i] for i in range(3))) for p in points) > FLAT:
        bad.append("isn't flat")
    turn = 0.0
    for a, b, c in zip(points, points[1:] + points[:1], points[2:] + points[:2]):
        ux, uz, vx, vz = b[0] - a[0], b[2] - a[2], c[0] - b[0], c[2] - b[2]
        cross, dot = uz * vx - ux * vz, ux * vx + uz * vz
        if cross < -1e-4 * math.hypot(ux, uz) * math.hypot(vx, vz) or (abs(cross) < 1e-12 and dot <= 0):
            bad.append("isn't convex")
            break
        turn += math.atan2(cross, dot)
    else:
        if abs(turn - 2 * math.pi) > 1e-3:
            bad.append("isn't convex: it goes round more than once")
    return bad


def join(faces):
    """Faces as lists of (x, y, z) -> (vertices, [vertex numbers of each face]). Corners at the same place become one.
    A face listed clockwise is turned round. ValueError if they don't make one joined mesh."""
    vertices, number, loops = [], {}, []
    for k, face in enumerate(faces, 1):
        face = [tuple(float(v) for v in p) for p in face]
        if len(face) >= 3 and normal(face)[1] < 0:
            face = face[::-1]
        bad = face_problems(face)
        if bad:
            raise ValueError(f"face {k} {bad[0]}")
        for p in face:
            key = tuple(round(v, 3) for v in p)
            if key not in number:
                number[key] = len(vertices)
                vertices.append(p)
        loops.append([number[tuple(round(v, 3) for v in p)] for p in face])
        if len(set(loops[-1])) < len(face):
            raise ValueError(f"face {k} has the same corner twice")
    edges = {}
    for k, loop in enumerate(loops, 1):
        for a, b in zip(loop, loop[1:] + loop[:1]):
            if (a, b) in edges:
                raise ValueError(f"faces {edges[a, b]} and {k} lie on the same side of an edge: they overlap")
            edges[a, b] = k
    for (a, b), k in edges.items():
        if (b, a) in edges:
            continue
        p, q = vertices[a], vertices[b]
        d = [y - x for x, y in zip(p, q)]
        for i, v in enumerate(vertices):
            t = sum((v[j] - p[j]) * d[j] for j in range(3)) / sum(x * x for x in d)
            if i not in (a, b) and 0 < t < 1 and math.dist(v, [p[j] + t * d[j] for j in range(3)]) < 0.01:
                raise ValueError(f"face {k} needs a corner of its own at {tuple(round(x, 3) for x in v)}, where another face's corner "
                                 "touches its edge")
    if len(reached(loops)) < len(loops):
        lost = min(set(range(len(loops))) - reached(loops)) + 1
        raise ValueError(f"face {lost} isn't joined to face 1: joined faces share an edge, corner for corner")
    return vertices, loops


def fits(vertices, loops):
    """Is there room for them in SageRoom's file? If not, navfile.py writes one of any size."""
    return len(loops) <= MAX_FACES and sum(map(len, loops)) <= MAX_EDGES and len(vertices) <= MAX_VERTICES


def reached(loops):
    """The faces that can be reached from the first one, from edge to edge."""
    owner = {(a, b): k for k, loop in enumerate(loops) for a, b in zip(loop, loop[1:] + loop[:1])}
    seen, todo = set(), [0] if loops else []
    while todo:
        k = todo.pop()
        if k not in seen:
            seen.add(k)
            todo += [owner[b, a] for a, b in zip(loops[k], loops[k][1:] + loops[k][:1]) if (b, a) in owner]
    return seen


# ---------------------------------------------------------------- writing

def _inset(room, size):
    """The largest step (0 to 15) that moves a side of a box in by no more than `room`, a tenth of a millimetre short of it."""
    return next(n for n in range(15, -1, -1) if n * n / 226 * size <= max(room - 1e-4, 0))


def _tree(boxes, lo, hi):
    """The search tree over [(low corner, high corner)], one per face; lo, hi: all of them together."""
    out = bytearray()

    def node(faces, lo, hi):
        own = [[f(boxes[k][j][i] for k in faces) for i in range(3)] for j, f in ((0, min), (1, max))]
        steps = [(_inset(own[0][i] - lo[i], hi[i] - lo[i]), _inset(hi[i] - own[1][i], hi[i] - lo[i])) for i in range(3)]
        lo, hi = ([lo[i] + (hi[i] - lo[i]) * steps[i][0] ** 2 / 226 for i in range(3)],      # as the game will see it
                  [hi[i] - (hi[i] - lo[i]) * steps[i][1] ** 2 / 226 for i in range(3)])
        at = len(out)
        out.extend(bytes(a << 4 | b for a, b in steps) + bytes(3))
        value, branch = faces[0], 0
        if len(faces) > 1:
            axis = max(range(3), key=lambda i: own[1][i] - own[0][i])
            faces = sorted(faces, key=lambda k: boxes[k][0][axis] + boxes[k][1][axis])
            node(faces[:len(faces) // 2], lo, hi)
            value, branch = (len(out) - at) // 12, 0x80
            node(faces[len(faces) // 2:], lo, hi)
        out[at + 3:at + 6] = bytes((branch | value >> 16, value & 0xFF, value >> 8 & 0xFF))

    node(list(range(len(boxes))), lo, hi)
    return bytes(out)


def write(sage_room, vertices, loops):
    b = bytearray(sage_room)
    if len(b) != SIZE or b[ITEMS - 4:ITEMS] != b"ITEM":
        raise ValueError("SageRoom's navmesh isn't the one from game version 1.1.1")
    edges = [(a, c, k) for k, loop in enumerate(loops) for a, c in zip(loop, loop[1:] + loop[:1])]
    counts = {FACES: len(loops), EDGES: len(edges), VERTICES: len(vertices), FACE_DATA: 2 * len(loops), EDGE_DATA: len(edges),
              FACE_CLUSTER: len(loops), NODES: 2 * len(loops) - 1}
    for i, (at, size, count) in LAYOUT.items():
        if struct.unpack_from("<2I", b, ITEMS + 12 * i + 4) != (at - DATA, count):
            raise ValueError(f"SageRoom's navmesh isn't the one from game version 1.1.1 (item {i})")
        if size:
            b[at:at + size * count] = bytes(size * count)
            struct.pack_into("<I", b, ITEMS + 12 * i + 8, counts[i])
    first = 0
    for k, loop in enumerate(loops):
        struct.pack_into("<iihh", b, AT[FACES] + 12 * k, first, -1, len(loop), 0)    # first edge, no user edges, how many edges
        first += len(loop)
    for k, p in enumerate(vertices):
        struct.pack_into("<4f", b, AT[VERTICES] + 16 * k, *p, 1.0)
    number = {(a, c): i for i, (a, c, _) in enumerate(edges)}
    for i, (a, c, _) in enumerate(edges):                    # from, to, section, the other face's edge and the face; 4: every
        other = number.get((c, a), -1)                       # SageRoom edge's flag
        struct.pack_into("<5iI", b, AT[EDGES] + 24 * i, a, c, -1, other, edges[other][2] if other >= 0 else -1, 4)
    boxes = [[[f(vertices[v][i] for v in loop) for i in range(3)] for f in (min, max)] for loop in loops]
    lo, hi = [min(x[0][i] for x in boxes) for i in range(3)], [max(x[1][i] for x in boxes) for i in range(3)]
    struct.pack_into("<3f", b, AT[MESH] + 0x80, *(v - 1 for v in lo))                 # the mesh's bounds, a metre wider
    struct.pack_into("<3f", b, AT[MESH] + 0x90, *(v + 1 for v in hi))
    middles = [[sum(vertices[v][i] for v in loop) / len(loop) for i in range(3)] for loop in loops]
    middle = [(lo[i] + hi[i]) / 2 for i in range(3)]
    struct.pack_into("<4f", b, AT[CLUSTER], *min(middles, key=lambda p: math.dist(p, middle)), 0)
    struct.pack_into("<Q", b, AT[TREE] + 0x28, 2 * len(loops) - 1)
    struct.pack_into("<8f", b, AT[TREE] + 0x30, *lo, 1, *hi, 1)
    nodes = _tree(boxes, lo, hi)
    b[AT[NODES]:AT[NODES] + len(nodes)] = nodes
    return bytes(b)


def build(sage_room, faces):
    """SageRoom's unpacked .bphnm -> the same file with these joined faces, lists of (x, y, z) in world metres."""
    vertices, loops = join(faces)
    if not fits(vertices, loops):
        raise ValueError(f"{len(loops)} faces, {sum(map(len, loops))} edges and {len(vertices)} corners: there is room for "
                         f"{MAX_FACES}, {MAX_EDGES} and {MAX_VERTICES}")
    return write(sage_room, vertices, loops)


def flat(sage_room, lo, hi, y):
    """SageRoom's unpacked .bphnm -> the same file with one level face from lo (x, z) to hi (x, z), world metres."""
    (x0, z0), (x1, z1) = lo, hi
    return write(sage_room, [(x1, y, z0), (x1, y, z1), (x0, y, z1), (x0, y, z0)], [[2, 1, 0, 3]])


# ---------------------------------------------------------------- reading back

def read(b):
    """A file made here -> {"vertices", "faces": [(first edge, edges)], "edges": [(from, to, edge beyond, face beyond)],
    "groups", "point", "bounds", "box", "nodes"}."""
    if len(b) != SIZE:
        raise ValueError("not a mesh made from SageRoom's")
    n = {i: struct.unpack_from("<I", b, ITEMS + 12 * i + 8)[0] for i in LAYOUT}
    if any(n[i] > LAYOUT[i][2] for i in LAYOUT):
        raise ValueError("more items than there is room for")
    many = lambda i, fmt: [struct.unpack_from(fmt, b, AT[i] + LAYOUT[i][1] * k) for k in range(n[i])]   # noqa: E731
    return {"vertices": many(VERTICES, "<3f"), "faces": [(f[0], f[2]) for f in many(FACES, "<iihh")],
            "edges": [(e[0], e[1], e[3], e[4]) for e in many(EDGES, "<5iI")], "groups": [g for g, in many(FACE_CLUSTER, "<i")],
            "point": struct.unpack_from("<3f", b, AT[CLUSTER]),
            "bounds": (struct.unpack_from("<3f", b, AT[MESH] + 0x80), struct.unpack_from("<3f", b, AT[MESH] + 0x90)),
            "box": (struct.unpack_from("<3f", b, AT[TREE] + 0x30), struct.unpack_from("<3f", b, AT[TREE] + 0x40)),
            "nodes": many(NODES, "<6B"), "counts": n, "tree": struct.unpack_from("<Q", b, AT[TREE] + 0x28)[0]}


def problems(b):
    """What is broken in a file made here, read back from its bytes alone: the rules the game's own meshes follow."""
    try:
        m = read(b)
    except (ValueError, struct.error) as e:
        return [str(e)]
    faces, edges, points, n, bad = m["faces"], m["edges"], m["vertices"], m["counts"], []
    if not faces or n[FACE_DATA] != 2 * len(faces) or n[EDGE_DATA] != len(edges) or n[FACE_CLUSTER] != len(faces) \
            or n[NODES] != 2 * len(faces) - 1 or m["tree"] != n[NODES]:
        bad.append("the counts of its lists don't fit together")
    if [f for f, _ in faces] != [sum(c for _, c in faces[:k]) for k in range(len(faces))] or sum(c for _, c in faces) != len(edges):
        return bad + ["the faces' edges don't follow each other"]
    if any(not 0 <= v < len(points) for e in edges for v in e[:2]):
        return bad + ["an edge names a point that isn't there"]
    owner = [k for k, (_, c) in enumerate(faces) for _ in range(c)]
    corners = []
    for k, (first, count) in enumerate(faces):
        own = edges[first:first + count]
        if any(own[i][1] != own[(i + 1) % count][0] for i in range(count)):
            bad.append(f"face {k + 1}: its edges don't go round it")
        corners.append([points[e[0]] for e in own])
        bad += [f"face {k + 1} {x}" for x in face_problems(corners[-1])]
    here = {(e[0], e[1]) for e in edges}
    for i, (a, c, other, face) in enumerate(edges):
        if other == face == -1:
            if (c, a) in here:
                bad.append(f"edge {i}: another face has the same edge, but they aren't joined")
        elif not 0 <= other < len(edges) or edges[other][2] != i or owner[other] != face or edges[other][:2] != (c, a) or face == owner[i]:
            bad.append(f"edge {i}: its neighbour doesn't point back at it")
    seen, todo = set(), [0]
    while todo:
        k = todo.pop()
        if k not in seen:
            seen.add(k)
            todo += [e[3] for e in edges[faces[k][0]:sum(faces[k])] if 0 <= e[3] < len(faces)]
    if len(seen) < len(faces):
        bad.append("not all faces are joined, but they are one route group")
    if any(m["groups"]):
        bad.append("a face is in a route group that isn't there")
    if not any(math.dist(m["point"], [sum(p[i] for p in c) / len(c) for i in range(3)]) < 0.001 for c in corners):
        bad.append("the route group's point isn't the middle of a face")
    lo, hi = m["box"]
    for i in range(3):
        if abs(lo[i] - min(p[i] for p in points)) > 1e-4 or abs(hi[i] - max(p[i] for p in points)) > 1e-4:
            bad.append("the search tree's box isn't that of the points")
            break
    if any(m["bounds"][0][i] > lo[i] - 0.99 or m["bounds"][1][i] < hi[i] + 0.99 for i in range(3)):
        bad.append("the mesh's bounds are too small")
    leaves, visited, todo = [], set(), [(0, lo, hi)]
    while todo:
        i, lo, hi = todo.pop()
        if i in visited or i >= len(m["nodes"]):
            return bad + ["the search tree's branches don't lead to its nodes"]
        visited.add(i)
        x, y, z, high, low, mid = m["nodes"][i]
        size = [h - l for l, h in zip(lo, hi)]
        lo, hi = ([l + s * (v >> 4) ** 2 / 226 for l, s, v in zip(lo, size, (x, y, z))],
                  [h - s * (v & 15) ** 2 / 226 for h, s, v in zip(hi, size, (x, y, z))])
        value = (high & 0x7F) << 16 | mid << 8 | low
        if high & 0x80:
            todo += [(i + 1, lo, hi), (i + 2 * value, lo, hi)]
            continue
        leaves.append(value)
        if value < len(corners) and any(not lo[j] - 1e-4 <= p[j] <= hi[j] + 1e-4 for p in corners[value] for j in range(3)):
            bad.append(f"face {value + 1} is outside its box in the search tree")
    if sorted(leaves) != list(range(len(faces))) or len(visited) != len(m["nodes"]):
        bad.append("the search tree doesn't have every face once")
    return bad
