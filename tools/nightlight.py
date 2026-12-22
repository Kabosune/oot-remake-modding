"""Lighter nights for a map: `[night_light]` in the map file (docs/map-builder.md, "Dark nights").

Our maps use Hyrule Field's light, whose looks ("palettes") change with the clock. This gives a map copies of the palettes
from dusk to dawn, with other values, and of the files that lead to them:

    GameBancParam -> WorldMgr/WorldParam/<scene>  -> ResEnvPaletteTimeTable/<scene>_*  -> ResEnvPalette/<scene>_*
                     (a file of its own)             (both in Pack/EnvPalette.pack, where the game looks for them)

The game's own files stay as they are, byte for byte, so no other place changes; `problems` checks that. The rows from 6:00
to 15:59 keep pointing at the game's palettes. A row starts to blend in at its own time (seen in the game: S58 parts from S46 at
17:03), so the day is the game's own until 16:00, but the 6:00 row still comes from the changed sunrise for a while.
The 16:00 row gets `ambient` only: the shade is darkest from 16:40 to 17:15, but the sun is still up, and `exposure` would brighten
what it shines on too.

The map's `WorldParam` is longer than Hyrule Field's, so its size table entry has to grow with it: the game reads the file into
memory of that size and builds its settings there. With Hyrule Field's own entry the last one, `VolumeFogNoiseParams`, got no
memory, and the map never finished loading (S50, S52).

What the values do, from the 1.1.1 `main` (file offsets):
  - 0x3ae6d8, 0x3af608: what is on screen is the light x 2^-exposure.
  - 0x3b957c to 0x3b9598: exposure = ExposureValue + (share of shadow in view) x ExposureShadowCorrect
    + (darkness of the baked light) x ExposureBakeLightCorrect.
  - 0x3babc0 to 0x3bac74: HemiLightIntensity, the light from all around, goes through the same exposure.
"""
import byml
import zsmod
import zstool

PACK = "Pack/EnvPalette.pack.zs"
WORLD = "WorldMgr/WorldParam/{}.game__wm__WorldParam.bgyml"
TABLE = "WorldMgr/ResEnvPaletteTimeTable/{}.game__wm__ResEnvPaletteTimeTable.bgyml"
PALETTE = "WorldMgr/ResEnvPalette/{}.game__wm__ResEnvPalette.bgyml"
FIELD = "HyruleField_Child"                             # whose light a map has
TABLES = {"BasePalette_Bluesky": "MainField_Bluesky", "BasePalette_Cloudy": "MainField_Cloudy"}   # from its parent, MainField
FIRST = "MainField_Bluesky_First"                       # the clear sky of the first visit: MainField_Bluesky with a fixed sun
ROOM = 5148             # the least any of the pack's 274 files has in the size table on top of its size
ALIGN = 8               # the least any of the pack's 274 files is aligned to
DAY = range(6, 16)                                      # rows that start in these hours are left alone
LATE = 16                                               # rows of this hour get `ambient` only
SETTINGS = {"ambient": (1.0, 1.0, 32.0), "exposure": (0.0, 0.0, 3.0), "shade_exposure": (0.0, 0.0, 4.0)}   # default, lowest, highest


def settings(value):
    """The map file's `[night_light]` -> {setting: number}, or None without one. ValueError says what's wrong."""
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) - set(SETTINGS):
        raise ValueError(f"night_light: its settings are {', '.join(SETTINGS)}")
    out = {}
    for name, (default, low, high) in SETTINGS.items():
        v = value.get(name, default)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not low <= v <= high:
            raise ValueError(f"night_light: {name} is a number from {low:g} to {high:g}")
        out[name] = float(v)
    if all(out[name] == default for name, (default, _, _) in SETTINGS.items()):
        raise ValueError("night_light changes nothing: set ambient, exposure or shade_exposure, or leave it out")
    return out


def work(path):
    """How the game's files name each other: Work/....gyml"""
    return "Work/" + path.removesuffix(".bgyml") + ".gyml"


def named(ref):
    """"Work/WorldMgr/ResEnvPalette/X.game__wm__ResEnvPalette.gyml" -> "X" """
    return ref.rsplit("/", 1)[-1].split(".", 1)[0]


def value_of(pack, palette, key):
    """A palette's value, its own or from the closest parent that has it."""
    while palette:
        data = byml.loads(pack.read(PALETTE.format(palette)))
        if key in data:
            return data[key]
        palette = named(data.get("$parent", ""))
    raise ValueError(f"no {key} in the palette or its parents")


def night_palette(pack, name, night):
    """A copy of the palette `name` with the map's values. Its parent stays the game's."""
    data = byml.loads(pack.read(PALETTE.format(name)))
    if night["ambient"] != 1:
        data["HemiLightIntensity"] = value_of(pack, name, "HemiLightIntensity") * night["ambient"]
    if night["exposure"]:
        data["ExposureValue"] = value_of(pack, name, "ExposureValue") - night["exposure"]
    if night["shade_exposure"]:
        data["ExposureShadowCorrect"] = value_of(pack, name, "ExposureShadowCorrect") - night["shade_exposure"]
    return data


def files(game, scene, night, size_of):
    """-> (files for the mod, size table entries of the new files in the pack, {new file: the game's file it was made from},
    the `WorldMgrName` for the scene settings). `size_of` gives a file's entry in the game's size table."""
    raw = game.raw(PACK)
    pack = zstool.Sarc(raw)
    inside, added, source = {str(n): pack.read(n) for n in pack.names()}, {}, {}

    def add(path, old, data):
        if path in inside:
            raise ValueError(f"the game already has {path}")
        added[path], source[path] = byml.dumps(data), old

    def new_table(name):
        data = byml.loads(inside[TABLE.format(name)])
        for row in data["TimeTableArray"]:
            if row["Hour"] in DAY:
                continue
            own = night if row["Hour"] != LATE else {**night, "exposure": 0.0, "shade_exposure": 0.0}
            if own["ambient"] == 1 and own is not night:
                continue
            palette = named(row["EnvPalette"])
            path = PALETTE.format(f"{scene}_{palette}" + ("_Late" if own is not night else ""))
            if path not in added:
                add(path, PALETTE.format(palette), night_palette(pack, palette, own))
            row["EnvPalette"] = work(path)
        add(TABLE.format(f"{scene}_{name}"), TABLE.format(name), data)

    for name in TABLES.values():
        new_table(name)
    first = byml.loads(inside[TABLE.format(FIRST)])
    if named(first["$parent"]) != TABLES["BasePalette_Bluesky"] or "TimeTableArray" in first:
        raise ValueError(f"{FIRST} isn't what it was in 1.1.1")
    first["$parent"] = work(TABLE.format(f"{scene}_{TABLES['BasePalette_Bluesky']}"))
    add(TABLE.format(f"{scene}_{FIRST}"), TABLE.format(FIRST), first)

    world = game.byml(WORLD.format(FIELD))
    ours = lambda name: work(TABLE.format(f"{scene}_{name}"))   # noqa: E731
    for key, name in TABLES.items():
        world[key] = ours(name)
    for case in world.get("ConditionEnvTimePalette", []):
        for key in TABLES:
            if key in case:
                case[key] = ours(named(case[key]))
                if case[key].removeprefix("Work/").replace(".gyml", ".bgyml") not in added:
                    raise ValueError(f"{FIELD} uses a time table this doesn't know: {case[key]}")
    entries = {p: size_of(source[p]) + max(len(b) - len(inside[source[p]]), 0) + 1024 for p, b in added.items()}
    path = WORLD.format(scene)
    if size_of(path):                                   # not just loose files: MainField's is in a pack
        raise ValueError(f"the game already has {path}")
    entries[path] = size_of(WORLD.format(FIELD)) + max(len(byml.dumps(world)) - (game.r / WORLD.format(FIELD)).stat().st_size, 0) + 1024
    return ({PACK: (zsmod.sarc_pack(inside | added, like=raw, new=ALIGN), byml.frame_dict_id(game.r / PACK)), path: (world, 0)},
            entries, {path: WORLD.format(FIELD)}, work(path))


def problems(romfs, game, world_name, size_of, games_size):
    """What's wrong with a built map's own light, if it has one: the game's palettes must all be there unchanged, and every
    file must lead to the next. `world_name` is the scene settings' WorldMgrName,
    `size_of` gives a file's entry in the mod's size table, `games_size` in the game's."""
    world, path = named(world_name), romfs / PACK
    file = romfs / WORLD.format(world)
    if not file.is_file():
        return [f"{PACK} is in the mod, but the scene doesn't use it"] if path.is_file() else []
    if games_size(WORLD.format(world)):
        return [f"{WORLD.format(world)} is the game's own: every place with that light would change"]
    if not path.is_file():
        return [f"{file.name} is there, but not {PACK}"]
    old, new = zstool.Sarc(game.raw(PACK)), zstool.Sarc(zsmod.unzs(path.read_bytes(), game.dicts)[0])
    theirs, here = {str(n) for n in old.names()}, {str(n) for n in new.names()}
    bad = [f"{PACK}: the game's {n} is {'changed' if n in here else 'missing'}: other places would look different"
           for n in sorted(theirs) if n not in here or new.read(n) != old.read(n)]
    field = WORLD.format(FIELD)
    need = file.stat().st_size + games_size(field) - (game.r / field).stat().st_size     # as much on top as Hyrule Field's has
    if size_of(WORLD.format(world)) < need:
        bad.append(f"{file.name}: size table entry {size_of(WORLD.format(world))}, needs {need} (the map never finishes loading, S50)")
    bad += [f"{PACK}: {n} starts at {hex(at)}, not at a multiple of {ALIGN} like the game's"
            for n, (at, _) in new.files.items() if n not in theirs and at % ALIGN]
    settings_ = byml.loads(file.read_bytes())
    tables = [c[k] for c in [settings_, *settings_.get("ConditionEnvTimePalette", [])] for k in TABLES if k in c]
    if len(tables) < len(TABLES):
        bad.append(f"{file.name}: no time table for {' or '.join(TABLES)}")
    todo, seen = [t.removeprefix("Work/").removesuffix(".gyml") + ".bgyml" for t in tables], set()
    while todo:
        n = todo.pop()
        if n in seen:
            continue
        seen.add(n)
        if n not in here:
            bad.append(f"{PACK}: no {n}, which the map's light leads to")
            continue
        if n not in theirs and size_of(n) < len(new.read(n)) + ROOM:
            bad.append(f"{n}: size table entry {size_of(n)}, needs {len(new.read(n)) + ROOM}")
        data = byml.loads(new.read(n))
        refs = [data.get("$parent")] + [row["EnvPalette"] for row in data.get("TimeTableArray", [])]
        todo += [x.removeprefix("Work/").removesuffix(".gyml") + ".bgyml" for x in refs if x]
    return bad
