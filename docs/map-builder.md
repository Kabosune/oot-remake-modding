# Map builder

[`tools/kaemap.py`](../tools/kaemap.py) turns a small text file into a map mod: a scene of its own behind Kokiri Forest's
Deku Tree door, with the real Deku Tree left alone. It follows the recipe that worked in test S22
([custom-maps.md](custom-maps.md#making-a-new-scene-works-test-s22-17-nov-2026)) and uses the same code
(`mods/custom-map-tests/build_tests.py`). Game version 1.1.1 only, romfs files only, no Core needed.

**Status (21 Dec 2026): the first build of `maps/arena.toml` works** in Fritchii v6.5 on 1.1.1: it loaded with control and
HUD 4 of 4 times (once after boot, three times after reloading the save in the same session) at about 60 FPS, and the
blocks, floor heights, stairs and walls match the collision.

Seen in that run, still open:

- Sky shows through thin gaps between the blocks. A second block inside each box closed the ones between tiles but not a
  corner, and stuck out in places. The builder now uses smaller ones, deeper inside, that reach into the box next door:
  not tried in the game yet.
- There was no way out. The Deku Tree's exit door has no trigger of its own: an `Area` actor (its `Scale` is the half-size,
  measured at Kokiri's door) is joined to it by an entry in `AiGroups`, and the builder dropped both. It now keeps them:
  not tried in the game yet.
- The stone and sky are much too bright in daylight, and the far end is very dark at night (time passes in the arena).
  Being tried: `lighting = "field"` (below).
- The minimap still shows the Deku Tree's first floor.
- Once the camera went into the stage after Link dropped off it; not reproduced.

```
python3 tools/kaemap.py check   maps/arena.toml
python3 tools/kaemap.py preview maps/arena.toml arena.png
python3 tools/kaemap.py build   maps/arena.toml --romfs <your dump's romfs> --out <dir>
python3 tools/kaemap.py verify  "<dir>/KaeGae Map - Arena" --romfs <your dump's romfs>
```

Needs Python 3.11 and `pip install zstandard numpy` (`pillow` too for `preview`). `build` makes `KaeGae Map - <name>/romfs/`;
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
| `lighting` | `"mixed"` (default): Hyrule Field's sky and sun with the Deku Tree's other light settings. `"field"`: Hyrule Field's `RenderingMode`, `EnvSetName`, effects and shadows too (an experiment) |
| `[[box]]` | `from` and `to`: two opposite corners, the lower numbers in `from` |
| `[[stairs]]` | The same, plus `steps` and `up` (`"+x"`, `"-x"`, `"+z"`, `"-z"`: the way they climb) |
| `mirror` | On either: `"x"`, `"z"` or `"xz"` adds the mirrored copies |
| `visible`, `solid` | On either: `visible = false` is an invisible wall, `solid = false` is only for looks |

The way out is always in the same place: behind Link, about 3 to 9 m from where he arrives (x -3 to 3, z 3 to 9 on the map).
Walking in there should take him back to Kokiri Forest. Leave level floor (y 0) there, up to z 9.5; the arena has a doorway
and a passage.

Every block is the game's 1 m stone block (`Land_SacredForest_Prop_A_06`), scaled. Enemies, chests and other textures aren't
supported yet.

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
