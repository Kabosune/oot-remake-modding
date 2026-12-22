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
| The way out | Works, three times, with `lighting = "mixed"`: Kokiri Forest with HUD and control, and back in through the door. Not tried with `"field"` |
| `lighting = "field"` | Loads, also after a save reload. Real shadows and clouds, and softer daylight than `"mixed"` |
| Frame rate | About 60 FPS with 205 blocks; 47 to 60 with 548 |

Known flaws:

- The sunlit floor is still very bright at noon.
- The minimap still shows the Deku Tree's first floor.
- Holding the stick while leaving can walk Link straight back in (the normal Deku Tree wasn't compared).
- Close to a ledge or the stage the camera can go into a block (seen twice).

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
| `scene` | The scene's internal name (letters, digits, `_`), e.g. `KaeGae_Arena` |
| `name` | The mod folder's name |
| `tile` | Visible blocks are cut into pieces of at most this size (default 4), so the stone texture isn't stretched far |
| `lighting` | `"field"` (default): Hyrule Field's sky, sun, effects and shadows. `"mixed"`: its sky and sun, with the Deku Tree's other light settings (harsher, no shadows) |
| `[[box]]` | `from` and `to`: two opposite corners, the lower numbers in `from` |
| `[[stairs]]` | The same, plus `steps` and `up` (`"+x"`, `"-x"`, `"+z"`, `"-z"`: the way they climb) |
| `mirror` | On either: `"x"`, `"z"` or `"xz"` adds the mirrored copies |
| `visible`, `solid` | On either: `visible = false` is an invisible wall, `solid = false` is only for looks |

The way out is always in the same place: behind Link, about 3 to 9 m from where he arrives (x -3 to 3, z 3 to 9 on the map).
Walking in there takes him back to Kokiri Forest. Leave level floor (y 0) there, up to z 9.5; the arena has a doorway
and a passage.

Every box is drawn with the game's 1 m stone block (`Land_SacredForest_Prop_A_06`), scaled. Enemies and chests aren't
supported yet.

## Your own models

`[[mesh]]` brings in an OBJ file (from Blender or a script; metres, Y up) and `[[material]]` says how each of its materials
looks. Collision is made from the same triangles, so slopes, ramps and round shapes should be solid just as they look. That is
the design; only standing on level ground has been tried in the game.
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

**Status (22 Dec 2026), one game test of `maps/island.toml`** in Fritchii on 1.1.1: it loads at 60 FPS and Link stands on the
mesh collision at the right height. The models were invisible, because the `.bfres` relocation table's own position wasn't
updated; that is fixed (b3543b9) but **not tried in the game yet**. Also not tested: textures, slopes, walls, the way out.
Before that run the game froze once on a black screen after a warp to the Market by mistake; the cause isn't known.

How it works: each material becomes a copy of the stone block's actor with new geometry and textures
([`tools/kaemesh.py`](../tools/kaemesh.py)). The solid triangles become a `.bphsh` ([`tools/phsh.py`](../tools/phsh.py)) on
the same kind of collision host as the boxes, through `PhshMesh` instead of `Box` in its `ShapeParam`.

## What is checked without the game

`check` (the layout): Link has solid ground and isn't inside a box; the block count stays under what loaded and drew
properly in tests S28 to S33; boxes that overlap; whether he can reach the way out; how much of the floor he can walk to.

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
