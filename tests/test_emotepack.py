"""tools/emotepack.py: songs, fitting them to dances, and whole packs. No real dances or songs: made-up clips and beeps.

    python3 tests/test_emotepack.py

Standard library only.
"""
import array
import contextlib
import io
import json
import math
import struct
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import emotepack as ep  # noqa: E402
import test_emoteclip as fake  # noqa: E402

DANCE = fake.FRAMES / 30  # 1.333 s, all of it loops


def tone(seconds, rate=48000, hz=300.0, level=.3):
    return [level * math.sin(2 * math.pi * hz * i / rate) for i in range(round(seconds * rate))]


def wav(left, right=None, rate=48000, bits=16, kind=1, extra=b""):
    right = left if right is None else right
    both = [v for p in zip(left, right) for v in p]
    if kind == 3:
        raw = struct.pack("<%df" % len(both), *both)
    elif bits == 24:
        raw = b"".join(round(v * 8388607).to_bytes(3, "little", signed=True) for v in both)
    else:
        raw = struct.pack("<%d%s" % (len(both), "h" if bits == 16 else "i"), *(round(v * (2 ** (bits - 1) - 1)) for v in both))
    fmt = struct.pack("<HHIIHH", kind, 2, rate, rate * bits // 4, bits // 4, bits)
    return b"RIFF" + struct.pack("<I", 36 + len(extra) + len(raw)) + b"WAVEfmt " + struct.pack("<I", 16) + fmt + extra + \
        b"data" + struct.pack("<I", len(raw)) + raw


def read_out(path):
    rate, song = ep.read_wav(path.read_bytes())
    assert rate == 48000
    return song


def rms(x):
    return math.sqrt(sum(v * v for v in x) / len(x))


def fails(fn, text):
    try:
        fn()
    except ValueError as e:
        assert text in str(e), (text, str(e))
        return
    raise AssertionError("no error, expected: " + text)


@contextlib.contextmanager
def limit(seconds):
    before, ep.MAX_SECONDS = ep.MAX_SECONDS, seconds
    try:
        yield
    finally:
        ep.MAX_SECONDS = before


def run(files, *options):
    """{file name: bytes} -> (exit code, printed text, pack files, sounds)"""
    with tempfile.TemporaryDirectory() as d:
        src, out = Path(d, "mine"), Path(d, "pack")
        for name, data in files.items():
            p = src / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
        text = io.StringIO()
        with contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
            code = ep.main([str(src), str(out)] + [str(o) for o in options])
        made = {p.name: p.read_bytes() for p in out.iterdir()} if out.exists() else {}
        return code, text.getvalue(), made, {n: read_out(out / n) for n in made if n.endswith(".wav")}


def test_read_wav():
    x = tone(.01)
    for kind, bits in ((1, 16), (1, 24), (1, 32), (3, 32)):
        rate, (left, right) = ep.read_wav(wav(x, [-v for v in x], 44100, bits, kind, extra=b"LIST" + struct.pack("<I", 3) + b"abc\0"))
        assert rate == 44100 and len(left) == len(x)
        assert all(abs(a - b) < 1e-4 and abs(a + c) < 1e-4 for a, b, c in zip(left, x, right))
    good = wav(x)
    fails(lambda: ep.read_wav(b"ID3" + good), "not a .wav")
    fails(lambda: ep.read_wav(good[:44]), "empty")
    fails(lambda: ep.read_wav(good[:36]), "no sound")
    fails(lambda: ep.read_wav(good[:20] + struct.pack("<H", 85) + good[22:]), "kind 85")
    fails(lambda: ep.read_wav(good[:22] + struct.pack("<H", 6) + good[24:]), "6 channels")
    for rate in (7999, 192001):
        fails(lambda: ep.read_wav(wav(x, rate=rate)), "only mono and stereo")
    fails(lambda: ep.read_wav(wav([.1, math.nan], bits=32, kind=3)), "not numbers")
    long = b"WAVEfmt " + struct.pack("<IH", 40, 0xFFFE) + good[22:36] + struct.pack("<HHIH", 22, 16, 3, 1) + b"\0" * 14   # the header's longer kind
    assert ep.read_wav(good[:8] + long + good[36:]) == ep.read_wav(good)
    with limit(1):
        ep.read_wav(wav([.1] * 8000, rate=8000))
        fails(lambda: ep.read_wav(wav([.1] * 8001, rate=8000)), "longer than")


def test_resample():
    # 1 second of 441 Hz: whole waves, so the looped result has to be the same tone everywhere, the ends included
    for rate in (24000, 44100, 96000):
        y = ep.resample(tone(1, rate, 441), rate, True)
        assert len(y) == 48000
        assert max(abs(a - b) for a, b in zip(y, tone(1, 48000, 441))) < .002, rate
    # what doesn't fit into 48 kHz has to go, not fold back into the song
    assert rms(ep.resample(tone(.2, 96000, 35000), 96000, True)) < .002


def test_close_gap():
    whole = tone(1, hz=300)
    for gap in (0, 700):
        c = [whole[:48000 - gap] + [0.0] * gap for _ in (0, 1)]
        assert ep.close_gap(c) in ((0, 1) if not gap else (gap, gap + 1)) and len(c[0]) == 48000
        seam = (c[0] + c[0])[46000:50000]
        assert min(rms(seam[i:i + 240]) for i in range(0, 3700, 100)) > .1     # no hole
        assert max(abs(a - b) for a, b in zip(seam, seam[1:])) < .05            # and no click
    pause = [tone(.5) + [0.0] * 24000 for _ in (0, 1)]                          # half a second of rest is music
    assert ep.close_gap(pause) == 0
    fade = [[v * (1 - i / 47300) if i < 47300 else 0.0 for i, v in enumerate(whole)] for _ in (0, 1)]
    assert ep.close_gap(fade) == 0


def test_fit():
    assert ep.fit(2.0, 8.0)[:2] == (4, 1)
    assert ep.fit(2.0, 5.0)[:2] == (5, 2)
    assert ep.fit(2.0, 101.0) == (101, 2, 1.0)                              # exact beats the first that is close enough
    assert ep.fit(2.0, 100.0) == (50, 1, 1.0)
    fails(lambda: ep.fit(2.0, 100.6), "don't fit")                          # 0.6 % off, but 0.6 s in the end
    fails(lambda: ep.fit(.4, 40.05), "don't fit")                           # 0.05 s is an eighth of this dance
    assert ep.fit(2.0, 100.05)[:2] == (50, 1)
    k, n, speed = ep.fit(1.6, 8.4, (16, 3))
    assert (k, n) == (16, 3) and abs(speed - 1.6 * 16 / 25.2) < 1e-12
    fails(lambda: ep.fit(1.6, 8.4), "fit=16:3")
    fails(lambda: ep.fit(1.6, 8.4, (8, 1)), "152 % speed")
    fails(lambda: ep.fit(3.0, 2.6), "Cut the song")


def loop_of(line):
    a, b = next(p for p in line.split(" | ") if p.startswith("loop="))[5:].split("-")
    return round(float(a) * 48000), round(float(b) * 48000)


def stays_together(clip, line, song):
    """The dance reads its time from the song's place. At every jump back it has to be at the same point of its own loop."""
    a, b = loop_of(line)
    first = clip.get("loop_start_frame", 0)
    dance = (clip["frame_count"] - first) / clip["fps"] * 48000
    assert abs((b - a) / dance - round((b - a) / dance)) * dance < .01
    assert a / 48000 >= first / clip["fps"] - 1e-6 and b <= len(song[0])


def test_join():
    dance = fake.clip(start=10)                                             # 1/3 s, then a loop of 1 s
    ramp = [i / 72000 for i in range(72000)]                                # 1.5 s, every sample different
    clip, song, a, b = ep.join(dance, None, [ramp, ramp])
    assert (a, b) == (16000, 16000 + 2 * 72000) and clip["fps"] == 30
    assert song[0] == song[1] == ramp + ramp + ramp[:16000]                 # the song itself repeats twice inside its loop
    clip, song, a, b = ep.join(dance, [[2.0] * 20000] * 2, [ramp, ramp], (3, 2))
    assert (a, b) == (20000, 164000) and song[0] == [2.0] * 20000 + ramp * 2
    assert dance["fps"] == 30 and "fps" in clip and clip is not dance

    class Loop(list):                                                       # too long: has to be refused before it is built
        def __mul__(self, n):
            raise AssertionError("built it")
    second = Loop([.1] * 48000)
    with limit(4):
        fails(lambda: ep.join(dance, None, [second] * 2, (5, 5)), "with its repeats")
        fails(lambda: ep.join(dict(dance, fps=1.0, loop_start_frame=39), None, [second] * 2), "with its repeats")
        fails(lambda: ep.join(dance, [[.1] * 4 * 48000] * 2, [second] * 2), "with its repeats")
    fails(lambda: ep.join(dict(dance, fps=239.0, loop_start_frame=38), None, [[.1] * 385] * 2, (1, 1)), "outside 1 to 240")


def test_level():
    quiet_with_a_bang = [[.01] * 9999 + [.9]] * 2
    assert abs(max(ep.level_song(quiet_with_a_bang)[0]) - ep.PEAK) < 1e-9


def test_packs():
    beat = tone(DANCE * 2.01)               # a song 0.5 % slower than two dance loops
    intro = tone(.2, hz=500)
    files = {
        "emotes.txt": "\ufeff# mine\nplain | Pl\u00e4in\n\nlate | Late | volume=70\nwheel|Wheel # from VI-Emotes\nonce | Once\nquiet\n",
        "plain.vian": fake.vian(), "plain.wav": wav(beat, rate=48000),
        "late.vian": fake.vian(start=10), "late-loop.wav": wav(tone(30 / 30 * 3)),
        "vi_emotes/poses/wheel.vian": fake.vian(start=10), "vi_emotes/rdr/wheel/intro.wav": wav(intro), "vi_emotes/rdr/wheel/loop.wav": wav(tone(1.0)),
        "once.vian": fake.vian(loop=0), "once.wav": wav(tone(1.5, 24000), rate=24000),
        "quiet.json": json.dumps(fake.clip()),
    }
    code, text, made, songs = run(files, "--json")
    assert code == 0, text
    lines = {n.split(" | ")[0]: n for n in made["list.txt"].decode("utf-8").splitlines() if not n.startswith("#")}
    clips = {i: json.loads(made[i + ".json"]) for i in lines}
    assert list(lines) == ["plain", "late", "wheel", "once", "quiet"]
    assert lines["plain"].startswith("plain | Pl\u00e4in | music=plain.wav | loop=0.000000-") and clips["plain"]["name"] == "Pl\u00e4in"
    assert abs(clips["plain"]["fps"] - 30 / 1.005) < .001
    assert lines["late"].endswith(" | volume=70")
    assert loop_of(lines["late"])[0] == 16000 and len(songs["late.wav"][0]) == 16000 + 3 * 48000   # the dance's intro is 1/3 s
    assert loop_of(lines["wheel"]) == (16000, 64000)
    assert lines["once"] == "once | Once | music=once.wav" and len(songs["once.wav"][0]) == 72000
    assert lines["quiet"] == "quiet | quiet" and "quiet.wav" not in made
    for i in ("plain", "late", "wheel"):
        stays_together(clips[i], lines[i], songs[i + ".wav"])
        a, b = loop_of(lines[i])            # what comes after the loop's end is what comes after its start
        x = songs[i + ".wav"][0]
        assert abs(rms(x[a:a + 4800]) - rms(x[b - 4800:b])) < .02
    for n, song in songs.items():
        assert max(max(map(abs, c)) for c in song) <= ep.PEAK + 1e-4 and abs(rms(song[0]) - ep.LOUDNESS) < .003, n


def test_problems():
    dance, song = fake.vian(), wav(tone(DANCE))
    code, text, made, _ = run({"emotes.txt": "a\nb\nc\nd\ne\nf", "a.vian": dance, "a.wav": song, "b.wav": song, "c.vian": dance, "c.wav": b"ID3 mp3",
                               "d.vian": dance, "d.wav": wav(tone(DANCE * 1.27)), "e.json": "{}", "f.vian": dance, "f.wav": wav([0.0] * 64000)}, "--json")
    assert code == 1 and "1 of 6" in text and sorted(made) == ["a.json", "a.wav", "list.txt"], text
    for part in ("b: LEFT OUT, no b.vian", "c: LEFT OUT, c.wav: not a .wav", "d: LEFT OUT, a dance loop", "e: LEFT OUT", "f: LEFT OUT, the song is silent"):
        assert part in text, (part, text)
    assert len(ep.read_list("\n".join("e%d" % i for i in range(64)))) == 64
    for listing, why in (("\n".join("e%d" % i for i in range(65)), "more than 64"), ("a | A | volume=101", "0 to 100"), ("nul", "Windows"), ("", "no emotes"), ("a\na", "twice"), ("../a", "the id"), ("A b", "the id"), ("a | %s" % ("x" * 25), "24 Latin"), ("a | \u65e5", "24 Latin"),
                         ("a | A | fit=0:1", "don't know"), ("a | A | speed=2", "line 1")):
        code, text, made, _ = run({"emotes.txt": listing})
        assert code == 2 and why in text and not made, (listing, text)


def test_broken_json():
    """Whatever is in a .json, the other emotes still get their pack."""
    text = json.dumps(fake.clip())
    good = json.loads(text)
    song = wav(tone(DANCE))
    broken = {
        "inf": text.replace('"fps": 30.0', '"fps": Infinity'), "huge": text.replace('"fps": 30.0', '"fps": 1e300'),
        "slow": text.replace('"fps": 30.0', '"fps": 0.01'), "nan": json.dumps(dict(good, bones=[dict(good["bones"][0], rest_translation=[0, math.nan, 0])] + good["bones"][1:])),
        "digits": text.replace('"root_translation": [', '"root_translation": [1' + "0" * 400 + ", ", 1).replace(", 0.0, ", ", ", 1),
        "deep": "[" * 100000, "list": "[]", "text": '"x"', "bones": json.dumps(dict(good, bones=7)), "half": text[:5000]}
    files = {"emotes.txt": "\n".join(["ok_1"] + list(broken) + ["ok-2"]), "ok_1.json": text, "ok-2.json": text, "ok_1.wav": song}
    for i, data in broken.items():
        assert data != text, i
        files.update({i + ".json": data, i + ".wav": song})
    code, out, made, _ = run(files, "--json")
    assert code == 1 and out.count("LEFT OUT") == len(broken), out
    assert sorted(made) == ["list.txt", "ok-2.json", "ok_1.json", "ok_1.wav"], out


def test_folders():
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        src, out = Path(d, "mine"), Path(d, "other")
        src.mkdir()
        out.mkdir()
        (src / "emotes.txt").write_text("a")
        (src / "a.vian").write_bytes(fake.vian())
        (out / "holiday.jpg").write_bytes(b"x")
        assert ep.main([str(src), str(src)]) == 2 and ep.main([str(src), str(out)]) == 2
        assert [p.name for p in out.iterdir()] == ["holiday.jpg"]
        (out / "list.txt").write_text("milk\neggs")
        (out / "a.json").write_text("mine")
        assert ep.main([str(src), str(out), "--json"]) == 2 and (out / "a.json").read_text() == "mine" and (out / "list.txt").read_text() == "milk\neggs"
        assert ep.main([str(src), str(Path(d, "new")), "--json"]) == 0 == ep.main([str(src), str(Path(d, "new")), "--json"])   # again over an old pack


def test_leftovers():
    """Files from an earlier run are named, never deleted."""
    with tempfile.TemporaryDirectory() as d:
        src, out = Path(d, "mine"), Path(d, "pack")
        src.mkdir()
        for i in "abc":
            (src / (i + ".vian")).write_bytes(fake.vian())
        (src / "a.wav").write_bytes(wav(tone(DANCE)))
        said = []
        for listing in ("a\nb\nc", "b\nc"):
            (src / "emotes.txt").write_text(listing)
            if said:
                (src / "c.vian").write_bytes(b"broken")
            text = io.StringIO()
            with contextlib.redirect_stdout(text):
                ep.main([str(src), str(out), "--json"])
            said.append(text.getvalue())
        assert "Also in there" not in said[0] and said[1].rstrip().endswith("a.json, a.wav, c.json"), said
        assert (out / "a.wav").is_file() and (out / "c.json").is_file() and "\na" not in (out / "list.txt").read_text()


def test_baker():
    with tempfile.TemporaryDirectory() as d:
        Path(d, "rig_of_test.py").write_text("MARK = b'KEMO'\n")
        Path(d, "bake.py").write_text("from rig_of_test import MARK\ndef pack(clip):\n    return MARK + clip['name'].encode()\n")
        files = {"emotes.txt": "a | Wave", "a.vian": fake.vian()}
        assert run(files, "--bake", Path(d, "bake.py"))[2]["a.kemote"] == b"KEMOWave"
        # one the mod's converter can't take doesn't cost the others their list, and neither does one that is too big
        Path(d, "bad.py").write_text("def pack(clip):\n    if clip['name'] == 'b':\n        raise OverflowError('too large')\n"
                                     "    return b'KEMO' + bytes(1 << 20 if clip['name'] == 'c' else 0)\n")
        code, text, made, _ = run(dict(files, **{"emotes.txt": "a\nb\nc", "b.vian": fake.vian(), "c.vian": fake.vian()}), "--bake", Path(d, "bad.py"))
        assert code == 1 and sorted(made) == ["a.kemote", "list.txt"] and "too long for the mod" in text, text
        code, text, made, _ = run(files, "--bake", Path(d, "nothing.py"))
        assert code == 0 and "a.json" in made and "isn't here" in text
    real = ROOT / "mods/emotes/tools/bake.py"
    if real.is_file():
        assert run(files, "--bake", real)[2]["a.kemote"][:4] == b"KEMO"
    else:
        print("   (mods/emotes isn't in this checkout: its own converter was not tried)")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all passed")
