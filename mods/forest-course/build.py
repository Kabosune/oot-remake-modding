#!/usr/bin/env python3
"""Make the Forest Course map from your own dump of the game (version 1.1.1).

    python build.py --romfs <your dump's romfs folder>

Makes the course's own models and textures, then the map: "KaeGae Map - Forest Course", next to this script's folder. That folder goes
into the emulator's load/0400486024DEC000/. It holds changed game files, so keep it to yourself.
Needs Python 3.11 or newer and: python -m pip install numpy pillow zstandard astc-encoder-py
"""
import argparse
import importlib.util
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
IN_ZIP = (HERE / "files").is_dir()                       # the download has its parts in files/, laid out as in the repo
ROOT = HERE / "files" if IN_ZIP else HERE.parents[1]
NAME = "KaeGae Map - Forest Course"
TABLES = "System/Resource"
TABLE = "ResourceSizeTable.Product.111.Nin_Ounce_NVN2.rsizetable.zs"   # only 1.1.1 has this one
MODULES = {"numpy": "numpy", "PIL": "pillow", "zstandard": "zstandard", "astc_encoder": "astc-encoder-py"}


def romfs_folder(given):
    """The folder with Pack, Banc, System, ... in it: `given`, or a romfs folder inside it."""
    for r in (given, given / "romfs"):
        if (r / "Pack/ZsDic.pack.zs").is_file():
            if (r / TABLES / TABLE).is_file():
                return r
            found = ", ".join(sorted(p.name for p in (r / TABLES).glob("ResourceSizeTable*"))) or "no size table"
            sys.exit(f"{r} isn't from game version 1.1.1, the only one this map works with.\nExpected {TABLES}/{TABLE}, found: {found}")
    sys.exit(f"{given} isn't the game's romfs folder: it should have folders named Pack, Banc and System in it.")


def run(*command):
    code = subprocess.run([sys.executable, *map(str, command)]).returncode
    if code:
        sys.exit(f"\nStopped: {Path(command[0]).name} failed, see above. Don't install what it may have left.")


def main():
    if sys.version_info < (3, 11):
        sys.exit("This needs Python 3.11 or newer.")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--romfs", required=True, type=Path, help="the romfs folder of your own 1.1.1 dump")
    ap.add_argument("--out", type=Path, required=not IN_ZIP, help="where to put the map's folder (default: next to this script's folder)")
    a = ap.parse_args()
    missing = [package for module, package in MODULES.items() if not importlib.util.find_spec(module)]
    if missing:
        sys.exit(f"Missing: {', '.join(missing)}. Run this first:\n\n    python -m pip install {' '.join(missing)}")
    romfs, out = romfs_folder(a.romfs.resolve()), (a.out or HERE.parent).resolve()
    if (out / NAME).exists():
        sys.exit(f"{out / NAME} is already there: move or delete it first.")
    print("1 of 2: the course's models and textures", flush=True)
    run(ROOT / "maps/forest/make.py")
    print("\n2 of 2: the map. This takes some minutes and stays quiet for most of them", flush=True)
    run(ROOT / "tools/kaemap.py", "build", ROOT / "maps/forest.toml", "--romfs", romfs, "--out", out)
    print(f"\nDone. Copy this folder into the emulator's load/0400486024DEC000 folder:\n    {out / NAME}")


if __name__ == "__main__":
    main()
