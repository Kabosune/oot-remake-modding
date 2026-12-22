#!/usr/bin/env python3
"""Read, rewrite and generate the game's collision mesh files (.bphsh, Havok 2025.2 hknpMeshShape).

    python3 tools/phsh.py info  <file.bphsh>                        sections, triangles, materials
    python3 tools/phsh.py check <file.bphsh> [...]                  rewrite and compare bytes, then check the search trees
    python3 tools/phsh.py obj   <file.bphsh> <out.obj>              collision as a model
    python3 tools/phsh.py make  <in.obj> <template.bphsh> <out>     collision from an OBJ in metres (Y up)

Files must be decompressed (.zs removed, dictionary zs.zsdic). `make` takes the type table, the first material and its
layer mask from the template, a file out of your own dump. Layout: https://epd.zeldamods.org/wiki/Bphsh (an older Havok),
corrected against the game's files. Needs numpy. In the game (21 Dec 2026): Link
stands on a mesh made here, walks up a ramp of about 28 degrees and stops at two pillars.
"""
import bisect
import struct
import sys

import numpy as np

U, P = struct.unpack_from, struct.pack
BASE = 0x50                       # hknpMeshShape inside the file; offsets below are from here
PARTS = (("bvh", 0x2F, 28), ("prim", 0x31, 4), ("vert", 0x12, 1), ("inter", 0x12, 1))   # name, tagfile type, item size


# ---------------------------------------------------------------- reading

def split(d):
    """The file as its raw parts, enough for serialize() to give back the same bytes."""
    if d[:5] != b"Phive" or d[0x3C:0x48] != b"SDKV20250200" or d[BASE + 0x18] != 7:
        raise ValueError("not a Havok 2025.2 mesh shape (.bphsh)")

    def view(o, size, cnt=None):          # offsets count from the field that holds them
        off, n = U("<ii", d, o)
        n = n if cnt is None else U("<i", d, cnt)[0]
        return d[o + off:o + off + n * size]

    mat, mask, end, _, nmat, nmask = U("<6I", d, 0x10)
    t = 0x48 + (U(">I", d, 0x48)[0] & 0x3FFFFFFF)
    so, ns = U("<ii", d, BASE + 0x88)
    secs = []
    for i in range(ns):
        o = BASE + 0x88 + so + 64 * i
        s = {nm: view(o + 8 * k, sz) for k, (nm, _, sz) in enumerate(PARTS)}
        s["tail"] = d[o + 32:o + 64]
        secs.append(s)
    return dict(types=d[t:t + (U(">I", d, t)[0] & 0x3FFFFFFF)], head=d[BASE:BASE + 0xA0], tags=view(BASE + 0x60, 8),
                nodes=view(BASE + 0x68, 128, BASE + 0x70), secs=secs, mat=d[mat:mat + nmat], mask=d[mask:mask + nmask])


def section(s):
    """Decoded section: vertices in 1/512 m, primitives (a, b, c, d; c == d is a triangle), tree nodes, box scale."""
    off = np.array(U("<3i", s["tail"], 0))
    v = np.frombuffer(s["vert"], "<u2", len(s["vert"]) // 6 * 3).reshape(-1, 3).astype(np.int64) + off
    return (v, np.frombuffer(s["prim"], "u1").reshape(-1, 4), np.frombuffer(s["bvh"], "u1").reshape(-1, 28),
            np.array(U("<3f", s["tail"], 12)), np.array(U("<3h", s["tail"], 24)))


def triangles(a):
    """All triangles (N x 3 x 3, in 1/512 m) and each one's material number."""
    tags = [U("<IH", a["tags"], i) for i in range(0, len(a["tags"]), 8)]
    keys = [t[0] for t in tags]
    out, mats = [], []
    for i, s in enumerate(a["secs"]):
        v, prim, *_ = section(s)
        for k, p in enumerate(prim):
            m = tags[bisect.bisect_right(keys, i << 9 | k << 1) - 1][1]
            for t in [(p[0], p[1], p[2])] + ([(p[0], p[2], p[3])] if p[2] != p[3] else []):
                out.append(v[list(t)])
                mats.append(m)
    return np.array(out), np.array(mats)


# ---------------------------------------------------------------- writing

def serialize(types, head, tags, nodes, secs, mat, mask):
    out, items = bytearray(0xA0), [(0, 0, 0), (0x10000001, 0, 1)]

    def add(b, t, n):
        out.extend(bytes(-len(out) % 16))
        o = len(out)
        out.extend(b)
        items.append((0x20000000 | t, o, n))
        return o

    to, no = add(tags, 6, len(tags) // 8), add(nodes, 10, len(nodes) // 128)
    so = add(bytes(64 * len(secs)), 12, len(secs))
    where = [[(add(s[nm], t, len(s[nm]) // sz), len(s[nm]) // sz) for s in secs] for nm, t, sz in PARTS]
    out[0:0xA0] = head
    struct.pack_into("<ii", out, 0x60, to - 0x60, len(tags) // 8)
    struct.pack_into("<qi", out, 0x68, no - 0x68, len(nodes) // 128)
    struct.pack_into("<ii", out, 0x88, so - 0x88, len(secs))
    for i, s in enumerate(secs):
        o = so + 64 * i
        for k in range(4):
            struct.pack_into("<ii", out, o + 8 * k, where[k][i][0] - (o + 8 * k), where[k][i][1])
        out[o + 32:o + 64] = s["tail"]
    out.extend(bytes(-len(out) % 16))

    def chunk(t, b, leaf=1):
        return P(">I", leaf << 30 | len(b) + 8) + t + b

    tag = chunk(b"TAG0", chunk(b"SDKV", b"20250200") + chunk(b"DATA", bytes(out)) + types
                + chunk(b"INDX", chunk(b"ITEM", b"".join(P("<III", *x) for x in items)), 0), 0)
    m = 0x30 + len(tag) + -(0x30 + len(tag)) % 16
    return (b"Phive\0\1\0\xff\xfe\0\4" + P("<9I", 0x30, m, m + len(mat), m + len(mat) + len(mask), m - 0x30,
            len(mat), len(mask), 0, 0) + tag + bytes(m - 0x30 - len(tag)) + mat + mask)


def halves(ix, mid):
    a = int(np.ptp(mid[ix], axis=0).argmax())
    ix = ix[np.argsort(mid[ix][:, a], kind="stable")]
    return ix[:len(ix) // 2], ix[len(ix) // 2:]


def quarters(ix, mid):
    return [y for x in halves(ix, mid) for y in (halves(x, mid) if len(x) > 1 else (x,)) if len(y)]


def section_tree(lo, hi):
    """4-wide tree over 8-bit boxes. The game tells leaves apart by data[2] > data[3], so short leaves are padded 1, 0."""
    nodes, todo, mid = [None], [(0, np.arange(len(lo)))], lo.astype(int) + hi
    while todo:
        i, ix = todo.pop(0)
        box, data = np.zeros((6, 4), "u1"), [0, 0, 0, 0]
        box[[0, 2, 4]] = 255
        if len(ix) <= 4:
            order = sorted(map(int, ix), reverse=True)
            if len(order) == 3:
                order = [order[1], order[2], order[0]]
            groups = [np.array([p]) for p in order]
            data[:len(order)] = order
            if len(order) < 3:
                data[2:] = [1, 0]
        else:
            groups = quarters(ix, mid)
            for k, g in enumerate(groups):
                data[k] = len(nodes)
                nodes.append(None)
                todo.append((data[k], g))
            if len(groups) == 3:
                data[3] = data[2]
        for k, g in enumerate(groups):
            box[[0, 2, 4], k], box[[1, 3, 5], k] = lo[g].min(0), hi[g].max(0)
        nodes[i] = box.tobytes() + bytes(data)
    return b"".join(nodes)


def top_tree(lo, hi):
    big, out = np.float32(3.40282e38), []

    def node(box, data, leaf, depth, parent, n):
        return box.astype("<f4").tobytes() + P("<4I4x4B2I", *data, leaf, depth, 0, 0, parent, n)

    def empty():
        return np.tile(np.array([big, -big] * 3, "f4").reshape(6, 1), (1, 4))

    def rec(ix, parent):
        me, box, data = len(out), empty(), [0] * 4
        out.append(None)
        if len(ix) <= 4:
            groups, data, depth = [[k] for k in ix], [int(k) for k in ix] + [0xFFFFFFFF] * (4 - len(ix)), 1
        else:
            groups, depth = quarters(ix, lo + hi), 1
            for k, g in enumerate(groups):
                data[k], d = rec(g, me)
                depth = max(depth, d + 1)
        for k, g in enumerate(groups):
            box[[0, 2, 4], k], box[[1, 3, 5], k] = lo[g].min(0), hi[g].max(0)
        out[me] = node(box, data, int(len(ix) <= 4), depth, parent, len(ix))
        return me, depth

    out.append(node(empty(), [0] * 4, 0, 0, 0, 0))
    rec(np.arange(len(lo)), 0)
    return b"".join(out)


def generate(verts, tris, types, head, mat, mask, matidx=None):
    """Triangles in metres -> .bphsh bytes. matidx: per triangle, which 16-byte entry of mat / mask it uses."""
    v = np.round(np.asarray(verts, float) * 512).astype(np.int64)
    tris = np.asarray(tris)
    c = v[tris]
    keep = (np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]) != 0).any(1)
    tris, m = tris[keep], (np.zeros(len(tris), int) if matidx is None else np.asarray(matidx))[keep]
    if not len(tris):
        raise ValueError("no triangles with an area")
    mid, parts, todo = v[tris].sum(1), [], [np.arange(len(tris))]
    while todo:
        ix = todo.pop()
        used = np.unique(tris[ix])
        if len(used) <= 250 and len(ix) <= 160 and np.ptp(v[used], axis=0).max() < 65535:
            parts.append(ix)
        elif len(ix) == 1:
            raise ValueError("a triangle is over 128 m long: split it")
        else:
            a, b = halves(ix, mid)
            todo += [b, a]
    secs, tags, lo, hi = [], [], [], []
    for i, ix in enumerate(parts):
        ix = ix[np.argsort(m[ix], kind="stable")]
        used, inv = np.unique(tris[ix], return_inverse=True)
        t, q = inv.reshape(-1, 3), v[used]
        w = q / 512.0
        step = (np.maximum(np.ptp(w, axis=0), 1 / 512) / 252).astype("f4")
        while (abs(w.min(0) / step) > 32000).any():      # the box offset is 16-bit: coarser boxes for thin, far sections
            step = np.where(abs(w.min(0) / step) > 32000, step * 2, step).astype("f4")
        start = np.floor(w.min(0) / step).astype(int) - 1
        blo = np.clip(np.floor(w[t].min(1) / step - start - 1e-3), 0, 255).astype("u1")
        bhi = np.clip(np.ceil(w[t].max(1) / step - start + 1e-3), 0, 255).astype("u1")
        secs.append(dict(bvh=section_tree(blo, bhi), prim=np.c_[t, t[:, 2]].astype("u1").tobytes(),
                         vert=(q - q.min(0)).astype("<u2").tobytes() + (b"\0\0" if i == len(parts) - 1 else b""),
                         inter=bytes((2 * len(ix) + 7) // 8),
                         tail=P("<3i3f3hH", *map(int, q.min(0)), *map(float, step), *map(int, start), 0)))
        last = None
        for k, x in enumerate(m[ix]):
            if x != last:
                tags.append((i << 9 | k << 1, int(x)))
                last = x
        lo.append(w.min(0))
        hi.append(w.max(0))
    n = len(parts)
    tags.append((n << 9 | 510, 0xFFFF))
    head = bytearray(head)
    head[0x1C] = 9 + (n - 1).bit_length()                # shape key bits: section, primitive, which triangle
    return serialize(types, bytes(head), b"".join(P("<IHH", a, b, 0) for a, b in tags),
                     top_tree(np.array(lo, "f4"), np.array(hi, "f4")), secs, mat, mask)


# ---------------------------------------------------------------- checks

def problems(a):
    """Rules that all 490 sampled game files follow. Returns what is broken (empty = fine)."""
    bad, boxes = [], []
    for i, s in enumerate(a["secs"]):
        v, prim, nodes, step, start = section(s)
        w, seen, todo, visits = v / 512.0, [], [0], 0
        boxes.append((w.min(0), w.max(0)))
        while todo and visits <= 300:
            n = nodes[todo.pop()]
            visits += 1
            b = n[:24].reshape(6, 4).astype(int)
            for k in range(4):
                if b[0, k] > b[1, k]:
                    continue
                x = int(n[24 + k])
                if n[26] <= n[27]:
                    todo.append(x)
                    continue
                seen.append(x)
                p = w[prim[x]]
                if ((start + b[::2, k]) * step > p.min(0) + 1e-5).any() or ((start + b[1::2, k]) * step < p.max(0) - 1e-5).any():
                    bad.append(f"section {i}: box of primitive {x} is too small")
        if visits != len(nodes) or sorted(seen) != list(range(len(prim))):
            bad.append(f"section {i}: the tree doesn't reach every primitive once")
        if len(s["inter"]) != (2 * len(prim) + 7) // 8:
            bad.append(f"section {i}: interior flags have the wrong size")
    top = []
    for o in range(0, len(a["nodes"]), 128):
        b, x = np.array(U("<24f", a["nodes"], o)).reshape(6, 4), U("<4I4xB", a["nodes"], o + 96)
        for k in range(4):
            if x[4] & 1 and b[0, k] <= b[1, k]:
                top.append(x[k])
                if not (np.allclose(b[::2, k], boxes[x[k]][0], atol=2e-3) and np.allclose(b[1::2, k], boxes[x[k]][1], atol=2e-3)):
                    bad.append(f"top tree: wrong box for section {x[k]}")
    if sorted(top) != list(range(len(a["secs"]))):
        bad.append("top tree: doesn't reach every section once")
    return bad


def main(av):
    if len(av) < 2 or av[0] not in ("info", "check", "obj", "make"):
        sys.exit(__doc__)
    if av[0] == "make":
        V, T = [], []
        for line in open(av[1]):
            f = line.split()
            if f[:1] == ["v"]:
                V.append([float(x) for x in f[1:4]])
            elif f[:1] == ["f"]:
                p = [int(x.split("/")[0]) for x in f[1:]]
                p = [x - 1 if x > 0 else len(V) + x for x in p]
                T += [[p[0], p[k], p[k + 1]] for k in range(1, len(p) - 1)]
        a = split(open(av[2], "rb").read())
        q = generate(V, T, a["types"], a["head"], a["mat"][:16], a["mask"][:16])
        b = problems(split(q))
        if b:
            sys.exit("\n".join(b))
        open(av[3], "wb").write(q)
        return print(f"{av[3]}: {len(q)} bytes, {len(split(q)['secs'])} sections; size table entry at least {len(q) + 384}")
    for f in av[1:2] if av[0] == "obj" else av[1:]:
        d = open(f, "rb").read()
        a = split(d)
        if av[0] == "check":
            print(f, "same bytes" if serialize(**a) == d else "DIFFERENT BYTES", problems(a) or "rules ok")
            continue
        R, m = triangles(a)
        if av[0] == "obj":
            with open(av[2], "w") as o:
                for t in R.reshape(-1, 3) / 512.0:
                    o.write("v %.6f %.6f %.6f\n" % tuple(t))
                for k in np.argsort(m, kind="stable"):
                    o.write(f"usemtl mat{m[k]}\nf {3 * k + 1} {3 * k + 2} {3 * k + 3}\n")
        else:
            print(f, len(a["secs"]), "sections,", len(R), "triangles,", len(a["mat"]) // 16, "materials, metres",
                  (R.min((0, 1)) / 512).round(2).tolist(), "to", (R.max((0, 1)) / 512).round(2).tolist())


if __name__ == "__main__":
    main(sys.argv[1:])
