# SPDX-License-Identifier: GPL-3.0-only
"""Numbers for how good the animations are, child and adult, always taken the same way, so two versions can be compared.

    python measure.py <romfs folder> <work folder> [--src <another src folder>] [--name before] [--minimal]

Prints a table and writes <work folder>/numbers-<name>.json. What it looks at:
  strands   the clips and random strands of tests/web-shooters-anim (within a quarter of his own up): shoulder to wrist against shoulder to anchor
  flights   look_fly.c's ten flights with the mod's own swing.c, 60 frames a second: the same angle, turns from one frame to the next, joints, contact
  clips     every clip on its own at eight moments: joints, contact
Turns: `turn` is how far a bone turns in one frame, `kick` how much that changes from one frame to the next (a snap; a fast somersault has none).
Joints: worked out from the finished bones, so after blending and reaching. The ranges are ours, a healthy person's with some room.
Contact: points of hands and forearms (boots) under the surface of the head, body, thighs, other arm or shield, by the nearest point there.
Eyes: how much of them has a hand or forearm in front, seen from straight ahead of the face."""
import argparse
import ctypes
import json
import math
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import look
import rig
from look import AGES, CLIPS, NAMES, F, fp, matq, qconj, qmul, two_hands
from rig import IX, JOINTS, PARENT

RANGE = {"elbow": (-3, 150), "elbow sideways": (0, 15), "arm across": (0, 50), "arm behind": (0, 65), "arm twist": (-100, 100), "wrist": (0, 75), "forearm turn": (0, 155), "knee": (-3, 150), "knee sideways": (0, 12),
         "hip back": (0, 45), "hip forward": (0, 130), "hip apart": (0, 65), "neck": (0, 80), "back": (0, 80)}
STRAND_CLIPS = ("a1", "a2l", "a3", "a4r", "a5", "low", "gl2", "gr3", "up1", "b1", "b3l", "b5", "up2", "hang", "castskid")
TOUCH = .02                                                 # hip heights; less is cloth and rounding


def angle(a, b):
    return math.degrees(math.acos(min(1, max(-1, float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))))))


def turned(a, b):
    """degrees between turns, along the last axis"""
    return np.degrees(2 * np.arccos(np.clip(np.abs((a * b).sum(-1)), 0, 1)))


class Meter:
    def __init__(self, link):
        self.l, self.b = link, rig.Body(link.age)
        self.bones = [link.ix[j] for j in JOINTS]
        self.A, self.B = np.array(self.b.A), np.array(self.b.B)
        above = {}
        for i, n in enumerate(link.names):
            above[i] = [n] + (above[link.parent[i]] if link.parent[i] >= 0 else [])
        self.group, self.meshes = {}, []

        def part(m, i):
            if m["place"]:
                return m["place"] if m["place"] in ("shield", "sword") else None
            n, up = link.names[i], above[i]
            for s in "LR":
                if "Arm_2_" + s in up:
                    return "arm_" + s
                if "Leg_2_" + s in up:
                    return "shin_" + s
                if "Leg_1_" + s in up:
                    return "thigh_" + s
                if "Arm_1_" + s in up:
                    return None
            if "Head" in up:
                return None if n.startswith(("Ph_Cap_", "Ph_Hat", "Ph_Ear", "Ph_Feather", "Teeth", "Tongue")) else "eyes" if "Eyeball" in n else "head"
            return "body" if n.startswith(("Spine", "Clavicle", "Waist", "Neck", "Ph_Shlder", "Ph_Clavicle")) else None
        for m in link.meshes:
            slots, w = m["model"]["slots"], m["weight"]
            top = np.take_along_axis(m["index"], w.argmax(1)[:, None], 1)[:, 0]
            owner = np.where(top < 0, m["bone"], slots[np.maximum(top, 0)] if len(slots) else m["bone"])
            names = np.array([part(m, i) or "" for i in owner])
            keep = np.zeros(len(top), bool)
            keep[np.unique(m["t"][min(1, len(m["t"]) - 1)])] = True
            if "Hair" in m["name"]:
                keep &= np.arange(len(top)) % 4 == 0
            keep &= names != ""
            if keep.any():
                self.meshes.append({**m, "p": np.ascontiguousarray(m["p"][keep]), "n": np.ascontiguousarray(m["n"][keep]), "index": m["index"][keep], "weight": np.ascontiguousarray(m["weight"][keep]), "names": names[keep]})
        self.names = np.concatenate([m["names"] for m in self.meshes])

    def under(self, p, q, n):
        p = p[((p > q.min(0)) & (p < q.max(0))).all(1)]                      # what is outside its box isn't in it
        if not len(p):
            return np.zeros(1)
        near = ((q > p.min(0) - .12 * self.l.hip) & (q < p.max(0) + .12 * self.l.hip)).all(1)
        if not near.any():
            return np.zeros(1)
        q, n, deep = q[near], n[near], np.zeros(len(p), "f4")
        p, q, n = (np.ascontiguousarray(a, "f4") for a in (p, q, n))
        self.l.lib.inside(len(p), fp(p), len(q), fp(q), fp(n), F(.12 * self.l.hip), fp(deep))
        return deep / self.l.hip

    def contact(self, W):
        W = self.l.finish(W)
        whole, self.l.meshes = self.l.meshes, self.meshes
        try:
            s = self.l.skinned(W)
        finally:
            self.l.meshes = whole
        P, N = np.concatenate([x[1] for x in s]), np.concatenate([x[2] for x in s])
        N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        g = {k: (P[self.names == k], N[self.names == k]) for k in set(self.names)}
        r = {}
        for h, o in ("LR", "RL"):
            for k, what in (("head", "hand in the head"), ("body", "hand in the body"), ("thigh_L", "hand in a leg"), ("thigh_R", "hand in a leg"), ("shin_L", "hand in a leg"), ("shin_R", "hand in a leg"), ("shield", "hand in the shield"), ("arm_" + o, "arm in arm")):
                r[what] = max(r.get(what, 0), float(self.under(g["arm_" + h][0], *g[k]).max()))
            r["leg in leg"] = max(r.get("leg in leg", 0), float(self.under(g["shin_" + h][0], *g["shin_" + o]).max()))
        head = matq(W[self.l.ix["Head"]])
        q = qmul(head, qconj(self.B[IX["Head"]]))                             # x his left, y up, z ahead
        axes = look.qmat(q).T
        eyes, arms = g["eyes"][0] @ axes.T, np.concatenate([g["arm_L"][0], g["arm_R"][0]]) @ axes.T
        arms = arms[arms[:, 2] > eyes[:, 2].min()]
        near = np.linalg.norm(eyes[:, None, :2] - arms[None, :, :2], axis=2).min(1) < .035 * self.l.hip if len(arms) else np.zeros(1)
        return r, float(near.mean())

    def head_in_gear(self, W):
        """how deep hair, face or the brim of the hat is in the shield or sword, hip heights (the hat's tail is cloth, the game moves that)"""
        whole, self.l.meshes = self.l.meshes, self.meshes
        try:
            s = self.l.skinned(self.l.finish(W))
        finally:
            self.l.meshes = whole
        P, N = np.concatenate([x[1] for x in s]), np.concatenate([x[2] for x in s])
        N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        head = self.names == "head"
        return max([float(self.under(P[g], P[head], N[head]).max()) for g in (self.names == "shield", self.names == "sword") if g.any()], default=0)

    def joints(self, W):
        q = matq(W[self.bones])
        up = matq(W[self.l.ix["Root"]])
        J = np.array([qmul(qconj(self.A[i]), qmul(qmul(qconj(q[PARENT[i]] if PARENT[i] >= 0 else up), q[i]), qconj(self.B[i]))) for i in range(len(JOINTS))])
        r = {}

        def most(k, v):
            lo, hi = RANGE[k]
            if k not in r or max(v - hi, lo - v) > max(r[k] - hi, lo - r[k]):
                r[k] = v
        for s, x in (("L", 1), ("R", -1)):
            e = np.array(rig.qr(J[IX["Arm_2_" + s]], (x, 0, 0)))              # where the forearm points, seen from the upper arm
            most("elbow", math.degrees(math.atan2(e[2], e[0] * x)))
            most("elbow sideways", abs(math.degrees(math.asin(np.clip(e[1], -1, 1)))))
            arm = qmul(J[IX["Clavicle_" + s]], J[IX["Arm_1_" + s]])
            d = np.array(rig.qr(arm, (x, 0, 0)))                             # the upper arm, seen from the chest
            if d[1] < .8:                                                    # straight up there is no across or behind
                most("arm across", math.degrees(math.asin(np.clip(-d[0] * x, 0, 1))))
                most("arm behind", math.degrees(math.asin(np.clip(-d[2], 0, 1))))
            t = math.degrees(2 * math.atan2(arm[0] * x, arm[3]))
            most("arm twist", (t + 180) % 360 - 180)
            w = J[IX["Wrist_" + s]]
            most("wrist", math.degrees(2 * math.acos(min(1, math.hypot(w[0], w[3])))))      # without the turn about the forearm
            most("forearm turn", math.degrees(2 * math.atan2(abs(w[0]), abs(w[3]))))
            k = np.array(rig.qr(J[IX["Leg_2_" + s]], (0, -1, 0)))
            most("knee", math.degrees(math.atan2(-k[2], -k[1])))
            most("knee sideways", abs(math.degrees(math.asin(np.clip(k[0], -1, 1)))))
            f = np.array(rig.qr(qmul(J[IX["Waist"]], J[IX["Leg_1_" + s]]), (0, -1, 0)))
            most("hip forward" if f[2] > 0 else "hip back", abs(math.degrees(math.atan2(f[2], -f[1]))) if abs(f[0]) < .9 else 0)
            most("hip apart", math.degrees(math.asin(np.clip(f[0] * x, 0, 1))))
        one = np.array([0, 0, 0, 1.])
        most("neck", float(turned(qmul(J[IX["Neck"]], J[IX["Head"]]), one)))
        most("back", float(turned(qmul(J[IX["Spine_1"]], J[IX["Spine_2"]]), one)))
        return r


def spread(v):
    """median, 95th percentile, worst and where that was, from [(value, where)]"""
    if not v:
        return None
    x = np.array([a for a, _ in v])
    return [round(float(np.median(x)), 1), round(float(np.percentile(x, 95)), 1), round(float(x.max()), 1), v[int(x.argmax())][1]]


def strands(link):
    rnd, off = random.Random(3), {1: [], 2: []}
    ix = link.ix
    for _ in range(2 if link.age == "adult" else 1):                        # the test does the child first, with the same dice
        off = {1: [], 2: []}
        for name in STRAND_CLIPS:
            for _ in range(12):
                both = name[0] == "b" or name in ("up2", "hang", "low", "gl2")
                thrown = int(name in ("low", "gl2")) or (rnd.randint(0, 1) if both else 0)
                d = np.array([rnd.uniform(-.25, .25), 1, rnd.uniform(-.25, .25)])
                to = np.array([0, link.hip, 0]) + d / np.linalg.norm(d) * rnd.uniform(4, 40)
                W = link.settle(name, .3, web=to, hand=thrown)
                s = W[ix["Arm_1_R"], :, 3]
                off[2 if both else 1].append((angle(W[ix["Wrist_R"], :, 3] - s, to - s), name))
    return {"one hand": spread(off[1]), "two hands": spread(off[2])}


def flight(link, meter, which):
    ix, bones = link.ix, [link.ix[j] for j in JOINTS]
    off, left, turn, kick, body, bodykick, joints, touch, eyes = {1: [], 2: []}, [], {}, {}, [], [], {}, {}, []
    frames = link.flight(which)
    looks, look_glance = [], link.lib.look_glance
    look_glance.restype = F
    worlds = link.play(frames, lambda: looks.append(look_glance()))
    q = np.array([matq(W[bones]) for W in worlds])                        # frames x joints
    local = q.copy()
    for j, p in enumerate(PARENT):
        if p >= 0:
            local[:, j] = qmul(qconj(q[:, p]), q[:, j])
    held = 0
    for k, (W, (_, f)) in enumerate(zip(worlds, frames)):
        at = f"{f['clip']}, flight {which} at {k / 60:.2f} s"
        held = held + 1 if f["web"] is not None and f["clip"] else 0
        if held > 20:                                                    # the hand has had time to get there
            s = W[ix["Arm_1_R"], :, 3]
            both = f["hand"] == 1 or two_hands(f["clip"])               # with --minimal never
            off[2 if both else 1].append((angle(W[ix["Wrist_R"], :, 3] - s, f["web"] - s), at))
            if both:
                r = W[ix["Finger_C_1_R"], :, 3]
                line = (f["web"] - r) / np.linalg.norm(f["web"] - r)
                d = W[ix["Finger_C_1_L"], :, 3] - r
                left.append((float(np.linalg.norm(d - line * (d @ line)) / link.hip * 100), at))
        if k > 1 and all(frames[i][1]["clip"] for i in (k, k - 1, k - 2)):
            def move(a):
                w1, w0 = qmul(a[k], qconj(a[k - 1])), qmul(a[k - 1], qconj(a[k - 2]))
                return turned(a[k], a[k - 1]), turned(w1, w0)
            was = frames[k - 1][1]["clip"]
            there = at if was == f["clip"] else f"{was} to " + at
            if all(frames[i][1]["holds"] for i in (k, k - 1, k - 2)):
                t, s_ = move(q[:, 0])
                body.append((float(t), there)), bodykick.append((float(s_), there))
            t, s_ = move(local)
            for j in range(1, len(JOINTS)):
                turn.setdefault(JOINTS[j], []).append((float(t[j]), there)), kick.setdefault(JOINTS[j], []).append((float(s_[j]), there))
        if f["clip"] and k % 3 == 0:
            for n, v in meter.joints(W).items():
                joints.setdefault(n, []).append((v, at))
        if f["clip"] and k % 8 == 0:
            r, e = meter.contact(W)
            for n, v in r.items():
                touch.setdefault(n, []).append((v, at))
            if f["web"] is not None and (f["hand"] == 1 or two_hands(f["clip"])):
                eyes.append((e * 100, at))
    glance, start = [], None
    for k, v in enumerate(looks + [0]):
        if v > .05 and start is None:
            start = k
        elif v <= .05 and start is not None:
            glance.append((round(max(looks[start:k]), 2), f"{frames[start][1]['clip']}, flight {which} at {start / 60:.2f} s, {(k - start) / 60:.2f} s long"))
            start = None
    return {"glance": glance, "seconds": [(len(frames) / 60, "")], "one hand": off[1], "two hands": off[2], "left": left, "body turn": body, "body kick": bodykick, "eyes": eyes, "turn": turn, "kick": kick, "joints": joints, "touch": touch}


def glances(link, meter):
    """The look at the camera from eight sides, one hand on the web and hanging: is his head or hair in the shield or sword, is the neck all right."""
    r = {}
    for clip in ("a5", "hang"):
        before = 0
        for a in (None, *range(0, 360, 45)):                                # None: the same moments without a camera, so without the look
            web = np.array([0, link.hip * 12, 0])
            link.settle(clip, 0, web=web, hand=int(two_hands(clip)))
            if a is not None:
                link.lib.look_camera(F(math.sin(math.radians(a)) * 4), F(2.2), F(math.cos(math.radians(a)) * 4))
            most, face, neck = 0, 180, 0
            for k in range(130):
                W = link.step(link.out(clip, k / 60, web=web, hand=int(two_hands(clip))))
                if k % 10 == 0:
                    v = meter.head_in_gear(W)
                    most = max(most, v)
                    if a is None:
                        continue
                    neck = max(neck, meter.joints(W)["neck"])
                    ahead = np.array(rig.qr(qmul(matq(W[link.ix["Head"]]), qconj(meter.B[IX["Head"]])), (0, 0, 1)))
                    to = np.array([math.sin(math.radians(a)) * 4, 2.2, math.cos(math.radians(a)) * 4]) - W[link.ix["Head"], :, 3]
                    face = min(face, angle(ahead, to))
            if a is None:
                before = most
                continue
            r[f"{clip} camera at {a}"] = [round(before * link.hip * 100, 1), round(most * link.hip * 100, 1), round(neck), round(face)]
    return r


def joined(parts, k):
    if isinstance(parts[0][k], list):
        return [x for p in parts for x in p[k]]
    return {n: [x for p in parts for x in p[k].get(n, [])] for n in dict.fromkeys(n for p in parts for n in p[k])}


def flights(parts):
    r = {k: joined(parts, k) for k in parts[0]}
    return dict(glance=r["glance"], seconds=sum(x for x, _ in r["seconds"]), off={k: spread(r[k]) for k in ("one hand", "two hands")}, left=spread(r["left"]), body=dict(turn=spread(r["body turn"]), kick=spread(r["body kick"])), turn={k: spread(v) for k, v in r["turn"].items()},
                kick={k: spread(v) for k, v in r["kick"].items()}, joints=ranges(r["joints"]), touch=touches(r["touch"]), eyes=spread(r["eyes"]))


def ranges(joints):
    r = {}
    for k, v in joints.items():
        lo, hi = RANGE[k]
        over = [(max(x - hi, lo - x, 0), at) for x, at in v]
        worst = max(range(len(v)), key=lambda i: max(v[i][0] - hi, lo - v[i][0]))
        r[k] = dict(worst=round(v[worst][0]), at=v[worst][1], out=round(100 * sum(o > 0 for o, _ in over) / len(over), 1), clips=sorted({a.split(",")[0] for o, a in over if o > 0}))
    return r


def touches(touch):
    r = {}
    for k, v in touch.items():
        deep = max(v)
        r[k] = dict(deep=round(deep[0], 3), at=deep[1], out=round(100 * sum(x > TOUCH for x, _ in v) / len(v), 1), clips=sorted({a.split(",")[0] for x, a in v if x > TOUCH}))
    return r


def clips(link, meter, some):
    joints, touch, eyes = {}, {}, {}
    for name, seconds, _ in some:
        for k in range(8):
            W, _ = look.still(link, name, seconds * k / 8)
            at = f"{name}, {seconds * k / 8:.2f} s"
            for n, v in meter.joints(W).items():
                joints.setdefault(n, []).append((v, at))
            r, e = meter.contact(W)
            for n, v in r.items():
                touch.setdefault(n, []).append((v, at))
            eyes.setdefault(name, []).append(e * 100)
    return {"joints": joints, "touch": touch, "eyes": eyes}


def all_clips(parts):
    r = {k: joined(parts, k) for k in parts[0]}
    return dict(joints=ranges(r["joints"]), touch=touches(r["touch"]), eyes={k: round(float(np.mean(v))) for k, v in r["eyes"].items() if max(v) > 5})


def job(j):
    romfs, work, age, lib, what = j
    link = look.Link(romfs, work, age, ctypes.CDLL(lib))
    if what == "strands":
        return age, what, strands(link)
    meter = Meter(link)
    if what == "glance":
        return age, what, glances(link, meter)
    if what == "rest":
        return age, what, meter.contact(link.rest)[0]
    return age, what, clips(link, meter, CLIPS[int(what[1])::4]) if str(what)[0] == "c" else flight(link, meter, what)


def table(r):
    s = lambda v, u="": f"{v[0]:g} / {v[1]:g} / {v[2]:g}{u} ({v[3]})" if v else "-"      # noqa: E731
    print("median / 95 % / worst (where)")
    for n, k in (("strands, one hand off the line", ("strands", "one hand")), ("strands, two hands", ("strands", "two hands")), ("flights, one hand off the line", ("flights", "off", "one hand")), ("flights, two hands", ("flights", "off", "two hands")),
                 ("flights, left fist beside the web, % of hip height", ("flights", "left")), ("flights, eyes covered, two hands on the web, %", ("flights", "eyes")), ("body turn per frame", ("flights", "body", "turn")), ("body kick per frame", ("flights", "body", "kick"))):
        for age in AGES:
            v = r[age]
            for q in k:
                v = v[q]
            print(f"  {n:52} {age:6} {s(v)}")
    for age in AGES:
        f = r[age]["flights"]
        print(f"looks at the camera, {age}: {len(f['glance'])} in {f['seconds']:.0f} s of flights; " + "; ".join(f"{v:g} in {at}" for v, at in f["glance"]))
        print("  head or hair in shield or sword without / with the look, cm; neck, degrees; face off the camera at best, degrees: " + "; ".join(f"{k}: {v[0]:g} / {v[1]:g}, {v[2]}, {v[3]}" for k, v in r[age]["glance"].items()))
    for what in ("turn", "kick"):
        print(f"joints, {what} per frame, worst first")
        for age in AGES:
            for k, v in sorted(r[age]["flights"][what].items(), key=lambda e: -e[1][2])[:8]:
                print(f"  {age:6} {k:12} {s(v)}")
    for part in ("flights", "clips"):
        print(f"{part}: joints beyond the range")
        for age in AGES:
            for k, v in r[age][part]["joints"].items():
                if v["out"]:
                    print(f"  {age:6} {k:15} {v['worst']:4} (allowed {RANGE[k][0]} to {RANGE[k][1]}), {v['out']} % of the time, worst in {v['at']}; {' '.join(v['clips'][:14])}")
        print(f"{part}: contact deeper than {TOUCH:g} hip heights")
        for age in AGES:
            cm = r[age]["hip"] * 100
            for k, v in r[age][part]["touch"].items():
                if v["out"]:
                    print(f"  {age:6} {k:20} {v['deep'] * cm:4.1f} cm, {v['out']} % of the time, worst in {v['at']}; {' '.join(v['clips'][:14])}")
    print("eyes covered in the clips, mean %")
    for age in AGES:
        print(f"  {age:6} " + " ".join(f"{k}:{r[age]['clips']['eyes'][k]}" for k in NAMES if k in r[age]["clips"]["eyes"]))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("romfs"), p.add_argument("work"), p.add_argument("--src", default=str(look.MOD / "src")), p.add_argument("--name", default="now"), p.add_argument("--minimal", action="store_true")
    a = p.parse_args()
    look.minimal(a.minimal)
    folder = Path(a.work) / ("cache-" + a.name)
    look.build(folder, a.src)
    lib = str(folder / ("look.dll" if sys.platform == "win32" else "look.so"))
    r = {}
    for age in AGES:
        r[age] = dict(hip=look.Link(a.romfs, a.work, age, ctypes.CDLL(lib)).hip)
    with ProcessPoolExecutor(max(2, (os.cpu_count() or 4) - 4), max_tasks_per_child=1) as pool:
        for age, what, v in pool.map(job, [(a.romfs, a.work, age, lib, what) for what in ("c0", "c1", "c2", "c3", *range(10), "strands", "rest", "glance") for age in AGES]):
            r[age][what] = v
    for age in AGES:
        r[age]["flights"] = flights([r[age].pop(k) for k in range(10)])
        r[age]["clips"] = all_clips([r[age].pop(f"c{k}") for k in range(4)])
    Path(a.work, f"numbers-{a.name}.json").write_text(json.dumps(r, indent=1))
    table(r)


if __name__ == "__main__":
    main()
