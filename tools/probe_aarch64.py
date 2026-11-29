#!/usr/bin/env python3
"""AArch64 binary analysis & probing CLI for OoT 2026 (Switch 2) flat `main.bin`.

Capabilities:
  - `disasm <addr> [count]`  : Disassemble AArch64 instructions, auto-resolving ADRP+ADD/LDR
                               cross-references to .rodata/.data/.bss, strings, pointers, and symbols.
  - `func <addr> [max_insns]`: Locate function entry (PACIBSP / prologue) and disassemble until return.
  - `xrefs <addr>`           : Find all code (ADRP+ADD, ADRP+LDR/STR, BL, B) and data/vtable pointers
                               referencing a target virtual address or file offset.
  - `struct <addr> [bytes]`  : Dump raw structs / data tables with u32, f32, u64/pointer, and string decoding.
  - `vtable <addr> [slots]`  : Dump a C++ vtable slot-by-slot, resolving function symbols and string getters.

Conventions (build E0F3CCFAF50065AE4EA01EB5AEB13B1A45DA3348, v131072 / 1.1.1):
  Module base   = 0x80020000
  Virtual addr  = 0x80020000 + file_offset
  IPS32 offset  = file_offset + 0x100
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import struct
import sys

try:
    import capstone
except ImportError:
    capstone = None

BASE_ADDR = 0x80020000
TEXT_START = 0x0000000
TEXT_END = 0x3C461D0
RODATA_START = 0x3C47000
RODATA_END = 0x484C080
DATA_START = 0x484D000
DATA_END = 0x4D46B80
BSS_START = 0x4D46B80
BSS_END = 0x4EA0000


def parse_addr(val: str) -> tuple[int, int]:
    """Parse an address or file offset string into (vaddr, file_offset)."""
    s = val.strip()
    if s.startswith(("f_", "F_")):
        s = "0x" + s[2:]
    elif s.lower().startswith("main+"):
        s = s[5:]
    raw = int(s, 16) if s.startswith(("0x", "0X")) or any(c in s for c in "abcdefABCDEF") else int(s, 0)
    if raw >= BASE_ADDR:
        return raw, raw - BASE_ADDR
    return BASE_ADDR + raw, raw


def section_of(file_off: int) -> str:
    if TEXT_START <= file_off < TEXT_END:
        return ".text"
    if TEXT_END <= file_off < RODATA_START:
        return ".text.cave"
    if RODATA_START <= file_off < RODATA_END:
        return ".rodata"
    if DATA_START <= file_off < DATA_END:
        return ".data"
    if BSS_START <= file_off < BSS_END:
        return ".bss"
    return "unknown"


def load_symbols(repo_root: str) -> dict[int, str]:
    """Load known symbol names keyed by virtual address from symbols/e0f3ccfa.ld and commands CSV."""
    syms: dict[int, str] = {}
    ld_path = os.path.join(repo_root, "symbols", "e0f3ccfa.ld")
    if os.path.isfile(ld_path):
        with open(ld_path, "r", encoding="utf-8") as fh:
            for line in fh:
                m = re.match(r"^\s*([A-Za-z0-9_]+)\s*=\s*(0x[0-9a-fA-F]+)\s*;", line)
                if m:
                    syms[int(m.group(2), 16)] = m.group(1)

    csv_path = os.path.join(repo_root, "symbols", "e0f3ccfa-commands.csv")
    if os.path.isfile(csv_path):
        with open(csv_path, "r", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                cmd_name = row.get("name", "")
                for col, suffix in (
                    ("vtable_slot0", "::vtable"),
                    ("binder_slot9", "::bind"),
                    ("main_slot20", "::execute"),
                    ("slot10", "::slot10"),
                    ("slot11", "::slot11"),
                    ("slot12", "::slot12"),
                ):
                    v = row.get(col, "")
                    if v and v.startswith("0x"):
                        addr = int(v, 16)
                        syms.setdefault(addr, f"{cmd_name}{suffix}")
    return syms


def read_cstr(img: bytes, file_off: int, max_len: int = 80) -> str | None:
    """Attempt to read a printable ASCII/UTF-8 string at file_off."""
    if not (RODATA_START <= file_off < DATA_END):
        return None
    end = img.find(b"\x00", file_off, min(len(img), file_off + max_len + 1))
    if end == -1 or end == file_off:
        return None
    raw = img[file_off:end]
    try:
        txt = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if not txt or not all(ch in "\t\n\r" or ("\x20" <= ch <= "\x7e") or ord(ch) >= 0x3000 for ch in txt):
        return None
    escaped = txt.replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")
    if len(escaped) > max_len:
        escaped = escaped[:max_len] + "..."
    return escaped


def eval_string_getter(img: bytes, func_off: int) -> str | None:
    """If func_off is a 3-instruction `adrp x0, page; add x0, x0, #lo; ret` getter, return the string."""
    if not (0 <= func_off <= TEXT_END - 12):
        return None
    a, b, c = struct.unpack_from("<3I", img, func_off)
    if (a & 0x9F00001F) == 0x90000000 and (b & 0xFFC003FF) == 0x91000000 and c == 0xD65F03C0:
        imm = (((a >> 5) & 0x7FFFF) << 2) | ((a >> 29) & 3)
        if imm & (1 << 20):
            imm -= 1 << 21
        page = ((BASE_ADDR + func_off) & ~0xFFF) + (imm << 12)
        target_vaddr = page + ((b >> 10) & 0xFFF)
        return read_cstr(img, target_vaddr - BASE_ADDR, max_len=120)
    return None


def decode_adrp(word: int, pc_vaddr: int) -> tuple[int, int] | None:
    """If `word` is ADRP Xd, page, return (rd, page_vaddr)."""
    if (word & 0x9F000000) != 0x90000000:
        return None
    rd = word & 0x1F
    imm = (((word >> 5) & 0x7FFFF) << 2) | ((word >> 29) & 3)
    if imm & (1 << 20):
        imm -= 1 << 21
    page = (pc_vaddr & ~0xFFF) + (imm << 12)
    return rd, page


def decode_add_imm(word: int) -> tuple[int, int, int] | None:
    """If `word` is ADD Xd, Xn, #imm12 (64-bit), return (rd, rn, imm)."""
    if (word & 0xFF800000) != 0x91000000:
        return None
    rd = word & 0x1F
    rn = (word >> 5) & 0x1F
    imm12 = (word >> 10) & 0xFFF
    sh = (word >> 22) & 1
    return rd, rn, (imm12 << 12) if sh else imm12


def decode_ldr_str_uimm(word: int) -> tuple[int, int, int, str] | None:
    """If `word` is unsigned-offset LDR/STR, return (rt, rn, byte_offset, kind)."""
    # Match standard unsigned immediate load/store encodings: (word & 0x3B000000) == 0x39000000
    if (word & 0x3B000000) != 0x39000000:
        return None
    size_bits = (word >> 30) & 3
    v_bit = (word >> 26) & 1
    opc = (word >> 22) & 3
    imm12 = (word >> 10) & 0xFFF
    rn = (word >> 5) & 0x1F
    rt = word & 0x1F
    scale = size_bits
    if v_bit and size_bits == 0 and (opc & 2):
        scale = 4  # 128-bit SIMD
    kind = "STR" if (opc == 0) else "LDR"
    return rt, rn, imm12 << scale, kind


def format_target_annotation(img: bytes, target_vaddr: int, syms: dict[int, str]) -> str:
    """Format rich annotation for a resolved virtual address."""
    off = target_vaddr - BASE_ADDR
    sec = section_of(off)
    parts = [f"{target_vaddr:#010x} (off {off:#x}, {sec})"]
    if target_vaddr in syms:
        parts.append(f"[{syms[target_vaddr]}]")
    if 0 <= off < len(img):
        s = read_cstr(img, off)
        if s is not None:
            parts.append(f'"{s}"')
        elif (RODATA_START <= off <= DATA_END - 8) and (off % 8 == 0):
            val = struct.unpack_from("<Q", img, off)[0]
            if 0 < val < BSS_END:
                ptr_vaddr = val + BASE_ADDR if val < BASE_ADDR else val
                ptr_sym = syms.get(ptr_vaddr, "")
                parts.append(f"*{ptr_vaddr:#010x}" + (f" ({ptr_sym})" if ptr_sym else ""))
    return " ".join(parts)


def cmd_disasm(img: bytes, syms: dict[int, str], addr_str: str, count: int, stop_on_ret: bool = False) -> None:
    if capstone is None:
        sys.exit("error: capstone is required for disassembly (`pip install capstone`)")

    vaddr, file_off = parse_addr(addr_str)
    if not (0 <= file_off < len(img)):
        sys.exit(f"error: offset {file_off:#x} (vaddr {vaddr:#x}) out of range")

    byte_len = min(count * 4, len(img) - file_off)
    code = img[file_off : file_off + byte_len]

    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    if vaddr in syms:
        print(f"; Symbol: {syms[vaddr]}")
    print(f"; Disassembly at vaddr {vaddr:#010x} (file offset {file_off:#09x}, IPS offset {file_off + 0x100:#09x})")
    print("-" * 96)

    adrp_pages: dict[int, int] = {}

    for insn in md.disasm(code, vaddr):
        off = insn.address - BASE_ADDR
        word = struct.unpack_from("<I", img, off)[0]
        raw_hex = f"{word:08x}"
        note = ""

        # Track ADRP
        adrp_info = decode_adrp(word, insn.address)
        if adrp_info is not None:
            rd, page = adrp_info
            adrp_pages[rd] = page
        else:
            # Check ADD Xd, Xn, #imm12
            add_info = decode_add_imm(word)
            if add_info is not None:
                rd, rn, imm = add_info
                if rn in adrp_pages:
                    target = adrp_pages[rn] + imm
                    note = "-> " + format_target_annotation(img, target, syms)
                if rd in adrp_pages and rd != rn:
                    del adrp_pages[rd]
            else:
                # Check LDR/STR [Xn, #imm]
                ls_info = decode_ldr_str_uimm(word)
                if ls_info is not None:
                    rt, rn, b_off, kind = ls_info
                    if rn in adrp_pages:
                        target = adrp_pages[rn] + b_off
                        note = f"-> [{kind}] " + format_target_annotation(img, target, syms)
                    if kind == "LDR" and rt in adrp_pages:
                        del adrp_pages[rt]

        # Annotate direct B / BL targets
        if insn.mnemonic in ("bl", "b") and insn.op_str.startswith("#0x"):
            try:
                b_target = int(insn.op_str[1:], 16)
                if b_target in syms:
                    note = f"-> {syms[b_target]}"
                else:
                    getter_str = eval_string_getter(img, b_target - BASE_ADDR)
                    if getter_str:
                        note = f'-> getter "{getter_str}"'
            except ValueError:
                pass

        comment = f"  ; {note}" if note else ""
        print(f"{insn.address:#010x} (+{off:#09x}):  {raw_hex}  {insn.mnemonic:<8} {insn.op_str:<32}{comment}")

        if stop_on_ret and insn.mnemonic in ("ret", "retab", "retaa"):
            break


def cmd_func(img: bytes, syms: dict[int, str], addr_str: str, max_insns: int) -> None:
    vaddr, file_off = parse_addr(addr_str)
    # Scan backwards up to 1024 instructions to find PACIBSP (0xD503237F) or function boundary (after RET/UDF)
    start_off = file_off
    for back in range(0, min(file_off, 4096), 4):
        cur = file_off - back
        w = struct.unpack_from("<I", img, cur)[0]
        if w == 0xD503237F:  # pacibsp
            start_off = cur
            break
        if cur >= 4:
            prev = struct.unpack_from("<I", img, cur - 4)[0]
            if prev in (0xD65F03C0, 0xD65F0FFF, 0x00000000):  # ret, retab, udf #0
                start_off = cur
                break

    start_vaddr = BASE_ADDR + start_off
    print(f"; Function enclosing {vaddr:#010x} -> entry at {start_vaddr:#010x} (off {start_off:#x})")
    cmd_disasm(img, syms, hex(start_vaddr), max_insns, stop_on_ret=True)


def cmd_xrefs(img: bytes, syms: dict[int, str], addr_str: str) -> None:
    target_vaddr, target_off = parse_addr(addr_str)
    print(f"Scanning for cross-references to vaddr {target_vaddr:#010x} (file offset {target_off:#09x})...")
    print("-" * 96)

    target_page = target_vaddr & ~0xFFF
    target_lo = target_vaddr & 0xFFF

    # 1. Scan .text for ADRP+ADD/LDR/STR and direct B/BL
    num_words = TEXT_END // 4
    words = struct.unpack_from(f"<{num_words}I", img, 0)

    code_hits: list[tuple[int, str]] = []
    for i, w in enumerate(words):
        pc = BASE_ADDR + i * 4

        # Direct B / BL: 0x14000000 (B) or 0x94000000 (BL)
        if (w & 0x7C000000) == 0x14000000:
            imm26 = w & 0x03FFFFFF
            if imm26 & (1 << 25):
                imm26 -= 1 << 26
            dest = pc + (imm26 << 2)
            if dest == target_vaddr:
                mnemonic = "BL" if (w & 0x80000000) else "B"
                code_hits.append((pc, f"{mnemonic} {target_vaddr:#010x}"))

        # ADRP matching target_page
        if (w & 0x9F000000) == 0x90000000:
            imm = (((w >> 5) & 0x7FFFF) << 2) | ((w >> 29) & 3)
            if imm & (1 << 20):
                imm -= 1 << 21
            page = (pc & ~0xFFF) + (imm << 12)
            if page == target_page:
                rd = w & 0x1F
                # Look ahead up to 8 instructions for ADD or LDR/STR using rd
                for k in range(1, min(9, num_words - i)):
                    w2 = words[i + k]
                    pc2 = pc + k * 4
                    add_info = decode_add_imm(w2)
                    if add_info is not None:
                        rd2, rn2, imm2 = add_info
                        if rn2 == rd and imm2 == target_lo:
                            code_hits.append((pc, f"ADRP x{rd} + ADD x{rd2} at {pc2:#010x}"))
                            break
                    ls_info = decode_ldr_str_uimm(w2)
                    if ls_info is not None:
                        rt2, rn2, b_off, kind = ls_info
                        if rn2 == rd and b_off == target_lo:
                            code_hits.append((pc, f"ADRP x{rd} + {kind} r{rt2} at {pc2:#010x}"))
                            break
                    # Stop if rd is overwritten before use
                    if add_info and add_info[0] == rd:
                        break

    # 2. Scan .rodata and .data for 64-bit pointers (stored as file offset or vaddr)
    data_hits: list[tuple[int, str]] = []
    for off in range(RODATA_START, DATA_END, 8):
        val = struct.unpack_from("<Q", img, off)[0]
        if val in (target_off, target_vaddr) and target_off != 0:
            v = BASE_ADDR + off
            sec = section_of(off)
            data_hits.append((v, f"64-bit pointer in {sec} (raw={val:#x})"))

    print(f"Code XREFs ({len(code_hits)}):")
    for hit_vaddr, desc in code_hits:
        hit_off = hit_vaddr - BASE_ADDR
        print(f"  {hit_vaddr:#010x} (off {hit_off:#09x}):  {desc}")

    print(f"\nData/Vtable XREFs ({len(data_hits)}):")
    for hit_vaddr, desc in data_hits:
        hit_off = hit_vaddr - BASE_ADDR
        print(f"  {hit_vaddr:#010x} (off {hit_off:#09x}):  {desc}")


def cmd_struct(img: bytes, syms: dict[int, str], addr_str: str, byte_len: int) -> None:
    vaddr, file_off = parse_addr(addr_str)
    if not (0 <= file_off < len(img)):
        sys.exit(f"error: offset {file_off:#x} out of range")

    byte_len = min(byte_len, len(img) - file_off)
    print(f"; Struct / Data dump at {vaddr:#010x} (file offset {file_off:#09x}, {section_of(file_off)}, {byte_len} bytes)")
    print("-" * 96)

    for rel in range(0, byte_len, 8):
        cur_off = file_off + rel
        cur_vaddr = vaddr + rel
        chunk = img[cur_off : cur_off + min(8, byte_len - rel)]
        if len(chunk) < 8:
            print(f"+{rel:#05x} ({cur_vaddr:#010x}):  {chunk.hex()}")
            continue

        u64_val = struct.unpack("<Q", chunk)[0]
        u32_0, u32_1 = struct.unpack("<2I", chunk)
        f32_0, f32_1 = struct.unpack("<2f", chunk)

        ptr_note = ""
        if 0 < u64_val < BSS_END:
            pv = u64_val + BASE_ADDR
            psym = syms.get(pv, "")
            pstr = read_cstr(img, u64_val) or eval_string_getter(img, u64_val)
            ptr_note = f" -> ptr {pv:#010x} ({section_of(u64_val)})"
            if psym:
                ptr_note += f" [{psym}]"
            if pstr:
                ptr_note += f' "{pstr}"'
        elif BASE_ADDR <= u64_val < BASE_ADDR + BSS_END:
            poff = u64_val - BASE_ADDR
            psym = syms.get(u64_val, "")
            pstr = read_cstr(img, poff) or eval_string_getter(img, poff)
            ptr_note = f" -> ptr {u64_val:#010x} ({section_of(poff)})"
            if psym:
                ptr_note += f" [{psym}]"
            if pstr:
                ptr_note += f' "{pstr}"'

        f0_s = f"{f32_0:10.4f}" if abs(f32_0) < 1e7 and (f32_0 == 0.0 or abs(f32_0) > 1e-5) else f"{f32_0:10.3e}"
        f1_s = f"{f32_1:10.4f}" if abs(f32_1) < 1e7 and (f32_1 == 0.0 or abs(f32_1) > 1e-5) else f"{f32_1:10.3e}"

        print(
            f"+{rel:#05x} ({cur_vaddr:#010x}):  "
            f"u64={u64_val:#018x}  u32=[{u32_0:#010x}, {u32_1:#010x}]  "
            f"f32=[{f0_s}, {f1_s}]{ptr_note}"
        )


def cmd_vtable(img: bytes, syms: dict[int, str], addr_str: str, slots: int) -> None:
    vaddr, file_off = parse_addr(addr_str)
    if not (0 <= file_off <= len(img) - 8):
        sys.exit(f"error: offset {file_off:#x} out of range")

    print(f"; Vtable dump at {vaddr:#010x} (file offset {file_off:#09x})")
    print("-" * 96)

    for slot in range(slots):
        cur_off = file_off + slot * 8
        if cur_off + 8 > len(img):
            break
        cur_vaddr = vaddr + slot * 8
        raw_ptr = struct.unpack_from("<Q", img, cur_off)[0]
        if raw_ptr == 0:
            print(f"slot {slot:>3d} (+{slot * 8:#05x}, {cur_vaddr:#010x}):  NULL")
            continue

        fn_off = raw_ptr - BASE_ADDR if raw_ptr >= BASE_ADDR else raw_ptr
        fn_vaddr = BASE_ADDR + fn_off
        sym = syms.get(fn_vaddr, "")
        getter = eval_string_getter(img, fn_off)
        extra = ""
        if sym:
            extra += f" [{sym}]"
        if getter:
            extra += f' -> returns "{getter}"'
        print(f"slot {slot:>3d} (+{slot * 8:#05x}, {cur_vaddr:#010x}):  {fn_vaddr:#010x} (off {fn_off:#09x}){extra}")


def main() -> None:
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    default_bin = os.path.join(repo_root, "dump", "main.bin")

    parser = argparse.ArgumentParser(description="Probe AArch64 instructions, xrefs, and structs in flat main.bin.")
    parser.add_argument("--bin", default=default_bin, help="Path to flat main.bin (default: dump/main.bin)")

    sub = parser.add_subparsers(dest="cmd", required=True)

    p_dis = sub.add_parser("disasm", help="Disassemble instructions at virtual address or file offset")
    p_dis.add_argument("addr", help="Virtual address (0x804e48c0 / f_804e48c0) or file offset (0x4c48c0)")
    p_dis.add_argument("count", nargs="?", type=int, default=32, help="Number of instructions (default: 32)")
    p_dis.add_argument("--until-ret", action="store_true", help="Stop at first RET instruction")

    p_fn = sub.add_parser("func", help="Find enclosing function start and disassemble until RET")
    p_fn.add_argument("addr", help="Any address inside the function")
    p_fn.add_argument("max_insns", nargs="?", type=int, default=160, help="Max instructions (default: 160)")

    p_xr = sub.add_parser("xrefs", help="Find code and data cross-references to target address")
    p_xr.add_argument("addr", help="Target virtual address or file offset")

    p_st = sub.add_parser("struct", help="Dump struct / table memory as u64/u32/f32/pointers")
    p_st.add_argument("addr", help="Start virtual address or file offset")
    p_st.add_argument("bytes", nargs="?", type=int, default=128, help="Number of bytes to dump (default: 128)")

    p_vt = sub.add_parser("vtable", help="Dump C++ vtable slots and resolve string getters")
    p_vt.add_argument("addr", help="Vtable virtual address or file offset")
    p_vt.add_argument("slots", nargs="?", type=int, default=45, help="Number of slots (default: 45)")

    args = parser.parse_args()

    if not os.path.isfile(args.bin):
        sys.exit(f"error: flat binary not found at {args.bin}")

    with open(args.bin, "rb") as fh:
        img = fh.read()

    syms = load_symbols(repo_root)

    if args.cmd == "disasm":
        cmd_disasm(img, syms, args.addr, args.count, stop_on_ret=args.until_ret)
    elif args.cmd == "func":
        cmd_func(img, syms, args.addr, args.max_insns)
    elif args.cmd == "xrefs":
        cmd_xrefs(img, syms, args.addr)
    elif args.cmd == "struct":
        cmd_struct(img, syms, args.addr, args.bytes)
    elif args.cmd == "vtable":
        cmd_vtable(img, syms, args.addr, args.slots)


if __name__ == "__main__":
    main()
