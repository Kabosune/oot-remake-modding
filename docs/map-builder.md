# Map builder

[`tools/kaemap.py`](../tools/kaemap.py) turns a small text file into a map mod: a scene of its own behind Kokiri Forest's
Deku Tree door, with the real Deku Tree left alone. It follows the recipe that worked in test S22
([custom-maps.md](custom-maps.md#making-a-new-scene-works-test-s22-17-nov-2026)) and uses the same code
(`mods/custom-map-tests/build_tests.py`). Game version 1.1.1 only, romfs files only, no Core needed.

**Status (22 Dec 2026): `maps/arena.toml` works** in Fritchii v6.5 on 1.1.1. Not tried on a real Switch 2, Longshot or 1.0.0.

| Tried in the game | Result |
|---|---|
| Loading (first build) | 4 of 4 proper: once after boot, three times after reloading the save in the same session |
| Collision | Floor, stairs, stage and ledges at their heights; walls and a pillar stop Link where he was walked into them |
| Gaps between blocks | Sky showed through at first. None seen since the filler blocks went in |
| The way out | Works with both lightings: Kokiri Forest with HUD and control. With `"mixed"` three times, and back in through the door |
| Saves | A Kokiri Forest save made without a map loads with one installed, and one made with the arena installed loads without it. No save showed as corrupted ([scene names](#scene-names)) |
| `lighting = "field"` | Loads, also after a save reload. Real shadows and clouds, and softer daylight than `"mixed"` |
| A placed enemy | A Wolfos (`[[enemy]]`, with `enemy_floor`) moves, fights and can be beaten |
| Stalchildren (`night_spawns`) | On a soil floor they rise, come to Link, hurt and even kill him, can be beaten, come again, and dig in after morning. On the wooden floor none came ([why](#why-the-floor-is-soil-for-stalchildren)) |
| Frame rate | About 60 FPS with 205 blocks; 47 to 60 with 548 |

These are Claude's test runs of 21 and 22 December; KaboWabo hasn't recorded seeing them.

Known flaws:

- The sunlit floor is still very bright at noon.
- The minimap still shows the Deku Tree's first floor.
- Holding the stick while leaving can walk Link straight back in (the normal Deku Tree wasn't compared).
- Close to a ledge or the stage the camera can go into a block (seen twice).

Not a map problem, as far as measured: Kokiri Forest runs slowly after leaving a map (39 to 44 FPS on 22 December), but with no map
installed the same spot also dropped from 50 to 37 to 42 FPS within about a minute, while the graphics card was hot (87 to 88 °C). A difference
of a few FPS can't be ruled out.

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
| `scene` | The scene's internal name (letters, digits, `_`). It should sort last in the game's scene list, e.g. `Zz_KaeGae_Arena`: see [Scene names](#scene-names). Left out, it's `Zz_` and the map's `name` |
| `name` | The mod folder's name |
| `tile` | Visible blocks are cut into pieces of at most this size (default 4), so the stone texture isn't stretched far |
| `lighting` | `"field"` (default): Hyrule Field's sky, sun, effects and shadows. `"mixed"`: its sky and sun, with the Deku Tree's other light settings (harsher, no shadows) |
| `night_spawns` | `"stalchild"`: Hyrule Field's Stalchildren, which come out between 20:00 and 6:00. The boxes then count as soil unless the map says otherwise. Give it an `enemy_floor` too |
| `box_material` | What all the boxes count as, walls too: one of the game's collision presets, such as `"Material_Soil"`, `"Material_Grass"` or `"Material_Stone"`. It doesn't change how they look. Default: `"Material_Soil"` with `night_spawns`, else `"Material_Wood_Thick"`. The builder doesn't check that the game has the preset |
| `enemy_floor` | `{from = [x, z], to = [x, z]}`: the level ground (y 0) enemies can find their way on. Stay 0.4 m off the walls; pillars inside it aren't cut out. Without it the map has the Deku Tree's routes, which don't fit. A placed Wolfos and Stalchildren worked with it |
| `[[enemy]]` | `actor` (e.g. `"Enemy_Wolfos"`), `at` and `yaw` (degrees): one of the game's enemies. A Wolfos works; no other enemy has a recorded result |
| `[[box]]` | `from` and `to`: two opposite corners, the lower numbers in `from` |
| `[[stairs]]` | The same, plus `steps` and `up` (`"+x"`, `"-x"`, `"+z"`, `"-z"`: the way they climb) |
| `mirror` | On either: `"x"`, `"z"` or `"xz"` adds the mirrored copies |
| `visible`, `solid` | On either: `visible = false` is an invisible wall, `solid = false` is only for looks |

The way out is always in the same place: behind Link, about 3 to 9 m from where he arrives (x -3 to 3, z 3 to 9 on the map).
Walking in there takes him back to Kokiri Forest. Leave level floor (y 0) there, up to z 9.5; the arena has a doorway
and a passage.

Every block is the game's 1 m stone block (`Land_SacredForest_Prop_A_06`), scaled. Chests and other textures aren't
supported yet.

### Scene names

Give a new scene a name that sorts last in the game's scene list (`RSDB/GameBancInfo`): `Zz_` in front is enough, as in `Zz_KaeGae_Arena`.
`check` warns about a name that doesn't, but the map still builds.

**This is a precaution, not a proven fix.** ocarina-forge [reports](https://github.com/glinesbdev/ocarina-forge/blob/main/docs/formats.md)
that saves record a map by its row's place. On Longshot, a new row in the middle made a Kokiri Forest save show as corrupted, and the
same save loaded once the scene sorted last. On Fritchii we saw no problem with either name (22 December, one save each way): a save made
without a map loaded with `KaeGae_Arena` and with `Zz_KaeGae_Arena`, and one made with `Zz_KaeGae_Arena` loaded without it. Longshot and a
real Switch 2 weren't tried.

Putting `Zz_` in front of an existing map's name changes only the scene's name: its placement hashes and collision hosts stay the same.

### Notes on enemies (read from the game's files, 22 Dec 2026)

- The game never places `Enemy_Stalchild` by hand; its spawner (`EnemyAutoPlacementParams`, [enemy-spawning.md](enemy-spawning.md))
  makes them near Link. Its `StalchildParam` has `CreateStartTime` 20 and `CreateEndTime` 6, and outside those hours it sinks away.
- `Enemy_Wolfos` and `Enemy_Tektite_Blue` are placed by hand in the game with next to no settings. A Tektite has no
  path-finding settings.
- [`tools/navmesh.py`](../tools/navmesh.py) makes the routes: SageRoom's file, from your own dump, cut down to one rectangle.

### Why the floor is soil for Stalchildren

With `night_spawns`, the boxes count as `Material_Soil` by default. **That the wooden floor was what kept them away is well supported, not
proven:** the two builds weren't compared on the same day.

- **Confirmed in the code** (1.1.1 `main`): before a Stalchild rises, the game looks straight down at the chosen spot and reads the floor's
  material. It drops the spot if that is 7 (Stone) or 14 (Wood) (`0x120521c` to `0x120522c`). An enemy placed by hand doesn't go through
  this check.
- **Seen in the game, 21 December:** none came in three builds with the wooden floor: with the flat walking mesh (N1), with the Deku Tree's own
  mesh (N2) and without `DungeonParam` (N4).
- **Seen in the game, 22 December:** they came in all three visits to N5 in which Link walked around at night. N5 is N1 with only the boxes'
  material changed. Two rose about 15 to 20 seconds after he started walking, a group of three about a game hour later. The real Hyrule Field,
  tried first, had them too.
- **Not checked:** N1 wasn't run again that day. The material goes for walls and stairs too; only the floor alone wasn't tried.

Set `box_material` for something else. `check` warns if it's wood or stone.

## What is checked without the game

`check` (the layout): Link has solid ground and isn't inside a box; the total block count stays under
12,000 (12,749 loaded properly 3 of 3 times in S32; 25,471 didn't always in S28) and the blocks near one spot under 6,000
(S30 stopped drawing at about 6,400). **Larger maps aren't supported:** they fail to load, and [why](custom-maps.md#large-maps-dont-load-reliably-the-cause-is-open) is
open. It also looks at boxes that overlap, whether Link can reach the way out and how much of the floor he can walk to.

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

## For testing one change

- `build --scene <name>` and `build --material <preset>` override the map file. `--scene` changes only the scene's name.
- [`tools/mapdiff.py`](../tools/mapdiff.py) lists every value that differs between two built maps, also inside packs and the size table:
  `python3 tools/mapdiff.py <control mod> <test mod> --romfs <your dump's romfs>`. Add `--rename OLD=NEW` for a renamed scene.
