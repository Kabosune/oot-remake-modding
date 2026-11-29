# Structures (build E0F3CCFA)

Offsets in hex. Types: f32 = float, f64 = double. Units look like metres (Hookshot's free camera
moves 8 units/s and its flight 4 units/s, and both feel right in game).

## Camera view (vtable `0x84c18a88`)

Written by `f_804e48c0` every frame.

| Offset | Type | Field |
|---|---|---|
| `+0x00` | ptr | vtable |
| `+0x08` | f32[3][4] | view matrix, row-major. Row 0 = right, row 1 = up, row 2 = **back** (the camera looks along −row 2). Column 3 = `−(row · eye)`. |
| `+0x38` | f32[3] | eye (float copy) |
| `+0x44` | f32[3] | target (float copy) |
| `+0x50` | f32[3] | up, normalised |
| `+0x60` | f64[3] | eye |
| `+0x78` | f64[3] | target (look-at point) |

Only the matrix needs changing to move what you see. Hookshot's free camera and First Person both
do just that.

## Camera manager

```
mgr     = [[0x84ca6bc0]]
count   = u32 [mgr + 0x20]        (0: no cameras)
cameras = [mgr + 0x28]
camera0 = [cameras + 0]
view    = [camera0 + 0x78]        the gameplay view
```

`f_804e48c0` runs for other views too (menus, previews), so compare against this one.

## Physics actor (vtable `0x84b45e18`)

The object `f_82c415e0` moves.

| Offset | Type | Field |
|---|---|---|
| `+0x20` | `char*` | actor name (`"Player"`, `"Npc_Kokiri_Mido_Child"`; sloperinaGZ) |
| `+0x268` | s32 | component count (`0x80..0x8e`) |
| `+0x270` | `Component**` | component pointer array (`slot = offset / 8`; see table below) |
| `+0x31c` | f32[3] | position |
| `+0x328` | f32[3][4] | rotation rows, 0xc apart (yaw = `atan2(+0x330, +0x348)`) |

### Actor component slots (`[actor + 0x270] + offset`)

| Offset | Slot | Component | Getter / Verified via |
|---|---:|---|---|
| `+0x000` | 0 | `BlackboardComponent` | `ExecuteBlackboardSetBool` (`0x801a1440`) |
| `+0x008` | 1 | `ActorPositionCalculator` (LookPos/LockOn) | `f_82c4162c` |
| `+0x010` | 2 | `DestructionComponent` | `ExecuteControlDestuctionModel` (`0x82687de0`) |
| `+0x018` | 3 | `ModelBindComponent` | `OneShotModelBindSetModelBind` (`0x829108c0`) |
| `+0x040` | 8 | `ASComponent` (Action Sequencer) | `f_829c1790` (`QueryASHasComponent`) |
| `+0x050` | 10 | `PhysicsComponent` (holder chain) | `f_80857620`, `f_82c41658` |
| `+0x060` | 12 | `SLinkComponent` (Sound Link) | `ExecuteBgmShop` (`0x80fbad30`) |
| `+0x068` | 13 | `ELinkComponent` (Effect Link) | `ExecuteCameraEffectControl` (`0x80e3abd0`) |
| `+0x088` | 17 | `EventMemberComponent` | `OneShotEventMemberRequestEventBase` (`0x828f44f0`) |
| `+0x098` | 19 | `BeforehandLoadEventComponent` | `OneShotBeforehandLoadEventRequestRegister` (`0x828daec0`) |
| `+0x0b0` | 22 | `LODComponent` | `ExecuteGameBalanceAllowModelOnlyLOD` (`0x826ff720`) |
| `+0x110` | 34 | `ActorHolderComponent` | `ExecuteCreateAndPlacementButterflies` (`0x8268ea90`) |
| `+0x118` | 35 | `LogicBlackboardComponent` | `ExecuteLogicSetInt` (`0x80a46fa0`) |
| `+0x138` | 39 | `AIScheduleComponent` | `ExecuteAIScheduleControlASStart` (`0x80aedb50`) |
| `+0x140` | 40 | `AnimeDrivenMoveComponent` | `ExecuteAnimeDrivenMoveAddLinearVelocityCalcVelocity` (`0x82647850`) |
| `+0x150` | 42 | `ArmorComponent` | `f_829ce620` (`QueryActorIsArmor`) |
| `+0x158` | 43 | `AttentionReceiverComponent` | `ExecuteAttentionReceiverReserveDoActionMessage` (`0x80f8a460`) |
| `+0x160` | 44 | `AttentionSenderComponent` | `f_80853bf0` (`QueryAttentionSenderHasComponent`) |
| `+0x188` | 49 | `BSAComponent` (Brain Sequence Action) | `f_829dc100` (`QueryBSAHasComponent`) |
| `+0x198` | 51 | `ChemicalComponent` | `OneShotChemicalRequestExtinguish` (`0x828dfbe0`) |
| `+0x1b0` | 54 | `ConditionComponent` (BadCondition) | `QueryIsBadCondition` (`0x82a49ec0`) |
| `+0x1c0` | 56 | `DeathComponent` | `f_808541d0` (`QueryDeathIsDead`) |
| `+0x1c8` | 57 | `DropComponent` | `f_82a06c70` (`QueryDropHasComponent`) |
| `+0x1d8` | 59 | `EquipmentComponent` | `QueryEquipmentGetCurrentEquipState` (`0x82a0e8e0`) |
| `+0x1f0` | 62 | `EmotionComponent` | `f_80853cb0` (`QueryEmotionHasComponent`) |
| `+0x1f8` | 63 | `EquipmentPlayerComponent` | `f_80853d10` (`QueryEquipmentPlayerIsOnSubActionStatus`) |
| `+0x200` | 64 | `EquipmentUserComponent` | `f_80817690` (`QueryEquipmentUserHasComponent`) |
| `+0x228` | 69 | `SlopeFittingComponent` | `f_82c41680` |
| `+0x248` | 73 | `GameBalanceClientComponent` | `QueryGameBalanceClientHasMeleeBattlePermission` (`0x82a1fe00`) |
| `+0x260` | 76 | `ModelComponent` | `OneShotSetModelVisible` (`0x82959ea0`) |
| `+0x270` | 78 | `ReactionComponent` | `OneShotReactionControllerDeactivate` (`0x829383e0`) |
| `+0x280` | 80 | `GeneralCounterComponent` | `ExecuteGeneralCounterComponent` (`0x80c48490`) |
| `+0x2a0` | 84 | `HorseComponent` | `f_82c4178c` (`ExecuteHorseManeSync`) |
| `+0x2b8` | 87 | `LifeComponent` (vtable `0x84b6c460`) | `f_80853e00` (`QueryLifeHasComponent`) |
| `+0x2c0` | 88 | `LiftableComponent` | `f_82a6a600` (`QueryLiftableIsBindState`) |
| `+0x2c8` | 89 | `LifterComponent` | `f_82a6bb80` (`QueryLifterIsStateBindWithLiftable`) |
| `+0x2d8` | 91 | `LookIKComponent` | `OneShotLookIKChangeCurrentParamVariationByName` (`0x80787c90`) |
| `+0x2e8` | 93 | `MemoryComponent` | `f_82c449c0` (`QueryMemoryHasComponent`) |
| `+0x2f0` | 94 | `PathFindingComponent` | `f_82c449e0` |
| `+0x300` | 96 | `NavMeshObjectComponent` | `f_82c44a00` (`QueryNavMeshObjectHasComponent`) |
| `+0x308` | 97 | `NestComponent` | `f_82c44a20` (`QueryNestIsOutsideOfTerritory`) |
| `+0x320` | 100 | `MovementComponent` | `f_82c44a60` |
| `+0x328` | 101 | `PerceptionEmitterComponent` | `f_82c44a80` (`ExecutePerceptionSetInterestEmitType`) |
| `+0x330` | 102 | `PerceptionReceiverComponent` | `ExecutePerceptionRequestTrackPerceiveData` (`0x80c902d0`) |
| `+0x338` | 103 | `PerimeterDetectorComponent` | `QueryPerimeterDetectorHit` (`0x82a8a450`) |
| `+0x340` | 104 | `PersonalityComponent` | `QueryPersonalityGetIsSoldier` (`0x80bd7230`) |
| `+0x358` | 107 | `PlayerComponent` | `f_82c41628`, `f_804d6db0` |
| `+0x360` | 108 | `PlayerCameraComponent` | `ExecutePlayerCameraEventSwitcher` (`0x827ca8d0`) |
| `+0x378` | 111 | `PosVibrateCheckerComponent` | `f_82c44ac0` |
| `+0x380` | 112 | `PouchContentComponent` | `QueryPouchContentGetSpecialDeal` (`0x82ae9980`) |
| `+0x388` | 113 | `QuadrupedComponent` | `f_82c41828` (`ExecuteHorseFindSafePos`) |
| `+0x390` | 114 | `RagdollReactionController` | `f_82c44ae0` (`QueryRagdollReactionHasComponent`) |
| `+0x3a0` | 116 | `RidableComponent` | `f_82af2980` (`QueryRidableHasComponent`) |
| `+0x3a8` | 117 | `RiderComponent` | `f_82c44b20` (`ExecuteEventPlayerHorseGetOff`) |
| `+0x3b8` | 119 | `SensorHitComponent` | `f_82c44b40` |
| `+0x3c8` | 121 | `ShieldComponent` | `f_82c44b60` (`QueryShieldEquipedByPlayerChild`) |
| `+0x3d0` | 122 | `ShootableComponent` | `f_82a43f30` (`QueryShootableGetState`) |
| `+0x3d8` | 123 | `ShooterComponent` | `ExecuteBeamDevice` (`0x8265cd70`) |
| `+0x3e0` | 124 | `ShopComponent` | `QueryGetSelectItemStockNum` (`0x82a3d470`) |
| `+0x3f8` | 127 | `SoundFootStepComponent` | `OneShotSoundChangeForbidEmitFootStep` (`0x82966950`) |
| `+0x408` | 129 | `SweepOutComponent` | `f_80853c50` (`QuerySweepOutHasComponent`) |
| `+0x418` | 131 | `EnemyCoopComponent` / `TargetComponent` | `f_808544d0` |
| `+0x438` | 135 | `VoiceComponent` | `OneShotSoundChangeAllowActionTriggerVoiceOnDialog` (`0x829660e0`) |
| `+0x440` | 136 | `VolumeStatsComponent` | `QueryIsDungeonRoomCheck` (`0x82a4d160`) |

Finding Link:

```
movement = [[actor + 0x270] + 0x320]
[movement + 0x18] == actor
player   = movement - 0x1d50       vtable 0x84b6c460
res      = [player + 0x10]
res + 0x58 == "Player\0"
```

Model component (found through `OneShotSetModelVisible`'s execute, `0x82959ea0`):

```
model = [[actor + 0x270] + 0x260]
u8  model + 0xe5     visible (1) / hidden (0)
u32 model + 0x120    change flags; set bit 0x800 after writing +0xe5 so the model picks it up
```

The game's script commands are classes: a type-info singleton, a param binder (vtable slot 28)
and an execute (slot 39), with the name string returned by slot 19. Comparing two commands'
vtables shows which slots are theirs.

## Player-type actor (vtable `0x84b6c460`)

sloperinaGZ reads this vtable as the generic Life component, `[[actor+0x270]+0x2b8]`, which enemies
have too (see [sloperina-findings.md](sloperina-findings.md#objects)). The offsets below agree either way.

| Offset | Type | Field |
|---|---|---|
| `+0x10` | ptr | resource record (name at `+0x58`) |
| `+0x1c10` | ptr | life storage, life at `[+0x1c10] + 8` (Hookshot) |
| `+0x1d50` | | movement component (embedded) |

## Controller state (`NpadCommonState`, 0x28 bytes)

| Offset | Type | Field |
|---|---|---|
| `+0x00` | s64 | sampling number |
| `+0x08` | u64 | buttons: bit 0 A, 1 B, 2 X, 3 Y, 4 L3, 5 R3, 6 L, 7 R, 8 ZL, 9 ZR, 10 +, 11 −, 12–15 D-pad left/up/right/down |
| `+0x10` | s32[2] | left stick |
| `+0x18` | s32[2] | right stick |
| `+0x20` | u32 | attributes (bit 0 connected) |

`GetNpadStates(states, count, &id)` fills up to `count` states, newest first (the nn::hid
convention; FPV Drone relies on entry 0 being the latest), and returns how many it wrote. The game
asks for 16 and keeps them in its per-controller records (see `f_834893d0` in the address map).

Npad IDs: `0` = player 1, `0x20` = handheld. Lichii's default Pro Controller is FullKey on player 1.

## Keyboard state (`nn::hid::KeyboardState`)

| Offset | Type | Field |
|---|---|---|
| `+0x00` | s64 | sampling number |
| `+0x08` | u32 | modifiers |
| `+0x0c` | u32 | attributes |
| `+0x10` | u64[4] | keys, one bit per USB HID usage (`,` = 0x36, `.` = 0x37, `/` = 0x38) |

In Lichii / Eden the game only sees the PC keyboard when keyboard emulation is on
(`keyboard_enabled=true` in `qt-config.ini`, or Controls → Advanced → Keyboard).

> *Sections below mapped via AArch64 disassembly & RomFS inspection (Gemini).*

## `PlayerGameParam` (vtable `0x84b8d200`)

Loaded from `Player/PlayerGameParam/Player.game__player__PlayerGameParam.bgyml` (hash `0x6b7e094a`).
Each parameter has a value field and a 1-byte override flag (bit 0 = overridden in child BGYML, else inherits from `$parent`):

| Offset | Flag Byte | Type | Field | Getter |
|---|---|---|---|---|
| `+0x2a0` | `+0x561` | f32 | `GroundSpeedScale` (default `1.0`) | `f_80953d80` |
| `+0x310` | `+0x626` | f32 | `HoverBootsMoveSpeed` | `f_80ea8c10` |
| `+0x330` | `+0x562` | f32 | `JumpGravityScale` (default `0.55`) | `f_80e3f0a0` |
| `+0x334` | `+0x563` | f32 | `JumpHeight` (default `0.7`) | `f_80e47200` |
| `+0x350` | `+0x60c` | f32 | `LockOnRollingMaxSpeed` (default `6.75`) | `f_80e46d00` |
| `+0x3e8` | `+0x609` | f32 | `RollingMaxSpeed` (default `6.75`, child `5.625`) | `f_80e46ca0` |
| `+0x3ec` | `+0x60a` | f32 | `RollingMaxSpeedHeavy` (default `3.375`) | `f_80e3f540` |
| `+0x3f0` | `+0x60b` | f32 | `RollingMaxSpeedHover` | `f_80e48da0` |
| `+0x4bc` | `+0x5bf` | f32 | `SwimDashHeavySpeedMps` | `f_80e3e470` |
| `+0x4c4` | `+0x5be` | f32 | `SwimDashSpeedMps` (default `5.0`) | `f_80e47d60` |

## Scene (`[[0x84eb7648] + 0x1f0]`) and Scene Components (`[scene + 0x58]`)

`u32 [scene + 0x50]` holds the component count; `[scene + 0x58]` is an array of `SceneComponent*` indexed by ID (`f_8007fd90(sceneMgr, index)`):

| Index | Array Offset | Component | Vtable | Notes / Key Fields |
|---:|---|---|---|---|
| 8 | `+0x40` | `LocationMgr` | GOT `0x84ca0f88` | getter `f_809d64d0` |
| 9 | `+0x48` | `NavMeshMgr` | GOT `0x84ca0128` | getter `f_82b3f030` |
| 10 | `+0x50` | `StaticCompoundBodyMgr` | GOT `0x84ca0118` | getter `f_809d5f90` |
| 12 | `+0x60` | `AutoSaveMgr` | GOT `0x84c9e158` | getter `f_832aa5e0` |
| 17 | `+0x88` | `OwnedHorseMgr` | GOT `0x84c9f520` | getter `f_8102dcd0` |
| 19 | `+0x98` | `TimerMgr` | GOT `0x84ca0f68` | getter `f_80bebf30` |
| 22 | `+0xb0` | `WarpMgr` (`0xd0` B) | `0x84bc2248` | getter `f_828347e0`; `+0xac` `s32 forbidWarpCount` (`f_832d0540` / `f_832d0570`) |
| 28 | `+0xe0` | `GameSafetyMgr` | GOT `0x84c9e2a0` | getter `f_832d0cc0` |
| 31 | `+0xf8` | `DungeonMgr` (`0x23d0` B) | `0x84bc0d00` | getter `f_80b4afc0`; `+0x9bc` bit 0 map, bit 1 boss key, `+0x9bd` bit 0 compass, `+0x9c0` small keys |
| 32 | `+0x100` | `OcarinaMgr` (`0x27680` B) | `0x84bc1978` | getter `f_806aac40`; `+0x288` bit 0 `bIsPlayingAutoNow` |
| 33 | `+0x108` | `OcarinaCreationMgr` | GOT `0x84ca0f78` | `f_8007fd90(mgr, 33)` |
| 34 | `+0x110` | `NaviMgr` (`0x17d48` B) | `0x84bc16e0` | Link cache: rot `+0x894`, feet `+0x8b8`, vel `+0x8dc`, speed `+0xad8` |
| 35 | `+0x118` | `AutoPlacementMgr` | GOT `0x84c9e290` | getter `f_80b4b7b0`; `RequestDisappearAll` `f_828d7ba0`, `RequestSunSongNight` `f_828d7e20` |
| 36 | `+0x120` | `NpcMgr` | GOT `0x84ca0ac8` | getter `f_82958670` |

## `WorldMgr`, `TimeMgr` & `TimeData`

### `WorldMgr` (`*0x84e9eab0`, GOT `0x84c9e898`, vtable `0x84c13bd8`, size `0x40d8`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x000` | void* | vtable (`0x84c13bd8`) | |
| `+0x028` | u8 | `initState` | |
| `+0x558` | `TimeMgr*[4]` | `timeMgrs[0..3]` | `0`=Adult, `1`=Child, `2`=Event, `3`=Title |
| `+0x578` | `TimeMgr*` | `activeTimeMgr` | Switched via `f_81216060(worldMgr, idx)` |
| `+0x670` | `EnvironmentMgr*` | `envMgr` | |
| `+0x678` | `LightMgr*` | `lightMgr` | |
| `+0x688` | `SkyMgr*` | `skyMgr` | |
| `+0x698` | `DofMgr*` | `dofMgr` | |
| `+0x6a0` | `WeatherMgr*` | `weatherMgr` | |
| `+0xde8` | `WeatherBank[2]` | `weatherBanks` | `0x11a0` bytes each (double-buffered) |
| `+0x3128` | u32 | `activeWeatherBankIndex` | `0` or `1` |
| `+0x40c0` | u8 | `timelineUpdateFlags` | |

### `TimeMgr` (`[worldMgr + 0x578]`, vtable `0x84c123a0`, size `0x1360`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x000` | void* | vtable (`0x84c123a0`) | `slot6` `getCurrentTime` (`f_802c8de0`), `slot7` `isPaused` (`f_8006cd50`), `slot8` `isOnDayChange` (`f_83443fa0`), `slot27` `getTimeSpeed` (`f_83444070`), `slot28` `getWarpTimeSpeed` (`f_83444080`), `slot29` `getSkyInterp` (`f_803b56d0`), `slot30` `getWeather` (`f_803d9650`) |
| `+0x6c0` | f32 | `timeSpeed` | Multiplier on time progression |
| `+0x6c8` | f32 | `warpTimeSpeed` | Sun's Song / warp transition speed |
| `+0x6cc` | f32 | `skyInterpolationFactor` | `0.0 .. 1.0` |
| `+0xd48` | `TimeData*` | `timeData` | Pointer to `game::wm::TimeData` |

### `game::wm::TimeData` (`[[worldMgr + 0x578] + 0xd48]`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x08` | u8 | `isInitialized` | |
| `+0x09` | u8 | `transitionFlags` | Bit 1 (`0x02`): timeline transition active (`getCurrentTime` reads `+0x58` instead of `+0x28`) |
| `+0x0c` | u64 | `totalTicks` | Cumulative tick counter |
| `+0x28` | u32 | `currentTimeSeconds` | Seconds of day (`0 .. 86400`; `06:00` = `21600`, `12:00` = `43200`, `18:00` = `64800`) |
| `+0x38` | u32 | `dayChangeCounter` | Non-zero on day rollover frame (`isOnDayChange`) |
| `+0x40` | u32 | `isTimePaused` | `0` = running, `1` = frozen (`isPaused`) |
| `+0x48` | u32 | `targetTimeSeconds` | Target time for transitions |
| `+0x58` | u32 | `transitionTimeSeconds` | Active time during timeline warp |
| `+0x68` | u32 | `thresholdSeconds` | Default `43200` (`0xA8C0`, noon) |

## `StaticCompoundBodyMgr` & `BancLoad` Placed Actor Struct

### `StaticCompoundBodyMgr` (Scene Component 10, `[[scene+0x58]+0x50]`, vtable `0x84bc1fe8`, size `0x4440`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x000` | void* | vtable (`0x84bc1fe8`) | `slot6` `0x80715ae0` streaming update, `slot18` `0x832cbf70` heap init |
| `+0x01c` | f32 | `gridMinX` | World X origin of 8×8 streaming grid |
| `+0x020` | f32 | `gridMinZ` | World Z origin of 8×8 streaming grid |
| `+0x024` | s32 | `unitWidthX` | Grid cell width |
| `+0x028` | s32 | `unitHeightZ` | Grid cell depth |
| `+0x02c` | s32 | `cellCountX` | `8` |
| `+0x030` | s32 | `cellCountZ` | `8` |
| `+0x7a0` | `GridCell[64]` | `cells` | `0xf0` bytes per cell (`+0x7a0 .. +0x43a0`); `.bphsc` loaded via `f_807131f0` |
| `+0x4438` | `sead::Heap*` | `compoundBodyHeap` | `2 MB` (`0x200000` B) dedicated physics heap |

### `PlacedActorInfo` (`0x78` bytes, filled by `f_83b12ea0` during `BancLoad` `f_80c1ba50`)

| Offset | Type | Field | BYML Key |
|---|---|---|---|
| `+0x00` | f32[3] | `translate` | `"Translate"` (default `0, 0, 0`) |
| `+0x0c` | f32[3] | `rotate` | `"Rotate"` (radians, default `0, 0, 0`) |
| `+0x18` | f32[3] | `scale` | `"Scale"` (default `1, 1, 1`) |
| `+0x28` | const char* | `gyaml` | `"Gyaml"` (actor template name) |
| `+0x30` | const char* | `name` | `"Name"` (instance name) |
| `+0x38` | u64 | `hash` | `"Hash"` (mandatory 64-bit entity ID) |
| `+0x40` | u32 | `srtHash` | `"SRTHash"` |
| `+0x48` | u64 | `groupGuid` | `"GroupGUID"` |
| `+0x50` | BymlNode | `dynamicNode` | `"Dynamic"` (`0x10`-byte node handle) |
| `+0x60` | BymlNode | `phiveNode` | `"Phive"` (`0x10`-byte node handle, contains `"Placement"`) |
| `+0x70` | u32 | `flags` | Bit 0: `"Bakeable"` |

## `PlayerComponent` & `EquipmentPlayerComponent`

### `PlayerComponent` (`[[actor+0x270]+0x358]`, slot 107, getter `f_80964e50`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x7e8` | s32 | `equippedBoots` | `0`=Kokiri, `1`=Heavy (Iron), `2`=Hover (set in `ExecutePlayerBootsChange` `f_827b88b0`) |
| `+0x7f0` | s32 | `activePhysicsBoots` | Synced with `+0x7e8` |
| `+0x804` | s32 | `activeSpell` | `0`=Din's Fire, `1`=Farore's Wind, `5`=Nayru's Love |
| `+0xe4c` | u32 | `physicsBootsFlags` | Heavy sets `0x40400000` (bits 22, 30); Hover sets `0x00200000` (bit 21); Kokiri masks `& 0xbf9fffff` |
| `+0x1bbc` | s32 | `currentMP` | Getter `f_804d7b10`; backed by GameData `PlayerStatus` (`0x060890b0`) members `MP` (`0xcbca2f4d`) and `MPMax` (`0x39e8a20d`, `48` or `96`) |

### `EquipmentPlayerComponent` (`[[actor+0x270]+0x1f8]`, slot 63, getter `f_80853d70`; also at `[pouchMgr+0x470]`)

Equipment slots sit at `[comp + 0xe0 + slotIndex * 0x18]` (helper `f_810cceb0`, synced by `PouchMgr::SyncEquipment` `f_80f401b0` → `EquipmentMgr::CreateOrApplySlot` `f_82e16c80`):

| Slot Index | Array Offset | Equipment Category | GameData Enum Hash |
|---:|---|---|---|
| 0 | `+0x0e0` | Weapon (Sword) | `0xb6f13a1d` |
| 6 | `+0x170` | Shield | `0x820a7ea3` |
| 7 | `+0x188` | Armor (Tunic) | `0xb5f9aac7` |
| 8 | `+0x1a0` | Boots | `0x6aa85ab3` |
| 9 | `+0x1b8` | HeadArmor | `0x300d8e63` |
| 10 | `+0x1d0` | HandArmor (Gauntlets/Bracelet) | `0xdc514451` |
| 16 | `+0x260` | Ocarina | `0x527936b8` |

## `OcarinaMgr` (Scene Component 32, `[[scene+0x58]+0x100]`, vtable `0x84bc1978`, size `0x27680`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x000` | void* | vtable (`0x84bc1978`) | Constructor `f_80e9c570` |
| `+0x040` | `StringInfo[19]` | `chromaticNoteSoundNames` | `"Ocarina_LowB"` (`0`) .. `"Ocarina_HighF"` (`18`) (`+0x040 .. +0x0d0`) |
| `+0x0e0` | u32[13] | `songGameDataHashes` | Unlock flag hashes for all 13 melodies (`+0x0e0 .. +0x110`) |
| `+0x138` | u32[8] | `circularNoteBuffer` | Raw ring buffer of played notes |
| `+0x158` | u32[8] | `inputScoreComparisonBuffer` | Linearized note buffer compared against `MelodyScoreBook` in `f_832b7bd8` |
| `+0x220` | s32 | `lastMelodyType` | |
| `+0x224` | s32 | `currentMelodyId` | Matched song ID (`0..12`, `-1` if none) |
| `+0x23c` | s32 | `lastSingleNote` | Checked by `OcarinaMgr::IsPlayedNote` (`f_832b8c90`) |
| `+0x258` | u32 | `circularBufferCount` | |
| `+0x25c` | u32 | `comparisonBufferCount` | |
| `+0x264` | u8[13] | `bSongUnlocked` | Cached unlock flags (`+0x264 .. +0x270`) |
| `+0x271` | u8 | `bDisableInput` | |
| `+0x273` | u8 | `bIsPlayingActive` | |
| `+0x288` | u8 | `autoPlayFlags` | Bit 0: `bIsPlayingAutoNow` |
| `+0x478` | u32[8] | `scarecrowCustomSongNotes` | 8 custom notes (`32` B), saved via `f_832b8d00` |

## Dynamic Actor Spawning: `ActorMgr`, `ActorPlacementMgr` & `ActorSpawnParam`

### `ActorMgr` (`*0x84eb0d90`, GOT `0x84c9dc40`, vtable `0x84b38d10`, size `0x470`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x000` | void* | vtable (`0x84b38d10`) | Destructor `f_83acf400` |
| `+0x2b0` | `Actor**` | `ringBuffer` | Circular buffer pointer |
| `+0x2b8` | u32 | `ringCapacity` | |
| `+0x2bc` | u32 | `ringWriteIndex` | |
| `+0x2c0` | u32 | `ringActiveCount` | |
| `+0x3c8` | `nn::os::MutexType` | `mutex` | Primary actor registry mutex (locked in `f_8038fbd0`) |
| `+0x3e8` | `ActorLinkList` | `list1` | Intrusive actor list head 1 |
| `+0x410` | `ActorLinkList` | `list2` | Intrusive actor list head 2 |
| `+0x428` | `ActorLinkList` | `list3` | Intrusive actor list head 3 |
| `+0x450` | u32 | `specialActorId` | Player/Navi ID |
| `+0x468` | void* | `liveActorTreeRoot` | Red-Black tree root of active actors |

### `PlayerMgr` (`*0x84e9cfa8`, GOT `0x84c9e2a8`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x590` | f32[3] | `playerPos` | Link's world position (read by `SeqGetPlayerPos` `f_8330d7a0`) |
| `+0x5c0` | u8 | `isAdult` | `0` = Child Link, `1` = Adult Link |

### `ActorSpawnParam` (`0xA0` / 160 bytes, passed as `x2` to `ActorPlacementMgr::RequestSpawn` `f_80392a70`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x00` | f32[3] | `pos` | World spawn position (`x, y, z`) |
| `+0x0c` | f32[3][3] | `rot` | 3×3 rotation matrix (`36` B; default identity from `0x83f04f9c`) |
| `+0x30` | f32[3] | `scale` | Initial scale (default `(1.0, 1.0, 1.0)` from `0x83f05008`) |
| `+0x3c` | const void* | `unkConstants` | Pointer to zero constants at `0x83f04f8c` |
| `+0x48` | u8 | `isSleep` | `0` = wake immediately, `1` = spawn asleep |
| `+0x60` | void* | `overwriteParam` | Optional override parameter pointer (`NULL`) |
| `+0x98` | u8 | `hasTransform` | Set to `1` to apply `pos`, `rot`, and `scale` |

### `ActorSpawnRequest` (`*ppOutReq` from `f_80392a70`, finalized via `f_8038fbd0(req, 1, NULL)`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x00` | u16 | `status` | `3` = ready to finalize into live `Actor*` |
| `+0x08` | `Actor*` | `actor` | Instantiated actor pointer |
| `+0x10` | `nn::os::MutexType` | `mutex` | Request lock |

## `UIScreenManager`, `UIPlayerStatusScreen` & `MessageDialogScreen`

### `UIScreenManager` (`*0x84ea4518`, GOT `0x84c9e098`)

Active screens are retrieved via `UIScreenMgr::GetScreenByHash(uiMgr, hash)` (`f_80857240`), where `hash` is the MurmurHash3_32 (seed `0`) of the `RSDB/UIScreen` name:

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x00` | void* | vtable | |
| `+0x08` | u32 | `screenCount` | |
| `+0x10` | `UIScreen**` | `screenArray` | Indexed by hash lookup result |
| `+0x48` | void* | `hashToScreenMap` | Maps screen MurmurHash3_32 → index in `screenArray` |

### `UIScreenBase` (`0x2b0` bytes, base class of all UI screens)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x000` | void* | vtable | `slot5` (`+0x28`) `openScreen`, `slot6` (`+0x30`) `closeScreen`, `slot9` (`+0x48`) `getClassName`, `slot98` (`+0x310`) `refreshContents` |
| `+0x028` | `eui::Pane*` | `layoutRootPane` | |
| `+0x170` | u32 | `drawUnitId` | |
| `+0x198` | void* | `inputComponent` | |
| `+0x1a5` | s8 | `state` | |
| `+0x1a6` | u8 | `openFlag` | `1` = open, `0` = closed |
| `+0x1a8` | u8 | `isVisible` | `1` = visible, `0` = hidden (written by `OneShotSetScreenVisible` `f_8295d220`) |

### `UIPlayerStatusScreen` (`PlayerStatus_00`, hash `0x5c7f1c3c`, vtable `0x84c0ba40`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x2b0` | `eui::Anim*` | `animHealth` | |
| `+0x2b8` | `eui::Anim*` | `animMagic` | |
| `+0x2c0` | u32 | `equipState` | |
| `+0x318` | `eui::Pane*` | `paneHearts` | Alpha at `[pane+0x74]` (`f_802f8ac0`) |
| `+0x320` | `eui::Pane*` | `paneMagic` | |
| `+0x328` | `eui::Pane*` | `paneRupees` | |
| `+0x330` | `eui::Pane*` | `paneBButton` | |
| `+0x338` | `eui::Pane*` | `paneCButtons` | |
| `+0x38a` | u8 | `isProMode` | Set via `f_80a97e70(screen, isVisible)` (GameData bool `0xf685e8e0`) |

### `MessageDialogScreen` (`MessageDialog_00`, hash `0xf91df64d`, vtable `0x84c09608`, size `0x6b0`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x2b0` | `eui::Anim*` | `animLayout` | Window open/close animation |
| `+0x2b8` | `eui::Anim*` | `animText` | Typewriter animation (`[anim+0x10]` `f32 speed`, `[anim+0x18]` `f32 currentFrame`; seeking to `getMaxFrame` `f_802f1340` via `setFrame` `f_802f2d90` finishes text instantly) |
| `+0x2f8` | u32 | `dialogState` | |
| `+0x300` | u32 | `currentPage` | |
| `+0x318` | const char* | `rawMsgPtr` | Set by `f_80a8c460(screen, fileName, labelName)` |
| `+0x320` | s32 | `msgLength` | |
| `+0x370` | u32 | `promptState` | |
| `+0x384` | u32 | `advanceMode` | `3` = auto-advance |
| `+0x388` | u8 | `isTextDone` | `1` when `currentFrame == maxFrame` (enables A-button advance) |
| `+0x38c` | s8 | `cursorIndex` | |
| `+0x38e` | s16 | `choiceCount` | |
| `+0x390` | u32 | `selectedChoice` | |
| `+0x398` | char[0x90] | `msgFileName` | e.g. `"NpcKokiri001"` |
| `+0x428` | char[0x90] | `msgLabelName` | e.g. `"Talk_00"` |
| `+0x4b8` | char[0x100] | `msgFullName` | `"FileName:LabelName"` |

## Camera Projection, `AttentionMgr` & Z-Targeting

### `Camera` (`[[*0x84ca6bc0 + 0x28] + idx*8]`, updated by `f_83561fc0`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x078` | `CameraView*` | `view` | Vtable `0x84c18a88` (3×4 view matrix at `+0x08`, `f32[3]` eye/target/up at `+0x38`/`+0x44`/`+0x50`, `f64[3]` eye/target at `+0x60`/`+0x78`) |
| `+0x080` | `Projection*` | `projection` | `agl::pdr::PerspectiveProjection` (`slot4` `+0x20` `getNear`, `slot5` `+0x28` `getFar`, `slot6` `+0x30` `getFovy` in radians, `slot7` `+0x38` `getAspect`, `+0xb4` `f32[2] offset`; queried via `f_80f905a0`) |
| `+0x1f0` | `CameraProjectionDerivedParam*` | `derivedParam` | `+0x148` `f32 Near`, `+0x14c` `f32 Far`, `+0x150` `f32 Fovy` (in **degrees**), `+0x154` `f32[2] Offset`, `+0x15c` `f32 Aspect` |

### `AttentionMgr` (`*0x84e44b28`, size `0xea8`, updated by `f_807a9600`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0xb40` | void* | `activeTargetEntry` | |
| `+0xb48` | s32 | `activeTargetId` | `-1` = no active lock-on |
| `+0xb70` | void* | `primaryTargetEntry` | |
| `+0xb78` | s32 | `primaryTargetId` | `-1` = no primary target |
| `+0xbf4` | f32[3] | `reticleWorldPos` | 3D Z-targeting reticle world coordinates (`x, y, z`) |
| `+0xc00` | f32 | `reticleScale` | |

### `AttentionReceiverComponent` (Link's Z-Targeting Receiver, `[[actor+0x270]+0x158]`, slot 43, getter `f_82c44740`)

- `+0x078`: `u32 targetCount`
- `+0x080`: `void** targetEntries` — when locked on, `*(*[rcv+0x80] + 0x00) + 0x08` is the targeted enemy/actor `Actor*` (extracted by `f_82de68e0`).
- `+0x108`: `u32 lockOnState` — `(state & ~1) == 2` when Link is actively locked on (also mirrored in `[playerMgr+0x5ca]` `u8 isLockOn`).

## `EventMgr` Cutscene Skip & `AutoSaveMgr`

### `EventMgr` (`*0x84eb4840`, GOT `0x84c9e090`) & `EventEntry`

| Object | Offset | Type | Field | Notes |
|---|---|---|---|---|
| `EventMgr` | `+0x01c` | s32 | `skipFrameCounter` | Incremented in `f_80ac80c0` |
| `EventMgr` | `+0x068` | `EventFlowContext*` | `activeContext` | `[ctx+0xeb8]` = `EventEntry**`, `[ctx+0xf18]` = `s32 activeEntryIndex` |
| `EventMgr` | `+0x0b8` | u32 | `flags` | Bit 0: skip locked, Bit 11 (`0x800`): event busy, Bit 14 (`0x4000`): skip in progress |
| `EventEntry` | `+0x220` | void* | `targetController` | `vtable[11]()` called by `f_83b5af30` to abort playback |
| `EventEntry` | `+0x3b8` | u64 | `flags` | Bit 10 (`0x400`): skip permitted (checked in `f_80aca2a0`), Bit 12 (`0x1000`): skip requested, Bit 25 (`0x2000000`): skip override, Bit 28 (`0x10000000`): `IsEventSkipedMostRecent` |

### `AutoSaveMgr` (Scene Component 12, `[[scene+0x58]+0x60]`, getter `f_80bc7880` / `f_832aa5e0`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x128` | void* | `subtasks` | Element stride `0x138` |
| `+0x130` | `SaveRequest*` | `saveRequest` | `[req+0x04]` `u8 isBusy` (checked by `IsReady` `f_80facc10`), `[req+0x05]` bit 0 `triggerWrite` (set by `RequestSave` `f_80bc7730`) |
| `+0x140` | `TempSaveCtrl*` | `tempSaveCtrl` | `[ctrl+0x48]` `u8 loadTrigger` (set to `1` by `LoadTemporarySave` `f_83297350`) |
| `+0x148` | void* | `saveCapture` | |
| `+0x158` | u32 | `flags` | Bit 2 (`0x04`): autosave disabled |

## `LifeComponent` & Damage/Defense Pipeline (`[[actor+0x270]+0x2b8]`, slot 87, getter `f_80853e00`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x000` | void* | vtable (`0x84b6c400`) | Secondary vtable at `0x84b6c460`; total size `0x1d20` |
| `+0x018` | `Actor*` | `ownerActor` | |
| `+0x02c` | u8 | `hasPendingChange` | `1` = pending damage/heal active |
| `+0x030` | s32 | `pendingDamage` | Staged HP reduction |
| `+0x034` | s32 | `pendingHeal` | Staged HP recovery (applied via atomic `ldadd` at `0x804bec80`) |
| `+0x03c` | u16 | `pendingFlags` | Bit 0: damage, Bit 1: heal, Bit 2: full heal/revive |
| `+0x228` | s32 | `damageBuffer2` | |
| `+0x250` | void* | `damageCalculator` | |
| `+0x1350` | s32 | `damageBuffer1` | Incoming hit damage buffer |
| `+0x1c10` | `HpHolder*` | `currentHpHolder` | **`[[lifeComp+0x1c10]+0x08]`** = `s32 currentHp` (subtracted at `0x804bdcdc`, committed via `cas` at `0x804bdcf8`) |
| `+0x1c18` | `HpHolder*` | `maxHpHolder` | **`[[lifeComp+0x1c18]+0x08]`** = `s32 maxHp` |
| `+0x1c60` | u32* | `invincibleTagRing` | Circular buffer of invincibility requester IDs |
| `+0x1c70` | s32 | `invincibleRefCount` | Incremented/decremented by `LifeComponent::setInvincible` (`f_808f75e0`) |
| `+0x1cb0` | s32 | `frameTotalDamage` | `damageBuffer1 + damageBuffer2 + pendingDamage` |
| `+0x1d18` | u32 | `statusFlags` | **Bit 8 (`0x100`) = Invincible** (checked at `0x804bdcc8` `tbnz w10, #8, #0x804bdd0c`); Bit 14 (`0x4000`) = Full HP / Revived |

### Nayru's Love & Double Defense (`PlayerComponent` & `GameDataMgr`)
- **Nayru's Love**:
  - `[playerComp+0xe38]` bit 2 (`0x04`): Nayru's Love active flag (set in `ExecutePlayerUseNayruLove` `f_82833b30`).
  - `[playerComp+0x1bc0]`: `s32 nayruLoveTimer` (initialized to `120` frames / `0x78` via `f_82ea1020`).
  - `[playerComp+0xe50]` bit 8 (`0x100`): set by `ExecutePlayerReactionNayruLoveGuard` (`f_8281d450`) to deflect hits into `"PlayerGuard"` before damage reaches `LifeComponent`.
- **Double Defense (`IsDefenseUP`)**:
  - GameData bool hash `0x2b1e8448` (resolved at `f_8019e0b0`, UI heart border drawn in `f_8019de20`).

## `OwnedHorseMgr`, `HorseComponent` & `QuadrupedComponent`

### `OwnedHorseMgr` (Scene Component 17, `[[scene+0x58]+0x88]`, vtable `0x84bc1b28`, size `0x7e8`, getter `f_8102dcd0`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x000` | void* | vtable (`0x84bc1b28`) | Destructor `f_80b5bce0` |
| `+0x020` | char[80] | `registeredHorseName` | |
| `+0x078` | `Actor*` | `ownedHorseActor` | Live Epona / owned horse actor pointer |
| `+0x080` | s32 | `horseRegisterIndex` | `-1` = none, `0` = slot 0 |
| `+0x110` | f32[3] | `spawnPosition` | World X, Y, Z spawn coordinates |
| `+0x120` | f32[3] | `spawnRotation` | |
| `+0x2a0` | u32 | `mgrFlags` | Bit 0: active, Bit 11: spawn pending, Bit 20: direct call |
| `+0x2b0` | void* | `songListenerListHead` | Notified via `f_832bf480` when Epona's Song is played |
| `+0x2c0` | u32 | `songListenerCount` | |
| `+0x358` | u8 | `bCallValidated` | |
| `+0x3d0` | u32 | `callStateEnum` | `0`=Idle, `1`=Calling, `2`=Running, `3`=Arrived, `4`=Failed |

### `HorseComponent` (`[[actor+0x270]+0x2a0]`, slot 84, vtable `0x84b6c018`, size `0x178`, getter `f_82c3d690`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x018` | `Actor*` | `ownerActor` | |
| `+0x044` | s32 | `horsePower` | **Carrot / Stamina count** (read by `QueryGetHorsePower` `f_82a32d10`) |
| `+0x050` | u32 | `staminaStateFlags` | Bit 2: carrot stamina recovery active |
| `+0x128` | void* | `tackSubObject` | Reins & saddle attachment link |
| `+0x1ba` | u8 | `horseStateByte` | Bit 2: mane sync, Bit 4: call message received |
| `+0x1d0` | f32 | `speedScalar` | Base speed multiplier (default `1.0f`) |

### `QuadrupedComponent` (`[[actor+0x270]+0x388]`, slot 113, vtable `0x84b6ec08`, size `0x3a0`, getter `f_82c3f6a0`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x018` | `Actor*` | `ownerActor` | |
| `+0x020` | s32 | `currentGear` | **Current horse gear (`0..4`)** |
| `+0x024` | s32 | `targetGear` | **Target horse gear (`0..4`)** |
| `+0x02c` | s32 | `gearStateType` | `0` = normal, `5` = boost transition |
| `+0x174` | f32 | `forwardVelocity` | Current linear forward speed (m/s) |
| `+0x178` | f32 | `maxSpeedLimit` | |
| `+0x1b4` | s16 | `minAllowableGear` | |
| `+0x1b6` | s16 | `maxAllowableGear` | |

## `game::component::Hookshot` & Surface Grapple Checks

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x000` | void* | vtable (`0x84b8f080`) | Secondary vtable at `0x84b8f190` |
| `+0x014` | u8 | `statusFlags` | Bit 0: active / extended |
| `+0x018` | `Actor*` | `ownerActor` | |
| `+0x048` | void* | `shootableStateComp` | |
| `+0x068` | f32 | `currentChainLength` | Updated each frame in `f_83062060` (`0x8306218c`) |
| `+0x06c` | f32 | `maxReachLength` | Initialized in `f_8305faa0` (`0x830600ec`) from `HookshotParam.Range * 60.0f` |
| `+0x070` | f32 | `maxChainSpeed` | Initialized in `f_8305faa0` (`0x83060100`) from `ShootableParam.HookshotMaxSpeed * 60.0f` |
| `+0x6dc` | u32 | `hookshotHitType` | Written by `f_830650d0`: `0`=None, `1`=Wood/Hookable Surface (`colFlags & 0x40` at `0x83065198`), `2`=Enemy Damage/Bounce, `3`=Climbable (`colFlags & 0x80`), `4`=Reflect, `5`=Target Actor (`response == 10` at `0x83065178`) |
| `+0x6e4` | u8 | `isLatched` | |

## `NaviMgr`, Fairy Colors & Bottled Fairy Revival

### `NaviMgr` (Scene Component 34, `[[scene+0x58]+0x110]`, vtable `0x84bc16e0`, size `0x17d48`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x00000` | void* | vtable (`0x84bc16e0`) | Constructor `f_80ee9a80` |
| `+0x00894` | f32[3] | `cachedLinkRot` | |
| `+0x008b8` | f32[3] | `cachedLinkFeetPos` | |
| `+0x008dc` | f32[3] | `cachedLinkVel` | |
| `+0x00ad8` | f32 | `cachedLinkHorizSpeed` | |
| `+0x00fd4` | u32 | `timerFlags` | Bit 9: active |
| `+0x00fd8` | f32[8] | `aiTimers[0..7]` | Updated by `ExecuteNaviUpdateTimer` (`f_8060e770`) |
| `+0x01000` | u32 | `currentHintStage` | Index (`0..7`) into `.rodata` delay table at `0x83f1fa64` (`[0, 30, 45, 90, 120, 120, 150, 210]` s) |
| `+0x01004` | u32 | `maxHintStages` | |
| `+0x14100` | f32 | `elapsedHintTimerSec` | Compared against threshold in `f_80787630` (`0x80787680` `fcmp s0, s1`) |
| `+0x14104` | f32 | `repeatCooldownFrames` | Reloaded from `NaviMgrGlobalParam.IntervalTime * 60.0f` (`300.0` frames) at `0x8078790c` |

### `NpcFairyModule` (vtable `0x84a05580`, update `f_808b2000`)
- `+0x84`: `u32 currentFairyColor` (`0`=Default, `1`=Red/Enemy LockOn, `2`=Blue/NPC, `3`=Green/Gimmick, `4`=Yellow/Enemy Range, `5`=Purple, `6`=White/Idle; XLink property hash `0xa656dcda`).

## Age Toggle (`Child <-> Adult`) & Era State Map

| Object / System | Offset / Key | Type | Values & Role |
|---|---|---|---|
| `GameDataMgr` (`*0x84ea42a8`) | Hash `0xcea220d3` (`Sequence_IsChildhood`) | bool | `1` = Child era, `0` = Adult era (queried in `SceneMgr::InitializeScene` `f_80b4b860`) |
| `PlayerMgr` (`*0x84e9cfa8`) | `+0x5c0` (`isAdult`) | u8 | `0` = Child Link, `1` = Adult Link (written by `PlayerMgr::InitAge` `f_83a53a20`) |
| `SceneMgr` (`*0x84eb7648`) | `+0x080` (`isChildhood`) | u8 | `1` = Child era, `0` = Adult era |
| `PlayerComponent` (`[[actor+0x270]+0x358]`) | `+0x1c5d` bit 0 (`isChild`) | u8 | `1` = Child, `0` = Adult (read by `PlayerComponent::isChild` `f_804d6db0`) |
| `PlacementContext` | `+0x070` (`isChild`) / `+0x12d` (`isAdult`) | u8 | Used by `ActorPlacementMgr::ResolvePlayerActorName` (`f_80964800`) to map `"Player_Base"` → `"Player_Child"` or `"Player_Adult"` |
| `WorldMgr` (`*0x84e9eab0`) | `+0x578` (`activeTimeMgr`) | `TimeMgr*` | Switched via `WorldMgr::switchTimeMgr` (`f_81216060`) |

## Swimming, Diving & Environmental Immunity (`ConditionComponent`)

| Object / Path | Offset / Hash | Type | Description |
|---|---|---|---|
| `ConditionComponent` (`[playerActor+0x1b0]`) | `[[comp+0x4a8]+0x08]` | u8 | **Environmental Immunity Bitfield** (checked in `f_82e054f0`): Bit 0 (`0x01`) = Volcano Heat (Goron Tunic), Bit 1 (`0x02`) = Underwater Drowning (Zora Tunic), Bit 2 (`0x04`) = Cold/Freezing |
| `GameDataMgr` (`PlayerStatus` `0x060890b0`) | Hash `0xcfc9e270` (`DiveDepth`) | f32 | Max dive depth in meters (`3.0f` default, `6.0f` Silver Scale, `9.0f` Golden Scale; read by `f_83044740`, enforced in `ExecutePlayerSwimDive::update` `f_8282e760` at `0x8282ea34`) |
| `PouchActorInfo` record | `+0x0cc` (`DiveDepth`) / `+0x0f8` (`IsUsableSelectItemInWater`) | f32 / u8 | `+0xf8` = `1` for Hookshot/Longshot (`0` for Bow/Bombs/Boomerang, loaded at `0x805c8a30`) |

## `PouchMgr`, C-Button Slots, Rupees, Wallets & Bottles (`*0x84e98e28`, GOT `0x84c9e0d0`)

| Offset | Type | Field | Notes |
|---|---|---|---|
| `+0x0080` | `sead::BufferedSafeString` | `childSlot0` | **Child C-Left / X Button** equipped item actor name (string length at `+0x088`) |
| `+0x00b0` | `sead::BufferedSafeString` | `adultSlot0` | **Adult C-Left / X Button** equipped item actor name (string length at `+0x0b8`) |
| `+0x00e0` | `sead::BufferedSafeString` | `childSlot1` | **Child C-Down / Y Button** equipped item actor name (string length at `+0x0e8`) |
| `+0x0110` | `sead::BufferedSafeString` | `childSlot2` | **Child C-Right / II Button** equipped item actor name (string length at `+0x118`) |
| `+0x0140` | `sead::BufferedSafeString` | `adultSlot1` | **Adult C-Down / Y Button** equipped item actor name (string length at `+0x148`) |
| `+0x0170` | `sead::BufferedSafeString` | `adultSlot2` | **Adult C-Right / II Button** equipped item actor name (string length at `+0x178`) |
| `+0x0470` | `EquipmentPlayerComponent*` | `equipmentPlayerComp` | Bridge to Link's `EquipmentUser` (`[[actor+0x270]+0x1f8]`) |
| `+0x3b4d` | u8 | `isFairyConsumedForRevival` | Set to `1` in `PouchMgr::consumeFairyForRevival` (`f_833c81a0`) |
| `+0x3bc0` | void* | `gameDataStructDesc` | |
| `+0x3bc8` | s32 | `saveFileIndex` | |
| `+0x3bcc` | u8 | `isInitialized` | |
| `+0x3bd0` | f32 | `rupeeSoundTimer` | |
| `+0x3bd4` | s32 | `pendingRupeeDelta` | **Atomic rupee accumulator** (`ldadd` in `POUCH_ADD_CONTENT` `f_8112d570`, drained per-frame by `PouchMgr::updateRupeeCounter` `f_8007ebe0` into `PlayerStatus.CurrentRupee` `0xc995bbb8`) |
| `+0x3bd8` | u32 | `lastRupeeAcquireType` | |
| `+0x3be0` | s32 | `itemCount` | Number of active entries in `itemArray` |
| `+0x3be4` | s32 | `itemCapacity` | |
| `+0x3be8` | `PouchItemEntry**` | `itemArray` | Each `PouchItemEntry` is `0x58` bytes: `+0x00` `const char* mItemName`, `+0x08` `s32 mNameLen`, **`+0x50` `s32 mQuantity`**, `+0x54` `u32 mFlags` |
| `+0x3bf0` | `PouchItemEntry*` | `freeListHead` | |

### Wallet Capacity & Bottle Slot Hashes (`GameDataMgr`)
- **Wallet Capacities (`PouchMgr::getWalletMaxRupees` `f_80a876a0`)**:
  - `Item_Wallet_Small` (hash `0x6e5bc9a0`): `99` Rupees (`0x80a877dc` `mov w19, #99`)
  - `Item_Wallet_Medium` (hash `0x4b48913f`, Adult's Wallet): `200` Rupees (`0x80a877d4` `mov w19, #200`)
  - `Item_Wallet_Large` (hash `0x1af0f4da`, Giant's Wallet): `500` Rupees (`0x80a877a8` `mov w19, #500`)
- **Bottle Slot Enum Hashes (`PlayerStatus.AssignableItem.BottleInfo.<Slot>.BottleItem`)**:
  - `BottleA`: `0x7d48df76`, `BottleB`: `0x1edd164a`, `BottleC`: `0xb80c70a8`, `BottleD`: `0xe4c1b1fc`, `BottleE` (5th bottle): `0x365e1953`.
- **Bottle Content Hashes (`0x83f0af90`)**:
  - `Empty` (`0xbe694e49`), `RedPotion` (`0xeab87067`), `GreenPotion` (`0x049d37c1`), `BluePotion` (`0xf383c6e5`), `BlueFire` (`0x1c293517`), `Fish` (`0x1e834ef8`), `Letter` (`0x0f24e808`), `BigPoe` (`0xcdbe0471`), `Poe` (`0x02084f9e`), `Bug` (`0x74d64ecb`), `Fairy` (`0x6f49f357`), `MaxMilk` (`0x73357827`), `HalfMilk` (`0xeeea14b0`).

## Gold Skulltulas, Heart Pieces & Great Fairy Upgrades

| Subsystem | GameData Key / Struct Offset | Hash / ID | Notes |
|---|---|---|---|
| **Gold Skulltula Tokens** | `PouchData.Item_Token_Gold.StockNum` | `0x04735978` | Nested struct: `PouchData` (`0x3da094e3`) → `Item_Token_Gold` (`0x52d9f85c`) → `StockNum` (`0x22344481`). Checked `>= 100` (`0x64`) in `QueryIsCompleteGoldToken` (`f_82a4bce0`). |
| **Heart Pieces & Containers** | `PlayerStatus.Life` / `PlayerStatus.MaxLife` | `0x31ab5580` / `0xfbe01da1` | `1` Heart = `4` HP (`12` = 3 hearts, `80` = 20 hearts). `PouchMgr::getHeartPieceNum` (`f_80a8d9c0`) returns `0..3` pieces (`SpecialDeal`: `HeartPiece` = `0x0a24fb5a`, `HeartUtuwa` = `0x0785106c`). |
| **Great Fairy: Magic + Spin** | `Item_FairyBless_MP` | `SpecialDeal` `0xcabb5de3` | Sets `PlayerStatus.MPMax` (`0x12d63a97`) and `PlayerStatus.MP` (`0x76b18200`) and unlocks Spin Attack. |
| **Great Fairy: Double Magic** | `Item_FairyBless_MPDouble` | `SpecialDeal` `0xc9da9acf` | Doubles `PlayerStatus.MPMax`. |
| **Great Fairy: Double Defense** | `Item_FairyBless_DefenseDouble` | `SpecialDeal` `0xdce8a0c5` | Sets `PlayerStatus.IsDefenseUP` (`0x56bbe07c` / `"IsDefenseUP"` `0x2b1e8448`), staged at `[heartGaugeCtrl+0x780] |= 8` (`f_82942aa0`) and rendered across all 20 heart widgets via `f_833dbd80`. |

## Dream World: "Hall of Fallen Foes" (`EnemyMuseum` & `BossRush`)

The 2026 Switch 2 Remake adds a 27-stage arena & boss rematch mode hosted by **Kaepora Gaebora** (`Npc_Dream`), entered by sleeping in Link's bed (`LinkBed_DeepSleep` → `OneShotSetDreamWorldWarpPoint` `f_82953f30`):
- **Hub & Transition Stages**: `EnemyMuseum` (main gallery of defeated monster statues) and `BossRushIntervalRoom` (rest area between gauntlet rounds with `Enemy_Scrub_Business_Dream`).
- **3 Rematch Gauntlets** (`Obj_Dream_Battle_StoneMonument_A_01..03`, awarding house trophies `Obj_Dream_TrophyStatue_A_01..03`):
  1. **`BossRush01` ("Trial of the Spiritual Stones")**: 3 Child bosses (`GohmaStage`, `DodongoStage`, `BarinadeStage`).
  2. **`BossRush02` ("Trial of the Five Sages")**: 5 Adult temple bosses (`PhantomGanonStage`, `VolvagiaStage`, `MorphaStage`, `BongoBongoStage`, `TwinrovaStage`).
  3. **`BossRushFull` ("Trial of the Hero of Time")**: All 8 bosses + `GanondorfStage` + `GanonStage`.
- **15 Mini-Boss Arenas**: `DarkLinkStage`, `DeadHandStage`, `BigOctoStage`, `DinolfosStage`, `FlareDancerStage`, `GerudoThiefStage`, `IronKnuckleBlackStage`, `IronKnuckleWhiteStage`, `LizalfosStage`, `MegStage`, `NaboruStage`, `StalfosStage`, `StalfosWeakStage`, `WolfosStage`, `WolfosWhiteStage`.
- **Inventory Loadout Swapping**: `Game/EnemyMuseumTable/EnemyMuseumTable.game__ui__EnemyMuseumTable.bgyml` defines fixed loadouts (`ContinuousChildStatus`, `ContinuousAdultStatus`, `IsMQ` Master Quest variants, and 27 per-boss `StatusArray` presets) swapped via `OneShotExchangeEnemyMuseumPouchAndState` (`f_828f7e10`) and restored via `PouchMgr::restoreFromEnemyMuseum` (`f_833cb1a0`).

## Shop System (`ShopComponent`, `[[actor+0x270]+0x3e0]`, slot 124) & `PriceParam`

- **Shop Slot Array**: `[shopComp + 0x28] + index * 0xa0` (queried by `QueryGetSelectItemStockNum` `f_82a3d470`).
- **`PriceParam` (`0x805c7c60`)**: `+0xc4` `s32 BundleActorNum`, `+0xc8` `s32 BuyingPrice`, `+0xec` `s32 SellingPrice`.
- **Sold-Out Evaluation (`QueryShopItemIsSoldOut` `f_80bb87a0`)**: ORs together `ShopIsSoldOut_Daily` (`f_80bb8410`), `ShopIsSoldOut_Tertiary` (`f_80bb8c20`), and `ShopIsSoldOut` (`f_80bb88d0`) at `0x80bb8844`.

## Minigame `Type` Enum (`0x83f35d9e`) & `TimerMgr` (`*0x84e13918`, vtable `0x84bc2160`)

- **All 15 Minigame Types**: `DampeRace`, `Diving`, `CatchCucco`, `BombchuBowling`, `HitTargetChild`, `HitTargetAdult`, `HorsebackArchery`, `HorseRace`, `GambleRace` (Running Man), `SkullKidSession`, `FindOutCucco`, `ChoiceTreasure` (Treasure Box Shop), `DiggingHole` (Dampe Gravedigging Tour), `Fishing`, `FrogTenors`.
- **Spin Attack, Weapon Durability & Shield Guard**:
  - `PlayerComponent`: `+0x178c` `f32 spinChargeTimer` (compared in `f_80951ec0` against `PlayerGameParam.ChargeTimeLevel2to3` at `+0x178`, default `90` frames).
  - `WeaponType` enum (`f_83269290`, table `0x83f2cc68`): `0`=`SwordKokiri`, `1`=`SwordMaster`, `2`=`SwordMasterTrue`, `3`=`SwordBigGoronGiant`, `4`=`SwordGiantBroken`, `5`=`DekuStick`, `6`=`Others`.
  - `ShieldComponent` (`[[actor+0x270]+0x3c8]`, slot 121): `+0x30` equipped shield state; `ShooterComponent` (`[[actor+0x270]+0x3d8]`, slot 123) fires reflected beams for `Weapon_Shield_Mirror`.










