# Tuning data: what the game's own files let a mod change

Read from the romfs of build 1.1.1 (11 November 2026). **Nothing here has been tried in game yet**, and
what a field does is inferred from its name unless said otherwise. How to look inside these files:
[romfs.md](romfs.md).

## 1. Link's movement is a data file

`Pack/Actor/Player_Base.pack.zs` → `Player/PlayerGameParam/Player.game__player__PlayerGameParam.bgyml`
(246 lines). `Player_Adult` carries the same file. `Player_Child` adds
`Player_Child.game__player__PlayerGameParam.bgyml`, which starts with
`$parent: Work/Player/PlayerGameParam/Player...gyml` and overrides about 70 fields. So **bgyml files
inherit through `$parent`**, and a child-only change goes in the child file.

Fields by theme (adult / base values):

| Theme | Fields |
|---|---|
| Jumping | `JumpHeight` 0.7, `JumpGravityScale` 0.55, `StepJumpForwardSpeedMaxMps` 1.7, `LargeLandHeight` 5 |
| Dodges | `BackFlipHeight` 0.35 / `Speed` 6.8 / `GravityScale` 0.8; `SideStep*` 0.4 / 6.6 / 0.7; `FrontStep*`, `BackStep*` |
| Rolling | `RollingMaxSpeed` 6.75 (child 5.625), `RollingMaxSpeedHeavy` 3.375, `RollingTurnStep` 50 |
| Ground | `GroundSpeedScale` 1 (looks like a global speed multiplier: untested), `PlayerStepHeight` 0.45 (child 0.35), `PermitWallAngleMin` 74.9, `MovingOnIceFrame` 60 |
| Ledges | `StartJumpCliffHoldHeight` 2.19, `CliffHoldHeightMaxInAirFirst` 2.13, `DelayClamberFrame` 22 |
| Swimming | `SwimDashSpeedMps` 5, `SwimDashTime` 53, `SwimDiveSpeedMaxMps` 3, `SwimMaxUpSppedMps` 1.8, `SwimVerticalDashSpeed` 2.75 |
| Items | `HoverBootsFloatingTime` 84 (`AfterJump` 42), `HoverBootsAccel` 0.1, `NayruLoveTime` 34, `MPUsePerSecGlassTruth` 2, `ChargeTimeLevel2to3` 90, `HookshotMoveFinishDistanceEnemy` 1.5 |
| Cucco glide | `CuccoGlideGravityScale` 0.25, `MaxFallSpeedMps` 1.7, `MaxSpeedMps` 5.5 |
| Shield aiming | `MoveShieldMaxSpeedNormal` 115, `MoveShieldLimitAngle*` 50, `ControlShieldSensitivity` 5 steps, `GuardBeam*` |
| Camera feel | `SensitivityLat` [1.2, 1.6, 2, 2.4, 3], `SensitivityLat2LngRatio` 1.78 |
| Body | `PlayerHeight` 1.68 (child 1.17), `PlayerShoulderHeight` 1.48 (1.02), `CctRadius` 0.35 (0.23), `AttentionNormalOffsetY` 1.43 (0.91) |

Plain walk / run speed is not a field here (the walk action is one node, `ExecutePlayerMove`, with no
inputs); it is either in code or comes from the animation. `GroundSpeedScale` is the first thing to try.

Checked further on 11 November: `AI/Player.action.walk.module.ainb` (1,169 bytes) holds only the node
`ExecutePlayerMove` (plus the shared `Player.action.common.module` it includes), with no parameter names in it,
so walk speed is not set in the graph either. `AI/Player.scheduler.walk.module.ainb` is the top-level selector,
`SelectorPlayerSchedulerWalk`, with one `ExecuteBSASetActionVerb` branch per action: Walk, Wait, Jump, Fall,
LockOnMove, LockOnWait, BasicAttackCharge, Clamber, CliffHoldJump, PreLift, ThrowObject, PutObject, Slide, Climb,
SideStep, Swim, ChargeAttack, ClimbLadder, WaterDive, Ride, OpenDoor, BackFlip, Rolling, Crawl, PlayMusic,
BasicAttack, RangedAttack, GrabPushPull, UseItem, HookshotShoot, ShowItem, UseDinFire, BootsChange, UseWarpItem,
UseNayruLove, Fishing, UseScrubBusinessSeed, CliffHold, StepOn, UseEmptyBottle, WalkBeforeRide. So the speed is in `main` (what `ExecutePlayerMove` does) or in the walk / run animation's root motion; reading the code is the way to tell (needs `main.bin`).

**Verified in `main.bin` (Gemini, 13 November 2026):**
- `ExecutePlayerMove::update` (`0x80954390`, slot 11 of `0x849e5440`) reads the analog stick magnitude from `[player + 0xa0]` (deadzone `0.05f` at `0x83e60ab0`), clamps to `0.80f` (`0x83e605e8`) if the forced-walk flag (`[player + 0xe41] & 0x10`) is active, multiplies by an uphill slope deceleration factor (`0x80954f50`, `[0.65..1.0]`), and writes the resulting normalized stick factor into the AS animation blackboard (`SetFloatParam`, property `0x78` / `[player + 0x119c]`).
- Then `f_80953c30` reads the animation's root-motion base speed (`vtable + 0x138`), looks up `PlayerGameParam` (hash `0x6b7e094a`), calls `PlayerGameParam::getGroundSpeedScale` (`f_80953d80`, field **`+0x2a0`**, override flag byte **`+0x561`**), and multiplies `final_speed = base_speed * GroundSpeedScale` before passing it to `SetLinearVelocity` (`vtable + 0x148`). Thus `GroundSpeedScale` is confirmed in disassembly to be the direct multiplier on Link's walk/run root-motion speed.

Other files in the same pack:

- `Life/DamageParameters/Player...bgyml`: fall damage (`FallDamageStartHeight` 10, `FallDamagePerMeter`
  0.2, `FallDamageMin` 2, `FallDamageInstaKillHeight` -1), burn / lava / frozen / underwater damage,
  guard angle 120°.
- `Life/LifeParameters`: `MaxLife` 12.
- `GameParameter/BottleHeal`: `RedPotion` 20, `BluePotion` 20, `Fairy` 5, `Milk` 4, `PoeHeal` 3,
  `PoeDamageBig` -3.
- `GameBalance/AttackParam/Player`: one entry per attack type (damage multiplier, impulse 1000, hit
  stop, knockback), enum fields stored as hashes.
- `Phive/CharacterControllerParam/Player`: `GravityScale` 1, `MaxSlopeAngle` 74.9, slope slip settings.
- `Game/PlayerLifterParam`: throw speeds for carried things. `Component/ShooterParam`: pools (20 arrows,
  5 deku nuts, 1 hook).
- `GameParameter/CctComponentPlayerClimbParam`, `CctComponentPlayerRagdollParam`, 32 ragdoll operation
  files, hand / foot / look IK.

## 2. A debug fly mode is still wired into Link's AI

`Player_Base.pack` (and Child) contain `AI/Player.action.debugmove.module.ainb` (node
`ExecutePlayerDebugMove`), plus `sp.` and `sub.` versions, and the main scheduler
`AI/Player.scheduler.module.ainb` has a `SelectorPlayerSchedulerDebug` node with a `DebugMove` branch.
The code exists too: [`symbols/e0f3ccfa-commands.csv`](../symbols/e0f3ccfa-commands.csv) lists
`ExecutePlayerDebugMove` (vtable `0x849e2de8`, binder `0x827f4520`, update slots `0x827f3e60` /
`0x827f4250` / `0x827f4270`) and `ExecutePlayerSubDebugMove`.

Unknown: what makes the selector pick the branch (most likely a debug flag or button the retail build
never sets), and whether the node's body survived. That needs reading the code. If it works, it is a
ready-made noclip.

**Verified in `main.bin` (Gemini, 13 November 2026):**
- `SelectorPlayerSchedulerDebug` (vtable `0x84b23fc8`, binder `0x80dc3b20`) binds `"DebugMove"` to `[this + 0x20]` and `"Normal"` to `[this + 0x21]`, but its evaluation slots (`slot 24` at `0x82b54890` and `slot 27` at `0x82b54960`) hardcode `ldrb w19, [x0, #0x21]` (`"Normal"`). `[x0, #0x20]` is never read.
- Furthermore, while `ExecutePlayerDebugMove::enter` (`0x827f3e60` → `0x827f3ec0`) and `leave` (`0x827f4270`) survived (setting the `"Wait"` animation via `f_80953270` with flags `0xF`, disabling `"ForArea"` trigger shapes via `orr x8, x8, #0x400000`, zeroing velocity, and setting bit 3 of `[EventMgr + 0xb8]`), **`ExecutePlayerDebugMove::update` (`slot 11` at `0x827f4250`) was stripped in the retail build** to a 7-instruction stub (`[this + 0x20] = 1; ret`) with no stick or flight calculation.

Other leftovers: `System/GameRomConfig/NormalProduct.game__RomConfig.bgyml` is
`BootupScene: .../FormalScene`, **`UseSceneSelector: False`**; sequence nodes
`SeqExecuteResetGameDataAllForDebug`, `SeqExecuteWaitLoadDebugSave`, `SeqOneShotSetDebugBancParam`,
`SeqOneshotSetVisibleDebugTelop`; `HorseGlobalParam` has `OwnedHorseCreatePosForDebug`
(-87.58, 150.6, 228.79 in `HyruleField`); 55 commands have `Debug` in the name.

## 3. Every script node, with its inputs and defaults

`AI/NodeDefinition/Node.Product.111.aidefn.byml.zs` (5,531 nodes: 1,755 Query, 1,295 Event, 1,158
Execute, about 1,070 OneShot, 229 Selector), `Logic/NodeDefinition/...` (329) and
`Sequence/NodeDefinition/...` (433). Each entry has `Inputs` by type (name → default) and `Tags`.
Example: `OneShotASPlayByPlug` takes `IsIgnoreSameCommand` (True), `PlayRate` (1), `Slot` (0),
`ASCommand`. This complements the commands table (see [script-commands.md](script-commands.md)), which
has the code addresses: together they say which code runs with which arguments. Player warps exist as
event nodes: `EventPlayerWarpToTargetPosAndRot`, `...ToWarpPoint`, `...ToDungeonEntrance`, `...SafePos`,
`...ToTargetActor`.

## 4. Enum values in data files are MurmurHash3 of the name

Checked: MurmurHash3_32, seed 0. `A` = 1423767502, `B` = 3433458314, `None` = 3069107721
(`0xb6eede09`), `Normal` = 957022509 (`0x390b012d`), `Epona` = `0x33394d17`, `EponaSong` = 1578183671,
`SariaSong` = 1714634223. So hashed fields and hashed dictionary keys can be decoded by guessing names,
and written by hashing the name wanted. (The same hash sloperinaGZ found for GameData field names.)

`GameParameter/MelodyScoreBook`: each song is a list of note hashes named after buttons (`A`, `B`, ...),
with `MelodyType` and `NoteNumForNavi`. Song notes can be changed in data.

## 5. Tables

- `RSDB/GameBancInfo`: the 81 scenes. Normal areas come as `_Child` / `_Adult` pairs (plus
  `KakarikoVillage_Adult_Alternative`, `ZoraDomain_Adult_Alternative`); dungeons are single. A
  `DreamWorld` folder holds boss / enemy rematch stages (`GohmaStage`, `DodongoStage`, `BarinadeStage`,
  `PhantomGanonStage`, `VolvagiaStage`, `MorphaStage`, `BongoBongoStage`, `TwinrovaStage`,
  `GanondorfStage`, `GanonStage`, `DarkLinkStage`, `DeadHandStage`, `IronKnuckleBlackStage`,
  `IronKnuckleWhiteStage`, `FlareDancerStage`, `LizalfosStage`, `DinolfosStage`, `StalfosStage`,
  `StalfosWeakStage`, `WolfosStage`, `WolfosWhiteStage`, `GerudoThiefStage`, `MegStage`, `NaboruStage`,
  `BigOctoStage`, `BossRushIntervalRoom`). Also `EnemyMuseum`, `SageRoom`, `FinalBattleField`,
  `CrumblingGanonCastle`, `Demo_ShootingLocation_Tapestry_ED`.
- `RSDB/Challenge` (45): the adventure log. Main quest (`Meet_DekuTree`, `Get_StoneOf*`, `SageOf*`,
  `Defeat_Ganon`, ...), 14 minigames, side events (`SubEvent_AllBossBattle`, `SubEvent_FindRichard`,
  `SubEvent_MaskSalesman`, `SubEvent_RunningRace`, ...). Steps have `IsBossBattle`, `IsMiniGame`,
  `SheikahCameraTarget`, `DestinationPoint`.
- `RSDB/PouchActorInfo` (395 rows): every inventory item: category, tab, child / adult equipment actor,
  bottle content.
- `RSDB/DungeonParam`: rooms per dungeon with Japanese labels and Navi hint steps / timers.
- `GameParameter/HorseGlobalParam`: five gear tables (top speed 12.91 → 22.14 m/s), jump heights.
  `DropGlobalParam`: drop lottery (area ratios, bottle weights). `EnemyGlobalParam`, `KnockBackParam`,
  `NaviMgrGlobalParam` (514 lines), `WmGlobalParam` (468), `GameOverEventList` (which game-over event
  per minigame; `Sequence_IsInDreamWorld`).
- `GameData/GameDataList`: 26 types (Bool, Bool64bitKey, BoolExp, Enum, Int, Float, Struct, Vector3,
  ...), entries of `Hash`, `DefaultValue`, `ResetTypeValue`, `SaveFileIndex`; save size 842,876 bytes.
- `Mals/USen...sarc.zs`: MSBT text. 454 `EventFlowMsg`, 40 `LayoutMsg`, 20 `ChallengeMsg`,
  `ActorMsg/{Enemy,Npc,PouchContent,Nickname}`, 16 `NpcTerrorMsg`, `StaffRollMsg`.
- `Pack/ResidentCommon.pack.zs`: NPC defaults, hit / land / water reaction tables, BGM params,
  `GameBalance/GameBalanceGlobalParam`, `Phive/Config/PhiveConfig.byml`.

## What this opens up

1. **Tuning mods with no code**: moon jump, long hover boots, fast roll, no fall damage, stronger
   potions, faster Epona, different song notes. One edited bgyml inside a repacked
   `Player_Base.pack.zs` (romfs mod). [`tools/zsmod.py`](../tools/zsmod.py) now does the editing and the
   repack ([romfs.md](romfs.md#changing-values-toolszsmodpy)). Value-only edits keep the file size, so the
   resource size table shouldn't need touching.
2. **Changing them live from a module**: the parameter structs are loaded into memory; finding the
   loaded `PlayerGameParam` would allow a settings page without repacking anything.
3. **Debug move** (section 2): find the selector's condition.
4. **Warps and scene lists**: read in [warps.md](warps.md) (how a scene change is placed, and all 465 spawn points).
   Next: try a warp from a module (`NextBancParamName` + `NextStartPosName` is the pair to request).

Suggested first test: `GroundSpeedScale` 1 → 1.5 and `JumpHeight` 0.7 → 2.0 in `Player_Base`, as a
romfs mod. It proves the edit → repack → load path for all of the above in one try. Build it with:

```
F=Player/PlayerGameParam/Player.game__player__PlayerGameParam.bgyml
python tools/zsmod.py set Pack/Actor/Player_Base.pack.zs  mod/romfs/Pack/Actor/Player_Base.pack.zs  --dict Pack/ZsDic.pack.zs "$F:GroundSpeedScale=1.5" "$F:JumpHeight=2.0"
python tools/zsmod.py set Pack/Actor/Player_Child.pack.zs mod/romfs/Pack/Actor/Player_Child.pack.zs --dict Pack/ZsDic.pack.zs "$F:GroundSpeedScale=1.5" "$F:JumpHeight=2.0" "Player/PlayerGameParam/Player_Child.game__player__PlayerGameParam.bgyml:GroundSpeedScale=1.5"
```

`Player_Adult.pack.zs` and `Player_Child.pack.zs` each carry their own copy of the base `Player...bgyml`
(byte-identical to the one in `Player_Base`, checked 11 November; the 493 files `Player_Base` and `Player_Child`
share are all identical), and the child file sets `GroundSpeedScale` itself (1.0) but not `JumpHeight`. Which copy
the game reads is not known, so the test edits every copy (add a third command like the first for
`Player_Adult.pack.zs`); each pack then differs from the original in 5–6 bytes. **Not tried in game.** If Link
doesn't change, the cause is either the field (`GroundSpeedScale` may not be the global speed) or a copy that was
left out; if only one age changes, the copies are read per age.

---

> *Section 5 below mapped via AArch64 disassembly & RomFS inspection (Gemini).*

## 5. `RSDB` & `GameParameter` Catalog

### 5.1 All 20 `RSDB/*.Product.111.rstbl.byml.zs` Tables (`ZSTD(dict=0:none)` → `YB`)

| # | RSDB Table Path | Size | Rows | Primary Role & Notable Fields |
|---:|---|---:|---:|---|
| 1 | `RSDB/ActorInfo.Product.111.rstbl.byml.zs` | 338,453 B | 8,363 | Master engine actor catalog (`__RowId`, `ClassName`, `InstanceHeapSize`, `CalcRadius`, `LoadRadius`, `DisplayRadius`, `ELinkUserName`, `SLinkUserName`, `FmdbName`). |
| 2 | `RSDB/GameActorInfo.Product.111.rstbl.byml.zs` | 82,342 B | 8,363 | Gameplay actor parameters (`MaxLife`, `DefaultAffiliation`, `MainRigidBodyLayer`, `IsRespawn`, `IsAppearWithGlassTruth`, `IsDisappearWithGlassTruth`, `HorseStamina`, `HorseSpeedType`). |
| 3 | `RSDB/Challenge.Product.111.rstbl.byml.zs` | 8,146 B | 45 | Adventure log quests & steps (`Meet_DekuTree`, `Get_StoneOf*`, `DoorOfTime`, `SageOf*`, `Defeat_Ganon`, 14 minigames, 12 subevents). |
| 4 | `RSDB/DungeonParam.Product.111.rstbl.byml.zs` | 3,833 B | 24 | Dungeon room lists, Japanese debug room names, Navi hint steps, and `HintTimer` values. |
| 5 | `RSDB/EventPlayEnvSetting.Product.111.rstbl.byml.zs` | 333 B | 7 | Cutscene environmental preload policies (`IsDisablePreLoad`). |
| 6 | `RSDB/EventSetting.Product.111.rstbl.byml.zs` | 63,711 B | 2,380 | Event flowchart & timeline registry (`FlowchartFileName`, `TimelineFileName`, `EntryPointName`). |
| 7 | `RSDB/GameAnalyzedEventInfo.Product.111.rstbl.byml.zs` | 53,547 B | 2,379 | Pre-baked event analysis (`SubFlowList`, `BgmNameList`, `IsPlayerWarpFirstFrame`). |
| 8 | `RSDB/GameBancInfo.Product.111.rstbl.byml.zs` | 2,771 B | 80 | All 80 scene/banc areas, including child/adult split areas, dungeons, and 26 Dream World boss rush stages (`GohmaStage`, `DodongoStage`, `DarkLinkStage`, `DeadHandStage`, `BossRushIntervalRoom`). |
| 9 | `RSDB/GameEventBaseSetting.Product.111.rstbl.byml.zs` | 4,528 B | 200 | DCC/Maya camera and actor transforms (`MayaLocationParam`). |
| 10 | `RSDB/GameEventMetadata.Product.111.rstbl.byml.zs` | 3,293 B | 333 | Cutscene rendering pipeline format (`FinalFormat`). |
| 11 | `RSDB/GameSafetySetting.Product.111.rstbl.byml.zs` | 937 B | 28 | Arena confinement & restrictions (`NoEscapeRangeAreaName`, `IsDisableWarp`, `IsDisableSave`, `IsDisableTimeProgress`). |
| 12 | `RSDB/Location.Product.111.rstbl.byml.zs` | 819 B | 36 | World/dungeon map banner locations (`Category`, `DisplayType`, `HasDisplayTypeForAdult`). |
| 13 | `RSDB/LocatorData.Product.111.rstbl.byml.zs` | 29 B | 0 | Empty list `[]` in v1.1.1. |
| 14 | `RSDB/PouchActorInfo.Product.111.rstbl.byml.zs` | 8,057 B | 395 | Master inventory catalog (`PouchCategory`, `FixedMaxNum`, `BuyingPrice`, `SellingPrice`, `AdultEquipment`, `ChildEquipment`, `HitPointRecover`, `MPRecover`). |
| 15 | `RSDB/RumbleCall.Product.111.rstbl.byml.zs` | 2,170 B | 122 | HD rumble `.bnvib` table (`Name`, `BnvibFileName`, `Gain`, `Length`). |
| 16 | `RSDB/Tag.Product.111.rstbl.byml.zs` | 37,829 B | Dict | Inverted index mapping 13,047 actor paths across 167 tags (`TagList`, `PathList`, `BitTable`, `RankTable`). |
| 17 | `RSDB/TagDef.Product.111.rstbl.byml.zs` | 3,470 B | 168 | Tag hierarchy definitions (`FullTagId`, `ParentFullTagId`). |
| 18 | `RSDB/UIScreen.Product.111.rstbl.byml.zs` | 1,982 B | 62 | UI screen classes, `.blarc` layouts, sort priorities (`1000..11000`), and `LifetimeGroup` (`Resident`, `NoUnload`). |
| 19 | `RSDB/XLinkPropertyTable.Product.111.rstbl.byml.zs` | 12,761 B | 63 | Audio/effect XLink property schemas. |
| 20 | `RSDB/XLinkPropertyTableList.Product.111.rstbl.byml.zs` | 2,013 B | 61 | Composite XLink property table lists. |

### 5.2 Boss & Actor `MaxLife` (`RSDB/GameActorInfo`)

| Actor RowId | `MaxLife` | Collision Layer | Notes |
|---|---:|---|---|
| `Player_Adult` / `Player_Child` | `12` | `Player` | 3 starting hearts × 4 quarter-hearts |
| `Enemy_DungeonBoss_Gohma` | `21` | `Character` | Eggs: `1`, Larva: `2` |
| `Enemy_DungeonBoss_Dodongo` | `24` | `Character` | Regular Dodongo: `6`, Baby: `1` |
| `Enemy_DungeonBoss_Barinade` | `15` | `NoHit` | Jellyfish: `1` |
| `Enemy_DungeonBoss_PhantomGanon` | `42` | `Character` | |
| `Enemy_DungeonBoss_Volvagia` | `60` | `Character` | |
| `Enemy_DungeonBoss_Morpha` | `48` | `None` | Tentacles: `100` |
| `Enemy_DungeonBoss_BongoBongo` | `56` | `Character` | Hands: `100` |
| `Enemy_DungeonBoss_Twinrova` | `48` | `Object` | |
| `Enemy_DungeonBoss_Ganondorf` | `70` | `Character` | |
| `Enemy_DungeonBoss_Ganon` | `36` | `GroundObject` | `Enemy_DungeonBoss_Ganon_SecondHalfBattle`: `18` |
| `Enemy_MiddleBoss_DarkLink` | `12` | `Player` | Mirrors Link's base life |
| `Enemy_DeadHand` | `18` | `Character` | Hands: `3` |
| `Enemy_Stalfos` | `18` | `Character` | |

### 5.3 `MelodyScoreBook` Decoded Ocarina Note Hashes

`GameParameter/MelodyScoreBook/Default.game__ocarina__MelodyScoreBook.bgyml` (loaded at `[[0x84e8c7a8]+0x20]`, vtable `0x84ba31d0`) stores the 5 Ocarina pitches as MurmurHash3_32 values:
- **`D` (Low D)**: `0x63c5a706` (`1673550086`)
- **`F`**: `0x982b1906` (`2552959238`)
- **`A`**: `0x54dc0fce` (`1423767502`)
- **`B`**: `0xcca6528a` (`3433458314`)
- **`HighD`**: `0x3132c854` (`825411668`)

| Song Name | Song Hash | Decoded Note Sequence | `NoteNumForNavi` |
|---|---|---|---|
| Zelda's Lullaby | `None` (Default) | `[B, HighD, A, B, HighD, A]` | 3 |
| Epona's Song | `0x5e10fbd7` (`1578183671`, `EponaSong`) | `[HighD, B, A, HighD, B, A]` | 3 |
| Saria's Song | `0x663331af` (`1714634223`, `SariaSong`) | `[F, A, B, F, A, B]` | 3 |
| Sun's Song | `0xf00ef5db` (`4027509467`, `SunSong`) | `[A, F, HighD, A, F, HighD]` | 3 |
| Song of Time | `0x61592673` (`1633238835`, `TimeSong`) | `[A, D, F, A, D, F]` | 3 |
| Song of Storms | `0xe8fc0c6f` (`3908825807`, `StormSong`) | `[D, F, HighD, D, F, HighD]` | 3 |
| Minuet of Forest | `0xde5c36c2` (`3730579522`, `ForestMinuet`) | `[D, HighD, B, A, B, A]` | None |
| Bolero of Fire | `0x88c99ba2` (`2294896162`, `FireBolero`) | `[F, D, F, D, A, F, A, F]` | None |
| Serenade of Water | `0x9c1071e4` (`2618337060`, `WaterSerenade`) | `[D, F, A, A, B]` | None |
| Requiem of Spirit | `0xa79e721b` (`2812177227`, `SpiritRequiem`) | `[D, F, D, A, F, D]` | None |
| Nocturne of Shadow | `0xb7c3a8c0` (`3083053472`, `ShadowNocturne`) | `[B, A, A, D, B, A, F]` | None |
| Prelude of Light | `0xb55bfa82` (`3042703042`, `LightPrelude`) | `[HighD, A, HighD, A, B, HighD]` | None |

### 5.4 Other High-Value `GameParameter` Tables

- **`DropGlobalParam`** (`GameParameter/DropGlobalParam/Default.game__drop__DropGlobalParam.bgyml`):
  - `FoliageProbability: 8.0` (8% grass drop chance), `FoliageDropInterval: 120.0`.
  - `DropUnlockCondition`: gates drops behind progression flags (`Obj_MagicJar_Small` → `ScrubBusinessSeed_IsSellingMagicJar`, `Obj_ArrowBundle_*` → `ScrubBusinessSeed_IsSellingArrow`, `Obj_Bomb` → `ScrubBusinessSeed_IsSellingBomb`, `Obj_DekuNut` → `Get_StoneOfForest_IsAfter_GoInside_Exp`, `Obj_DekuStick` → `Sequence_IsChildhood`).
- **`HorseGlobalParam`** (`GameParameter/HorseGlobalParam/Default.game__horse__HorseGlobalParam.bgyml`):
  - 5 gear speed tiers (`HorseGearSpeeds`), peaking at Tier 5 (Epona): `[1.68, 5.55, 14.88, 22.14]` m/s; `JumpHeight` tiers `[1.58, 2.55, 3.80, 3.80, 4.20]` m; whistle call distance `MaxDistanceXZForCallDirect = 100.0` m.
- **`KnockBackParam`** (`GameParameter/KnockBackParam/Default.game__life__KnockBackParam.bgyml`):
  - `ExtraSmashRateLargeWeapon: 2.0`, `ExtraSmashRateSmallWeapon: 2.0`, `ExtraSmashRateThrustWeapon: 2.0`.
- **`EnemyGlobalParam`** (`GameParameter/EnemyGlobalParam/Default.game__enemy__EnemyGlobalParam.bgyml`):
  - `PetrifiedTimeLarge: 20.0`, `PetrifiedTimeMiddle: 10.0`, `PetrifiedTimeSmall: 5.0` (Ice Arrow freeze durations).
- **`WmGlobalParam`** (`GameParameter/WmGlobalParam/Default.game__wm__WmGlobalParam.bgyml`):
  - `SunriseHoure: 4`, `SunsetHoure: 18`, fishing prime windows (`05:15–06:15`, `17:30–18:30`), `RainFullWetTime: 30.0`, `FullDryTime: 40.0`.
- **Hookshot, Longshot, Boomerang & Bow Pack Parameters**:
  - `Pack/Actor/Weapon_Range_Hookshot.pack.zs` (`Component/HookshotParam/Weapon_Range_Hookshot.game__component__HookshotParam.bgyml`): `Range: 10.0`, `ArrowInitialSpeed: 0.25`.
  - `Pack/Actor/Weapon_Range_Longshot.pack.zs` (`Component/HookshotParam/Weapon_Range_Longshot.game__component__HookshotParam.bgyml`): `Range: 20.0`, `ArrowInitialSpeed: 0.425`.
  - `Pack/Actor/Shootable_Hook.pack.zs` & `Shootable_HookLong.pack.zs` (`Component/ShootableParam/*.game__component__ShootableParam.bgyml`): `HookshotMaxSpeed: 0.75`, `HookshotReturnSpeedMps: 100.0` (Short) / `125.0` (Longshot), `HookshotLiftReturnSpeedMps: 22.5`, `HookshotChaseRateShootSpeed: 0.5`.
  - `Pack/Actor/Weapon_Boomerang.pack.zs` (`GameParameter/Boomerang/Item_Boomerang.game__player__Boomerang.bgyml`): `Range: 10.0`, `ExtendRange: 13.0`, `MoveSpeed: 10.0`, `RotateSpeed: 45.0`.
  - `Pack/Actor/Weapon_Range_Bow.pack.zs` (`Component/BowParam/Weapon_Range_Bow.game__component__BowParam.bgyml`): `Range: 20.0`, `ArrowInitialSpeed: 1.875`, `BaseAttack: 2`, `ReloadTime: 0.2`.
- **Inventory & Consumable Capacities (`RSDB/PouchActorInfo.Product.111.rstbl.byml.zs`)**:
  - **Quivers**: `Item_Quiver_30` (`FixedMaxNum: 30`), `Item_Quiver_40` (`40`), `Item_Quiver_50` (`50`), `Item_ArrowNormal` (`FixedMaxNum: 99`).
  - **Bomb Bags**: `Item_BombBag_20` (`FixedMaxNum: 20`), `Item_BombBag_30` (`30`), `Item_BombBag_40` (`40`), `Item_Bomb` (`FixedMaxNum: 99`), `Item_Bombchu` (`FixedMaxNum: 50`).
  - **Bullet Bags**: `Item_BulletBag_30` (`FixedMaxNum: 30`), `Item_BulletBag_40` (`40`), `Item_BulletBag_50` (`50`), `Item_DekuSeed` (`FixedMaxNum: 99`).
  - **Deku Sticks & Nuts**: `Item_DekuStickUpgrade_20` (`20`), `Item_DekuStickUpgrade_30` (`30`), `Item_DekuNutUpgrade_30` (`30`), `Item_DekuNutUpgrade_40` (`40`).
  - **Infinite Ammo & Consumables IPS32 Patch**:
    1. `0x833c4fc8` (file offset `0x033a4fc8`, IPS32 `0x033a50c8`, inside `POUCH_SUB_CONTENT` `f_833c4fa0`): replace `mov w22, w2` (`F6 03 02 2A`) with `mov w22, wzr` (`F6 03 1F 2A`) so all pouch deductions subtract `0`.
    2. `0x82e1f710` (file offset `0x02dff710`, IPS32 `0x02dff810`, inside `Bow::consumeOnHandArrow` `f_82e1f2d0`): replace `sub w8, w8, #1` (`08 05 00 51`) with `nop` (`1F 20 03 D5`) so the bow's live arrow counter never decrements.
- **Weapon Durability, Spin Attack & Mirror Shield Parameters**:
  - **Sword Stats (`BaseAttack` / `Range` / `MaxLife`)**:
    - `Weapon_Sword_Kokiri`: `BaseAttack: 1`, `Range: 0.9`, Infinite durability.
    - `Weapon_Sword_Master`: `BaseAttack: 2`, `Range: 1.6`, `GuardBreakPower: 40`, Infinite durability.
    - `Weapon_Sword_Biggoron`: `BaseAttack: 4`, `Range: 2.2`, Infinite durability.
    - `Weapon_Sword_Giant` (Giant's Knife): `BaseAttack: 4`, `Range: 2.2`, **`MaxLife: 8`** (breaks after 8 hits into `Weapon_Sword_BrokenGiant` with `BaseAttack: 1`, `Range: 0.57`).
    - `Weapon_DekuStick`: `BaseAttack: 2`, `Range: 1.8`, **`MaxLife: 1`**.
  - **Spin Attack Charge Time**: `PlayerGameParam.ChargeTimeLevel2to3` (`+0x178` in `PlayerGameParam`, default `90` frames = `1.5` seconds at 60 FPS).
  - **Mirror Shield (`GameParameter/MirrorShieldParam/Weapon_Shield_Mirror.game__player__MirrorShieldParam.bgyml`)**:
    - `AbsorbBeamHitMaxPowerTime: 82` frames, `AbsorbBeamPrepareTime: 60` frames, `AbsorbBeamShootTime: 600` frames (`10.0` seconds).
- **Fishing Pond Parameters**:
  - `Animal_Fish_Loach` (Hylian Loach, `Component/FishParam/Animal_Fish_Loach.game__component__FishParam.bgyml`): `FishSizeCMMin: 60`, `FishSizeCMMax: 99`.
  - `Weapon_Lure` (`BuoyancyDensity: 0.5`) vs. `Weapon_SinkingLure` (`BuoyancyDensity: 1.05`).
- **Shop Patches ("Never Sold Out" & "Free Shop Items")**:
  - **Never Sold Out**: At `0x80bb8844` (file offset `0x0b98844`, IPS32 `0x0b98944`, inside `QueryShopItemIsSoldOut::execute` `f_80bb87a0`), replace `orr w20, w8, w0` (`14 01 00 2A`) with `mov w20, wzr` (`F4 03 1F 2A`).
  - **Free Shop Items (Can Afford Anything with 0 Rupees)**: At `0x80a87540` (file offset `0x0a67540`, IPS32 `0x0a67640`, `Pouch_CanAffordRupees` `f_80a87540`), replace prologue with `mov w0, #1; ret` (`20 00 80 52 C0 03 5F D6`).


