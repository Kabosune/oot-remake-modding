#!/usr/bin/env python3
"""Block worlds (Minecraft-style) as a few large models, for tools/kaemap.py's `[blocks]`.

    python3 tools/kaeblocks.py import <world.glb> <folder> [--scale 70] [--start X Z] [--name NAME]
    python3 tools/kaeblocks.py info   <blocks.npz>

`import` reads a world exported with Mineways (one mesh per material, block textures in one picture) and writes
blocks.npz and a map file for kaemap.py. --scale: blocks per unit in the .glb. --start: the block column Link arrives on
(default: a flat spot near the middle). Every block becomes a full cube; plants, water, glass and other thin things are
left out, as are half heights and rotated shapes.

blocks.npz, so other tools can make one too:
  grid   whole numbers [x, y, z]: 0 is air, k is a block of kind k - 1. One block is 1 m, y is up
  kinds  [kind, 6]: the number of the picture on its +x, -x, +y, -y, +z and -z side, -1 for a side that is never seen
  tiles  bytes [picture, height, width, 3]: square pictures as seen from outside the block. Sides: top row up. Top and
         bottom: top row towards -z

What the builder makes of it: only faces next to air (the world's underside counts as closed), all pictures in one 512 x
512 texture, one model per `chunk` x `chunk` metres. The faces aren't joined into larger ones: a picture inside a shared
texture can't repeat, and whole blocks keep all corners on one grid, so no gaps show between them.

Needs numpy, and pillow for `import`.
"""
import argparse
import io
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

import numpy as np

SIDES = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)])
UP = np.array([(0, 1, 0), (0, 1, 0), (0, 0, -1), (0, 0, -1), (0, 1, 0), (0, 1, 0)])       # of the picture on each side
RIGHT = np.cross(UP, SIDES)
CORNERS = np.array([(0, 0), (1, 0), (1, 1), (0, 1)]) - 0.5                                 # right, up: counter-clockwise
TEXTURE = 512
EDGE = 4                # at least this many pixels of its own colour around each picture, so mips don't mix neighbours at once
MAX_TILES = 256
THIN = ("Glass", "Door", "Trapdoor", "Pressure_Plate", "Button", "Rail", "Iron_Bars", "Vines")   # left out besides build_tests.SKIP


def read(path):
    """-> {"grid", "kinds", "tiles"}, checked. Raises ValueError."""
    try:
        with np.load(path, allow_pickle=False) as z:
            w = {k: z[k] for k in ("grid", "kinds", "tiles")}
    except (KeyError, OSError, EOFError, TypeError, AttributeError, zipfile.BadZipFile) as e:
        raise ValueError(f"not a blocks.npz: {e}") from None
    g, k, t = w["grid"], w["kinds"], w["tiles"]
    if g.ndim != 3 or not g.any() or g.dtype.kind not in "ui" or g.min() < 0 or g.max() > len(k):
        raise ValueError("grid must be [x, y, z] whole numbers from 0 (air) to the number of kinds, not all air")
    if t.ndim != 4 or t.shape[3] != 3 or t.dtype != np.uint8 or t.shape[1] != t.shape[2] or not 1 <= len(t) <= MAX_TILES:
        raise ValueError(f"tiles must be 1 to {MAX_TILES} square RGB pictures")
    if k.ndim != 2 or k.shape[1] != 6 or k.dtype.kind != "i" or k.min() < -1 or k.max() >= len(t):
        raise ValueError("kinds must have 6 picture numbers each (or -1)")
    cell, side = faces(g)
    if (k[g[tuple(cell.T)] - 1, side] < 0).any():
        raise ValueError(f"{int((k[g[tuple(cell.T)] - 1, side] < 0).sum())} visible sides have no picture")
    return w


def faces(grid):
    """The sides that can be seen: (cells [n, 3], side numbers [n]). Below the world counts as closed."""
    pad = np.pad(grid > 0, 1)
    pad[:, 0] = True
    cells, sides = [], []
    for i, d in enumerate(SIDES):
        c = np.argwhere((grid > 0) & ~pad[tuple(slice(1 + s, n + 1 + s) for s, n in zip(d, grid.shape))])
        cells.append(c)
        sides.append(np.full(len(c), i))
    return np.concatenate(cells), np.concatenate(sides)


def solids(grid, size):
    """The solid blocks as few boxes, none longer than `size`: [(low corner, high corner)] in blocks."""
    from build_tests import greedy
    out = []
    for x in range(0, grid.shape[0], size):
        for z in range(0, grid.shape[2], size):
            out += [((a[0] + x, a[1], a[2] + z), (b[0] + x, b[1], b[2] + z))
                    for a, b in greedy(grid[x:x + size, :, z:z + size] > 0)]
    return out


def slots(tiles):
    """Where each picture goes in the shared texture: (pixels per slot, edge, picture size, [n, 2] top left corners)."""
    across = max(int(np.ceil(np.sqrt(len(tiles)))), 4)
    slot, px = TEXTURE // across, tiles.shape[1]
    size = (slot - 2 * EDGE) // px * px or slot - 2 * EDGE         # whole pixels stay whole: the blocky look
    edge = (slot - size) // 2
    return slot, edge, size, np.array([(i % across, i // across) for i in range(len(tiles))]) * slot + edge


def dimmed(tiles, much):
    """The pictures with `much` of their light (0 to 1), counted the way the game's lighting does: not in sRGB steps."""
    c = np.arange(256) / 255
    light = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) * much
    out = np.where(light <= 0.0031308, light * 12.92, 1.055 * light ** (1 / 2.4) - 0.055)
    return np.round(out * 255).astype(np.uint8)[tiles]


def atlas(tiles):
    """All pictures in one, [512, 512, 3], each enlarged without blurring and with a border of its own colours."""
    slot, edge, size, at = slots(tiles)
    out = np.zeros((TEXTURE, TEXTURE, 3), np.uint8)
    pick = np.clip(np.arange(slot) - edge, 0, size - 1) * tiles.shape[1] // size
    for (x, y), t in zip(at - edge, tiles):
        out[y:y + slot, x:x + slot] = t[pick][:, pick]
    return out


def chunks(world, size, most):
    """The visible sides as models of at most `most` sides, one per `size` x `size` blocks, split further if needed:
    [{"p", "n", "u"}], triangles in blocks from the grid's corner, as kaemesh.py takes them."""
    grid = world["grid"]
    cell, side = faces(grid)
    todo = [np.flatnonzero((cell[:, 0] // size == x) & (cell[:, 2] // size == z))
            for x in range(-(-grid.shape[0] // size)) for z in range(-(-grid.shape[2] // size))][::-1]
    parts = []
    while todo:
        ix = todo.pop()
        if len(ix) <= most:
            parts += [ix] if len(ix) else []
            continue
        a = np.ptp(cell[ix], axis=0).argmax()
        order = ix[np.argsort(cell[ix, a], kind="stable")]
        todo += [order[len(ix) // 2:], order[:len(ix) // 2]]
    _, _, px, at = slots(world["tiles"])
    out = []
    for ix in parts:
        s = side[ix]
        p = (cell[ix] + 0.5 + SIDES[s] * 0.5)[:, None] + CORNERS[None, :, :1] * RIGHT[s][:, None] + CORNERS[None, :, 1:] * UP[s][:, None]
        tile = world["kinds"][grid[tuple(cell[ix].T)] - 1, s]
        u = (at[tile][:, None] + (CORNERS * (1, -1) + 0.5) * px) / TEXTURE
        n = np.repeat(SIDES[s][:, None], 4, 1).astype(float)
        out.append({k: v[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, v.shape[2]) for k, v in (("p", p), ("n", n), ("u", u))})
    return out


# ---------------------------------------------------------------- reading a .glb

def read_glb(path):
    """-> ([(material, positions, UVs, triangles, picture number)], pictures as RGBA arrays)."""
    from PIL import Image
    d = Path(path).read_bytes()
    if d[:4] != b"glTF":
        raise ValueError("not a .glb file")
    n = struct.unpack_from("<I", d, 12)[0]
    j, base = json.loads(d[20:20 + n]), 28 + n
    views = j["bufferViews"]

    def values(i):
        a = j["accessors"][i]
        v, t = views[a["bufferView"]], {5126: "<f4", 5125: "<u4", 5123: "<u2"}[a["componentType"]]
        k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
        step = v.get("byteStride") or np.dtype(t).itemsize * k
        return np.ndarray((a["count"], k), t, d, base + v.get("byteOffset", 0) + a.get("byteOffset", 0), (step, np.dtype(t).itemsize))

    parts = []

    def walk(i, above):
        node = j["nodes"][i]
        if {"translation", "rotation", "scale"} & set(node):
            raise ValueError("a node with its own translation, rotation or scale: apply the transforms before exporting")
        m = above @ np.reshape(node.get("matrix", np.eye(4)), (4, 4)).T
        for p in j["meshes"][node["mesh"]]["primitives"] if "mesh" in node else ():
            mat = j["materials"][p["material"]]
            tex = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
            if tex:
                parts.append((mat.get("name", ""), values(p["attributes"]["POSITION"]) @ m[:3, :3].T + m[:3, 3],
                              values(p["attributes"]["TEXCOORD_0"]).astype(float), values(p["indices"]).reshape(-1, 3).astype(int),
                              j["textures"][tex["index"]]["source"]))
        for c in node.get("children", []):
            walk(c, m)

    for r in j["scenes"][j.get("scene", 0)]["nodes"]:
        walk(r, np.eye(4))
    pictures = []
    for im in j.get("images", []):
        v = views[im["bufferView"]]
        at = base + v.get("byteOffset", 0)
        pictures.append(np.asarray(Image.open(io.BytesIO(d[at:at + v["byteLength"]])).convert("RGBA")))
    return parts, pictures


def filled(solid):
    """`solid` with every hollow that can't be reached from outside filled in."""
    wall = np.pad(solid, 1)
    out = np.zeros_like(wall)
    out[[0, -1]] = out[:, [0, -1]] = out[:, :, [0, -1]] = True
    count = 0
    while count != out.sum():
        count = out.sum()
        for _ in range(8):
            for a in range(3):
                b = np.moveaxis(out, a, 0)
                b[1:] |= b[:-1]
                b[:-1] |= b[1:]
                out &= ~wall
    return ~out[1:-1, 1:-1, 1:-1]


def left_out(material):
    """Is this Mineways material one that doesn't become a block?"""
    from build_tests import SKIP
    return material != "Grass_Block" and any(material == k or material.endswith("_" + k) for k in SKIP + THIN)


def world_from_glb(path, scale):
    parts, pictures = read_glb(path)
    names, rows, maps = [], [], []
    for name, v, uv, tri, src in parts:
        if left_out(name):
            continue
        p = v[tri] * scale
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        area = np.linalg.norm(n, axis=1)
        flat = np.abs(n).max(1) > 0.999 * np.maximum(area, 1e-9)            # block faces only: plants are diagonal
        flat &= area > 1e-9
        p, n, area, t = p[flat], n[flat], area[flat], uv[tri[flat]]
        side = np.abs(n).argmax(1)
        side = 2 * side + (n[np.arange(len(n)), side] < 0)
        cell = np.floor(p.mean(1) - SIDES[side] * 0.5 + 1e-4).astype(int)    # the block behind the face
        q = p - cell[:, None] - 0.5
        ru = np.stack([(q * RIGHT[side][:, None]).sum(2) + 0.5, (q * UP[side][:, None]).sum(2) + 0.5, np.ones(q.shape[:2])], 2)
        ok = np.abs(np.linalg.det(ru)) > 1e-6
        m = np.linalg.solve(ru[ok], t[ok])                                   # (right, up, 1) on the face -> UV
        size = np.array(pictures[src].shape[1::-1])
        maps.append(np.round(m * size * 8) / 8)
        names.append(name)
        rows.append(np.c_[cell[ok], side[ok], np.full(ok.sum(), len(names) - 1), np.full(ok.sum(), src), np.round(area[ok] * 1000)])
    rows, maps = np.concatenate(rows).astype(int), np.concatenate(maps)
    low = rows[:, :3].min(0)
    rows[:, :3] -= low
    # each different picture once, turned the way it's seen
    keys, which = np.unique(np.c_[rows[:, 5], maps.reshape(len(maps), 6)], axis=0, return_inverse=True)
    px = max(int(round(np.abs(k[1:5]).max())) for k in keys if np.abs(k[1:5]).max() < 1024)
    s = (np.arange(px) + 0.5) / px
    spots = np.stack([np.tile(s, (px, 1)), np.tile(1 - s[:, None], (1, px)), np.ones((px, px))], 2)
    tiles, tile_of = {}, []
    for k in keys:
        im = pictures[int(k[0])]
        xy = np.floor(spots @ k[1:].reshape(3, 2) + 1e-6).astype(int)
        t = im[np.clip(xy[..., 1], 0, im.shape[0] - 1), np.clip(xy[..., 0], 0, im.shape[1] - 1)].copy()
        cut = t[..., 3] <= 128
        if cut.any() and not cut.all():                                      # leaves: the holes become dark leaf colour
            t[cut, :3] = t[~cut][:, :3].mean(0) * 0.6
        tile_of.append(tiles.setdefault(t[..., :3].tobytes(), len(tiles)))
    tile = np.array(tile_of)[which.reshape(-1)]
    solid = np.zeros(rows[:, :3].max(0) + 1, bool)
    solid[tuple(rows[:, :3].T)] = True
    grid = filled(solid).astype(np.uint16)
    # each visible side's own picture; where the file has none, its material's most common one
    best = {}
    for r, t in sorted(zip(rows.tolist(), tile.tolist()), key=lambda x: x[0][6]):
        best[(*r[:4],)] = t
    number = {n: i for i, n in enumerate(sorted(set(names)))}
    mat = np.array([number[n] for n in names])[rows[:, 4]]
    count = np.zeros((len(number), 6, len(tiles)), int)
    np.add.at(count, (mat, rows[:, 3], tile), 1)
    common = np.where(count.any(2), count.argmax(2), -1)
    for c in common:
        have = [x for x in c[[0, 1, 4, 5, 2, 3]] if x >= 0]
        c[c < 0] = have[0]
    cells, first = np.unique(rows[:, :3], axis=0, return_inverse=True)
    votes = np.zeros((len(cells), len(number)), int)
    np.add.at(votes, (first.reshape(-1), mat), 1)
    material = {tuple(c): m for c, m in zip(cells.tolist(), votes.argmax(1))}
    usual = votes.sum(0).argmax()
    seen, borrowed = {}, 0
    for c, s in zip(*(x.tolist() for x in faces(grid))):
        c = tuple(c)
        t = best.get((*c, s))
        borrowed += t is None
        seen.setdefault(c, [-1] * 6)[s] = int(common[material.get(c, usual)][s]) if t is None else t
    kinds = {(-1,) * 6: 0}
    for c, k in seen.items():
        grid[c] = kinds.setdefault(tuple(k), len(kinds)) + 1
    used = sorted({t for k in kinds for t in k if t >= 0})
    again = {t: i for i, t in enumerate(used)} | {-1: -1}
    pictures = np.frombuffer(b"".join(tiles), np.uint8).reshape(-1, px, px, 3)[used]
    world = {"grid": grid, "kinds": np.array([[again[t] for t in k] for k in kinds], np.int16), "tiles": pictures}
    return world, borrowed


def map_text(name, x, top, z):
    """The map.toml `import` writes: Link arrives on top of block column x, z."""
    scene = "Zz_" + re.sub(r"[^A-Za-z0-9]+", "_", name)
    return (f'scene = "{scene}"\nname = {json.dumps(name, ensure_ascii=False)}\n\n[blocks]\nfile = "blocks.npz"\n'
            f"at = [{-(x + 0.5)}, {-top}, {-(z + 0.5)}]      # Link arrives on block column {x}, {z}\n\n"
            "# lighter shade from 16:00 to dawn; without these two lines the nights are close to black in the shade\n"
            "[night_light]\nambient = 8\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("import")
    p.add_argument("glb")
    p.add_argument("folder")
    p.add_argument("--scale", type=float, default=70.0)
    p.add_argument("--start", type=int, nargs=2, metavar=("X", "Z"))
    p.add_argument("--name", default="Blocks")
    sub.add_parser("info").add_argument("npz")
    a = ap.parse_args()
    if a.cmd == "import":
        world, borrowed = world_from_glb(a.glb, a.scale)
        grid = world["grid"] > 0
        if a.start:
            x, z = a.start
            if not (0 <= x < grid.shape[0] and 0 <= z < grid.shape[2] and grid[x, :, z].any()):
                sys.exit(f"--start: no block column {x}, {z}; the world is {grid.shape[0]} x {grid.shape[2]}")
            top = int(np.flatnonzero(grid[x, :, z]).max()) + 1
        else:
            from build_tests import spawn_column
            x, z, top = spawn_column(grid)
        out = Path(a.folder)
        out.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(out / "blocks.npz", **world)
        (out / "map.toml").write_text(map_text(a.name, x, top, z), encoding="utf-8")
        print(f"{borrowed} visible sides had no picture of their own and got their material's most common one")
    world = read(Path(a.folder) / "blocks.npz" if a.cmd == "import" else a.npz)
    g = world["grid"]
    print(f"{' x '.join(map(str, g.shape))} blocks, {int((g > 0).sum())} solid; {len(faces(g)[0])} visible sides, "
          f"{len(world['kinds'])} kinds of block, {len(world['tiles'])} pictures")


if __name__ == "__main__":
    sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "mods" / "custom-map-tests")]
    main()
