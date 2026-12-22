"""What a console may be stricter about than an emulator, checked in the built modules: Core and
every mod in this repo that runs on it, built as they ship (tools/kaemod.py).

    python3 tests/test_kaegae_console.py                  # build them all and check
    python3 tests/test_kaegae_console.py some.zip ...     # check the modules in built zips instead
    python3 tests/test_kaegae_console.py main.bin ...     # also start Core on your real main (any version
                                                          # with a symbol pack), its code unreadable

  registers   after each system call (svc), follows the code and reports every register the call may
              have changed that is read before it is set again (api/include/kae_svc.h)
  MOD0        all thirteen words of the module header are there and point at the right things

The scan follows branches and jumps, but not calls or returns: past those the compiler already
expects x0-x17 and the caller-saved v registers to be gone. A changed x1-x7 handed to a call would
be missed. tests/test_kaegae_modules.py runs the modules in strict console mode as well.

Needs clang, ld.lld, llvm-nm, llvm-objcopy, Python 3.11+, Capstone and (for a main) Unicorn 2.
"""
import re
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tests"))
import kaemod  # noqa: E402

MODS = [REPO / "mods" / m for m in ("adventure-log", "drunk-mode", "equip-anything", "first-person/core", "flashlight-lantern",
                                    "fpv-drone/core", "moon-jump", "mouse-grab", "slopped-up-sloperina", "speedometer",
                                    "world-tools")]
RETURNS = {0x6: {"x0", "x1"}, 0x29: {"x0", "x1"}}      # what a call hands back; x0 for the others
CHANGED = {f"x{i}" for i in range(18)} | {f"v{i}" for i in (*range(8), *range(16, 32))}


def segments(nso):
    """[(offset in memory, bytes)] of an uncompressed NSO: code, read-only data, data."""
    assert nso[:4] == b"NSO0"
    out = []
    for i in range(3):
        offset, vaddr, size = struct.unpack_from("<III", nso, 0x10 + 0x10 * i)
        out.append((vaddr, nso[offset:offset + size]))
    return out


def whole(name):
    """w9 -> x9; b3, h3, s3, d3, q3 -> v3."""
    m = re.fullmatch(r"([wxbhsdqv])(\d+)", name)
    return name if not m else ("x" if m[1] in "wx" else "v") + m[2]


def stale_reads(code):
    """(number of svc in the code, [(svc's offset, reader's offset, instruction, registers)])."""
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    calls = [at for at in range(0, len(code) - 3, 4) if struct.unpack_from("<I", code, at)[0] & 0xFFE0001F == 0xD4000001]
    found = []
    for svc in calls:
        number = struct.unpack_from("<I", code, svc)[0] >> 5 & 0xFFFF
        todo, seen = [(svc + 4, frozenset(CHANGED - RETURNS.get(number, {"x0"})))], {}
        while todo:
            at, lost = todo.pop()
            lost = lost - seen.get(at, frozenset())
            if not lost or not 0 <= at < len(code):
                continue
            seen[at] = seen.get(at, frozenset()) | lost
            ins = next(md.disasm(code[at:at + 4], at), None)
            if ins is None:       # data after a call that doesn't return
                continue
            reads, writes = ({whole(ins.reg_name(r)) for r in regs} for regs in ins.regs_access())
            if ins.mnemonic == "fmov" and "#" in ins.op_str:
                reads = set()         # Capstone says it reads the register it only sets
            if reads & lost:
                found.append((svc, at, f"{ins.mnemonic} {ins.op_str}", sorted(reads & lost)))
            lost = lost - reads - writes      # each one is reported once
            name = ins.mnemonic
            if name in ("bl", "blr", "br", "ret", "brk", "udf") or name.startswith(("blra", "bra", "reta")):
                continue
            if name == "b":
                todo.append((ins.operands[0].imm, lost))
                continue
            if name.startswith("b.") or name in ("cbz", "cbnz", "tbz", "tbnz"):
                todo.append((ins.operands[-1].imm, lost))
            todo.append((at + 4, lost))
    return len(calls), found


def check_header(name, nso):
    (_, code), (ro_at, ro), (data_at, _) = segments(nso)
    mod0 = struct.unpack_from("<I", code, 4)[0]
    word = lambda at, form="<I": struct.unpack_from(form, ro, at - ro_at)      # noqa: E731
    magic, *fields = word(mod0, "<4s12i")
    dynamic, bss, bss_end, eh, eh_end, record, relro, relro_end, title, title_end, note, note_end = (mod0 + f for f in fields)
    assert magic == b"MOD0", f"{name}: no MOD0"
    assert data_at <= dynamic < bss <= record < bss_end and ro_at <= eh <= eh_end, f"{name}: MOD0's first fields"
    assert relro == relro_end == data_at and relro % 0x1000 == 0, f"{name}: the read-only part should be empty"
    zero, length = word(title, "<II")
    text = ro[title + 8 - ro_at:title_end - ro_at]
    assert (zero, length, text) == (0, len(text), b"KaeGae"), f"{name}: the module name is {zero} {length} {text}"
    sizes = word(note, "<III4s")
    assert sizes == (4, 20, 3, b"GNU\0") and note_end == note + 0x24, f"{name}: the build ID note is {sizes}"
    assert ro[note + 16 - ro_at:note_end - ro_at] == nso[0x40:0x54], f"{name}: the note and the NSO header disagree"


def built():
    """{name: NSO} of Core and every mod, each mod as its own module."""
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        for n in range(0, len(MODS), len(kaemod.MOD_SLOTS)):
            mods = [kaemod.Mod(m) for m in MODS[n:n + len(kaemod.MOD_SLOTS)]]
            files = kaemod.build(mods, False, Path(tmp) / str(n))
            out["Core"] = files[f"exefs/{kaemod.CORE_SLOT}"]
            out.update((mod.name, files[f"exefs/{slot}"]) for slot, mod in zip(kaemod.MOD_SLOTS, mods))
    return out


def in_zip(path):
    with zipfile.ZipFile(path) as z:
        return {f"{Path(path).name} {n.rsplit('/', 1)[-1]}": z.read(n) for n in z.namelist() if "/subsdk" in n}


def start_on(image, core):
    """Core's start in strict console mode on a real main: only its import slots are relocated, and
    the part of its data its own start code locks (up to the page of the first slot) is read-only."""
    import test_kaegae_modules as modules
    emu = modules.emu
    build = kaemod.main_build(image)
    assert build, f"{image}: not a main image of any build with a symbol pack"
    pack = kaemod.hook_builds()[build][0]
    data, mod0 = Path(image).read_bytes(), pack["detect"]["mod0"]
    dynamic, bss, bss_end, _, _, _, relro = (mod0 + f for f in struct.unpack_from("<7i", data, mod0 + 4))
    tags = dict(struct.unpack_from("<qQ", data, dynamic + 16 * i) for i in range(64))
    base, p = modules.MAIN_BASE, emu.Process(lose_registers=True, execute_only=True)
    real = p.load("main", base, [(0, data[:mod0 & ~0xFFF], mod0 & ~0xFFF), (mod0 & ~0xFFF, data[mod0 & ~0xFFF:relro], relro - (mod0 & ~0xFFF)),
                                 (relro, data[relro:], bss_end - relro)], size=pack["detect"]["size"])
    slots = [struct.unpack_from("<Q", data, tags[emu.DT_JMPREL] + at)[0] for at in range(0, tags[emu.DT_PLTRELSZ], 24)]
    for slot in slots:
        p.write(base + slot, struct.pack("<Q", base + struct.unpack_from("<Q", data, slot)[0]))
    p.uc.mem_protect(base + relro, (min(slots) & ~0xFFF) - relro, emu.UC_PROT_READ)
    real.exports = {"nnMain": base + pack["detect"]["nnmain"], "aligned_alloc": base}
    with tempfile.TemporaryDirectory() as tmp:
        sdk = modules.build_fakes(Path(tmp), pack=pack)[1]["sdk"]
    p.load("subsdk1", modules.CORE_BASE, emu.nso_segments(core))
    p.load("sdk", modules.SDK_BASE, emu.elf_segments(sdk))
    p.write(emu.RETURN_AT + 0x100, bytes(8))
    find = p._dynamic      # main's own symbols and relocations are left out: thousands, and Core needs two names
    p._dynamic = lambda m: {emu.DT_HASH: emu.RETURN_AT + 0x100 - base} if m is real else find(m)
    p.link()
    assert not p.unresolved, p.unresolved
    before = {slot: p.u64(base + slot) for slot in slots}
    p.call(p.modules[1].init)
    log = "\n  ".join(p.log)
    changed = sum(p.u64(base + slot) != was for slot, was in before.items())
    assert f"game {pack['version']}, main at" in log and "5 of 5 controller styles" in log and " off" not in log, log
    assert log.count("hook point in place") == 3 and log.count("not checked") == 3, log
    assert changed == len(pack["plt-dynamic"]) == 8, changed
    print(f"Core on the real main of {pack['version']}, its code unreadable: ok (version found, 8 imports and 3 hook points in place)")


def main():
    modules = {}
    mains = [a for a in sys.argv[1:] if a.endswith(".bin")]
    for path in sys.argv[1:]:
        if path not in mains:
            modules.update(in_zip(path))
    failed = 0
    modules = modules or built()
    for name, nso in modules.items():
        count, found = stale_reads(segments(nso)[0][1])
        problems = [f"svc at +{svc:#x}, then +{at:#x} {text}: {', '.join(regs)} may be gone" for svc, at, text, regs in found]
        try:
            check_header(name, nso)
        except (AssertionError, struct.error) as e:
            problems.append(f"header: {e}")
        print(f"{name}: {count} system calls, " + ("ok" if not problems else f"{len(problems)} problems"))
        for p in problems:
            print("  " + p)
        failed += bool(problems)
    if failed:
        sys.exit(f"{failed} modules with problems")
    print("all modules: ok (no register read after a system call may have changed it, complete MOD0 headers)")
    for image in mains:
        start_on(image, next(nso for name, nso in modules.items() if name == "Core" or name.endswith(kaemod.CORE_SLOT)))


if __name__ == "__main__":
    main()
