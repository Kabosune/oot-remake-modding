#!/usr/bin/env python3
"""Catalog all RomFS files, sizes, and magic headers into index/romfs_tree.txt.

Usage:
    python tools/index_romfs.py [romfs_dir_or_container] [index/romfs_tree.txt]

Supports:
  1. Contiguous RomFS container (`romfs.bin` + `index.json` in `dump/romfs_container`) for fast mmap header scans.
  2. Loose extracted RomFS directory (`dump/romfs`) with multi-threaded header scanning.
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import json
import mmap
import os
import sys
import time

ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"
ZSTD_DICTS = {
    0: "none",
    1: "zs",
    2: "bkprb",
    3: "bcett.byml",
    4: "pack",
}


def classify_magic(head: bytes, path: str) -> tuple[str, str]:
    """Return (magic_hex_4b, magic_tag) from the first 12 bytes of a RomFS file."""
    if not head:
        return "empty", "EMPTY"

    magic4 = head[:4].hex()

    if head[:4] == ZSTD_MAGIC and len(head) >= 6:
        fhd = head[4]
        ssf = (fhd >> 5) & 1
        did_flag = fhd & 3
        pos = 5 if ssf else 6
        sz = (0, 1, 2, 4)[did_flag]
        did = int.from_bytes(head[pos : pos + sz], "little") if (sz and len(head) >= pos + sz) else 0
        dict_name = ZSTD_DICTS.get(did, f"id={did}")
        return magic4, f"ZSTD(dict={did}:{dict_name})"

    if head[:4] == b"AIB ":
        return magic4, "AINB(AIB )"
    if head[:2] in (b"YB", b"BY"):
        return magic4, f"BYML({head[:2].decode('ascii')})"
    if head[:4] == b"SARC":
        return magic4, "SARC"
    if head[:4] == b"FRES":
        return magic4, "BFRES"
    if head[:4] == b"BNTX":
        return magic4, "BNTX"
    if head[:4] == b"BWAV":
        return magic4, "BWAV"
    if head[:4] == b"BARS":
        return magic4, "BARS"
    if head[:4] == b"ASB ":
        return magic4, "ASB(0x41B)"
    if head[:6] == b"BFEVFL":
        return magic4, "BFEVFL"
    if head[:6] == b"RESTBL":
        return magic4, "RESTBL"
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return magic4, "WEBM(EBML)"
    if head[:4] == b"MsgS":
        return magic4, "MSBT(MsgStdBn)"

    # Printable 4-char ASCII magic
    if len(head) >= 4 and all(0x20 <= b <= 0x7E for b in head[:4]):
        tag = head[:4].decode("ascii").strip()
        return magic4, f"ASCII({tag})"

    # Fallback by extension for headerless binary chunks (e.g. TerrainArc .hght/.mate/.extm)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".hght", ".mate", ".extm"):
        return magic4, f"RAW({ext[1:].upper()})"

    return magic4, "BINARY"


def infer_inner_type(path: str) -> str:
    """Infer inner asset format from RomFS path extensions."""
    name = os.path.basename(path)
    if name.endswith(".zs"):
        name = name[:-3]
    parts = name.split(".")
    if len(parts) >= 2:
        return ".".join(parts[-2:]) if len(parts[-2]) <= 12 else parts[-1]
    return parts[-1] if parts else "unknown"


def scan_container(container_dir: str) -> list[tuple[str, int, str, str, str]]:
    """Scan all RomFS entries using index.json + mmap over romfs.bin."""
    idx_path = os.path.join(container_dir, "index.json")
    bin_path = os.path.join(container_dir, "romfs.bin")
    with open(idx_path, "rb") as fh:
        entries = json.load(fh)["files"]

    rows: list[tuple[str, int, str, str, str]] = []
    with open(bin_path, "rb") as fh:
        with mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            for item in entries:
                rel_path = item["path"]
                off = item["offset"]
                sz = item["size"]
                head = mm[off : off + min(12, sz)] if sz > 0 else b""
                m_hex, m_tag = classify_magic(head, rel_path)
                inner = infer_inner_type(rel_path)
                rows.append((rel_path, sz, m_hex, m_tag, inner))
    rows.sort(key=lambda r: r[0])
    return rows


def _read_loose_file(args: tuple[str, str]) -> tuple[str, int, str, str, str]:
    full_path, rel_path = args
    try:
        sz = os.path.getsize(full_path)
        if sz > 0:
            with open(full_path, "rb") as fh:
                head = fh.read(12)
        else:
            head = b""
    except OSError:
        sz = 0
        head = b""
    m_hex, m_tag = classify_magic(head, rel_path)
    inner = infer_inner_type(rel_path)
    return (rel_path, sz, m_hex, m_tag, inner)


def scan_loose_dir(romfs_dir: str) -> list[tuple[str, int, str, str, str]]:
    """Scan a loose RomFS directory tree using a thread pool."""
    tasks: list[tuple[str, str]] = []
    for dp, _, fns in os.walk(romfs_dir):
        for fn in fns:
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, romfs_dir).replace("\\", "/")
            tasks.append((full, rel))

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        rows = list(pool.map(_read_loose_file, tasks, chunksize=256))
    rows.sort(key=lambda r: r[0])
    return rows


def main() -> None:
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    default_container = os.path.join(repo_root, "dump", "romfs_container")
    default_romfs = os.path.join(repo_root, "dump", "romfs")
    default_out = os.path.join(repo_root, "index", "romfs_tree.txt")

    parser = argparse.ArgumentParser(description="Catalog all RomFS files, sizes, and magic headers.")
    parser.add_argument(
        "source",
        nargs="?",
        default=None,
        help="Path to dump/romfs directory or dump/romfs_container (auto-detected if omitted)",
    )
    parser.add_argument("out_txt", nargs="?", default=default_out, help="Output index file path")
    args = parser.parse_args()

    t0 = time.time()
    src = args.source
    if src is None:
        if os.path.isfile(os.path.join(default_container, "index.json")) and os.path.isfile(
            os.path.join(default_container, "romfs.bin")
        ):
            src = default_container
        elif os.path.isdir(default_romfs):
            src = default_romfs
        else:
            sys.exit(f"error: neither {default_container} nor {default_romfs} found")

    if os.path.isfile(os.path.join(src, "index.json")) and os.path.isfile(os.path.join(src, "romfs.bin")):
        rows = scan_container(src)
    elif os.path.isdir(src):
        rows = scan_loose_dir(src)
    else:
        sys.exit(f"error: invalid RomFS source {src}")

    total_files = len(rows)
    total_bytes = sum(r[1] for r in rows)

    top_dirs: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0])
    magic_counts: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0])

    for rel_path, sz, _, m_tag, _ in rows:
        top = rel_path.split("/", 1)[0] if "/" in rel_path else "<root>"
        top_dirs[top][0] += 1
        top_dirs[top][1] += sz
        magic_counts[m_tag][0] += 1
        magic_counts[m_tag][1] += sz

    os.makedirs(os.path.dirname(os.path.abspath(args.out_txt)), exist_ok=True)
    with open(args.out_txt, "w", encoding="utf-8", newline="\n") as out:
        out.write("# OoT 2026 (Switch 2) - RomFS Asset Tree & Magic Header Catalog\n")
        out.write("# Title ID   : 0400486024DEC000 (Update v131072 / 1.1.1)\n")
        out.write(f"# Total Files: {total_files:,}\n")
        out.write(f"# Total Size : {total_bytes:,} bytes ({total_bytes / (1024**3):.2f} GiB)\n")
        out.write("#\n")
        out.write("# === Summary by Top-Level Directory ===\n")
        out.write(f"# {'DIRECTORY':<24} {'FILES':>10} {'BYTES':>16} {'MB':>10}\n")
        for d_name, (cnt, b_sz) in sorted(top_dirs.items(), key=lambda x: -x[1][1]):
            out.write(f"# {d_name:<24} {cnt:>10,d} {b_sz:>16,d} {b_sz / (1024**2):>10.2f}\n")
        out.write("#\n")
        out.write("# === Summary by Magic Header ===\n")
        out.write(f"# {'MAGIC_TAG':<24} {'FILES':>10} {'BYTES':>16} {'MB':>10}\n")
        for m_name, (cnt, b_sz) in sorted(magic_counts.items(), key=lambda x: -x[1][0]):
            out.write(f"# {m_name:<24} {cnt:>10,d} {b_sz:>16,d} {b_sz / (1024**2):>10.2f}\n")
        out.write("#\n")
        out.write("# SIZE_BYTES  MAGIC_4B  MAGIC_TAG                 INNER_TYPE            PATH\n")
        out.write("# " + "-" * 100 + "\n")
        for rel_path, sz, m_hex, m_tag, inner in rows:
            out.write(f"{sz:>12d}  {m_hex:<8}  {m_tag:<24}  {inner:<20}  {rel_path}\n")

    elapsed = time.time() - t0
    print(f"Indexed {total_files:,} RomFS files ({total_bytes / (1024**3):.2f} GiB) in {elapsed:.2f}s -> {args.out_txt}")


if __name__ == "__main__":
    main()
