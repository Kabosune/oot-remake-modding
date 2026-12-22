#!/usr/bin/env python3
"""Verify NSO0 header generation (tools/mknso.py) and hardware-test / Core NSOs.

    python3 tests/test_mknso.py

Checks:
  1. Synthetic ELF -> NSO0 packing: magic, flags, ModuleNameOffset=0 (0x1C), ModuleNameSize=0 (0x2C),
     segment offsets/sizes/alignment, BSS size, GNU build ID, reserved bytes, SHA-256 hashes, and
     rejection of invalid segment layouts.
  2. Real compiled KaeGae Core modules (normal, KAE_NO_DEBUG_OUT, KAE_LOAD_ONLY) when clang + ld.lld
     are available, including confirming zero `svc #0x27` (0xd40004e1) instructions in the hardware
     test builds.
  3. Shipped kaiHEN hardware-test zips and releases/kaegae-core.zip.
"""
import hashlib
import shutil
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import kaemod  # noqa: E402
import mknso  # noqa: E402

SVC_OUTPUT_DEBUG_STRING = struct.pack("<I", 0xD40004E1)   # svc #0x27


def parse_and_check_nso(nso, label="nso"):
    assert len(nso) >= 0x100, f"{label}: too short ({len(nso)} bytes)"
    magic, version, reserved, flags = struct.unpack_from("<4sIII", nso, 0x00)
    assert magic == b"NSO0", f"{label}: bad magic {magic!r}"
    assert version == 0, f"{label}: unexpected version {version}"
    assert reserved == 0, f"{label}: non-zero reserved {reserved:#x}"
    assert flags == 0x38, f"{label}: unexpected flags {flags:#x} (expected 0x38)"

    t_off, t_vaddr, t_sz, name_off = struct.unpack_from("<4I", nso, 0x10)
    r_off, r_vaddr, r_sz, name_sz = struct.unpack_from("<4I", nso, 0x20)
    d_off, d_vaddr, d_sz, bss_sz = struct.unpack_from("<4I", nso, 0x30)
    module_id = nso[0x40:0x60]
    t_fsz, r_fsz, d_fsz = struct.unpack_from("<3I", nso, 0x60)

    # kaiHEN codefs_nso.cpp rejects name_size != 0 && name_offset < 0x100 as InvalidNso.
    assert name_off == 0, f"{label}: ModuleNameOffset (0x1C) must be 0, got {name_off:#x}"
    assert name_sz == 0, f"{label}: ModuleNameSize (0x2C) must be 0, got {name_sz:#x}"
    assert nso[0x6C:0xA0] == bytes(0x34), f"{label}: reserved/section-info bytes 0x6C..0xA0 not zero"

    assert t_vaddr == 0 and r_vaddr % 0x1000 == 0 and d_vaddr % 0x1000 == 0
    assert r_vaddr >= t_vaddr + t_sz, f"{label}: rodata overlaps text"
    assert d_vaddr >= r_vaddr + r_sz, f"{label}: data overlaps rodata"

    assert (t_fsz, r_fsz, d_fsz) == (t_sz, r_sz, d_sz), f"{label}: stored sizes != uncompressed sizes"
    assert t_off == 0x100, f"{label}: text file offset {t_off:#x} != 0x100"
    assert r_off == t_off + t_fsz, f"{label}: ro file offset mismatch"
    assert d_off == r_off + r_fsz, f"{label}: data file offset mismatch"
    assert len(nso) == d_off + d_fsz, f"{label}: trailing/missing bytes ({len(nso)} != {d_off + d_fsz})"

    segs = [
        ("text", nso[t_off:t_off + t_sz], nso[0xA0:0xC0]),
        ("ro",   nso[r_off:r_off + r_sz], nso[0xC0:0xE0]),
        ("data", nso[d_off:d_off + d_sz], nso[0xE0:0x100]),
    ]
    for seg_name, blob, digest in segs:
        assert hashlib.sha256(blob).digest() == digest, f"{label}: {seg_name} SHA-256 mismatch"

    text = nso[t_off:t_off + t_sz]
    svc27_count = sum(1 for i in range(0, len(text), 4) if text[i:i + 4] == SVC_OUTPUT_DEBUG_STRING)
    return {
        "flags": flags,
        "name_off": name_off,
        "name_sz": name_sz,
        "text": (t_off, t_vaddr, t_sz),
        "ro": (r_off, r_vaddr, r_sz),
        "data": (d_off, d_vaddr, d_sz),
        "bss": bss_sz,
        "module_id": module_id.hex().upper(),
        "svc27_count": svc27_count,
    }


def make_synthetic_elf(text=b"\xc0\x03\x5f\xd6", ro=b"MOD0\x00\x00\x00\x00", data=b"\x01\x02\x03\x04",
                       rv=0x1000, dv=0x2000, bss=0x200, build_id=None):
    if build_id is not None:
        note = struct.pack("<III", 4, len(build_id), 3) + b"GNU\x00" + build_id
        ro = ro + note
    ehdr_size = 0x40
    phentsize = 0x38
    phnum = 3
    off_text = ehdr_size + phentsize * phnum
    off_ro = off_text + len(text)
    off_data = off_ro + len(ro)
    ehdr = bytearray(ehdr_size)
    ehdr[:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<Q", ehdr, 0x20, ehdr_size)
    struct.pack_into("<HH", ehdr, 0x36, phentsize, phnum)
    phdrs = (
        struct.pack("<IIQQQQQQ", 1, 5, off_text, 0, 0, len(text), len(text), 0x1000) +
        struct.pack("<IIQQQQQQ", 1, 4, off_ro, rv, rv, len(ro), len(ro), 0x1000) +
        struct.pack("<IIQQQQQQ", 1, 6, off_data, dv, dv, len(data), len(data) + bss, 0x1000)
    )
    return bytes(ehdr) + phdrs + text + ro + data


def test_synthetic():
    bid = bytes(range(1, 21))
    nso = mknso.pack(make_synthetic_elf(build_id=bid))
    info = parse_and_check_nso(nso, "synthetic-with-bid")
    assert info["bss"] == 0x200
    assert info["module_id"] == (bid + bytes(12)).hex().upper()

    nso_no_bid = mknso.pack(make_synthetic_elf(build_id=None))
    info2 = parse_and_check_nso(nso_no_bid, "synthetic-no-bid")
    assert info2["module_id"] == "00" * 32

    # Overlapping rodata must be rejected.
    try:
        mknso.pack(make_synthetic_elf(text=bytes(0x1004), rv=0x1000, dv=0x3000))
        raise AssertionError("overlapping rodata was not rejected")
    except AssertionError as e:
        assert "overlaps" in str(e)
    print("synthetic ELF -> NSO0: ok")


def test_compiled_core():
    if not shutil.which("clang") or not shutil.which("ld.lld"):
        print("compiled Core NSO0: skipped (no clang/ld.lld)")
        return
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for label, defines, expect_svc27 in (
            ("default", (), True),
            ("KAE_NO_DEBUG_OUT", ("KAE_NO_DEBUG_OUT",), False),
            ("KAE_LOAD_ONLY", ("KAE_LOAD_ONLY",), False),
        ):
            elf = kaemod.build_core(tmp / label, defines=defines)
            nso = mknso.pack(elf.read_bytes())
            info = parse_and_check_nso(nso, f"core-{label}")
            if expect_svc27:
                assert info["svc27_count"] >= 1, f"{label}: expected svc #0x27 in default build"
            else:
                assert info["svc27_count"] == 0, f"{label}: found {info['svc27_count']} svc #0x27 instructions"
            print(f"compiled Core ({label}): ok (name_off=0, name_sz=0, bss={info['bss']:#x}, svc27={info['svc27_count']})")


def test_shipped_zips():
    expected_kaihen = {
        "releases/hardware-test/kaegae-core-kaihen-load-only.zip",
        "releases/hardware-test/kaegae-core-kaihen-no-debug-log.zip",
    }
    for rel in sorted(expected_kaihen):
        zp = REPO / rel
        assert zp.exists(), f"missing {rel}"
        with zipfile.ZipFile(zp) as z:
            names = sorted(z.namelist())
            assert names == ["README.txt", "kaihen/contents/0400486024dec000/exefs/subsdk1"], (rel, names)
            info = parse_and_check_nso(z.read("kaihen/contents/0400486024dec000/exefs/subsdk1"), rel)
            assert info["svc27_count"] == 0, f"{rel}: found svc #0x27"
            print(f"{rel}: ok (name_off=0, name_sz=0, bss={info['bss']:#x}, svc27=0)")

    core_zip = REPO / "releases/kaegae-core.zip"
    assert core_zip.exists()
    with zipfile.ZipFile(core_zip) as z:
        released = z.read("0400486024DEC000/KaeGae Core/exefs/subsdk1")
    for rel, load_only in (("releases/hardware-test/kaegae-core-0.9.4-kaihen.zip", False),
                           ("releases/hardware-test/kaegae-core-0.9.4-kaihen-load-only.zip", True)):
        with zipfile.ZipFile(REPO / rel) as z:
            names = sorted(z.namelist())
            assert names == ["README.txt", "kaihen/contents/0400486024dec000/exefs/subsdk1"], (rel, names)
            nso = z.read(names[1])
        info = parse_and_check_nso(nso, rel)
        assert (info["svc27_count"] == 0) == load_only, f"{rel}: {info['svc27_count']} svc #0x27"
        if not load_only and kaemod.core_version() == "0.9.4":
            assert nso == released, f"{rel}: not the module in releases/kaegae-core.zip"
        print(f"{rel}: ok")
    with zipfile.ZipFile(core_zip) as z:
        info = parse_and_check_nso(z.read("0400486024DEC000/KaeGae Core/exefs/subsdk1"), "releases/kaegae-core.zip")
        assert info["svc27_count"] >= 1
        print(f"releases/kaegae-core.zip: ok (name_off=0, name_sz=0, bss={info['bss']:#x}, svc27={info['svc27_count']})")


if __name__ == "__main__":
    test_synthetic()
    test_compiled_core()
    test_shipped_zips()
    print("all mknso checks passed")
