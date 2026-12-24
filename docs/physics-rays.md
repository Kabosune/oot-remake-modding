# Rays, Link's state and turning him

How a mod asks the game's physics what is in a line, which actor that is, what Link is busy with, and how to turn him. Found on 22
December 2026 for [Web Shooters](../mods/web-shooters/README.md) by disassembling the 1.1.1 `main` (`E0F3CCFA`) and reading the decoded
Phive config in the romfs. Read from the files. **In the game** (Fritchii v6.5, 1.1.1, 22 December 2026) Web Shooters' logs
show the rays, the event, hurt, swimming and climbing checks and his bones at work, on child Link. The logs don't show turning him, riding, carrying, a web that follows a
moving actor, or adult Link. On 1.0.0 only the addresses were looked up (in its symbol pack); the layouts weren't compared.

Addresses use the base `0x80020000`. Offsets are in bytes.

## The ray cast: `f_80e86730`

`bool f_80e86730(Query *query, int 0)`: casts a ray and fills the answer into the query. 535 places call it, among them the event query
`QueryPhysicsRayCastEntity` (`f_8094ab70`), `f_82adf030` and `f_82813a50`, which all build the query on the stack. The layout below is
what those three write and read.

| Offset | What |
|---|---|
| `+0x00` | vtable `0x8499fba0` |
| `+0x08`, `+0x14` | from, to (3 floats each) |
| `+0x20` | u8: something was hit |
| `+0x24`, `+0x30` | where, and the surface's normal |
| `+0x3C`, `+0x40` | fraction of the way (set to -1 before), distance |
| `+0x48` | material number (27 = `Material_AirWall`; 28 to 33 are waters, lava and bog) |
| `+0x50` | u64: the shape's tags, a bit each in the order of PhiveConfig's `UserShapeTagCollection`: 0 LadderUp, 1 Ladder, 2 Slip, 3 LadderSide, 9 NoStick, 39 Climb (vines). Bit 1 seen in the game on the ladder of Link's house (layer 6, material 14), and he climbs there; the other names are only read from the file |
| `+0x60` | pointer to the filter, `+0x128` |
| `+0x90`, `+0x114` | u32, both 1 |
| `+0x94`, `+0x98` | the ignored group and whether there is one (the filter has them too) |
| `+0x118` | flags: 0. Bit 3 = asynchronous, which this function refuses. Some callers set bit 2; what it does isn't known |
| `+0x128` | the filter: vtable `0x84c51470` |
| `+0x130` | u32: the asker's layer, its sub-layer << 6, bit 12 = there is an ignored group |
| `+0x134` | u32: the ignored group |
| `+0x138`, `+0x140` | u64 each: layers and sub-layers that can be hit. `+0x148`, `+0x150`: a second pair, left at `0x3FFFFF` and `0x07FFFFFFEEFFFFFF` |
| `+0x158` | u64: 1 |
| `+0x178` | the rigid body that was hit |

Everything else is zero. Size: `0x180`.

- **Leaving Link out:** his controller's body has a filter at `+0x150`; its `+0x0C` is his group, and there is one if any of the bits `0xF0` of `+0x09`
  are set. `f_83036c90` reads it and `f_80e86ac0` writes it into a query.
- **Layers:** 0 Object, 1 SmallObject, 2 GroundObject, 3 Player, 4 Character, 5 Water, 6 GroundHighRes, 7 GroundHighResSmooth, 8 GroundHighResRough,
  9 GroundStaticTree, 10 HitOnlyGround, 11 CharacterSight, 12 CameraSight, 13 CameraBody, 14 NoHit, 15 CustomReceiver, 16 Fluid,
  17 Smoke, 18 Gas, 19 LowTree, 20 IK, 21 CameraAlphaCtrlCheck. Sub-layers include 5 ClimbingPlayer, 7 Arrow, 11 AirWall and 35 Hookshot.
- **Ready-made masks:** `f_803f3bf0(filter, n)` loads the config's n-th. Callers then clear bits 14 and 15. Web Shooters uses `0x802D5`, which is
  `CheckEnoughSpaceForPlayer` without bit 15.
- **Threads:** the function takes the physics world's reader / writer lock itself (slots `+0x18` and `+0x20` of the world's vtable `0x84c56688`), and a
  thread that already has it for writing gets in again. So it should be safe from Core's `player_move`. It needs several kB of stack,
  so keep it off the render thread, whose stack size isn't known.
- **Cost:** 5 to 12 microseconds a ray, 8 in the middle, for 92 to 321 rays a frame (from the log of one test in Fritchii v6.5, 22 December 2026).

### From the body to the actor

`[body+0x108]` is the body's user, `[user+8]` its actor (the game checks the user's type first; Web Shooters checks that the
result has the actor vtable). `body+0x70`: bit 6 = never moves, bit 7 and neither = the two moving kinds, bit 11 = "no hit" is forced.
For an actor: state `+0x2C` (2 to 6 = alive), id `+0x458`, position `+0x31C`, rotation (3 rows of 3) `+0x328`. Compare the id before
using a kept pointer: the memory is used again.

**Its name** is the `char *` at `+0x20`, set by the base constructor (`f_80b17e20`) from the string in its argument. Read from the files: it matches the actor's row in
`RSDB/ActorInfo`, which is `ActorName` if the row has one (1,028 of 8,363 do, chests among them) and the row's own name if not. The text needn't be aligned. The map
builder's collision actors have no `ActorName`, so they run as `<map>_Host_00` (boxes) and `<map>_Mesh_00` (meshes); no actor of the game has a name
that ends like that. Web Shooters tells a map's ground by it. **In the game** (1.1.1, 23 December 2026) that worked for the `_Mesh_` kind: all 175 webs of a session on the
forest course counted as fixed ground, where every web did as an actor before. Boxes, and an actor that really moves, have only been in the module tests.

## What Link is busy with

`[components+0x358]` is Link's own component (its `+0x18` is his actor). The u32 at `+0xE4C` has a bit for each kind of main action. The actions'
own code sets them.

| Bits | Meaning |
|---|---|
| `0x4` | lifting, carrying, throwing. **Not a bomb held over his head:** the whole word stayed 0 for that (child Link, 23 December 2026). Use his lifter, below |
| `0x8`, `0x20000000` | a reaction: hurt, eaten, falling into the abyss, dying |
| `0x10` | many ordinary ones (falling, crawling, doors): no use as a test |
| `0x200`, `0x4000` | climbing, ladders |
| `0x400`, `0x800`, `0x2000` | on or over a ledge |
| `0x8000` to `0x100000`, `0x800000`, `0x1000000`, `0x2000000` | in or getting out of water |
| `0x200000`, `0x400000` | changing boots |
| `0x40000000` | gliding with an animal, swim dash |

The u32 after it, `+0xE50`, tells the two sorts of actions apart: `0x100` for walking, standing and falling, `0x200` for those that move him their own way. Seen in the game: `0x40100`
on his feet, `0x40200` the whole time on a ladder, where `+0xE4C` is 0. The game's own jump (X) sets `0x200` too, for about 0.6 s: in a player's log the spells of it begin together with
the jumps Adventure Log counts (23 December 2026). A roll didn't show there.

- **An event or a talk is running:** `[EventMgr+0x68]` isn't 0 (`EventMgrPtr` in the symbol pack).
- **Riding:** bit 3 of the u16 at `+0x58A` of the object `0x84e9cfa8` points to. Seen in the game on Epona, and gone after getting off (Emotes, 23 December 2026).
- **Dead:** the s32 at `[[components+0x2B8]+0x1C10]+8` is 0 or less.
- **Something in his hands:** the u32 at `[components+0x2C8]+0x2B0`, his lifter's state. 0 = nothing, 2 = only lifting, others = busy with a thing. Read in the commands
  `QueryLifterIsStateNothing` (`0x82a6bd70`), `QueryLifterIsStateOnlyLifting` (`0x82a6bfc0`) and `QueryLifterIsStateBindWithLiftable` (`0x82a6bb80`) of 1.1.1.
  Seen in the game with a bomb and a chicken in his hands ([Emotes](../mods/emotes/README.md), 23 December 2026).
- **On the ground:** results = `[controller+0x48]`, slot = u32 at `results+0x58` (0 to 2), and the u32 at `[results+0x40+8*slot]+0x10` is 0.

## The jump button

The option **Swap Jump Controls** is the bool `IsChangeJumpButton` (hash `0x3B0FC63F`) of the save data's struct `OptionData` (`0x834D9D9E`). `0x827bd5b0` on 1.1.1 is a plain reader of it:
`GameDataFindStruct(mgr, &key, 0x834D9D9E)`, then `GameDataGetBool(mgr, &out, &key, 0x3B0FC63F)`, both in Core's names; the key is 16 zero bytes before the call. Where buttons become
actions (`0x80594cbc`), B gives `0x4020` and X `0x8001` without it, `0x4001` and `0x8020` with it: jump (bit 0) and put away (bit 5) change places. Read from the code. Movement Styles
asks for it, and in the game it got an answer with the option off (23 December 2026); with it on is not tried yet.

## Water

No ray finds water with layer 5 alone in the mask (tried in the game at the stream of Kokiri Forest). His character controller knows it: `[controller+0x38]` has

| Offset | What |
|---|---|
| `+0xE8` | the surface above or below him, 3 floats; the height is `+0xEC` |
| `+0x120` | how deep the controller is in it, metres |
| `+0x190` | u8, bit 0: the numbers are known |
| `+0x1D0` | u16, bit 0: he is in water |

Found from the event queries: `QueryPhysicsCctGetWaterDepth` (name `0x82acaa50`, code `0x8084fc00`, both in the vtable `0x84af2f58`) reads `+0x1D0`, and code of its neighbours `+0x190`, `+0xEC` and `+0x120`.
Seen in the game: the surface was 109.73 at the stream, the same on every visit, and his feet were as deep below it as `+0x120` said, within 0.35 m while he fell in. It keeps up while a mod moves him with `CctChangePosition`,
but the game doesn't make him swim then.

## Turning him

The character controller's vtable slot `+0x110` is `void turn(controller, const float rotation[9])` (`0x806d8910` on 1.1.1): it keeps his
position and hands the rotation to the same function (slot `+0x250`) that `CctChangePosition` uses. `CctChangePosition` itself is slot
`+0xE8`, so a mod can check the vtable's layout by comparing that slot with Core's address, and then needs no address for turning. The game's own
`OneShotCctChangeRotation` (`0x828dda70`) calls the slot. Rows of the rotation: the third column is where he faces, the second is up.

## The clock, and when he is drawn

- **The system's clock runs at 31.25 MHz**, not the 19.2 MHz of the first Switch. `nn::os::GetSystemTickFrequency` in the 1.1.1 `sdk` (`+0x1663a0`) returns the constant
  `0x1DCD650`, and `nn::os::GetSystemTick` (`+0x166370`) reads `cntpct_el0`; `main` imports both, so a mod can too. The first Web Shooters test agrees: its log had
  times that were 1.6 times as long as the emulator's own. Ask for the frequency instead of writing it down.
- **His model is a frame behind `CctChangePosition`.** Moved to a new place in every movement update, he was drawn at the place from the update before: at 21.7 m/s and 178 ms a
  frame the model was 3.80 m away, and that is 3.86 m of way. `Actor.position` in the next movement update is one more frame old. Seen in the log of that same test. What a
  mod draws at his hands has to use the place from the frame before.

## Names in the symbol pack

In both packs of the source, which is numbered Core 0.9.5 (not released: the newest download is 0.9.4); the addresses here are for 1.1.1. Web Shooters runs on 0.9.4 too, so it also has the offsets itself.

| Name | Address | How sure |
|---|---|---|
| `PhysicsRayCast` | `0x80e86730` | high: three callers read the same way |
| `vtable.RayQuery`, `vtable.RayFilter` | `0x8499fba0`, `0x84c51470` | high: the same callers |
| `RidingPtr` | `0x84e9cfa8` | high: seen in the game |
| `XLinkSearchAndEmit`, `ELinkHandleFade`, `SLinkHandleFade` | `0x8045fd50`, `0x807dd920`, `0x807ec800` | high: how they were found is in [the webs' notes](../mods/web-shooters/tools/README.md), checked again in the dump |
| `XLinkEventPools`, `XLinkEventPoolStrides` | `0x84ea41b0`, `0x84ea41c0` | high: both fade functions read them |
| `ActorCreateRequest`, `ActorCreateMgrPtr`, `ActorTreeMgrPtr` | `0x80392a70`, `0x84eb1888`, `0x84eb0d90` | medium; only for the real webs, which are off |
| `ModelUnitFindBone`, `ModelUnitSetLocal`, `ModelUnitGetLocal`, `ModelUnitGetWorld`, `ModelUnitCalcWorld` | `0x80755430`, `0x835b6300`, `0x80923230`, `0x803a1360`, `0x802ce300` | high for what they do: slots `0x40`, `0x58`, `0x68`, `0x78`, `0x298` of the table `0x84b41960`; that Link's body goes through the last one each frame hasn't been seen |
| fields of Link's component, the body and the actor, as above | | status bits, event and riding high |

## Link's bones

`[components+0x08]` is his model component, its `+0x18` the model: count at `+0x20`, and at `+0x28` an array of pointers to pointers to units
(`gsys::ModelUnit`, function table `0x84b41960`, `0x330` bytes; two more classes, `0x84c28cc8` and `0x84c772e0`, have the same five functions). A unit has its
skeleton at `+0xF8` (`+0x18` local matrices, `0x60` bytes each; `+0x20` world matrices, `0x40` bytes each) and what `FindBone` looks in at `+0xD8`. If `+0x48` isn't
0, `CalcWorld` ignores the root it is given. Found from the event query `ModelGetBoneLocalMatrix` (name `0x82a82640`, code `0x82a82420`).
The [Emotes prototype](../mods/emotes/README.md#how-it-works) writes his 50 body and finger joints this way in the game, on child and adult Link: the finished bones are the ones asked for
(0.00 degrees off, 23 December 2026), and cap, cloth, sword and shield follow. Which bones hang on what is listed there.
