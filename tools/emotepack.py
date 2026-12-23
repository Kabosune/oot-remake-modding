#!/usr/bin/env python3
"""Turn a folder of dances and songs you already have into one emote pack for the Emotes mod.

    python3 tools/emotepack.py <your folder> <pack folder>

Your folder has an emotes.txt, one emote a line in wheel order, and the files. `|` separates, `#` starts a comment:

    floss    | Floss       | fit=16:3
    takethel | Take the L  | volume=90

For each id it looks for the dance (<id>.vian or <id>.json) and the song (<id>.wav, or <id>-intro.wav and <id>-loop.wav), and
also where VI-Emotes keeps them (vi_emotes/poses/<id>.vian, vi_emotes/rdr/<id>/intro.wav and loop.wav). The details are in
docs/emote-clips.md. Standard library only.

This repo has no dances or songs. A pack made from someone else's is still theirs: keep it off the repo and don't share it.
"""
import argparse
import array
import importlib.util
import json
import math
import re
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from operator import mul
from pathlib import Path

import emoteclip

RATE = 48000
PEAK = 10 ** (-1 / 20)      # songs stay 1 dB below full scale
LOUDNESS = 0.14             # and are brought to about this average (RMS), -17 dB
MAX_SECONDS = 600
FIT_AUTO = 0.01             # how far a dance's speed may be changed without being asked, and when asked
FIT_ASKED = 0.05
FIT_DRIFT = 0.1             # without being asked, all of a loop's correction together: seconds, and also part of one dance loop
MOST_EMOTES = 64            # eight pages of the mod's wheel
CLIP_BYTES = 1 << 20        # the mod reads .kemote files up to this size
MARK = "# made by tools/emotepack.py"
RESERVED = {"con", "prn", "aux", "nul"} | {a + str(i) for a in ("com", "lpt") for i in range(1, 10)}   # not file names on Windows
TAPS = 16                   # resampling: input samples on each side

# ---------------------------------------------------------------- sound


def read_wav(data):
    """(sample rate, [left, right]) as floats, -1 to 1. Mono becomes two equal channels."""
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a .wav file (other formats have to be converted to .wav first)")
    at, fmt, raw = 12, None, None
    while at + 8 <= len(data):
        kind, size = data[at:at + 4], struct.unpack_from("<I", data, at + 4)[0]
        body = data[at + 8:at + 8 + size]
        if kind == b"fmt ":
            if len(body) < 16:
                raise ValueError("the .wav header is cut off")
            fmt = list(struct.unpack_from("<HHIIHH", body))
            if fmt[0] == 0xFFFE and len(body) >= 26:
                fmt[0] = struct.unpack_from("<H", body, 24)[0]
        elif kind == b"data":
            raw = body
            break
        at += 8 + size + (size & 1)
    if not fmt or raw is None:
        raise ValueError("the .wav file has no sound in it")
    code, channels, rate, _, _, bits = fmt
    if channels not in (1, 2) or not 8000 <= rate <= 192000:
        raise ValueError("%d channels at %d Hz: only mono and stereo, 8000 to 192000 Hz" % (channels, rate))
    width = bits // 8
    raw = raw[:len(raw) // (width * channels or 1) * (width * channels)]
    if code == 1 and bits == 16:
        v = [x / 32768 for x in struct.unpack("<%dh" % (len(raw) // 2), raw)]
    elif code == 1 and bits == 24:
        v = [int.from_bytes(raw[i:i + 3], "little", signed=True) / 8388608 for i in range(0, len(raw), 3)]
    elif code == 1 and bits == 32:
        v = [x / 2147483648 for x in struct.unpack("<%di" % (len(raw) // 4), raw)]
    elif code == 3 and bits == 32:
        v = list(struct.unpack("<%df" % (len(raw) // 4), raw))
        if not all(map(math.isfinite, v)):
            raise ValueError("the sound has values that are not numbers")
    else:
        raise ValueError("%d-bit .wav of kind %d: only 16, 24, 32-bit and 32-bit float" % (bits, code))
    if not v:
        raise ValueError("the .wav file is empty")
    if len(v) / channels / rate > MAX_SECONDS:
        raise ValueError("longer than %d minutes" % (MAX_SECONDS // 60))
    return rate, [v[0::channels], v[channels - 1::channels]]


def resample(x, rate, wrap):
    """To 48 kHz with a windowed sinc. wrap: the sound loops, so its end reads on into its start."""
    if rate == RATE:
        return list(x)
    g = math.gcd(rate, RATE)
    up, down = RATE // g, rate // g
    cut = min(1.0, RATE / rate) * 0.97
    reach = math.ceil(TAPS / cut)
    table = []
    for phase in range(up):
        row = []
        for k in range(-reach + 1, reach + 1):
            t = k - phase / up
            s = cut if t == 0 else math.sin(math.pi * t * cut) / (math.pi * t)
            row.append(s * (0.5 + 0.5 * math.cos(math.pi * t / reach)) if abs(t) < reach else 0.0)
        total = sum(row)
        table.append([v / total for v in row])
    if wrap:
        src = [x[i % len(x)] for i in range(-reach + 1, 0)] + list(x) + [x[i % len(x)] for i in range(reach + 1)]
    else:
        src = [0.0] * (reach - 1) + list(x) + [0.0] * (reach + 1)
    out = []
    for i in range(round(len(x) * RATE / rate)):
        at, phase = divmod(i * down, up)
        out.append(sum(map(mul, src[at:at + 2 * reach], table[phase])))
    return out


def close_gap(loop):
    """Converted loops often end in 10 to 20 ms of dead silence, which ticks at every repeat. Fills such a gap with the sound on both
    sides of it, mirrored and faded into each other. Returns its length in samples (0: left alone). The loop's length stays."""
    n = len(loop[0])
    gap = 0
    while gap < n and all(abs(c[n - 1 - gap]) < 0.0005 for c in loop):
        gap += 1
    near = RATE // 100
    if not RATE // 1000 <= gap <= RATE // 20 or n < 4 * (gap + near):
        return 0

    def level(part):
        return math.sqrt(sum(v * v for v in part) / len(part))
    # silence that belongs to the music has a quiet end or a quiet start next to it
    if min(max(level(c[n - gap - near:n - gap]) for c in loop), max(level(c[:near]) for c in loop)) < 0.01:
        return 0
    for c in loop:
        first, end = c[:gap], n - gap
        tail = c[end - gap:end][::-1]
        for i in range(gap):
            t = (i + 0.5) / gap * math.pi / 2
            c[end + i] = tail[i] * math.cos(t) + first[gap - 1 - i] * math.sin(t)
    return gap


def level_song(song):
    """Brings a song to the common loudness, as far as its peaks allow."""
    peak = max(max(map(abs, c)) for c in song)
    rms = math.sqrt(sum(v * v for c in song for v in c) / sum(map(len, song)))
    if rms < 1e-5:
        raise ValueError("the song is silent")
    gain = min(LOUDNESS / rms, PEAK / peak)
    return [[v * gain for v in c] for c in song]


def wav_bytes(song):
    v = array.array("h", bytes(4 * len(song[0])))
    for k, c in enumerate(song):
        v[k::2] = array.array("h", [max(-32768, min(32767, round(x * 32767))) for x in c])
    if sys.byteorder == "big":
        v.byteswap()
    raw = v.tobytes()
    return b"RIFF" + struct.pack("<I", 36 + len(raw)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 2, RATE, RATE * 4, 4, 16) + \
        b"data" + struct.pack("<I", len(raw)) + raw


# ---------------------------------------------------------------- dance and song together


def fit(dance, song, asked=None):
    """(dance loops, song loops, speed): that many dance loops last exactly as long as that many song loops when the dance is played
    `speed` times as fast."""
    if asked:
        speed = asked[0] * dance / (asked[1] * song)
        if abs(speed - 1) > FIT_ASKED:
            raise ValueError("fit=%d:%d would play the dance at %.0f %% speed" % (asked + (100 * speed,)))
        return asked + (speed,)
    for n in (1, 2):
        k = max(1, round(n * song / dance))
        speed = k * dance / (n * song)
        # A long song is within 1 % of some number of dances whatever its length, so the seconds count too. That also makes the first
        # hit the best one: where two song loops fit better than one, one is half a dance off.
        if abs(speed - 1) <= FIT_AUTO and abs(k * dance - n * song) <= FIT_DRIFT * min(1, dance):
            return k, n, speed
    near = []
    for n in range(1, 5):
        for k in (math.floor(n * song / dance), math.ceil(n * song / dance)):
            if k and math.gcd(k, n) == 1 and abs(k * dance / (n * song) - 1) <= FIT_ASKED:
                near.append("fit=%d:%d (dance at %.1f %% speed)" % (k, n, 100 * k * dance / (n * song)))
    raise ValueError("a dance loop of %.3f s and a song loop of %.3f s don't fit together. %s" % (
        dance, song, "Try " + " or ".join(near) + " and listen which one is on the beat" if near else "Cut the song's loop to whole dance loops"))


def join(clip, intro, loop, asked=None):
    """(clip, song, loop start, loop end) in samples. The song's loop is a whole number of dance loops and doesn't start before the
    dance's own loop does. Changes the clip's fps, never the song's speed."""
    clip = dict(clip)
    first = clip.get("loop_start_frame", 0)
    if not clip["loop"]:
        if loop and intro:
            raise ValueError("the dance plays once, so give it one song file")
        return clip, intro or loop, None, None
    if not loop:
        raise ValueError("the dance loops, but there is no loop in the song")
    k, n, _ = fit((clip["frame_count"] - first) / clip["fps"], len(loop[0]) / RATE, asked)
    length = n * len(loop[0])
    clip["fps"] = k * (clip["frame_count"] - first) * RATE / length
    if not emoteclip.FPS[0] <= clip["fps"] <= emoteclip.FPS[1]:
        raise ValueError("with this song the dance would run at %g fps, outside %d to %d" % ((clip["fps"],) + emoteclip.FPS))
    head = len(intro[0]) if intro else 0
    start = max(head, math.ceil(first / clip["fps"] * RATE))
    if start + length > MAX_SECONDS * RATE:     # before anything that long is built
        raise ValueError("the song would be %.0f s long with its repeats, more than %d minutes" % ((start + length) / RATE, MAX_SECONDS // 60))
    more = start - head     # the dance's intro is longer: play into the song's loop, and let the loop begin and end that much later
    song = [(intro[c] if intro else []) + loop[c] * n + (loop[c] * (more // len(loop[c]) + 1))[:more] for c in (0, 1)]
    return clip, song, start, start + length


# ---------------------------------------------------------------- the folder


def read_list(text):
    out = []
    for number, line in enumerate(text.lstrip("\ufeff").splitlines(), 1):
        parts = [p.strip() for p in line.split("#")[0].split("|")]
        if parts == [""]:
            continue

        def need(ok, why):
            if not ok:
                raise ValueError("emotes.txt line %d: %s" % (number, why))
        need(re.fullmatch(r"[a-z0-9_-]{1,24}", parts[0]), "the first field is the id: a-z, 0-9, - and _, at most 24")
        need(parts[0] not in RESERVED, "Windows can't have files called " + parts[0])
        need(parts[0] not in [e["id"] for e in out], parts[0] + " is there twice")
        e = dict(id=parts[0], name=parts[1] if len(parts) > 1 and parts[1] else parts[0], fit=None, volume=None)
        need(len(e["name"]) <= 24 and e["name"].isprintable() and all(ord(c) < 256 for c in e["name"]), "the name has at most 24 Latin letters")
        for field in parts[2:]:
            m = re.fullmatch(r"(fit)=([1-9]\d{0,3}):([1-9]\d?)|(volume)=(\d{1,3})", field.replace(" ", ""))
            need(m, "don't know %r (fit=16:3 or volume=90)" % field)
            if m[1]:
                e["fit"] = (int(m[2]), int(m[3]))
            else:
                e["volume"] = int(m[5])
                need(e["volume"] <= 100, "volume goes from 0 to 100")
        out.append(e)
        need(len(out) <= MOST_EMOTES, "more than %d emotes" % MOST_EMOTES)
    if not out:
        raise ValueError("emotes.txt lists no emotes")
    return out


def find(folder, *names):
    return next((folder / n for n in names if (folder / n).is_file()), None)


def load_song(path, wrap):
    if path is None:
        return None
    try:
        rate, song = read_wav(path.read_bytes())
    except ValueError as e:
        raise ValueError("%s: %s" % (path.name, e))
    return [resample(c, rate, wrap) for c in song]


def make(folder, e):
    """(clip, .wav bytes or None, line for list.txt, notes)"""
    i = e["id"]
    path = find(folder, i + ".json", i + ".vian", "vi_emotes/poses/%s.vian" % i)
    if not path:
        raise ValueError("no %s.vian or %s.json" % (i, i))
    clip = json.loads(path.read_text(encoding="utf-8")) if path.suffix == ".json" else emoteclip.convert(emoteclip.read_vian(path.read_bytes()), i)
    bad = emoteclip.structure_errors(clip)
    if bad:
        raise ValueError(bad[0])
    clip["name"] = e["name"]
    notes = ["look at this: " + b for b in emoteclip.report(clip)[1]]
    whole = find(folder, i + ".wav")
    intro = find(folder, i + "-intro.wav", "vi_emotes/rdr/%s/intro.wav" % i)
    loop = find(folder, i + "-loop.wav", "vi_emotes/rdr/%s/loop.wav" % i)
    if whole:
        intro, loop = (None, whole) if clip["loop"] else (whole, None)
    line = "%s | %s" % (i, e["name"])
    if not intro and not loop:
        return clip, None, line, notes + ["no song"]
    head, body = load_song(intro, False), load_song(loop, True)
    if body and clip["loop"]:
        gap = close_gap(body)
        if gap:
            notes.append("closed a gap of %.0f ms where the song repeats" % (1000 * gap / RATE))
    before = clip["fps"]
    clip, song, start, end = join(clip, head, body, e["fit"])
    line += " | music=%s.wav" % i
    if start is not None:
        line += " | loop=%.6f-%.6f" % (start / RATE, end / RATE)
        dance = (clip["frame_count"] - clip.get("loop_start_frame", 0)) / clip["fps"]
        notes.append("%d dance loops in %.3f s of song, dance at %.2f %% speed" % (round((end - start) / RATE / dance), (end - start) / RATE, 100 * clip["fps"] / before))
    else:
        notes.append("plays once: dance %.2f s, song %.2f s" % (clip["frame_count"] / clip["fps"], len(song[0]) / RATE))
    if e["volume"] is not None:
        line += " | volume=%d" % e["volume"]
    return clip, wav_bytes(level_song(song)), line, notes


def attempt(job):
    """make(), with a problem as text: (result, None) or (None, why). Runs in a process of its own."""
    try:
        return make(*job), None
    except emoteclip.UNUSABLE as x:
        return None, emoteclip.why(x)


def make_all(source, wanted):
    jobs = [(source, e) for e in wanted]
    if len(jobs) == 1:
        return [attempt(jobs[0])]
    with ProcessPoolExecutor(min(4, len(jobs))) as pool:    # a song takes 100 MB or so while it is worked on
        return list(pool.map(attempt, jobs))


def load_baker(path):
    """The Emotes mod's own converter, if this checkout has it."""
    if not path.is_file():
        return None
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location("emote_bake", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    return module.pack


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("source", type=Path, help="folder with emotes.txt, the dances and the songs")
    ap.add_argument("pack", type=Path, help="where the pack goes; a folder that isn't there yet, or an older pack")
    ap.add_argument("--json", action="store_true", help="write the dances as .json instead of the mod's .kemote")
    ap.add_argument("--bake", type=Path, default=Path(__file__).resolve().parent.parent / "mods/emotes/tools/bake.py", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    try:
        wanted = read_list((a.source / "emotes.txt").read_text(encoding="utf-8"))
        if a.pack.resolve() == a.source.resolve():
            raise ValueError("the pack needs a folder of its own")
        if a.pack.exists() and any(a.pack.iterdir()):
            old = a.pack / "list.txt"
            if not old.is_file() or not old.read_bytes().startswith(MARK.encode()):
                raise ValueError("%s has things in it that this tool didn't make" % a.pack)
    except (OSError, ValueError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    bake = None if a.json else load_baker(a.bake)
    if not bake and not a.json:
        print("mods/emotes/tools/bake.py isn't here, so the dances stay .json. The mod can't read those yet.")
    a.pack.mkdir(parents=True, exist_ok=True)
    lines, failed, written = [], 0, {"list.txt"}
    for e, (made, why) in zip(wanted, make_all(a.source, wanted)):
        try:
            if why:
                raise ValueError(why)
            clip, song, line, notes = made
            data = bake(clip) if bake else json.dumps(clip, separators=(",", ":"), allow_nan=False).encode()
            if bake and len(data) > CLIP_BYTES:
                raise ValueError("the dance is too long for the mod (%d kB, at most %d)" % (len(data) // 1024, CLIP_BYTES // 1024))
        except emoteclip.UNUSABLE + (struct.error,) as x:
            failed += 1
            print("%s: LEFT OUT, %s" % (e["id"], emoteclip.why(x)))
            continue
        for kind, content in ((".kemote" if bake else ".json", data), (".wav", song)):
            if content:
                (a.pack / (e["id"] + kind)).write_bytes(content)
                written.add(e["id"] + kind)
        lines.append(line)
        print("%s: %s" % (e["id"], "; ".join(notes) or "ok"))
    (a.pack / "list.txt").write_bytes(("\n".join([MARK + "; the order here is the order on the wheel"] + lines) + "\n").encode("utf-8"))
    print("%d of %d emotes in %s" % (len(lines), len(wanted), a.pack))
    old = sorted(p.name for p in a.pack.iterdir() if p.name.lower() not in written)
    if old:
        print("Also in there, but not from this run and not on the list (delete them yourself if you don't need them): " + ", ".join(old))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
