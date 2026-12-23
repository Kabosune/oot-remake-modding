"""tools/navmesh.py: small made-up walking meshes, written and read back. No game files.

    python3 tests/test_navmesh.py

The file they are written into is made up too: SageRoom's size, item table and nothing else. So this shows that the
lists, neighbours, search tree and checks agree with each other, not that the game takes the result.
"""
import random
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import navmesh as nm  # noqa: E402

sage = bytearray(b"\xAA" * nm.SIZE)
sage[nm.ITEMS - 4:nm.ITEMS] = b"ITEM"
for i, (at, _, count) in nm.LAYOUT.items():
    struct.pack_into("<2I", sage, nm.ITEMS + 12 * i + 4, at - nm.DATA, count)
sage = bytes(sage)


def quad(x0, x1, z0, y0, z1, y1):
    """A face from x0 to x1 and from (z0, y0) to (z1, y1), counter-clockwise seen from above."""
    return [(x0, y1, z1), (x1, y1, z1), (x1, y0, z0), (x0, y0, z0)]


def refused(faces, why):
    try:
        nm.build(sage, faces)
    except ValueError as e:
        assert why in str(e), f"expected {why!r}, got {e}"
        return
    raise AssertionError(f"accepted a mesh that should be refused: {why}")


# one level face: the bytes that have been in the game
one = nm.flat(sage, (-3, -8), (4, 2), 101)
m = nm.read(one)
assert nm.problems(one) == [] and nm.build(sage, [quad(-3, 4, -8, 101, 2, 101)]) != sage
assert m["vertices"] == [(4, 101, -8), (4, 101, 2), (-3, 101, 2), (-3, 101, -8)]
assert m["edges"] == [(2, 1, -1, -1), (1, 0, -1, -1), (0, 3, -1, -1), (3, 2, -1, -1)] and m["nodes"] == [(0, 0xFF, 0, 0, 0, 0)]
assert m["point"] == (0.5, 101, -3) and m["bounds"] == ((-4, 100, -9), (5, 102, 3)) and m["box"] == ((-3, 101, -8), (4, 101, 2))

# floor, ramp and platform: 3 faces, 12 edges, 8 points
floor, ramp, top = quad(-4, 4, -25, 0, -14, 0), quad(-4, 4, -14, 0, -12, 1), quad(-4, 4, -12, 1, -4, 1)
hill = nm.build(sage, [floor, ramp, top])
m = nm.read(hill)
assert nm.problems(hill) == [] and len(hill) == len(sage)
assert [m["counts"][i] for i in (nm.FACES, nm.EDGES, nm.VERTICES, nm.NODES)] == [3, 12, 8, 5]
joined = {(i // 4, e[3]) for i, e in enumerate(m["edges"]) if e[3] >= 0}
assert joined == {(0, 1), (1, 0), (1, 2), (2, 1)}
kept = [hill[at:at + size * count] for at, size, count in (nm.LAYOUT[i] for i in (nm.FACES, nm.EDGES, nm.VERTICES, nm.NODES))]
assert not any(b"\xAA" in part for part in kept), "SageRoom's old numbers are still in the lists"
assert nm.build(sage, [floor[::-1], ramp, top[::-1]]) == hill, "a clockwise face has to be turned round"

# what the reader has to notice, each one broken by hand in the good file
def broken(at, fmt, value, why):
    b = bytearray(hill)
    struct.pack_into(fmt, b, at, value)
    found = " / ".join(nm.problems(bytes(b)))
    assert why in found, f"expected {why!r}, got {found!r}"


edge = next(i for i, e in enumerate(m["edges"]) if e[2] >= 0)
broken(nm.AT[nm.EDGES] + 24 * edge + 12, "<i", (m["edges"][edge][2] + 1) % 12, "doesn't point back")
broken(nm.AT[nm.EDGES] + 24 * edge + 16, "<i", 2, "doesn't point back")
broken(nm.AT[nm.EDGES] + 24 * edge, "<i", 5, "")
broken(nm.AT[nm.VERTICES] + 4, "<f", 5.0, "search tree")
broken(nm.AT[nm.VERTICES], "<f", 40.0, "search tree")
broken(nm.AT[nm.NODES] + 6 * 1 + 4, "<B", 2, "every face once")
broken(nm.AT[nm.NODES] + 6 * 1, "<B", 0xFF, "outside its box")
broken(nm.AT[nm.NODES] + 4, "<B", 9, "branches")
broken(nm.AT[nm.FACE_CLUSTER] + 4, "<i", 1, "route group")
broken(nm.AT[nm.CLUSTER], "<f", 9.0, "middle of a face")
broken(nm.AT[nm.MESH] + 0x80, "<f", 0.0, "bounds")
broken(nm.ITEMS + 12 * nm.FACES + 8, "<I", 2, "counts")
b = bytearray(hill)
for i, e in enumerate(m["edges"]):                           # two faces that lie side by side but don't know it
    if e[2] >= 0:
        struct.pack_into("<2i", b, nm.AT[nm.EDGES] + 24 * i + 12, -1, -1)
found = " / ".join(nm.problems(bytes(b)))
assert "aren't joined" in found and "not all faces are joined" in found
b = bytearray(hill)
b[nm.AT[nm.VERTICES]:nm.AT[nm.VERTICES] + 32] = hill[nm.AT[nm.VERTICES] + 16:nm.AT[nm.VERTICES] + 32] + hill[nm.AT[nm.VERTICES]:nm.AT[nm.VERTICES] + 16]
assert any("convex" in x or "face up" in x for x in nm.problems(bytes(b)))

# what can't be written
refused([floor, top], "isn't joined to face 1")
refused([floor, quad(-4, 4, -14, 0, -13, 1.2)], "50 degrees steep")
refused([[(0, 0, 0), (0, 0, 4), (4, 0, 4), (1, 0, 3)]], "isn't convex")
refused([[(0, 0, 0), (0, 0, 4), (4, 1, 4), (4, 0, 0)]], "isn't flat")
refused([[(0, 0, 0), (0, 4, 0), (4, 4, 0), (4, 0, 0)]], "face up")
refused([[(0, 0, 0), (1, 0, 0)]], "3 corners")
refused([floor, floor], "overlap")
refused([floor, quad(-1, 1, -14, 0, -12, 1)], "needs a corner of its own")
many = [quad(-4, 4, 2 * k, 0, 2 * k + 2, 0) for k in range(13)]
assert len(nm.join(many)[1]) == 13 and not nm.fits(*nm.join(many)) and nm.fits(*nm.join(many[:12]))
try:
    nm.build(bytes(nm.SIZE), many)
    raise AssertionError("13 faces in SageRoom's file")
except ValueError as e:
    assert "there is room for" in str(e), e
nm.build(sage, [quad(-4, 4, 2 * k, 0, 2 * k + 2, 0) for k in range(12)])
# a narrow ramp on a wide floor: the floor gets corners where the ramp's are
wide = [(-9, 0, -14), (-1, 0, -14), (1, 0, -14), (9, 0, -14), (9, 0, -25), (-9, 0, -25)]
assert nm.problems(nm.build(sage, [wide, quad(-1, 1, -14, 0, -12, 1)])) == []

# many shapes at random: rows of 1 to 12 faces that go up, down or level, near and far from the middle of the world
rng = random.Random(1)
for _ in range(3000):
    z, y, x, faces = rng.uniform(-200, 200), rng.uniform(-50, 120), rng.uniform(-200, 200), []
    for _ in range(rng.randint(1, 12)):
        dz = rng.uniform(0.5, 12)
        dy = rng.choice((0, rng.uniform(-1, 1))) * dz
        faces.append(quad(x, x + 7, z, y, z + dz, y + dy))
        z, y = z + dz, y + dy
    rng.shuffle(faces)
    got = nm.problems(nm.build(sage, faces))
    assert got == [], got
try:
    nm.build(sage[:-1], [floor])
    raise AssertionError("accepted another version's file")
except ValueError:
    pass
print("navmesh: ok")
