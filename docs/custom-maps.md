# Custom maps: what a scene is made of

Research for custom maps (for example: go into the Deku Tree, arrive in a map of your own). Checked on 1.1.1
(12 November 2026) from a dump, using Inside the Deku Tree as the example. Names, sizes and versions only;
no game files are in the repo. See also [warps.md](warps.md) (scene changes, spawn points) and
[engine.md](engine.md#maps-are-bancs).

## One scene, many files

Inside the Deku Tree, by romfs folder:

| What | Where | Notes |
|---|---|---|
| Scene settings | `Banc/GameBancParam/InsideTheDekuTree.game__banc__GameBancParam.bgyml` | `Banc.Main`, `DungeonParam`, `FoliageScene`, `HeightMapParam` (bounding box, layers), bake switches, `OptimizeChangeBancUnits` (neighbour scenes to preload) |
| Placement | `Banc/InsideTheDekuTree/InsideTheDekuTree_Static.bcett.byml.zs` (475 actors), `..._Dynamic...` (1,615) | Static: areas, anchors, doors, enemies, items, the 5 terrain chunks. Dynamic: the level geometry pieces (`Land_*`) |
| Spawn points | `AoC1/Banc/BancBasedResource/StartPos.byml.zs` and `StartPos` actors in the placement | see [warps.md](warps.md) |
| Terrain chunks | actors `InsideTheDekuTree_01` ... `_05` (`Pack/Actor/`, parent `TerrainSceneManual`) | each carries a `.tscb`, collision as a `TeraMesh` (`Work/Phive/Shape/TeraMesh/InsideTheDekuTree_01/X0_Z0.tmb`, 125 x 125 m) |
| Terrain data | `TerrainArc/InsideTheDekuTree_01` ... `_05`, `_B01` (741 files) | mostly baked AO / GI per mesh (`.extm`, with `child`, `reverse`, `dream` variants); `_B01` has `.hght` / `.mate` height and material maps |
| Geometry pieces | `Pack/Actor/Land_*.pack.zs` + `Model/<Project>.<Name>.bfres.zs` + `Tex/*.bntx.zs` | e.g. `Land_Deku_TreeRoot_B_01`: `ModelInfo` (`ModelProjectName` `Land_Deku_Room_A`, `FmdbName`), `PhysicsRef` → `ControllerSetParam` (parent `Ptm_DgnObjStatic_01`) → `ShapeParam` → `PhshMesh` |
| Pre-built static collision | `Phive/StaticCompoundBody/InsideTheDekuTree/InsideTheDekuTree.Nin_Ounce_NVN2.bphsc.zs` (2.6 MB; 1,772 `.bphsc` in the game) | the scene's static pieces baked into one compound, as in TotK. A placement with `Bakeable` and no entry in it got no collision (test B, 12 Nov) |
| Collision | `Phive/Shape/Dcc/<Name>__Physical.Nin_Ounce_NVN2.bphsh.zs` (also `__Airwall`, `__StairSlope`, `__StairStep`) | Havok tagfile with an `hknpMeshShape` |
| Navmesh | `Phive/NavMesh/InsideTheDekuTree.Nin_Ounce_NVN2.bphnm.zs` | for enemies / NPCs |
| Lighting | `Bake/Light/InsideTheDekuTree.bklight.zs`, `Bake/Probe/Scene/InsideTheDekuTree/*.bkprb.zs` | baked light and probes |
| Other | `PreComputedCulling/InsideTheDekuTree/Boxes.bbox.zs`, `Foliage/Placement/Scene/InsideTheDekuTree/*`, `Game/AdjacentRoomsInfo`, `Game/VolumeStatsAABB`, `Game/BakeSceneLayerConfig`, `Scene/Component/DungeonParam`, `WorldMgr/WorldParam`, `System/GameGraphics/VolumeFogAreaParam/*`, `UI/CustomTex/Map/Dungeon/*` (pause-menu map) | |

The most used geometry pieces in the Dynamic file: `Land_Deku_CaveProp_B_09` (169), `Land_Deku_Ground_A_02` (134),
`Land_Deku_Ground_A_03` (74). Placement spans x -83 to 45, y 47 to 140, z -20 to 91 (metres).

## Format versions

| Format | Version seen | Tooling |
|---|---|---|
| `.bfres` | `FRES`, version bytes `00 04 0a 00` (10.4); textures not embedded, material names point at `Tex/*_Alb`, `_Nrm`, `_Rgh` | Switch-Toolbox opens them ([romfs.md](romfs.md)); writing this version for this game not tried |
| `.bntx` | version `01 01 04 00`, platform tag `Ounc` (not `NX  `) | [`tools/bntx.py`](../tools/bntx.py) reads them (info, mip 0 as a PNG): block-linear like the Switch 1 but with a different order inside each GOB (17 Nov); a writer not tried |
| `.bphsh` | `Phive` header, Havok `SDKV20250200` (2025.2) tagfile, `hknpMeshShape` | [`tools/phsh.py`](../tools/phsh.py) reads and writes them, and Link stands on a mesh it made. [PhiveSharp](https://github.com/BladesawStudios/PhiveSharp) (AGPL-3.0) reads and rewrites Tears of the Kingdom's; not tried on this game's. The [zeldamods wiki page](https://epd.zeldamods.org/wiki/Bphsh) covers Havok 2023.2 |
| `.bphnm` | `Phive` header | not looked at |
| `.tscb` | `TSCB` version `0d 01` | TotK-like |

## Ways in, easiest first (proposed)

1. **Send a door somewhere else.** Change `NextBancParamName*` / `NextStartPosName` on the
   `FieldAndDungeonEntranceEventRequestActor` in `KokiriForest_Child_Static`, or hook the scene change in Core.
   [`tools/byml.py`](../tools/byml.py) rewrites whole BYML files (strings, added or removed actors), keeping each
   value's type; it reads and rewrites every placement file tried with the same values.
2. **Your own layout from the game's pieces.** Rewrite a scene's placement: remove, move and add `Land_*` actors.
   No new formats.
3. **Collision without Havok.** A `Phive/ShapeParam/*.bgyml` can describe its shape as primitives instead of a Havok
   mesh: `Box` (`HalfExtents`, `OffsetTranslation`, `Center`, `MaterialPresets`) and `Polytope` (convex shapes) were
   seen (`FldObj_AirWall_Common_Cube`, `Obj_TBox_A_02`). So a block map's collision can be a list of boxes in one
   actor's ShapeParam, with no `.bphsh` at all. Round-1 tests: [mods/custom-map-tests](../mods/custom-map-tests/README.md)
   put 10, 1,425 and 9,375 boxes into `Land_Deku_TreeRoot_B_01` (layer `GroundHighRes` from its parent
   `Ptm_DgnObjStatic_01` in `Pack/ResidentCommon.pack.zs`, material preset `Material_Wood`). Untested in game yet.
4. **Your own model.** A new `Land_*`-style actor: pack + `.bfres` + `.bntx` + `.bphsh`. Needs writers for the
   three formats above; the plan would be to start from an existing piece as a template.

Unknown: which of the bake, culling, navmesh and foliage files a scene can do without.

### Collision: what the round-1 tests showed (12 Nov 2026)

- A newly placed **static** actor (no `MotionType`: tree root, air-wall cube) gets **no collision**, with or without
  `Bakeable`, with `PreActorSetting` `Anchor`, or with a Kinematic body on that actor type. Static collision most likely
  comes only from the scene's pre-built `StaticCompoundBody`. Re-checked with an unmissable 4 x 4 m air-wall platform
  marked by a chest (test B10): no collision.
- A newly placed chest (an actor that builds its bodies at load time) works normally.
- `MotionType` values are murmur3 hashes: `Static` 3498399415, `Dynamic` 3672686866, `Kinematic` 4269567940.
- In a ShapeParam of such an actor, boxes can be **resized** and parts **swapped** (polytope → box) and work in game;
  **adding** parts crashed in main's BYML object reader (`0x612760`), even with a bigger entry for the pack and a bigger
  `InstanceHeapSize`. Details: [mods/custom-map-tests](../mods/custom-map-tests/README.md).
- **At most about 1,024 parts per shape (B27–B29, 12 Nov):** 1,022 work, 1,031 don't: the actor isn't created at
  all (no crash, nothing in the log). Not the reach (B26: 1,425 tiles in 3 x 3 m) and not the actor heap (B25).
  A map's collision gets split into shapes of up to ~1,000 boxes.
- **Several hosts work together (B30–B32, 12 Nov):** the 48 x 48 Minecraft cut split into 729 + 699 boxes, one half
  on the closed body of `Obj_TBox_A_02`, the other on `Obj_TBox_A_01`'s (a second chest type, since chests of one type
  share a pack): both solid, normal load time. Each half alone also works (B31), so the cut's reach (48 x 48 m, 6 m up
  to 43 m down) was never the problem.
- **One chest, one map shape (B33, B34):** a new fifth body on the chest isn't added to the world, not even with a unit
  in the chest's controller: the chest adds only the bodies its code knows by name.
- **A host with no behaviour (B35–B38, 12 Nov): `Obj_Flag_A_01`**, a plain `GameActor` (`ActorLogicSimpleActor`, no AI,
  PreActorSetting `ActorOnly`) with one Kinematic body its controller adds to the world. It carries map boxes 15+ m away
  (B35); copies under **new actor names** work (B36: own pack, ActorParam, PhysicsParam, ControllerSetParam and shape,
  new rows in RSDB `ActorInfo` and `GameActorInfo`, which are sorted by `__RowId`, new size table entries). **The whole
  Minecraft map (9,397 boxes) on 14 such hosts works, performance fine (B38).** The flag's `CalcRadius` is 100 m; in B38
  all hosts stood at the entrance, with the map reaching ~120 m away.
- **Seeing it without new formats (B39):** the game's 1 m stone block `Land_SacredForest_Prop_A_06` placed once per
  collision box, scaled to it (uneven `Scale` in the placement, Dynamic file, `Bakeable`), shows the map's shape where the
  collision is; performance fine with 217 blocks. Textures are the block's own, stretched.
- **The closed chest's body works as a host (B22, 12 Nov):** `CloseBody` is a **Static** body the chest builds at
  load (shape `Body_Close` = `Obj_TBox_A_02__Tgt`). Given its own shape file (B19's setup: a new ShapeParam, the
  ControllerSetParam pointing at it, a new size table entry), boxes 15 m from the chest are solid. The open chest's
  body can carry 245 parts close by (B20), but a shape reaching 6+ m away makes the chest lose its Open prompt
  (B12–B17, B21): a chest-only problem.
- **Why adding parts crashed (found 12 Nov, confirmed by test B11):** there is no fixed part count. Every file inside a
  pack has **its own** size table entry, and for a `.bgyml` that entry is the memory for the file *and* the object the
  game reads out of it. B5 / B7 / B8 raised the pack's entry, never the ShapeParam's. See the next section.

### Size table entries of ShapeParams

The entry of every ShapeParam that has only primitives (2,478 files in 1.1.1) follows this, with a mean error of
9 bytes (max 183):

    entry ≈ 5,862 + file size + 176 per Box + 336 per Polytope + 173 per Capsule + 166 per Sphere
            + 173 per Cylinder + 12 per Polytope vertex + 8 per MaterialPresets name

(It predicts the chest's `Obj_TBox_A_02__Body_0` as 10,838; the table has 10,824.) What the tests needed by it:

| Test | Chest shape | Needs | Table gave | Result |
|---|---|---|---|---|
| B5, B7, B8 | 3 boxes + 4 polytopes | ~11,458 | 10,824 | crash |
| B9 | 3 boxes + 2 polytopes | ~9,534 | 10,824 | works |
| B11 | 3 boxes + 4 polytopes | ~11,458 | 15,560 (raised) | works |

So a shape can have any number of parts as long as its entry is raised. `build_tests.py`'s `shape_entry()` computes
it. Biggest entries in the game: `Obj_ForestTemple_FallingCeiling_A_01__Physical` 167,184 (236 polytopes). Rough
need for the Minecraft test map: about 400 KB (1,425 boxes), 2.6 MB (9,375). Whether the game's heaps take a shape
that big, and how much the built Havok shape needs from the actor's `InstanceHeapSize`, is still to test (B12: 400).

The size table in `main` (1.1.1, offsets in `main`; the repo's `0x80…` style adds `0x80000000`):

| Where | What |
|---|---|
| `0x31f5bf0` | resource system setup: the table's path `System/Resource/ResourceSizeTable.%s.%s.Nin_Ounce_NVN2.rsizetable` |
| `0x36c3b90` | reads a table: checks `RESTBL`, stores hashed entries (count `+0x8`, pointer `+0x10`) and named ones (`+0x18`, `+0x20`, 0xA4 bytes each: 160-byte name, size at `+0xA0`) |
| `0x36c3d30` | lookup (leaf, no prologue): `x0` table, `x1` → path string; CRC32 of the path, binary search in the hashed entries, then the named ones. Returns the size, or 0 |
| `0x196340` | the resource manager's size for a file: builds the path, then calls the lookup on each loaded table (list at `+0x760`, lock at `+0x730`) until one answers. Its only direct call of `0x36c3d30` is at `0x1964e0`; `w0` = size right after it (`0x1964e4`), the path's text at `[x29 + 0x18]` |

## Clearing a scene for a custom map (tests C, B40–B59, 13 Nov 2026)

Inside the Deku Tree turned into a blank slate for the Minecraft test map, one change per test (setups and results
in [mods/custom-map-tests](../mods/custom-map-tests/README.md)). Every step is a data file; no code (Core) needed.

| What | Where | Change | What it removed |
|---|---|---|---|
| Placed actors | `Banc/<scene>/<scene>_Static` / `_Dynamic` | Keep only the `StartPos` actors, clear `AiGroups`, `FarDeleteGroups`, `SimultaneousGroups`, `PlgGdTable`, `PhiveHeader.PlacementGroups` (test C) | The level's look, enemies, doors, room areas. Also its exit: leaving needs a save reload |
| Static collision | `Phive/StaticCompoundBody/<scene>/<scene>.Nin_Ounce_NVN2.bphsc.zs` | Replace with the game's empty compound, e.g. `DreamWorld/MorphaStage_X0_Z0`'s (B46; 16 such files, byte-identical unpacked, 53,264 bytes, every body section empty) | Walls, floors, climbable vines (static collision lives here, not in the placement) |
| Foliage | `GameBancParam` `FoliageScene`; `Foliage/Placement/Scene/<scene>/<scene>.LowTree.flnt.zs`, `.Ornament.flnt.zs` | Remove the `FoliageScene` line (B48; 34 of 80 scenes have none); replace `LowTree` and `Ornament` with a near-empty placement, e.g. `LostWood/LostWood_Child.LostWood_Child.Undergrowth8`'s (B54, B57; 56 bytes unpacked; the format number, 2 or 4, doesn't matter) | Moss, stones, grass, undergrowth (`FoliageScene`); climbable-vine leaves (`Ornament`); ferns (`LowTree`) |
| Height map | `GameBancParam` `HeightMapParam` | Remove the line (B55; 27 of 80 scenes, the boss stages, have none) | An abyss floor under the old ground (see below) |
| Preloading the next scene | `GameBancParam` `OptimizeChangeBancUnits` | Remove the line (B56; only 2 of 80 scenes lack it) | The Kokiri Forest preload within 30 m of the entrance. With a big map on top it froze the game once |
| Volume stats | `Phive/VolumeStats/<scene>/<scene>.bpvsts.zs` | Replace with a tiny one, e.g. `DeathMountainTrail/DeathMountainTrail_Adult_X0_Z0`'s (B58; 342 bytes unpacked; 1,065 such files in the game) | **The last walking limit**: Link couldn't go past the old level's space (the Deku Tree's is 1 MB unpacked) |
| Lighting | `GameBancParam` `WorldMgrName` → `WorldMgr/WorldParam/<name>` | Point it at `HyruleField_Child`'s `WorldParam` (B52) | The dark dungeon light. The scene gets Hyrule Field's time-of-day palettes, sky, sun and moon |

Changed in the tests but not needed: `VolumeStatsAABB` (`Game/VolumeStatsAABB/<scene>`, B53), the `HeightMapParam`
box (B42, B51), `RenderingMode` / `EnvSetName` (B49: the lighting comes from the `WorldParam`, not these),
`IsEnableBakeLight` and the scene's own palette (B43, B44, B50: brighter, but superseded by B52).

The map itself is 9,397 collision boxes on 14 copies of `Obj_Flag_A_01` under new names (B38), with one scaled 1 m
stone block per box to see it (B41). The hosts need their real model: with `Dummy` the posts vanish but so does the
collision (B59; the body binds to the model). Placing each host under the middle of its own part, 6 m below the
map's lowest block, with its boxes placed relative to it, hides them and keeps everything solid (B60).

### Abyss (void out) and other limits

The game's word for falling out of a level is **abyss** (`FallIntoAbyss`, with `_Mountain` and `_Whirlpools`
variants, `IsAbyss`, `AbyssType`, `ExecuteEventPlayerAbyss`, `ExecuteEventPlayerPostAbyss`, `ExecuteCameraAbyss`,
`AfterReturnAbyssInvincibleTime`); players call it a void out. Link is put back at his last safe spot, the restart
position (`ReturnToSafePos`, `ExecuteEventPlayerWarpSafePos`, `InvalidateRestartPos`, `QueryPlayerGetRestartPosAndRot`).
Names from `main`'s strings; the code around them hasn't been read.

What the tests showed (positions from Slopped Up Sloperina's x / y / z watches):

- **The height map sets an abyss floor.** With `HeightMapParam` in place, Link was sent back as soon as he went about
  12 m below the old ground (y 88–89 near the entrance, whose floor is y 101). Without it (B55) he fell to about y 66
  (8 m above the map's lowest block) before the abyss; with tiny volume stats as well (B58), to y -44, far below the
  map. So the volume stats count for falling too.
- **The volume stats limit where Link may walk.** With the Deku Tree's `.bpvsts`, Link stopped about 25 m behind the
  spawn (x 2, y 96, z 40), on open map ground, roughly where the old level ends; he was shown tumbling, so it looks like
  the abyss check firing there, but that isn't confirmed. With a tiny `.bpvsts` (B58) the whole map is walkable.
- **Not limits** (no change when widened or removed): `VolumeStatsAABB`, the `HeightMapParam` box, the Kokiri Forest
  preload radius (its 30 m matched the z 40 spot by coincidence).
- Other area limits exist for special places: `NoEscapeRangeArea` / `OutOfNoEscapeArea` (boss rooms; the Deku Tree has
  `NoEscapeArea_Get_StoneOfForest`) and `HoldHountedWastelandOutArea` (the Haunted Wasteland).

## Making a new scene (works: test S22, 17 Nov 2026)

The Minecraft map runs as a scene of its own, `KaeGae_Minecraft`, behind Kokiri Forest's Deku Tree door (S22, 17 Nov
~12:38 PT: lands on the map with control and UI); the real Deku Tree stays untouched. Romfs only, no Core. Built by
`new_scene()` and `test_b40(scene=..., keep_gyaml=...)` in `mods/custom-map-tests/build_tests.py`.

**Recipe for a new scene `X` made from an existing scene (here the Deku Tree), what each piece is for:**

1. **Every file looked up by the scene's name, copied under `X`** (the table below), and **each new file's size table
   entry at least the original's** (`write_mod(like=)`). With "size + 512" the game couldn't hold the parsed scene
   settings and crashed at `0x112b3a0` (S1, S2).
2. **Both placement files' `FilePath` = the new `Banc.Main`** (`Work/Banc/Scene/X/X.bcett.json`); all 160 of the
   game's do this.
3. **A row for `X` in RSDB `GameBancInfo`, and an `X` entry in every `BancBasedResource` file of both sets** (`Banc/`
   and `AoC1/Banc/`: `StartPos`, `LocationArea`, `MapParam`, `NoEscapeRangeArea`, `GmdReset`).
4. **The entrance actors of the source scene's placement kept** (`DestinationAnchor`, `MapIconEntranceAnchor`, the
   exit door `FieldAndDungeonEntranceEventRequestActor`). Without them the door's arrival never finishes: the scene
   loads (noclip moves Link) but **Link gets no control and the UI never shows** (the pause menu works, undrawn), which
   looks like an endless load (S3–S21). The test log calls this **improper loading**: no freeze, no crash, the game
   keeps running. Which one of the three is needed isn't narrowed down; the arrival flow
   (`Dm_SY_BancChangeArrive.bfevfl`) has warp-to-actor steps. The same emptied placement under the Deku Tree's *own*
   name didn't need them (B60): not explained.
5. **The door:** only `NextBancParamNameChild` / `Adult` → `X` (S22 keeps the door's own `NextEventName`
   `Dm_SY_BancChangeArrive_InsideTheDekuTree_01` and its first-visit `InitEventName` / `InitEventFlag`).

Not needed (each tried, no change): an RSDB `DungeonParam` row, removing the scene settings' `DungeonParam` line,
Hyrule Field's generic arrival event, `ChangeBancBeforehandAnchor` (the preload anchor), the dungeon-room actors.
Fritchii most likely uses the first switched-on mod folder by name that has a file, so a map mod's size table is hidden
by any alphabetically earlier mod with one (e.g. `KaeGae Built Files`).

How it was found, test by test: [mods/custom-map-tests](../mods/custom-map-tests/README.md) (S1–S24), "The size table
was the problem" onwards. In short: S4 (the vanilla Deku Tree as a new scene) loads, so new names work; bisecting from
S4 to the map (S9 settings, S10 clean slate, S13 emptied placement, S15 / S16 system vs level actors, S17–S19 single
kinds) found point 4.

What a new scene `X` gets so far (builder: `new_scene()` in `mods/custom-map-tests/build_tests.py`):

| Piece | Where | Note |
|---|---|---|
| Scene settings | `Banc/GameBancParam/X.game__banc__GameBancParam.bgyml` | `Banc.Main` → `Work/Banc/Scene/X/X.bcett.json`. Other lines point to files by path (`BaseLocation`, `DungeonParam`, `LocationalLightScenePlacement`, `WorldMgrName`) and can keep pointing at the old scene's |
| Placement | `Banc/X/X_Static.bcett.byml.zs`, `_Dynamic` | |
| Files looked up by the scene's name | `Bake/Light/X.bklight`, `Bake/Scene/X_G_i_j.bkres`, `Bake/Probe/Scene/X/*`, `Game/AdjacentRoomsInfo/X`, `Game/BakeSceneLayerConfig/X`, `Game/VolumeStatsAABB/X`, `PreComputedCulling/X/Boxes.bbox`, `Phive/NavMesh/X`, `Phive/StaticCompoundBody/X/X.bphsc`, `Phive/VolumeStats/X/X.bpvsts` + `X.phive__VolumeStatsSourceParam` | The `.bkres` files name their baked textures (`RBake_Scene_<old>_G_*`) inside, so the textures need no copies |
| Scene list | RSDB `GameBancInfo` | One row per scene (`__RowId`, `BancMain`, `SoundSceneryName`), sorted by `__RowId`. **A new scene should sort last** (a name like `Zz...`): ocarina-forge reports that saves record a map by its row's place, so a row between the game's own made a Kokiri Forest save show as corrupted ([formats.md](https://github.com/glinesbdev/ocarina-forge/blob/main/docs/formats.md), "New maps"; on Longshot; on Fritchii we saw no problem with either kind of name, so this is a precaution). `KaeGae_...` sorts before `KokiriForest...` |
| Per-scene data by scene name | `Banc/BancBasedResource/` **and** `AoC1/Banc/BancBasedResource/` | Two sets (the `AoC1` one adds the Master Quest `_MQ` scenes): `StartPos`, `LocationArea` (every scene has one), `MapParam`, `NoEscapeRangeArea`, `GmdReset` |
| The door | e.g. Kokiri Forest's `FieldAndDungeonEntranceEventRequestActor` `FrontDekuTree` | `NextBancParamNameChild` / `Adult` → `X`, `NextStartPosName`, `NextEventName` |

The crash (S1 and S2 alike, `eden_log.txt`): a logic node (`main` `0x112b3a0`, slot `0xe8` of vtable `0x4ba4b70`, made
by `0xdefb50`, registered under hash `0xd04a2892`) reads a 0x290-byte global manager (`*0x4e919d0`, made at
`0xf96640`: a 256-character name at +0x40, a ref-counted object at +0x38) and calls through +0x38 → +0x150 without
checking. For the new scene +0x38 is empty. The CPU registers hold the text `X` at that point. Other callers of the
manager check +0x38 first (e.g. `0x9eec60`); the getter that copies it is `0x9b7530`. The game's code has fixed
scene-name lists only for dungeon UI / map enums, so that isn't it.

**Cause (found 17 Nov from `main` and the size table; S3 tests it): the new scene's files had too small size table
entries.** The manager is the Banc (scene) manager; +0x38 holds the current scene's loaded settings, filled only by
`0xcb0aa0` (from the scene sequence node `0xcb08b0`), which looks the settings up among the already loaded resources
and stores an empty handle if they aren't there. They weren't, because S1 / S2 gave every renamed or copied file an entry
of its size + 512, and the game needs as much room as for the originals: the Deku Tree's `GameBancParam` has 10,784 for
a 3,076-byte file (every scene's is at least 6,424 over its size), the small `Game/*` `.bgyml` files about 5,200–6,800,
the `.bkres` and probe files 2–2.5 times their size. 40 files were short. **Rule: a new file made from a game file gets
at least that file's entry** (`write_mod(..., like=)` in the builder). Details and the table:
[mods/custom-map-tests](../mods/custom-map-tests/README.md), "The size table was the problem".

**S3 (17 Nov) got past the crash but never finished loading.** Both placement files still said `FilePath:
Work/Banc/Scene/InsideTheDekuTree/InsideTheDekuTree.bcett.json`; in all 160 of the game's placement files `FilePath` is
exactly the scene's `Banc.Main`, so **a new scene's placement files need `FilePath` set to its own `Banc.Main`**
(`new_scene()` does it from S5 on). **S5 still stalled after the door.** The other difference from B60: S1–S5 also
changed the door's arrival event to Hyrule Field's generic `Dm_SY_BancChangeArrive` and dropped the Deku Tree's
first-visit event; B60 left the door alone. S6 keeps the door's own event (only the destination changes); S7 adds a
row for the new scene to RSDB `DungeonParam` (keyed by scene name); S4 is the vanilla Deku Tree under a new name. **S6
stalled too.** Every file path `main` builds from a scene name is covered, but `main` has the dungeon scene names built
in as enum lists, and the new scene's settings still point at the Deku Tree's `DungeonParam`; S8 removes that line
(30 of the game's 80 scenes have none). **S8 stalled too, but S4 (the vanilla Deku Tree under a new name) loads**: new scene names
work, so the stall comes from the map build's changes together with a new name. S9 / S10 bisect that from S4, without
the map. **S9 (S6's scene settings) and S10 (plus the clean slate) load**, so it's the map's own actors; S11 (hosts
only) / S12 (blocks only) split them. **But the scenes do load**: with noclip Link moves around in S10 / S11 (and likely S3–S8); what's
missing is **the game's UI** (the pause menu works but isn't drawn, no HUD), which looked like an endless load. S4 / S9
(full placement under the new name) are fine, S10 (plus the clean slate) has no UI, B60 (clean slate under the Deku
Tree's name) had its HUD. S13 (emptied placement only) / S14 (the rest of the clean slate) split that. Without UI
Link can't be controlled either, so the door's arrival event most likely never ends. **S13 (only the emptied placement)
has the problem**: some actor of the Deku Tree's placement lets the arrival finish under a new name. S15 (system actors
back) / S16 (level actors back) split that. **S15 works**: it's one of the system actors. Prime suspect: `ChangeBancBeforehandAnchor` (named
"the anchor used as the reference point for preloading", 4 m from the entrance); S17 keeps only it, S18 / S19 the room
actors / the entrance anchors and exit door, S20 is the map with it. **S17 is stuck** (not the preload anchor); S21 / S22 are the map
with S18's / S19's actors. **S18 is stuck, S19 works: a new scene needs the Deku Tree's entrance actors** (the `DestinationAnchor`s,
`MapIconEntranceAnchor`, the exit door `FieldAndDungeonEntranceEventRequestActor`). S22 is the map with them.

Also: Fritchii most likely uses the first switched-on mod folder by name that has a file (that's how the yuzu family
layers mod romfs folders; not tested here), so when several mods ship the whole size table, only the alphabetically
first counts (`KaeGae Built Files` sorts before `KaeGae Map Test ...`).

## Test map

`test_map.glb` (KaboWabo's pick): "High quality minecraft world" by SOLDMARS on Sketchfab, CC-BY-4.0 (credit the
author in anything published). 339,960 triangles, 661,505 vertices, 75 meshes, 70 materials (22 cut-out or
see-through), two 1024 x 1024 texture atlases. One block is 1/70 of a unit, so the world is about 171 x 70 x 127
blocks; scaled x70 (1 block = 1 m) it is about the size of Inside the Deku Tree. Child Link's camera height is 1.17 m
([camera.md](camera.md)).

## Looks: Minecraft block textures (started 17 Nov 2026)

Plan (agreed 13 Nov): one block model per Minecraft material, using the textures inside `test_map.glb` (KaboWabo won't
distribute the map or its textures), each a copy of the stone block with its albedo swapped.

The stone block `Land_SacredForest_Prop_A_06` (`ModelInfo`: `ModelProjectName` `Land_SacredForest_Prop_A`, `FmdbName`
`Land_SacredForest_Prop_A_06`) → `Model/Land_SacredForest_Prop_A.Land_SacredForest_Prop_A_06.bfres` (29,352 bytes):
one material `Mt_Stone_SacredForest_prop_A_06`, shader `field_ground`, textures named by plain strings in the `.bfres`
string table: `Stone_SacredForest_Prop_A_06_Alb`, `_Nrm`, `_Rgh` (plus the shared `CmnTex_BakeDefault`,
`CmnTex_BakeLightDefault`). Each is its own `Tex/<name>.bntx` holding one texture of that name:

| Texture | Format | Size | GOB blocks |
|---|---|---|---|
| `_Alb` | `0x3206` ASTC 8x5 sRGB | 512 x 512, 10 mips | 1 |
| `_Nrm` | `0x2F01` ASTC 5x5 | 768 x 768, 10 mips | 1 |
| `_Rgh` | `0x1D01` BC4 | 512 x 512, 10 mips | 16 |

The textures are a **UV atlas** (islands with padded edges), not one picture per cube face, so a Minecraft tile has to
go where each face's UVs point.

**The cube (read 17 Nov):** one mesh, 318 vertices, 234 triangles: a bevelled 1 m block, not 24 corners. Vertex buffer
stride 24: `_p0` half x4 at +0, `_n0` / `_t0` 10:10:10:2 at +8 / +12, `_u0` unorm16 x2 at +16, `bake` unorm16 x2 at
+20 (FVTX at file 0x1B0, vertex count u32 at +0x50). Buffer data starts at 0x4000 (the `_RLT`'s second section): 702
u16 indices, then the vertices at 0x4600. UV `v` grows with height on the sides (v = 0 is the texture's first row).
Several islands per face; top and bottom islands overlap in places.

**How each block's albedo is made** (`mods/custom-map-tests/make_looks.py`, 17 Nov): every texel inside each cube
triangle's UVs is mapped back to its spot on the cube face and filled from that face's Minecraft tile (nearest texel,
so the pixel look stays). A face's tile comes from the `.glb`'s own UVs: per material and face (top, bottom, each side)
the most common map from the spot in the cell to the atlas. Top beats sides beats bottom where islands share texels;
empty texels take the nearest painted one; cut-out texels (leaves) get the tile's average colour, darkened. Then 10
mips (box filter), ARM's `astcenc -cs ... 8x5 -thorough`, swizzled with `tools/bntx.py` (every mip of the stone's own
Alb deswizzles and swizzles back byte for byte). A material can hold several block types' tiles (e.g.
`Block_of_Amethyst`'s top shows another tile): only the most common one per face is used.

**Per block (`build_tests.py` `looks()`):** a copy of the stone's Alb `.bntx` named `KaeGae_Minecraft_Block_<nnnnn>_Alb`
(same 32 characters; the one-entry texture dictionary only depends on the last character, `b` in both); a copy of the
`.bfres` with its file name (`<ModelProjectName>.<FmdbName>`, one string) and the Alb name patched in place, as
`Model/KaeGae_Minecraft_Blk_<nnn>.Land_SacredForest_Prop_A_06.bfres` (same 24-character project name length, same
`FmdbName`); an actor `KaeGae_MC_<nn>` (the stone's pack, all five files renamed; RSDB `ActorInfo` / `GameActorInfo` rows,
whose `ModelProjectName` is the copy's); size table entries at least the originals'. Block 0 is the control (the
stone's own pixels). 44 materials end up on visible cells.

**Block count:** the map has 65,812 visible cells (solid, with an open side; under the map counts as closed) against
9,397 merged boxes. One block per visible cell is the real Minecraft look. Tests S25–S34 (17–20 Nov, test log):
- **Active draw-slot cap (~6,400 blocks within `DisplayRadius`):** with the stone's default `DisplayRadius = 80 m`,
  S27/S29 (65,858 blocks), S28 (25,471) and S30 (12,749, all within 80 m) all cut off visuals once ~6,400 blocks are
  in draw range (S26's 9,397 merged blocks had only 6,206 within 80 m, so all drew). Lowering `KaeGae_MC_00..44`
  `DisplayRadius` to `30 m` fixes the cutoff completely — 100% of S32 (12,749 blocks) and the full 65,858-block map in
  S33 stream in cleanly as Link moves.
- **Reload improper loading (>~20k total PreActors):** S32 (12,749 blocks) loads properly 3/3 times across save reloads,
  while S28 (25,471) and S33 (65,858) hit improper loading after 1–2 reloads in the same session. S34 lowered the 14
  `KaeGae_MapHost` heaps from `+2 MiB` to `+512 KiB` (−21 MiB) and still hit improper loading, ruling out host heaps.
  The cause was the full list of nearby objects: the next section.

### Large maps: the full list of nearby objects stops them

**Large block maps work as merged models** ([`[blocks]`](map-builder.md#block-worlds) in the map builder). **Single blocks past the limit don't:** the game
keeps 17,550 objects near Link and skips the rest.

**Seen in the game** (Fritchii, 1.1.1, a fresh start for every load, 22 December 2026; S34 and S36 ran in the earlier session that day):

| Build | Nearby objects | Good loads | Seen |
|---|---|---|---|
| S34, every visible block | 65,931 | 0 of 3 | Black, Link falls for ever |
| S36, S34 with the floor hosts first in line | 65,931 | 0 of 6 | Black, Link rests on the floor, no control |
| S39, S36 with the exit door first in line too | 65,931 | 3 of 3 | Loads, but large parts of the map are missing |
| S37, S34 with the blocks last in line | 65,895 | 3 of 3 | The same: invisible ground, sky to the right and behind |
| S40, S34 cut to just under the limit | 17,003 | 3 of 3 | No blocks missing ahead of Link |
| S41, S34 cut to just over the limit | 21,002 | 1 of 3 | The good load has blocks missing in a straight cut |
| S42, the same world as 12 models | 88 | 3 of 3 | The whole map, 60 FPS, collision right at 8 of 8 heights, the way out works |

**Concluded from that:**

- The full list is the cause, as good as proven: changing only who gets a place, or only the number of objects, decides whether the map loads.
- S36 lacked the exit door (`FieldAndDungeonEntranceEventRequestActor`): S39 changes nothing else. The arrival event is started from it.
- Changing the order (S37, S39) makes a map load, but not a playable one: what doesn't fit is still missing.

**Not explained:** the game's script has a fallback for a missing door after 2 seconds, and it doesn't rescue the load. Why S33 loaded at first in
November, while S34 (the same with smaller host memory) never did on 22 December, isn't known either. File order or timing is a guess.

### The list of nearby objects holds 17,550 (22 Dec 2026)

Read in `main` 1.1.1 (offsets in `main`). The class and field names are descriptions, apart from `PlacementMgr`.

| Where | What |
|---|---|
| `0x3f09a2c` | Two numbers, `17550` and `100`: the sizes of the `PlacementMgr`'s lists. Used only by `0xd5a930` |
| `0xd5ac00` | Makes the lists once, at that size (two copies of each, one in use while the other is filled) |
| `0x34cb20` | Fills a list: goes through the map's cells and adds each placed object within `LoadRadius` + `UnloadRadiusOffset` of Link |
| `0x34d014` | The limit: when the list is full, the object is **skipped, with no error or log line** |
| `0xafa950` | The thread that refills the list, then handles each object on it (`0x96c20`) |
| `0x675c50` | Puts an object into its cell, at the **front**: what was added last is looked at first, but only within that cell |
| `0x34db40`, `0x675c98` | Picks the size of an object's cell from half its `LoadRadius` times its scale |
| `0x34cbd0`, `0x34d674` | Goes through the cells from the largest size to the smallest, then by z, then by x |
| `0x675ab0` | Refills all cells, file by file, in the order of the slots the placement files got. Not the only way in: the loader can also add objects directly (`0xbfbf78`) |

**Confirmed** below means read in the code, **likely** and **unknown** mean what they say. The game tests above fit this limit.

- **Confirmed:** the size is a constant. No scene or data file sets it.
- **Confirmed:** far-reaching objects come first. A `LoadRadius` of 80 to 159 m (at scale 1) gives 160 m cells, 160 to 319 gives 320 m
  cells, 320 to 639 gives 640 m cells, and so on up to 10,240 m (`0x675c98`). Blocks (180 m) and `KaeGae_MapHost`s (200 m) share a
  size, so they compete for places.
- **Very likely:** blocks, hosts, the exit door and the anchors are all on this list. The type bits that choose the list were not traced, but S37, S39
  and S40 behave as if they are.
- **Likely:** a skipped object isn't created. The step that starts it (`0x96c20`) runs for listed objects; a few of its other callers
  were not traced.

The blocks count as nearby within 190 m (`LoadRadius` 180 + 10), so on this map nearly every block does, wherever Link stands. The
fill rules were replayed outside the game on the built S34's placement, with Link at the entrance. S28 and S30 were rebuilt from it:

| Test | Blocks | Nearby in the replay | Hosts skipped (of 14) | Result in the game |
|---|---|---|---|---|
| S26 | 9,397 | not replayed, fits | | loads |
| S30, S32 | 12,749 | 12,816 | none | loads (S32 3 of 3) |
| S28 | 25,471 | 25,536 | 7 or 10, by file order | 3 of 5 loads improper |
| S33, S34 | 65,858 | 65,931 | 10 or 14, by file order | improper after a reload or two; S34 on 22 Dec at once |

The hosts most likely under the entrance (`KaeGae_MapHost_11`, with 06 beside it) are skipped in every case that overflows. Then there's
no floor: Link falls from the start position for ever, which is what S28 and S34 showed. S28 also failed on first
entries, so it isn't only about reloading. That hosts can be skipped is **confirmed** for the fill rules, **likely** for the real game: with
the hosts first in line (S36) the floor was there.

**Why the same files sometimes load: likely timing, not proven.** File order can change, but the entrance host is skipped either way, so
order doesn't explain it. The hosts' file is small and the blocks' file is huge. If the hosts are placed in an earlier pass, they can be
created before the blocks fill the list. The real timing is **unknown**.

S33 drawing everywhere doesn't speak against the limit: drawing **likely** uses another path, since S30's drawn blocks stopped in file
order, not in this list's cell order.

**What this means for a map:** the map builder's `check` warns above 12,000 objects near one spot and refuses more than 15,000. For a larger block world, use
[`[blocks]`](map-builder.md#block-worlds).

**A second limit, confirmed in the code:** the cells hold at most 139,850 objects in total (`0xd5a930`, `0xfc0438`). Going over it isn't
silent: `0x675c60` would write to address 0 and crash. No test reached it.

In the replay S36 skips no host but every arrival object, in either file order. S35 (S33 with the blocks at 30 m) was never built; S37 asks the same with
a value the game uses. Both are in [the test log](../mods/custom-map-tests/README.md).

## Placement and size table notes

- An actor in a `.bcett` has `Gyaml` (actor name), `Hash` (u64, also `Phive.Placement.ID`), `SRTHash` (u32),
  `Translate`, optional `Rotate` (radians), `Scale`, `Dynamic`, `Links`, `Bakeable`, `Presence`, `Name`.
  The Static file also has `AiGroups`, `FarDeleteGroups`, `SimultaneousGroups`, `PlgGdTable` and
  `PhiveHeader.PlacementGroups`, which point at actor hashes: the round-1 tests empty them along with the actors.
- Size table entries for these files are the unpacked size plus about 300 bytes (`InsideTheDekuTree_Static`
  109,808 → 110,088; `Land_Deku_TreeRoot_B_01.pack` 2,432 → 2,744). `byml.py`'s output is 1–2 % larger than
  Nintendo's for the same data, so a rewritten file needs its entry raised.
