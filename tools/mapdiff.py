#!/usr/bin/env python3
"""What differs between two built map mods, value by value: for checking that a test build changes one thing.

    python3 tools/mapdiff.py <control mod> <test mod> --romfs <your dump> [--rename OLD=NEW]

Compares unpacked contents: BYML values, files inside packs, size table entries, and bytes for everything else.
--rename treats OLD in the control's paths and texts as NEW, to see what a renamed scene changes besides its name.
Needs: pip install zstandard numpy
"""
import argparse
import re
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import byml  # noqa: E402
import zsmod  # noqa: E402
import zstool  # noqa: E402

RSTB = "ResourceSizeTable"


def rename(text, old, new):
    """The scene's name only: hosts and models (<map>_Host_00, _Mesh_00, _M_grass, _Blocks_00) keep the map file's name in a renamed build."""
    return re.sub(re.escape(old) + "(?!_(Host|Mesh|M|Blocks)_)", new, text) if old else text


def renamed(v, old, new):
    if isinstance(v, dict):
        return {renamed(k, old, new): renamed(x, old, new) for k, x in v.items()}
    if isinstance(v, list):
        return [renamed(x, old, new) for x in v]
    return rename(v, old, new) if isinstance(v, str) else v


def by_id(v):
    """A list of table rows or placed actors, keyed by its id, so a moved row isn't reported as a changed one."""
    for key in ("__RowId", "Hash"):
        if v and all(isinstance(x, dict) and key in x for x in v) and len({x[key] for x in v}) == len(v):
            return {f"{key} {x[key]}": x for x in v}
    return dict(enumerate(v))


def diff(a, b, at=""):
    if type(a) is not type(b):
        yield f"{at}: {type(a).__name__} {a!r:.80} -> {type(b).__name__} {b!r:.80}"
    elif isinstance(a, (dict, list)):
        if isinstance(a, list):
            a, b = by_id(a), by_id(b)
        for k in list(a) + [k for k in b if k not in a]:
            if k not in b or k not in a:
                yield f"{at}/{k}: only in the {'control' if k in a else 'test'}"
            else:
                yield from diff(a[k], b[k], f"{at}/{k}")
    elif a != b:
        yield f"{at}: {a!r:.80} -> {b!r:.80}"


def table(raw):
    """A size table's hashed entries, and everything around them."""
    n = int.from_bytes(raw[14:18], "little")
    word = lambda i: int.from_bytes(raw[i:i + 4], "little")  # noqa: E731
    return {word(22 + 8 * i): word(26 + 8 * i) for i in range(n)}, raw[:14] + raw[18:22] + raw[22 + 8 * n:]


def contents(raw, old, new):
    if raw[:4] == b"SARC":
        s = zstool.Sarc(raw)
        return "pack", {n: s.read(n) for n in s.names()}
    if raw[:2] in (b"YB", b"BY"):
        return "byml", renamed(byml.loads(raw), old, new)
    return "bytes", raw


def compare(a, b, old, new):
    (kind, x), (kind2, y) = contents(a, old, new), contents(b, None, None)
    if kind != kind2:
        return [f"{kind} -> {kind2}"]
    if kind == "bytes":
        return [] if x == y else [f"bytes differ ({len(x)} -> {len(y)})"]
    if kind == "byml":
        return list(diff(x, y))
    out = [f"{n}: only in one pack" for n in sorted(set(x) ^ set(y))]
    return out + [f"{n}{line}" for n in sorted(set(x) & set(y)) if x[n] != y[n] for line in compare(x[n], y[n], old, new)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("control", type=Path)
    ap.add_argument("test", type=Path)
    ap.add_argument("--romfs", required=True, type=Path)
    ap.add_argument("--rename", default="=")
    a = ap.parse_args()
    old, new = a.rename.split("=")
    dicts = zsmod.dicts_by_id(a.romfs / "Pack/ZsDic.pack.zs")
    move = lambda s: rename(s, old, new)  # noqa: E731
    files = lambda d: {p.relative_to(d / "romfs").as_posix(): p for p in (d / "romfs").rglob("*") if p.is_file()}  # noqa: E731
    one, two = {move(k): (k, p) for k, p in files(a.control).items()}, files(a.test)
    unpacked = lambda p: zsmod.unzs(p.read_bytes(), dicts)[0] if p.suffix == ".zs" else p.read_bytes()  # noqa: E731
    print(f"{len(one)} and {len(two)} files; {sum(k != v[0] for k, v in one.items())} renamed")
    for k in sorted(set(one) ^ set(two)):
        print(f"FILE only in the {'control' if k in one else 'test'}: {k}")
    names, sizes, same = {}, None, 0
    for k in sorted(set(one) & set(two)):
        x, y = one[k][1].read_bytes(), two[k].read_bytes()
        if RSTB not in k and x == y and not old:
            same += 1
            continue
        x, y = unpacked(one[k][1]), unpacked(two[k])
        if RSTB in k:
            sizes = table(x), table(y)
            continue
        for raw, path in ((x, one[k][0]), (y, k)):
            if raw[:4] == b"SARC":
                names |= {zlib.crc32(n.encode()): n for n in zstool.Sarc(raw).names()}
        found = compare(x, y, old, new) if x != y else []
        same += not found
        for line in found:
            print(f"{k}: {line}")
    print(f"{same} files the same" + (" once renamed" if old else ""))
    for k, (was, _) in one.items():
        names |= {zlib.crc32(p.removesuffix(".zs").encode()): p.removesuffix(".zs") for p in (k, was)}
    (x, rest), (y, rest2) = sizes
    back = {zlib.crc32(move(n).encode()): zlib.crc32(n.encode()) for n in names.values() if move(n) != n}
    x = {next((h2 for h2, h1 in back.items() if h1 == h), h): v for h, v in x.items()}
    lines = [f"{names.get(h, hex(h))}: {x.get(h)} -> {y.get(h)}" for h in sorted(set(x) | set(y)) if x.get(h) != y.get(h)]
    print(f"size table: {len(x)} and {len(y)} entries, {len(lines)} differ" + ("" if rest == rest2 else "; the rest differs too"))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
