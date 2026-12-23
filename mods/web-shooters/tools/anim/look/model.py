# SPDX-License-Identifier: GPL-3.0-only
"""Link as he is in the player's own romfs, for looking at the poses: skeleton, meshes, colour pictures, helper bones and what he
carries. Nothing it reads belongs in the repo; the cache goes where the caller says.

BFRES 10.4 as in docs/assets-models.md; the rest was read from Link's two models:
  FVTX  +0x08 attributes (16 bytes: name, format u16 at 8, offset u16 at 12, buffer u8 at 14), +0x30 buffer sizes, +0x38 strides,
        +0x48 place of the first buffer, +0x4C attribute count, +0x4D buffer count, +0x50 vertices
  FSHP  0x60 bytes: +0x08 name, +0x10 FVTX, +0x18 detail levels (0x38 each: +0x20 place, +0x28 index format, +0x2C count, +0x30 first vertex),
        +0x52 material, +0x54 bone, +0x5A bones a vertex (0: hangs on that bone, 1: vertices are in their bone's space, more: in the model's)
  FSKL  +0x18 slot -> bone, +0x20 inverse rest matrices of the smooth slots (3x4), +0x3A / +0x3C smooth / rigid slots
Helper bones (Phive/HelperBoneParam): a driver bone's turn, split into BendH, BendV and Roll, moves elbow, knee, wrist and shoulder skin through
curves of (x, y, slope in, slope out). DriverAttribute is the murmur3 of that name."""
import pickle
import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[4] / "tools"), str(HERE.parent)]
import zstool  # noqa: E402

FORMATS = {0x1805: ("<f4", 3, 0), 0x1705: ("<f4", 2, 0), 0x1503: ("<u2", 4, 0), 0x0B03: ("u1", 4, 0), 0x0B01: ("u1", 4, 255), 0x0901: ("u1", 2, 255), 0x0903: ("u1", 2, 0),
           0x0203: ("u1", 1, 0), 0x0201: ("u1", 1, 255), 0x0A01: ("<u2", 1, 65535), 0x0A03: ("<u2", 1, 0), 0x1202: ("<i2", 2, 32767), 0x1201: ("<u2", 2, 65535), 0x1203: ("<u2", 2, 0), 0x1205: ("<f2", 2, 0), 0x1505: ("<f2", 4, 0), 0x0E02: ("<u4", 1, 0)}
ATTRIBUTES = {1920147722: "h", 652179061: "v", 1843776221: "roll", 2704989302: "tx", 1352434296: "ty", 1060770409: "tz"}


class Romfs:
    def __init__(self, folder):
        self.at = Path(folder)
        self.dicts = zstool.load_dicts(self.at / "Pack/ZsDic.pack.zs")

    def read(self, name): return zstool.unzs((self.at / name).read_bytes(), self.dicts)


def matrix(rot, pos):
    """Euler (x first, then y, then z) and place -> 3x4"""
    (cx, cy, cz), (sx, sy, sz) = np.cos(rot[:3]), np.sin(rot[:3])
    return np.array([[cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz, pos[0]], [cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz, pos[1]], [-sy, sx * cy, cx * cy, pos[2]]])


def join(a, b):
    """3x4 matrices, a after b"""
    return np.concatenate([a[..., :3] @ b[..., :3], a[..., :3] @ b[..., 3:] + a[..., 3:]], -1)


def picture(romfs, name, most=512):
    import texture2ddecoder as t2d
    import bntx
    from PIL import Image
    d = romfs.read(f"Tex/{name}.bntx.zs")
    bntx.BRTI = d.find(b"BRTI")                              # behind the names, so it moves with their length
    t = bntx.info(d)
    more = {0x35: ("ASTC", 10, 5, 16), 0x36: ("ASTC", 10, 6, 16), 0x37: ("ASTC", 10, 8, 16), 0x38: ("ASTC", 10, 10, 16), 0x39: ("ASTC", 12, 10, 16), 0x3A: ("ASTC", 12, 12, 16)}
    bntx.FORMATS.update(more)
    kind, bw, bh, _ = bntx.FORMATS[t["format"] >> 8]
    lin, w, h = bntx.mip0_linear(d, t), t["width"], t["height"]
    px = t2d.decode_astc(lin, w, h, bw, bh) if kind.startswith("ASTC") else getattr(t2d, "decode_" + kind.lower())(lin, w, h)
    im = Image.frombytes("RGBA", (w, h), px, "raw", "BGRA")
    return np.asarray(im.resize((min(w, most), min(h, most)), Image.BOX))


def read_model(romfs, name):
    """dict(names, parent, local (n, 3, 4), slots, inverse, shapes)"""
    d = romfs.read(f"Model/{name}.bfres.zs")
    U = lambda f, o: struct.unpack_from("<" + f, d, o)[0]          # noqa: E731
    text = lambda o: d[U("Q", o) + 2:U("Q", o) + 2 + U("H", U("Q", o))].decode()        # noqa: E731
    fmdl = U("Q", 0x28)
    skl, data = U("Q", fmdl + 0x18), U("Q", U("Q", 0xB0) + 8)
    bones = U("Q", skl + 0x10)
    m = dict(names=[], parent=[], shapes=[])
    local = []
    for i in range(U("H", skl + 0x38)):
        b = bones + i * 0x58
        v = struct.unpack_from("<10f", d, b + 0x30)
        m["names"].append(text(b)), m["parent"].append(U("h", b + 0x22)), local.append(matrix(v[3:6], v[7:10]))
    m["local"] = np.array(local)
    smooth, rigid = U("H", skl + 0x3A), U("H", skl + 0x3C)
    m["slots"] = np.frombuffer(d, "<u2", smooth + rigid, U("Q", skl + 0x18)).astype(int) if smooth + rigid else np.zeros(0, int)
    m["inverse"] = np.frombuffer(d, "<f4", smooth * 12, U("Q", skl + 0x20)).reshape(-1, 3, 4).astype(float) if smooth else np.zeros((0, 3, 4))
    for i in range(U("H", fmdl + 0x6A)):
        f = U("Q", fmdl + 0x28) + i * 0x60
        v, mesh, mat = U("Q", f + 0x10), U("Q", f + 0x18), U("Q", fmdl + 0x38) + U("H", f + 0x52) * 0xB0
        count, at, start = U("I", v + 0x50), {}, data + U("I", v + 0x48)
        starts, strides = [], []
        for k in range(d[v + 0x4D]):
            starts.append(start), strides.append(U("I", U("Q", v + 0x38) + k * 16))
            start += -(-U("I", U("Q", v + 0x30) + k * 16) // 8) * 8
        for k in range(d[v + 0x4C]):
            a = U("Q", v + 8) + k * 16
            kind, n, most = FORMATS[U("H", a + 8)]
            b, size = d[a + 14], np.dtype(kind).itemsize * n
            raw = np.frombuffer(d, "u1", strides[b] * count, starts[b]).reshape(count, -1)
            raw = raw[:, U("H", a + 12):U("H", a + 12) + size].copy().view(kind)
            if U("H", a + 8) == 0x0E02:
                raw = np.stack([((raw[:, 0] >> s & 1023) ^ 512).astype(int) - 512 for s in (0, 10, 20)], 1) / 511
            at[text(a)] = raw / most if most else raw
        lods = []
        for k in range(d[f + 0x5B]):
            s = mesh + k * 0x38
            kind = {0: "u1", 1: "<u2", 2: "<u4"}[U("I", s + 0x28)]
            lods.append(np.frombuffer(d, kind, U("I", s + 0x2C), data + U("I", s + 0x20)).reshape(-1, 3).astype("i4") + U("I", s + 0x30))
        skin = d[f + 0x5A]
        if skin:
            index = np.concatenate([at[k] for k in ("_i0", "_i1") if k in at], 1).astype(int)
            weight = np.concatenate([at[k] for k in ("_w0", "_w1") if k in at], 1).astype(float) if "_w0" in at else np.ones((count, 1))
            weight = weight[:, :skin]                         # what is behind the last one is no weight
            index = index[:, :weight.shape[1]]
            weight = np.where(weight.sum(1, keepdims=True) > 0, weight / np.maximum(weight.sum(1, keepdims=True), 1e-9), np.eye(weight.shape[1])[:1])
        else:
            index, weight = None, None
        textures = [text(U("Q", mat + 0x20) + 8 * k) for k in range(d[mat + 0xA3])]
        m["shapes"].append(dict(name=text(f + 8), material=text(mat + 8), textures=textures, bone=U("H", f + 0x54), skin=skin, p=at["_p0"].astype(float)[:, :3], n=at["_n0"].astype(float)[:, :3],
                                u=at["_u0"].astype(float) if "_u0" in at else np.zeros((count, 2)), index=index, weight=weight, lods=lods))
    return m


def read_helpers(romfs, age, names):
    import byml
    s = zstool.Sarc(romfs.read(f"Pack/Actor/Player_{age}.pack.zs"))
    p = byml.loads(s.read(f"Phive/HelperBoneParam/Player_{age}.phive__HelperBoneParam.bgyml"))
    bone = lambda i: names.index(p["BoneNames"][i])          # noqa: E731
    xyz = lambda v: [float(v[k]) for k in "XYZ"]             # noqa: E731
    drivers = [dict(bone=bone(q["BoneNameId"]), base=bone(q["BaseBoneNameId"]), turn=[float(v) for v in q["BaseRotate"]]) for q in p["DriverParams"]]
    driven = []
    for q in p["DrivenParams"]:
        curves = {}
        for key, k in (("BendH", "h"), ("BendV", "v"), ("Roll", "roll"), ("TranslateX", "tx"), ("TranslateY", "ty"), ("TranslateZ", "tz")):
            c = q.get(key, {})
            curves[k] = (float(c.get("StaticValue", 0)), [(j["DriverParamId"], ATTRIBUTES[j["DriverAttribute"]], np.array(j["DrivenCurve"]["Data"], float).reshape(-1, 4)) for j in c.get("InConnections", [])])
        driven.append(dict(bone=bone(q["BoneNameId"]), base=bone(q["BaseBoneNameId"]), turn=[float(v) for v in q["BaseRotate"]], at=xyz(q["BaseTranslate"]), curves=curves))
    order, done = [], set()
    left = list(driven)
    made = {q["bone"] for q in driven}
    while left:                                              # one that hangs on another comes after it
        now = [q for q in left if q["base"] not in made or q["base"] in done] or left
        order += now
        done |= {q["bone"] for q in now}
        left = [q for q in left if q["bone"] not in done]
    return drivers, order


def load(romfs, age, cache, carry=True):
    """Everything about child or adult Link, from the cache if it is there."""
    f = Path(cache) / f"link-{age.lower()}.pickle"
    if f.exists():
        return pickle.loads(f.read_bytes())
    r = Romfs(romfs)
    link = read_model(r, f"Player_{age}.Player_{age}")
    link["drivers"], link["driven"] = read_helpers(r, age, link["names"])
    # what he has on his back: child the Kokiri sword and the Deku shield, adult the Master Sword and the Hylian shield; all of it on Pod_A
    link["carried"] = {k: read_model(r, f"{n}.{n}") for k, n in dict(sheath=f"Weapon_Sheath_{'Kokiri' if age == 'Child' else 'Master'}", sword=f"Weapon_Sword_{'Kokiri' if age == 'Child' else 'Master'}",
                                                                   shield=f"Weapon_Shield_{'Deku' if age == 'Child' else 'Hylian'}").items()}
    link["pictures"] = {}
    for m in (link, *link["carried"].values()):
        for s in m["shapes"]:
            for t in s["textures"]:
                if t.endswith("_Alb") and t not in link["pictures"]:
                    try:
                        link["pictures"][t] = picture(r, t)
                    except (OSError, KeyError, AttributeError, ValueError) as e:
                        print("no picture", t, repr(e)[:80])
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(pickle.dumps(link))
    return link


if __name__ == "__main__":
    for a in ("Child", "Adult"):
        x = load(sys.argv[1], a, sys.argv[2])
        W = []
        for i, p in enumerate(x["parent"]):
            W.append(x["local"][i] if p < 0 else join(W[p], x["local"][i]))
        W = np.array(W)
        smooth = len(x["inverse"])
        off = join(W[x["slots"][:smooth]], x["inverse"]) - np.eye(3, 4)
        print(a, len(x["names"]), "bones; rest pose against the file's inverse matrices, largest difference:", float(np.abs(off).max()))
        for s in x["shapes"]:
            print("  ", s["name"], s["skin"], s["p"].min(0).round(2), s["p"].max(0).round(2), [len(q) for q in s["lods"]], [t for t in s["textures"] if t.endswith("_Alb")], s["u"].min().round(2), s["u"].max().round(2))
        for k, m in x["carried"].items():
            print("  ", k, m["names"][:4], [(s["name"], s["skin"], s["p"].min(0).round(2).tolist(), s["p"].max(0).round(2).tolist()) for s in m["shapes"]])
