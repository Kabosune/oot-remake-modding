# Map builder

[`tools/kaemap.py`](../tools/kaemap.py) turns a small text file into a map mod: a scene of its own behind Kokiri Forest's
Deku Tree door, with the real Deku Tree left alone. It follows the recipe that worked in test S22
([custom-maps.md](custom-maps.md#making-a-new-scene-works-test-s22-17-nov-2026)) and uses the same code
(`mods/custom-map-tests/build_tests.py`). Game version 1.1.1 only, romfs files only, no Core needed.

**Status (21 Dec 2026): `maps/arena.toml` works** in Fritchii v6.5 on 1.1.1. Not tried on a real Switch 2, Longshot or 1.0.0.

| Tried in the game | Result |
|---|---|
| Loading (first build) | 4 of 4 proper: once after boot, three times after reloading the save in the same session |
| Collision | Floor, stairs, stage and ledges at their heights; walls and a pillar stop Link where he was walked into them |
| Gaps between blocks | Sky showed through at first. None seen since the filler blocks went in |
| The way out | Works with both lightings: Kokiri Forest with HUD and control. With `"mixed"` three times, and back in through the door |
| `lighting = "field"` | Loads, also after a save reload. Real shadows and clouds, and softer daylight than `"mixed"` |
| A placed enemy | A Wolfos (`[[enemy]]`, with `enemy_floor`) moves, fights and can be beaten |
| Stalchildren (`night_spawns`) | **None came** in three night builds. Likely reason: the floor counts as wood ([below](#why-no-stalchildren-came)) |
| Frame rate | About 60 FPS with 205 blocks; 47 to 60 with 548 |

These are Claude's test runs of 21 December; KaboWabo hasn't recorded seeing them.

Known flaws:

- The sunlit floor is still very bright at noon.
- The minimap still shows the Deku Tree's first floor.
- Holding the stick while leaving can walk Link straight back in (the normal Deku Tree wasn't compared).
- Close to a ledge or the stage the camera can go into a block (seen twice).
- Kokiri Forest ran slowly just after leaving the arena (24 FPS, then about 40). The cause is unknown: the same spot hasn't been
  compared without a map mod.

```
python3 tools/kaemap.py check   maps/arena.toml
python3 tools/kaemap.py preview maps/arena.toml arena.png
python3 tools/kaemap.py build   maps/arena.toml --romfs <your dump's romfs> --out <dir>
python3 tools/kaemap.py verify  "<dir>/KaeGae Map - Arena" --romfs <your dump's romfs>
```

Needs Python 3.11 and `pip install zstandard numpy` (`pillow` too for `preview`; `pillow astc-encoder-py` for maps with
their own models). `build` makes `KaeGae Map - <name>/romfs/`;
that folder goes into the emulator's `load/0400486024DEC000/`. Fritchii lists a new mod switched off, so
switch it on in the game's Add-Ons. Use one map at a time, and no other mod with its own
resource size table.

## The map file

All numbers are metres. `(0, 0, 0)` is the ground under Link where he arrives, `-z` is ahead of him, `+x` to his right and
`y` is up. [`maps/arena.toml`](../maps/arena.toml) is an example.

| Setting | Meaning |
|---|---|
| `scene` | The scene's internal name (letters, digits, `_`). It should sort last in the game's scene list, e.g. `Zz_KaeGae_Arena`: see [Scene names](#scene-names) |
| `name` | The mod folder's name |
| `tile` | Visible blocks are cut into pieces of at most this size (default 4), so the stone texture isn't stretched far |
| `lighting` | `"field"` (default): Hyrule Field's sky, sun, effects and shadows. `"mixed"`: its sky and sun, with the Deku Tree's other light settings (harsher, no shadows) |
| `night_spawns` | `"stalchild"`: Hyrule Field's Stalchildren, which come out between 20:00 and 6:00. **None came in the arena so far**, see [below](#why-no-stalchildren-came) |
| `enemy_floor` | `{from = [x, z], to = [x, z]}`: the level ground (y 0) enemies can find their way on. Stay 0.4 m off the walls; box pillars inside it aren't cut out. [On models](#enemies-on-models) the ground has to be flat there. Without it the map has the Deku Tree's routes, which don't fit. A placed Wolfos worked with it |
| `[[enemy]]` | `actor` (e.g. `"Enemy_Wolfos"`), `at` and `yaw` (degrees): one of the game's enemies. A Wolfos works; no other enemy has a recorded result |
| `[[box]]` | `from` and `to`: two opposite corners, the lower numbers in `from` |
| `[[stairs]]` | The same, plus `steps` and `up` (`"+x"`, `"-x"`, `"+z"`, `"-z"`: the way they climb) |
| `mirror` | On either: `"x"`, `"z"` or `"xz"` adds the mirrored copies |
| `visible`, `solid` | On either: `visible = false` is an invisible wall, `solid = false` is only for looks |

The way out is always in the same place: behind Link, about 3 to 9 m from where he arrives (x -3 to 3, z 3 to 9 on the map).
Walking in there takes him back to Kokiri Forest. Leave level floor (y 0) there, up to z 9.5; the arena has a doorway
and a passage.

Every box is drawn with the game's 1 m stone block (`Land_SacredForest_Prop_A_06`), scaled. Chests aren't supported yet.

### Scene names

A new scene should sort last in the game's scene list (`RSDB/GameBancInfo`), so give it a name like `Zz_KaeGae_Arena`. Names starting with
`KaeGae_`, which `maps/arena.toml` still uses, don't: they land before Kakariko Village and Kokiri Forest and move every later row down.

ocarina-forge [reports](https://github.com/glinesbdev/ocarina-forge/blob/main/docs/formats.md) that saves record a map by its row's
place. In its test, a new row in the middle made a Kokiri Forest save show as corrupted, and the same save loaded once the scene sorted
last. That was on Longshot. **Not checked on Fritchii yet.**

### Notes on enemies (read from the game's files, 22 Dec 2026)

- The game never places `Enemy_Stalchild` by hand; its spawner (`EnemyAutoPlacementParams`, [enemy-spawning.md](enemy-spawning.md))
  makes them near Link. Its `StalchildParam` has `CreateStartTime` 20 and `CreateEndTime` 6, and outside those hours it sinks away.
- `Enemy_Wolfos` and `Enemy_Tektite_Blue` are placed by hand in the game with next to no settings. A Tektite has no
  path-finding settings, so it's the one to try if the walking routes turn out to be the problem.
- [`tools/navmesh.py`](../tools/navmesh.py) makes the routes: SageRoom's file, from your own dump, cut down to one rectangle.

### Why no Stalchildren came

Three night builds were tried: with the flat walking mesh, with the Deku Tree's own mesh, and without `DungeonParam`. Offsets are in the
1.1.1 `main`.

- **Confirmed in the code:** before a Stalchild rises, the game looks straight down at the chosen spot and reads the floor's material. It
  drops the spot if that is 7 (Stone) or 14 (Wood) (`0x120521c` to `0x120522c`).
- **Confirmed in the built files:** all of the arena's collision boxes are `Material_Wood_Thick`, the builder's default, whatever the blocks
  look like. An enemy placed by hand doesn't go through this check.
- **Likely, not proven:** that this is the only thing in the way. For the build with the Deku Tree's mesh, the mesh is likely a second
  reason.

The next test is the same map with a soil floor. It hasn't been run: [steps and signs](handoff/README.md#1-stalchildren-in-the-arena-on-a-soil-floor).

## Your own models

`[[mesh]]` brings in an OBJ file (from Blender or a script; metres, Y up) and `[[material]]` says how each of its materials
looks. Collision is made from the same triangles, so slopes, ramps and round shapes are meant to be solid just as they look.
[`maps/island.toml`](../maps/island.toml) is an example; run `python3 maps/island/make.py` first, which makes its models and
textures. Boxes and meshes can be mixed.

| Setting | Meaning |
|---|---|
| `[[mesh]]` `file` | The OBJ, from the map file's folder. Its `usemtl` names pick the materials |
| `at` | Moves it: `[x, y, z]` |
| `visible`, `solid` | `solid = false` for leaves and far scenery; `visible = false` for a simpler collision model of its own |
| `[[material]]` `name` | Up to 16 letters or digits, as in the OBJ |
| `albedo` | The colour picture (stored at 512 x 512) |
| `normal` | A normal map, green up (OpenGL style; stored at 768 x 768). Left out: flat |
| `roughness` | A grey picture (stored at 512 x 512), or a number from 0 (mirror) to 1 (matt). Default 0.8 |
| `surface` | What Link walks on: `dirt`, `grass`, `sand`, `snow`, `stone` (default), `metal`, `wood`, `ice` |

- Textures repeat outside 0 to 1. Faces are one-sided: seen from their front (counter-clockwise) only.
- Up to 65,535 vertices per material and map. Keep the models within about 64 m of their middle, or edges get rounded.
- No see-through or glowing materials yet: every material uses the stone block's shader.

**Status (21 Dec 2026): `maps/island.toml` works** in Fritchii v6.5 on 1.1.1. Claude ran the tests; KaboWabo hasn't recorded seeing it.

| Tried in the game | Result |
|---|---|
| Loading | Loads, 60 FPS in the first test |
| Models | Visible, with their textures and shadows (since b3543b9; before that they were invisible) |
| Mesh collision | Link stands on the ground, follows the path, walks up the ramp (about 28°) and stops at both arch pillars |
| The way out | Works |

- **Not tested:** the trees, boulders and shrine walls as obstacles, the island's edges, going in a second time, saving there, sound, slopes
  steeper than the ramp, Longshot, 1.0.0, a real Switch 2.
- The game froze once on a black screen, after a warp to the Market by mistake. The cause isn't known.
- Kokiri Forest ran at 37 to 38 FPS after leaving the island. The cause is unknown, as with the arena.

### Enemies on models

**No enemy has been tried on a model map in the game.** The checks below pass their tests, and a build of the island with a Wolfos passes
`verify`; that is all.

- `check` takes the ground's height from the solid triangles, so an `[[enemy]]` can stand on a hill. It refuses one more than 1 m above the
  ground, under it or inside a model.
- `enemy_floor` is one level face at y 0, whatever the ground does. On models, `check` only allows it where the ground is within 0.2 m of y 0
  everywhere and no model stands in it, and says where it isn't. An enemy outside it gets a warning: it can't find its way there.
- **Why 0.2 m**, the strictest of three limits in the game: enemies take a higher step for a wall (`ThresholdStepHeightOffsetAsWall` 0.2 in
  `EnemyBase`'s `CharacterControllerParam`, read from the files; what it does is taken from its name). The Stalchild spawner looks for the
  walking mesh from 0.5 m below the spot to 1.5 m above it (`0x111dfc4` to `0x111dff0` in the 1.1.1 `main`). The path-finder's
  `VerticalTolerance` defaults to 3.5 m (`0x3ef66a8`).
- On the island, the largest rectangle that passed is `enemy_floor = {from = [-3.5, -8], to = [3.5, 8]}`: the path and the grass beside it,
  from the arrival almost to the arch. It wasn't an exhaustive search.
- **Hills need a real walking mesh.** `tools/navmesh.py` only fills in SageRoom's file, which has room for 12 faces, 51 edges and 27
  vertices. For slopes it would have to write a larger file: faces that follow the ground, kept away from walls and drops, edges that know
  their neighbours, the search tree over the faces, and the coarse route map (clusters). None of that is written.

**First game test, not run yet:** add this to a copy of `maps/island.toml`, the first line above the first `[[mesh]]`, and build it. Go in by
day and walk to (2.5, -6), right of the path.

```toml
enemy_floor = {from = [-3.4, -7.9], to = [3.4, 2.5]}

[[enemy]]
actor = "Enemy_Wolfos"
at = [2.5, 0, -6]
```

- **Pass:** the Wolfos stands on the grass, follows Link inside the rectangle, fights and can be beaten.
- **It falls through or floats:** the ground height is wrong. **It stands still:** look at the walking mesh.

**Stalchildren on the island:** the spawner refuses Stone (7) and Wood (14). Read from the built collision file, not seen in the game:

| Ground | `surface` | Stalchildren |
|---|---|---|
| Grass, most of what can be walked on | `grass` (2) | Not refused for the material |
| The path, arch, shrine, boulders and rock | `stone` (7) | Refused |
| Ramp, deck, tree trunks | `wood` (14) | Refused |

They also need the walking mesh with 0.6 m of room around the spot, so with the flat `enemy_floor` above only the grass strips beside the path
are left. The materials stay as they are: grass already passes.

How it works: each material becomes a copy of the stone block's actor with new geometry and textures
([`tools/kaemesh.py`](../tools/kaemesh.py)). The solid triangles become a `.bphsh` ([`tools/phsh.py`](../tools/phsh.py)) on
the same kind of collision host as the boxes, through `PhshMesh` instead of `Box` in its `ShapeParam`.

## What is checked without the game

`check` (the layout): Link has solid ground and isn't inside a box; the total block count stays under
12,000 (12,749 loaded properly 3 of 3 times in S32; 25,471 didn't always in S28) and the blocks near one spot under 6,000
(S30 stopped drawing at about 6,400); boxes that overlap; whether he can reach the way out; how much of the floor he can walk to;
whether enemies stand on solid ground and `enemy_floor` is level ground.

`verify` (the built files, also run by `build`): each known cause of a crash or stall in the
[test log](../mods/custom-map-tests/README.md).

| Checked | Test that found it |
|---|---|
| Every file's size table entry is as big as the file and the original's | S1, S2 |
| Each collision shape has room for its parts, and at most 1,022 of them | B5, B29 |
| Both placement files' `FilePath` is the scene's `Banc.Main` | S3 |
| The entrance actors are placed, and the exit door is joined to its trigger area | S13, S19, the arena's first run |
| The scene has its `GameBancInfo` row, `BancBasedResource` entries and door | S1 on |
| Every new actor has a pack and its RSDB rows, and each host's files point at each other | B36 |

A clean result means none of the known mistakes are there. Whether the map loads, looks right and feels right still needs
the game.
