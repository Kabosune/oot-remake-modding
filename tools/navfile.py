#!/usr/bin/env python3
"""Writes and reads whole navigation meshes (.bphnm, where enemies can walk): any number of joined faces, in several pieces.

The numbers are ours. What isn't numbers (the Havok type descriptions, names and pointer lists) comes from one of two small
meshes in the user's own dump of game version 1.1.1: SageRoom's, or StalfosWeakStage's for a mesh whose route map has links.
Written this way from their own numbers, all 77 single-scene meshes of the game come out byte for byte (tests/test_navfile.py
with a dump). tools/navmesh.py is the older way, which cuts SageRoom's file down in place: up to 12 faces.

Layout, read from those files (22 Dec 2026): a 0x30-byte Phive header, a Havok tagfile, a 52-byte ending. The tagfile's ITEM
section lists (type and flags, offset in DATA, count), PTCH where in DATA the pointers are, type by type.

  faces     first edge, -1, how many edges, 0
  edges     from, to, -1, the other face's edge, the other face (-1, -1 at a border), 4
  groups    the coarse route map: about 16 joined faces each. Its point is the middle of the face nearest to the group's middle
  links     from group to group, wherever two touch. The cost is the top half of a float. **How the game counts it isn't known:**
            theirs differ by direction. Ours is the distance between the two points
  tree      6 bytes per node: see navmesh.py
"""
import heapq
import struct

import numpy as np

import navmesh

LINKED = "Phive/NavMesh/StalfosWeakStage.Nin_Ounce_NVN2.bphnm.zs"
FACE = np.dtype([("first", "<i4"), ("jumps", "<i4"), ("edges", "<i2"), ("jump_count", "<i2")])
EDGE = np.dtype([("a", "<i4"), ("b", "<i4"), ("section", "<i4"), ("twin", "<i4"), ("face", "<i4"), ("flags", "<u4")])
LINK = np.dtype([("cost", "<u2"), ("flags", "<u2"), ("pad", "<u4"), ("to", "<i4"), ("high", "<i4")])
# the lists: name -> (item number, what one entry is). In a file with links they are item 18, and all from there on are one higher
LISTS = {"faces": (10, FACE), "edges": (11, EDGE), "points": (12, np.dtype("<4f4")), "face_data": (13, np.dtype("<i4")), "edge_data": (14, np.dtype("<i4")),
         "middles": (16, np.dtype("<4f4")), "groups": (17, np.dtype("<2i4")), "group_of": (18, np.dtype("<i4")), "nodes": (21, np.dtype("(6,)u1"))}
MESH, ROUTES, ITERATOR, TREE, IMPL = 3, 4, 15, 19, 20
SIZES = {1: 16, 2: 72, MESH: 224, ROUTES: 152, ITERATOR: 32, TREE: 32, IMPL: 80}       # bytes of the items that aren't lists
ALIGN = {1: 16, 2: 1, 5: 2, 6: 2, 7: 2, 8: 2, 9: 2, ROUTES: 8, ITERATOR: 8, TREE: 8}   # all others: 16
GROUP = 16              # faces per route group, as in the game's meshes (mean 10 to 19)
MARGIN = 328            # bytes the game's size table has on top of a mesh: 304 to 328


def _up(x, n):
    return (x + n - 1) // n * n


def _sections(b, at, end, out):
    while at < end:
        word = struct.unpack_from(">I", b, at)[0]
        size, name = word & 0x3FFFFFFF, b[at + 4:at + 8].decode("latin1")
        if size < 8 or at + size > end:
            raise ValueError("not a .bphnm of game version 1.1.1")
        out[name] = (at + 8, at + size)
        if name in ("TAG0", "INDX"):
            _sections(b, at + 8, at + size, out)
        at += size
    return out


def _open(b):
    """-> (header words, sections, items [[type, offset in the file, count]], linked: number of extra items)"""
    try:
        head = struct.unpack_from("<12I", b)
        s = _sections(b, 0x30, 0x30 + head[6], {})
        items = [list(x) for x in struct.iter_unpack("<3I", b[slice(*s["ITEM"])])]
        for x in items[1:]:
            x[1] += s["DATA"][0]
    except (KeyError, struct.error) as e:
        raise ValueError(f"not a .bphnm of game version 1.1.1 ({e})") from None
    if head[0] != 0x76696850 or len(items) not in (22, 23):
        raise ValueError(f"not a single-scene .bphnm of game version 1.1.1 ({len(items)} items)")
    return head, s, items, len(items) - 22


def _number(item, linked):
    """An item's number in a file with links -> its role (its number without them); the links themselves are role 'links'."""
    return "links" if linked and item == 18 else item - 1 if linked and item > 18 else item


def read(b):
    """-> {every list of LISTS, "links", "lo", "hi" (the points' box), "bounds", "erosion", "extra"} as numbers."""
    b = bytes(b)
    head, s, items, linked = _open(b)
    where = {_number(i, linked): x for i, x in enumerate(items)}
    out = {}
    for name, (role, kind) in [*LISTS.items(), *([("links", ("links", LINK))] if linked else [])]:
        _, at, count = where[role]
        base, shape = kind.subdtype or (kind, ())
        out[name] = np.frombuffer(b, base, count * int(np.prod(shape, dtype=int)), at).reshape((count, *shape))
    if not linked:
        out["links"] = np.zeros(0, LINK)
    mesh, impl = where[MESH][1], where[IMPL][1]
    out["bounds"], out["erosion"] = np.frombuffer(b, "<f4", 8, mesh + 0x80).reshape(2, 4), struct.unpack_from("<f", b, mesh + 0xA0)[0]
    out["lo"], out["hi"] = np.frombuffer(b, "<f4", 8, impl + 0x30).reshape(2, 4)
    out["node_count"] = struct.unpack_from("<q", b, impl + 0x28)[0]
    out["extra"] = b[head[5]:head[5] + head[8]]            # ID-like numbers at the end of some of the game's files; ours have none
    return out


def write(like, m):
    """The mesh `m` (as from `read`) as a file. `like`: SageRoom's file, or StalfosWeakStage's if there are links."""
    like = bytes(like)
    head, s, items, linked = _open(like)
    if bool(len(m["links"])) != bool(linked):
        raise ValueError("a mesh with links needs StalfosWeakStage's file, one without links SageRoom's")
    lists = {role: np.asarray(m[name], kind.base).tobytes() for name, (role, kind) in LISTS.items()} | {"links": m["links"].tobytes()}
    counts = {role: len(m[name]) for name, (role, _) in LISTS.items()} | {"links": len(m["links"])}
    data, moved, new = bytearray(), {}, [(0, 0, 0)] * len(items)
    for i in sorted(range(1, len(items)), key=lambda i: items[i][1]):
        role, (kind, at, count) = _number(i, linked), items[i]
        body = lists.get(role) or like[at:at + SIZES.get(role, count)]          # the rest are texts, a byte per letter
        data += bytes(_up(len(data), ALIGN.get(role, 16)) - len(data))
        moved[i], new[i] = (at, at + len(body) if role not in lists else at, len(data)), (kind, len(data), counts.get(role, count))
        data += body
        if role == MESH:
            struct.pack_into("<8ff", data, len(data) - SIZES[MESH] + 0x80, *np.ravel(m["bounds"]), m["erosion"])
        if role == IMPL:
            struct.pack_into("<q8f", data, len(data) - SIZES[IMPL] + 0x28, len(m["nodes"]), *m["lo"], *m["hi"])
    data += bytes(_up(len(data), 16) - len(data))
    base, end, patches = s["DATA"][0], s["PTCH"][1], b""
    at = s["PTCH"][0]
    while at + 8 <= end:
        kind, count = struct.unpack_from("<2I", like, at)
        spots = [p + base for p in struct.unpack_from(f"<{count}I", like, at + 8)]
        spots = [next(p - a + to for a, z, to in moved.values() if a <= p < z) for p in spots]
        patches += struct.pack(f"<2I{count}I", kind, count, *sorted(spots))
        at += 8 + 4 * count
    section = lambda leaf, name, body: struct.pack(">I", leaf << 30 | len(body) + 8) + name + body      # noqa: E731
    types = like[s["TYPE"][0] - 8:s["TYPE"][1]] if "TYPE" in s else b""
    index = section(1, b"ITEM", b"".join(struct.pack("<3I", *x) for x in new)) + section(1, b"PTCH", patches)
    tag = section(0, b"TAG0", section(1, b"SDKV", like[slice(*s["SDKV"])]) + section(1, b"DATA", bytes(data)) + types + section(0, b"INDX", index))
    tail, extra = like[head[4]:head[4] + head[7]], m.get("extra", b"")
    a = _up(0x30 + len(tag), 8)
    b = _up(a + len(tail), 8)
    out = struct.pack("<12I", *head[:4], a, b, len(tag), len(tail), len(extra), *head[9:]) + tag
    out += bytes(a - len(out)) + tail
    return out + (bytes(b - len(out)) + extra if extra else b"")


# ---------------------------------------------------------------- a mesh from faces

def grouped(twins, owner, middles, size=GROUP):
    """The route groups: each grows from one face over its neighbours, nearest first. -> each face's group."""
    beyond = [[] for _ in middles]
    for f, o in zip(owner.tolist(), twins.tolist()):
        if o >= 0:
            beyond[f].append(o)
    group, count, spot = [-1] * len(middles), 0, middles.tolist()
    members = []
    for seed in range(len(middles)):
        if group[seed] >= 0:
            continue
        todo, own = [(0.0, seed)], []
        while todo and len(own) < size:
            _, f = heapq.heappop(todo)
            if group[f] >= 0:
                continue
            group[f] = count
            own.append(f)
            for o in beyond[f]:
                if group[o] < 0:
                    heapq.heappush(todo, (sum((p - q) ** 2 for p, q in zip(spot[o], spot[seed])), o))
        near = {group[o] for f in own for o in beyond[f]} - {count, -1}
        if len(own) < size // 4 and near:                  # a leftover: joins its smallest neighbour
            into = min(near, key=lambda g: (len(members[g]), g))
            for f in own:
                group[f] = into
            members[into] += own
            continue
        members.append(own)
        count += 1
    return np.array(group, "<i4")


def _nodes(lo, hi, low, high):
    """The search tree over the faces' boxes (low, high: [n, 3]); lo, hi: the box of them all. -> [2n - 1, 6] bytes"""
    out = np.zeros((2 * len(low) - 1, 6), np.uint8)
    steps = np.arange(15, -1, -1) ** 2 / 226.0
    todo = [(0, np.arange(len(low)), np.asarray(lo, float), np.asarray(hi, float))]
    while todo:
        at, own, lo, hi = todo.pop()
        a, b, size = low[own].min(0), high[own].max(0), hi - lo
        inset = lambda room: 15 - np.argmax(steps[:, None] * size <= np.maximum(room - 1e-4, 0), axis=0)    # noqa: E731
        i, j = inset(a - lo), inset(hi - b)
        lo, hi = lo + size * i ** 2 / 226, hi - size * j ** 2 / 226          # as the game will see it
        value, branch = int(own[0]), 0
        if len(own) > 1:
            axis = int(np.argmax(b - a))
            own = own[np.argsort(low[own, axis] + high[own, axis], kind="stable")]
            half = len(own) // 2
            value, branch = half, 0x80                     # the first half takes 2 * half - 1 nodes, right behind this one
            todo += [(at + 2 * half, own[half:], lo, hi), (at + 1, own[:half], lo, hi)]
        out[at] = (*(i << 4 | j), branch | value >> 16, value & 0xFF, value >> 8 & 0xFF)
    return out


def mesh(vertices, loops, erosion=0.4, size=GROUP):
    """Points (x, y, z) and faces (lists of point numbers, counter-clockwise from above) -> a mesh for `write`. Faces that share
    an edge, corner for corner, are joined."""
    points = np.ones((len(vertices), 4), "<f4")
    points[:, :3] = vertices
    counts = np.array([len(f) for f in loops])
    a = np.concatenate([np.asarray(f, int) for f in loops])
    b = np.concatenate([np.roll(np.asarray(f, int), -1) for f in loops])
    first, owner = np.r_[0, np.cumsum(counts)[:-1]], np.repeat(np.arange(len(loops)), counts)
    key, back = a * len(points) + b, b * len(points) + a
    order = np.argsort(key)
    if (np.diff(key[order]) == 0).any():
        raise ValueError("two faces lie on the same side of an edge: they overlap")
    spot = np.minimum(np.searchsorted(key[order], back), len(key) - 1)
    twin = np.where(key[order][spot] == back, order[spot], -1)
    faces, edges = np.zeros(len(loops), FACE), np.zeros(len(a), EDGE)
    faces["first"], faces["jumps"], faces["edges"] = first, -1, counts
    edges["a"], edges["b"], edges["section"], edges["twin"], edges["flags"] = a, b, -1, twin, 4
    edges["face"] = np.where(twin >= 0, owner[twin], -1)
    p = points[:, :3].astype(float)
    middles = np.add.reduceat(p[a], first) / counts[:, None]
    low, high = np.minimum.reduceat(p[a], first), np.maximum.reduceat(p[a], first)
    lo, hi = low.min(0), high.max(0)
    group = grouped(edges["face"], owner, middles, size)
    n = group.max() + 1
    centre = np.stack([np.bincount(group, middles[:, i], n) for i in range(3)], 1) / np.bincount(group, minlength=n)[:, None]
    off = np.linalg.norm(middles - centre[group], axis=1)
    order = np.lexsort((off, group))
    spots = np.zeros((n, 4), "<f4")
    spots[:, :3] = middles[order[np.r_[0, np.flatnonzero(np.diff(group[order])) + 1]]]
    joined = twin >= 0
    pairs = np.stack([group[owner[joined]], group[edges["face"][joined]]], 1)
    pairs = np.unique(pairs[pairs[:, 0] != pairs[:, 1]], axis=0).reshape(-1, 2)
    links = np.zeros(len(pairs), LINK)
    links["to"] = pairs[:, 1]
    far = np.linalg.norm(spots[pairs[:, 0], :3] - spots[pairs[:, 1], :3], axis=1).astype("<f4")
    links["cost"] = np.frombuffer(far.tobytes(), "<u4") >> 16
    many = np.bincount(pairs[:, 0], minlength=n)
    return {"faces": faces, "edges": edges, "points": points, "face_data": np.zeros(2 * len(loops), "<i4"), "edge_data": np.zeros(len(a), "<i4"),
            "middles": spots, "groups": np.stack([np.r_[0, np.cumsum(many)[:-1]], many], 1).astype("<i4"), "group_of": group, "links": links,
            "nodes": _nodes(lo, hi, low, high), "lo": np.r_[lo, 1.0], "hi": np.r_[hi, 1.0],
            "bounds": np.array([[*(lo - 1), 0], [*(hi + 1), 0]]), "erosion": erosion}


def build(sage_room, linked, vertices, loops):
    """-> the file. sage_room, linked: the unpacked game files navmesh.SAGE_ROOM and LINKED."""
    m = mesh(vertices, loops)
    return write(linked if len(m["links"]) else sage_room, m)


# ---------------------------------------------------------------- checks

def pieces(m):
    """Each face's piece: faces that can be reached from one another have the same number."""
    e, owner = m["edges"], np.repeat(np.arange(len(m["faces"])), m["faces"]["edges"])
    a, b = owner[e["face"] >= 0], e["face"][e["face"] >= 0]
    return connected(len(m["faces"]), a, b)


def connected(n, a, b):
    """n things and links a[i] - b[i] -> the lowest number each can reach."""
    p = np.arange(n)
    while True:
        q = p.copy()
        low = np.minimum(p[a], p[b])
        np.minimum.at(q, p[a], low)
        np.minimum.at(q, p[b], low)
        q = q[q]
        if (q == p).all():
            return p
        p = q


def problems(raw):
    """What is broken in a mesh file, read back from its bytes: the rules the game's own meshes follow."""
    try:
        m = read(raw)
    except (ValueError, struct.error) as e:
        return [str(e)]
    f, e, p, bad = m["faces"], m["edges"], m["points"][:, :3].astype(float), []
    n, groups = len(f), len(m["groups"])
    if not n or len(m["face_data"]) != 2 * n or len(m["edge_data"]) != len(e) or len(m["group_of"]) != n or len(m["nodes"]) != 2 * n - 1 \
            or m["node_count"] != 2 * n - 1 or len(m["middles"]) != groups:
        return ["the counts of its lists don't fit together"]
    if (f["edges"] < 3).any() or f["edges"].sum() != len(e) or (f["first"] != np.r_[0, np.cumsum(f["edges"])[:-1]]).any():
        return ["the faces' edges don't follow each other"]
    if min(e["a"].min(), e["b"].min()) < 0 or max(e["a"].max(), e["b"].max()) >= len(p) or not np.isfinite(p).all():
        return ["an edge names a point that isn't there"]
    if (e["twin"] >= len(e)).any() or (e["face"] >= n).any() or ((e["twin"] < 0) != (e["face"] < 0)).any():
        return ["an edge names a neighbour that isn't there"]
    owner, number = np.repeat(np.arange(n), f["edges"]), np.arange(len(e))
    following = np.where(number + 1 < f["first"][owner] + f["edges"][owner], number + 1, f["first"][owner])
    if (e["b"] != e["a"][following]).any():
        bad.append(f"face {owner[np.argmax(e['b'] != e['a'][following])] + 1}: its edges don't go round it")
    j = number[e["twin"] >= 0]
    t = e["twin"][j]
    if ((e["twin"][t] != j) | (e["face"][j] != owner[t]) | (e["a"][j] != e["b"][t]) | (e["b"][j] != e["a"][t]) | (owner[t] == owner[j])).any():
        bad.append("an edge's neighbour doesn't point back at it")
    key = e["a"].astype(np.int64) * len(p) + e["b"]
    if len(np.unique(key)) != len(key):
        bad.append("two faces lie on the same side of an edge")
    lonely = e["twin"] < 0
    if np.isin(e["b"][lonely].astype(np.int64) * len(p) + e["a"][lonely], key).any():
        bad.append("two faces have the same edge, but they aren't joined")
    a, b, c = p[e["a"]], p[e["b"]], p[e["b"][following]]
    first = f["first"]
    normal = np.add.reduceat(np.cross(a, b), first)
    size = np.linalg.norm(normal, axis=1)
    if (size < 1e-6).any() or (normal[:, 1] <= 0).any():
        return bad + ["a face doesn't face up"]
    normal /= size[:, None]
    steep = np.degrees(np.arccos(np.minimum(normal[:, 1], 1)))
    if steep.max() > navmesh.MAX_SLOPE + 0.01:
        bad.append(f"face {steep.argmax() + 1} is {steep.max():.0f} degrees steep, over {navmesh.MAX_SLOPE:.0f}")
    middles = np.add.reduceat(a, first) / f["edges"][:, None]
    if np.abs(((a - middles[owner]) * normal[owner]).sum(1)).max() > navmesh.FLAT:
        bad.append("a face isn't flat")
    u, v = (b - a)[:, [0, 2]], (c - b)[:, [0, 2]]
    cross, dot = u[:, 1] * v[:, 0] - u[:, 0] * v[:, 1], (u * v).sum(1)
    turn = np.add.reduceat(np.arctan2(cross, dot), first)
    if (cross < -1e-4 * np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1)).any() or np.abs(turn - 2 * np.pi).max() > 1e-3:
        bad.append("a face isn't convex")
    lo, hi = m["lo"][:3].astype(float), m["hi"][:3].astype(float)
    low, high = np.minimum.reduceat(a, first), np.maximum.reduceat(a, first)
    if max(np.abs(lo - low.min(0)).max(), np.abs(hi - high.max(0)).max()) > 1e-3:
        bad.append("the search tree's box isn't that of the points")
    if (m["bounds"][0, :3] > lo - 0.99).any() or (m["bounds"][1, :3] < hi + 0.99).any():
        bad.append("the mesh's bounds are too small")
    leaves, seen, todo, nodes = [], set(), [(0, tuple(lo), tuple(hi))], m["nodes"].tolist()
    low, high = low.tolist(), high.tolist()
    while todo:
        i, l, h = todo.pop()
        if i in seen or i >= len(nodes):
            return bad + ["the search tree's branches don't lead to its nodes"]
        seen.add(i)
        x = nodes[i]
        l, h = ([l[k] + (h[k] - l[k]) * (x[k] >> 4) ** 2 / 226 for k in range(3)], [h[k] - (h[k] - l[k]) * (x[k] & 15) ** 2 / 226 for k in range(3)])
        value = (x[3] & 0x7F) << 16 | x[5] << 8 | x[4]
        if x[3] & 0x80:
            todo += [(i + 1, l, h), (i + 2 * value, l, h)]
            continue
        leaves.append(value)
        if value < n and any(low[value][k] < l[k] - 1e-3 or high[value][k] > h[k] + 1e-3 for k in range(3)):
            bad.append(f"face {value + 1} is outside its box in the search tree")
    if len(leaves) != n or set(leaves) != set(range(n)):
        bad.append("the search tree doesn't have every face once")
    g, links = m["group_of"], m["links"]
    if g.min() < 0 or len(np.unique(g)) != groups or g.max() >= groups:
        return bad + ["a face is in a route group that isn't there, or a group has no face"]
    if m["groups"][:, 1].sum() != len(links) or (m["groups"][:, 0] != np.r_[0, np.cumsum(m["groups"][:, 1])[:-1]]).any():
        return bad + ["the route groups' links don't follow each other"]
    joined = {(x, y) for x, y in zip(g[owner[j]].tolist(), g[e["face"][j]].tolist()) if x != y}
    if set(zip(np.repeat(np.arange(groups), m["groups"][:, 1]).tolist(), links["to"].tolist())) != joined or len(links) != len(joined):
        bad.append("the links between the route groups aren't where they touch")
    inside = g[owner[j]] == g[e["face"][j]]
    parts = connected(n, owner[j][inside], e["face"][j][inside])
    if len(np.unique(parts)) != groups:
        bad.append("a route group is in two pieces")
    off = np.full(groups, np.inf)
    np.minimum.at(off, g, np.linalg.norm(middles - m["middles"][g, :3], axis=1))
    if off.max() > 1e-3:
        bad.append("a route group's point isn't the middle of one of its faces")
    return bad
