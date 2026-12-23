#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Tests of Web Shooters' webs, sounds and actor tool on the PC, without game files. Needs clang and zstandard.

    python3 tests/web-shooters-look/run.py                    the checks
    python3 tests/web-shooters-look/run.py --frames <folder>  also pictures of the drawn web (keep them out of the repo)
"""
import argparse, os, pathlib, struct, subprocess, sys, tempfile, zlib
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
SRC = REPO / 'mods/web-shooters/src'


def build(out, *sources, define=()):
    flags = ['-std=c11', '-O2', '-Wall', '-Wextra', '-DKAE_BUILDING_CORE', *define, '-D_CRT_SECURE_NO_WARNINGS', f'-I{REPO / "api/include"}']
    libs = [] if os.name == 'nt' else ['-lm']
    subprocess.run(['clang', *flags, *map(str, sources), '-o', str(out), *libs], check=True)
    return out


def png(raw, path, w=1280, h=720):
    rows = b''.join(b'\0' + raw[y * w * 3:(y + 1) * w * 3] for y in range(h))
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows, 6)) + chunk(b'IEND', b''))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--frames', type=pathlib.Path)
    args = ap.parse_args()
    if args.frames and REPO in args.frames.resolve().parents:
        sys.exit('pictures stay out of the repo: pick another folder')
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        with ThreadPoolExecutor() as pool:
            elbow = pool.submit(build, tmp / 'elbow.exe', HERE / 'host.c', SRC / 'strand.c', define=['-DWITH_ELBOW'])
            webs, sounds = pool.map(lambda a: build(*a), [(tmp / 'webs.exe', HERE / 'host.c', SRC / 'strand.c'),
                                                          (tmp / 'sounds.exe', HERE / 'sound_test.c', SRC / 'sound.c')])
        bad = subprocess.run([str(webs), 'test']).returncode
        bad |= subprocess.run([str(elbow.result()), 'test']).returncode
        bad |= subprocess.run([str(sounds)]).returncode
        bad |= subprocess.run([str(sounds), 'no-stream']).returncode
        bad |= subprocess.run([sys.executable, str(HERE / 'test_actor.py')]).returncode
        if args.frames:
            args.frames.mkdir(parents=True, exist_ok=True)
            subprocess.run([str(webs), 'frames', str(tmp)], check=True)
            for raw in sorted(tmp.glob('*.rgb')):
                png(raw.read_bytes(), args.frames / (raw.stem + '.png'))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
