# SPDX-License-Identifier: GPL-3.0-only
"""Can the forest course be done? Flies every leg of maps/forest with the Web Shooters' own swing code (mods/web-shooters/src/swing.c).

    python3 maps/forest/make.py && python3 tests/test_course.py          # all legs, about a minute on 8 threads
    python3 tests/test_course.py --leg 3 --paths out.json                # one leg, and the way flown

A pilot stands on the platform, shoots at each orange knot in turn and tries every moment to let go, 0.05 s apart, at the default settings and
60 steps a second. "Time to let go" is how long the button may come up, web by web, so that the rest of the leg can still be done: the margin.
Each leg is flown as child and adult Link, and under both of the mod's rules for what a web holds on to: "wall" = the fixed world, which is
what a custom map is to the mod, and "host" = a movable actor, which it was up to 0.1.1. A leg passes if all of them can be done with at least MARGIN.

Then he walks: from the arrival to every platform with a ramp, from K up to the finish, and back to the arrival from everywhere he can walk or drop to, so that no spot
holds him. Ground that is missing fails too, if it is wider than his 0.4 m steps. The hops and the beam from F to F2 are measured on their own: gaps, heights, headroom. `steady` = the stick is only pushed forward, for information: where that fails, the landing has to be steered.

The pilot steers after letting go as a player who watches the landing would; it doesn't jump off skids, tap or use a second try. Its Link walks with
a stand-in for the game's own movement, so this is a guide, not the game; docs/forest-course.md says what was seen there. Needs clang and numpy. No game files."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
MADE = REPO / "maps/forest/made"
HOP = 0.6                                   # m: gaps of 0.5 worked in the game at a run, 0.9 only now and then
MARGIN = 0.15                               # s: about the shortest moment that can be hit on purpose
BODIES = {"child": 1.25, "adult": 1.8}      # as in the mod's game.c


def triangles(path):
    v, f = [], []
    for line in path.read_text().splitlines():
        if line.startswith("v "):
            v.append([float(x) for x in line.split()[1:]])
        elif line.startswith("f "):
            f.append([int(x.split("/")[0]) - 1 for x in line.split()[1:]])
    return np.array(v)[np.array(f)]


def hops(tris, course):
    """-> what is wrong with the way over the mushrooms and the beam: along its middle line, the ground every 5 cm."""
    p = np.array(course["hops"], float)
    way = np.concatenate([a + (b - a) * np.linspace(0, 1, int(np.linalg.norm(b - a) / 0.05) + 1)[:, None] for a, b in zip(p, p[1:])])
    lo, hi = tris.min(1), tris.max(1)
    near = tris[(hi >= p.min(0) - [1, 2, 1]).all(1) & (lo <= p.max(0) + [1, 3, 1]).all(1)]
    a, u, v = near[:, 0], near[:, 1] - near[:, 0], near[:, 2] - near[:, 0]
    n = np.cross(u, v)
    n, a, u, v = (q[np.abs(n[:, 1]) > 1e-9] for q in (n, a, u, v))
    bad, gap, widest, jumped, last = [], 0.0, 0.0, False, p[0]
    for q, before in zip(way, np.r_[way[:1], way[:-1]]):
        d = q - a                                                          # straight down through every triangle
        s, t = (d[:, 0] * v[:, 2] - d[:, 2] * v[:, 0]) / -n[:, 1], (u[:, 0] * d[:, 2] - u[:, 2] * d[:, 0]) / -n[:, 1]
        on = (s >= -1e-6) & (t >= -1e-6) & (s + t <= 1 + 1e-6)
        y = a[on, 1] + s[on] * u[on, 1] + t[on] * v[on, 1]
        flat = n[on, 1] / np.linalg.norm(n[on], axis=1)                    # 1 = level ground, 0 = a wall
        gap += np.hypot(*(q - before)[[0, 2]])
        near_way = np.abs(y - q[1]) < 0.7
        if not (near_way & (flat > 0.1)).any():
            continue
        if gap > 0.12:                                                     # he was in the air: from rim to rim
            widest, jumped = max(widest, gap), True
            if gap > HOP:
                bad.append(f"hops: a gap of {gap:.2f} m before {q.round(1).tolist()}")
        gap, top = 0.0, y[near_way & (flat > 0.7)]
        if not len(top):                                                   # a rounded rim
            continue
        here = np.array([q[0], top.max(), q[2]])
        if jumped and here[1] > last[1]:
            bad.append(f"hops: up by {here[1] - last[1]:.2f} m over a gap at {here.round(1).tolist()}")
        if ((y > here[1] + 0.1) & (y < here[1] + 1.8)).any():
            bad.append(f"hops: something in the way at {here.round(1).tolist()}")
        jumped, last = False, here
    if gap > 0.12:
        bad.append("hops: the way ends before F2")
    print(f"hops from F to F2: widest gap {widest:.2f} m")
    return bad


def on_foot(exe, tmp, course, tris):
    """-> the number of problems on foot."""
    ramps = course["ramps"]
    spots = {"start": (0, 0, 0), **{k: p[:3] for k, p in course["platforms"].items()}, **course["places"]}
    (tmp / "walk.txt").write_text("".join(f"{k} {x} {y} {z}\n" for k, (x, y, z) in spots.items()))
    out = subprocess.run([exe, tmp / "map.f32", "walk", tmp / "walk.txt"], capture_output=True, text=True).stdout.splitlines()
    bad = [f"no way back to the start from {x.split('|')[1]}" for x in out if x.startswith("STUCK|")]
    bad += [f"no ground: he falls out of the map at {x.split('|')[1]}" for x in dict.fromkeys(out) if x.startswith("HOLE|")] + hops(tris, course)
    seen = {}
    for x in out:
        if x.startswith("WALK|"):
            name, *r = x.split("|")[1:]
            seen[name] = r[0]
            if len(r) < 2 or r[1] != "1":
                bad.append(f"{name}: " + ("no way back" if len(r) > 1 else r[0]))
            elif r[0] != str(int(name in ramps)) and name in course["platforms"]:
                bad.append(f"{name}: " + ("can't be walked to" if name in ramps else "can be walked to, past the course"))
    if "LAST|1" not in out:
        bad.append("no way on foot from K up to the finish")
    last = [x.split("|") for x in out if x.startswith("SPOTS|")]
    if not last:
        bad.append("the walking test crashed")
    print(f"on foot: ramps lead up to {', '.join(k for k in ramps if seen.get(k) == '1')}; {last[0][1] if last else 0} spots of 0.4 x 0.4 m looked at")
    for x in bad:
        print("FAIL " + x)
    if last and last[0][2] != "0":
        print(f"     {last[0][2]} spots without a way back in all")
    if last and last[0][3] != "0":
        print(f"     {last[0][3]} steps into nothing in all")
    return len(bad)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--leg", help="only legs whose name starts with this")
    ap.add_argument("--paths", type=Path, help="write the ways flown (child, wall) here")
    ap.add_argument("--quick", action="store_true", help="only child Link, only the wall rule")
    a = ap.parse_args()
    if not (MADE / "course.json").is_file():
        sys.exit("run maps/forest/make.py first")
    course = json.loads((MADE / "course.json").read_text())
    legs = [leg for leg in course["legs"] if leg["name"].startswith(a.leg or "")]
    if not legs:
        sys.exit(f"no leg starts with {a.leg!r}. There are: " + ", ".join(leg["name"] for leg in course["legs"]))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        exe = tmp / "course.exe"
        subprocess.run([shutil.which("clang") or "clang", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-D_CRT_SECURE_NO_WARNINGS",
                        f"-I{REPO / 'mods/web-shooters/src'}", REPO / "tests/web-shooters/course.c", "-o", exe] + ([] if os.name == "nt" else ["-lm"]), check=True)
        tris = np.concatenate([triangles(MADE / "solid.obj"), triangles(MADE / "fence.obj")])
        tris.astype("<f4").tofile(tmp / "map.f32")
        jobs, lines = [], []
        for leg in legs:
            for body, h in BODIES.items():
                for rule in (0, 1):
                    if a.quick and (body, rule) != ("child", 0):
                        continue
                    jobs.append((leg["name"], body, rule, 0))
                    k = leg["knots"]
                    lines.append(" ".join(map(str, [leg["name"].replace(" ", "_"), rule, 0, int(bool(a.paths) and (body, rule) == ("child", 0)), h, *leg["from"][:3], *leg["to"][:3],
                                                    leg["to"][3], course["knot"], len(k), *(x for p in k for x in p)])))
                    if (body, rule) == ("child", 0):
                        jobs.append((leg["name"], body, rule, 1))
                        w = lines[-1].split(" ")
                        lines.append(" ".join(w[:2] + ["1", "0"] + w[4:]))
        (tmp / "legs.txt").write_text("\n".join(lines) + "\n")
        fly = lambda n: subprocess.run([exe, tmp / "map.f32", tmp / "legs.txt", str(n)], capture_output=True, text=True)   # noqa: E731
        with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
            feet = pool.submit(on_foot, exe, tmp, course, tris)
            got = list(pool.map(fly, range(len(jobs))))
            bad = feet.result()
    paths, worst = {}, {}
    for (name, body, rule, steady), r in zip(jobs, got):
        if os.environ.get("COURSE_DEBUG") and not steady:          # where he ends for every moment to let go
            print(r.stderr, end="")
        result = [x for x in r.stdout.splitlines() if x.startswith("RESULT|") and x.count("|") == 7]
        for x in r.stdout.splitlines():
            if x.startswith("PATH|"):
                paths[name] = [[float(q) for q in p.split()] for p in x.split("|")[2:]]
            elif not x.startswith("RESULT|"):
                print(x)
        times = [float(x) for x in result[0].split("|")[6].split(",")] if result and result[0].split("|")[5] == "1" else []
        if steady:
            print(f"     {name:20s} steady stick: {', '.join(f'{t:.2f} s' for t in times) or 'not possible'}")
            continue
        fine = bool(times) and min(times) >= MARGIN - 1e-6
        bad += not fine
        worst.setdefault(name, []).append(min(times, default=0))
        knock = result[0].split("|")[7] if times else "-"
        print(f"{'ok  ' if fine else 'FAIL'} {name:20s} {body:5s} {'host' if rule else 'wall'}  time to let go: {', '.join(f'{t:.2f} s' for t in times) or 'none: ' + (result[0].split('|')[6] if result else r.stderr or 'crashed')}"
              f"  hardest knock {knock}")
    print("tightest first: " + ", ".join(f"{n} {min(v):.2f} s" for n, v in sorted(worst.items(), key=lambda x: min(x[1]))))
    if a.paths:
        a.paths.write_text(json.dumps(paths))
    flights = sum(not j[3] for j in jobs)
    print(f"{bad} problem(s)" if bad else f"all {flights} flights can be done with {MARGIN} s to spare, and nothing holds him on foot")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
