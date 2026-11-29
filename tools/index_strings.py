#!/usr/bin/env python3
"""Dump ASCII, UTF-8, and UTF-16LE strings from flat main.bin with file and virtual offsets.

Usage:
    python tools/index_strings.py [dump/main.bin] [index/strings_main.txt] [--min-len 4] [--all-sections]

Conventions (build E0F3CCFAF50065AE4EA01EB5AEB13B1A45DA3348, v131072 / 1.1.1):
    Module base   = 0x80020000
    Virtual addr  = 0x80020000 + file_offset
    IPS32 offset  = file_offset + 0x100
    .text         = 0x0000000..0x3C461D0
    .rodata       = 0x3C47000..0x484C080
    .data         = 0x484D000..0x4D46B80
    .bss          = 0x4D46B80..0x4EA0000
"""
from __future__ import annotations

import argparse
import os
import re
import sys

BASE_ADDR = 0x80020000

SECTIONS = [
    (".text", 0x0000000, 0x3C461D0),
    (".rodata", 0x3C47000, 0x484C080),
    (".data", 0x484D000, 0x4D46B80),
]

# Fast regex for null-terminated ASCII printable sequences (0x20..0x7E plus \t, \n, \r)
_ASCII_RE = re.compile(rb"[\x09\x0a\x0d\x20-\x7e]{4,}\x00")

# Fast regex for UTF-16LE ASCII-range printable sequences (even-aligned checked in loop)
_UTF16_ASCII_RE = re.compile(rb"(?:[\x09\x0a\x0d\x20-\x7e]\x00){4,}\x00\x00")


def _escape_str(s: str) -> str:
    return (
        s.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def _is_plausible_utf8(raw: bytes, min_len: int) -> tuple[bool, str, str]:
    """Validate whether a null-terminated byte slice is clean ASCII or UTF-8 text."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return False, "", ""

    if len(text) < min_len:
        return False, "", ""

    # Check if purely ASCII
    if raw.isascii():
        for ch in text:
            if not (ch in "\t\n\r" or ("\x20" <= ch <= "\x7e")):
                return False, "", ""
        return True, "ascii", text

    # For multi-byte UTF-8 (e.g. Japanese debug labels like "ライフ"), require that every
    # character is printable (or whitespace) and from legitimate Unicode blocks (CJK, Latin, etc.)
    printable_count = 0
    valid_non_ascii = 0
    for ch in text:
        cp = ord(ch)
        if ch in "\t\n\r" or (0x20 <= cp <= 0x7E):
            printable_count += 1
        elif (
            (0x3000 <= cp <= 0x30FF)  # CJK punctuation, Hiragana, Katakana
            or (0x4E00 <= cp <= 0x9FFF)  # CJK Unified Ideographs
            or (0xFF01 <= cp <= 0xFF60)  # Fullwidth ASCII variants
            or (0x00A0 <= cp <= 0x024F)  # Latin-1 / Extended
            or (0x2000 <= cp <= 0x26FF)  # General punctuation / symbols
        ):
            printable_count += 1
            valid_non_ascii += 1
        else:
            return False, "", ""

    if valid_non_ascii == 0 or printable_count < min_len:
        return False, "", ""

    return True, "utf8", text


def scan_section_strings(
    buf: memoryview, sec_name: str, sec_start: int, sec_end: int, min_len: int
) -> list[tuple[int, str, str, str]]:
    """Return list of (file_offset, section, encoding, text) in [sec_start, sec_end)."""
    results: list[tuple[int, str, str, str]] = []
    sec_bytes = bytes(buf[sec_start:sec_end])
    covered_offsets: set[int] = set()

    # 1. Scan UTF-16LE strings first (so we don't misclassify parts of them)
    for m in _UTF16_ASCII_RE.finditer(sec_bytes):
        rel_off = m.start()
        if rel_off & 1:
            continue
        raw = m.group(0)[:-2]  # strip trailing \x00\x00
        try:
            text = raw.decode("utf-16le")
        except UnicodeDecodeError:
            continue
        if len(text) >= min_len:
            abs_off = sec_start + rel_off
            results.append((abs_off, sec_name, "utf16le", text))
            for k in range(rel_off, m.end()):
                covered_offsets.add(k)

    # 2. Scan null-terminated byte chunks for ASCII and UTF-8 strings
    # Find all null-terminated runs of non-zero bytes of length >= min_len
    n = len(sec_bytes)
    i = 0
    while i < n:
        # Skip zeros
        while i < n and sec_bytes[i] == 0:
            i += 1
        if i >= n:
            break
        j = sec_bytes.find(b"\x00", i)
        if j == -1:
            break
        if (j - i) >= min_len and i not in covered_offsets:
            chunk = sec_bytes[i:j]
            ok, enc, text = _is_plausible_utf8(chunk, min_len)
            if ok:
                results.append((sec_start + i, sec_name, enc, text))
            else:
                # Check if the tail of a binary run before the null terminator is a clean ASCII string
                for sub_m in _ASCII_RE.finditer(sec_bytes, i, j + 1):
                    if sub_m.end() == j + 1 and sub_m.start() not in covered_offsets:
                        sub_raw = sub_m.group(0)[:-1]
                        if len(sub_raw) >= min_len:
                            sub_text = sub_raw.decode("ascii", errors="ignore")
                            if len(sub_text) >= min_len:
                                results.append((sec_start + sub_m.start(), sec_name, "ascii", sub_text))
        i = j + 1

    results.sort(key=lambda r: r[0])
    return results


def main() -> None:
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    default_bin = os.path.join(repo_root, "dump", "main.bin")
    default_out = os.path.join(repo_root, "index", "strings_main.txt")

    parser = argparse.ArgumentParser(description="Index strings in flat main.bin.")
    parser.add_argument("main_bin", nargs="?", default=default_bin, help="Path to flat main.bin")
    parser.add_argument("out_txt", nargs="?", default=default_out, help="Output index file path")
    parser.add_argument("--min-len", type=int, default=4, help="Minimum string length (default: 4)")
    parser.add_argument(
        "--all-sections",
        action="store_true",
        help="Also scan .text for embedded strings (default scans .rodata and .data)",
    )
    args = parser.parse_args()

    if not os.path.isfile(args.main_bin):
        sys.exit(f"error: flat binary not found at {args.main_bin}")

    with open(args.main_bin, "rb") as fh:
        data = fh.read()

    mv = memoryview(data)
    sections_to_scan = SECTIONS if args.all_sections else [s for s in SECTIONS if s[0] != ".text"]

    all_rows: list[tuple[int, str, str, str]] = []
    counts_by_enc = {"ascii": 0, "utf8": 0, "utf16le": 0}
    counts_by_sec = {}

    for sec_name, start, end in sections_to_scan:
        actual_end = min(end, len(data))
        if start >= actual_end:
            continue
        rows = scan_section_strings(mv, sec_name, start, actual_end, args.min_len)
        counts_by_sec[sec_name] = len(rows)
        for _, _, enc, _ in rows:
            counts_by_enc[enc] = counts_by_enc.get(enc, 0) + 1
        all_rows.extend(rows)

    all_rows.sort(key=lambda r: r[0])

    os.makedirs(os.path.dirname(os.path.abspath(args.out_txt)), exist_ok=True)
    with open(args.out_txt, "w", encoding="utf-8", newline="\n") as out:
        out.write("# OoT 2026 (Switch 2) - Flat `main.bin` String Index\n")
        out.write("# Build ID     : E0F3CCFAF50065AE4EA01EB5AEB13B1A45DA3348 (v131072 / 1.1.1)\n")
        out.write(f"# Module Base  : {BASE_ADDR:#010x} (vaddr = {BASE_ADDR:#010x} + file_offset)\n")
        out.write(f"# Total Strings: {len(all_rows)} ")
        out.write(
            f"(ascii={counts_by_enc['ascii']}, utf8={counts_by_enc['utf8']}, utf16le={counts_by_enc['utf16le']})\n"
        )
        out.write("#\n")
        out.write("# VADDR       FILE_OFF    SECTION   ENC      LEN    STRING\n")
        out.write("# " + "-" * 90 + "\n")
        for file_off, sec_name, enc, text in all_rows:
            vaddr = BASE_ADDR + file_off
            escaped = _escape_str(text)
            out.write(f"{vaddr:#010x}  {file_off:#010x}  {sec_name:<8}  {enc:<7}  {len(text):<5d}  {escaped}\n")

    print(
        f"Indexed {len(all_rows)} strings "
        f"(ascii={counts_by_enc['ascii']}, utf8={counts_by_enc['utf8']}, utf16le={counts_by_enc['utf16le']}) "
        f"-> {args.out_txt}"
    )


if __name__ == "__main__":
    main()
