#!/usr/bin/env python3
"""Build a custom map from a small text file, and check it without starting the game.

    python3 tools/kaemap.py check   maps/arena.toml                                   the layout only, no game files
    python3 tools/kaemap.py preview maps/arena.toml arena.png                         a picture of it (needs pillow)
    python3 tools/kaemap.py build   maps/arena.toml --romfs <your dump> --out <dir>   the mod, then `verify`
    python3 tools/kaemap.py verify  <mod dir> --romfs <your dump>                     read a built mod back

The map becomes a scene of its own behind Kokiri Forest's Deku Tree door, made the way test S22 was (docs/custom-maps.md,
"Making a new scene"). `verify` looks for the mistakes that crashed or stalled the game in those tests. It can't show
that a map loads: only the game can. Format and limits: docs/map-builder.md.

Boxes use the game's stone block. `[[mesh]]` brings in your own models (OBJ) with your own textures and collision that
follows the model (tools/kaemesh.py, tools/phsh.py). `[blocks]` brings in a Minecraft-style block world as a few large
models with box collision (tools/kaeblocks.py).

Needs Python 3.11 and: pip install zstandard numpy (with your own models also: pillow astc-encoder-py)
"""
import argparse
import re
import struct
import sys
import tomllib
from collections import deque
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "mods" / "custom-map-tests")]
import build_tests as bt  # noqa: E402  (the parts of the map tests that are known to work in the game)
import blockwalk  # noqa: E402
import byml  # noqa: E402
import kaeblocks  # noqa: E402
import kaemesh  # noqa: E402
import navfile  # noqa: E402
import navmesh  # noqa: E402
import nightlight  # noqa: E402
import phsh  # noqa: E402
import zsmod  # noqa: E402
import zstool  # noqa: E402

HOST_BOXES = 950        # boxes per collision host: 1,022 parts work, 1,031 don't (B28, B29)
HOST_SPAN = 80.0        # metres a host's part may span; the hosts' CalcRadius is 100
NEAR_BLOCKS = 6000      # blocks drawn at once: cut off at about 6,400 within the block's 80 m (S30)
NEAR = 80.0
OBJECT_LIST = 17550     # objects near Link the game keeps; the rest are skipped, maybe the exit door too: then he never arrives
MAX_NEARBY = 15000      # refused above this: room for what the game adds itself. 17,003 loaded 3 of 3 (S40), 21,002 1 of 3 (S41)
MANY_NEARBY = 12000     # a warning above this
LIST_REACH = 190.0      # the stone block's LoadRadius 180 + 10: how near counts
SCENE_OBJECTS = 60      # the entrance's own: anchors, start points, the exit door and its trigger
STEP = 0.3              # a step Link walks up (0.25 m stairs: B23)
HEADROOM = 1.8
INSET = 0.1             # how far the gap-closing blocks inside a box stay behind its faces
ENTRANCE = {"DestinationAnchor", "MapIconEntranceAnchor", "FieldAndDungeonEntranceEventRequestActor"}   # S19, S22
EXIT = "FieldAndDungeonEntranceEventRequestActor"
FIELD_BANC = "Banc/GameBancParam/HyruleField_Child.game__banc__GameBancParam.bgyml"
FIELD_LIGHT = ("RenderingMode", "EnvSetName", "EnvEffectType", "CloudEnvType", "SceneShadowSetting")
WAY_OUT = [(0.0, 3.5), (0.0, 9.0)]   # x, z: from inside the exit's trigger area to where the game walks Link as he leaves
SURFACES = {"dirt": 1, "grass": 2, "sand": 3, "snow": 5, "stone": 7, "metal": 10, "wood": 14, "ice": 15}   # numbers in
# the game's collision files, named after the pieces that use them (house floors 14, ladders 10, cliffs 7, ivy 2, ...)
PHSH = "Phive/Shape/Dcc/{}__Physical.Nin_Ounce_NVN2.bphsh.zs"
FLAG_BODY = f"Phive/RigidBodyEntityParam/{bt.FLAG}_Physical.phive__RigidBodyEntityParam.bgyml"
MODEL_VIEW = 400.0      # metres a model is drawn from (the stone block's own: 80)
MODEL_REACH = 64.0      # metres from the models' middle where a vertex is still exact to 3 cm
BLOCK_LIGHT = 0.5       # Minecraft's pictures are brighter than the game's own textures: pale at noon at full light (S43), right at half (S45, S46)
BLOCK_CHUNK = 48        # metres: a model's corners stay exact, and a hilly 48 x 48 piece fits the vertex limit
MESH_STEP = 0.5         # climb per 0.5 m cell that counts as walkable on a model: 45 degrees
NAVMESH = f"Phive/NavMesh/{bt.DEKU}.Nin_Ounce_NVN2.bphnm.zs"
SPAWNERS = {"stalchild": ["Work/Scene/Component/AutoPlacementMgrParam/Enemy_Stalchild.game__scene__AutoPlacementMgrParam.gyml"]}
ENEMY_STEP = 0.2        # metres: the game's EnemyBase takes a higher step for a wall (ThresholdStepHeightOffsetAsWall)
ENEMY_ROOM = 2.0        # metres free above a block world's enemy_floor: a Wolfos's model is 1.82 m tall (ActorInfo)
WALL_ROOM = 0.4         # metres enemy_floor should stay off blocks that stand beside it
WOOD, SOIL = "Material_Wood_Thick", "Material_Soil"   # what the boxes count as: Stalchildren don't rise through Wood or Stone
LAST_SCENE = "ZoraRiver_Child"      # the last row of the game's scene list (GameBancInfo, 1.1.1)
ENEMY_BODY = {"EnableLayerHitMask": "HitOnlyCharacter", "EnableSubLayerHitMask": "HitOnlyEnemy",   # what an enemy_ramp touches: as the
              "LayerEntity": "GroundHighRes", "SubLayerEntity": "AirWall"}   # game's AirWallEnemy, on a body that isn't static (H5, H6)
KEYS = {"enemy": {"actor", "at", "yaw"},
        "enemy_ramp": {"from", "to", "up"},
        "box": {"from", "to", "mirror", "visible", "solid"},
        "stairs": {"from", "to", "mirror", "visible", "solid", "steps", "up"},
        "mesh": {"file", "at", "visible", "solid"},
        "blocks": {"file", "at", "chunk", "brightness", "sharp"},
        "material": {"name", "albedo", "normal", "roughness", "surface"}}


class MapError(Exception):
    pass


# ---------------------------------------------------------------- the map file

def _mirrored(lo, hi, how):
    out = [(lo, hi)]
    for axis in how:
        i = "xyz".index(axis)
        for a, b in list(out):
            a2, b2 = list(a), list(b)
            a2[i], b2[i] = -b[i], -a[i]
            if (a2, b2) not in out:
                out.append((a2, b2))
    return out


def _stairs(lo, hi, steps, up):
    axis, sign = "xyz".index(up[1]), 1 if up[0] == "+" else -1
    depth, rise = (hi[axis] - lo[axis]) / steps, (hi[1] - lo[1]) / steps
    for k in range(steps):
        a, b = list(lo), list(hi)
        if sign > 0:
            a[axis], b[axis] = lo[axis] + k * depth, lo[axis] + (k + 1) * depth
        else:
            a[axis], b[axis] = hi[axis] - (k + 1) * depth, hi[axis] - k * depth
        b[1] = lo[1] + (k + 1) * rise
        yield a, b


def _materials(m, folder):
    out = {}
    for n, e in enumerate(m.get("material", []), 1):
        name = e.get("name", "")
        if set(e) - KEYS["material"] or not re.fullmatch(r"[A-Za-z0-9]{1,16}", name) or name in out:
            raise MapError(f"material {n}: needs a name of its own (up to 16 letters or digits); settings: "
                           + ", ".join(sorted(KEYS["material"])))
        if e.get("surface", "stone") not in SURFACES:
            raise MapError(f"material {name}: surface is one of {', '.join(SURFACES)}")
        rough = e.get("roughness", 0.8)
        for k in ("albedo", "normal", "roughness"):
            if isinstance(e.get(k), str) and not (folder / e[k]).is_file():
                raise MapError(f"material {name}: no file {folder / e[k]}")
        if not isinstance(e.get("albedo"), str) or not (isinstance(rough, str) or 0 <= rough <= 1):
            raise MapError(f"material {name}: needs albedo = <picture>, and roughness is a picture or 0 to 1")
        out[name] = {"albedo": folder / e["albedo"], "normal": folder / e["normal"] if "normal" in e else None,
                     "roughness": folder / rough if isinstance(rough, str) else float(rough),
                     "surface": SURFACES[e.get("surface", "stone")]}
    return out


def _meshes(m, folder, materials):
    out = []
    for n, e in enumerate(m.get("mesh", []), 1):
        if set(e) - KEYS["mesh"] or not isinstance(e.get("file"), str) or len(e.get("at", [0, 0, 0])) != 3:
            raise MapError(f"mesh {n}: needs file = <model.obj>; settings: {', '.join(sorted(KEYS['mesh']))}")
        if not (folder / e["file"]).is_file():
            raise MapError(f"mesh {n}: no file {folder / e['file']}")
        parts = kaemesh.read_obj(folder / e["file"])
        if not parts or set(parts) - set(materials):
            raise MapError(f"mesh {n}: {'no triangles' if not parts else 'no [[material]] for ' + ', '.join(sorted(set(parts) - set(materials)))}")
        for a in parts.values():
            a["p"] = a["p"] + np.array(e.get("at", [0, 0, 0]), float)
        out.append({"parts": parts, "visible": e.get("visible", True), "solid": e.get("solid", True)})
    return out


def _blocks(m, folder):
    """The `[blocks]` table -> {"world", "at", "chunk", "brightness", "sharp"}, or None without one."""
    e = m.get("blocks")
    if e is None:
        return None
    at, chunk = e.get("at", [0, 0, 0]) if isinstance(e, dict) else None, e.get("chunk", BLOCK_CHUNK) if isinstance(e, dict) else None
    if not isinstance(e, dict) or set(e) - KEYS["blocks"] or not isinstance(e.get("file"), str) or not isinstance(at, list) \
            or len(at) != 3 or not all(isinstance(v, (int, float)) for v in at) or type(chunk) is not int or not 8 <= chunk <= 64 \
            or type(e.get("sharp", True)) is not bool or type(e.get("brightness", BLOCK_LIGHT)) not in (int, float) \
            or not 0.1 <= e.get("brightness", BLOCK_LIGHT) <= 1:
        raise MapError("blocks: needs file = <blocks.npz>, and may have at = [x, y, z], chunk = 8 to 64, "
                       "brightness = 0.1 to 1 and sharp = true or false")
    if not (folder / e["file"]).is_file():
        raise MapError(f"blocks: no file {folder / e['file']}")
    try:
        world = kaeblocks.read(folder / e["file"])
    except ValueError as x:
        raise MapError(f"blocks: {x}") from None
    return {"world": world, "at": [float(v) for v in at], "chunk": chunk, "brightness": float(e.get("brightness", BLOCK_LIGHT)),
            "sharp": e.get("sharp", True)}


def block_models(m):
    """The block world's models, in metres from Link's arrival: [{"p", "n", "u"}]."""
    b = m.get("blocks")
    return [{**a, "p": a["p"] + b["at"]} for a in kaeblocks.chunks(b["world"], b["chunk"], kaemesh.MAX_VERTICES // 4)] if b else []


def models(m):
    """The visible meshes as one part per material: {material: {"p", "n", "u"}}."""
    out = {}
    for e in m["meshes"]:
        for name, a in e["parts"].items() if e["visible"] else ():
            out.setdefault(name, []).append(a)
    return {name: {k: np.concatenate([a[k] for a in v]) for k in "pnu"} for name, v in sorted(out.items())}


def solid_triangles(m):
    """The solid meshes' triangles (n, 3, 3) and each one's surface number."""
    got = [(a["p"], np.full(len(a["p"]), m["materials"][name]["surface"]))
           for e in m["meshes"] if e["solid"] for name, a in e["parts"].items()]
    return (np.concatenate([p for p, _ in got]), np.concatenate([s for _, s in got])) if got else (np.zeros((0, 3, 3)), np.zeros(0, int))


def _enemies(m):
    out = []
    for n, e in enumerate(m.get("enemy", []), 1):
        at, yaw = e.get("at"), e.get("yaw", 0)
        if set(e) - KEYS["enemy"] or not re.fullmatch(r"Enemy_\w+", str(e.get("actor"))) or not isinstance(at, list) \
                or len(at) != 3 or not all(isinstance(v, (int, float)) for v in at + [yaw]):
            raise MapError(f'enemy {n}: needs actor = "Enemy_..." and at = [x, y, z], and may have yaw = <degrees>')
        out.append({"actor": e["actor"], "at": [float(v) for v in at], "yaw": float(yaw)})
    return out


def _enemy_faces(m):
    faces = m.get("enemy_faces")
    if faces is None:
        return None
    if m.get("enemy_floor") is not None:
        raise MapError("enemy_floor and enemy_faces: use one of them")
    try:
        faces = [[tuple(float(v) for v in p) for p in f] for f in faces]
        if not faces or any(len(p) != 3 for f in faces for p in f) or not np.isfinite([v for f in faces for p in f for v in p]).all():
            raise TypeError
    except (TypeError, ValueError):
        raise MapError("enemy_faces is a list of faces, each a list of corners [x, y, z]") from None
    try:
        navmesh.join(faces)
    except ValueError as e:
        raise MapError(f"enemy_faces: {e}") from None
    return faces


def _enemy_ramps(m):
    out = []
    for n, e in enumerate(m.get("enemy_ramp", []), 1):
        where = f"enemy_ramp {n}"
        try:
            lo, hi = [float(v) for v in e["from"]], [float(v) for v in e["to"]]
        except (KeyError, TypeError, ValueError):
            raise MapError(f"{where}: needs from = [x, y, z], to = [x, y, z] and up") from None
        if set(e) - KEYS["enemy_ramp"] or len(lo) != 3 or len(hi) != 3 or not np.isfinite(lo + hi).all() or any(a >= b for a, b in zip(lo, hi)) \
                or e.get("up") not in ("+x", "-x", "+z", "-z"):
            raise MapError(f'{where}: every number in `from` must be below the one in `to`, and up is "+x", "-x", "+z" or "-z"')
        axis = "xyz".index(e["up"][1])
        if (hi[1] - lo[1]) - (hi[axis] - lo[axis]) > 1e-6:
            raise MapError(f"{where}: is steeper than 45 degrees, make it at least as long as it is high")
        out.append({"lo": lo, "hi": hi, "up": e["up"]})
    return out


def _enemy_hills(m, boxes, meshes, blocks):
    """`[enemy_hills]` -> {"area": [[x, z], [x, z]] or None, "ground": blockwalk.Ground, "at": where its grid's corner lies,
    "points", "faces": the walking mesh, "ramps": triangles}, in metres from Link's arrival. None without the setting."""
    e = m.get("enemy_hills")
    if e is None:
        return None
    if any(m.get(k) is not None for k in ("enemy_floor", "enemy_faces", "enemy_ramp")):
        raise MapError("enemy_hills finds its own ground and ramps: leave enemy_floor, enemy_faces and enemy_ramp out")
    if any(x["solid"] for x in meshes):
        raise MapError("enemy_hills only knows boxes and blocks, not solid models")
    area = None
    try:
        if set(e) - {"from", "to"} or len(e) == 1:
            raise TypeError
        if e:
            area = [[float(v) for v in e[k]] for k in ("from", "to")]
            if [len(v) for v in area] != [2, 2] or not np.isfinite(area).all() or any(a >= b for a, b in zip(*area)):
                raise TypeError
    except (TypeError, ValueError):
        raise MapError("enemy_hills is empty (the whole map) or has from = [x, z] and to = [x, z], the lower numbers in from") from None
    off = np.array(blocks["at"]) % 1 if blocks else np.zeros(3)
    full, touched, corner = blockwalk.voxels([(np.subtract(b["lo"], off), np.subtract(b["hi"], off)) for b in boxes if b["solid"]])
    at = corner + off
    inside = None
    if area:
        x, z = (at[i] + 0.5 + np.arange(full.shape[i]) for i in (0, 2))
        inside = ((x > area[0][0]) & (x < area[1][0]))[:, None] & ((z > area[0][1]) & (z < area[1][1]))[None]
    ground = blockwalk.Ground(full, touched, inside)
    ground.drop_small()
    if not ground.keep.any():
        raise MapError(f"enemy_hills: no ground there of {blockwalk.SMALLEST} blocks or more that is two blocks wide and has {blockwalk.ROOM} m free above it")
    points, faces = blockwalk.faces(ground)
    return {"area": area, "ground": ground, "at": at, "points": np.array(points) + at, "faces": faces, "ramps": blockwalk.ramps(ground) + at}


def hill_height(hills, x, y, z):
    """The height enemies stand at at x, z, within 1.5 m of y -> (height, is it a slope?), or None where they can't walk."""
    ground, (bx, by, bz) = hills["ground"], np.array([x, y, z]) - hills["at"]
    column = np.flatnonzero(ground.keep & (ground.cells[:, 0] == np.floor(bx)) & (ground.cells[:, 2] == np.floor(bz)))
    for i in column:
        h = blockwalk.slope_at(ground, i, bx % 1, bz % 1)
        if abs(h - by) <= 1.5:
            return float(h + hills["at"][1]), bool(ground.raised[i].any())
    return None


def ramp_top(ramp):
    """An enemy_ramp's slope as two triangles facing up."""
    lo, hi, axis = ramp["lo"], ramp["hi"], "xyz".index(ramp["up"][1])
    high = hi[axis] if ramp["up"][0] == "+" else lo[axis]
    a, b, c, d = [(x, hi[1] if (x, z)[axis // 2] == high else lo[1], z)
                  for x, z in ((lo[0], lo[2]), (lo[0], hi[2]), (hi[0], hi[2]), (hi[0], lo[2]))]
    return np.array([(a, b, c), (a, c, d)], float)


def ramp_triangles(ramp):
    """An enemy_ramp's slope and its two sides, facing out. The step covers its back."""
    lo, hi, axis = ramp["lo"], ramp["hi"], "xyz".index(ramp["up"][1])
    foot, top = (lo[axis], hi[axis]) if ramp["up"][0] == "+" else (hi[axis], lo[axis])
    out = list(ramp_top(ramp))
    for side, sign in ((lo[2 - axis], -1), (hi[2 - axis], 1)):
        tri = np.zeros((3, 3))
        tri[:, 2 - axis], tri[:, axis], tri[:, 1] = side, (foot, top, top), (lo[1], hi[1], lo[1])
        out.append(tri if np.cross(tri[1] - tri[0], tri[2] - tri[0])[2 - axis] * sign > 0 else tri[::-1])
    return np.array(out)


def enemy_ramp_triangles(m):
    """All of a map's enemy_ramps."""
    got = [ramp_triangles(r) for r in m.get("enemy_ramps") or []]
    return np.concatenate(got) if got else np.zeros((0, 3, 3))


def scene_name(name):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{2,39}", name) or bt.DEKU in name:
        raise MapError("scene: 3 to 40 letters, digits or _, starting with a letter, and not the Deku Tree's name")
    return name


def box_material(m):
    """The collision preset of the map's boxes: its own choice, or soil where Stalchildren should rise (N5), else wood."""
    return m.get("box_material") or (SOIL if m["night_spawns"] else WOOD)


def load_map(path):
    """-> {"scene", "name", "tile", "boxes": [{"lo", "hi", "visible", "solid"}], "materials", "meshes",
    "night_spawns", "enemies": [{"actor", "at", "yaw"}], "enemy_floor": [[x, z], [x, z]] or None,
    "enemy_faces": [[(x, y, z), ...], ...] or None, "enemy_ramps": [{"lo", "hi", "up"}],
    "enemy_hills": see _enemy_hills}, all in metres from Link's arrival."""
    m = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    unknown = set(m) - {"scene", "name", "tile", "lighting", "night_spawns", "enemy", "enemy_floor", "enemy_faces", "enemy_ramp", "enemy_hills", "box", "stairs",
                        "box_material", "mesh", "material", "blocks", "night_light"}
    if unknown:
        raise MapError(f"unknown setting: {', '.join(sorted(unknown))}")
    scene = scene_name(m.get("scene") or "Zz_" + re.sub(r"[^A-Za-z0-9]+", "_", m.get("name", "")))
    if not re.fullmatch(r"\w+", m.get("box_material", WOOD)):
        raise MapError(f'box_material is one of the game\'s collision presets, such as "{SOIL}"')
    tile = float(m.get("tile", 4.0))
    if tile <= 0:
        raise MapError("tile must be above 0")
    if m.get("lighting", "field") not in ("mixed", "field"):
        raise MapError('lighting is "mixed" or "field"')
    try:
        night_light = nightlight.settings(m.get("night_light"))
    except ValueError as e:
        raise MapError(str(e)) from None
    boxes = []
    for kind in ("box", "stairs"):
        for n, e in enumerate(m.get(kind, []), 1):
            where = f"{kind} {n}"
            if set(e) - KEYS[kind]:
                raise MapError(f"{where}: unknown setting: {', '.join(sorted(set(e) - KEYS[kind]))}")
            try:
                lo, hi = [float(v) for v in e["from"]], [float(v) for v in e["to"]]
            except (KeyError, TypeError, ValueError):
                raise MapError(f"{where}: needs from = [x, y, z] and to = [x, y, z]") from None
            if len(lo) != 3 or len(hi) != 3 or not all(np.isfinite(lo + hi)) or any(a >= b for a, b in zip(lo, hi)):
                raise MapError(f"{where}: every number in `from` must be below the one in `to`")
            mirror = e.get("mirror", "")
            if mirror not in ("", "x", "z", "xz"):
                raise MapError(f'{where}: mirror is "x", "z" or "xz"')
            parts = [(lo, hi)]
            if kind == "stairs":
                if e.get("up") not in ("+x", "-x", "+z", "-z") or not isinstance(e.get("steps"), int) or e["steps"] < 1:
                    raise MapError(f'{where}: needs steps = <1 or more> and up = "+x", "-x", "+z" or "-z"')
                parts = list(_stairs(lo, hi, e["steps"], e["up"]))
            for a, b in parts:
                for a2, b2 in _mirrored(a, b, mirror):
                    boxes.append({"lo": a2, "hi": b2, "visible": e.get("visible", True), "solid": e.get("solid", True)})
    materials = _materials(m, Path(path).parent)
    meshes = _meshes(m, Path(path).parent, materials)
    blocks = _blocks(m, Path(path).parent)
    if blocks:                                             # its collision: invisible boxes like any others
        boxes += [{"lo": np.add(a, blocks["at"]).tolist(), "hi": np.add(b, blocks["at"]).tolist(), "visible": False, "solid": True}
                  for a, b in kaeblocks.solids(blocks["world"]["grid"], blocks["chunk"])]
    if not any(b["solid"] for b in boxes + meshes):
        raise MapError("the map has nothing solid")
    if m.get("night_spawns") not in (None, *SPAWNERS):
        raise MapError(f"night_spawns is one of: {', '.join(SPAWNERS)}")
    ground = m.get("enemy_floor")
    if ground is not None:
        try:
            ground = [[float(v) for v in ground[k]] for k in ("from", "to")]
            if [len(v) for v in ground] != [2, 2] or any(a >= b for a, b in zip(*ground)):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise MapError("enemy_floor needs from = [x, z] and to = [x, z], the lower numbers in from") from None
    return {"box_material": m.get("box_material"), "night_spawns": m.get("night_spawns"), "enemies": _enemies(m), "enemy_floor": ground,
            "enemy_faces": _enemy_faces(m), "enemy_ramps": _enemy_ramps(m),
            "enemy_hills": _enemy_hills(m, boxes, meshes, blocks),
            "scene": scene, "name": m.get("name", scene), "tile": tile, "lighting": m.get("lighting", "field"), "night_light": night_light, "boxes": boxes,
            "materials": materials, "meshes": meshes, "blocks": blocks}


def tiles(m):
    """The visible blocks: each box cut into pieces of at most `tile` metres, so the stone isn't stretched far."""
    out = []
    for b in (b for b in m["boxes"] if b["visible"]):
        lo, hi = np.array(b["lo"]), np.array(b["hi"])
        n = np.maximum(np.ceil((hi - lo) / m["tile"] - 1e-9), 1).astype(int)
        size = (hi - lo) / n
        for i in np.ndindex(*n):
            out.append((tuple(lo + size * i), tuple(lo + size * (np.array(i) + 1))))
    return out


def fillers(m):
    """Blocks inside the visible boxes that close the thin gaps between their tiles (the stone's edges are recessed, and
    sky showed through: 21 Dec). They're cut halfway between the tiles' joints, stay INSET behind the box's faces, and
    reach into whatever block is next door, so a joint never has one behind it."""
    vis = [(np.array(b["lo"]), np.array(b["hi"])) for b in m["boxes"] if b["visible"]]

    def covered(lo, hi, axis, at):
        """Is the face lo..hi, moved to `at` along `axis`, all inside visible boxes? (checked at 3 x 3 points)"""
        side = [i for i in range(3) if i != axis]
        for u in (0.01, 0.5, 0.99):
            for v in (0.01, 0.5, 0.99):
                p = np.empty(3)
                p[axis] = at
                p[side] = lo[side] + (hi - lo)[side] * (u, v)
                if not any((l2 <= p).all() and (p <= h2).all() for l2, h2 in vis):
                    return False
        return True

    out = []
    for lo, hi in vis:
        if (hi - lo).min() < 4 * INSET:
            continue
        cuts = []
        for i in range(3):
            n = max(int(np.ceil((hi[i] - lo[i]) / m["tile"] - 1e-9)), 1)
            size = (hi[i] - lo[i]) / n
            cuts.append([lo[i]] + ([lo[i] + size * (k + 0.5) for k in range(n)] if n > 1 else []) + [hi[i]])
        for idx in np.ndindex(*(len(c) - 1 for c in cuts)):
            a = np.array([cuts[i][k] for i, k in enumerate(idx)])
            b = np.array([cuts[i][k + 1] for i, k in enumerate(idx)])
            a2, b2 = a.copy(), b.copy()
            for i in range(3):
                if a[i] == lo[i]:
                    a2[i] += next((-r for r in (0.3, 0.1) if covered(a, b, i, a[i] - r) and covered(a, b, i, a[i] - r / 2)), INSET)
                if b[i] == hi[i]:
                    b2[i] -= next((-r for r in (0.3, 0.1) if covered(a, b, i, b[i] + r) and covered(a, b, i, b[i] + r / 2)), INSET)
            out.append((tuple(a2), tuple(b2)))
    return out


def host_parts(boxes):
    """Split [(lo, hi)] into groups one collision host can carry."""
    lo, hi = np.min([b[0] for b in boxes], 0), np.max([b[1] for b in boxes], 0)
    if len(boxes) <= HOST_BOXES and max(hi[0] - lo[0], hi[2] - lo[2]) <= HOST_SPAN or len(boxes) == 1:
        return [boxes]
    axis = 0 if hi[0] - lo[0] >= hi[2] - lo[2] else 2
    order = sorted(boxes, key=lambda b: b[0][axis] + b[1][axis])
    half = len(order) // 2
    return host_parts(order[:half]) + host_parts(order[half:])


def mesh_parts(tris):
    """Split triangles into groups (index arrays) one collision host can carry."""
    todo, out = [np.arange(len(tris))], []
    while todo:
        ix = todo.pop()
        mid = tris[ix].mean(1)
        span = np.ptp(mid, axis=0)[[0, 2]]
        if span.max() <= HOST_SPAN or len(ix) == 1:
            out.append(ix)
            continue
        order = ix[np.argsort(mid[:, 0 if span[0] >= span[1] else 2], kind="stable")]
        todo += [order[len(ix) // 2:], order[:len(ix) // 2]]
    return out


# ---------------------------------------------------------------- checks on the layout

def surfaces(tris, xs, zs):
    """Where vertical lines at each (x, z) of the grid cross the triangles: {(i, j): [(height, faces up)]}."""
    out = {}
    for t in tris:
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = t
        det = (z1 - z0) * (x2 - x0) - (x1 - x0) * (z2 - z0)       # above 0: the triangle faces up
        if abs(det) < 1e-9:
            continue
        i0, i1 = np.searchsorted(xs, (min(x0, x1, x2), max(x0, x1, x2)))
        j0, j1 = np.searchsorted(zs, (min(z0, z1, z2), max(z0, z1, z2)))
        for i in range(i0, i1):
            for j in range(j0, j1):
                a = ((zs[j] - z0) * (x2 - x0) - (xs[i] - x0) * (z2 - z0)) / det
                b = ((z1 - z0) * (xs[i] - x0) - (x1 - x0) * (zs[j] - z0)) / det
                if a >= -1e-9 and b >= -1e-9 and a + b <= 1 + 1e-9:
                    out.setdefault((i, j), []).append((y0 + a * (y1 - y0) + b * (y2 - y0), det > 0))
    return out


def walkable(boxes, cell=0.5, tris=()):
    """(floor area Link can walk to from the spawn, all floor area with headroom, whether he reaches the way out), in m2.
    Steps up to STEP (on models: slopes up to 45 degrees); he may drop."""
    lo = np.min([b[0] for b in boxes] + [np.min(t, 0) for t in tris], 0)
    hi = np.max([b[1] for b in boxes] + [np.max(t, 0) for t in tris], 0)
    rise = MESH_STEP if len(tris) else STEP
    nx, nz = int(np.ceil((hi[0] - lo[0]) / cell)), int(np.ceil((hi[2] - lo[2]) / cell))
    if nx * nz > 1_000_000:
        return None
    columns = {}
    for a, b in boxes:
        x0, x1 = (int(np.ceil((v - lo[0]) / cell - 0.5)) for v in (a[0], b[0]))
        z0, z1 = (int(np.ceil((v - lo[2]) / cell - 0.5)) for v in (a[2], b[2]))
        for x in range(x0, x1):
            for z in range(z0, z1):
                columns.setdefault((x, z), []).append((a[1], b[1]))
    floors = {c: sorted({t for _, t in s if not any(lo2 < t + HEADROOM and hi2 > t + 1e-6 for lo2, hi2 in s)})
              for c, s in columns.items()}
    if len(tris):
        crossed = surfaces(tris, lo[0] + (np.arange(nx) + 0.5) * cell + 1e-4, lo[2] + (np.arange(nz) + 0.5) * cell + 1e-4)
        for c, s in crossed.items():
            solid = columns.get(c, [])
            free = lambda t: not any(t + 0.05 < y < t + HEADROOM for y, _ in s) and not any(   # noqa: E731
                a < t + HEADROOM and b > t + 1e-6 for a, b in solid)
            own = [t for t in floors.get(c, []) if free(t)]
            floors[c] = sorted(set(own + [y for y, up in s if up and free(y)]))
    start = (int(-lo[0] // cell), int(-lo[2] // cell))
    below = [t for t in floors.get(start, []) if t <= 0.01]
    seen = {(start, max(below))} if below else set()
    todo = deque(seen)
    while todo:
        (x, z), y = todo.popleft()
        for c in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            can = [t for t in floors.get(c, []) if t <= y + rise + 1e-6]
            if can and (c, max(can)) not in seen:
                seen.add((c, max(can)))
                todo.append((c, max(can)))
    out = all(any(((int((x - lo[0]) // cell), int((z - lo[2]) // cell)), t) in seen
                  for t in floors.get((int((x - lo[0]) // cell), int((z - lo[2]) // cell)), []) if abs(t) < 0.5)
              for x, z in WAY_OUT)
    return len(seen) * cell ** 2, sum(len(f) for f in floors.values()) * cell ** 2, out


def crossings(tris, x, z):
    """Where a vertical line at (x, z) crosses the triangles: [(height, faces up)] from the bottom up."""
    return sorted(surfaces(tris, np.array([x + 1e-5]), np.array([z + 1e-5])).get((0, 0), []))


def enemy_spot(solid, tris, x, y, z):
    """What is wrong with (x, y, z) as a place for an enemy, on boxes or on the models' own collision. Boxes are looked up
    just beside the point, on all four sides: on a seam or an edge the point itself is in none of them, or in several."""
    bad = []
    cross = crossings(tris, x, z)
    beside = [[(lo[1], hi[1]) for lo, hi in solid if lo[0] < px < hi[0] and lo[2] < pz < hi[2]]
              for px in (x - 0.01, x + 0.01) for pz in (z - 0.01, z + 0.01)]
    model = [h for h, up in cross if up and h <= y + 0.01]
    over = min(([t for _, t in c if t <= y + 0.01] + model for c in beside), key=lambda c: max(c, default=-np.inf))   # the lowest side
    near = [h for h in over if y - h <= 1]
    above = next(((h, up) for h, up in cross if h > y + 0.01), None)
    if above and above[1] and (not near or above[0] - y < HEADROOM):   # the next face overhead looks up: under the ground
        bad.append(f"inside a solid model or under the ground, which is at y {above[0]:.2f} there")
    elif not near:
        bad.append("no solid ground within 1 m under it" + (f": the ground is at y {max(over):.2f} there" if over else ""))
    if any(a < y + 0.5 and b > y + 0.01 for c in beside for a, b in c):
        bad.append("inside a solid box")
    return bad


def enemy_ground(solid, tris, lo, hi):
    """What is wrong with the rectangle lo to hi (x, z) as `enemy_floor`, which is one level face at y 0. On models the
    ground has to be within ENEMY_STEP of it everywhere, with nothing solid standing on it."""
    (x0, z0), (x1, z1) = lo, hi
    xs, zs = (np.linspace(a + 1e-4, b - 1e-4, max(40, min(int((b - a) / 0.25) + 2, 400)) if len(tris) else 40)
              for a, b in ((x0, x1), (z0, z1)))
    level = np.zeros((len(xs), len(zs)), bool)               # is there a box with its top at y 0 or higher?
    for a, b in solid:
        if a[1] < 0 and b[1] >= -0.01:
            level |= ((xs >= a[0]) & (xs <= b[0]))[:, None] & ((zs >= a[2]) & (zs <= b[2]))
    if not len(tris):
        return [] if level.all() else ["enemy_floor reaches past the ground at y 0"]
    low, high = tris.min(1), tris.max(1)
    near = tris[(high[:, 0] >= x0) & (low[:, 0] <= x1) & (high[:, 2] >= z0) & (low[:, 2] <= z1)]
    crossed = surfaces(near, xs, zs)
    flat = f"enemy_floor needs level ground at y 0, to within {ENEMY_STEP} m"
    for i, j in np.argwhere(~level):
        up = [h for h, faces_up in crossed.get((i, j), []) if faces_up]
        if not any(abs(h) <= ENEMY_STEP for h in up):
            here = f"the ground is at y {min(up, key=abs):.2f}" if up else "there is no ground"
            return [f"{flat}: at x {xs[i]:.1f}, z {zs[j]:.1f} {here}. Slopes and steps need `enemy_faces`"]
    points = near.reshape(-1, 3)
    inside = (points[:, 0] > x0) & (points[:, 0] < x1) & (points[:, 2] > z0) & (points[:, 2] < z1)
    tall = [(x, h, z) for x, h, z in points[inside] if ENEMY_STEP < h < HEADROOM]
    tall += [(xs[i], h, zs[j]) for (i, j), s in crossed.items() for h, _ in s if ENEMY_STEP < h < HEADROOM]
    if tall:
        x, h, z = max(tall, key=lambda t: t[1])
        return [f"{flat}: a model reaches up to y {h:.2f} at x {x:.1f}, z {z:.1f}"]
    return []


def face_height(face, x, z):
    """The height of a flat face (corners) at (x, z), or None outside it."""
    nx, ny, nz = navmesh.normal(list(face))
    side = [(z1 - z0) * (x - x0) - (x1 - x0) * (z - z0) for (x0, _, z0), (x1, _, z1) in zip(face, face[1:] + face[:1])]
    if min(side) < -1e-6 < 1e-6 < max(side):
        return None
    mid = np.mean(face, 0)
    return mid[1] - (nx * (x - mid[0]) + nz * (z - mid[2])) / ny


def faces_ground(solid, tris, ramps, faces, cell=0.1):
    """What is wrong with the ground under `enemy_faces`: everywhere solid ground (boxes, models or an enemy_ramp) within
    ENEMY_STEP of the face, and nothing solid from there up to HEADROOM."""
    only = np.concatenate([ramp_top(r) for r in ramps]) if ramps else np.zeros((0, 3, 3))
    for k, face in enumerate(faces, 1):
        lo, hi = np.min(face, 0), np.max(face, 0)
        xs, zs = (np.linspace(lo[i] + 1e-3, hi[i] - 1e-3, max(int((hi[i] - lo[i]) / cell) + 1, 3)) for i in (0, 2))
        ours, theirs = surfaces(tris, xs, zs), surfaces(only, xs, zs)
        near = [(a, b) for a, b in solid if a[0] <= hi[0] and b[0] >= lo[0] and a[2] <= hi[2] and b[2] >= lo[2]]
        for i, x in enumerate(xs):
            for j, z in enumerate(zs):
                y = face_height(face, x, z)
                if y is None:
                    continue
                here = [(a[1], b[1]) for a, b in near if a[0] <= x <= b[0] and a[2] <= z <= b[2]]
                up = [b for _, b in here] + [h for h, faces_up in ours.get((i, j), []) + theirs.get((i, j), []) if faces_up]
                at = f"enemy_faces: face {k} is at y {y:.2f} at x {x:.1f}, z {z:.1f}"
                if not any(abs(h - y) <= ENEMY_STEP for h in up):
                    return [f"{at}, but " + (f"the ground there is at y {min(up, key=lambda h: abs(h - y)):.2f}" if up else "there is no ground")]
                if any(a < y + HEADROOM and b > y + ENEMY_STEP for a, b in here) \
                        or any(ENEMY_STEP < h - y < HEADROOM for h, _ in ours.get((i, j), [])):
                    return [f"{at}, and something solid stands there or hangs less than {HEADROOM} m above it"]
    return []


def floor_height(solid, tris, lo, hi):
    """The height of the level ground under the rectangle lo to hi (x, z) in a block world, read from its solid boxes: the
    highest one that all of it shares, with ENEMY_ROOM free above. -> (height or None, what is wrong with it)."""
    (x0, z0), (x1, z1) = lo, hi
    near = [(a, b) for a, b in solid if a[0] < x1 - 1e-6 and b[0] > x0 + 1e-6 and a[2] < z1 - 1e-6 and b[2] > z0 + 1e-6]
    xs, zs = (sorted({p, q} | {v for a, b in near for v in (a[i], b[i]) if p < v < q}) for i, p, q in ((0, x0, x1), (2, z0, z1)))
    columns, area = {}, {}                                  # between two edges the ground can't change: one look per piece
    for xa, xb in zip(xs, xs[1:]):
        for za, zb in zip(zs, zs[1:]):
            x, z = (xa + xb) / 2, (za + zb) / 2
            columns[x, z] = c = [(a[1], b[1]) for a, b in near if a[0] < x < b[0] and a[2] < z < b[2]]
            for top in {t for _, t in c if not any(a < t + 1e-6 < b for a, b in c)}:
                area[top] = area.get(top, 0) + (xb - xa) * (zb - za)
    flat = "enemy_floor needs level ground"
    if not area:
        return None, [f"{flat}: there are no blocks under it"]
    whole = (x1 - x0) * (z1 - z0)
    free = lambda c, y: min((a for a, b in c if b > y + 1e-6), default=np.inf) - y  # noqa: E731
    level = [y for y, much in area.items() if much > whole - 1e-6]
    good = [y for y in level if all(free(c, y) >= ENEMY_ROOM for c in columns.values())]
    y = max(good or level or [max(area, key=lambda t: (round(area[t], 6), t))])
    for (x, z), c in columns.items():
        at = f"at x {x:.1f}, z {z:.1f}"
        if not any(abs(t - y) < 1e-6 for _, t in c) or free(c, y) <= 0:
            tops = [t for _, t in c]
            if any(a <= y + 1e-6 < b for a, b in c):
                return None, [f"{flat}: most of it is at y {y:g}, but {at} blocks stand on it, up to y {max(tops):g}"]
            here = f"the ground is at y {max(t for t in tops if t < y):g}" if any(t < y for t in tops) else "there is no ground"
            return None, [f"{flat}: most of it is at y {y:g}, but {at} {here}. Slopes and steps need a walking mesh the builder can't make"]
        if free(c, y) < ENEMY_ROOM:
            return None, [f"{flat} with {ENEMY_ROOM:g} m free above: over the ground at y {y:g} there is only {free(c, y):g} m {at}"]
    low, high = (tris.min(1), tris.max(1)) if len(tris) else (np.zeros((0, 3)),) * 2
    if ((high[:, 0] > x0) & (low[:, 0] < x1) & (high[:, 2] > z0) & (low[:, 2] < z1) & (high[:, 1] > y + 0.01) & (low[:, 1] < y + ENEMY_ROOM)).any():
        return None, [f"{flat}: a solid model stands in it, over it or close beside it (y {y:g})"]
    return y, []


def enemy_height(m):
    """The height of `enemy_floor`: that of the ground in a block world, else 0. -> (height or None, errors)."""
    if not (m["enemy_floor"] and m.get("blocks")):
        return 0.0, []
    return floor_height([(b["lo"], b["hi"]) for b in m["boxes"] if b["solid"]], solid_triangles(m)[0], *m["enemy_floor"])


def most_nearby(m, blocks, others):
    """The most objects near one spot of the map: visible blocks within LIST_REACH, and all `others`, wherever they are."""
    if not blocks:
        return others
    foot = np.array([((a[0] + b[0]) / 2, a[1], (a[2] + b[2]) / 2) for a, b in blocks])
    spots = np.concatenate([[[0.0, 0.0, 0.0]], foot[::max(len(foot) // 200, 1)]])
    return others + max(int((np.linalg.norm(foot - p, axis=1) <= LIST_REACH).sum()) for p in spots)


def check_map(m):
    """-> (errors, warnings, facts), all lists of text."""
    errors, warnings = [], []
    solid = [(b["lo"], b["hi"]) for b in m["boxes"] if b["solid"]]
    blocks = tiles(m) + fillers(m)
    tris, _ = solid_triangles(m)
    parts = host_parts(solid) if solid else []
    under = [hi[1] for lo, hi in solid if lo[0] < 0 < hi[0] and lo[2] < 0 < hi[2]]
    here = surfaces(tris, np.array([1e-4]), np.array([1e-4])).get((0, 0), [])
    if not any(-1.0 <= y <= 0.01 for y in under + [y for y, up in here if up]):
        errors.append("nothing solid under Link where he arrives: a box must have its top at y -1 to 0 under (0, 0, 0)")
    if any(lo[0] < 0.4 and hi[0] > -0.4 and lo[2] < 0.4 and hi[2] > -0.4 and lo[1] < HEADROOM and hi[1] > 0.01
           for lo, hi in solid) or any(0.01 < y < HEADROOM for y, _ in here):
        errors.append("Link would arrive inside a solid box")
    level, wrong = enemy_height(m)
    for e in m["enemies"]:
        errors += [f"{e['actor']} at {e['at']}: {x}" for x in enemy_spot(solid, tris, *e["at"])]
        x, y, z = e["at"]
        ground = m["enemy_floor"]
        if ground and level is not None and not (ground[0][0] <= x <= ground[1][0] and ground[0][1] <= z <= ground[1][1]
                                                 and abs(y - level) <= 1):
            warnings.append(f"{e['actor']} at {e['at']} stands outside enemy_floor: it can't find its way there")
        if m.get("enemy_faces") and not any(h is not None and abs(y - h) <= 1 for h in (face_height(f, x, z) for f in m["enemy_faces"])):
            warnings.append(f"{e['actor']} at {e['at']} stands outside enemy_faces: it can't find its way there")
        if m.get("enemy_hills"):
            here = hill_height(m["enemy_hills"], x, y, z)
            if here is None:
                warnings.append(f"{e['actor']} at {e['at']} stands outside enemy_hills: it can't find its way there")
            elif here[1]:
                warnings.append(f"{e['actor']} at {e['at']} stands on a slope for enemies, which is at y {here[0]:.2f} there: move it to level ground")
    if m.get("enemy_faces"):
        errors += faces_ground(solid, tris, m["enemy_ramps"], m["enemy_faces"])
    if m["enemy_floor"] and m.get("blocks"):
        errors += wrong
        (x0, z0), (x1, z1) = m["enemy_floor"]
        if level is not None and any(a[0] < x1 + WALL_ROOM - 1e-6 and b[0] > x0 - WALL_ROOM + 1e-6 and a[2] < z1 + WALL_ROOM - 1e-6
                                     and b[2] > z0 - WALL_ROOM + 1e-6 and a[1] < level + HEADROOM and b[1] > level + 0.01 for a, b in solid):
            warnings.append(f"blocks stand within {WALL_ROOM} m of enemy_floor: enemies may push against them")
    elif m["enemy_floor"]:
        errors += enemy_ground(solid, tris, *m["enemy_floor"])
    elif not m.get("enemy_faces") and not m.get("enemy_hills") and (m["night_spawns"] or m["enemies"]):
        warnings.append("no enemy_floor: enemies would use the Deku Tree's walking routes, which don't fit this map")
    hidden = enemy_ramp_triangles(m) if not m.get("enemy_hills") else m["enemy_hills"]["ramps"]
    near = most_nearby(m, blocks, SCENE_OBJECTS + len(parts) + (len(mesh_parts(tris)) if len(tris) else 0) + len(m["enemies"])
                       + (len(mesh_parts(hidden)) if len(hidden) else 0) + len(models(m)) + len(block_models(m)))
    if near > MANY_NEARBY:
        (errors if near > MAX_NEARBY else warnings).append(
            f"{near} objects near one spot{f', over {MAX_NEARBY}' if near > MAX_NEARBY else ''}: the game keeps {OBJECT_LIST} and skips "
            "the rest, and without the exit door Link never arrives. Raise `tile`, or use [blocks] for a block world (docs/map-builder.md)")
    if blocks:
        mid = np.array([np.add(a, b) / 2 for a, b in blocks])
        near = max(int((np.linalg.norm(mid - p, axis=1) < NEAR).sum()) for p in mid[::max(len(mid) // 200, 1)])
        if near > NEAR_BLOCKS:
            errors.append(f"{near} visible blocks within {NEAR:.0f} m of one spot, over {NEAR_BLOCKS}: some won't be drawn")
    los, his = np.array([b["lo"] for b in m["boxes"]]).reshape(-1, 3), np.array([b["hi"] for b in m["boxes"]]).reshape(-1, 3)
    overlap = sum(int(((np.minimum(his[i], his[i + 1:]) - np.maximum(los[i], los[i + 1:])) > 1e-6).all(axis=1).sum())
                  for i in range(len(los) - 1))
    if overlap:
        warnings.append(f"{overlap} pairs of boxes overlap: their faces may flicker")
    for part in parts:
        if (np.max([b[1] for b in part], 0) - np.min([b[0] for b in part], 0))[[0, 2]].max() > 2 * HOST_SPAN:
            warnings.append(f"a box is over {2 * HOST_SPAN:.0f} m long: its far end may lose its collision")
    if m["night_spawns"] and re.match(r"Material_(Wood|Stone)(_|$)", box_material(m)):
        warnings.append(f"the boxes are {box_material(m)}: Stalchildren don't rise through wood or stone")
    walk = walkable(solid, tris=tris)
    facts = [f"{len(solid)} collision boxes on {len(parts)} host(s), {len(blocks)} visible blocks"]
    shown = models(m)
    if shown:
        points = np.concatenate([a["p"].reshape(-1, 3) for a in shown.values()])
        if np.ptp(points, axis=0).max() > 2 * MODEL_REACH:
            warnings.append(f"the models span over {2 * MODEL_REACH:.0f} m: far vertices are rounded to 6 cm or more")
        for name, a in shown.items():
            n = len(kaemesh.vertices(a)[0])
            if n > kaemesh.MAX_VERTICES:
                errors.append(f"material {name} has {n} vertices, over {kaemesh.MAX_VERTICES}: split it into two materials")
    if m["meshes"]:
        facts.append(f"models: {sum(len(a['p']) for a in shown.values())} triangles in {len(shown)} materials; "
                     f"{len(tris)} collision triangles on {len(mesh_parts(tris)) if len(tris) else 0} host(s)")
    if m.get("blocks"):
        got = [len(a["p"]) for a in block_models(m)]
        facts.append(f"block world: {sum(got)} triangles in {len(got)} models (the largest {max(got)}), "
                     f"{len(m['blocks']['world']['tiles'])} pictures in one texture")
        if m["lighting"] == "mixed":
            warnings.append('lighting = "mixed" washes a block world out around midday (S42): leave it out, or use "field"')
        if m["enemy_floor"] and level is not None:
            (x0, z0), (x1, z1) = m["enemy_floor"]
            facts.append(f"enemy_floor: level ground at y {level:g}, {x1 - x0:g} x {z1 - z0:g} m")
    if m.get("enemy_hills"):
        g = m["enemy_hills"]["ground"]
        size = np.bincount(g.pieces()[g.keep])
        facts.append(f"enemy_hills: {int(g.keep.sum())} of {len(g.cells)} m2 of ground are wide enough for enemies, in {int((size > 0).sum())} piece(s), "
                     f"the largest {size.max()} m2; {len(m['enemy_hills']['faces'])} faces, {len(hidden)} triangles of ramps on "
                     f"{len(mesh_parts(hidden)) if len(hidden) else 0} host(s)")
    if walk:
        facts.append(f"Link can walk to {walk[0]:.0f} of {walk[1]:.0f} m2 of floor (the rest, such as wall tops, "
                     "needs climbing or jumping)")
        if not walk[2]:
            warnings.append("no way out: Link needs level floor behind him, from (0, 0, 0) to z 9 (docs/map-builder.md)")
    if m["scene"] <= LAST_SCENE:
        warnings.append(f"scene {m['scene']} doesn't sort after the game's own: Zz_{m['scene']} would (docs/map-builder.md)")
    return errors, warnings, facts


# ---------------------------------------------------------------- building

def mentions(value, number):
    """Does a BYML value have `number` (an actor's Hash) anywhere in it?"""
    if isinstance(value, dict):
        return any(mentions(v, number) for v in value.values())
    if isinstance(value, list):
        return any(mentions(v, number) for v in value)
    return not isinstance(value, (bool, str, bytes, float)) and value == number


def exit_trigger(static):
    """What makes the Deku Tree's exit door work, from its Static placement: (its trigger `Area` actors, {group list:
    the entries that join door and area}). The door has no trigger of its own."""
    doors = [a["Hash"] for a in static["Actors"] if a["Gyaml"] == EXIT]
    joined = [g for g in static["AiGroups"] if any(mentions(g, d) for d in doors)]
    areas = [a for a in static["Actors"] if a["Gyaml"] == "Area" and mentions(joined, a["Hash"])]
    kept = doors + [a["Hash"] for a in areas]
    return areas, {k: [g for g in static[k] if all(mentions(g, h) for h in kept)]
                   for k in ("AiGroups", "FarDeleteGroups", "SimultaneousGroups")}


def mesh_host(game, name, tris, surface, body=None):
    """A collision host (a flag copy, as for boxes) whose shape is a mesh: `tris` in metres from the host. `body` changes
    lines of its rigid body, in a file of its own: the hosts otherwise share the flag's. -> (files, size table entries)."""
    pack, entries = bt.flag_copy(game, name, [])
    sarc = zstool.Sarc(pack)
    files = {n: sarc.read(n) for n in sarc.names()}
    at = bt.FLAG_SHAPE.replace(bt.FLAG, name)
    shape = byml.loads(files[at])
    for k in bt.PRIMITIVES:
        shape.pop(k, None)
    lo, hi = tris.min((0, 1)), tris.max((0, 1))
    shape["AutoCalc"] = {"Axis": bt.f3(0, 0, 0), "Center": bt.f3(0, 0, 0), "Max": bt.f3(*hi), "Min": bt.f3(*lo),
                         "Tensor": bt.f3(0, 0, 0), "Volume": 0.0}               # as in the game's own mesh shapes
    shape["PhshMesh"] = [{"PhshMeshPath": f"Work/Phive/Shape/Dcc/{name}__Physical.phsh"}]
    files[at] = byml.dumps(shape)
    entries[at] = bt.shape_entry(files[at]) + 4096
    if body:
        own = FLAG_BODY.replace(bt.FLAG, name)
        old, control = files.pop(FLAG_BODY), f"Phive/ControllerSetParam/{name}.phive__ControllerSetParam.bgyml"
        files[own] = byml.dumps({**byml.loads(old), **body})
        entries[own] = bt.rstb_entry(game, FLAG_BODY) + len(files[own]) - len(old) + 1024
        chain = byml.loads(files[control])
        chain["RigidBodyEntityNamePathAry"][0]["FilePath"] = "Work/" + own.replace(".bgyml", ".gyml")
        entries[control] += 2 * len(name)
        files[control] = byml.dumps(chain)
    like = phsh.split(game.raw(PHSH.format(kaemesh.FMDB)))                       # for its type table and header
    kinds, which = np.unique(surface, return_inverse=True)
    entry = b"".join(struct.pack("<4I", k, 0, 0x200 if k == SURFACES["stone"] else 0, 0) for k in kinds)
    verts, index = np.unique(np.round(tris.reshape(-1, 3) * 512).astype(np.int64), axis=0, return_inverse=True)
    raw = phsh.generate(verts / 512.0, index.reshape(-1, 3), like["types"], like["head"], entry, b"\xff" * len(entry), which)
    wrong = phsh.problems(phsh.split(raw))
    if wrong:
        raise MapError(f"{name}: bad collision mesh: {wrong[0]}")
    did = byml.frame_dict_id(game.r / PHSH.format(kaemesh.FMDB))
    return {f"Pack/Actor/{name}.pack.zs": (zsmod.sarc_pack(files, like=game.raw(bt.FLAG_PACK)), 4),
            PHSH.format(name): (raw, did)}, entries


def model_actor(game, name, look, part, shared=None, sharp=False):
    """A copy of the stone block's actor, `name`, that shows `part` with the textures in `look` (pictures or their files),
    or with those already made for the actor `shared`.
    -> (name, files, size table entries, {new file: the game file it was made from}, the change to its ActorInfo row)."""
    from PIL import Image
    project = kaemesh.fixed_name(name, len(kaemesh.PROJECT))
    textures = {k: kaemesh.fixed_name(shared or name, len(v), f"_{k}") for k, v in kaemesh.TEXTURES.items()}
    sarc = zstool.Sarc(game.raw(bt.CUBE_PACK))
    src = {str(n): sarc.read(n) for n in sarc.names()}
    ren = {n: n.replace(bt.CUBE, name) for n in src}
    out = {ren[n]: b for n, b in src.items()}
    find = lambda part: next(n for n in src if n.startswith(part))     # noqa: E731
    work = lambda n: "Work/" + ren[n].removesuffix(".bgyml") + ".gyml"  # noqa: E731

    def edit(part, change):
        value = byml.loads(src[find(part)])
        change(value)
        out[ren[find(part)]] = byml.dumps(value)

    edit("Actor/", lambda v: v["Components"].update(ModelInfoRef="?" + ren[find("Component/ModelInfo/")],
                                                    PhysicsRef="?" + ren[find("Component/Physics/")]))
    edit("Component/ModelInfo/", lambda v: v.update(ModelProjectName=project))
    edit("Component/Physics/", lambda v: v.update(ControllerSetPath=work(find("Phive/ControllerSetParam/"))))
    edit("Phive/ControllerSetParam/", lambda v: v["ShapeNamePathAry"][0].update(FilePath=work(find("Phive/ShapeParam/"))))
    entries = {ren[n]: bt.rstb_entry(game, n) + max(len(out[ren[n]]) - len(b), 0) + 1024 for n, b in src.items()}
    pictures = {} if shared else {
        "Alb": look["albedo"] if isinstance(look["albedo"], Image.Image) else Image.open(look["albedo"]), "Nrm": look["normal"] and Image.open(look["normal"]),
                "Rgh": look["roughness"] if isinstance(look["roughness"], float) else Image.open(look["roughness"])}
    pack, model = f"Pack/Actor/{name}.pack.zs", f"Model/{project}.{kaemesh.FMDB}.bfres.zs"
    did = lambda rel: byml.frame_dict_id(game.r / rel)                  # noqa: E731
    files = {pack: (zsmod.sarc_pack(out, like=game.raw(bt.CUBE_PACK)), did(bt.CUBE_PACK)),
             model: (kaemesh.bfres(game.raw(bt.CUBE_MODEL), part, project, textures, sharp), did(bt.CUBE_MODEL))}
    like = {pack: bt.CUBE_PACK, model: bt.CUBE_MODEL}
    for k, tex in textures.items() if not shared else ():
        old, new = f"Tex/{kaemesh.TEXTURES[k]}.bntx.zs", f"Tex/{tex}.bntx.zs"
        files[new], like[new] = (kaemesh.bntx(game.raw(old), k, tex, pictures[k]), did(old)), old
    lo, hi = part["p"].min((0, 1)), part["p"].max((0, 1))

    def row(r):
        r["ModelProjectName"] = project
        r["DisplayRadius"], r["LoadRadius"] = type(r["DisplayRadius"])(MODEL_VIEW), type(r["LoadRadius"])(MODEL_VIEW + 100)
        r["ModelAabbMin"], r["ModelAabbMax"] = bt.f3(*lo), bt.f3(*hi)

    return files, entries, like, row


def walking_mesh(game, vertices, loops):
    """The .bphnm: SageRoom's file if there is room in it (as seen to work in H1 to H6), else one of our own size."""
    if navmesh.fits(vertices, loops):
        return navmesh.write(game.raw(navmesh.SAGE_ROOM), vertices, loops)
    return navfile.build(game.raw(navmesh.SAGE_ROOM), game.raw(navfile.LINKED), vertices, loops)


def build(m, game, out, scene=None):
    """The map as a mod in `out` (romfs/...): S22's scene, with this map's boxes and models instead of the Minecraft
    blocks. `scene` renames only the scene. The placement hashes and the names of the hosts and models come from the map
    file's name without a leading Zz_, so neither of the two changes them."""
    tag = m["scene"].removeprefix("Zz_")
    scene = scene or m["scene"]
    bt.rng.seed(tag)                                       # same map name, same placement hashes
    st, dy = bt.emptied_deku(game)
    for table, rel in ((st, bt.DEKU_S), (dy, bt.DEKU_D)):
        table["Actors"] += [a for a in game.byml(rel)["Actors"] if a["Gyaml"] in ENTRANCE]
    areas, groups = exit_trigger(game.byml(bt.DEKU_S))
    st["Actors"] += areas
    st.update(groups)
    files, entries, extra, names, look_like, made = {}, {}, {}, [], {}, []
    solid = [(b["lo"], b["hi"]) for b in m["boxes"] if b["solid"]]
    for i, part in enumerate(host_parts(solid) if solid else []):
        name = f"{tag}_Host_{i:02d}"
        lo, hi = np.min([b[0] for b in part], 0), np.max([b[1] for b in part], 0)
        at = np.array([(lo[0] + hi[0]) / 2, lo[1] - 6.0, (lo[2] + hi[2]) / 2])   # its flag pole hidden below (B60)
        st["Actors"].append(bt.placed(name, np.add(bt.SPAWN, at)))
        pack, e = bt.flag_copy(game, name, [(tuple(np.subtract(a, at)), tuple(np.subtract(b, at))) for a, b in part],
                               presets=(box_material(m),))
        files[f"Pack/Actor/{name}.pack.zs"] = (pack, 4)
        extra[f"Pack/Actor/{name}.pack.zs"] = 512 * 1024
        entries.update(e)
        names.append(name)
    tris, surface = solid_triangles(m)

    def add_mesh(name, tris, surface, body=None):
        """-> where it has to be placed"""
        lo, hi = tris.min((0, 1)), tris.max((0, 1))
        at = np.round([(lo[0] + hi[0]) / 2, lo[1] - 6.0, (lo[2] + hi[2]) / 2])
        f, e = mesh_host(game, name, tris - at, surface, body)
        files.update(f)
        entries.update(e)
        extra[f"Pack/Actor/{name}.pack.zs"] = 512 * 1024
        names.append(name)
        return at

    for i, ix in enumerate(mesh_parts(tris) if len(tris) else []):
        name = f"{tag}_Mesh_{i:02d}"
        st["Actors"].append(bt.placed(name, np.add(bt.SPAWN, add_mesh(name, tris[ix], surface[ix]))))
    hidden, late, under = enemy_ramp_triangles(m), [], "wood"
    if m.get("enemy_hills"):
        hidden = m["enemy_hills"]["ramps"]
        if m["night_spawns"]:                              # Stalchildren don't rise where the ground is wood, if the game's ray hits these at all
            under = "dirt"
    for i, ix in enumerate(mesh_parts(hidden) if len(hidden) else []):
        name = f"{tag}_EnemyRamp_{i:02d}"
        late.append((name, add_mesh(name, hidden[ix], np.full(len(ix), SURFACES[under]), ENEMY_BODY)))
    files.update(bt.host_rows(game, names, bt.FLAG_HEAP + 2 * 1024 * 1024))
    blocks = tiles(m) + fillers(m)
    dy["Actors"] += [bt.cube_actor(lo, hi, bt.SPAWN) for lo, hi in blocks]
    shown = models(m)

    def add_model(name, look, part, at, shared=None, sharp=False):
        f, e, like, row = model_actor(game, name, look, {**part, "p": part["p"] - at}, shared, sharp)
        files.update(f)
        entries.update(e)
        look_like.update(like)
        extra[next(rel for rel in f if rel.startswith("Model/"))] = 128 * 1024   # the game's need up to 40 KB on top
        for table, change in ((bt.ACTORINFO, row), (bt.GAMEACTORINFO, None)):
            files[table] = (bt.rows_with(files[table][0], bt.CUBE, [name], change), None)
        dy["Actors"].append(bt.placed(name, np.add(bt.SPAWN, at), extra={"Bakeable": True, "Rotate": [0.0, 0.0, 0.0]}))
        made.append(name)

    if shown:
        points = np.concatenate([a["p"].reshape(-1, 3) for a in shown.values()])
        at = np.round((points.min(0) + points.max(0)) / 2)         # one origin for all: shared edges stay shared
        for material, part in shown.items():
            add_model(f"{tag}_M_{material}", m["materials"][material], part, at)
    chunks = block_models(m)
    if chunks:
        from PIL import Image
        pictures = m["blocks"]["world"]["tiles"]
        if m["blocks"]["brightness"] < 1:
            pictures = kaeblocks.dimmed(pictures, m["blocks"]["brightness"])
        look = {"albedo": Image.fromarray(kaeblocks.atlas(pictures)), "normal": None, "roughness": 0.9}
        for i, part in enumerate(chunks):                          # each on a block corner of its own: corners stay exact
            at = np.round((part["p"].min((0, 1)) + part["p"].max((0, 1))) / 2 - m["blocks"]["at"]) + m["blocks"]["at"]
            add_model(f"{tag}_Blocks_{i:02d}", look, part, at, f"{tag}_Blocks_00" if i else None, m["blocks"]["sharp"])
    for e in m["enemies"]:                                    # last: the other placement hashes are the same with and without them
        st["Actors"].append(bt.placed(e["actor"], np.add(bt.SPAWN, e["at"]), extra={"Rotate": [0.0, float(np.radians(e["yaw"])), 0.0]}))
    for name, at in late:
        st["Actors"].append(bt.placed(name, np.add(bt.SPAWN, at)))
    banc = game.byml(bt.DEKU_BANC)
    for k, v in bt.S6_BANC.items():
        if v is None:
            banc.pop(k, None)
        else:
            banc[k] = v
    if m["lighting"] == "field":
        field = game.byml(FIELD_BANC)
        for k in FIELD_LIGHT:
            if k in field:
                banc[k] = field[k]
        entries[bt.DEKU_BANC.replace(bt.DEKU, scene)] = bt.rstb_entry(game, bt.DEKU_BANC) + 4096   # the added lines
    if m["night_spawns"]:
        banc["EnemyAutoPlacementParams"] = list(SPAWNERS[m["night_spawns"]])
        entries[bt.DEKU_BANC.replace(bt.DEKU, scene)] = bt.rstb_entry(game, bt.DEKU_BANC) + 8192   # with the "field" lines
    lighter, own_world = ({}, {}), {}
    if m.get("night_light"):
        try:
            *lighter, own_world, banc["WorldMgrName"] = nightlight.files(game, scene, m["night_light"], bt.Rstb(game.r / bt.RSTB).get)
        except ValueError as e:                            # a scene name the game has, or files that aren't 1.1.1's
            raise MapError(f"night_light: {e}") from e
        entries.update(lighter[1])
    box = game.byml(bt.DEKU_AABB)
    corners = [c for b in m["boxes"] for c in (b["lo"], b["hi"])] + [
        c for e in m["meshes"] for a in e["parts"].values() for c in (a["p"].min((0, 1)), a["p"].max((0, 1)))]
    lo, hi = np.add(bt.SPAWN, np.min(corners, 0)) - 20, np.add(bt.SPAWN, np.max(corners, 0)) + 20
    for i, k in enumerate("XYZ"):
        box["Min"][k], box["Max"][k] = float(lo[i]), float(hi[i])
    files.update({bt.DEKU_S: (st, 3), bt.DEKU_D: (dy, 3), bt.DEKU_BANC: (banc, 0), bt.DEKU_AABB: (box, 0),
                  bt.DEKU_COMPOUND: (game.raw(bt.EMPTY_COMPOUND), 1), bt.DEKU_VSTATS: (game.raw(bt.SMALL_VSTATS), 1)})
    note, like = bt.new_scene(game, files, scene)
    files.update(lighter[0])
    if m["enemy_floor"]:
        lo, hi = [np.add(v, (bt.SPAWN[0], bt.SPAWN[2])) for v in m["enemy_floor"]]
        level, wrong = enemy_height(m)
        if wrong:
            raise MapError(wrong[0])
        files[NAVMESH.replace(bt.DEKU, scene)] = (navmesh.flat(game.raw(navmesh.SAGE_ROOM), lo, hi, bt.SPAWN[1] + level),
                                                  byml.frame_dict_id(game.r / navmesh.SAGE_ROOM))
    if m.get("enemy_faces"):
        faces = [[tuple(np.add(bt.SPAWN, p)) for p in f] for f in m["enemy_faces"]]
        files[NAVMESH.replace(bt.DEKU, scene)] = walking_mesh(game, *navmesh.join(faces)), byml.frame_dict_id(game.r / navmesh.SAGE_ROOM)
    if m.get("enemy_hills"):
        h = m["enemy_hills"]
        files[NAVMESH.replace(bt.DEKU, scene)] = (navfile.build(game.raw(navmesh.SAGE_ROOM), game.raw(navfile.LINKED), h["points"] + bt.SPAWN, h["faces"]),
                                                  byml.frame_dict_id(game.r / navmesh.SAGE_ROOM))
    triangles = f" and {len(tris)} triangles" if m["meshes"] else ""
    made = f", {len(made)} models" if made else ""
    bt.write_mod(out, files, game, [f"{m['name']}: {len(solid)} collision boxes{triangles} on {len(names)} hosts, "
                                    f"{len(blocks)} blocks{made}", note],
                 extra=extra, entries=entries, like=like | look_like | own_world)


# ---------------------------------------------------------------- reading a built mod back

def verify(mod, game):
    """-> list of problems in a built map mod: the causes of the crashes and stalls in the map tests' log."""
    r, bad = Path(mod) / "romfs", []
    settings = list((r / "Banc/GameBancParam").glob("*.game__banc__GameBancParam.bgyml"))
    if len(settings) != 1:
        return [f"{len(settings)} scene settings files in {r / 'Banc/GameBancParam'}, expected 1"]
    scene = settings[0].name.split(".")[0]
    read = lambda rel: byml.read(r / rel, game.dicts)      # noqa: E731
    new = lambda rel: rel.replace(bt.DEKU, scene)           # noqa: E731

    rstb, vanilla = bt.Rstb(r / bt.RSTB), bt.Rstb(game.r / bt.RSTB)
    for p in sorted(p for p in r.rglob("*") if p.is_file()):
        rel = p.relative_to(r).as_posix()
        if rel == bt.RSTB:
            continue
        size, entry = len(zsmod.unzs(p.read_bytes(), game.dicts)[0]), rstb.get(rel)
        want = max(size, vanilla.get(rel), vanilla.get(rel.replace(scene, bt.DEKU)))
        if entry < want:
            bad.append(f"{rel}: size table entry {entry}, needs at least {want} (crash, S1 / S2)")

    main = byml.loads(settings[0].read_bytes())["Banc"]["Main"]
    needed = [new(x) for x in [bt.DEKU_S, bt.DEKU_D, bt.DEKU_AABB, bt.DEKU_COMPOUND, bt.DEKU_VSTATS] + bt.DEKU_SCENE_FILES]
    needed += [bt.GAMEBANCINFO, bt.KOKIRI, bt.ACTORINFO, bt.GAMEACTORINFO]
    missing = [rel for rel in needed if not (r / rel).is_file()]
    if missing:
        return bad + [f"{rel}: missing" for rel in missing]
    bad += nightlight.problems(r, game, byml.loads(settings[0].read_bytes()).get("WorldMgrName", ""), rstb.get, vanilla.get)
    if main != f"Work/Banc/Scene/{scene}/{scene}.bcett.json":
        bad.append(f"the scene settings' Banc.Main is {main}")
    walk = zsmod.unzs((r / new(NAVMESH)).read_bytes(), game.dicts)[0] if (r / new(NAVMESH)).is_file() else b""
    if walk and (len(walk) == navmesh.SIZE or walk != game.raw(NAVMESH)):          # one of ours, not a copy of the Deku Tree's
        bad += [f"the walking mesh: {x}" for x in (navmesh if len(walk) == navmesh.SIZE else navfile).problems(walk)]
        if rstb.get(new(NAVMESH)) < len(walk) + navfile.MARGIN:
            bad.append(f"the walking mesh: size table entry {rstb.get(new(NAVMESH))}, needs {len(walk) + navfile.MARGIN} (the game's own have 304 to 328 on top)")
    actors = []
    for rel in (new(bt.DEKU_S), new(bt.DEKU_D)):
        table = read(rel)
        actors += table["Actors"]
        if table["FilePath"] != main:
            bad.append(f"{rel}: FilePath isn't the scene's Banc.Main (never finishes loading, S3)")
    here = {a["Gyaml"] for a in actors}
    for g in sorted((ENTRANCE | {"StartPos"}) - here):
        bad.append(f"no {g} placed (no control and no UI after the door, S13)")
    areas, groups = exit_trigger(read(new(bt.DEKU_S)))
    if not areas or not groups["AiGroups"]:
        bad.append("the exit door has no trigger area joined to it: no way out")
    hashes = [a["Hash"] for a in actors]
    if len(set(hashes)) != len(hashes):
        bad.append("two placed actors share a Hash")

    tables = {rel: [row["__RowId"] for row in read(rel)] for rel in (bt.GAMEBANCINFO, bt.ACTORINFO, bt.GAMEACTORINFO)}
    for rel, ids in tables.items():
        if ids != sorted(ids) or len(set(ids)) != len(ids):
            bad.append(f"{rel}: rows not sorted by __RowId, or one twice")
    if scene not in tables[bt.GAMEBANCINFO]:
        bad.append(f"{bt.GAMEBANCINFO}: no row for {scene}")
    for rel in bt.BANC_KEYED:
        if bt.DEKU in game.byml(rel) and not ((r / rel).is_file() and scene in read(rel)):
            bad.append(f"{rel}: no entry for {scene}")
    doors = [a["Dynamic"] for a in read(bt.KOKIRI)["Actors"] if a["Gyaml"] == "FieldAndDungeonEntranceEventRequestActor"]
    if not any(d.get("NextBancParamNameChild") == d.get("NextBancParamNameAdult") == scene for d in doors):
        bad.append(f"no door in Kokiri Forest leads to {scene}")

    vanilla_ids = {row["__RowId"] for row in game.byml(bt.ACTORINFO)}
    hosts = 0
    for name in sorted(here - ENTRANCE - {"StartPos", "Area"}):
        if any(name not in tables[t] for t in (bt.ACTORINFO, bt.GAMEACTORINFO)):
            bad.append(f"{name}: placed, but has no ActorInfo / GameActorInfo row")
        pack = r / f"Pack/Actor/{name}.pack.zs"
        if not pack.is_file():
            if name not in vanilla_ids:
                bad.append(f"{name}: a new actor without a pack")
            continue
        sarc = zstool.Sarc(zsmod.unzs(pack.read_bytes(), game.dicts)[0])
        if f"Component/ModelInfo/{name}.engine__component__ModelInfo.bgyml" in {str(n) for n in sarc.names()}:
            bad += _verify_model(name, sarc, r, game)
            continue
        hosts += 1
        bad += _verify_host(name, sarc, rstb, r, game)
    if not hosts:
        bad.append("no collision hosts placed: Link would fall through the map")
    return bad


def _verify_model(name, sarc, r, game):
    """The model actor's .bfres and the textures it names are in the mod."""
    info = byml.loads(sarc.read(f"Component/ModelInfo/{name}.engine__component__ModelInfo.bgyml"))
    path = r / f"Model/{info['ModelProjectName']}.{info['FmdbName']}.bfres.zs"
    if not path.is_file():
        return [f"{name}: no model {path.name}"]
    raw = zsmod.unzs(path.read_bytes(), game.dicts)[0]
    return [f"{name}: no texture {tex}" for tex in re.findall(rb"[A-Za-z0-9_]{28}_(?:Alb|Nrm|Rgh)(?=\0)", raw)
            if not (r / f"Tex/{tex.decode()}.bntx.zs").is_file()]


def _verify_host(name, sarc, rstb, r, game):
    """The host's chain ActorParam -> PhysicsParam -> ControllerSetParam -> ShapeParam, and room for the shape."""
    inside = lambda ref: ref.removeprefix("?").removeprefix("Work/").replace(".gyml", ".bgyml")   # noqa: E731
    try:
        actor = byml.loads(sarc.read(f"Actor/{name}.engine__actor__ActorParam.bgyml"))
        physics = byml.loads(sarc.read(inside(actor["Components"]["PhysicsRef"])))
        control = byml.loads(sarc.read(inside(physics["ControllerSetPath"])))
        shape = inside(next(s for s in control["ShapeNamePathAry"] if s["Name"] == "Physical")["FilePath"])
        raw = sarc.read(shape)
        bodies = [inside(b["FilePath"]) for b in control["RigidBodyEntityNamePathAry"]]
        moves = [byml.loads(sarc.read(b)).get("MotionType") for b in bodies]
    except (KeyError, StopIteration) as e:
        return [f"{name}: its pack points at something that isn't in it ({e!r})"]
    bad = []
    if None in moves:
        bad.append(f"{name}: a static body: no collision, because the scene has none baked in for it (B2, B3, H2)")
    for b in bodies:
        if rstb.get(b) < len(sarc.read(b)):
            bad.append(f"{name}: no room for {b} in the size table")
    parsed = byml.loads(raw)
    n = sum(len(parsed.get(k) or []) for k in bt.PRIMITIVES)
    for part in parsed.get("PhshMesh") or []:
        rel = PHSH.format(part["PhshMeshPath"].split("/")[-1].removesuffix("__Physical.phsh"))
        if not (r / rel).is_file():
            bad.append(f"{name}: no collision mesh {rel}")
            continue
        mesh = zsmod.unzs((r / rel).read_bytes(), game.dicts)[0]
        bad += [f"{name}: collision mesh: {x}" for x in phsh.problems(phsh.split(mesh))]
        if rstb.get(rel) < len(mesh) + 384:
            bad.append(f"{rel}: size table entry {rstb.get(rel)}, needs {len(mesh) + 384} (the game's own have 368 or 384 on top)")
    if n > 1022:
        bad.append(f"{name}: {n} collision parts, over 1,022: the game drops the actor (B29)")
    if rstb.get(shape) < bt.shape_entry(raw):
        bad.append(f"{name}: shape size table entry {rstb.get(shape)}, needs {bt.shape_entry(raw)} (crash, B5)")
    return bad


# ---------------------------------------------------------------- a picture

def preview(m, path, width=1400):
    """The map from behind and above Link's arrival; the red post is Link (1.2 m)."""
    from PIL import Image
    faces = []
    link = {"lo": [-0.3, 0, -0.3], "hi": [0.3, 1.2, 0.3], "visible": True, "solid": True}
    for box, base in [(b, (176, 170, 154)) for b in m["boxes"] if b["visible"]] + [(link, (214, 64, 48))]:
        for lo, hi in tiles({"boxes": [box], "tile": min(m["tile"], 2.0)}):
            (x0, y0, z0), (x1, y1, z1) = lo, hi
            if y1 > box["hi"][1] - 1e-6:
                faces.append(([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], base, 1.0))
            if z1 > box["hi"][2] - 1e-6:
                faces.append(([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], base, 0.72))
            if x1 > box["hi"][0] - 1e-6:
                faces.append(([(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)], base, 0.55))
    if m["meshes"]:
        from PIL import Image as I
        light = np.array([0.35, 0.85, 0.4]) / np.linalg.norm([0.35, 0.85, 0.4])
        for name, a in models(m).items():
            colour = tuple(np.asarray(I.open(m["materials"][name]["albedo"]).convert("RGB").resize((1, 1), I.BOX))[0, 0].clip(0, 190) * 1.3)
            g = np.cross(a["p"][:, 1] - a["p"][:, 0], a["p"][:, 2] - a["p"][:, 0])
            g /= np.linalg.norm(g, axis=1, keepdims=True)
            faces += [(t, colour, 0.45 + 0.55 * max(s, 0)) for t, s in zip(a["p"], g @ light)]
    a, b = np.radians(28), np.radians(48)
    turn = np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]])
    tilt = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
    drawn = [((tilt @ turn @ np.array(f).T).T, c, s) for f, c, s in faces]
    pts = np.concatenate([f[:, :2] for f, _, _ in drawn])
    scale = (width - 80) / np.ptp(pts[:, 0])
    size = (width, int(np.ptp(pts[:, 1]) * scale) + 80)
    img = np.full((size[1], size[0], 3), (30, 36, 46), np.uint8)
    nearest = np.full((size[1], size[0]), -np.inf)
    for f, c, s in drawn:
        px = np.column_stack([40 + (f[:, 0] - pts[:, 0].min()) * scale, 40 + (pts[:, 1].max() - f[:, 1]) * scale, f[:, 2]])
        o, u, v = px[0], px[1] - px[0], px[-1] - px[0]
        det = u[0] * v[1] - u[1] * v[0]
        if abs(det) < 1e-6:
            continue
        x0, y0 = np.floor(px[:, :2].min(0)).astype(int)
        x1, y1 = np.ceil(px[:, :2].max(0)).astype(int) + 1
        ys, xs = np.mgrid[y0:y1, x0:x1]
        i = ((xs - o[0]) * v[1] - (ys - o[1]) * v[0]) / det        # where in the face each pixel is, 0 to 1 both ways
        j = ((ys - o[1]) * u[0] - (xs - o[0]) * u[1]) / det
        depth = o[2] + i * u[2] + j * v[2]
        show = (i >= 0) & (i <= 1) & (j >= 0) & (j <= 1) & ((len(px) > 3) | (i + j <= 1)) & (depth > nearest[y0:y1, x0:x1])
        edge = (len(px) > 3) & (np.minimum(np.minimum(i, 1 - i) * np.hypot(*u[:2]), np.minimum(j, 1 - j) * np.hypot(*v[:2])) < 1)
        nearest[y0:y1, x0:x1][show] = depth[show]
        img[y0:y1, x0:x1][show] = (np.array(c) * s * np.where(edge, 0.82, 1.0)[..., None]).astype(np.uint8)[show]
    Image.fromarray(img).save(path)


# ---------------------------------------------------------------- CLI

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd, args in (("check", ["map"]), ("preview", ["map", "png"]), ("build", ["map"]), ("verify", ["mod"])):
        p = sub.add_parser(cmd)
        for x in args:
            p.add_argument(x)
        if cmd in ("build", "verify"):
            p.add_argument("--romfs", required=True, help="the romfs folder of your own dump")
        if cmd == "build":
            p.add_argument("--out", required=True, help="a folder for the mod; the map gets its own folder in it")
        if cmd in ("check", "build"):
            p.add_argument("--scene", help="another scene name; nothing else in the build changes")
            p.add_argument("--material", help="another collision preset for the boxes, instead of the map's box_material")
    a = ap.parse_args()
    if a.cmd == "verify":
        bad = verify(a.mod, bt.Game(a.romfs))
    else:
        try:
            m = load_map(a.map)
            scene = scene_name(getattr(a, "scene", None) or m["scene"])
            m["box_material"] = getattr(a, "material", None) or m["box_material"]
        except (MapError, tomllib.TOMLDecodeError) as e:
            sys.exit(f"{a.map}: {e}")
        bad, warnings, facts = check_map({**m, "scene": scene})
        print("\n".join(facts + [f"warning: {w}" for w in warnings]))
        if a.cmd == "preview":
            preview(m, a.png)
        if a.cmd == "build" and not bad:
            game, out = bt.Game(a.romfs), Path(a.out) / f"KaeGae Map - {m['name']}"
            if out.exists():
                sys.exit(f"{out} is already there: move or delete it first")
            try:
                build(m, game, out, scene)
            except MapError as e:
                sys.exit(f"{a.map}: {e}")
            bad = verify(out, game)
            print(f"built {out}")
    for b in bad:
        print(f"PROBLEM: {b}")
    print(f"{len(bad)} problem(s)" if bad else "ok")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
