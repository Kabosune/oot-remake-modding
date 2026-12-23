# Custom maps: where the work stands

Written 22 December 2026 (UTC), so the map work can go on from any agent. Updated with the game tests of 21 and 22 December, PC
time. Game version 1.1.1. Check the branches for newer commits before relying on this page.

## Start here

1. `git fetch origin` and start from `main`: it has the map builder, the arena and enemies.
2. `main` also has the island: own models, textures and mesh collision ([PR 13](https://github.com/Kabosune/oot-remake-modding/pull/13), merged).
3. Read [map-builder.md](../map-builder.md). [custom-maps.md](../custom-maps.md) says how scenes work.

## What is known to work

| Thing | Seen in the game | Not tried yet |
|---|---|---|
| Arena | Loads (also after save reloads), collision, no gaps between blocks, the way out with `"mixed"` and with `"field"` lighting, saves made with and without the map | Longshot, 1.0.0, a real Switch 2 |
| Enemies | A placed Wolfos fights and can be beaten, in the arena, on the island and on the large block map. Stalchildren rise in the arena and on the block map on soil, fight, can be beaten and are gone after morning | Other enemies, more than two Stalchildren at once on the block map, sound |
| Island | Loads, models and textures visible, Link stands on the mesh collision, walks up the ramp, stops at both arch pillars, boulder, tree and shrine are solid, the way out and going in again work. Falling off costs a heart and leads back to the entrance. Under its new scene name (`Zz_KaeGae_Island`): arriving, models, the path, one pillar, the ramp, the way out and a second entry, at about 60 FPS | Sound, saving there, Longshot, 1.0.0, a real Switch 2, slopes steeper than the ramp (about 28°), whether enemies stop at the borders of `enemy_floor` |
| Large maps | As merged models (`[blocks]`): 65,812 blocks in 12 models load with the whole map, collision and the way out work, 60 FPS (S42, 3 of 3 loads). With the light and sharpness that are now the defaults (S46, one load and a second entry): right colours by day, crisp blocks, rain fine. Dusk and night are close to black in the shade, and readable with `[night_light]` (S58, and S61 in 3 of 3 loads). As single blocks: up to 17,003 objects load, more don't reliably | Frame rate with several enemies on a cool PC, sound, snow and thunder, long walks far from the start, more than one fresh load of S46, Longshot, 1.0.0, a real Switch 2 |
| Own door, minimap, area name | Nothing | All of it: [map-entrances.md](../map-entrances.md) |
| Maps from Blender | Nothing | All of it: [blender-import.md](../blender-import.md), a plan KaboWabo hasn't decided on |

The arena's and the island's results are in [map-builder.md](../map-builder.md), the large maps' in the [test log](../../mods/custom-map-tests/README.md). Claude
ran the tests of 21 and 22 December; KaboWabo hasn't recorded seeing them. The island test also froze once on a black screen, after a warp to the Market
by mistake. The cause isn't known.

**Kokiri Forest's frame rate:** it runs slowly after leaving a map, but it also dropped to 37 to 42 FPS with no map installed, while the graphics card was
hot. So the maps are most likely not the reason; a few FPS can't be ruled out.

## Game tests

Only one map can be installed at a time: the arena and the island change the same Kokiri Forest door, and each ships its own
size table. Ask KaboWabo before starting the emulator.

An agent can run these itself, with scripted controller input and screenshots: see [game-control.md](game-control.md). On KaboWabo's
PC the scripts already exist; the exact steps are in the local notes ([AGENTS.md](../../AGENTS.md#local-notes)).

**To build a map** you need Python 3.11 or newer, `pip install zstandard numpy pillow astc-encoder-py`, and the romfs folder extracted
from your own 1.1.1 dump:

```
python3 tools/kaemap.py check maps/<map>.toml
python3 tools/kaemap.py build maps/<map>.toml --romfs <romfs> --out <dir>
```

`build` also runs `verify` and leaves `<dir>/KaeGae Map - <name>`. Copy that folder into the emulator's `load/0400486024DEC000/` and
switch it on in the game's Add-Ons. Keep `<dir>` outside the repo: built maps contain game data.

### Building the island

The build with the scene name `Zz_KaeGae_Island` passed on 22 December. To make it:

```
python3 maps/island/make.py
python3 tools/kaemap.py build maps/island.toml --romfs <romfs> --out <dir>
```

- **A good load:** Link arrives with HUD and control, the models are there, he can walk up the ramp, and the way out leads to Kokiri Forest.
- **The normal Deku Tree appears:** the mod is switched off. **Black screen without control:** something is wrong with the build or the setup: this map worked.

### Done on 21 and 22 December: the island, Stalchildren, scene names, S36

- **The island: passed,** under both scene names. The Wolfos, the boulder, the tree, the shrine and the island's edge were only tested under the old
  one, `KaeGae_Island`. [Results](../map-builder.md#your-own-models).
- **Stalchildren on a soil floor (N5): passed.** Maps with `night_spawns` now get soil by default. That the wooden floor was the reason is well supported, not
  proven: N1 and N5 weren't compared on the same day. [Details](../map-builder.md#why-the-floor-is-soil-for-stalchildren).
- **Scene names: no save problem on Fritchii** with `KaeGae_Arena` or `Zz_KaeGae_Arena`. New maps use `Zz_` as a precaution, because ocarina-forge reports
  corrupted-looking saves on Longshot. [Details](../map-builder.md#scene-names).
- **S36: failed 6 of 6.** The exit door was missing; S39 loads with it. [Details](../custom-maps.md#large-maps-the-full-list-of-nearby-objects-stops-them).

### The minimap test's fallback

The builder has no setting for `DungeonParam`. Take the line out of the built mod instead, from the repo root (the file only gets
smaller, so its size table entry still fits):

```python
import sys
sys.path.insert(0, "tools")
import byml
f = "<dir>/KaeGae Map - Arena/romfs/Banc/GameBancParam/Zz_KaeGae_Arena.game__banc__GameBancParam.bgyml"
old = open(f, "rb").read()
v = byml.loads(old)
v.pop("DungeonParam")
open(f, "wb").write(byml.dumps(v, version=int.from_bytes(old[2:4], "little")))
```

Run `kaemap.py verify` on the mod afterwards. This is the fallback for the minimap test in [map-entrances.md](../map-entrances.md#first-test).

### Large maps: they work

The cause of the failed loads is known: [the full list of nearby objects](../custom-maps.md#large-maps-the-full-list-of-nearby-objects-stops-them). Large block worlds go through
[`[blocks]`](../map-builder.md#block-worlds), and `check` refuses maps that would fill the list.

The midday glare of S42 is gone in S46, whose settings are the defaults for `[blocks]` now: [what was seen](../map-builder.md#the-light). Dusk and night were
too dark in the shade. `[night_light]` in the map file makes them lighter, and new block worlds get it: [Dark nights](../map-builder.md#dark-nights).
**Its first builds, S50 and S52, didn't load** (0 of 3). The likely cause is found and fixed: S58 loads (1 of 1), noon is the same
as in S46, and dusk and night are readable. In both builds the shade is still close to black from about 16:40 to 17:15; the light now starts at 16:00 for that, and S61 shows it works.

Enemies on a flat spot of the same world **work** (S47, S48): [how, and what was seen](../map-builder.md#enemies-on-a-block-world). S61 is S48 with the
night light from 16:00, and **works**: 3 of 3 fresh starts, enemies by day and night, noon as in S46. [Results, frame rates and what isn't checked](../map-builder.md#dark-nights).

**Weak points:** the shade is still dim from about 4:00 to 5:30, and at the east end of the enemies' spot at night. The frame rates (45 to 61) were read on a hot graphics card that was slowing itself down.

**Enemies on slopes work** (H1, H3, H5, H6): a Wolfos goes up and down a 1 m step on joined faces, by a visible ramp or by an invisible one that only enemies touch, at 26.6 and at 45 degrees.
Link doesn't feel the invisible one. [Results](../map-builder.md#enemies-on-slopes). **Next:** such ramps over the 1 m steps of a block world. Several steps in a row, corners, narrow ramps and other
enemies haven't been tried.

### Unfinished: enemies on block hills (branch `Kabosune/feat-block-hills`, 22 December 2026)

Nothing of this has been in the game. `[enemy_hills]` in a map file (empty for the whole map, or `from = [x, z]`, `to = [x, z]`) lets enemies walk on the ground of boxes and blocks and over 1 m steps.

- `tools/navfile.py` writes walking meshes of any size. From their own numbers and two small template files it rebuilds 77 of the game's 77 single-scene meshes byte for byte. **How the game counts the cost of
  a route link isn't known;** ours is the distance. That is a guess.
- `tools/blockwalk.py` finds the ground, at least two blocks wide because the Wolfos's body has a radius of 1 m, and makes the faces and the ramps only enemies touch.
- `maps/hills/make.py` makes the maps K1 (H6 with a mesh from the new writer, 36 faces, 3 route groups) and K2 (a block hill with corners, a path two blocks wide and one that is narrower).

| Build | Faces | Mesh | Ramp bodies | Ground wide enough | Largest joined piece |
|---|---|---|---|---|---|
| K1 | 36 | 11 KB | 1 | | |
| K2 | 70 | 20 KB | 1 | 986 of 1,176 m2 | 986 m2 |
| K3: S61 with `from = [-46, -10]`, `to = [-2, 30]` | 760 | 157 KB | 1 | 1,641 of 2,032 m2 | 1,256 m2 (62 %), the Wolfos's |
| K4: S61, whole map | 11,808 | 2.4 MB | 8 | 21,964 of 27,170 m2 | 12,956 m2 (48 %). The Wolfos's has 2,927 m2 (11 %) |

All four built once and pass `verify`. A separate read-back of the finished files found the mesh at the height of the block or ramp under it at every point tried. **Open:**

1. The read-back found walls closer than 0.4 m to the mesh at 1 of 2,280 points in K3 and 37 of 35,424 in K4. Find out why.
2. Tests for `navfile.py`, `blockwalk.py` and `[enemy_hills]` on small made-up maps; `docs/map-builder.md`.
3. Stalchildren: whether the spawner's ray hits a body that only touches enemies wasn't found in the code. If it doesn't, one could rise under a ramp. With `night_spawns` the ramps count as soil, in case it does.
4. K4's memory: 24 collision hosts, where 16 have been tried, and a mesh six times the Deku Tree's. Whether that is safe isn't known.
5. Build the four again, then the run plan for the tester. Order: K1, K2, K3, K4.

The test world is "High quality minecraft world" by SOLDMARS on Sketchfab (CC-BY-4.0). It isn't in the repo; ask KaboWabo for theirs.

## After that

1. The minimap, then a borrowed Lost Woods door: [map-entrances.md](../map-entrances.md#recommended-order).
2. The Blender importer, if KaboWabo chooses that route. The island's models are visible now, which it was waiting for.

## Background

- [custom-models.md](../custom-models.md): the collision and model file research behind `tools/phsh.py` and `tools/kaemesh.py`.
- `tools/phsh.py` reads and writes `.bphsh` collision files.
