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

Needs Python 3.11 and `pip install zstandard numpy` (`pillow` too for `preview`; `pillow astc-encoder-py` for maps with
their own models or a block world). `build` makes `KaeGae Map - <name>/romfs/`;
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
| `[night_light]` | Lighter shade from the late afternoon to dawn: [Dark nights](#dark-nights). Left out, the nights are Hyrule Field's. New block worlds get it from `import` |
| `tile` | Visible blocks are cut into pieces of at most this size (default 4), so the stone texture isn't stretched far |
| `lighting` | `"field"` (default): Hyrule Field's sky, sun, effects and shadows. `"mixed"`: its sky and sun, with the Deku Tree's other light settings (harsher, no shadows) |
| `night_spawns` | `"stalchild"`: Hyrule Field's Stalchildren, which come out between 20:00 and 6:00. The boxes then count as soil unless the map says otherwise. Give it an `enemy_floor` too |
| `box_material` | What all the boxes count as (models have `surface` instead), walls too: one of the game's collision presets, such as `"Material_Soil"`, `"Material_Grass"` or `"Material_Stone"`. It doesn't change how they look. Default: `"Material_Soil"` with `night_spawns`, else `"Material_Wood_Thick"`. The builder doesn't check that the game has the preset |
| `enemy_floor` | `{from = [x, z], to = [x, z]}`: the level ground (y 0; [on a block world](#enemies-on-a-block-world) at any height) enemies can find their way on. Stay 0.4 m off the walls; box pillars inside it aren't cut out. [On models](#enemies-on-models) the ground has to be flat there. Without it the map has the Deku Tree's routes, which don't fit. A placed Wolfos and Stalchildren worked with it |
| `enemy_faces`, `[[enemy_ramp]]` | Instead of `enemy_floor`: up to 12 joined faces, also sloping ones, and an invisible ramp over a step that only enemies touch. Both work, up to 45 degrees: [Enemies on slopes](#enemies-on-slopes) |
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

Give a new scene a name that sorts last in the game's scene list (`RSDB/GameBancInfo`): `Zz_` in front is enough, as in `Zz_KaeGae_Arena`.
`check` warns about a name that doesn't, but the map still builds.

**This is a precaution, not a proven fix.** ocarina-forge [reports](https://github.com/glinesbdev/ocarina-forge/blob/main/docs/formats.md)
that saves record a map by its row's place. On Longshot, a new row in the middle made a Kokiri Forest save show as corrupted, and the
same save loaded once the scene sorted last. On Fritchii we saw no problem with either name (22 December, one save each way): a save made
without a map loaded with `KaeGae_Arena` and with `Zz_KaeGae_Arena`, and one made with `Zz_KaeGae_Arena` loaded without it. Longshot and a
real Switch 2 weren't tried.

Putting `Zz_` in front of an existing map's name changes only the scene's name: its placement hashes, collision hosts and models stay the same.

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
- Collision wider than 80 m is split over several hosts, into halves or an even grid, whichever takes fewer.
- Web Shooters takes this collision, boxes too, for fixed ground, so webs swing Link as in Hyrule. That needs 0.1.2: 0.1.1 took it for something that can move, and low or flat webs dragged him: [what webs hold on to](forest-course.md#what-webs-hold-on-to-here).

**Status (22 Dec 2026): `maps/island.toml` works** in Fritchii v6.5 on 1.1.1. Claude ran the tests; KaboWabo hasn't recorded seeing them.

**Under its new scene name, `Zz_KaeGae_Island` ([why](#scene-names)), it works too** (22 December): arriving with HUD and control, the models and
textures, the path, one arch pillar, the ramp, leaving to Kokiri Forest and going in a second time, at about 60 FPS on the island. The boulder, the
tree, the shrine, the edge and the Wolfos were tested under the old name, `KaeGae_Island`, and not again.

| Tried in the game | Result |
|---|---|
| Loading | Loads, 60 FPS in the first test |
| Models | Visible, with their textures and shadows (since b3543b9; before that they were invisible) |
| Mesh collision | Link stands on the ground, follows the path, walks up the ramp (about 28°) and stops at both arch pillars |
| Boulder, tree, shrine | Solid. He can step onto the boulder. The tree, a column and the crystal stop him; the shrine has no walls, and its altar can be climbed |
| The edge | Nothing stops him. He falls, the screen is black for about 2 seconds, and he is back at the entrance with one heart less |
| The way out | Works, and so does going in again: HUD and control both times |
| A placed Wolfos | Stands on the grass, follows Link, bites and can be beaten. It needs [`enemy_floor`](#enemies-on-models), and isn't in `maps/island.toml` |

- **Not tested:** sound, saving there, slopes steeper than the ramp, Longshot, 1.0.0, a real Switch 2. One boulder and one tree were tried.
- The game froze once on a black screen, after a warp to the Market by mistake. The cause isn't known.

### Enemies on models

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
  vertices. [`enemy_faces`](#enemies-on-slopes) uses that room for a few joined faces. A whole hill needs a larger file with a coarse route
  map of several groups, and faces made from the ground. That isn't written.

**Seen in the game on 22 December:** the island with these lines added, the first one above the first `[[mesh]]`. The Wolfos stood on the grass, came to
Link, bit him (and killed him on the first visit) and was beaten on the second.

```toml
enemy_floor = {from = [-3.4, -7.9], to = [3.4, 2.5]}

[[enemy]]
actor = "Enemy_Wolfos"
at = [2.5, 0, -6]
```

**Not checked:** whether enemies stop at the borders of `enemy_floor`, any other enemy on a model map, an enemy on a hill.

**Stalchildren on the island** haven't been tried. The spawner refuses Stone (7) and Wood (14); read from the built collision file:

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

### Enemies on slopes

**They work:** a Wolfos goes up and down a slope of 26.6 or 45 degrees, also on an invisible ramp that only enemies touch. Seen in the game on 22 December 2026 (Claude's test runs,
1.1.1, Fritchii), with one Wolfos, ramps 10 m wide and one 1 m step:

| Map | Ramp up the 1 m step | Loads | The Wolfos | Link |
|---|---|---|---|---|
| H1 | Visible, 26.6 degrees | 1 fresh start, 2 more entries | Comes up, fights on top, comes down | Not tried |
| H3 | Visible, 45 degrees | 1 fresh start, 2 more entries | The same | Walks up without climbing, y rises evenly. He can stand on it without sliding |
| H5 | `[[enemy_ramp]]`, 26.6 degrees | 2 of 2 fresh starts | The same | Doesn't feel it |
| H6 | `[[enemy_ramp]]`, 45 degrees | 2 of 2 fresh starts, 1 more entry | The same | Doesn't feel it, and climbs the step as usual |
| H2 | The game's own wall for enemies, 45 degrees | 1 fresh start, 1 more entry | **Stops at the step**, 3 of 3 rounds | Doesn't feel it |

- On the hidden ramps its feet are over empty air, about half a block up by the middle of H5's. At running speed it looks like a jump down. It was never seen standing still there.
- 49 to 61 FPS, on a graphics card at 84 to 88 °C that was slowing itself down.
- **Not checked:** several steps in a row, corners, narrow ramps, other enemies, bombs, arrows and dropped things on a ramp, sound, night. There is no picture of the way up: the Wolfos was on the platform
  right after.

```toml
enemy_faces = [                      # the floor, a slope up a 1 m step, and the ground on top
    [[-4.6, 0, -13], [4.6, 0, -13], [4.6, 0, -25], [-4.6, 0, -25]],
    [[-4.6, 1, -12], [4.6, 1, -12], [4.6, 0, -13], [-4.6, 0, -13]],
    [[-4.6, 1, -4.4], [4.6, 1, -4.4], [4.6, 1, -12], [-4.6, 1, -12]]]

[[enemy_ramp]]                       # over the step, only for enemies
from = [-5, 0, -13]
to = [5, 1, -12]
up = "+z"
```

- **`enemy_faces`** replaces `enemy_floor`. Each face is a list of corners `[x, y, z]`, flat, convex and at most 45 degrees steep. Neighbours share an edge, corner for
  corner: where a narrow ramp meets a wide floor, the floor's face needs corners there too. All faces have to be joined. The room is 12 faces, 51 edges and 27 corners.
- Keep the faces 0.4 m away from walls and drops, as the game's own meshes do. The builder doesn't do it for you.
- `check` refuses a face without solid ground within 0.2 m under or over it, or with something solid standing in the way. An `[[enemy_ramp]]` counts as ground.
- **`[[enemy_ramp]]`** is one invisible slope from the box's low side to its high side. `up` is the way it climbs. It can't be steeper than 45 degrees, so it has to be at least as long as it is high.

#### The ramp only enemies touch

**Read from the 1.1.1 files:**

- The game's walls for enemies, `AirWallEnemy`, hit only characters (`HitOnlyCharacter`) of the kind enemy (`HitOnlyEnemy`), and `Enemy_Wolfos` is of that kind.
- Their body is static (no `MotionType`). In the six dungeons looked at, all 212 placed ones are listed in the scene's ready-made collision file, `Phive/StaticCompoundBody`. Our maps have
  an empty one. Chests and enemies are listed there too, so the list alone proves nothing, but a static object placed in a new spot [has no collision](custom-maps.md#collision-what-the-round-1-tests-showed-12-nov-2026).
- `FldObj_AirWall_Animal` is the same kind of wall for animals, on a body that isn't static: `MotionType` 4269567940, as in the game's flag, which carries all our collision.
- The Wolfos's body is 1 m in radius and 2 m high. It starts to slide at 50 degrees (`LimitAngleDeg`).
- No floor only for enemies was found in the game. The one `AirWallEnemy_Ridable` in it, in the Forest Temple, stands above the walking mesh.

**Concluded, not proven:** H2 placed `AirWallEnemy_Ridable`, so most likely there was no ramp for the Wolfos. A body of 1 m radius stops with its centre 1 m in front of the step, and that is where it stood. H2 says
nothing about 45 degrees or about ramps only for enemies. H5 and H6 fit this, but don't prove it.

**So the ramp has a body of its own:** a mesh on a copy of the flag, as for models, with `AirWallEnemy_Ridable`'s filters and layers. H5 and H6 show that it works.

[`maps/hills/make.py`](../maps/hills/make.py) makes the maps of H1, H3, H5 and H6: the arena with a 1 m platform, a Wolfos on the floor beyond it. H4, H2's wall at 26.6 degrees, was built and never run.

**Room in a block world:** the large test world has 12,786 block edges with ground exactly 1 m lower beside them. A ramp two blocks long (26.6 degrees) has room at 7,090 of them, and at 2,876 if it also has to
be two blocks wide, like a Wolfos. The largest piece of joined ground is then 27 % of all ground, against 64 % with 45 degree ramps two blocks wide. Walls and drops beside a ramp aren't counted.

## Block worlds

`[blocks]` turns a Minecraft-style world into a few large models with box collision. Placing one object per block fills the game's list of
nearby objects, and [large maps then fail to load](custom-maps.md#large-maps-the-full-list-of-nearby-objects-stops-them).

**Status (22 Dec 2026): it works.** The dark nights have a setting, which new worlds get: [Dark nights](#dark-nights). The test world ran in Fritchii v6.5 on 1.1.1 in two versions: S42, with `"mixed"` lighting and
the block pictures as they are, and S46, with the settings that are now the defaults. Claude ran the tests; KaboWabo hasn't recorded seeing them.

| Tried in the game | Result |
|---|---|
| Loading | S42: 3 of 3 fresh starts and a second entry. S46: one fresh start and a second entry |
| The map | All there in every direction looked at, no seams or missing pieces, pictures the right way up |
| Collision | S42: right at 8 of 8 heights; blocks stop Link where they're drawn. S46 has the same collision; only a few metres were walked |
| The way out | Works in both, although the ground there is a slope |
| Frame rate | 60 FPS at the start and over the village; S42 also 60 m to the west |
| Light by day | S46: right colours at 9:28, 12:11 and 15:30, real shadows. Snow, and sand in the morning, are close to white in full sun |
| **Dusk and night** | **Dark without `[night_light]`.** In S46 the shade is close to black in places (18:49, 1:12), darker than in S42. With it (S58, S61) both are readable; from about 4:00 to 5:30 it's still dim |
| Pictures close up | S46: crisp, no wrong colours at the edges. No flicker in stills about half a second apart, so very fast flicker could have been missed |
| Weather | S46 at noon: clear and rain are fine |

Also seen: a fine ripple on some slanted block faces, weaker with smooth pictures. The cause isn't known.

**Not checked:** sound, snow, thunder and cloudy weather, long walks far from the start, Longshot, 1.0.0, a real Switch 2.

```
python3 tools/kaeblocks.py import <world.glb> <folder> --name "My World"
python3 tools/kaemap.py build <folder>/map.toml --romfs <your dump's romfs> --out <dir>
```

`import` reads a `.glb` exported with Mineways and writes `blocks.npz` and a `map.toml`, with [`[night_light]`](#dark-nights) `ambient = 8` in it. Take those lines out for
Hyrule Field's own nights, or to use the map together with another mod that changes `Pack/EnvPalette.pack`, such as Dark Deku Tree. `--start X Z` picks the block column Link arrives on,
and `--scale` is the number of blocks per unit in the file. [`tools/kaeblocks.py`](../tools/kaeblocks.py) describes `blocks.npz`, so other tools can write one.
Check the licence of a world and its textures before sharing a map made from it.

| Setting | Meaning |
|---|---|
| `[blocks]` `file` | The `blocks.npz`, from the map file's folder. One block is 1 m |
| `at` | Where the grid's low corner goes. Link arrives at `(0, 0, 0)`, so a block's top has to be there |
| `chunk` | The size of one model in metres, 8 to 64 (default 48) |
| `brightness` | How much of their light the block pictures keep, 0.1 to 1 (default 0.5; 1 leaves them as they are). Only 0.5 and 1 have been in the game |
| `sharp` | `true` (default) keeps the pictures' pixels hard-edged up close, `false` smooths them |

**Leave `lighting` out, or set it to `"field"`** (the default). `check` warns if a block world uses `"mixed"`: it's washed out around midday ([why](#the-light)).

Boxes, models and [enemies](#enemies-on-a-block-world) can be added as in any map (only enemies have been tried in the game together with a block world). `box_material` counts for all blocks. `preview` doesn't draw block worlds.

**What is lost:** stairs, slabs and other partial blocks become full cubes. Plants, water, lava, glass, fences, ladders, doors, torches and snow
layers are left out (recognised by their Mineways material names), and so is anything not lined up with the grid. Holes in leaves are filled with a dark leaf colour.

### Enemies on a block world

Works in the game: the map below (S47 with the Wolfos, S48 with Stalchildren too), 22 December 2026, Fritchii. These are Claude's test runs.

```toml
enemy_floor = {from = [-37.1, -1.4], to = [-22.9, 8.4]}
night_spawns = "stalchild"          # optional

[[enemy]]
actor = "Enemy_Wolfos"
at = [-33, 6, 4.5]
```

- `enemy_floor` is still **one level rectangle**, but it takes its height from the blocks under it. `check` prints the height it found.
- `check` refuses a rectangle that isn't level, has blocks or a solid model standing in it, or has less than 2 m free above it, and says where. (A Wolfos's
  model is 1.82 m tall.) If more than one level fits, a deck over a floor for example, the highest counts.
- It warns when blocks stand within 0.4 m beside the rectangle.
- Hills and steps don't work yet: they need a walking mesh the builder can't make from the blocks yet ([why](#enemies-on-models)). [Enemies on slopes](#enemies-on-slopes)
  is the first step towards it.
- **`night_spawns` turns the whole block world into soil,** houses and rock too, because `box_material` counts for every block. The collision, and so what steps
  should sound like, changes; the look doesn't. Without it every block counts as thick wood.

**Seen in the game:**

- S48 loaded on 3 of 3 fresh starts, S47 on its only one. 60 FPS on arrival.
- The Wolfos stands on the blocks at y 6, paces, chases Link, takes hearts and can be beaten. After leaving and going in again it is back (S47).
- It stopped at the south-west edge of `enemy_floor` and didn't touch Link one and two blocks below (S47).
- Stalchildren rose at night on this 14.2 x 9.8 m floor, one or two at once (S48, S61). They come to Link, can be beaten, and once beat him. Those up at 6:27 were gone by 6:32.
- **When they came:** the first one about 6 s into running up and down the floor, two more about 13 s after Link moved again (by the game clock, 21:33 to 22:00). About 9 s of standing still brought none; nobody stood still for longer.
- Frame rate with enemies: 54 to 61 in the Wolfos fight in S47. In S48 at night 58 to 61 without an enemy and 44 to 58 with one or two; by day, with only the Wolfos, 38 to 60. The graphics card was at
  87 to 89 °C and slowing itself down, so these numbers don't show what the enemies cost.

**Concluded, not seen as such:** 6 m above and 30 m away from the arrival is no problem for enemies and the night spawner, and neither is merged block collision. The Wolfos most likely stops
where the walking mesh ends, on the other sides too.

**Not checked:** sound (so also whether steps sound like soil), more than two Stalchildren at once, the big one, whether Stalchildren stop at the edge, any other enemy, and the frame rate on a cool PC.

**Read from the code, not measured** ([details](enemy-spawning.md#where-a-stalchild-may-rise)): they rise 6 to 8 m in front of the camera, counted from a point that moves ahead of Link while he runs, and only
where there is `enemy_floor`. So a small floor should leave fewer places than a large one. 14.2 x 9.8 m was enough.

### The light

**Seen in the game** (22 December, the same world, clear weather, one load per build except S42):

| Build | Lighting | `brightness` | `sharp` | By day | Dusk and night |
|---|---|---|---|---|---|
| S42 | `"mixed"` | 1 | no | Washed out from about 10:20 to 15:30, even Link looks pale; almost no shadows | The lightest of the four |
| S43 | `"field"` | 1 | no | Real shadows, but still pale: at 12:11 dirt is cream and stone almost white | Darker than S42 |
| S45 | `"field"` | 0.5 | no | Right: brown dirt, green grass, grey stone, Link normal. Blurry up close | Darker than S43 |
| S46 | `"field"` | 0.5 | yes | As S45, and crisp | As S45: the shade is close to black in places |

S44 (`"mixed"` with `brightness` 0.5) was built and not run.

**Concluded from that:**

- `"mixed"` is the main cause of the glare: S43 changes nothing else and takes most of it away. It puts Hyrule Field's sun into the Deku Tree's rendering settings.
- The block pictures are the smaller cause: halving their light (S45) does the rest. They are brighter than the game's own textures. Average light, from 0 to 1:
  Minecraft grass 0.25, stone 0.21, snow 0.98; samples of the game's: grass 0.07, dirt 0.10, stone 0.15, one snow texture 0.64.
- Both changes also make the nights darker. A `brightness` a little above 0.5 may help there and would make midday paler. That's a guess.

**Sharp pictures:** the block pictures have 16 x 16 pixels, and the game smooths any texture it enlarges. `sharp` turns that off for the colour picture: one byte
per model. The game's own models use such a setting too, though not this exact combination in the ones looked at.

### Dark nights

`[night_light]` gives a map its own light from the late afternoon to dawn. It can be set for any map and is meant for block worlds: `kaeblocks.py import` writes it into the map
file of a new one. A map file without it builds as before.

**Seen in the game** (22 December 2026, the test world, Claude's test runs). S58 is S46 with `ambient = 8`, starting at 17:00:

| Clock | S58 against S46 (colours are red / green / blue of 255) |
|---|---|
| 12:11 | The same within 1 of 255 |
| 15:30 | The same within 4 |
| About 16:40 to 17:15 | **Both close to black in the shade**, darker than S58's dusk and night |
| 18:50 | Shaded dirt 48/16/9 -> 92/49/37 |
| 1:14 | Shaded dirt 9/5/5 -> 56/28/21, grass 10/21/8 -> 59/83/26. The sky is the same |
| 16:26 to 17:39 and 5:29 to 6:53 | No jump: the biggest steps between two pictures are 5 and 3 |

- It loaded on its one fresh start, and again after the way out and after reloading the save. 56 to 61 FPS on a graphics card at 87 to 89 °C.
- Rain at night is readable, and nothing looks broken.
- S54, `brightness = 0.7` without a `[night_light]`, helps little at night, and noon is paler.
- The first builds, S50 (`ambient`) and S52 (`exposure`), didn't load: black screen after the door, 0 of 3 fresh starts. The likely cause is fixed (below). Builds made before the fix
  (S50 to S53) have to be built again; `verify` now refuses them.

**S61** is S48 (enemies) with the same light, starting at 16:00. That is what `ambient = 8` builds now. 3 of 3 fresh starts, 60 FPS on arrival, and the way out and a second entry work.

| Clock | S61 against S46 |
|---|---|
| Noon | The average colour is the same within 1 of 255 |
| 15:30, 15:58 | The same within 4 |
| 15:55 to 17:49 | No jump: the biggest step is 4 |
| 16:30 | Sunlit blocks hardly change (brightest quarter of the picture 66 -> 63), the shade gets lighter (darkest quarter 13 -> 32) |
| 16:40 to 17:15 | Clearly lighter, not black any more. Average at about 17:17: 30/11/5 -> 56/34/24 |
| 1:31, shade at the start | 9/6/5 -> 53/41/20 |
| 4:08 and 5:26, the same place | 4/3/2 -> 19/15/6 and 7/7/8 -> 26/22/12: lighter, but **still dim from about 4:00 to 5:30** |
| 21:18, east end of the enemies' spot, looking west | 2/1/2 -> 13/6/4: **still dim** |

The Wolfos by day and up to two Stalchildren at night fight as in S48, the Wolfos is there at night too, and they are easy to see. The Stalchildren were gone by 6:33.
Kokiri Forest and Hyrule Field at about 1:13 looked the same with S58 and with no map installed.

**Frame rate** (five readings per case; the graphics card was at 87 to 89 °C and slowing itself down in all of them):

| Case | S46 | S48 (enemies) | S61 (enemies and light) |
|---|---|---|---|
| Noon, looking west | 52 to 58 | 48 to 53 | 47 to 57 |
| Noon, looking at the house | 52 to 57 | 53 to 58 | 58 to 61 |
| About 21:20, looking at the house | 57 to 60 | 58 to 60 | 59 to 61 |
| About 21:50, looking west | 47 to 57 | 47 to 54, with two Stalchildren | Not measured |
| Fight by day, the Wolfos | - | - | 53 to 59 |
| Fight at night, the Wolfos and a Stalchild | - | - | 45 to 56 |

**Concluded, not seen as such:** the light and the enemies cost little or no frame rate; the place, the view and the hot card matter more. A cooler card would have to prove it. The dim hours after 4:00
come from the moonlight fading: S46 dims the same way.

**Not checked:** S61 in Kokiri Forest and Hyrule Field, from above, in rain, from 5:30 to 7:00 and after reloading a save (S58 passed all of these); the frame rate on a cool card; sound; more than two
Stalchildren at once; second starts of S54, S56, S57 and S58; a full minute of standing still; `exposure`, `shade_exposure` and another `ambient` than 8; snow, thunder and cloudy weather.

```toml
[night_light]
ambient = 8
```

| Setting | Meaning |
|---|---|
| `ambient` | 1 to 32 (default 1): how many times stronger the light from all around gets. Mostly lifts the shade; moonlit ground changes little |
| `exposure` | 0 to 3 stops (default 0): brightens everything from dusk to dawn, also the sky, the moonlit ground and glowing things. 1 doubles it, 1.5 is 2.8 times |
| `shade_exposure` | 0 to 4 stops (default 0): the same, but only as far as shadow fills the view. In the open the picture should stay as it is |

`check` and `build` refuse unknown settings, numbers outside these limits and a `[night_light]` that changes nothing. They can be combined (not tried).

**Why the shade is black** (read from the 1.1.1 files and `main`; what is seen in the game fits it):

- What is on screen is the light times 2^-exposure. `HemiLightIntensity`, the light from all around, goes through the same exposure (`0x3babc0` to `0x3bac74`,
  file offsets).

  | Hyrule Field, clear sky | `ExposureValue` | Sun or moon | All around | On screen: sun or moon | On screen: all around |
  |---|---:|---:|---:|---:|---:|
  | Noon (from 9:00) | 14 | 110,000 | 100 | 6.7 | 0.006 |
  | Sunset (17:00) | 10.2 | 2,000 | 20 | 1.7 | 0.017 |
  | After sunset (19:00) | 8.5 | 0 | 5 | 0 | 0.014 |
  | Night (19:40) and midnight (23:00) | 6 | 64 | 1 | 1.0 | 0.016 |

- So the light from all around is about 1.6% of the moonlight. In the pictures of S46 at 1:12, shaded dirt and stone have 4 to 4.5% of the brightness of the same blocks in the moonlight.
  By day the bright sky helps out. Right after sunset there is no sun and no moon at all.
- **The real Hyrule Field has baked light on top.** Its palettes multiply the baked sky light by 3 at night and 10 after sunset (`SkyLightAdhocScale`, 1 at noon), and lower the
  exposure by up to 2 stops where the baked light is dark (`ExposureBakeLightCorrect`). Our maps switch baked light off, because the baked files are the Deku Tree's.
  That this is what keeps its nights readable is concluded from the values, not measured.
- `brightness = 0.5` then halves what is left.

**How it works:** the map gets its own `WorldParam`, time tables and dusk-to-dawn palettes ([`tools/nightlight.py`](../tools/nightlight.py)).
Rain and clouds get the same change.

| Clock | What the map has |
|---|---|
| 6:00 to 15:59 | The game's own rows. The 6:00 row blends in from the changed sunrise, so some time after 6:00 may differ |
| 16:00 | Its own row with `ambient` only. The sun is still up, and `exposure` would brighten what it shines on too |
| 17:00 to 5:59 | Its own rows with all three settings |

A row starts to blend in at its own time: in the pictures S58 and S46 fade alike until 17:00, and from 17:03 on S58 gets lighter. How long a blend takes in clock time
isn't known; the rows say 30, but S58 was still getting lighter at 17:39. **The 16:00 row is new since S58**, for the gap it left from 16:40 to 17:15, and closes it (S61).

**Why S50 and S52 didn't load:** the game reads a `WorldParam` into memory as large as its size table entry and builds its settings in what is left. The map's own file has longer
names, 1,132 bytes instead of Hyrule Field's 960, but had Hyrule Field's entry, 6,720. That left 5,588 bytes; every `WorldParam` of the game has 5,664 or more. Both logs show
the last setting in the file, `VolumeFogNoiseParams`, being written to address 0 while the scene loads its `WorldParam` (`0x3cddb0`, `0x344da08`, file offsets in `main`).
The entry now grows with the file, and `verify` checks it. The map's new files in the pack are also aligned to 8 bytes now, as all of the game's are; nothing shows that mattered.
In the game this is a crash: all three logs of S50 and S52 have a jump to an empty address, called from `0x612bd8`. The emulator runs on, so it looks like endless loading.
The builds that load fit this: S56 (only S50's larger pack, not aligned), S57 (only a `WorldParam` of its own, with enough room) and S58, one fresh start each. S58 changes both the entry and the
alignment; S56 rules the alignment out.

**Other places stay as they are.** This is checked in the files; in the game they weren't compared. The game looks for palettes only in `Pack/EnvPalette.pack`, so the map's copies have to go in there, next to the game's 274 files. `verify` checks that
those are all there and byte for byte the same.

**Not together with another mod that changes `Pack/EnvPalette.pack`,** such as [Dark Deku Tree](../mods/dark-deku-tree/README.md): the pack is one shared file, so only one of the two would count.
Switch the other mod off, or take `[night_light]` out of the map file and build again.

### How it works

1. Only faces next to air are kept. The world's underside counts as closed, and `import` fills hollows that can't be reached from outside.
2. All block pictures go into one 512 x 512 texture, each with a border of its own colours.
3. The faces become one model per chunk. A chunk over the vertex limit is split again.
4. The solid blocks are joined into boxes, on the same collision hosts as `[[box]]`.

**The visible faces aren't joined into larger ones.** A picture inside a shared texture can't repeat. One texture per picture would allow it, but
on the test world (below) that means about 34,000 faces instead of 96,000 at the price of about 490 models instead of 12. Joined faces also meet
halfway along each other's edges, where thin gaps can show. With whole blocks, every corner lies on the same grid.

| Limit | Test world | Where the limit comes from |
|---|---|---|
| Nearby objects | 88 | The list holds 17,550 (read in the code, and the game tests fit). The game's own scenes reach about 4,200 (read from its files) |
| Vertices per model | 52,176 at most | 65,535, because the builder writes 16-bit triangle lists. The game has single meshes with 627,147 |
| Triangles | 191,870 in all | No limit known. One of the game's room models has over 2 million vertices |
| Boxes per host | 950 at most | 1,022 work and 1,031 don't (B28, B29) |
| Hosts and their memory | 16 x 2.1 MB | 16 x 2.1 MB loaded 3 of 3 times (S42). More hosts with a block world aren't tried |
| Textures | 1 set of 3 | Up to 256 pictures. The more there are, the smaller each gets: 48 pixels up to 81 pictures, 32 up to 144, else 16 |
| `LoadRadius` | 500 for models, 200 for hosts | The island's models use 500 and work in the game |
| Corner accuracy | Exact | Half-metre steps are exact up to 1,024 m from a model's middle |

Memory use wasn't measured. The test world is the Minecraft map of tests
S22 to S46, 171 x 70 x 127 blocks: 65,812 visible blocks, which took 65,812 objects before.

## What is checked without the game

`check` (the layout): Link has solid ground and isn't inside a box. It counts the objects near one spot (within 190 m, plus everything else the map places) and
**warns above 12,000 and refuses more than 15,000**. The game keeps 17,550; the difference is room for what it adds itself. 17,003 loaded 3 of 3 times (S40), 21,002 once in 3
(S41), and [why](custom-maps.md#large-maps-the-full-list-of-nearby-objects-stops-them) is known. A block world belongs in [`[blocks]`](#block-worlds). Blocks near one spot also stay
under 6,000 within 80 m, because S30 stopped drawing at about 6,400.
It also looks at boxes that overlap, whether Link can reach the way out, how much of the floor he can walk to,
whether enemies stand on solid ground and whether `enemy_floor` is level ground, on a block world also whether it has room above.
An enemy on an edge or a seam needs ground on every side of the point, at most 1 m down.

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
