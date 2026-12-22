#!/usr/bin/env python3
"""Turn your own models and pictures into the game's files, for tools/kaemap.py's `[[mesh]]` and `[[material]]`.

    python3 tools/kaemesh.py info <file.obj>              triangles, size and materials of an OBJ
    python3 tools/kaemesh.py obj  <file.bfres> <out.obj>  a one-mesh .bfres (the stone block, or one made here) as an OBJ

What it writes is based on the stone block Land_SacredForest_Prop_A_06 of your own dump: the same model header,
material and texture settings, with new geometry and new pixels. Nothing of the game is in this file.

- `bfres()`: positions as half floats, 10:10:10:2 normals and tangents, float UVs (so textures can repeat), one mesh with
  up to 65,535 vertices. Offsets are those of that one file and are checked before use.
- `bntx()`: albedo (ASTC 8x5 sRGB), normal (ASTC 5x5, x in RGB and y in alpha, green up) and roughness (BC4), each the
  size and format of the stone's own, with all mips.

Needs: pip install numpy pillow astc-encoder-py
"""
import io
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bntx as bntxfile  # noqa: E402

FMDB = "Land_SacredForest_Prop_A_06"
PROJECT = "Land_SacredForest_Prop_A"
TEXTURES = {k: f"Stone_SacredForest_Prop_A_06_{k}" for k in ("Alb", "Nrm", "Rgh")}
MAX_VERTICES = 65535
FVTX, FSHP = 0x1B0, 0x310
DATA = 0x4000               # the buffer data; everything before it is headers, shader settings and names
STRIDE = 28
SAMPLER = 0x868             # the material's texture filters, 32 bytes each, in the order of its textures


# ---------------------------------------------------------------- OBJ files

def read_obj(path):
    """-> {material: {"p", "n", "u"}}, each (triangles, 3, 3 or 2): metres, Y up; v = 0 is the picture's top row.
    Missing normals become flat ones, missing UVs a projection along the main axis (one picture = 2 m)."""
    v, vt, vn, out, mat = [], [], [], {}, "default"
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        f = line.split()
        if not f:
            continue
        if f[0] == "v":
            v.append([float(x) for x in f[1:4]])
        elif f[0] == "vt":
            vt.append([float(f[1]), 1 - float(f[2])])
        elif f[0] == "vn":
            vn.append([float(x) for x in f[1:4]])
        elif f[0] == "usemtl":
            mat = f[1]
        elif f[0] == "f":
            c = []
            for x in f[1:]:
                i = (x.split("/") + ["", ""])[:3]
                c.append([(int(s) - 1 if int(s) > 0 else len(t) + int(s)) if s else -1 for s, t in zip(i, (v, vt, vn))])
            out.setdefault(mat, []).extend([c[0], c[k], c[k + 1]] for k in range(1, len(c) - 1))
    v, vt, vn = np.array(v, float).reshape(-1, 3), np.array(vt, float).reshape(-1, 2), np.array(vn, float).reshape(-1, 3)
    res = {}
    for m, f in out.items():
        i = np.array(f)
        p = v[i[:, :, 0]]
        g = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        size = np.linalg.norm(g, axis=1)
        keep = size > 1e-9
        i, p, g = i[keep], p[keep], g[keep] / size[keep, None]
        flat = np.repeat(g[:, None], 3, 1)
        n = np.where(i[:, :, 2:] >= 0, vn[i[:, :, 2]], flat) if len(vn) else flat
        axis = np.abs(g).argmax(1)
        box = np.stack([p[np.arange(len(p)), :, np.array([2, 0, 0])[axis]], -p[np.arange(len(p)), :, np.array([1, 2, 1])[axis]]], 2) / 2
        u = np.where(i[:, :, 1:2] >= 0, vt[i[:, :, 1]], box) if len(vt) else box
        res[m] = {"p": p, "n": n, "u": u}
    return res


# ---------------------------------------------------------------- the model

def _pack10(v, w):
    q = np.round(np.clip(v, -1, 1) * 511).astype(np.int64) & 1023
    return (q[:, 0] | q[:, 1] << 10 | q[:, 2] << 20 | (np.where(w > 0, 1, 3) << 30)).astype("<u4")


def vertices(part):
    """A part's triangles -> (vertex array, triangle indices), equal corners shared, with tangents."""
    p, n, u = part["p"], part["n"].copy(), part["u"]
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    u = u - np.floor(u.reshape(-1, 2).min(0))
    e1, e2, d1, d2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0], u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(np.abs(det) < 1e-12, 1e-12, det)[:, None]
    tan, down = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det, (e2 * d1[:, :1] - e1 * d2[:, :1]) / det
    corner = np.zeros(p.shape[:2], [("p", "<f4", 3), ("n", "<f4", 3), ("u", "<f4", 2), ("w", "<i4")])
    corner["p"], corner["n"], corner["u"] = p.astype("<f2"), np.round(n, 3) + 0.0, np.round(u, 5) + 0.0
    side = np.where((np.cross(n, tan[:, None]) * down[:, None]).sum(2) > 0, -1, 1)   # the stone's: cross(n, t) is up
    corner["w"] = np.where(side.sum(1) >= 0, 1, -1)[:, None]
    _, first, inv = np.unique(corner.reshape(-1).view(np.dtype((np.void, corner.dtype.itemsize))), return_index=True,
                              return_inverse=True)
    inv, one = inv.reshape(-1), corner.reshape(-1)[first]
    t = np.zeros((len(first), 3))
    unit = tan / np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
    np.add.at(t, inv, np.repeat(unit, 3, 0))
    t -= one["n"] * (t * one["n"]).sum(1, keepdims=True)
    size = np.linalg.norm(t, axis=1, keepdims=True)
    other = np.cross(one["n"], np.where(np.abs(one["n"][:, :1]) > 0.8, [[0.0, 0, 1]], [[1.0, 0, 0]]))
    t = np.where(size > 1e-6, t / np.maximum(size, 1e-9), other / np.maximum(np.linalg.norm(other, axis=1, keepdims=True), 1e-9))
    out = np.zeros(len(first), [("p", "<f2", 4), ("n", "<u4"), ("t", "<u4"), ("u", "<f4", 2), ("bake", "<u2", 2)])
    out["p"][:, :3], out["p"][:, 3] = one["p"], 1
    out["n"], out["t"] = _pack10(one["n"], np.ones(len(one))), _pack10(t, one["w"])
    out["u"], out["bake"] = one["u"], 32768
    assert out.dtype.itemsize == STRIDE
    return out, inv.reshape(-1, 3)


def _rename(b, old, new):
    old, new = old.encode(), new.encode()
    if len(old) != len(new) or b.count(old) != 1:
        raise ValueError(f"can't rename {old} to {new}")
    i = b.find(old)
    b[i:i + len(old)] = new


def bfres(stone, part, project, textures, sharp=False):
    """The stone block's .bfres with the triangles of `part` (metres from the actor) instead of its own.
    project: the new ModelProjectName (24 characters); textures: {"Alb" / "Nrm" / "Rgh": name of 32 characters}.
    sharp: enlarge the colour picture without smoothing, so its pixels stay hard-edged up close."""
    u32 = lambda o: struct.unpack_from("<I", stone, o)[0]   # noqa: E731
    u64 = lambda o: struct.unpack_from("<Q", stone, o)[0]   # noqa: E731
    if stone[:4] != b"FRES" or (u32(0x18), u32(0x1C), u64(0x170), u32(FVTX + 0x50), u32(0x4AC)) != (0x7120, 0x72A8, DATA, 318, 702):
        raise ValueError(f"not the stone block's .bfres ({FMDB}, 1.1.1)")
    vtx, tri = vertices(part)
    if len(vtx) > MAX_VERTICES:
        raise ValueError(f"{len(vtx)} vertices in one material, over {MAX_VERTICES}: split it into two materials")
    index = tri.astype("<u2").tobytes()
    v_at = -(-len(index) // 0x200) * 0x200
    size = -(-(v_at + len(vtx) * STRIDE) // 0x1000) * 0x1000
    pool, rlt = DATA + size, DATA + size + 0x120
    b = bytearray(stone[:DATA])
    b += index.ljust(v_at, b"\0") + vtx.tobytes().ljust(size - v_at, b"\0") + stone[0x7000:0x7120] + stone[0x7120:0x72A8]
    p32 = lambda o, *v: struct.pack_into(f"<{len(v)}I", b, o, *v)   # noqa: E731
    p32(0x18, rlt)
    p32(rlt + 4, rlt)                           # the table's own position: without it the model is never shown
    p32(0x1C, len(b))
    p32(0x16C, size)
    for o in (0xA8, FVTX + 0x18, 0x488):
        if u64(o) != 0x7000:
            raise ValueError(f"no memory pool pointer at {o:#x}")
        struct.pack_into("<Q", b, o, pool)
    for k, (name, fmt, at) in enumerate((("_p0", 0x1505, 0), ("_n0", 0x0E02, 8), ("_t0", 0x0E02, 12), ("_u0", 0x1705, 16), ("bake", 0x1201, 24))):
        o = 0x558 + 16 * k
        s = u64(o)
        if stone[s + 2:s + 2 + len(name)] != name.encode():
            raise ValueError(f"vertex attribute {k} isn't {name}")
        struct.pack_into("<H", b, o + 8, fmt)
        struct.pack_into("<H", b, o + 12, at)
    p32(0x5F0, len(vtx) * STRIDE)
    p32(0x600, STRIDE)
    if u32(FVTX + 0x48) != 0x600:
        raise ValueError("no vertex data offset")
    p32(FVTX + 0x48, v_at)
    p32(FVTX + 0x50, len(vtx))
    p32(0x548, len(index))
    p32(0x4AC, len(index) // 2)
    p32(0x4FC, len(index) // 2)
    xyz = vtx["p"][:, :3].astype(float)
    lo, hi = xyz.min(0), xyz.max(0)
    mid, half = (lo + hi) / 2, (hi - lo) / 2
    struct.pack_into("<12f", b, 0x4B8, *mid, *half, *mid, *half)
    struct.pack_into("<4f", b, 0x4E8, *mid, np.linalg.norm(xyz - mid, axis=1).max())
    for i, (at, n) in enumerate(((None, None), (DATA, v_at), (DATA + v_at, size - v_at), (pool, 0), (pool, 0x120), (rlt, 0))):
        if at is not None:                     # the relocation table's sections: headers, indices, vertices, pool
            p32(rlt + 0x10 + 24 * i + 8, at, n)
    if sharp:                                  # the first texture (_a0, the colour) has its filter bits at SAMPLER + 6
        if struct.unpack_from("<HB", stone, SAMPLER + 6) != (0x6A, 0):
            raise ValueError("the colour texture's filter isn't where it should be")
        struct.pack_into("<H", b, SAMPLER + 6, 0x66)        # bits 2-3, enlarging: 8 = smooth, 4 = nearest pixel
    _rename(b, f"{PROJECT}.{FMDB}", f"{project}.{FMDB}")
    for k, old in TEXTURES.items():
        _rename(b, old, textures[k])
    return bytes(b)


def read_bfres(d):
    """Positions, UVs and triangles of a one-mesh .bfres of this kind (for checks and `obj`)."""
    u32 = lambda o: struct.unpack_from("<I", d, o)[0]   # noqa: E731
    n, stride, at, count = u32(FVTX + 0x50), u32(0x600), DATA + u32(FVTX + 0x48), u32(0x4AC)
    a = np.frombuffer(d[at:at + n * stride], "u1").reshape(n, stride)
    fmt = struct.unpack_from("<H", d, 0x558 + 48 + 8)[0]
    u = a[:, 16:24].copy().view("<f4") if fmt == 0x1705 else a[:, 16:20].copy().view("<u2") / 65535.0
    return a[:, :8].copy().view("<f2")[:, :3].astype(float), u, np.frombuffer(d[DATA:DATA + 2 * count], "<u2").reshape(-1, 3)


# ---------------------------------------------------------------- the textures

def _astc(px, block, srgb, swizzle):
    import astc_encoder as ae
    c = ae.ASTCConfig(ae.ASTCProfile.LDR_SRGB if srgb else ae.ASTCProfile.LDR, *block, 1, 60)
    h, w = px.shape[:2]
    img = ae.ASTCImage(ae.ASTCType.U8, w, h, 1, px.tobytes())
    return ae.ASTCContext(c).compress(img, ae.ASTCSwizzle.from_str(swizzle))


def _bc4(px):
    """One-channel picture (sides a multiple of 4 or below) -> BC4 blocks."""
    h, w = px.shape
    px = np.pad(px, ((0, -h % 4), (0, -w % 4)), "edge")
    t = px.reshape(px.shape[0] // 4, 4, -1, 4).swapaxes(1, 2).reshape(-1, 16).astype(int)
    hi, lo = t.max(1), t.min(1)
    k = np.round((hi[:, None] - t) * 7 / np.maximum(hi - lo, 1)[:, None]).astype(np.int64)   # 0 = hi ... 7 = lo
    code = np.where(k == 0, 0, np.where(k == 7, 1, k + 1))
    bits = (code << (3 * np.arange(16))).sum(1)
    out = np.zeros((len(t), 8), "u1")
    out[:, 0], out[:, 1] = hi, lo
    out[:, 2:] = bits.astype("<u8").view("u1").reshape(-1, 8)[:, :6]
    return out.tobytes()


def bntx(stone, kind, name, picture):
    """The stone's texture of this kind ("Alb", "Nrm" or "Rgh") with a new name and new pixels (a PIL picture; for
    "Rgh" also one number, 0 = mirror to 1 = matt; for "Nrm" also None = flat)."""
    from PIL import Image
    t = bntxfile.info(stone)
    want, block = {"Alb": (0x3206, (8, 5)), "Nrm": (0x2F01, (5, 5)), "Rgh": (0x1D01, (4, 4))}[kind]
    if t["format"] != want or t["name"] != TEXTURES[kind]:
        raise ValueError(f"not the stone block's {kind} texture")
    if kind == "Rgh" and isinstance(picture, (int, float)):
        picture = Image.new("L", (t["width"], t["height"]), int(round(picture * 255)))
    if kind == "Nrm" and picture is None:
        picture = Image.new("RGB", (t["width"], t["height"]), (128, 128, 255))
    img = picture.convert("L" if kind == "Rgh" else "RGB").resize((t["width"], t["height"]), Image.LANCZOS)
    d = bytearray(stone)
    _rename(d, TEXTURES[kind], name)
    ends = t["mip_offsets"][1:] + [stone.find(b"_RLT")]
    for m, (at, end) in enumerate(zip(t["mip_offsets"], ends)):
        w, h = max(t["width"] >> m, 1), max(t["height"] >> m, 1)
        px = np.asarray(img.resize((w, h), Image.BOX) if m else img)
        if kind == "Rgh":
            raw, unit = _bc4(px), 8
        else:
            rgba = np.dstack([px, np.full(px.shape[:2], 255, "u1")])
            raw, unit = _astc(rgba, block, kind == "Alb", "rgb1" if kind == "Alb" else "rrrg"), 16
        across, rows = -(-w // block[0]), -(-h // block[1])
        assert len(raw) == across * rows * unit
        d[at:end] = bntxfile.swizzle(raw, across * unit, rows, bntxfile.mip_gobs(rows, t["gobs_high"]), end - at)
    return bytes(d)


def fixed_name(base, length, end=""):
    """`base` cut or padded to exactly `length` characters including `end`; a checksum keeps cut names apart."""
    room = length - len(end)
    if len(base) > room:
        base = f"{base[:room - 9]}_{zlib.crc32(base.encode()):08x}"
    return base.ljust(room, "_") + end


# ---------------------------------------------------------------- CLI

def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("info", "obj"):
        sys.exit(__doc__)
    if sys.argv[1] == "info":
        for m, a in read_obj(sys.argv[2]).items():
            p = a["p"].reshape(-1, 3)
            print(f"{m}: {len(a['p'])} triangles, {len(vertices(a)[0])} vertices, from {p.min(0).round(2).tolist()} to {p.max(0).round(2).tolist()}")
        return
    p, u, t = read_bfres(Path(sys.argv[2]).read_bytes())
    out = io.StringIO()
    for x in p:
        out.write("v %.5f %.5f %.5f\n" % tuple(x))
    for x in u:
        out.write("vt %.5f %.5f\n" % (x[0], 1 - x[1]))
    for f in t + 1:
        out.write("f " + " ".join(f"{i}/{i}" for i in f) + "\n")
    Path(sys.argv[3]).write_text(out.getvalue())


if __name__ == "__main__":
    main()
