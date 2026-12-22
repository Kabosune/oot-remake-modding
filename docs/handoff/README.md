# Custom maps: where the work stands

Written 22 December 2026 (UTC), so the map work can go on from any agent. Updated the same day with the game tests of 21 December, PC
time. Game version 1.1.1. Check the branches for newer commits before relying on this page.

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
| `claude/project-thread-7q9l62` | [8](https://github.com/Kabosune/oot-remake-modding/pull/8) | The likely reason large maps fail to load, and tests S35 and S36 |

**Merging:** PR 7 and PR 8 merge cleanly with each other. The island branch conflicts with PR 7 in `tools/kaemap.py` and
`docs/map-builder.md`, because both added settings to the builder. PR 7 goes in before the island; then merge `main` into the
island branch and keep both sets of settings. Whether PR 7 waits for the Stalchild test (test 1 below) is KaboWabo's choice: enemies are off unless a map
asks for them, and are marked untested. Use a merge commit for PR 7 rather than a squash, since the island branch shares its commits.

**Needs code after that merge:** `check` only accepts enemies that stand on a `[[box]]`, and `enemy_floor` only looks at boxes. Both
would be refused on the island, whose ground is a mesh.

## What is known to work

| Thing | Seen in the game | Not tried yet |
|---|---|---|
| Arena | Loads (also after save reloads), collision, no gaps between blocks, the way out with `"mixed"` and with `"field"` lighting | |
| Enemies in the arena | A placed Wolfos (`[[enemy]]`, with `enemy_floor`) moves, fights and can be beaten | Stalchildren: none came in three `night_spawns` builds, see test 1 below |
| Island | Loads, models and textures visible, Link stands on the mesh collision, walks up the ramp, stops at both arch pillars, the way out works | Slopes steeper than the ramp (about 28°) |
| Large maps | 12,749 blocks loaded 3 of 3 times; 25,471 and 65,858 sometimes fail | The likely cause. S36 is being built; S35 was never built. Neither has been run |
| Own door, minimap, area name | Nothing | All of it: [map-entrances.md](../map-entrances.md) |
| Maps from Blender | Nothing | All of it: [blender-import.md](../blender-import.md), a plan KaboWabo hasn't decided on |

The first arena and island results are written up in `docs/map-builder.md` on their branches, not in the test log with S1 to S35. The
latest ones (island models, enemies, the way out with `"field"`) are only here so far. Claude
ran them; KaboWabo hasn't recorded seeing them. The island test also froze once on a black screen, after a warp to the Market by mistake. The cause isn't known.

**Open question:** Kokiri Forest ran slower after leaving the island on 21 December (37 to 38 FPS in the screenshots). The cause is unknown. It
was also slow just after leaving the arena that day (24 FPS, then about 40), so it may not be the island. Nobody has compared it with the
same spot without a map mod.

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

### Done on 21 December: the island

**Passed:** the models are visible, the ramp and the arch's pillars are solid, and the way out works. The build was the island branch's with
the b3543b9 fix. To build it again:

```
python3 maps/island/make.py
python3 tools/kaemap.py build maps/island.toml --romfs <romfs> --out <dir>
```

### 1. Stalchildren in the arena, on a soil floor

**So far:** three night builds of the arena showed no Stalchildren: with the flat walking mesh, with the Deku Tree's own mesh, and without
`DungeonParam`. A Wolfos placed by hand worked. All three had these lines in the map file, or the first one only:

```toml
night_spawns = "stalchild"
enemy_floor = {from = [-12.6, -27.6], to = [12.6, 3.6]}
```

**Likely reason: the floor counts as wood.** Offsets are in the 1.1.1 `main`.

- **Confirmed in the code:** before a Stalchild rises, the game looks straight down at the chosen spot and reads the floor's material. It drops
  the spot if that is 7 (Stone) or 14 (Wood) (`0x120521c` to `0x120522c`).
- **Confirmed in the built files:** all of the arena's collision boxes are `Material_Wood_Thick`, the builder's default,
  whatever the blocks look like. An enemy placed by hand doesn't go through this check.
- **Likely, not proven:** that this is the only thing in the way. For the build with the Deku Tree's mesh, the mesh is likely a second reason.

**The next build has a soil floor.** It is being prepared and **has not been run**. It is the first night build with one change: `Material_Soil`
for all collision boxes.

1. Control first, no map needed: the real Hyrule Field as child Link, clock at 21:00, walk on grass for a minute. If no Stalchildren rise there,
   stop: the setup is at fault, not the map.
2. The soil build: set 21:00 with World Tools, go in, walk around the open middle for 90 seconds, then stand still for 60. Stay off the
   stage and the stairs.

- **Pass:** Stalchildren rise about 6 m ahead of Link, up to 3 at once. Then make soil or grass the builder's choice for night maps.
- **They rise but stand still or get stuck:** the floor is solved; look at the walking mesh next.
- **Nothing rises:** run it once more. Then try the same build with one Stalchild placed by hand (an `[[enemy]]` with
  `actor = "Enemy_Stalchild"`, `at = [0, 0, -20]`), to see whether the enemy itself works in this scene.
- **Black screen without control, or Link falls through:** the material change broke the collision. Change only the floor box.
- Once one escapes, new ones may stop coming: the spawner keeps 80 m from the last spot, and the arena is only about 32 by 40 m.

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

Run `kaemap.py verify` on the mod afterwards. Leaving the line out didn't bring Stalchildren, but it is also the
fallback for the minimap test in [map-entrances.md](../map-entrances.md#first-test).

### 2. Large maps: S36

The game's list of nearby objects holds 17,550 and skips the rest without an error. That is confirmed in the code. That it is what stops
large maps from loading is **likely, not proven**. What is confirmed, likely and unknown is in `docs/custom-maps.md` on
[PR 8's branch](https://github.com/Kabosune/oot-remake-modding/blob/claude/project-thread-7q9l62/docs/custom-maps.md).

**S36** is S34 with only the 14 collision hosts' `LoadRadius` raised from 200 to 400 m, so they get their places on the list before the
blocks. It can be made from a built S34 without the files S35 needs. **It is being built and has not been run.**

In one session, load S34 until it fails once (up to 6 times), then S36 6 times, loading the save from before the door each time.

- **6 of 6 load, and S34 failed:** strong support for the full list, and S36's change is the fix.
- **Any black screen without control:** the list isn't the whole cause. Wait 60 seconds. If Link lands late, loading time is
  the suspect; if he never lands, memory or something else is.
- **S34 never fails:** no answer. Repeat before concluding anything.
- Until this is settled, leave `MAX_BLOCKS` in `tools/kaemap.py` at 12000.

**S35 is the weaker test** and was never built. It lowers the blocks' `LoadRadius` to 30 m, which changes both the nearby count and the
order, so a pass wouldn't say which mattered. If it's still wanted, it needs:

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

Go in 8 times in one session, loading the save from before the door each time.

## After that

1. The minimap, then a borrowed Lost Woods door: [map-entrances.md](../map-entrances.md#recommended-order).
2. The Blender importer, if KaboWabo chooses that route. The island's models are visible now, which it was waiting for.

## Background

- [custom-models.md](../custom-models.md): the collision and model file research behind `tools/phsh.py` and `tools/kaemesh.py`.
- `tools/phsh.py` on the island branch reads and writes `.bphsh` collision files.
