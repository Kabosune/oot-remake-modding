#!/usr/bin/env python3
"""Pack the Forest Course download: only our own text files, no models, no textures, nothing from the game.

    python3 mods/forest-course/pack.py            writes releases/forest-course.zip

Same input, same zip, whatever the line endings of the checkout. The zip is a copy of the tools as they are now:
after a change to them, build the map from a new zip and compare it before replacing the download.
"""
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TOP = "0400486024DEC000/Forest Course/"
OWN = ["README.txt", "build.py", "mod.toml"]
PARTS = ["maps/forest.toml", "maps/forest/make.py", "maps/island/make.py", "mods/custom-map-tests/build_tests.py"] + [
    f"tools/{name}.py" for name in ("bntx", "byml", "kaeblocks", "kaemap", "kaemesh", "navmesh", "nightlight", "phsh", "zsmod", "zstool")]


def main():
    files = {name: HERE / name for name in OWN} | {"LICENSE": REPO / "LICENSE"} | {f"files/{rel}": REPO / rel for rel in PARTS}
    out = REPO / "releases" / "forest-course.zip"
    with zipfile.ZipFile(out, "w") as z:
        for rel, path in sorted(files.items()):
            info = zipfile.ZipInfo(TOP + rel, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type, info.create_system = zipfile.ZIP_DEFLATED, 3
            info.external_attr = 0o644 << 16
            z.writestr(info, path.read_bytes().replace(b"\r\n", b"\n"))
    print(f"{out.name}: {len(files)} files, {out.stat().st_size} bytes")


if __name__ == "__main__":
    main()
