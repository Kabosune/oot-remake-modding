# SPDX-License-Identifier: GPL-3.0-only
"""Flies the original script and this core with the same inputs, frame by frame, and reports the differences.

    python3 tests/web-shooters/compare.py <clone of dreddsy/GTA-6-Webshooters> <luau> <test program> [folder for the traces]

Nothing of the original is kept here: its script and the fake game of its tests/car.luau are read from the clone. The test program is
the one tests/test_web_shooters.py builds. The original runs in Luau with its own fake game, its inputs are written down per frame, and
the core gets them with a state of its own; only while Link is on his feet does his place come from the recording."""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRIVER = r"""
local function f(...) local t = {}; for i, v in { ... } do t[i] = type(v) == "number" and string.format("%.6g", v) or tostring(v) end return table.concat(t, " ") end
local function tick(dt)
    clock += dt; V.s += math.clamp((V.want or 0) - V.s, -9 * dt, 6 * dt); V.h += (V.turn or 0) * dt; V.x -= math.sin(V.h) * V.s * dt; V.y += math.cos(V.h) * V.s * dt
    local sx, sy = (K.D and 1 or 0) - (K.A and 1 or 0), (K.W and 1 or 0) - (K.S and 1 or 0)
    print("I " .. f(dt, G.x, G.y, G.z, G.vx, G.vy, G.vz, G.h, cam.x, cam.y, cam.z, cam.pitch, cam.yaw, K[1] and 1 or 0, sx, sy, K["!F8"] and 1 or 0, K["!SPACE"] and 1 or 0, V.x, V.y, V.h, (V.gone or SKIPCAR) and 0 or 1, 0, 0, 0, 0, 0, 0))
    for _, g in ticks do g(dt) end
    local p = W.held and W.p or { G.x, G.y, G.z }; local v = W.held and W.v or { G.vx, G.vy, G.vz }; local c = Cam.id and Cam.p or { cam.x, cam.y, cam.z }; local u = W.held and W.up or { 0, 0, 1 }
    print("O " .. f(W.mode, p[1], p[2], p[3], v[1], v[2], v[3], A.id or "-", c[1], c[2], c[3], Cam.id and Cam.fov or 50, u[1], u[2], u[3]))
    if not attached and not W.held then
        G.vz -= 9.8 * dt; G.x += G.vx * dt; G.y += G.vy * dt; G.z += G.vz * dt; if G.z < 1 then G.z = 1; G.vz = 0; G.vx *= 0.8; G.vy *= 0.8 end
    end
    local b = { math.cos(cam.yaw), math.sin(cam.yaw) }; cam.x = G.x + b[2] * 4; cam.y = G.y - b[1] * 4; cam.z = G.z + 1.5 - math.sin(cam.pitch) * 3
end
local FRAME = nil; local seed = 7
local function step(sec) local e = clock + sec - 1e-6; while clock < e do local dt = FRAME; if not dt then seed = (seed * 1103 + 12345) % 65536; dt = 0.006 + seed / 65536 * 0.08 end tick(dt) end end
local function home() K[1] = nil; K.W = nil; K.A = nil; K.D = nil; K.S = nil; step(9); G.x, G.y, G.z, G.vx, G.vy, G.vz = 0, 0, 1, 0, 0, 0; step(0.2) end
local function scene(n) print("S " .. n) end
SKIPCAR = true; FRAME = 1 / 30; scene("start"); step(35); K["!F8"] = true; step(2)
for _, q in { { "30fps", 1 / 30 }, { "60fps", 1 / 60 }, { "uneven", false } } do
    FRAME = q[2] or nil
    home(); scene("chain " .. q[1]); K.W = true; for i = 1, 8 do cam.yaw = i % 2 == 0 and 0.35 or -0.35; cam.pitch = 0.45; K[1] = true; step(1.3); K[1] = nil; step(0.45) end K.W = nil; step(6)
    for i, a in { { 0.35, 0.55 }, { 0.35, 1.0 }, { -0.35, 0.8 }, { 0.8, 0.6 } } do home(); scene("hold " .. i .. " " .. q[1]); cam.yaw = a[1]; cam.pitch = a[2]; K.W = true; K[1] = true; step(1); K.W = nil; step(8); K.A = true; step(2); K.A = nil; step(2) end
    home(); scene("taps " .. q[1]); cam.yaw = 0.35; cam.pitch = 0.55; for i = 1, 30 do K[1] = true; step(0.1); K[1] = nil; step(0.1) end
    home(); scene("skid " .. q[1]); cam.yaw = 0.35; cam.pitch = 0.4; K.W = true; K[1] = true; step(1.1); K[1] = nil; step(2.2); cam.yaw = 1.8; step(0.5); cam.yaw = 3.4; K.W = nil; step(0.4); K["!SPACE"] = true; step(3)
    home(); SKIPCAR = false; V.x, V.y, V.h, V.s, V.gone = 0, 14, 0, 0, nil; V.want = 0; V.turn = 0; scene("car " .. q[1]); cam.yaw = 0; cam.pitch = -0.1; K[1] = true; step(0.3); V.want = 18; step(5); K.D = true; step(1.5); K.D = nil; step(2); V.want = 0; step(4); V.want = 10; V.turn = 0.25; step(1.5); V.turn = -0.25; step(1.5); V.turn = 0; V.gone = true; step(2); SKIPCAR = true
end
"""


def original(clone, luau, work):
    clips = re.findall(r"X\((\w+), ([\d.]+)f, \d\)", (HERE / "clips.h").read_text())
    dicts = '    { dict = "clips", clips = { ' + ", ".join(f'{c} = "{c}"' for c, _ in clips) + " }, ms = { " + ", ".join(f"{c} = {round(float(s) * 1000)}" for c, s in clips) + " } }"
    script = (clone / "script/web_swing.template.luau").read_text(encoding="utf-8").replace("--DICTS--", dicts).replace("--CARRIER--", "clown").replace("--STRANDS--", "").replace("--FAN--", "nil")
    fake = (clone / "tests/car.luau").read_text(encoding="utf-8").split("--SCRIPT--")[0]
    src = work / "original.luau"
    src.write_text(fake + script + DRIVER, encoding="utf-8")
    r = subprocess.run([str(luau), str(src)], capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]
    return r.stdout.splitlines()


def kind(clip):
    """The tricks are drawn by lot, the skids by the body: compare what they stand for."""
    return re.sub(r"^[mf]_", "", {"r90b": "r90", "r45b": "r45", "r45c": "r45", "rm90": "rm45"}.get(clip, clip))


def main():
    clone, luau, program = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    keep = Path(sys.argv[4]) if len(sys.argv) > 4 else None
    with tempfile.TemporaryDirectory() as tmp:
        work = keep or Path(tmp)
        lines = original(clone, luau, work)
        (work / "inputs.txt").write_text("\n".join(l[2:] for l in lines if l.startswith("I ")) + "\n")
        out = subprocess.run([str(program), "replay", str(work / "inputs.txt")], capture_output=True, text=True, check=True).stdout.split("\n")
        (work / "core.txt").write_text("\n".join(out)); (work / "original.txt").write_text("\n".join(lines))
    mode = {"off": 0, "ready": 1, "swing": 2, "air": 3, "skid": 4}
    scenes, name, n, dts = {}, "", 0, []
    for l in lines:
        if l.startswith("S "): name = l[2:]
        elif l.startswith("I "): dt = float(l.split()[1])
        elif l.startswith("O "):
            a, b = l[2:].split(), out[n].split(); n += 1
            scenes.setdefault(name, []).append((dt, mode[a[0]], a, int(b[0]), b))
    print(f"{'scene':16}{'frames':>7}{'held':>6}  place: mean / worst   speed: mean / worst   camera worst  fov worst  other state  other clip  first 0.25 m apart")
    means, wrong, held = [], 0, 0
    for name, rows in scenes.items():
        d, s, c, f, states, clips, first, t = [], [], [], [], 0, 0, None, 0.0
        for dt, ma, a, mb, b in rows:
            t += dt
            states += ma != mb
            if ma < 2 or mb < 2: continue
            gap = lambda i: sum((float(a[i + k]) - float(b[i + k])) ** 2 for k in range(3)) ** .5
            d.append(gap(1)); s.append(gap(4)); c.append(gap(8)); f.append(abs(float(a[11]) - float(b[11]))); clips += kind(a[7]) != kind(b[7])
            if d[-1] > .25 and first is None: first = t
        if not d: continue
        means.append(sum(d) / len(d)); wrong += states; held += len(d)
        print(f"{name:16}{len(rows):7}{len(d):6}  {sum(d) / len(d):8.3f} /{max(d):7.3f} m   {sum(s) / len(s):6.3f} /{max(s):7.3f} m/s {max(c):9.3f} m {max(f):8.2f} deg {states:10} {clips:11}  {'never' if first is None else f'{first:.2f} s'}")
    means.sort()
    # Two known reasons for a gap: the core evens out an actor's speed over a few frames (the car scenes), and a flight that touches a wall
    # at exactly the probes' length goes one way with 32-bit numbers and the other with 64-bit ones.
    assert means[len(means) * 2 // 3] < 0.01 and means[-1] < 1 and wrong <= held // 1000, "the core doesn't fly like the original"
    print(f"against the original: ok, {held} frames in the air, {wrong} in another state")


if __name__ == "__main__":
    main()
