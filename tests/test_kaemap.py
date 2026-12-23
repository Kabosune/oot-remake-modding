"""tools/kaemap.py: the layout checks, then a whole build and `verify` against a made-up dump. No game files.

    python3 tests/test_kaemap.py

The made-up dump has the files the builder reads, with just enough in them. It shows that the builder and `verify`
agree and that `verify` notices each known mistake, not that the game loads the result.
"""
import shutil
import struct
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np
import zstandard

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import byml  # noqa: E402
import kaemap  # noqa: E402
import navmesh  # noqa: E402
import zsmod  # noqa: E402

bt = kaemap.bt
tmp = Path(tempfile.mkdtemp())


# ---------------------------------------------------------------- the layout

def layout(text):
    p = tmp / "m.toml"
    p.write_text('scene = "KaeGae_Test"\n' + text)
    return kaemap.load_map(p)


def box(lo, hi, more=""):
    return f"[[box]]\nfrom = {lo}\nto = {hi}\n{more}\n"


FLOOR = box([-5, -1, -5], [5, 0, 5])


def problems(text):
    return " / ".join(kaemap.check_map(layout(text))[0])


assert problems(FLOOR) == ""
assert "nothing solid under Link" in problems(box([1, -1, 1], [5, 0, 5]))
assert "inside a solid box" in problems(FLOOR + box([-1, 0, -1], [1, 1, 1]))
assert "some won't be drawn" in problems("tile = 0.3\n" + FLOOR)
# the game's list of nearby objects: fine, a warning, refused; far blocks don't count
row = lambda n, gap: [((x * gap, 0, z), (x * gap + 1, 1, z + 1)) for x in range(n // 100) for z in range(100)]  # noqa: E731
assert [kaemap.most_nearby({}, row(n, gap), 70) for n, gap in ((6000, 1), (6000, 1000))] == [6070, 170]
for n, wrong, warned in ((10000, False, False), (13000, False, True), (15100, True, False)):
    size = (n // 100, 100)
    wide = layout("tile = 1\n" + box([-size[0] / 2, -1, -50], [size[0] / 2, 0, 50], "solid = false") + box([-1, -1, -1], [1, 0, 1], "visible = false"))
    real, kaemap.fillers = kaemap.fillers, lambda m: []
    errors, warnings, _ = kaemap.check_map(wide)
    kaemap.fillers = real
    assert [any("the game keeps 17550" in x and "[blocks]" in x for x in got) for got in (errors, warnings)] == [wrong, warned], n
assert "overlap" in kaemap.check_map(layout(FLOOR + box([1, -0.5, 1], [2, 1, 2])))[1][0]
for bad in ("nonsense = 1\n" + FLOOR, box([0, 0, 0], [0, 1, 1]), FLOOR.replace("from", "form"), "[[stairs]]\nfrom = [0,0,0]\nto = [1,1,1]"):
    try:
        layout(bad)
    except kaemap.MapError:
        continue
    raise AssertionError(f"accepted: {bad}")
# scene names: Zz_ sorts last, another one gets a warning but still works, and a map without one gets Zz_ and its name
late = lambda text: any("doesn't sort after" in w for w in kaemap.check_map(kaemap.load_map(text))[1])  # noqa: E731
(tmp / "named.toml").write_text('name = "My Map"\n' + FLOOR)
assert kaemap.load_map(tmp / "named.toml")["scene"] == "Zz_My_Map" and not late(tmp / "named.toml")
layout(FLOOR)
assert late(tmp / "m.toml")
# what the boxes count as: wood, soil for Stalchildren, or the map's own choice
night = 'night_spawns = "stalchild"\n'
assert [kaemap.box_material(layout(t + FLOOR)) for t in ("", night, night + 'box_material = "Material_Grass"\n')] == [
    "Material_Wood_Thick", "Material_Soil", "Material_Grass"]
refuses = lambda t: any("don't rise" in w for w in kaemap.check_map(layout(t + FLOOR))[1])  # noqa: E731
assert not refuses(night) and refuses(night + 'box_material = "Material_Stone"\n') and not refuses("")
# a mirrored box on the axis stays one box; stairs climb the way `up` says
assert len(layout(box([-1, 0, 0], [1, 1, 1], 'mirror = "x"'))["boxes"]) == 1
steps = layout("[[stairs]]\nfrom = [0, 0, -4]\nto = [1, 1, 0]\nsteps = 4\nup = '-z'")["boxes"]
assert [(s["lo"][2], s["hi"][1]) for s in steps] == [(-1, 0.25), (-2, 0.5), (-3, 0.75), (-4, 1.0)]
# walking: 1 m up is a wall, stairs lead onto it
ledge = box([-5, 0, -9], [5, 1, -5])
flat = kaemap.walkable([(b["lo"], b["hi"]) for b in layout(FLOOR + ledge)["boxes"]])
assert flat[:2] == (100.0, 140.0) and not flat[2], flat
stair = "[[stairs]]\nfrom = [-1, 0, -5]\nto = [1, 1, -3]\nsteps = 4\nup = '-z'\n"
up = kaemap.walkable([(b["lo"], b["hi"]) for b in layout(FLOOR + ledge + stair)["boxes"]])
assert up[0] == up[1], up
enemy = lambda at: f"[[enemy]]\nactor = 'Enemy_X'\nat = {at}\n"  # noqa: E731
assert problems(FLOOR + enemy([2, 0, -2])) == ""
assert "no solid ground" in problems(FLOOR + enemy([9, 0, 0])) and "no solid ground" in problems(FLOOR + enemy([2, 3, 2]))
assert "inside a solid box" in problems(FLOOR + box([2, 0, 2], [4, 3, 4]) + enemy([3, 0, 3]))
# on a seam between boxes, and on corners: what is just beside the point counts, on all four sides
seam = [((-4, -1, -4), (0, 0, 0)), ((0, -1, -4), (4, 0, 0)), ((-4, -1, 0), (0, 0, 4)), ((0, -1, 0), (4, 0, 4))]
spot = lambda boxes, *at: " / ".join(kaemap.enemy_spot(boxes, np.zeros((0, 3, 3)), *at))  # noqa: E731
raised = [((a[0], 0, a[2]), (b[0], 1, b[2])) for a, b in seam]                               # a second layer on the first
for x, z in ((0, 0), (0, 2), (2, 0), (2, 2)):
    assert spot(seam, x, 0, z) == "" == spot(seam + raised, x, 1, z)
    for boxes, y in ((seam, -1), (seam, -0.3), (seam + raised, 0), (seam + raised, 0.3), (seam + raised, 0.7)):
        assert "inside a solid box" in spot(boxes, x, y, z), (x, y, z)
assert all("inside a solid box" in spot(seam + [b], 0, 0, 0) for b in raised)                  # one of the four sides is a block
for x, z in ((4, 4), (4, 0), (-4, 2)):                                                       # a drop on one side or more
    assert "no solid ground" in spot(seam, x, 0, z) and "the ground is at y -5.00" in spot(seam + [((-9, -6, -9), (9, -5, 9))], x, 0, z)
    assert spot(seam + [((-9, -2, -9), (9, -1, 9))], x, 0, z) == ""                            # 1 m down is near enough, as anywhere
halves = box([-5, -1, -5], [1, 0, 9]) + box([1, -1, -5], [5, 0, 9])                          # the same through check
assert problems(halves + enemy([1, 0, 2])) == "" and "inside a solid box" in problems(halves + enemy([1, -1, 2]))
ground = lambda lo, hi: f"enemy_floor = {{from = {lo}, to = {hi}}}\n" + FLOOR  # noqa: E731
assert problems(ground([-4.6, -4.6], [4.6, 4.6])) == "" and "past the ground" in problems(ground([-4, -4], [6, 4]))
# the gap-closing blocks: behind the box's faces, but into the box next door
wall = box([5, -1, -5], [6, 3, 5])
near = lambda got, want: np.allclose(sorted(got), sorted(want))  # noqa: E731
slab, post = [kaemap.fillers(layout("tile = 20\n" + FLOOR + w)) for w in ("", wall)]
assert near(slab, [((-4.9, -0.9, -4.9), (4.9, -0.1, 4.9))]), slab
assert near(post, [((-4.9, -0.9, -4.9), (5.3, -0.1, 4.9)), ((5.1, -0.9, -4.9), (5.9, 2.9, 4.9))]), post
# and cut between the tiles' joints: tiles meet at x 0, fillers at -2.5 and 2.5
assert sorted({round(lo[0], 6) for lo, _ in kaemap.fillers(layout("tile = 5\n" + FLOOR))}) == [-4.9, -2.5, 2.5]
# own models: a sloped sheet from an OBJ is ground Link can stand on and walk up; a steep one isn't
def sheet(rise):
    (tmp / "s.obj").write_text(f"v -5 0 5\nv 5 0 5\nv 5 0 -5\nv -5 0 -5\nv 5 {rise} -15\nv -5 {rise} -15\nusemtl m\nf 1 2 3 4\nf 4 3 5 6\n")
    (tmp / "m.png").write_bytes(b"")
    m = layout('[[mesh]]\nfile = "s.obj"\n[[material]]\nname = "m"\nalbedo = "m.png"\nsurface = "grass"\n')
    assert kaemap.check_map(m)[0] == []
    return m, kaemap.walkable([], tris=kaemap.solid_triangles(m)[0])


assert sheet(5)[1][0] == 200.0 and sheet(20)[1][0] == 105.0   # its first half-metre row only
part = kaemap.models(sheet(5)[0])["m"]
verts, index = kaemap.kaemesh.vertices(part)
assert len(verts) == 8 and np.allclose(verts["p"][index][:, :, :3], part["p"], atol=0.01)   # a hard edge: 4 + 4 corners
try:
    layout('[[mesh]]\nfile = "s.obj"\n')
except kaemap.MapError as e:
    assert "no [[material]] for m" in str(e)
else:
    raise AssertionError("a mesh without its material was accepted")
# enemies on models: the ground's height comes from the collision mesh. Level to z -5, then a slope up to y 5 at z -15
SLOPE = '[[mesh]]\nfile = "s.obj"\n[[material]]\nname = "m"\nalbedo = "m.png"\n'
sheet(5)
assert problems(SLOPE + enemy([2, 0, -2])) == "" and problems(SLOPE + enemy([2, 2.5, -10])) == ""
assert "the ground is at y 0.00" in problems(SLOPE + enemy([2, 3, -2])) and "no solid ground" in problems(SLOPE + enemy([9, 0, 0]))
assert "under the ground, which is at y 2.50" in problems(SLOPE + enemy([2, 0, -10]))
routes = lambda lo, hi: f"enemy_floor = {{from = {lo}, to = {hi}}}\n" + SLOPE  # noqa: E731
assert problems(routes([-4.6, -4.9], [4.6, 4.6])) == "" and problems(routes([-5, -5.3], [5, 5])) == ""   # 15 cm up: a step
assert "Slopes" in problems(routes([-4, -9], [4, 4])) and "there is no ground" in problems(routes([-4, -4], [6, 4]))
away = kaemap.check_map(layout(routes([-4, -4], [4, 4]) + enemy([2, 2.5, -10])))
assert away[0] == [] and "outside enemy_floor" in away[1][0], away
# joined faces up a visible ramp, and an enemy_ramp over a plain step
fits = lambda faces: "enemy_faces = " + repr([[list(p) for p in f] for f in faces]) + "\n"  # noqa: E731
across = lambda z0, y0, z1, y1: [(-1.6, y1, z1), (1.6, y1, z1), (1.6, y0, z0), (-1.6, y0, z0)]  # noqa: E731
STEP_MAP = FLOOR + box([-2, 0, 2], [2, 1, 5]) + "[[enemy_ramp]]\nfrom = [-2, 0, 1]\nto = [2, 1, 2]\nup = '+z'\n"
UP = [across(-4, 0, 1, 0), across(1, 0, 2, 1), across(2, 1, 4.6, 1)]
assert problems(fits(UP) + STEP_MAP) == ""
assert "the ground there is at y 0.00" in problems(fits(UP) + STEP_MAP.split("[[enemy_ramp]]")[0])
assert "there is no ground" in problems(fits([across(-7, 0, 1, 0), *UP[1:]]) + STEP_MAP)
assert "something solid" in problems(fits(UP) + STEP_MAP + box([0, 0, -3], [1, 1, -2]))
assert "something solid" in problems(fits(UP) + STEP_MAP + box([-2, 2, 2], [2, 3, 5]))
known = kaemap.check_map(layout(fits(UP) + STEP_MAP + enemy([1, 0, -3])))[1]
assert not any("outside" in w or "no enemy_floor" in w for w in known), known
assert any("outside enemy_faces" in w for w in kaemap.check_map(layout(fits(UP) + STEP_MAP + enemy([4, 0, -3])))[1])
for wrong, why in ((fits(UP) + "enemy_floor = {from = [-1, -1], to = [1, 1]}\n" + STEP_MAP, "use one of them"),
                   (fits([UP[0], UP[2]]) + STEP_MAP, "isn't joined"), ("enemy_faces = [[1, 2]]\n" + FLOOR, "list of faces"),
                   (FLOOR + "[[enemy_ramp]]\nfrom = [-2, 0, 0]\nto = [2, 1, 2]\nup = '+z'\nstatic = 1\n", "true or false"),
                   (FLOOR + "[[enemy_ramp]]\nfrom = [-2, 0, 0]\nto = [2, 1, 0.9]\nup = '+z'\n", "45 degrees"),
                   (FLOOR + "[[enemy_ramp]]\nfrom = [-2, 0, 1]\nto = [2, 1, 2]\nup = 'z'\n", "up is")):
    try:
        layout(wrong)
        raise AssertionError(f"accepted: {why}")
    except kaemap.MapError as e:
        assert why in str(e), e
# an enemy_ramp's triangles: the slope from the foot to the top of the step, and two sides that face out
for up, lo, hi in (("+z", [-2, 0, 1], [2, 1, 2]), ("-z", [-2, 3, 1], [2, 5, 3]), ("+x", [1, 0, -2], [2, 1, 3]), ("-x", [1, 0, -2], [3, 2, 3]),
                   ("+z", [-2, 0, 1], [2, 1, 3]), ("-z", [-2, 3, 1], [2, 4, 3]), ("+x", [1, 0, -2], [4, 1, 3]), ("-x", [1, 0, -2], [5, 2, 3])):
    ramp = {"lo": lo, "hi": hi, "up": up, "static": True}
    slope, tris, axis = kaemap.ramp_top(ramp), kaemap.ramp_triangles(ramp), "xyz".index(up[1])
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    assert (n[:2, 1] > 0).all() and np.sign(n[:2, axis] * (1 if up[0] == "+" else -1)).tolist() == [-1, -1]
    assert np.allclose(np.linalg.norm(n[:2], axis=1).sum() / 2, (hi[2 - axis] - lo[2 - axis]) * np.hypot(hi[axis] - lo[axis], hi[1] - lo[1]))
    assert n[2, 2 - axis] < 0 < n[3, 2 - axis] and (n[2:, [1, axis]] == 0).all()
    assert (tris.min((0, 1)) == lo).all() and (tris.max((0, 1)) == hi).all()
    # the game's own wall as a bar covers the same slope: turned right-handed, and at 45 degrees either way
    at, scale, turn = kaemap.wall_actor(ramp)
    around = next(i for i in range(3) if turn[i])
    for sign in (1, -1) if hi[1] - lo[1] == hi[axis] - lo[axis] else (1,):
        c, s_ = np.cos(turn[around]), sign * np.sin(turn[around])
        i, j = (around + 1) % 3, (around + 2) % 3
        spin = np.eye(3)
        spin[i, i], spin[i, j], spin[j, i], spin[j, j] = c, -s_, s_, c
        half = np.multiply(scale, kaemap.ENEMY_WALL_BOX) / 2
        for p in [*slope.reshape(-1, 3), slope[0].mean(0)]:              # on the bar's surface, not inside it or above it
            assert abs(np.max(np.abs(spin.T @ (p - at)) - half)) < 1e-6, (up, sign, p)
        ends = np.array([spin @ (half * (a, b, c_)) + at for a in (1, -1) for b in (1, -1) for c_ in (1, -1)])
        assert ends[:, 1].max() < hi[1] + 1e-6                            # nothing sticks out over the step
assert problems(fits([across(-4, 0, 0, 0), across(0, 0, 2, 1), UP[2]]) + STEP_MAP.replace("[-2, 0, 1]\nto", "[-2, 0, 0]\nto")) == ""
# only the ramps without `static` get a body of our own
assert len(kaemap.enemy_ramp_triangles(layout(STEP_MAP))) == 4 and len(kaemap.enemy_ramp_triangles(layout(STEP_MAP + "static = true\n"))) == 0
# a model standing on level ground: not a floor for enemies there, and nothing can stand inside it
(tmp / "post.obj").write_text("".join(f"v {x} {y} {z}\n" for x in (1, 2) for y in (-0.5, 1) for z in (-2, -1)) + "usemtl m\n" + "".join(
    f"f {f}\n" for f in ("1 2 4 3", "5 7 8 6", "1 5 6 2", "3 4 8 7", "1 3 7 5", "2 6 8 4")))
POST = '[[mesh]]\nfile = "post.obj"\n'
assert "reaches up to y 1.00" in problems(routes([-4, -4], [4, 4]) + POST) and problems(routes([-4, -4], [0.9, 4]) + POST) == ""
assert "inside a solid model" in problems(SLOPE + POST + enemy([1.5, 0, -1.5])) and problems(SLOPE + POST + enemy([1.5, 1, -1.5])) == ""
# boxes and models together: either can be the ground
assert problems(ground([-4, -4], [4, 4]) + POST.replace("post", "s") + SLOPE.split("\n", 2)[2] + enemy([2, 0, -2])) == ""
# a block world: 3 x 2 x 3 blocks with a hole in the top layer, grass (picture 0 on top, 1 on the sides) over stone (2)
kaeblocks = kaemap.kaeblocks
grid = np.full((3, 2, 3), 2)
grid[:, 1] = 1
grid[1, 1, 1] = 0
kinds, pictures = np.array([[1, 1, 0, -1, 1, 1], [2, 2, 2, -1, 2, 2]]), np.zeros((3, 16, 16, 3), np.uint8)
pictures[0], pictures[1, :4], pictures[2] = (0, 200, 0), (0, 200, 0), 90


def world(text="", **change):
    np.savez(tmp / "b.npz", **{"grid": grid, "kinds": kinds, "tiles": pictures, **change})
    return layout(f'[blocks]\nfile = "b.npz"\nat = [-1.5, -1, -1.5]\n{text}')


blocks = world()
assert kaemap.check_map(blocks)[0] == [], kaemap.check_map(blocks)
parts = kaemap.block_models(blocks)
p, n, u = (np.concatenate([a[k] for a in parts]) for k in "pnu")
assert len(parts) == 1 and len(p) == 2 * (9 + 24 + 4)          # top (one of them down the hole), outside, sides of the hole
assert np.allclose(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), n[:, 0]), "every face looks out of its block"
assert np.allclose((p.min((0, 1)), p.max((0, 1))), ((-1.5, -1, -1.5), (1.5, 1, 1.5)))
assert not any((np.abs(t - (0, 0.5, 0)).max() < 0.4) for t in p.mean(1)) and n[:, 0, 1].min() == 0, "nothing in the hole, no underside"
# each face shows its own picture, upright: the grass edge of a side is at its top
sheet_of = kaeblocks.atlas(pictures)
colour = lambda uv: tuple(sheet_of[int(uv[1] * 512), int(uv[0] * 512)])  # noqa: E731
for t, m, uv in zip(p, n, u):
    top, mid = t[:, 1].max(), uv.mean(0)
    if m[0, 1] == 0:
        high = uv[t[:, 1] == top].mean(0) * 0.9 + uv[t[:, 1] < top].mean(0) * 0.1
        assert colour(high) == ((0, 200, 0) if top == 1 else (90, 90, 90)) and colour(mid) == ((0, 0, 0) if top == 1 else (90, 90, 90))
    else:
        assert colour(mid) == ((0, 200, 0) if t[0, 1] == 1 else (90, 90, 90))
# its collision fills the same blocks once
cells = np.zeros_like(grid)
for lo, hi in kaeblocks.solids(grid, 2):
    assert max(hi[0] - lo[0], hi[2] - lo[2]) <= 2
    cells[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]] += 1
assert (cells == (grid > 0)).all()
assert all(b["solid"] and not b["visible"] for b in blocks["boxes"]) and sum(np.prod(np.subtract(b["hi"], b["lo"])) for b in blocks["boxes"]) == 17
# a model over the limit is split, and nothing is lost
pieces = kaeblocks.chunks(blocks["blocks"]["world"], 48, 10)
assert max(len(a["p"]) for a in pieces) <= 20 and sum(len(a["p"]) for a in pieces) == len(p)
assert [kaeblocks.slots(np.zeros((k, 16, 16, 3)))[2] for k in (3, 64, 110, 256)] == [112, 48, 32, 16]   # whole multiples of 16
for change in ({"grid": grid * 2}, {"grid": grid * 0}, {"kinds": kinds[:, :5]}, {"kinds": kinds * 0 - 1}, {"tiles": pictures[:2]}):
    try:
        world(**change)
    except kaemap.MapError as e:
        assert "blocks: " in str(e)
        continue
    raise AssertionError(f"accepted a bad blocks.npz: {change}")
# without settings a block world gets what looked right in the game (S46); "mixed" lighting gets a warning, only there
assert (blocks["blocks"]["brightness"], blocks["blocks"]["sharp"], blocks["lighting"]) == (0.5, True, "field")
plain = world("brightness = 1\nsharp = false\n")["blocks"]
assert (plain["brightness"], plain["sharp"]) == (1.0, False)
washed = lambda m: any("washes a block world out" in w for w in kaemap.check_map(m)[1])  # noqa: E731
assert [washed(m) for m in (blocks, {**blocks, "lighting": "mixed"}, {**layout(FLOOR), "lighting": "mixed"})] == [False, True, False]
assert [k for k in ("Grass_Block", "Stone", "Glass", "Red_Stained_Glass", "Spruce_Door", "Water", "Oak_Fence") if kaeblocks.left_out(k)] \
    == ["Glass", "Red_Stained_Glass", "Spruce_Door", "Water", "Oak_Fence"]
assert kaeblocks.dimmed(np.array([0, 255, 188, 137], np.uint8), 0.5).tolist() == [0, 188, 137, 99]      # half the light each time
assert (kaeblocks.dimmed(np.arange(256, dtype=np.uint8), 1.0) == np.arange(256)).all()
for text in ("chunk = 100\n", "size = 2\n", "brightness = 0\n", "brightness = true\n", "sharp = 1\n"):
    try:
        world(text)
    except kaemap.MapError:
        continue
    raise AssertionError(f"accepted: {text}")
# enemy_floor on a block world: its height comes from the blocks. Ground at y 0, a level 6 x 6 plateau at y 2 beside it
land = np.zeros((12, 9, 6), int)
land[:, :1] = land[6:, :3] = 2


def plateau(lo, hi, more="", *, change=None):
    """The errors, warnings and floor height of a map with enemy_floor lo to hi on that land, and the map."""
    g = land.copy()
    for at, kind in (change or {}).items():
        g[at] = kind
    np.savez(tmp / "b.npz", grid=g, kinds=np.array([[0] * 6, [0] * 6]), tiles=pictures)
    m = layout(f'enemy_floor = {{from = {lo}, to = {hi}}}\n[blocks]\nfile = "b.npz"\nat = [-3, -1, -3]\n{more}')
    errors, warnings, _ = kaemap.check_map(m)
    return " / ".join(errors), " / ".join(warnings), kaemap.enemy_height(m)[0], m


top = ([3.4, -2.6], [8.6, 2.6])
assert plateau(*top)[:3:2] == ("", 2.0) and plateau([-2.6, -2.6], [2.6, 2.6])[:3:2] == ("", 0.0)
assert "stand within 0.4 m" in plateau([-2.6, -2.6], [2.9, 2.6])[1] and "stand within" not in plateau(*top)[1] + plateau([-2.6, -2.6], [2.6, 2.6])[1]
wrong = plateau([2, -2.6], [8.6, 2.6])[0]
assert "most of it is at y 2, but at x 2.5, z 0.0 the ground is at y 0" in wrong and "Slopes" in wrong, wrong
assert "blocks stand on it, up to y 4" in plateau(*top, change={(8, slice(3, 5), 3): 1})[0]
low, roof = plateau(*top, change={(8, 4, 3): 1}), plateau(*top, change={(8, 5, 3): 1})     # a block 1 m and one 2 m above the ground
assert "there is only 1 m at x 5.5, z 0.5" in low[0] and roof[:3:2] == ("", 2.0), (low, roof)
assert "there is no ground" in plateau(*top, change={(8, slice(0, 9), 3): 0})[0] and "no blocks under it" in plateau([20, 20], [25, 25])[0]
# a deck over all of it with room below: the upper level counts
assert plateau(*top, change={(slice(6, 12), 6): 1})[2] == 6.0
# a deck over part of it: the floor below is the level, if all of it has room; 2 m under the deck are enough, 1 m isn't
assert plateau(*top, change={(slice(6, 10), 6): 1})[2] == 2.0 == plateau(*top, change={(slice(6, 10), 5): 1})[2]
assert "there is only 1 m" in plateau(*top, change={(slice(6, 10), 4): 1})[0]
# a deck over all of it, 2 m up, with too little room on part of the deck: the floor below again
assert plateau(*top, change={(slice(6, 12), 5): 1, (8, 7, 3): 1})[2] == 2.0
assert plateau(*top, enemy([6, 2, 0]))[:2] == plateau(*top)[:2]
assert "outside enemy_floor" in plateau(*top, enemy([0, 0, 1]))[1] and "no solid ground" in plateau(*top, enemy([6, 4, 0]))[0]
assert "a solid model stands" in plateau([-2.6, -2.6], [2.6, 2.6], POST + SLOPE.split("\n", 2)[2])[0]
hollow = np.ones((5, 5, 5), bool)
hollow[1:4, 1:4, 1:4] = False
assert kaeblocks.filled(hollow).all()
hollow[2, 4, 2] = False                                        # a way in: the inside stays open
assert (kaeblocks.filled(hollow) == hollow).all()
# collision is split into hosts the game accepts
many = [((x, 0, z), (x + 1, 1, z + 1)) for x in range(60) for z in range(60)]
parts = kaemap.host_parts(many)
assert sum(map(len, parts)) == 3600 and max(map(len, parts)) <= kaemap.HOST_BOXES
arena = kaemap.load_map(ROOT / "maps" / "arena.toml")
assert kaemap.check_map(arena)[:2] == ([], []), kaemap.check_map(arena)


# ---------------------------------------------------------------- a made-up dump

romfs = tmp / "romfs"
samples = [f"sample {i} Actors Gyaml Translate {i * 7919}".encode() * 4 for i in range(400)]
raw_dicts = {i: zstandard.train_dictionary(2048, samples, dict_id=i).as_bytes() for i in (1, 3, 4)}
dicts = {i: zstandard.ZstdCompressionDict(d) for i, d in raw_dicts.items()}
sizes = {}


def put(rel, obj, did=1):
    raw = obj if isinstance(obj, bytes) else byml.dumps(obj)
    p = romfs / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(zsmod.zs(raw, did, dicts, 3) if rel.endswith(".zs") else raw)
    sizes[rel.removesuffix(".zs")] = len(raw) + 6000


def actor(gyaml, n, **dynamic):
    return {"Gyaml": gyaml, "Hash": byml.U64(n), "Translate": [0.0, 100.0, 0.0], "Dynamic": dynamic}


DOOR = "FieldAndDungeonEntranceEventRequestActor"
BANC = f"Work/Banc/Scene/{bt.DEKU}/{bt.DEKU}.bcett.json"
put("Pack/ZsDic.pack.zs", zsmod.sarc_pack({f"{i}.zsdic": d for i, d in raw_dicts.items()}), 0)
pair = [{"Id": byml.U64(5), "Path": "Door"}, {"Id": byml.U64(6), "Path": "Area"}]
other = [{"Id": byml.U64(2), "Path": "Enemy"}, {"Id": byml.U64(7), "Path": "Area"}]
groups = {k: [{"Hash": byml.U64(900), "References": other}, {"Hash": byml.U64(901), "References": pair}]
          for k in ("AiGroups", "FarDeleteGroups", "SimultaneousGroups")} | {"PlgGdTable": [1]}
put(bt.DEKU_S, {"FilePath": BANC, "PhiveHeader": {"PlacementGroups": [1]}, **groups, "Actors": [
    actor(g, i + 1) for i, g in enumerate(["StartPos", "Enemy_X", "DestinationAnchor", "MapIconEntranceAnchor", DOOR, "Area", "Area"])]}, 3)
put(bt.DEKU_D, {"FilePath": BANC, "Actors": [actor("Land_X", 99)]}, 3)
put(bt.KOKIRI, {"FilePath": "x", "Actors": [actor(DOOR, 5, NextBancParamNameChild="Other", NextBancParamNameAdult="Other"),
                                            actor(DOOR, 6, NextBancParamNameChild=bt.DEKU, NextBancParamNameAdult=bt.DEKU)]}, 3)
put(bt.DEKU_BANC, {"Banc": {"Main": BANC}, "FoliageScene": "x", "IsEnableBakeLight": True, "WorldMgrName": "x"})
put(kaemap.FIELD_BANC, {"RenderingMode": byml.U32(7), "EnvSetName": "Field", "SceneShadowSetting": {"A": True}, "Other": 1})
sage = bytearray(b"\xAA" * navmesh.SIZE)
sage[navmesh.ITEMS - 4:navmesh.ITEMS] = b"ITEM"
for i, (at, _, count) in navmesh.LAYOUT.items():
    struct.pack_into("<2I", sage, navmesh.ITEMS + 12 * i + 4, at - navmesh.DATA, count)
put(navmesh.SAGE_ROOM, bytes(sage))
put(bt.DEKU_AABB, {k: {"X": 0.0, "Y": 0.0, "Z": 0.0} for k in ("Min", "Max")})
for rel in [bt.EMPTY_COMPOUND, bt.SMALL_VSTATS, bt.DEKU_VSTATS, bt.DEKU_COMPOUND, f"Bake/Probe/Scene/{bt.DEKU}/meta.bkprmb.zs"]:
    put(rel, b"data " + rel.encode())
for rel in bt.DEKU_SCENE_FILES:
    put(rel, b"scene " + rel.encode())
for rel in bt.BANC_KEYED:
    put(rel, {bt.DEKU: [1], "Other": [2]} if "GmdReset" not in rel else {"Other": [2]})
put(bt.GAMEBANCINFO, [{"__RowId": n, "BancMain": "x"} for n in ("Alpha", bt.DEKU, "Zeta")])
for rel in (bt.ACTORINFO, bt.GAMEACTORINFO):
    put(rel, [{"__RowId": n, "InstanceHeapSize": 100} for n in ("AirWallEnemy_Ridable", "Alpha", "Enemy_X", bt.CUBE, bt.FLAG)])
control = f"Phive/ControllerSetParam/{bt.FLAG}.phive__ControllerSetParam.bgyml"
physics = f"Component/Physics/{bt.FLAG}.engine__component__PhysicsParam.bgyml"
flag = {f"Actor/{bt.FLAG}.engine__actor__ActorParam.bgyml": {"Components": {"PhysicsRef": "?" + physics}},
        physics: {"ControllerSetPath": "Work/" + control.replace(".bgyml", ".gyml")},
        control: {"ShapeNamePathAry": [{"Name": "Physical", "FilePath": "Work/" + bt.FLAG_SHAPE.replace(".bgyml", ".gyml")}],
                  "RigidBodyEntityNamePathAry": [{"Name": "Physical", "FilePath": "Work/" + kaemap.FLAG_BODY.replace(".bgyml", ".gyml")}]},
        kaemap.FLAG_BODY: {"LayerEntity": "GroundObject", "MotionType": byml.U32(7)},
        bt.FLAG_SHAPE: {"AutoCalc": {"Min": bt.f3(0, 0, 0), "Max": bt.f3(1, 4, 1)}, "Polytope": [{"Vertices": [1, 2, 3, 4]}]}}
put(bt.FLAG_PACK, zsmod.sarc_pack({k: byml.dumps(v) for k, v in flag.items()}), 4)
put(bt.TBOX_PACK, zsmod.sarc_pack({bt.TBOX_SHAPE: byml.dumps({"Box": [{"MaterialPresets": ["x"]}]})}), 4)
# the light: four palettes, a clock that uses them, and Hyrule Field's settings
nightlight = kaemap.nightlight
palette, hours = (lambda n: nightlight.work(nightlight.PALETTE.format(n))), (lambda n: nightlight.work(nightlight.TABLE.format(n)))
inside = {nightlight.PALETTE.format(n): v for n, v in {
    "Top": {"HemiLightIntensity": 3.0, "ExposureShadowCorrect": -0.5, "BloomIntensity": 0.25}, "Noon": {"$parent": palette("Top"), "ExposureValue": 14.0},
    "Night": {"$parent": palette("Top"), "HemiLightIntensity": 1.0, "ExposureValue": 6.0}, "Late": {"$parent": palette("Night"), "Name": "late"}}.items()}
clock = [{"Hour": h, "Min": 0, "BlendTime": 20.0, "EnvPalette": palette(n)} for h, n in ((5, "Late"), (6, "Noon"), (16, "Noon"), (17, "Night"), (23, "Late"))]
inside |= {nightlight.TABLE.format(n): {"TimeTableArray": clock} for n in nightlight.TABLES.values()}
inside[nightlight.TABLE.format(nightlight.FIRST)] = {"$parent": hours("MainField_Bluesky"), "IsForceMainLight": True}
inside = {k: byml.dumps(v) for k, v in inside.items()}
sizes.update({k: len(v) + 6000 for k, v in inside.items()})      # each file in a pack has an entry too
sizes[kaemap.FLAG_BODY] = 5520
put(nightlight.PACK, zsmod.sarc_pack(inside), 4)
put(nightlight.WORLD.format(nightlight.FIELD), {"SunriseHoure": 4, "ConditionEnvTimePalette": [
    {"GameDataCondition": "First", "BasePalette_Bluesky": hours(nightlight.FIRST), "BasePalette_Cloudy": hours("MainField_Cloudy")}]})
rows = sorted((zlib.crc32(p.encode()), s) for p, s in sizes.items())
table = romfs / bt.RSTB
table.parent.mkdir(parents=True, exist_ok=True)
table.write_bytes(zstandard.compress(b"RESTBL" + struct.pack("<IIII", 1, 160, len(rows), 0) +
                                     b"".join(struct.pack("<II", *r) for r in rows)))


# ---------------------------------------------------------------- build it, read it back, then break it

game = bt.Game(romfs)
mod = tmp / "mod"
kaemap.build(arena, game, mod)
assert kaemap.verify(mod, game) == [], kaemap.verify(mod, game)
scene = arena["scene"]
new = lambda rel: rel.replace(bt.DEKU, scene)  # noqa: E731
r = mod / "romfs"
static = byml.read(r / new(bt.DEKU_S), game.dicts)
assert "Enemy_X" not in {a["Gyaml"] for a in static["Actors"]}
assert [a["Hash"] for a in static["Actors"] if a["Gyaml"] == "Area"] == [6], "only the exit's own trigger area"
assert [g["Hash"] for g in static["AiGroups"]] == [901] and static["PlgGdTable"] == []
assert not (r / bt.DEKU_S).exists(), "the real Deku Tree must stay untouched"
# the collision ends up where the map says: host position + box offset = Link's arrival + the map's coordinates
import zstool  # noqa: E402
host = next(a for a in static["Actors"] if "_Host_" in a["Gyaml"])
pack = zstool.Sarc(zsmod.unzs((r / f"Pack/Actor/{host['Gyaml']}.pack.zs").read_bytes(), game.dicts)[0])
shape = byml.loads(pack.read(next(n for n in pack.names() if "ShapeParam" in n)))
for b, want in zip(shape["Box"], (b for b in arena["boxes"] if b["solid"]), strict=True):
    for i, k in enumerate("XYZ"):
        mid = host["Translate"][i] + b["OffsetTranslation"][k] - bt.SPAWN[i]
        assert abs(mid - b["HalfExtents"][k] - want["lo"][i]) < 1e-3 and abs(mid + b["HalfExtents"][k] - want["hi"][i]) < 1e-3
again = tmp / "again"
kaemap.build(arena, game, again)
assert all(p.read_bytes() == (again / p.relative_to(mod)).read_bytes() for p in mod.rglob("*") if p.is_file()), "same map, same mod"

# [night_light]: copies of the palettes from dusk to dawn, with other values; everything the game has stays as it is
for text, want in (("ambient = 8", (8, 0, 0)), ("exposure = 1.5\nshade_exposure = 2", (1, 1.5, 2))):
    assert tuple(layout(FLOOR + "[night_light]\n" + text)["night_light"].values()) == want
assert layout(FLOOR)["night_light"] is None
imported = kaemap.tomllib.loads(kaeblocks.map_text("My World", 3, 7, 4))        # a new block world has it, and says so
assert nightlight.settings(imported["night_light"])["ambient"] == 8 and imported["blocks"]["at"] == [-3.5, -7, -4.5] and imported["scene"] == "Zz_My_World"
for bad in ("[night_light]", "[night_light]\nambient = 1", "[night_light]\nambient = 0.5", "[night_light]\nambient = 33", "[night_light]\nambient = true",
            "[night_light]\nambient = nan", '[night_light]\nexposure = "1"', "[night_light]\nexposure = -1", "[night_light]\nshade_exposure = 5",
            "[night_light]\nbrightness = 2", "[[night_light]]\nambient = 2"):
    try:
        layout(FLOOR + bad)
    except kaemap.MapError as e:
        assert "night_light" in str(e), e
        continue
    raise AssertionError(f"accepted: {bad}")
lit, dark = tmp / "lit", layout(FLOOR + "[night_light]\nambient = 8\nexposure = 1.5\nshade_exposure = 2")
kaemap.build(dark, game, lit)
unlit, lr = tmp / "unlit", lit / "romfs"
kaemap.build(layout(FLOOR), game, unlit)
assert kaemap.verify(lit, game) == [] == kaemap.verify(unlit, game), kaemap.verify(lit, game)
own = {nightlight.PACK, nightlight.WORLD.format(dark["scene"])}
kept = {p.relative_to(unlit).as_posix(): p.read_bytes() for p in (unlit / "romfs").rglob("*") if p.is_file()}
changed = {p.relative_to(lit).as_posix() for p in lr.rglob("*") if p.is_file() and kept.get(p.relative_to(lit).as_posix()) != p.read_bytes()}
assert changed == {f"romfs/{x}" for x in own | {bt.RSTB, bt.DEKU_BANC.replace(bt.DEKU, dark["scene"])}}, changed
packed = zstool.Sarc(zsmod.unzs((lr / nightlight.PACK).read_bytes(), game.dicts)[0])
assert all(packed.read(n) == b for n, b in inside.items()), "the game's own palettes"
assert len(list(packed.names())) == len(inside) + 3 + 3        # Night, Late and 16:00's Noon, and the three time tables
world_ = byml.loads((lr / nightlight.WORLD.format(dark["scene"])).read_bytes())
first = byml.loads(packed.read(world_["ConditionEnvTimePalette"][0]["BasePalette_Bluesky"][5:].replace(".gyml", ".bgyml")))
assert first["$parent"] == world_["BasePalette_Bluesky"] and first["IsForceMainLight"] and world_["SunriseHoure"] == 4
for t in nightlight.TABLES:
    got = byml.loads(packed.read(world_[t][5:].replace(".gyml", ".bgyml")))["TimeTableArray"]
    assert [nightlight.named(x["EnvPalette"]).removeprefix(dark["scene"]) for x in got] == ["_Late", "Noon", "_Noon_Late", "_Night", "_Late"], got
    assert [{**x, "EnvPalette": 0} for x in got] == [{**x, "EnvPalette": 0} for x in clock]
for n in ("Night", "Late"):                                   # Late has its values from its parent, the game's Night
    got = byml.loads(packed.read(nightlight.PALETTE.format(f"{dark['scene']}_{n}")))
    assert (got["HemiLightIntensity"], got["ExposureValue"], got["ExposureShadowCorrect"]) == (8.0, 4.5, -2.5) and "BloomIntensity" not in got
afternoon = byml.loads(packed.read(nightlight.PALETTE.format(f"{dark['scene']}_Noon_Late")))      # 16:00: only the light from all around
assert afternoon == {**byml.loads(inside[nightlight.PALETTE.format("Noon")]), "HemiLightIntensity": 24.0}, afternoon
no_ambient = nightlight.files(game, "Zz_X", {"ambient": 1.0, "exposure": 1.5, "shade_exposure": 0.0}, bt.Rstb(romfs / bt.RSTB).get)[1]
assert len(no_ambient) == 2 + 3 + 1, no_ambient               # so without `ambient` 16:00 stays the game's
ours, theirs = bt.Rstb(lr / bt.RSTB).get, bt.Rstb(romfs / bt.RSTB).get
found = lambda: nightlight.problems(lr, game, world_name, ours, theirs)  # noqa: E731
world_name = byml.loads((lr / bt.DEKU_BANC.replace(bt.DEKU, dark["scene"])).read_bytes())["WorldMgrName"]
whole, good = {str(n): packed.read(n) for n in packed.names()}, (lr / nightlight.PACK).read_bytes()
for change, expect in (({nightlight.PALETTE.format("Noon"): byml.dumps({"ExposureValue": 1.0})}, "is changed"),
                       ({nightlight.PALETTE.format("Top"): None}, "is missing"),
                       ({nightlight.PALETTE.format(dark["scene"] + "_Late"): None}, "which the map's light leads to")):
    (lr / nightlight.PACK).write_bytes(zsmod.zs(zsmod.sarc_pack({k: v for k, v in (whole | change).items() if v}), 4, game.dicts))
    assert any(expect in x for x in found()), (expect, found())
(lr / nightlight.PACK).write_bytes(good)
assert "size table entry" in nightlight.problems(lr, game, world_name, lambda n: 0, theirs)[0]
assert "every place" in nightlight.problems(lr, game, world_name, ours, ours)[0]
# S50: the map's longer WorldParam with only Hyrule Field's size table entry stalls the game
world_path, field_path = nightlight.WORLD.format(dark["scene"]), nightlight.WORLD.format(nightlight.FIELD)
grown = (lr / world_path).stat().st_size - (romfs / field_path).stat().st_size
assert grown > 0 and ours(world_path) >= theirs(field_path) + grown
short = nightlight.problems(lr, game, world_name, lambda n: theirs(field_path) if n == world_path else ours(n), theirs)
assert len(short) == 1 and "never finishes loading" in short[0], short
# in the pack, new files start at multiples of 8 as the game's do
assert all(at % 8 == 0 for n, (at, _) in packed.files.items() if dark["scene"] in n)
odd = zsmod.sarc_pack(whole)                                   # aligned to 4 only
crooked = [n for n, (at, _) in zstool.Sarc(odd).files.items() if at % 8 and n not in inside]
(lr / nightlight.PACK).write_bytes(zsmod.zs(odd, 4, game.dicts))
assert crooked and [x for x in found() if "not at a multiple of 8" in x and any(n in x for n in crooked)] == found(), (crooked, found())
assert len(found()) == len(crooked)
(lr / nightlight.PACK).write_bytes(good)
try:                                                          # a scene named like one of the game's WorldParams
    nightlight.files(game, nightlight.FIELD, dark["night_light"], theirs)
    raise AssertionError("replaced a WorldParam of the game")
except ValueError as e:
    assert "already has" in str(e), e
try:                                                          # and `build` says it as a map error, before it writes anything
    kaemap.build(dark, game, tmp / "taken", nightlight.FIELD)
    raise AssertionError("built a scene with a name of the game's")
except kaemap.MapError as e:
    assert "already has" in str(e) and not (tmp / "taken").exists(), e

# another scene name, with or without Zz_, or another material changes that and nothing else
import mapdiff  # noqa: E402
small = layout(FLOOR + box([5, -1, -5], [6, 3, 5]))
old = small["scene"]
base, last, prefixed, soil = (tmp / n for n in ("base", "last", "prefixed", "soil"))
kaemap.build(small, game, base)
kaemap.build(small, game, last, "Zz_" + old)
kaemap.build({**small, "scene": "Zz_" + old}, game, prefixed)
kaemap.build({**small, "night_spawns": "stalchild"}, game, soil)
assert kaemap.verify(last, game) == [] and kaemap.verify(soil, game) == []
assert byml.read(last / "romfs" / bt.GAMEBANCINFO, game.dicts)[-1]["__RowId"] == "Zz_" + old
assert all(p.read_bytes() == (prefixed / p.relative_to(last)).read_bytes() for p in (last / "romfs").rglob("*") if p.is_file())
for p in (p for p in base.rglob("*.zs") if "ResourceSizeTable" not in p.name):
    a = zsmod.unzs(p.read_bytes(), game.dicts)[0]
    rel = p.relative_to(base).as_posix()
    b = zsmod.unzs((last / mapdiff.rename(rel, old, "Zz_" + old)).read_bytes(), game.dicts)[0]
    assert mapdiff.compare(a, b, old, "Zz_" + old) == [], rel
    changed = mapdiff.compare(a, zsmod.unzs((soil / rel).read_bytes(), game.dicts)[0], "", "")
    assert all("MaterialPresets" in x and x.endswith("-> 'Material_Soil'") for x in changed), changed
    assert len(changed) == (2 if "_Host_" in rel else 0), rel


field = byml.loads((r / new(bt.DEKU_BANC)).read_bytes())
assert field["EnvSetName"] == "Field" and field["RenderingMode"] == 7 and "Other" not in field
assert "EnemyAutoPlacementParams" not in field
haunted = tmp / "haunted"
foe = {"actor": "Enemy_X", "at": [2.0, 0.0, -5.0], "yaw": 180.0}
kaemap.build({**arena, "night_spawns": "stalchild", "enemies": [foe], "enemy_floor": [[-12, -27], [12, 3]]}, game, haunted)
assert kaemap.verify(haunted, game) == [], kaemap.verify(haunted, game)
both, night_ = tmp / "both", {"ambient": 8.0, "exposure": 0.0, "shade_exposure": 0.0}       # with [night_light] too: only the light's files differ
kaemap.build({**arena, "night_spawns": "stalchild", "enemies": [foe], "enemy_floor": [[-12, -27], [12, 3]], "night_light": night_}, game, both)
assert kaemap.verify(both, game) == [], kaemap.verify(both, game)
one, two = ({p.relative_to(d / "romfs").as_posix(): p.read_bytes() for p in (d / "romfs").rglob("*") if p.is_file()} for d in (haunted, both))
assert {k for k in one | two if one.get(k) != two.get(k)} == {nightlight.PACK, nightlight.WORLD.format(scene), bt.RSTB, new(bt.DEKU_BANC)}
was, now = (byml.loads(x[new(bt.DEKU_BANC)]) for x in (one, two))
assert {k for k in was | now if was.get(k) != now.get(k)} == {"WorldMgrName"} and now["EnemyAutoPlacementParams"]
spawner = byml.loads((haunted / "romfs" / new(bt.DEKU_BANC)).read_bytes())["EnemyAutoPlacementParams"]
assert spawner == kaemap.SPAWNERS["stalchild"]
placed = [a for a in byml.read(haunted / "romfs" / new(bt.DEKU_S), game.dicts)["Actors"] if a["Gyaml"] == "Enemy_X"]
assert len(placed) == 1 and np.allclose(placed[0]["Translate"], np.add(bt.SPAWN, foe["at"]))
mesh = zsmod.unzs((haunted / "romfs" / new(kaemap.NAVMESH)).read_bytes(), game.dicts)[0]
at = navmesh.LAYOUT[navmesh.VERTICES][0]
corners = np.frombuffer(mesh, "<f4", 16, at).reshape(4, 4)[:, :3] - np.float32(bt.SPAWN)
assert np.allclose(corners, [(12, 0, -27), (12, 0, 3), (-12, 0, 3), (-12, 0, -27)], atol=1e-4), corners
edges = np.frombuffer(mesh, "<i4", 24, navmesh.LAYOUT[navmesh.EDGES][0]).reshape(4, 6)
assert all(edges[k][1] == edges[(k + 1) % 4][0] for k in range(4)), "the edges must go round the face"
assert len(mesh) == navmesh.SIZE and struct.unpack_from("<I", mesh, navmesh.ITEMS + 12 * navmesh.EDGES + 8)[0] == 4
try:
    navmesh.flat(bytes(navmesh.SIZE), (0, 0), (1, 1), 0)
    raise AssertionError("accepted another version's file")
except ValueError:
    pass
# joined faces and the game's own wall as a ramp (`static`): only the walking mesh and one placed actor are new
stepped, plain = layout(fits(UP) + STEP_MAP + "static = true\n"), layout(STEP_MAP.split("[[enemy_ramp]]")[0])
kaemap.build(stepped, game, tmp / "stepped")
kaemap.build(plain, game, tmp / "plain")
assert kaemap.verify(tmp / "stepped", game) == [], kaemap.verify(tmp / "stepped", game)
one, two = ({p.relative_to(d / "romfs").as_posix(): p.read_bytes() for p in (d / "romfs").rglob("*") if p.is_file()}
            for d in (tmp / "plain", tmp / "stepped"))
static, walking = (rel.replace(bt.DEKU, stepped["scene"]) for rel in (bt.DEKU_S, kaemap.NAVMESH))
assert {k for k in one | two if one.get(k) != two.get(k)} - {bt.RSTB} == {static, walking}
bars = [a for a in byml.read(tmp / "stepped/romfs" / static, game.dicts)["Actors"] if a["Gyaml"] == kaemap.ENEMY_WALL]
assert len(bars) == 1 and np.allclose(np.subtract(bars[0]["Translate"], bt.SPAWN), [0, -0.1, 2], atol=1e-5)
assert np.allclose(bars[0]["Rotate"], [np.pi / 4, 0, 0]) and np.allclose(bars[0]["Scale"], [4, 1.1 * 2 ** 0.5, 1.1 * 2 ** 0.5 / 0.3])
path = tmp / "stepped/romfs" / walking
raw = zsmod.unzs(path.read_bytes(), game.dicts)[0]
got = navmesh.read(raw)
assert len(got["faces"]) == 3 and np.allclose(np.subtract(sorted(got["vertices"]), bt.SPAWN), sorted({p for f in UP for p in f}), atol=1e-4)
bent = bytearray(raw)
bent[navmesh.AT[navmesh.EDGES] + 12:navmesh.AT[navmesh.EDGES] + 16] = struct.pack("<i", 7)
path.write_bytes(zsmod.zs(bytes(bent), byml.frame_dict_id(path), game.dicts))
assert any("the walking mesh" in x for x in kaemap.verify(tmp / "stepped", game))
# the same on a model: a mesh host, the enemy and its floor in one map (the mesh is invisible: no stone model in the dump)
phsh = kaemap.phsh
kind = struct.pack(">I", 12) + b"TYPE" + bytes(4)
head = bytearray(0xA0)
head[0x18] = 7
stone = phsh.generate([(0, 0, 0), (0, 0, 1), (1, 0, 0)], [(0, 1, 2)], kind, bytes(head), bytes(16), b"\xff" * 16)
put(kaemap.PHSH.format(kaemap.kaemesh.FMDB), stone)
# an enemy_ramp with a body of our own: one more mesh host, whose rigid body only touches enemies. The other hosts keep the flag's
stepped = layout(fits(UP) + STEP_MAP)
kaemap.build(stepped, game, tmp / "ridge")
assert kaemap.verify(tmp / "ridge", game) == [], kaemap.verify(tmp / "ridge", game)
two = {p.relative_to(tmp / "ridge/romfs").as_posix(): p.read_bytes() for p in (tmp / "ridge/romfs").rglob("*") if p.is_file()}
bar = f"{stepped['scene']}_EnemyRamp_00"
bar_pack = f"Pack/Actor/{bar}.pack.zs"
assert {k for k in one | two if one.get(k) != two.get(k)} - {bt.RSTB} == {static, walking, bt.ACTORINFO, bt.GAMEACTORINFO, bar_pack, kaemap.PHSH.format(bar)}
there = byml.loads(zsmod.unzs(two[static], game.dicts)[0])["Actors"]
assert sum(a["Gyaml"] == bar for a in there) == 1 and not any(a["Gyaml"] == kaemap.ENEMY_WALL for a in there)
was = byml.loads(zsmod.unzs(one[static], game.dicts)[0])["Actors"]
assert [a["Hash"] for a in there if a["Gyaml"] != bar] == [a["Hash"] for a in was], "the other placement hashes stay"
sarc = zstool.Sarc(zsmod.unzs(two[bar_pack], game.dicts)[0])
own = kaemap.FLAG_BODY.replace(bt.FLAG, bar)
assert kaemap.FLAG_BODY not in {str(n) for n in sarc.names()}
assert byml.loads(sarc.read(own)) == {"MotionType": 7, "EnableLayerHitMask": "HitOnlyCharacter", "EnableSubLayerHitMask": "HitOnlyEnemy",
                                      "LayerEntity": "GroundHighRes", "SubLayerEntity": "AirWall"}
# without a MotionType the body is static, and a new map has no collision for it: verify says so
still = {str(n): sarc.read(n) for n in sarc.names()}
still[own] = byml.dumps(kaemap.ENEMY_BODY)
(tmp / "ridge/romfs" / bar_pack).write_bytes(zsmod.zs(zsmod.sarc_pack(still), 4, game.dicts))
assert any("static body" in x for x in kaemap.verify(tmp / "ridge", game))
hill = layout(routes([-4, -4], [4, 4]).replace('"s.obj"', '"s.obj"\nvisible = false') + "surface = 'grass'\n" + enemy([2, 0, -2]))
assert kaemap.check_map(hill)[0] == []
sloped = tmp / "sloped"
kaemap.build(hill, game, sloped)
assert kaemap.verify(sloped, game) == [], kaemap.verify(sloped, game)
placed = byml.read(sloped / "romfs" / kaemap.bt.DEKU_S.replace(bt.DEKU, hill["scene"]), game.dicts)["Actors"]
foe = [a for a in placed if a["Gyaml"] == "Enemy_X"]
assert len(foe) == 1 and np.allclose(foe[0]["Translate"], np.add(bt.SPAWN, [2, 0, -2]))
hill_host = next(a for a in placed if "_Mesh_" in a["Gyaml"])
renamed = tmp / "renamed"
kaemap.build({**hill, "scene": "Zz_" + hill["scene"]}, game, renamed)      # Zz_ renames the scene, not its mesh host
assert kaemap.verify(renamed, game) == [] and (renamed / f"romfs/Pack/Actor/{hill_host['Gyaml']}.pack.zs").is_file()
for p in (p for p in sloped.rglob("*.zs") if "ResourceSizeTable" not in p.name):
    other = renamed / mapdiff.rename(p.relative_to(sloped).as_posix(), old, "Zz_" + old)
    assert mapdiff.compare(*(zsmod.unzs(f.read_bytes(), game.dicts)[0] for f in (p, other)), old, "Zz_" + old) == [], p.name
assert mapdiff.rename("A/A_Host_00 A_Mesh_00 A_M_grass", "A", "Zz_A") == "Zz_A/A_Host_00 A_Mesh_00 A_M_grass"
shape = phsh.split(zsmod.unzs((sloped / "romfs" / kaemap.PHSH.format(hill_host["Gyaml"])).read_bytes(), game.dicts)[0])
corners = phsh.triangles(shape)[0] / 512 + hill_host["Translate"] - np.array(bt.SPAWN)
assert len(corners) == 4 and np.allclose((corners.min((0, 1)), corners.max((0, 1))), ((-5, 0, -15), (5, 5, 5)), atol=0.01)
assert set(struct.unpack("<4I", shape["mat"])) == {kaemap.SURFACES["grass"], 0}
mesh = zsmod.unzs((sloped / "romfs" / kaemap.NAVMESH.replace(bt.DEKU, hill["scene"])).read_bytes(), game.dicts)[0]
corners = np.frombuffer(mesh, "<f4", 16, at).reshape(4, 4)[:, :3] - np.float32(bt.SPAWN)
assert np.allclose(corners, [(4, 0, -4), (4, 0, 4), (-4, 0, 4), (-4, 0, -4)], atol=1e-4), corners
# a block world in a whole build. The made-up dump has no stone model, so the model files are stand-ins here
def stand_in(game, name, look, part, shared=None, sharp=False):
    calls.append((name, shared, look["albedo"].size, len(part["p"]), float(np.abs(part["p"] * 2 % 1).max()), sharp, np.asarray(look["albedo"]).max()))
    return ({f"Pack/Actor/{name}.pack.zs": (files_of_host, 4), f"Model/{name}.bfres.zs": (b"model", 1)}, {}, {}, lambda r: r.update(LoadRadius=500.0))


try:
    import PIL  # noqa: F401
except ImportError:
    print("kaemap: no pillow, so the block world's build wasn't tested")
else:
    calls, real = [], kaemap.model_actor
    files_of_host = zsmod.unzs((r / f"Pack/Actor/{host['Gyaml']}.pack.zs").read_bytes(), game.dicts)[0]
    kaemap.model_actor, kaemap._verify_host, keep = stand_in, lambda *a: [], kaemap._verify_host
    wide = world(grid=np.tile(grid, (4, 1, 4)), text="chunk = 8\n")
    kaemap.build(wide, game, tmp / "wide")
    assert kaemap.verify(tmp / "wide", game) == [], kaemap.verify(tmp / "wide", game)
    calls, first = [], calls
    high = plateau(*top, enemy([6, 2, 0]))[3]                                              # enemies on the plateau: their floor is up there
    kaemap.build(high, game, tmp / "high")
    assert kaemap.verify(tmp / "high", game) == [], kaemap.verify(tmp / "high", game)
    mesh = zsmod.unzs((tmp / "high/romfs" / kaemap.NAVMESH.replace(bt.DEKU, high["scene"])).read_bytes(), game.dicts)[0]
    corners = np.frombuffer(mesh, "<f4", 16, at).reshape(4, 4)[:, :3] - np.float32(bt.SPAWN)
    assert np.allclose(corners, [(8.6, 2, -2.6), (8.6, 2, 2.6), (3.4, 2, 2.6), (3.4, 2, -2.6)], atol=1e-4), corners
    try:
        kaemap.build({**high, "enemy_floor": [[2, -2.6], [8.6, 2.6]]}, game, tmp / "bad")
        raise AssertionError("built an enemy_floor that isn't level")
    except kaemap.MapError:
        pass
    calls = first
    kaemap.model_actor, kaemap._verify_host = real, keep
    tag = wide["scene"]
    assert [c[:3] for c in calls] == [(f"{tag}_Blocks_{i:02d}", f"{tag}_Blocks_00" if i else None, (512, 512)) for i in range(4)]
    assert {c[5:] for c in calls} == {(True, kaeblocks.dimmed(np.array([200], np.uint8), 0.5)[0])}
    assert sum(c[3] for c in calls) == sum(len(a["p"]) for a in kaemap.block_models(wide)) and max(c[4] for c in calls) == 0
    there = [a for a in byml.read(tmp / "wide/romfs" / bt.DEKU_D.replace(bt.DEKU, tag), game.dicts)["Actors"] if "_Blocks_" in a["Gyaml"]]
    assert len(there) == 4 and bt.CUBE not in {a["Gyaml"] for a in there}
assert mapdiff.rename("A_Blocks_00 A", "A", "Zz_A") == "A_Blocks_00 Zz_A"
mixed = tmp / "mixed"
kaemap.build({**arena, "lighting": "mixed"}, game, mixed)
assert kaemap.verify(mixed, game) == []
assert "EnvSetName" not in byml.loads((mixed / "romfs" / new(bt.DEKU_BANC)).read_bytes())


def broken(rel, change, expect):
    """Change one file of the good mod; verify must name the problem, and be clean again after."""
    p = r / rel
    good = p.read_bytes()
    if change is None:
        p.unlink()
    else:
        obj = byml.loads(zsmod.unzs(good, game.dicts)[0])
        change(obj)
        byml.write(obj, p, byml.frame_dict_id(p) if rel.endswith(".zs") else None, game.dicts)
    found = " / ".join(kaemap.verify(mod, game))
    p.write_bytes(good)
    assert expect in found, f"{rel}: expected {expect!r}, got {found!r}"


def drop(gyaml):
    return lambda t: t.update(Actors=[a for a in t["Actors"] if gyaml not in a["Gyaml"]])


broken(new(bt.DEKU_S), lambda t: t.update(FilePath=BANC), "FilePath")
broken(new(bt.DEKU_S), drop("DestinationAnchor"), "no DestinationAnchor placed")
broken(new(bt.DEKU_S), lambda t: t.update(AiGroups=[]), "no way out")
broken(new(bt.DEKU_S), drop("Area"), "no way out")
broken(new(bt.DEKU_S), drop("_Host_"), "no collision hosts")
broken(new(bt.DEKU_S), lambda t: t["Actors"].append(t["Actors"][0]), "share a Hash")
broken(new(bt.DEKU_D), lambda t: t["Actors"].append(actor("Typo_Actor", 12345)), "Typo_Actor: a new actor without a pack")
broken(bt.GAMEBANCINFO, lambda t: t.reverse(), "not sorted")
broken(bt.GAMEBANCINFO, lambda t: t.__delitem__(slice(None)), "no row for")
broken(bt.STARTPOS, lambda t: t.pop(scene), "no entry for")
broken(bt.KOKIRI, drop(DOOR), "no door in Kokiri Forest")
broken(f"Pack/Actor/{host['Gyaml']}.pack.zs", None, "a new actor without a pack")
broken(new(bt.DEKU_AABB), None, "missing")
size_table = r / bt.RSTB
good = size_table.read_bytes()
shutil.copy(romfs / bt.RSTB, size_table)              # the game's own table: nothing new has an entry
found = " / ".join(kaemap.verify(mod, game))
size_table.write_bytes(good)
assert "crash, S1 / S2" in found and "crash, B5" in found
assert kaemap.verify(mod, game) == []
shutil.rmtree(tmp)
print("kaemap: ok")
