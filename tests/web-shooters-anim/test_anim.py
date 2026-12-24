# SPDX-License-Identifier: GPL-3.0-only
"""Web Shooters' animations, tested on the PC: the clips themselves, and the real anim.c (built for this PC) playing them on
stand-ins for child and adult Link.

    python3 tests/web-shooters-anim/test_anim.py        needs clang, lld and llvm-nm on PATH and Python 3.11+; Unicorn for one of
the checks. No game files."""
import ctypes
import math
import random
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MOD = REPO / "mods" / "web-shooters"
sys.path.insert(0, str(MOD / "tools" / "anim"))
import bake  # noqa: E402
import json  # noqa: E402
import poses  # noqa: E402
import rig  # noqa: E402
from rig import IX, JOINTS, add, cross, dot, mul, norm, qc, qm, qr, rot, sub, unit  # noqa: E402

AGES = ("child", "adult")
F = ctypes.c_float


def done(what):
    print("ok:", what, flush=True)


# ---------------------------------------------------------------- the poses themselves
def poses_of(ids):
    """({(clip, joint, axis): degrees past the limit}, {(clip, limb): gap to the body, 1 = just touching})"""
    bodies = {a: rig.Body(a) for a in AGES}
    near, past = {}, {}
    for name in ids:
        c = poses.CLIPS[name]
        n = max(12, int(c.seconds * 30))
        for k in range(n + 1):
            t = c.seconds * k / n
            p = c.at(t)
            for j, lim in rig.LIMITS.items():
                for i, (v, (lo, hi)) in enumerate(zip(p[j], lim)):
                    past[name, j, i] = max(past.get((name, j, i), 0), lo - v, v - hi)
            for a, b in bodies.items():
                J, move, _ = bake.frame(c, t, [b])
                P = b.fk(J, move)
                # hands, elbows, knees and feet stay out of the trunk and the head; feet out of each other
                s = b.hip
                for q, r in (("Ankle_", .1), ("Leg_2_", .08), ("Wrist_", .1), ("Toe_", .08)):
                    for h in "LR":
                        for u, v, rr in (("Spine_1", "Neck", .07), ("Head", "Crown", .1)):
                            u_, v_ = P[u], P[v]
                            d = sub(v_, u_)
                            x = max(0, min(1, dot(sub(P[q + h], u_), d) / dot(d, d)))
                            gap = norm(sub(P[q + h], add(u_, mul(d, x)))) / s
                            near[name, q] = min(near.get((name, q), 9), gap / (r + rr))
                gap = norm(sub(P["Ankle_L"], P["Ankle_R"])) / s
                near[name, "feet"] = min(near.get((name, "feet"), 9), gap / .09)
        if c.loop:
            a, b = c.at(0), c.at(c.seconds)
            assert all(abs(x - y) < 1e-6 for j in a for x, y in zip(a[j], b[j])), f"{name} doesn't close"
    return past, near


def check_poses(pool):
    ids = [i for i, _, _ in bake.listed()]
    assert set(ids) == set(poses.CLIPS) and len(ids) == len(set(ids))
    past, near = {}, {}
    for a, b in pool.map(poses_of, [ids[k::8] for k in range(8)]):
        past.update(a), near.update(b)
    bad = {k: round(v, 1) for k, v in past.items() if v > .01}
    assert not bad, f"past the limits (degrees): {bad}"
    bad = sorted((round(v, 2), k) for k, v in near.items() if v < .95)
    assert not bad, f"through the body: {bad}"
    done(f"{len(ids)} clips: every joint within its limits, limbs clear of the body, loops close (both ages)")


# ---------------------------------------------------------------- the player
class Game:
    def __init__(self, lib):
        self.lib = lib
        self.clip = {}
        for name, _, _ in bake.listed():
            s, l, k = F(), ctypes.c_int(), ctypes.c_int()
            i = lib.t_clip(name.encode(), ctypes.byref(s), ctypes.byref(l), ctypes.byref(k))
            assert i >= 0 and l.value >= 0 and k.value >= 2, name
            self.clip[name] = (i, s.value, l.value)
        self.skel, self.made, self.fist = [], {}, {}
        for u, age in enumerate(AGES):
            d = json.loads((MOD / "tools" / "anim" / "link.json").read_text())[age]
            names = ["Root"] + [b for b in d if "rot" in d[b]]
            order = []
            def put(b):
                if b in order:
                    return
                if b != "Root":
                    put(d[b]["parent"])
                order.append(b)
            for b in names:
                put(b)
            bones = [(b, -1 if b == "Root" else order.index(d[b]["parent"]), unit(d[b]["rot"]) if b != "Root" else (0, 0, 0, 1), d[b]["pos"] if b != "Root" else (0, 0, 0)) for b in order]
            for i, (b, p, _, _) in enumerate(bones):
                lib.t_bone(u, i, b.encode(), p)
            self.skel.append((bones, {b: i for i, b in enumerate(order)}))
        self.root = self.matrix((0, 0, 0, 1), (0, 0, 0))

    @staticmethod
    def matrix(q, p):
        c = [qr(q, a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
        return [x for r in range(3) for x in (c[0][r], c[1][r], c[2][r], p[r])]

    def use(self, age, table=1):
        self.age = age
        self.bones, self.ix = self.skel[age]
        self.game_pose(0)
        self.lib.t_use(age, table)

    def game_pose(self, k):
        """What the game's own animation left in the skeleton this frame."""
        if (self.age, k) in self.made:
            self.theirs, m = self.made[self.age, k]
            return self.lib.t_local(self.age, m)
        m = []
        for i, (b, _, q, p) in enumerate(self.bones):
            wob = rot("x", 12 * math.sin(k * .1 + i)) if k else (0, 0, 0, 1)
            m += self.matrix(qm(q, wob), p)
        self.theirs = m
        self.made[self.age, k] = m, (F * len(m))(*m)
        self.lib.t_local(self.age, self.made[self.age, k][1])

    def step(self, clip, time, blend=.2, phase=0., dt=1 / 60, holds=1, fwd=(0, 0, 1), up=(0, 1, 0), strand=None, hand=0, game=0, calcs=1, apply=True, size=1., look=True):
        i = self.clip[clip][0] if clip else -1
        v = lambda a: (F * 3)(*a)
        at = phase + time / self.clip[clip][1] if clip else 0       # as the swing core does it: the place in the clip now, 0..1
        at = at % 1 if clip and self.clip[clip][2] else at
        if apply:
            self.lib.t_apply(F(dt), i, F(at if clip and self.clip[clip][2] else min(at, 1)), F(time), F(blend), 0, holds, v(fwd), v(up), int(strand is not None), hand, v(strand or (0, 0, 0)))
        self.game_pose(game)
        for b, m in self.fist.items():
            i = self.ix[b]
            local = (F * (len(self.bones) * 12))(*self.theirs)
            local[i * 12:i * 12 + 12] = m
            self.theirs = list(local)
        if self.fist:
            self.lib.t_local(self.age, (F * len(self.theirs))(*self.theirs))
        for _ in range(calcs):
            self.lib.t_calc(self.age, (F * 12)(*self.root), F(size))
        if not look:
            return self
        n = len(self.bones) * 12
        l, w = (F * n)(), (F * n)()
        self.lib.t_get(self.age, l, w)
        self.l, self.w = list(l), list(w)
        assert all(math.isfinite(x) for x in self.w), clip
        return self

    def at(self, b): return tuple(self.w[self.ix[b] * 12 + r * 4 + 3] for r in range(3))
    def axis(self, b, k): return tuple(self.w[self.ix[b] * 12 + r * 4 + k] for r in range(3))

    def settle(self, clip, time, **kw):
        for k in range(10):
            self.step(clip, time, dt=.1, look=k == 9, **kw)
        return self

    def quiet(self):
        for _ in range(6):
            self.step(None, 0, blend=.1, holds=0, dt=.1, look=False)


POINTS = ["Head", "Wrist_L", "Wrist_R", "Arm_2_L", "Arm_2_R", "Leg_2_L", "Leg_2_R", "Ankle_L", "Ankle_R", "Skl_Root"]


def check_playback_child(g): playback(g, 0)
def check_playback_adult(g): playback(g, 1)


def playback(g, only):
    worst = 0
    for age in (only,):
        g.use(age)
        body = rig.Body(AGES[age])
        both = [rig.Body(a) for a in AGES]
        for name, (_, seconds, loops) in g.clip.items():
            c = poses.CLIPS[name]
            n = max(2, round(seconds * c.rate))
            g.quiet()
            for k in (0, n // 3, n // 2, n - 1):
                t = seconds * k / n
                g.settle(name, t)
                J, move, _ = bake.frame(c, t, both)
                if c.upper:
                    continue
                P = body.fk(J, move)
                for b in POINTS:
                    worst = max(worst, norm(sub(P[b], g.at(b))))
                    assert norm(sub(P[b], g.at(b))) < .004, (AGES[age], name, t, b, P[b], g.at(b))
            # the bones in between really move like the clip, without jumps, also over the end of a loop
            dt = 1 / 120
            g.settle(name, 0)
            last, speed, top, jolt = None, None, 0, 0
            for k in range(int(seconds * (2 if loops else 1.1) / dt)):
                g.step(name, k * dt, dt=dt)
                now = [g.at(b) for b in POINTS]
                if last:
                    v = [mul(sub(a, b), 1 / dt / body.hip) for a, b in zip(now, last)]
                    top = max(top, max(map(norm, v)))
                    if speed:
                        jolt = max(jolt, max(norm(sub(a, b)) for a, b in zip(v, speed)))
                    speed = v
                last = now
            assert top < 40 and jolt < 7, f"{AGES[age]} {name}: fastest {top:.1f} hip heights / s, biggest jolt {jolt:.1f}"
    done(f"all clips play on the {AGES[only]} as drawn (off by at most {worst * 1000:.1f} mm), without jumps, loops included")


def check_blends(g):
    rnd = random.Random(7)
    names = list(g.clip)
    for age in (0, 1):
        g.use(age)
        hip = rig.Body(AGES[age]).hip
        g.quiet()
        last, clip, t, big = None, None, 0, 0
        for k in range(4000):
            if rnd.random() < .06:                          # often in the middle of the last fade; sometimes back to the game's own
                clip, t, blend, phase = rnd.choice(names + [None] * 8), 0, rnd.choice((.2, .3, .35, .5, .6)), rnd.random()
                phase = phase if clip and g.clip[clip][2] else 0
            if k == 0:
                blend = phase = 0
            g.step(clip, t, blend=blend, phase=phase, dt=1 / 60, holds=1)
            now = [g.at(b) for b in POINTS]
            if last:
                move = max(norm(sub(a, b)) for a, b in zip(now, last)) / hip
                big = max(big, move)
                assert move < .75, f"{AGES[age]}: {clip} at {t:.2f} jumps by {move:.2f} hip heights in a frame"
            last = now
            t += 1 / 60
        # the first frame of a new clip is where the last one was
        for a, b in (("a3", "r45"), ("r45", "fallinto"), ("m_fast", "castskid"), ("up2", "b1"), ("hang", "wall")):
            g.settle(a, .3)
            before = [g.at(x) for x in POINTS]
            g.step(b, 0, blend=.35, dt=1e-4)
            assert max(norm(sub(x, y)) for x, y in zip(before, (g.at(x) for x in POINTS))) / hip < .01, (a, b)
    done(f"cross-fades are continuous, also when they are cut short (biggest step {big:.2f} hip heights in 1/60 s)")


def check_tilt(g):
    for age in (0, 1):
        g.use(age)
        hip = rig.Body(AGES[age]).hip
        for yaw, pos in ((0, (0, 0, 0)), (130, (40, 3, -7))):
            g.root = g.matrix(rot("y", yaw), pos)
            for up, fwd in (((0, 1, 0), (0, 0, 1)), (unit((.3, .8, .5)), (1, 0, 0)), (unit((0, .2, 1)), (0, 0, 1)), (unit((-.6, -.2, .2)), (0, 0, -1))):
                g.quiet()
                g.settle("a3", 0, up=up, fwd=fwd)
                y = g.axis("Skl_Root", 1)
                pose = qr(rig.solve(poses.CLIPS["a3"].at(0))[0]["Skl_Root"], (0, 1, 0))
                side = unit(cross(up, fwd))
                ahead = cross(side, up)
                want = add(add(mul(side, pose[0]), mul(up, pose[1])), mul(ahead, pose[2]))
                assert dot(y, want) > .9995, (yaw, up, y, want)
                assert norm(sub(g.at("Skl_Root"), add(pos, (0, hip, 0)))) < .02, "leans about the hips"
        g.root = g.matrix((0, 0, 0, 1), (0, 0, 0))
    done("the body leans with fwd / up whichever way the actor faces")


def check_reach(g):
    """The body leans along the web in the game, so the strand is never far from his own up. The arm gives way for his head: with
    two hands both are held in front of his hat or forehead, so there it is well off the line."""
    rnd = random.Random(3)
    off, miss = {False: [], True: []}, []
    for age in (0, 1):
        g.use(age)
        hip = rig.Body(AGES[age]).hip
        for name in ("a1", "a2l", "a3", "a4r", "a5", "low", "gl2", "gr3", "up1", "b1", "b3l", "b5", "up2", "hang", "castskid"):
            for _ in range(12):
                both = name[0] == "b" or name in ("up2", "hang", "low", "gl2")      # the last two: only because the strand says so
                thrown = int(name in ("low", "gl2")) or (rnd.randint(0, 1) if both else 0)
                g.quiet()
                to = add((0, hip, 0), mul(unit((rnd.uniform(-.25, .25), 1, rnd.uniform(-.25, .25))), rnd.uniform(4, 40)))
                g.settle(name, .3, strand=to, hand=thrown)
                sh, el, wr = g.at("Arm_1_R"), g.at("Arm_2_R"), g.at("Wrist_R")
                off[both].append(math.degrees(math.acos(min(1, dot(unit(sub(wr, sh)), unit(sub(to, sh)))))))
                stretch = norm(sub(wr, sh)) / (norm(sub(el, sh)) + norm(sub(wr, el)))
                assert .75 < stretch <= 1.0001, (name, to, stretch)
                at = (F * 3)()
                for h in (0, 1):
                    assert g.lib.t_hand(h, at) and norm(sub(tuple(at), g.at("Wrist_" + "RL"[h]))) < .1 * hip
                    assert g.lib.t_elbow(h, at) and norm(sub(tuple(at), g.at("Arm_2_" + "RL"[h]))) < 1e-4
                if both:                                            # the left hand holds the same strand
                    d = sub(g.at("Wrist_L"), wr)
                    line = unit(sub(to, wr))
                    miss.append(norm(sub(d, mul(line, dot(d, line)))) / hip)
                    assert dot(d, line) < 0, (AGES[age], name, to)
    for v in (*off.values(), miss):
        v.sort()
    say = lambda v: f"{v[len(v) // 2]:.2f} / {v[-1]:.2f}"
    print(f"middle / worst: one hand off the strand's line by {say(off[False])} degrees, with two hands {say(off[True])}; the left hand beside the strand by {say(miss)} hip heights")
    assert off[False][len(off[False]) // 2] < 15 and off[False][-1] < 45 and off[True][len(off[True]) // 2] < 35 and miss[-1] < .4
    for age in (0, 1):
        g.use(age)
        hip = rig.Body(AGES[age]).hip
        # anywhere at all, also behind, below and right beside him: no broken elbow, no jump while it moves
        g.quiet()
        g.settle("a3", 0, strand=(0, 9, 0))
        last = None
        for k in range(1500):
            a = k * .012
            r = .35 + 5 * (1 + math.sin(k * .0071))
            to = (r * math.sin(a), hip + r * math.cos(a * 1.31), r * math.cos(a) * math.sin(a * 1.31))
            g.step("a3", 0, strand=to)
            p = [g.at(b) for b in ("Arm_1_R", "Arm_2_R", "Wrist_R")]
            bend = math.degrees(math.acos(max(-1, min(1, dot(unit(sub(p[1], p[0])), unit(sub(p[2], p[1])))))))
            assert bend < 165
            if last:
                assert norm(sub(p[2], last)) / hip < .45, (k, to, norm(sub(p[2], last)) / hip)
            last = p[2]
    done("the web arm follows the strand, the left hand holds the same one, and it lets go cleanly where he can't reach")


def check_head(g):
    """Wherever the strand goes, the hands stay out of his face, and get there without jumps."""
    near = [9, 9]
    for age in (0, 1):
        g.use(age)
        hip = rig.Body(AGES[age]).hip
        for name in ("a1", "a3", "a5", "b1", "b3", "b5", "hang"):
            g.quiet()
            last = None
            for k in range(500):
                a, b = k * .02, .75 * math.sin(k * .013)
                to = add((0, hip, 0), mul((math.sin(b) * math.sin(a), math.cos(b), math.sin(b) * math.cos(a)), 25))
                g.step(name, .5, strand=to)
                hands = [g.at("Wrist_R"), g.at("Wrist_L")]
                if k > 40:
                    c, up = g.at("Head"), g.axis("Head", 0)
                    n = g.at("Neck")
                    for w in hands[: 2 if name[0] in "bh" else 1]:
                        gap = norm(sub(w, add(c, mul(unit(sub(c, n)), .17 * hip)))) / hip
                        near[name[0] in "bh"] = min(near[name[0] in "bh"], gap)
                    assert max(norm(sub(x, y)) for x, y in zip(hands, last)) / hip < .12, (name, k)
                last = hands
    print("nearest wrist to the middle of the head, one hand / two hands:", [round(x, 2) for x in near])
    assert min(near) > .13
    done("the hands stay clear of the head for strands all around above him")


def check_new_strand(g):
    """Another strand while the arm is still on the last one, and the other hand joining in and leaving."""
    big = 0
    for age in (0, 1):
        g.use(age)
        hip = rig.Body(AGES[age]).hip
        for a, b, hand in (("a3", "a3", 0), ("a1", "b1", 1), ("b3", "a5", 0), ("b1", "b5", 0), ("hang", "up1", 0), ("a3", "a4", 1), ("low", "b2", 1), ("a2", "r0", 1)):
            g.quiet()
            g.settle(a, .3, strand=(6, 20, 5), hand=1 if a[0] == "b" else 0)
            last = [g.at("Wrist_R"), g.at("Wrist_L")]
            for k in range(60):
                g.step(b, k / 60, blend=.3, strand=None if b == "r0" else (-7, 20, 9), hand=hand)
                now = [g.at("Wrist_R"), g.at("Wrist_L")]
                step = max(norm(sub(x, y)) for x, y in zip(now, last)) / hip
                big = max(big, step)
                assert step < .3, (AGES[age], a, b, k, step)
                last = now
    done(f"the arms swing over to a new strand (biggest step {big:.2f} hip heights in 1/60 s)")


def check_landing(g):
    """Coming down: hips and knees give way, the feet stay on the floor, and he ends up in the game's own pose. Harder is deeper."""
    for age in (0, 1):
        g.use(age)
        hip = rig.Body(AGES[age]).hip
        g.quiet()
        for _ in range(30):
            g.step(None, 0, holds=0)
        stand, soles = g.at("Skl_Root")[1], [g.at("Ankle_" + s)[1] for s in "LR"]
        deep = []
        for speed in (3, 12):
            for slide in (None, "m_fast"):
                for k in range(40):
                    g.lib.t_say(0, F(speed))
                    g.step("fallloop", k / 60)
                last = None
                low = stand
                for k in range(90):
                    if not k:
                        g.lib.t_say(64, F(0))                       # WEB_EV_LAND
                    on = slide and k < 30
                    g.step(slide if on else None, k / 60 if on else 0, blend=.3 if on else .25, holds=int(bool(on)))
                    feet = [g.at("Ankle_" + s)[1] for s in "LR"]
                    if k > 9:
                        assert min(a - b for a, b in zip(feet, soles)) > -.06 * hip, (AGES[age], speed, slide, k, feet, soles)
                    if k > 15 and not slide:
                        assert max(abs(a - b) for a, b in zip(feet, soles)) < .05 * hip, (AGES[age], speed, k, feet, soles)
                    if last:
                        assert max(norm(sub(g.at(b), p)) for b, p in last.items()) < .16 * hip, (AGES[age], speed, slide, k)
                    last = {b: g.at(b) for b in ("Head", "Skl_Root", "Ankle_L", "Ankle_R", "Leg_2_L", "Leg_2_R")}
                    low = min(low, g.at("Skl_Root")[1])
                assert max(abs(a - b) for a, b in zip(g.l, g.theirs)) < 1e-5, "his own pose again"
                if not slide:
                    deep.append((stand - low) / hip)
        assert .03 < deep[0] < deep[1] < .3 and deep[1] > .1, deep
    print("hips sink by", [round(x, 2) for x in deep], "of their height, landing at 3 and 12 m/s")
    done("landing: the knees give way, the feet stay on the floor, and he stands up into the game's own pose")


def check_minimal(g):
    """Animations: Minimal. One upright, quiet pose whatever the swing asks for, the web in the right hand, and no jump into it, out of it
    or when the setting changes in mid swing."""
    rnd = random.Random(11)
    sway = lambda a, b: max(norm(sub(x, y)) for x, y in zip(a, b))
    names = [n for n in g.clip if n != "equip"]
    lean, turn, big, quick, off = 0, 0, 0, 0, []
    for age in (0, 1):
        g.use(age)
        hip = rig.Body(AGES[age]).hip
        parts = [b for b in POINTS if b != "Wrist_L"] + ["Wrist_L"]
        now = lambda: [g.at(b) for b in parts]
        g.lib.t_minimal(1)
        g.quiet()
        # the same pose for every clip, but for a breath
        first = None
        for name in names:
            g.settle(name, .3)
            first = first or now()
            assert sway(first, now()) < .08 * hip, (AGES[age], name, sway(first, now()) / hip)
        # putting them on is no performance
        g.quiet()
        for k in range(60):
            g.step("equip", k / 60, holds=0)
            assert max(abs(a - b) for a, b in zip(g.l, g.theirs)) < 1e-6, "no performance"
        # the arm finds the web wherever it is above him, only the right one
        for _ in range(60):
            to = add((0, hip, 0), mul(unit((rnd.uniform(-1, 1), rnd.uniform(.35, 1), rnd.uniform(-1, 1))), rnd.uniform(4, 40)))
            g.quiet()
            g.settle(rnd.choice(("a1", "b3", "up2", "hang", "low", "castskid")), .3, strand=to, hand=0)
            for _ in range(20):
                g.step("b2", .3, strand=to, dt=.1, look=False)
            g.step("b2", .3, strand=to)
            sh, wr = g.at("Arm_1_R"), g.at("Wrist_R")
            off.append(math.degrees(math.acos(min(1, dot(unit(sub(wr, sh)), unit(sub(to, sh)))))))
            assert g.at("Wrist_L")[1] < g.at("Arm_1_L")[1] - .3 * hip, "the other arm hangs down"
        # anything can happen: he never leans far, never turns fast, nothing jumps; the setting changes in the middle of it
        for changing in (False, True):
            g.lib.t_minimal(1)
            g.quiet()
            up = fwd = (0, 1, 0)
            clip, t, strand, last, style, since = None, 0, None, None, 1, 9
            for k in range(5000):
                if rnd.random() < .05 or not k:
                    clip, t = rnd.choice(names + [None] * 6 * changing), 0
                    strand = rnd.choice((None, unit((rnd.uniform(-1, 1), rnd.uniform(-.2, 1), rnd.uniform(-1, 1)))))
                    up, fwd = (unit([rnd.uniform(-1, 1) for _ in range(3)]) for _ in range(2)) if not changing else ((0, 1, 0), (0, 0, 1))
                if changing and rnd.random() < .03:
                    style = rnd.randint(0, 2)                        # 2: off, what main.c does then is to ask for nothing
                    since = 0
                    g.lib.t_minimal(int(style == 1))
                on = clip and style != 2
                g.step(clip if on else None, t if on else 0, blend=.3 if on else .25, holds=int(bool(on)), up=up, fwd=fwd, strand=mul(strand, 20) if strand and on else None)
                y = g.axis("Skl_Root", 1)
                if last:
                    move = sway(last[0], now()) / hip
                    if not changing:
                        lean = max(lean, math.degrees(math.acos(max(-1, min(1, y[1])))))
                        big = max(big, move)
                    elif since < 40 / 60:
                        quick = max(quick, move)
                last = now(), y
                t += 1 / 60
                since += 1 / 60
        # back at Full it is the clip again, exactly
        g.lib.t_minimal(0)
        g.quiet()
        g.settle("a4", .5)
        want = now()
        g.lib.t_minimal(1)
        g.settle("a4", .5)
        assert sway(want, now()) > .3 * hip
        g.lib.t_minimal(0)
        g.settle("a4", .5)
        assert sway(want, now()) < 1e-4, "Full again"
    # nobody is looked at, whoever is watching
    g.lib.t_minimal(1)
    g.lib.t_camera((F * 3)(4, 2, 0))
    g.quiet()
    g.settle("hang", 0)
    face = g.axis("Head", 1)
    for k in range(60 * 20):
        g.step("hang", k / 60, look=k % 20 == 0)
        assert dot(face, g.axis("Head", 1)) > .99, "he looks at the camera"
    off.sort()
    print(f"Minimal: leans at most {lean:.0f} degrees, biggest step in 1/60 s {big:.2f} hip heights, {quick:.2f} while the setting changes; arm off the web {off[len(off) // 2]:.1f} / {off[-1]:.1f} degrees, middle / worst")
    assert lean < 32 and big < .3 and quick < .45 and off[len(off) // 2] < 15 and off[-1] < 45
    done("Minimal: one upright pose for everything, one hand on the web, no performance, and no jump when the setting changes")


def check_leaves_the_game_alone(g):
    eq = lambda: max(abs(a - b) for a, b in zip(g.l, g.theirs)) < 1e-6
    for age in (0, 1):
        g.use(age)
        g.step(None, 0, holds=0, game=5)
        for k in range(60):
            g.step(None, 0, holds=0, game=k + 1)
        assert eq(), "nothing playing: his own animation, untouched"
        g.settle("a3", 0, game=9)
        assert not eq()
        one = list(g.w)
        g.step("a3", 0, game=9, calcs=3)
        assert max(abs(a - b) for a, b in zip(one, g.w)) < 1e-5, "working the matrices out again changes nothing"
        for k in range(40):
            g.step(None, 0, blend=.3, holds=0, game=9, calcs=2)
        assert eq(), "faded out"
        g.settle("equip", .4, game=9)
        for b in ("Skl_Root", "Waist", "Leg_1_L", "Leg_2_R", "Ankle_L"):
            i = g.ix[b] * 12
            assert max(abs(a - b) for a, b in zip(g.l[i:i + 12], g.theirs[i:i + 12])) < 1e-5, "putting them on leaves the legs walking"
        i = g.ix["Arm_1_R"] * 12
        assert max(abs(a - b) for a, b in zip(g.l[i:i + 12], g.theirs[i:i + 12])) > .1
        g.settle("a3", 0, game=9)
        for k in range(30):
            g.step("a3", 0, game=9, apply=False)
        assert eq(), "the mod is switched off: his own animation again"
        assert not g.lib.t_hand(0, (F * 3)()) and not g.lib.t_elbow(0, (F * 3)())
    done("the game's own pose is untouched without a clip, after a fade, when the mod stops, and in the legs while he puts them on")


def check_fingers(g):
    for age in (0, 1):
        g.use(age)
        g.quiet()
        for s in "LR":
            for f in "ABCDE":
                g.settle("wall", 0)                               # open hands
                rel = lambda: sub(g.at(f"Finger_{f}_3_{s}"), g.at("Wrist_" + s))
                palm = mul(g.axis("Wrist_" + s, 1), 1)
                a = rel()
                b_ = g.settle("b3", 0) and rel()
                assert norm(b_) < norm(a) * (1.02 if f == "A" else .97), (s, f, norm(a), norm(b_))
        # a fist the game made (a sword in it) is not opened by a clip with an open hand
        g.quiet()
        g.settle("a3", 0)
        fist = {b: g.l[g.ix[b] * 12:g.ix[b] * 12 + 12] for b in g.ix if b.startswith("Finger_") and b[7] != "A"}
        g.quiet()
        g.fist = fist
        g.settle("wall", 0)
        g.fist = {}
        for b, m in fist.items():
            if b.endswith("_R"):                                    # a3 has the right hand shut
                assert max(abs(x - y) for x, y in zip(g.l[g.ix[b] * 12:], m)) < 1e-4, b
    done("fingers close towards the palm on both hands, and a fist the game made stays shut")


def check_soft_failure(g):
    lib = g.lib
    name = ctypes.create_string_buffer(64)
    g.use(0, table=0)
    for k in range(310):
        g.step("a3", k / 60)
        if k < 299:
            assert lib.t_asked(name) == 0
    assert max(abs(a - b) for a, b in zip(g.l, g.theirs)) < 1e-6
    n = lib.t_asked(name)
    assert n == 1 and name.value == b"HookshotMove", (n, name.value)
    g.step("fallloop", 0)
    assert lib.t_asked(name) == 2 and name.value == b"Fall"
    done("an unknown function table is never touched; after five seconds the game's own animations take over")


class Console:
    """The same functions, built for the console's processor and run in Unicorn."""
    HEAP, STACK = 0x20000000, 0x30000000

    def __init__(self, elf):
        import struct
        from unicorn import UC_ARCH_ARM64, UC_MODE_ARM, Uc
        import unicorn.arm64_const as R
        sys.path.insert(0, str(REPO / "tests" / "kaegae"))
        import emu
        self.R, self.uc = R, Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.uc.reg_write(R.UC_ARM64_REG_CPACR_EL1, 0x300000)
        data = Path(elf).read_bytes()
        self.uc.mem_map(0x10000000, 0x1000000)
        self.uc.mem_map(self.HEAP, 0x200000)
        self.uc.mem_map(self.STACK, 0x100000)
        for at, seg, _ in emu.elf_segments(data):
            self.uc.mem_write(at, seg)
        out = subprocess.run(["llvm-nm", elf], check=True, capture_output=True, text=True).stdout
        self.sym = {p[2]: int(p[0], 16) for p in map(str.split, out.splitlines()) if len(p) == 3}
        self.pack = struct.pack
        self.strings = self.HEAP

    def __getattr__(self, name):
        at = self.sym[name]

        def call(*args):
            ints = floats = 0
            heap, back = self.HEAP + 0x1000, []
            for a in args:
                if isinstance(a, F):
                    self.uc.reg_write(self.R.UC_ARM64_REG_S0 + floats, int.from_bytes(bytes(a), "little"))
                    floats += 1
                    continue
                if isinstance(a, bytes):
                    a = ctypes.create_string_buffer(a)
                if isinstance(a, ctypes.Array):
                    self.uc.mem_write(heap, bytes(a))
                    back.append((heap, a))
                    a, heap = heap, heap + (ctypes.sizeof(a) + 15 & ~15)
                self.uc.reg_write(self.R.UC_ARM64_REG_X0 + ints, a & (1 << 64) - 1)
                ints += 1
            self.uc.reg_write(self.R.UC_ARM64_REG_SP, self.STACK + 0xF0000)
            self.uc.reg_write(self.R.UC_ARM64_REG_X30, self.STACK)
            self.uc.emu_start(at, self.STACK)
            for where, a in back:
                ctypes.memmove(a, bytes(self.uc.mem_read(where, ctypes.sizeof(a))), ctypes.sizeof(a))
            return self.uc.reg_read(self.R.UC_ARM64_REG_W0)
        return call


def check_console(g, elf):
    """The console's build gives the same pose as this PC's, frame by frame."""
    try:
        c = Console(elf)
    except ImportError:
        print("skipped: the console's build (needs Unicorn)")
        return
    c.t_init()
    h = Game.__new__(Game)
    h.__dict__.update(lib=c, clip=g.clip, skel=g.skel, made={}, fist={}, root=g.root)
    for u in (0, 1):
        for i, (b, p, _, _) in enumerate(g.skel[u][0]):
            c.t_bone(u, i, b.encode(), p)
    worst = frames = 0
    for age in (0, 1):
        g.use(age), h.use(age)
        for name in ("equip", "up1", "a1", "b4r", "r45", "fallinto", "m_leftt", None):
            for k in range(14):
                how = dict(blend=.3, dt=1 / 30, holds=int(name is not None), up=unit((.2, 1, .3)), game=k + 1, strand=(4, 18, 9) if name and name[0] in "uab" else None)
                a, b = g.step(name, k / 30, **how), h.step(name, k / 30, **how)
                worst = max(worst, max(abs(x - y) for x, y in zip(a.w, b.w)))
                frames += 1
    assert worst < 1e-3, worst
    done(f"the console's build in Unicorn gives the same pose as the PC's ({frames} frames, at most {worst:.1e} apart)")


def play(check, lib, *more):
    lib = ctypes.CDLL(lib)
    assert lib.t_init()
    g = Game(lib)
    check(g, *more)


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, ProcessPoolExecutor(8, max_tasks_per_child=1, mp_context=get_context("spawn")) as pool:
        out = Path(tmp) / ("anim.dll" if sys.platform == "win32" else "anim.so")
        subprocess.run(["clang", "-shared", "-O1", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-Wno-deprecated-declarations", *([] if sys.platform == "win32" else ["-fPIC", "-lm"]),
                        f"-I{REPO / 'api' / 'include'}", f"-I{MOD / 'src'}", str(Path(__file__).with_name("harness.c")), str(MOD / "src" / "clips_data.c"), "-o", str(out)], check=True)
        jobs = {c.__name__: pool.submit(play, c, str(out)) for c in (check_playback_child, check_playback_adult, check_blends, check_tilt, check_reach, check_head, check_new_strand, check_landing, check_minimal,
                                                                     check_leaves_the_game_alone, check_fingers, check_soft_failure)}
        bare = Path(tmp) / "anim.elf"
        aarch = ["clang", "--target=aarch64-none-elf", "-O2", "-std=gnu11", "-ffreestanding", "-fno-builtin", "-fno-jump-tables", "-fno-stack-protector", "-march=armv8-a", "-DBARE", "-w",
                 f"-I{REPO / 'api' / 'include'}", f"-I{MOD / 'src'}", "-c"]
        objects = []
        for src in (Path(__file__).with_name("harness.c"), MOD / "src" / "clips_data.c"):
            objects.append(str(Path(tmp) / (src.stem + ".o")))
            subprocess.run([*aarch, str(src), "-o", objects[-1]], check=True)
        subprocess.run([shutil.which("ld.lld"), "--image-base=0x10000000", "--no-dynamic-linker", "-e", "t_init", *objects, "-o", str(bare)], check=True)
        jobs["check_console"] = pool.submit(play, check_console, str(out), str(bare))
        failed = []
        for name, job in {**jobs, "check_poses": None}.items():
            try:
                job.result() if job else check_poses(pool)
            except Exception as e:
                failed.append(name)
                print(f"FAILED: {name}: {type(e).__name__}: {str(e)[:1500]}")
        if failed:
            sys.exit(1)
    print("all animation tests passed")


if __name__ == "__main__":
    main()
