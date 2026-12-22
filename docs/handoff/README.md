# Custom maps: where the work stands

Written 22 December 2026, so the map work can go on from any agent. Game version 1.1.1. Check the branches for newer commits
before relying on this page.

## Start here

1. `git fetch origin`. The map work isn't on `main` yet; it is on the branches below.
2. Branch from the one that has what you need. In Orca, "Branch from" in the new worktree window takes a remote branch.
3. Read [map-builder.md](https://github.com/Kabosune/oot-remake-modding/blob/claude/project-thread-ylf9dj/docs/map-builder.md)
   on that branch, and [custom-maps.md](../custom-maps.md) for how scenes work.

| Branch | Pull request | What it has |
|---|---|---|
| `claude/project-thread-b97soi` | [7](https://github.com/Kabosune/oot-remake-modding/pull/7) | The map builder (`tools/kaemap.py`), the arena, enemies |
| `claude/project-thread-ylf9dj` | None yet | Own models, textures and mesh collision, the island. Built on PR 7, without its last two commits (enemies) |
| `claude/project-thread-7q9l62` | [8](https://github.com/Kabosune/oot-remake-modding/pull/8) | Why large maps fail to load, and test S35 |

**Merging:** PR 7 and PR 8 merge cleanly with each other. The island branch conflicts with PR 7 in `tools/kaemap.py` and
`docs/map-builder.md`, because both added settings to the builder. Merge PR 7 first, then merge `main` into the island branch
and keep both sets of settings.

## What is known to work

| Thing | Seen in the game | Not tried yet |
|---|---|---|
| Arena | Loads (also after save reloads), collision, no gaps between blocks, the way out with `"mixed"` lighting | The way out with `"field"` lighting, now the default |
| Enemies in the arena | Nothing | `night_spawns`, `enemy_floor`, `[[enemy]]`. The builds pass `verify` |
| Island | Loads at 60 FPS, Link stands on the mesh collision | Visible models (fixed in b3543b9), textures, slopes, ramp, walls, the way out |
| Large maps | 12,749 blocks loaded 3 of 3 times; 25,471 and 65,858 sometimes fail | The likely cause, and S35, which was never built |
| Own door, minimap, area name | Nothing | All of it: [map-entrances.md](../map-entrances.md) |
| Maps from Blender | Nothing | All of it: [blender-import.md](../blender-import.md), a plan KaboWabo hasn't decided on |

The island test also froze once on a black screen, after a warp to the Market by mistake. The cause isn't known.

## Game tests to run next, in this order

Only one map can be installed at a time: the arena and the island change the same Kokiri Forest door, and each ships its own
size table. Ask KaboWabo before starting the emulator.

An agent on KaboWabo's PC can run these itself, with scripted controller input and screenshots. The how-to is in the local notes,
`project-notes/game-control.md` in the main checkout (see [AGENTS.md](../../AGENTS.md#local-notes)). It needs the screen while it runs.

### 1. The island's models

Build `maps/island.toml` from the island branch (run `python3 maps/island/make.py` first), install it, go in by the Deku Tree door.

- **Pass:** the grass island, path, arch, shrine and crystal are visible.
- Then walk the path, the ramp (x -3.4, z -13 to x -11.6, z -16.4) and into the arch pillar (x -2.3, z -9.5).
- **Still invisible:** test `looks.obj` alone over a box floor.

### 2. Stalchildren in the arena

Build the arena from PR 7 with these two lines added near the top of the map file:

```toml
night_spawns = "stalchild"
enemy_floor = {from = [-12.6, -27.6], to = [12.6, 3.6]}
```

Set the clock to 21:00 with World Tools, go in, and walk around for two minutes.

- **Pass:** Stalchildren rise, chase, fight and go back. Then leave, and reload the save once.
- **Nothing rises:** try a build without `DungeonParam`, then one with placed enemies (`[[enemy]]`: a Wolfos and a Tektite).
- A build without `enemy_floor` shows whether the walking mesh matters.
- If it works, add the two lines to `maps/arena.toml` and update the docs. PR 7 can then merge.

### 3. Large maps: S35

The game's list of nearby objects holds 17,550 and skips the rest without an error. That comes from reading the code; it is
**not confirmed**. S35 is the full map with the blocks' `LoadRadius` lowered to 30 m. Building it needs a romfs folder, the
Minecraft map's `.glb` and the output of `make_looks.py` (see "Building" in the
[test log](../../mods/custom-map-tests/README.md)). From the repo root on PR 8's branch, untested:

```
python -c "import sys; sys.path.insert(0,'mods/custom-map-tests'); import build_tests as b; from pathlib import Path; b.main_looks(b.Game('ROMFS'), Path('OUT'), 'MAP.glb', 'ASSETS', only=['S35'])"
```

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
