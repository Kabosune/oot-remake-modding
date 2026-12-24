# SPDX-License-Identifier: GPL-3.0-only
"""Movement Styles' core (mods/movement-styles/src/move.c), built for this PC and run through fake places, next to portable-mods' own solver.

    python3 tests/test_movement_styles.py                               # a few seconds
    python3 tests/test_movement_styles.py compare --loud                # one group, with the mod's log
    python3 tests/test_movement_styles.py --original <portable-mods>    # also: are portable/'s files still that commit's?

Needs clang. No game files. The solver in mods/movement-styles/portable is https://github.com/Kabosune/portable-mods, commit 2c80611, unchanged:
its git blob hashes are checked here."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MOD, HERE = REPO / "mods/movement-styles", REPO / "tests/movement-styles"
COMMIT = "2c80611a9ba9e591e3ea9423f88b594f218f70af"
BLOBS = {   # git ls-tree -r <COMMIT>
    "quake-movement/core/qm_physics.c": "336b69e9ec54101e7ae33306137dc13c2875e756",
    "quake-movement/core/qm_physics.h": "c33157d534de8276ad708044bb50ca31f3f967cb",
    "quake-movement/core/qm_traversal.h": "ef283e4e5d0c18094492c39ad7390cd900fb84e9",
    "grapple/core/grapple_physics.c": "3bdfd6bc9dba73bb1ca58ab594d149c9cfeae92c",
    "grapple/core/grapple_physics.h": "6d9f72e30ffeac1dea190151427a0b476dca2f89",
}
GROUPS = ("maths", "compare", "sandbox", "stick", "moves", "places", "manners", "jumps")


def run(*cmd):
    return subprocess.run([shutil.which(str(cmd[0])) or str(cmd[0]), *map(str, cmd[1:])], capture_output=True, text=True)


def check_sources(clone):
    for path, blob in BLOBS.items():
        data = (MOD / "portable" / Path(path).name).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == blob, f"portable/{Path(path).name} isn't portable-mods' own file any more"
        if clone:
            got = run("git", "-C", clone, "rev-parse", f"{COMMIT}:mods/{path}").stdout.strip()
            assert got == blob, f"{path} in {clone} is {got}"
    print(f"sources: {len(BLOBS)} files, exactly portable-mods' at {COMMIT[:7]}{' (checked against the clone)' if clone else ''}")


def build(exe):
    # the include path has src and the mod's folder only through -iquote: <math.h> must be the PC's here
    cmd = ["clang", "-std=c11", "-g", "-O1", "-Wall", "-Wextra", "-Werror", "-Wno-unknown-pragmas", "-D_CRT_SECURE_NO_WARNINGS", "-iquote", MOD, "-iquote", MOD / "src",
           f'-DMODULE_MATH="{(MOD / "math.h").as_posix()}"', MOD / "src/move.c", MOD / "portable/qm_physics.c", MOD / "portable/grapple_physics.c",
           HERE / "test_move.c", HERE / "shim.c", "-o", exe] + ([] if os.name == "nt" else ["-lm"])
    if run(*cmd, "-fsanitize=address,undefined", "-fno-sanitize-recover=all").returncode or run(exe, "manners").returncode not in (0, 1):
        print("(this clang has no sanitizer libraries: running without them)")
        r = run(*cmd)
        assert r.returncode == 0, r.stderr


def main():
    args = sys.argv[1:]
    clone = args[args.index("--original") + 1] if "--original" in args else None
    groups = [g for g in GROUPS if g in args] or GROUPS
    check_sources(clone)
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "move.exe"
        build(exe)
        with ThreadPoolExecutor() as pool:
            results = list(pool.map(lambda g: run(exe, g, *(["loud"] if "--loud" in args else [])), groups))
    for r in results:
        print(r.stdout.rstrip()[:12000], r.stderr.rstrip()[:3000], sep="\n" if r.stderr else "")
    failed = [g for g, r in zip(groups, results) if r.returncode]
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")
    print("all Movement Styles core tests passed")


if __name__ == "__main__":
    main()
