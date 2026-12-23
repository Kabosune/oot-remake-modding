# Field enemy spawning: the AutoPlacementMgrParam files

Read from the romfs of build 1.1.1 (11 November 2026). Meanings are read from the field names,
and nothing here has been tried in the game unless it says so. How to look inside these files: [romfs.md](romfs.md).

Stalchildren, Leevers and Guay (crows) are not placed by hand: most of them don't appear in any scene's placement
file (906 of the game's 8,363 actors in `RSDB/GameActorInfo` are never placed in `Banc/`, among them
`Enemy_Stalchild`, `Enemy_Leever`, `Enemy_Guay_Flock`, `Enemy_Peahat_Larva`). A scene's `GameBancParam` lists
`EnemyAutoPlacementParams`, files that tell a spawner what to create, how many, how often and when the stronger
version comes.

## Where

Ten loose files (uncompressed BYML, no `.zs`, no pack) in `Scene/Component/AutoPlacementMgrParam/`, named
`<Name>.game__scene__AutoPlacementMgrParam.bgyml`. Being loose, a romfs mod can replace one directly at the same
path. Several inherit through `$parent`.

| Scene (`GameBancParam`) | Files it lists |
|---|---|
| `HyruleField_Child` | `Enemy_Stalchild` |
| `HyruleField_Adult` | `Enemy_Stalchild_Adult`, `Enemy_Stalchild_Big_Adult`, `Enemy_Guey_HyruleField_Adult`, `Enemy_Guey_LakeHylia_Adult` |
| `DesertColossus_Adult` | `Enemy_Leever_DesertColossus`, `Enemy_Guay_DesertColossus_Adult` |
| `DesertColossus_Child` | `Enemy_Leever_DesertColossus`, `Enemy_Guay_DesertColossus_Child` |
| `HountedWasteland_Adult` / `_Child` | `Enemy_Leever_HountedWasteland` |
| `BarinadeStage` | lists one too (not read) |

Placed by an area actor in the scene: `StalchildAutoPlacementArea`, and `ForbidAutoPlacementAreaBox / Cylinder / Sphere`
(areas where nothing spawns).

Stalchildren also need the right ground: the spawner drops a spot whose floor material is Stone or Wood (read in the 1.1.1 `main`; in a custom
map they came on soil and not on wood, see [map-builder.md](map-builder.md#why-the-floor-is-soil-for-stalchildren)).

### Where a Stalchild may rise

Read from the code of the 1.1.1 `main` (22 December 2026), not measured in the game. Offsets are into `main.bin`. They were found from the two material checks at `0x120521c`,
and the parameters by their names, whose addresses the class's parameter list (`0x325fe10` on) passes along with each getter.

1. **The starting point** is Link's position plus 2.5 times his velocity (`VelMultiplierForAppearOffset`, `0x10ad830`; speeds over 7.8 count as 7.8). The velocity looks like
   metres per second, so a run of 5.4 puts it about 13 m ahead of him.
2. From there it goes `CreateDistance` + 0 to 1 times `CreateDistanceRandom`, so **6 to 8 m**, up to 25 degrees to either side of the camera's forward direction
   (`0x1204d88` to `0x1205160`).
3. A ray goes straight down there, from 7.8 m above to 8.2 m below (`0x3e40eac`, `0x3e40210`). The first thing it hits is the spot, so a roof or a treetop
   over the floor takes the spot away. Material 7 (Stone) or 14 (Wood) drops it.
4. The line from 2 m above Link's position to 0.5 m above the spot has to be free (`0x1205d78` to `0x1205e88`).
5. The walking mesh has to be between 1.5 m above and 0.5 m below the spot (`0x111dfc4` to `0x111dff0`), and a second check there uses 0.6 m, most likely the room to
   the mesh's edge (`0x111e034`).

**When:** a timer of 180 + 0 to 360 frames counts down, at a fifth of the speed while Link moves slower than 1 (`0x370db8` to `0x370ecc`). Only a successful spawn sets it again (`0x12041b4`),
so when no spot fits, the game keeps trying.

**Seen in the game** (S48, 22 December 2026, on a [floor of 14.2 x 9.8 m](map-builder.md#enemies-on-a-block-world)): the first Stalchild rose about 6 s into running up and down it. About 9 s of standing
still brought none, and two rose about 13 s after Link moved again. So an earlier conclusion from this code, that on such a small floor none would come while he runs, was wrong. That standing still
brought none would fit the slower timer. Why running worked wasn't looked into; turning around at the ends, where he is slow for a moment and may face the camera, is a guess.

**Slopes** (22 December 2026): enemies placed by hand walk on joined, sloping faces, seen with a Wolfos ([results](map-builder.md#enemies-on-slopes)). Stalchildren haven't been tried on them.

## Fields


Common (counts and times; the unit of the intervals is presumably frames, not checked):

| Field | Meaning (from the name) | Values seen |
|---|---|---|
| `ActorName`, `StrongActorName` | the enemy and its stronger version (`Enemy_Stalchild_Big`, `Enemy_Leever_Big`, `Enemy_Guay_Boss`) | |
| `CreateActorCountMinAtOnce` / `MaxAtOnce` | how many per spawn | Stalchild child max 3; Leever 3 to 5; Guay flock 15 |
| `MinExistActorCountToCreate` | spawn again when fewer than this are alive | Stalchild 1, Leever 4 (0 in the desert), Guay 14 |
| `IntervalToCreateFrame` + `IntervalRandomToCreateFrame` | time between spawns, plus random | Stalchild 180 + 360; Leever 360 + 120, desert 300 + 180 |
| `CreateDistance`, `CreateDistanceRandom`, `CreateHeight` | where from the player | Stalchild 6 + 0 to 2 (read in the code); Leever 6 (desert 10, random 2); Guay flocks 0 and 6 m up |
| `StrongActorCreatingDefeatCount` | defeats before the strong version comes | Stalchild 10, Leever 10 (desert 20), Guay 0 |
| `IntervalAfterStrongFrame`, `IntervalStrongOnlyFrame` | pause after the strong one | Stalchild 18000, Leever 1800 / 10800, Guay 18000 |
| `StartIntervalMinExistActorCount`, `IsRandomizeMinExistActorCount` | flags | |
| `VelMultiplierForAppearOffset` | spawn farther ahead when the player moves fast | Stalchild 2.5, Leever 2 |
| `CreateType` | a hash (enum value; see [tuning.md](tuning.md) for the hashing) | |

Stalchild only: `CreateMaxAngleToCameraFront` 25 (spawns in the camera's view), `DistanceFromPrevPosToCreate` 80,
`MaxCreateStalchildByFixedSpawn` 5 (adult 6), `IntervalToCreateOnLowSpdFrame` 0.2, `StalchildBigCreate*`, and for
the adult field a line spawn (`StalchildLineSpawn*`: gap 2 to 3, near distance 60, `StalchildOnlyBigSpawn` in the
`_Big_Adult` file). The adult file sets the simple counts to 0 and spawns in lines instead.

Leever only: `LeeverBigSquadModeCreateInfos`, a list of 12 positions around the player (direction 0 to 330 degrees,
distance 3, 5 or 7, `PreparePopUpTime` 28 to 82) for the big squad, `LeeverAppearFovx` 35,
`PreparePopupMinIntervalTime`, `LeeverIntervalToCreateStrong` 30.

Guay only: `GuayFlockLocationType` (a hash; Hyrule Field and Lake Hylia have their own).

## A test

A child Hyrule Field mod that sets `Enemy_Stalchild`'s `CreateActorCountMaxAtOnce` 3 → 12, `IntervalToCreateFrame`
180 → 30 and `MinExistActorCountToCreate` 1 → 6 is one file; [`tools/zsmod.py`](../tools/zsmod.py) edits loose files too:

```
python tools/zsmod.py set Scene/Component/AutoPlacementMgrParam/Enemy_Stalchild.game__scene__AutoPlacementMgrParam.bgyml mod/romfs/Scene/Component/AutoPlacementMgrParam/Enemy_Stalchild.game__scene__AutoPlacementMgrParam.bgyml CreateActorCountMaxAtOnce=12 IntervalToCreateFrame=30 MinExistActorCountToCreate=6
```

(four bytes differ from the original). **Tried in game (Fritchii, 11 November 2026):** clearly more Stalchildren
spawn in Hyrule Field at night as child Link. Loose data files in a romfs mod replace the game's own.
