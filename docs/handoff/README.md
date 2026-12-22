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
| Enemies | A placed Wolfos fights and can be beaten, in the arena and on the island. Stalchildren rise in the arena on a soil floor, fight, can be beaten and dig in after morning | Other enemies |
| Island | Loads, models and textures visible, Link stands on the mesh collision, walks up the ramp, stops at both arch pillars, boulder, tree and shrine are solid, the way out and going in again work. Falling off costs a heart and leads back to the entrance. Under its new scene name (`Zz_KaeGae_Island`): arriving, models, the path, one pillar, the ramp, the way out and a second entry, at about 60 FPS | Sound, saving there, Longshot, 1.0.0, a real Switch 2, slopes steeper than the ramp (about 28°), whether enemies stop at the borders of `enemy_floor` |
| Large maps | 12,749 blocks loaded 3 of 3 times. 25,471 and 65,858 don't load reliably: **not supported**, cause open. A bigger `LoadRadius` for the hosts (S36) failed 6 of 6 | S35, never built |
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
- **S36: failed 6 of 6.** [Details](../custom-maps.md#large-maps-dont-load-reliably-the-cause-is-open).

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

### Open: large maps

They don't load, and the cause isn't known. The full list of nearby objects (17,550) likely explains the missing floor, but with the floor back (S36) the
arrival still never finishes. What is seen, likely and unknown: [custom-maps.md](../custom-maps.md#large-maps-dont-load-reliably-the-cause-is-open). Leave
`MAX_BLOCKS` in `tools/kaemap.py` at 12000.

**S35** was never built. It lowers the blocks' `LoadRadius` to 30 m, which changes both the nearby count and the
order, so a pass wouldn't say which mattered. If it's still wanted, it needs:

- **A full romfs folder.** The file lists in the [test log](../../mods/custom-map-tests/README.md) and at the top of `build_tests.py`
  are too short for S35. It also reads `RSDB/GameBancInfo`, the per-scene tables in `Banc/BancBasedResource` and
  `AoC1/Banc/BancBasedResource`, everything in `Bake/Probe/Scene/InsideTheDekuTree`, and the Deku Tree files in `DEKU_SCENE_FILES`.
- **The Minecraft map as `.glb`:** "High quality minecraft world" by SOLDMARS on Sketchfab (CC-BY-4.0). It isn't in the repo, and has to
  be the same export as before or the block counts won't match. Ask KaboWabo for theirs.
- **The textures from `make_looks.py`,** which needs ARM's `astcenc` and two unpacked stone files; see "Building" in the test log.
- `pip install zstandard trimesh scipy numpy pillow`.

Then, from the repo root (untested):

```
python -c "import sys; sys.path.insert(0,'mods/custom-map-tests'); import build_tests as b; from pathlib import Path; b.main_looks(b.Game('ROMFS'), Path('OUT'), 'MAP.glb', 'ASSETS', only=['S35'])"
```

For S33 as well, use `only=['S33', 'S35']`.

Go in 8 times in one session, loading the save from before the door each time.

## After that

1. The minimap, then a borrowed Lost Woods door: [map-entrances.md](../map-entrances.md#recommended-order).
2. The Blender importer, if KaboWabo chooses that route. The island's models are visible now, which it was waiting for.

## Background

- [custom-models.md](../custom-models.md): the collision and model file research behind `tools/phsh.py` and `tools/kaemesh.py`.
- `tools/phsh.py` reads and writes `.bphsh` collision files.
