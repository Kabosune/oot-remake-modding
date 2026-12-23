# SPDX-License-Identifier: GPL-3.0-only
"""Reads a character's skeleton out of the player's own romfs dump (Model/<name>.bfres.zs, BFRES 10.4): bone names, parents and
rest pose. Layout: docs/assets-models.md, checked on both of Link's models. Nothing it reads is written into the repo."""
import math
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import zstool  # noqa: E402


class Skeleton:
    def __init__(self, romfs, name):
        romfs = Path(romfs)
        d = zstool.unzs((romfs / f"Model/{name}.{name}.bfres.zs").read_bytes(), zstool.load_dicts(romfs / "Pack/ZsDic.pack.zs"))
        q = lambda o: struct.unpack_from("<Q", d, o)[0]
        skl = q(q(0x28) + 0x18)
        if d[skl:skl + 4] != b"FSKL":
            raise ValueError("no skeleton where one was expected")
        self.flags = struct.unpack_from("<I", d, skl + 4)[0]
        at, n = q(skl + 0x10), struct.unpack_from("<H", d, skl + 0x38)[0]
        self.names, self.parent, self.rot, self.pos, self.scale, self.bflags = [], [], [], [], [], []
        for i in range(n):
            b = at + i * 0x58
            s = q(b)
            self.names.append(d[s + 2:s + 2 + struct.unpack_from("<H", d, s)[0]].decode())
            self.parent.append(struct.unpack_from("<h", d, b + 0x22)[0])
            self.bflags.append(struct.unpack_from("<I", d, b + 0x2C)[0])
            v = struct.unpack_from("<10f", d, b + 0x30)
            self.scale.append(v[0:3])
            self.rot.append(v[3:7])
            self.pos.append(v[7:10])
        self.index = {b: i for i, b in enumerate(self.names)}


if __name__ == "__main__":
    for age in ("Player_Child", "Player_Adult"):
        s = Skeleton(sys.argv[1], age)
        print(age, len(s.names), hex(s.flags))
        for i, b in enumerate(s.names):
            if len(sys.argv) > 2 or not b.startswith(("Ph_", "Face", "Hair")):
                print(f"{i:3} {b:24} {s.names[s.parent[i]] if s.parent[i] >= 0 else '-':22} {s.bflags[i]:08x}",
                      " ".join(f"{x:7.4f}" for x in s.rot[i]), " | ", " ".join(f"{x:7.4f}" for x in s.pos[i]))
