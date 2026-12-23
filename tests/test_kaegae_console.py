"""What a console may be stricter about than an emulator, checked in the built modules: Core and
every mod in this repo that runs on it, built as they ship (tools/kaemod.py).

    python3 tests/test_kaegae_console.py                  # build them all and check
    python3 tests/test_kaegae_console.py some.zip ...     # check the modules in built zips instead
    python3 tests/test_kaegae_console.py main.bin ...     # also start Core on your real main (any version
                                                          # with a symbol pack), its code unreadable and readable

  registers   after each system call (svc), follows the code and reports every register the call may
              have changed that is read before it is set again (api/include/kae_svc.h)
  MOD0        all thirteen words of the module header are there and point at the right things
  hook stubs  the tag before them was raised when they changed, and Core and its .ips agree on the marker
  a main      Core's start with the right .ips, an old one, another mod's and none; another build ID
  load only   a zip with "load-only" in its name: its start makes no system call, writes no memory and
              runs nothing outside itself (with a main)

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
from unicorn import UC_HOOK_CODE, UC_HOOK_INTR, UC_HOOK_MEM_WRITE, UcError

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tests"))
import kaemod  # noqa: E402

MODS = [REPO / "mods" / m for m in ("adventure-log", "drunk-mode", "equip-anything", "first-person/core", "flashlight-lantern",
                                    "fpv-drone/core", "moon-jump", "mouse-grab", "slopped-up-sloperina", "speedometer",
                                    "web-shooters", "world-tools")]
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


def start_on(image, core, ips, sdk, readable=False, build_id=None, seen=None):
    """Core's start on a real main, patched with `ips`, in strict console mode (with `readable`, main's
    code can be read all the same). Only main's import slots are relocated, and the part of its data its
    own start code locks (up to the page of the first slot) is read-only. Returns (pack, log, number of
    import slots changed, the hook slots). `seen`, a dict, gets what the start did: how many system calls,
    memory writes (the stack included), instructions, and instructions outside Core's module."""
    import test_kaegae_modules as modules
    emu = modules.emu
    build = kaemod.main_build(image)
    assert build, f"{image}: not a main image of any build with a symbol pack"
    pack = kaemod.hook_builds()[build][0]
    data, mod0 = bytearray(Path(image).read_bytes()), pack["detect"]["mod0"]
    if ips:
        at = 5
        while ips[at:at + 4] != b"EEOF":
            offset, size = struct.unpack_from(">IH", ips, at)
            data[offset - 0x100:offset - 0x100 + size] = ips[at + 6:at + 6 + size]
            at += 6 + size
    if build_id:
        note = mod0 + struct.unpack_from("<i", data, mod0 + 0x2C)[0]
        assert data[note + 16:note + 36] == bytes.fromhex(build), "main's note doesn't hold the pack's build ID"
        data[note + 16:note + 36] = bytes.fromhex(build_id)
    data = bytes(data)
    dynamic, bss, bss_end, _, _, _, relro = (mod0 + f for f in struct.unpack_from("<7i", data, mod0 + 4))
    tags = dict(struct.unpack_from("<qQ", data, dynamic + 16 * i) for i in range(64))
    base, p = modules.MAIN_BASE, emu.Process(lose_registers=True, execute_only=not readable)
    real = p.load("main", base, [(0, data[:mod0 & ~0xFFF], mod0 & ~0xFFF), (mod0 & ~0xFFF, data[mod0 & ~0xFFF:relro], relro - (mod0 & ~0xFFF)),
                                 (relro, data[relro:], bss_end - relro)], size=pack["detect"]["size"])
    slots = [struct.unpack_from("<Q", data, tags[emu.DT_JMPREL] + at)[0] for at in range(0, tags[emu.DT_PLTRELSZ], 24)]
    for slot in slots:
        p.write(base + slot, struct.pack("<Q", base + struct.unpack_from("<Q", data, slot)[0]))
    p.uc.mem_protect(base + relro, (min(slots) & ~0xFFF) - relro, emu.UC_PROT_READ)
    real.exports = {"nnMain": base + pack["detect"]["nnmain"], "aligned_alloc": base}
    p.load("subsdk1", modules.CORE_BASE, emu.nso_segments(core))
    p.load("sdk", modules.SDK_BASE, emu.elf_segments(sdk))
    p.write(emu.RETURN_AT + 0x100, bytes(8))
    find = p._dynamic      # main's own symbols and relocations are left out: thousands, and Core needs two names
    p._dynamic = lambda m: {emu.DT_HASH: emu.RETURN_AT + 0x100 - base} if m is real else find(m)
    p.link()
    assert not p.unresolved, p.unresolved
    before = {slot: p.u64(base + slot) for slot in slots}
    if seen is not None:
        module = p.modules[1]
        seen.update(calls=0, writes=0, instructions=0, outside=0)

        def step(uc, at, size, _):
            seen["instructions"] += 1
            seen["outside"] += not module.base <= at < module.base + module.size
        p.uc.hook_add(UC_HOOK_CODE, step)
        p.uc.hook_add(UC_HOOK_MEM_WRITE, lambda *_: seen.update(writes=seen["writes"] + 1))
        p.uc.hook_add(UC_HOOK_INTR, lambda *_: seen.update(calls=seen["calls"] + 1))
    p.call(p.modules[1].init)
    changed = sum(p.u64(base + slot) != was for slot, was in before.items())
    return "\n  ".join(p.log), changed, struct.unpack("<3Q", p.read(base + pack["core"]["hook-slots"], 24))


def check_real_main(image, core):
    """Core on a real main with its own .ips, an older Core's, another mod's and none, main's code
    unreadable and readable; and with another build ID in main."""
    import test_kaegae_modules as modules
    build = kaemod.main_build(image)
    assert build, f"{image}: not a main image of any build with a symbol pack"
    pack = kaemod.hook_builds()[build][0]
    with zipfile.ZipFile(REPO / "tests" / "kaegae" / "old-mods" / "kaegae-core-0.9.2-ips.zip") as z:
        old = z.read(f"{build}.ips")
    with tempfile.TemporaryDirectory() as tmp:
        sdk = modules.build_fakes(Path(tmp), pack=pack)[1]["sdk"]
    own = kaemod.hook_patch(image, build)[0]
    join, foreign = modules.joined, modules.another_mods_ips(pack)
    for name, ips, with_marker in (("own .ips", own, 3), ("0.9.2's, then its own", join(old, own), 3), ("its own, then 0.9.2's", join(own, old), 0),
                                   ("0.9.2's .ips", old, None), ("another mod's .ips", foreign, None), ("no .ips", None, None)):
        for readable in (False, True):
            log, changed, slots = start_on(image, core, ips, sdk, readable)
            assert f"game {pack['version']}, main at" in log and "5 of 5 controller styles" in log, log
            assert changed == len(pack["plt-dynamic"]) == 8, changed
            word = "hook point in place: " if readable else "hook point on, NOT CHECKED: "
            on = (with_marker if readable else 3) if with_marker is not None else 0      # hook points on
            assert log.count("hook point in place: ") + log.count("NOT CHECKED: ") == log.count(word) == on, (name, readable, log)
            assert sum(map(bool, slots)) == on and len(re.findall(r"hook point \S+ off: ", log)) == 3 - on, (name, readable, log)
            assert ("can't be read here, and" in log) == (not readable and not on), (name, readable, log)
    print(f"Core on the real main of {pack['version']}: ok (8 imports in place; 3 hook points on with its own .ips, "
          "off with 0.9.2's, another mod's or none, main's code unreadable and readable)")
    assert stub_slots(own, pack) == pack["core"]["hook-slots"] != stub_slots(old, pack), "0.9.2's stubs read this Core's hook slots"
    print("0.9.2's stubs read other hook slots than this Core fills: ok")
    other = build[:-1] + ("0" if build[-1] != "0" else "1")
    log, changed, slots = start_on(image, core, own, sdk, build_id=other)
    assert f"its build ID is {other}" in log and "unknown game build, doing nothing" in log and not changed and not any(slots), log
    print("the same main with another build ID: ok (refused, nothing changed in it)")


def check_load_only(image, name, core, full):
    """A load-only module's start does nothing at all, in strict console mode. `full`, a normal Core
    if there is one, shows that the same count sees a start that does something."""
    import test_kaegae_modules as modules
    build = kaemod.main_build(image)
    pack = kaemod.hook_builds()[build][0]
    with tempfile.TemporaryDirectory() as tmp:
        sdk = modules.build_fakes(Path(tmp), pack=pack)[1]["sdk"]
    did = {}
    log, changed, slots = start_on(image, core, None, sdk, seen=did)
    assert not (log or changed or any(slots) or did["calls"] or did["writes"] or did["outside"]) and did["instructions"], (name, did, log)
    print(f"{name} on the real main of {pack['version']}: ok (no system call, no write, {did['instructions']} instruction(s) run)")
    if full:
        did = {}
        start_on(image, full, None, sdk, seen=did)
        assert did["calls"] and did["writes"] and did["outside"] == 0, did
        print(f"  the full Core, counted the same way: {did['calls']} system calls, {did['writes']} writes")


def stub_slots(patch, pack):
    """The address (module offset) where the first stub in a Core .ips looks for its hook slot: adrp + ldr."""
    code, at = int(pack["core"]["hook-code"].split("..")[0], 16), 5
    while patch[at:at + 4] != b"EEOF":
        offset, size = struct.unpack_from(">IH", patch, at)
        if offset - 0x100 == code:
            adrp, ldr = struct.unpack_from("<2I", patch, at + 6 + 8)      # after the tag
            assert adrp & 0x9F00001F == 0x90000010 and ldr & 0xFFC003FF == 0xF9400210, "the first stub doesn't begin with adrp, ldr"
            pages = (adrp >> 5 & 0x7FFFF) << 2 | adrp >> 29 & 3      # forward: .bss is after the code
            return ((code + 8) & ~0xFFF) + (pages << 12) + (ldr >> 10 & 0xFFF) * 8
        at += 6 + size
    raise AssertionError("no hook stubs in this .ips")


# The tag in front of each stub, and a hash of the stubs it stands for (kaemod.hook_marker over every
# build's stubs and jumps). See check_tag.
STUBS = ("KPHOOK03", "f3eaef5217812ff6ada30ca9da99fd97")


def stubs_hash(source=kaemod.CORE / "hookpoints.S"):
    return b"".join(kaemod.hook_marker(kaemod.hook_records(b, source))[8:] for b in sorted(kaemod.hook_builds())).hex()


def check_tag():
    """The stubs in main and Core's module agree on how arguments are handed over. Two things tell that a
    stub in main belongs to this module: the tag before it (where main's code can be read) and the
    marker (where it can't). The marker follows from the stubs. The tag is raised by hand: this fails
    when a stub changed and the tag didn't."""
    text = (kaemod.CORE / "hookpoints.S").read_text()
    tags = set(re.findall(r'\.ascii\s+"(KPHOOK\d\d)"', text))
    value = re.search(r"#define TAG 0x([0-9A-F]+)ULL", (kaemod.CORE / "hooks.c").read_text())[1]
    assert tags == {bytes.fromhex(value)[::-1].decode()}, f"hookpoints.S has {tags}, hooks.c {value}"
    now = (*tags, stubs_hash())
    assert now == STUBS, (f"Core's hook stubs changed: raise the tag in hookpoints.S and hooks.c if it is still {STUBS[0]}, "
                          f"then put {now} in STUBS here. If a stub hands its arguments over differently, move the hook "
                          "slots too (api/DESIGN.md, Hook points)")
    with tempfile.TemporaryDirectory() as tmp:
        changed = Path(tmp) / "hookpoints.S"
        changed.write_text(text.replace("[sp, #-0x30]!", "[sp, #-0x40]!", 1).replace("[sp], #0x30", "[sp], #0x40", 1))
        assert changed.read_text() != text and stubs_hash(changed) != STUBS[1], "a changed stub kept its marker"
    print("hook stubs: ok (the tag belongs to these stubs, and a changed stub changes the marker)")


def check_markers(core):
    """Core's module looks for the very bytes its .ips files write."""
    for build, (pack, *_rest) in kaemod.hook_builds().items():
        marker = kaemod.hook_marker(kaemod.hook_records(build))
        record = struct.pack(">IH", pack["core"]["hook-marker"] + 0x100, 16) + marker
        assert record in kaemod.hook_patch(build=build)[0], f"{pack['version']}: the marker isn't in the .ips"
        assert any(marker in data for _, data in segments(core)), f"{pack['version']}: Core wasn't built with the .ips's marker"
    print("markers: ok (Core and its .ips files agree, every build)")


def check_strict_mode():
    """Strict mode has to refuse every read of an execute-only page, also of one that has just run."""
    import test_kaegae_modules as modules
    emu = modules.emu
    code, reader = 0x10000000, 0x20003000      # not the same page number in the low bits: they would share a TLB slot, which hides the leak
    for ran in (False, True):
        p = emu.Process(execute_only=True)
        for at, words in ((code, (0xD503201F, 0xD61F0040)), (reader, (0xF9400020, 0xD65F03C0))):      # nop, br x2; ldr x0, [x1], ret
            p.uc.mem_map(at, 0x1000)
            p.write(at, struct.pack("<2I", *words))
        p.uc.mem_protect(code, 0x1000, emu.UC_PROT_EXEC)
        try:
            p.call(code if ran else reader, 0, code, reader)
        except UcError:
            continue
        raise AssertionError(f"a read of an execute-only page got through ({'after it ran' if ran else 'before it ran'})")
    print("strict console mode: ok (a read of main's code is refused, also right after that code ran)")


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
    check_strict_mode()
    check_tag()
    cores = {name: nso for name, nso in modules.items() if name == "Core" or name.endswith(kaemod.CORE_SLOT)}
    load_only = {name: nso for name, nso in cores.items() if "load-only" in name}
    full = list(dict.fromkeys(nso for name, nso in cores.items() if name not in load_only))      # the same module once
    for core in full:
        check_markers(core)
    for image in mains:
        for core in full:
            check_real_main(image, core)
        for name, nso in load_only.items():
            check_load_only(image, name, nso, full[0] if full else None)


if __name__ == "__main__":
    main()
