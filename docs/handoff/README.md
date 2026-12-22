# Custom maps: where the work stands

Written 22 December 2026, so the map work can go on from any agent. Game version 1.1.1. Check the branches for newer commits
before relying on this page.

## Start here

1. `git fetch origin`. The map work isn't on `main` yet; it is on the branches below.
2. Branch from the one that has what you need. In Orca, "Branch from" in the new worktree window takes a remote branch.
3. Read `docs/map-builder.md` on that branch: [PR 7's](https://github.com/Kabosune/oot-remake-modding/blob/claude/project-thread-b97soi/docs/map-builder.md)
   has the enemy settings, [the island's](https://github.com/Kabosune/oot-remake-modding/blob/claude/project-thread-ylf9dj/docs/map-builder.md)
   has own models. Neither has both until the branches are merged. [custom-maps.md](../custom-maps.md) says how scenes work.

| Branch | Pull request | What it has |
|---|---|---|
| `claude/project-thread-b97soi` | [7](https://github.com/Kabosune/oot-remake-modding/pull/7) | The map builder (`tools/kaemap.py`), the arena, enemies |
| `claude/project-thread-ylf9dj` | None yet | Own models, textures and mesh collision, the island. Built on PR 7, without its last two commits (enemies) |
| `claude/project-thread-7q9l62` | [8](https://github.com/Kabosune/oot-remake-modding/pull/8) | Why large maps fail to load, and test S35 |

**Merging:** PR 7 and PR 8 merge cleanly with each other. The island branch conflicts with PR 7 in `tools/kaemap.py` and
`docs/map-builder.md`, because both added settings to the builder. PR 7 goes in before the island; then merge `main` into the
island branch and keep both sets of settings. Whether PR 7 waits for game test 2 is KaboWabo's choice: enemies are off unless a map
asks for them, and are marked untested. Use a merge commit for PR 7 rather than a squash, since the island branch shares its commits.

**Needs code after that merge:** `check` only accepts enemies that stand on a `[[box]]`, and `enemy_floor` only looks at boxes. Both
would be refused on the island, whose ground is a mesh.

## What is known to work

| Thing | Seen in the game | Not tried yet |
|---|---|---|
| Arena | Loads (also after save reloads), collision, no gaps between blocks, the way out with `"mixed"` lighting | The way out with `"field"` lighting, now the default |
| Enemies in the arena | Nothing | `night_spawns`, `enemy_floor`, `[[enemy]]`. The builds pass `verify` |
| Island | Loads at 60 FPS, Link stands on the mesh collision | Visible models (fixed in b3543b9), textures, slopes, ramp, walls, the way out |
| Large maps | 12,749 blocks loaded 3 of 3 times; 25,471 and 65,858 sometimes fail | The likely cause, and S35, which was never built |
| Own door, minimap, area name | Nothing | All of it: [map-entrances.md](../map-entrances.md) |
| Maps from Blender | Nothing | All of it: [blender-import.md](../blender-import.md), a plan KaboWabo hasn't decided on |

The arena and island results are written up in `docs/map-builder.md` on their branches, not in the test log with S1 to S35. Claude
ran them; KaboWabo hasn't recorded seeing them. The island test also froze once on a black screen, after a warp to the Market by mistake. The cause isn't known.

## Game tests to run next, in this order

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

### 1. The island's models

On the island branch, at b3543b9 or newer:

```
python3 maps/island/make.py
python3 tools/kaemap.py build maps/island.toml --romfs <romfs> --out <dir>
```

Install it and go in by the Deku Tree door.

- **Pass:** the grass island, path, arch, shrine and crystal are visible.
- Then walk the path, and up the ramp (from x -3.4, z -13 to x -11.6, z -16.4).
- Walk into the arch's pillars, at z -9.5: the whole one spans x -1.4 to -0.05, the broken one x 3.2 to 4.55. The path between them is
  centred on x 1.6. Link should stop at both. All positions are map coordinates.
- **Still invisible:** test `looks.obj` alone over a box floor.

### 2. Stalchildren in the arena

Build the arena from PR 7 with these two lines added near the top of the map file:

```toml
night_spawns = "stalchild"
enemy_floor = {from = [-12.6, -27.6], to = [12.6, 3.6]}
```

Set the clock to 21:00 with World Tools, go in, and walk around for two minutes.

- **Pass:** Stalchildren rise, chase, fight and go back. Then leave, and reload the save once.
- **Nothing rises:** try the same build without `DungeonParam` (below), in case being "a dungeon" holds the spawner back (a guess).
  Then try placed enemies: an `[[enemy]]` with `actor = "Enemy_Wolfos"`, `at = [0, 0, -20]`, and one with
  `actor = "Enemy_Tektite_Blue"`, `at = [5, 0, -14]`.
- A build without `enemy_floor` shows whether the walking mesh matters.
- In the same visit, check the way out: `"field"` lighting is the default now, and leaving was only tried with `"mixed"`.
- If it works, add the two lines to `maps/arena.toml` and update the docs.

The builder has no setting for `DungeonParam`. Take the line out of the built mod instead, from the repo root (the file only gets
smaller, so its size table entry still fits):

```python
import sys
sys.path.insert(0, "tools")
import byml
f = "<dir>/KaeGae Map - Arena/romfs/Banc/GameBancParam/KaeGae_Arena.game__banc__GameBancParam.bgyml"
old = open(f, "rb").read()
v = byml.loads(old)
v.pop("DungeonParam")
open(f, "wb").write(byml.dumps(v, version=int.from_bytes(old[2:4], "little")))
```

Run `kaemap.py verify` on the mod afterwards. This is also the fallback for the minimap test in [map-entrances.md](../map-entrances.md#first-test).

### 3. Large maps: S35

The game's list of nearby objects holds 17,550 and skips the rest without an error. That comes from reading the code; it is
**not confirmed**. S35 is the full map with the blocks' `LoadRadius` lowered to 30 m. **It has never been built.** It needs:

- **A full romfs folder.** The file lists in the [test log](../../mods/custom-map-tests/README.md) and at the top of `build_tests.py`
  are too short for S35. It also reads `RSDB/GameBancInfo`, the per-scene tables in `Banc/BancBasedResource` and
  `AoC1/Banc/BancBasedResource`, everything in `Bake/Probe/Scene/InsideTheDekuTree`, and the Deku Tree files in `DEKU_SCENE_FILES`.
- **The Minecraft map as `.glb`:** "High quality minecraft world" by SOLDMARS on Sketchfab (CC-BY-4.0). It isn't in the repo, and has to
  be the same export as before or the block counts won't match. Ask KaboWabo for theirs.
- **The textures from `make_looks.py`,** which needs ARM's `astcenc` and two unpacked stone files; see "Building" in the test log.
- `pip install zstandard trimesh scipy numpy pillow`.
- **On Windows, PR 7's fix to `build_tests.py`.** Without it the light probe files get wrong size table entries. Build from a branch
  that has both PR 7 and PR 8, or build on Linux.

Then, from the repo root (untested):

```
python -c "import sys; sys.path.insert(0,'mods/custom-map-tests'); import build_tests as b; from pathlib import Path; b.main_looks(b.Game('ROMFS'), Path('OUT'), 'MAP.glb', 'ASSETS', only=['S35'])"
```

For S33 as well, use `only=['S33', 'S35']`.

Go in 8 times in one session, loading the save from before the door each time. If possible, run S33 the same way to compare.

- **8 of 8 load, and S33 still fails:** strong support for the full list. The limit is then objects near Link, not in total.
- **Any black screen without control:** the list isn't the whole cause. Wait 60 seconds. If Link lands late, loading time is
  the suspect; if he never lands, memory is.
- Until this is settled, leave `MAX_BLOCKS` in `tools/kaemap.py` at 12000.

## After that

1. The minimap, then a borrowed Lost Woods door: [map-entrances.md](../map-entrances.md#recommended-order).
2. The Blender importer, once the island's models are visible and KaboWabo has chosen that route.

## Background

- [custom-models.md](../custom-models.md): the collision and model file research behind `tools/phsh.py` and `tools/kaemesh.py`.
- [custom-maps.md](../custom-maps.md) says no public `.bphsh` writer was found. That was true on 12 November; `tools/phsh.py`
  on the island branch now writes them.
