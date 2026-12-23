# SPDX-License-Identifier: GPL-3.0-only
"""The generic body the poses are written for, and how it maps to Link.

Axes in the body's own frame: x = his left, y = up (along the web while he swings), z = forward. The rest pose is a T: arms out to
the sides, palms down, legs straight down. A pose is a turn per joint, measured from the T pose, relative to the parent joint.

Joint angles (degrees) a pose can set; what isn't set keeps the value in DEFAULT:
  root  (pitch, yaw, roll)     the whole body about the hips: + pitch = forward, + yaw = to his left, + roll = to his right
  move  (x, y, z)              the hips' offset, in hip heights
  spine, head, waist           (pitch, yaw, roll), the same signs; spine and head are shared out over two bones each
  aL aR (up, out, elbow, swivel)  up: 0 hanging, 90 level, 180 overhead; out: 0 in front, 90 to the side, 180 behind
  wL wR (bend, turn)           wrist: + bend = palm towards the forearm
  gL gR (fingers)              0 open, 1 fist
  lL lR (lift, out, knee, toe, twist)  lift: + = thigh forward, - = back; out: away from the other leg; toe: + = pointed
"""
import json
import math
from pathlib import Path

JOINTS = ["Skl_Root", "Spine_1", "Spine_2", "Neck", "Head", "Waist", "Clavicle_L", "Clavicle_R", "Arm_1_L", "Arm_1_R", "Arm_2_L", "Arm_2_R",
          "Wrist_L", "Wrist_R", "Leg_1_L", "Leg_1_R", "Leg_2_L", "Leg_2_R", "Ankle_L", "Ankle_R"]
PARENT = [-1, 0, 1, 2, 3, 0, 2, 2, 6, 7, 8, 9, 10, 11, 5, 5, 14, 15, 16, 17]
FINGERS = [f"Finger_{f}_{k}_{h}" for h in "LR" for f in "ABCDE" for k in (1, 2, 3)]
IX = {b: i for i, b in enumerate(JOINTS)}
DEFAULT = dict(root=(0, 0, 0), move=(0, 0, 0), spine=(0, 0, 0), head=(0, 0, 0), waist=(0, 0, 0), aL=(12, 80, 15, 0), aR=(12, 80, 15, 0), wL=(0, 0), wR=(0, 0),
               gL=(.35,), gR=(.35,), lL=(0, 4, 5, 10, 5), lR=(0, 4, 5, 10, 5))
# What a body can do. Checked for every frame of every clip.
LIMITS = dict(spine=((-45, 75), (-50, 50), (-40, 40)), head=((-50, 50), (-75, 75), (-35, 35)), waist=((-40, 40), (-40, 40), (-30, 30)),
              aL=((-5, 182), (-45, 190), (0, 145), (-80, 80)), wL=((-60, 70), (-80, 80)), gL=((0, 1),),
              lL=((-45, 125), (-25, 60), (0, 145), (-25, 65), (-40, 45)))
for k in ("a", "w", "g", "l"):
    LIMITS[k + "R"] = LIMITS[k + "L"]


# ---- quaternions (x, y, z, w) and vectors ----
def qm(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def qc(q): return (-q[0], -q[1], -q[2], q[3])
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def add(a, b): return tuple(x + y for x, y in zip(a, b))
def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def mul(a, k): return tuple(x * k for x in a)
def norm(a): return math.sqrt(dot(a, a))
def unit(a): return mul(a, 1 / norm(a))


def qr(q, v):
    t = mul(cross(q[:3], v), 2)
    return add(add(v, mul(t, q[3])), cross(q[:3], t))


def rot(axis, deg):
    a = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}.get(axis) or unit(axis)
    s = math.sin(math.radians(deg) / 2)
    return (a[0] * s, a[1] * s, a[2] * s, math.cos(math.radians(deg) / 2))


def between(a, b):
    a, b = unit(a), unit(b)
    return unit((*cross(a, b), 1 + dot(a, b)))


def mirror(q): return (q[0], -q[1], -q[2], q[3])
def pyr(p, f=1.0): return qm(rot("y", p[1] * f), qm(rot("x", p[0] * f), rot("z", p[2] * f)))
def angle(a, b): return math.degrees(2 * math.acos(min(1, abs(dot(a, b)))))


# ---- a pose -> one turn per joint ----
def solve(pose):
    """({joint: turn}, hips' offset, (fingers left, right))"""
    p = {**DEFAULT, **pose}
    J = {"Skl_Root": pyr(p["root"]), "Spine_1": pyr(p["spine"], .45), "Spine_2": pyr(p["spine"], .55),
         "Neck": pyr(p["head"], .4), "Head": pyr(p["head"], .6), "Waist": pyr(p["waist"])}
    for s in "LR":
        flip = mirror if s == "R" else (lambda q: q)       # everything is written for the left side
        up, out, elbow, swivel = p["a" + s]
        o, u = math.radians(out), math.radians(up)
        d = (math.sin(u) * math.sin(o), -math.cos(u), math.sin(u) * math.cos(o))
        arm = qm(rot(d, swivel), qm(rot((-math.cos(o), 0, math.sin(o)), up), rot("z", -90)))
        clav = rot("z", max(0, min(26, (up - 55) * .28)))
        J["Clavicle_" + s], J["Arm_1_" + s] = flip(clav), flip(qm(qc(clav), arm))
        J["Arm_2_" + s] = flip(rot("y", -elbow))
        bend, turn = p["w" + s]
        J["Wrist_" + s] = flip(qm(rot("x", turn), rot("z", -bend)))
        lift, aside, knee, toe, twist = p["l" + s]
        J["Leg_1_" + s] = flip(qm(rot("z", aside), qm(rot("x", -lift), rot("y", twist))))
        J["Leg_2_" + s], J["Ankle_" + s] = rot("x", knee), rot("x", toe)
    return J, p["move"], (p["gL"][0], p["gR"][0])


# ---- Link ----
class Body:
    """One of Link's skeletons (link.json: rest turns and offsets of the 20 bones, model units)."""

    def __init__(self, name):
        d = json.loads((Path(__file__).parent / "link.json").read_text())[name]
        self.off = [tuple(d[b]["pos"]) for b in JOINTS]
        self.local = [unit(d[b]["rot"]) for b in JOINTS]
        self.extra = {k: (v["parent"], tuple(v["pos"])) for k, v in d.items() if k in ("Toe_L", "Toe_R", "Crown", "Hand_L", "Hand_R")}
        W = []
        for i, q in enumerate(self.local):
            W.append(q if PARENT[i] < 0 else qm(W[PARENT[i]], q))
        self.rest = W
        self.hip = self.off[0][1]
        # his own rest pose isn't a perfect T: how far each limb has to turn to get there
        aim = {}
        for s, x in (("L", 1), ("R", -1)):
            for b, c, d_ in (("Arm_1_", "Arm_2_", (x, 0, 0)), ("Arm_2_", "Wrist_", (x, 0, 0)), ("Leg_1_", "Leg_2_", (0, -1, 0)), ("Leg_2_", "Ankle_", (0, -1, 0))):
                aim[b + s] = between(qr(W[IX[b + s]], self.off[IX[c + s]]), d_)
            aim["Wrist_" + s] = aim["Arm_2_" + s]
        T = [qm(aim.get(b, (0, 0, 0, 1)), W[i]) for i, b in enumerate(JOINTS)]
        # local turn = A * J * B
        self.A = [(0, 0, 0, 1) if PARENT[i] < 0 else qc(T[PARENT[i]]) for i in range(len(JOINTS))]
        self.B = T
        F = {"Wrist_L": T[IX["Wrist_L"]], "Wrist_R": T[IX["Wrist_R"]]}
        for h in "LR":
            for f in "BCDE":
                F[f"Wrist_Finger_{f}_{h}"] = qm(F["Wrist_" + h], unit(d[f"Wrist_Finger_{f}_{h}"]["rot"]))
        for b in FINGERS:
            F[b] = qm(F[d[b]["parent"]], unit(d[b]["rot"]))
        self.FA, self.FB = [qc(F[d[b]["parent"]]) for b in FINGERS], [F[b] for b in FINGERS]

    def locals(self, J):
        return [unit(qm(self.A[i], qm(J[b], self.B[i]))) for i, b in enumerate(JOINTS)]

    def fk(self, J, move=(0, 0, 0)):
        """{joint: position}, feet at 0 in the rest pose; plus Toe_L / Toe_R / Crown / Hand_L / Hand_R"""
        Q, P = [], []
        for i, q in enumerate(self.locals(J)):
            if PARENT[i] < 0:
                Q.append(q)
                P.append(add(self.off[i], mul(move, self.hip)))
            else:
                p = PARENT[i]
                Q.append(qm(Q[p], q))
                P.append(add(P[p], qr(Q[p], self.off[i])))
        out = {b: P[i] for i, b in enumerate(JOINTS)}
        for k, (b, v) in self.extra.items():
            out[k] = add(P[IX[b]], qr(Q[IX[b]], v))
        self.Q = Q
        return out
