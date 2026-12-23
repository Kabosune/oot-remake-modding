"""Link's bones and the maths the emote tools share. Quaternions are (x, y, z, w), right-handed, y up, facing +z, his left = +x.

A clip is stored as turns away from a T pose (arms out, palms down, legs straight down), in the character's own space. `REST_T` is how
each of Link's bones stands in that pose, so  bone in the world = turn * REST_T."""
import math
import struct
import sys
from pathlib import Path

JOINTS = ["Skl_Root", "Waist", "Spine_1", "Spine_2", "Neck", "Head", "Clavicle_L", "Arm_1_L", "Arm_2_L", "Wrist_L", "Clavicle_R",
          "Arm_1_R", "Arm_2_R", "Wrist_R", "Leg_1_L", "Leg_2_L", "Ankle_L", "Leg_1_R", "Leg_2_R", "Ankle_R"]
FINGERS = [f"Finger_{f}_{k}_{h}" for h in "LR" for f in "ABCDE" for k in (1, 2, 3)]


def qm(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def qc(q): return (-q[0], -q[1], -q[2], q[3])
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def add(a, b): return tuple(x + y for x, y in zip(a, b))
def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def mul(a, k): return tuple(x * k for x in a)
def norm(a): return math.sqrt(dot(a, a))
def unit(a): return mul(a, 1 / norm(a))


def qr(q, v):
    t = mul(cross(q[:3], v), 2)
    return add(add(v, mul(t, q[3])), cross(q[:3], t))


def between(a, b):
    """The smallest turn from direction a to b."""
    a, b = unit(a), unit(b)
    return unit((*cross(a, b), 1 + dot(a, b)))


def about(axis, angle):
    s = math.sin(angle / 2)
    return (axis[0] * s, axis[1] * s, axis[2] * s, math.cos(angle / 2))


def degrees_apart(a, b): return math.degrees(2 * math.acos(min(1, abs(dot(a, b)))))


def nlerp(a, b, t):
    k = -t if dot(a, b) < 0 else t
    return unit(add(mul(a, 1 - t), mul(b, k)))


class Skeleton:
    """Bone names, parents and rest pose out of the player's own romfs (Model/<name>.bfres.zs); layout: docs/assets-models.md."""

    def __init__(self, romfs, name):
        sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
        import zstool
        romfs = Path(romfs)
        d = zstool.unzs((romfs / f"Model/{name}.{name}.bfres.zs").read_bytes(), zstool.load_dicts(romfs / "Pack/ZsDic.pack.zs"))
        u64 = lambda at: struct.unpack_from("<Q", d, at)[0]      # noqa: E731
        fskl = u64(u64(0x28) + 0x18)
        if d[fskl:fskl + 4] != b"FSKL":
            raise ValueError(f"{name}: no skeleton where one was expected")
        bones, count = u64(fskl + 0x10), struct.unpack_from("<H", d, fskl + 0x38)[0]
        names, self.parent, self.rot, self.pos = [], {}, {}, {}
        for i in range(count):
            at = bones + 0x58 * i
            text = u64(at)
            names.append(d[text + 2:text + 2 + struct.unpack_from("<H", d, text)[0]].decode())
            up = struct.unpack_from("<h", d, at + 0x22)[0]
            x, y, z = struct.unpack_from("<3f", d, at + 0x3C)            # angles: about x first, then y, then z
            self.parent[names[i]] = names[up] if up >= 0 else None
            self.rot[names[i]] = qm(about((0, 0, 1), z), qm(about((0, 1, 0), y), about((1, 0, 0), x)))
            self.pos[names[i]] = struct.unpack_from("<3f", d, at + 0x4C)

    def world(self, bone):
        up = self.parent[bone]
        if up is None:
            return self.rot[bone], self.pos[bone]
        q, p = self.world(up)
        return qm(q, self.rot[bone]), add(p, qr(q, self.pos[bone]))
