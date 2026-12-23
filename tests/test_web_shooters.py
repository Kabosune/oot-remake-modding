# SPDX-License-Identifier: GPL-3.0-only
"""The Web Shooters' swing core (mods/web-shooters/src/swing.c), built for this PC and flown through fake places.

    python3 tests/test_web_shooters.py                                    # about 10 s
    python3 tests/test_web_shooters.py --seeds 1000                       # more random flights (about a minute)
    python3 tests/test_web_shooters.py --original <clone> --luau <luau>   # also against the original script, on the same inputs

Needs clang; ld.lld, llvm-nm and Unicorn for the AArch64 part (skipped without them, and it says so). No game files. The original is
https://github.com/dreddsy/GTA-6-Webshooters, commit 59bf974; nothing of it is kept here but the port itself."""
import argparse
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC, HERE = REPO / "mods/web-shooters/src", REPO / "tests/web-shooters"
sys.path.insert(0, str(REPO / "tools"))
PARTS = 6
PATH_FRAMES, PATH_WIDTH = 600, 8          # path.h
ALLOWED = {"web_ray", "web_actor_to_world", "web_actor_to_local", "web_log", "memcpy", "memmove", "memset", "memcmp"}  # web.h, api/sdk/libc.c


def run(*cmd):
    return subprocess.run([shutil.which(str(cmd[0])) or str(cmd[0]), *map(str, cmd[1:])], capture_output=True, text=True)


def build(tmp):
    exe = tmp / "web_shooters.exe"
    cmd = ["clang", "-std=c11", "-g", "-O1", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", f"-I{SRC}", f"-I{HERE}", SRC / "swing.c", HERE / "test_swing.c", "-o", exe]
    libs = [] if os.name == "nt" else ["-lm"]
    if run(*cmd, "-fsanitize=address,undefined", "-fno-sanitize-recover=all", *libs).returncode or run(exe, "path").returncode:
        print("(this clang has no sanitizer libraries: running without them)")
        r = run(*cmd, *libs)
        assert r.returncode == 0, r.stderr
    return exe


def arm(tmp, exe):
    """The module's own flags: nothing imported, and the AArch64 code flies the same way as the PC's."""
    import kaemod
    objects = []
    for src in (SRC / "swing.c", HERE / "arm.c", REPO / "api/sdk/libc.c"):
        objects.append(tmp / (src.name + ".o"))
        r = run("clang", *kaemod.CFLAGS, "-Wno-unused-function", f"-I{SRC}", f"-I{HERE}", "-c", src, "-o", objects[-1])
        assert r.returncode == 0, r.stderr
    wanted = {l.split()[-1] for l in run("llvm-nm", "--undefined-only", objects[0]).stdout.splitlines() if l.strip()}
    assert wanted and wanted <= ALLOWED, f"swing.c needs {sorted(wanted - ALLOWED)}"
    print(f"AArch64: builds with the mods' flags, needs only {', '.join(sorted(wanted))}")
    try:
        from unicorn import UC_ARCH_ARM64, UC_MODE_ARM, Uc
        from unicorn.arm64_const import UC_ARM64_REG_CPACR_EL1, UC_ARM64_REG_LR, UC_ARM64_REG_SP
    except ImportError:
        print("AArch64: not run, no Unicorn")
        return
    elf, base = tmp / "arm.elf", 0x10000000
    r = run("ld.lld", "-m", "aarch64linux", "-static", f"--image-base={base:#x}", "-e", "arm_start", "-o", elf, *objects)
    assert r.returncode == 0, r.stderr
    data, names = elf.read_bytes(), {l.split()[-1]: int(l.split()[0], 16) for l in run("llvm-nm", elf).stdout.splitlines()}
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    uc.mem_map(base, 0x400000); uc.mem_map(0x20000000, 0x100000)
    phoff, phnum = struct.unpack_from("<Q", data, 32)[0], struct.unpack_from("<H", data, 56)[0]
    for i in range(phnum):
        kind, _, off, addr, _, size, _, _ = struct.unpack_from("<IIQQQQQQ", data, phoff + i * 56)
        if kind == 1: uc.mem_write(addr, data[off:off + size])
    uc.reg_write(UC_ARM64_REG_CPACR_EL1, 3 << 20); uc.reg_write(UC_ARM64_REG_SP, 0x200f0000); uc.reg_write(UC_ARM64_REG_LR, 0x20000000)
    uc.emu_start(names["arm_start"], 0x20000000)
    count = PATH_FRAMES * PATH_WIDTH
    here = [float(x) for x in run(exe, "path").stdout.split()]
    there = struct.unpack(f"<{count}f", uc.mem_read(names["arm_out"], count * 4))
    assert len(here) == count
    rows = [(here[i:i + PATH_WIDTH], there[i:i + PATH_WIDTH]) for i in range(0, count, PATH_WIDTH)]
    gap = max(abs(a - b) for x, y in rows for a, b in zip(x[:3] + x[5:], y[:3] + y[5:]))
    other = sum(x[3:5] != list(y[3:5]) for x, y in rows)
    assert gap < 0.05 and other <= 6 and len({x[3] for x, _ in rows}) >= 3, f"differs from the PC by {gap:.3f} m, {other} frames in another state or clip"
    print(f"AArch64 in Unicorn: the same flight as on the PC, {len(rows)} frames, at most {gap * 1000:.2f} mm apart")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=100, help="random flights in each of the six parts")
    p.add_argument("--original", type=Path); p.add_argument("--luau", type=Path)
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        exe, bad, unseen = build(tmp), 0, None
        with ThreadPoolExecutor(PARTS + 1) as pool:
            for r in pool.map(lambda c: run(exe, *c), [("all",)] + [("monkey", k * 100, a.seeds) for k in range(PARTS)]):
                print("\n".join(l for l in (r.stdout + r.stderr).splitlines() if "clips not seen" not in l)); bad |= r.returncode
                left = {c for l in r.stdout.splitlines() if "clips not seen" in l for c in l.split(":")[1].split()}
                unseen = left if unseen is None else unseen & left
        assert not bad, "failed"
        unseen = (unseen or set()) - {"calm"}               # Animations: Minimal; anim.c puts it in, the swing never asks for it
        assert a.seeds < 100 or not unseen, f"clips that are never played: {sorted(unseen)}"
        print(f"clips never played: {', '.join(sorted(unseen)) or 'none'}")
        if all(map(shutil.which, ("ld.lld", "llvm-nm"))): arm(tmp, exe)
        else: print("AArch64: not built, no ld.lld or llvm-nm")
        if a.original and a.luau:
            sys.stdout.flush()
            assert subprocess.run([sys.executable, str(HERE / "compare.py"), str(a.original), str(a.luau), str(exe)]).returncode == 0
    print("web shooters, swing core: ok")


if __name__ == "__main__":
    main()
