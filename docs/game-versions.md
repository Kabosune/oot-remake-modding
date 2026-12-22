# Game versions 1.0.0 and 1.1.1

The game shipped as 1.0.0 (main build `33FA6C2C23848282A77E8B88A0A93F4887C55920`) and got
its first update, 1.1.1 (`E0F3CCFAF50065AE4EA01EB5AEB13B1A45DA3348`), the day before launch: Zelda
Notes support and fixes. KaeGae supports these two. This page says what differs, how the 1.0.0
symbol pack was made (17 November 2026), and how to add to it.

## 1.1.2 and 1.1.3 exist and aren't supported yet

KaeGae has no symbol pack for either, so **stay on 1.1.1 to use the mods**. We haven't had either
version's files here: everything in this table is reported by others, not checked by us (as of
22 December 2026; no newer version was found then).

| | 1.1.2 | 1.1.3 |
|---|---|---|
| Released | 25 November 2026 ([ZSR](https://www.zsr.gg/oot2026/general/game-versions)); [Nintendo UK](https://www.nintendo.com/en-gb/Support/Purchases-Subscriptions/Games/How-to-Update-The-Legend-of-Zelda-Ocarina-of-Time-3235369.html) says the 26th | 1 December 2026 (both). The newest one Nintendo lists |
| Version | not known | v262144 ([nxnative](https://github.com/seedds/nxnative/blob/main/dm/games/0400486024DEC000/README.md)) |
| main build ID | not known | starts `B28817987AEBB30DD74F48B5868D0847` ([nxnative](https://github.com/seedds/nxnative/blob/main/dm/games/0400486024DEC000/game.tsv); [MasterSword](https://github.com/STS78721/OOT-MASTERSWORD/blob/main/builder/crates/game-files/src/checks.rs) has the same first 8 digits) |
| Glitches removed (ZSR) | Jumpslash Cancel, Actor Jump, Bomb Pose, Infinite Hover Boots | Chest Minigame Storage |

nxnative also reports that 1.1.3 rebuilt `main` only (`subsdk0` and `sdk` are 1.1.1's), that it found
all 25 functions it uses once each, and that 20 of the 8,384 `Pack/` files in both versions changed.
So `tools/port_pack.py` can probably make most of a 1.1.3 pack, but nobody has tried it here.

### A 1.1.1 to 1.1.3 address table (seen 22 December 2026)

Longshot is adding 1.1.3 in an open pull request by omgitsgela
([4188](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/4188), still in progress, GPL-3.0-or-later). Its
`game/sites/sites.toml` gives 574 places in `main` for both versions, found by matching code.

- **Checked here, 1.1.1 side:** 266 of its rows come with the instructions expected there. All 266 match our 1.1.1 `main.bin`.
- **Not checked, 1.1.3 side:** we have no 1.1.3 `main`. One place, the frame ratio at `main+0x6A3F30`, is also what nxnative
  gives for 1.1.3.
- The distance between the versions isn't constant (over 200 different ones), so there is no shortcut offset.

24 names in our [1.1.1 pack](../symbols/e0f3ccfa.toml) are at exactly an address in that table. **Use the last column to check a port
against, not as a finished pack**: run `tools/port_pack.py` on a real 1.1.3 `main` and compare.

| Name | 1.1.1 (`main+`) | 1.1.3 (`main+`), claimed |
|---|---|---|
| `CctChangePosition` | `0x6B2530` | `0x69B1B0` |
| `SetActorLife` | `0x49D8C0` | `0x519A60` |
| `BodySetLinearVelocity` | `0x12DBE0` | `0x1F4C80` |
| `PouchAddContent` | `0x110D570` | `0x10EDE90` |
| `PouchGetContentNum` | `0x5963E0` | `0x57E920` |
| `PouchEquip` | `0xA7ACD0` | `0xAB4D60` |
| `PouchUnequip` | `0x33A6A40` | `0x337E480` |
| `DropReadParams` | `0xBD1C00` | `0xBC8F20` |
| `WindowSetMessage` | `0xA6C460` | `0x67D340` |
| `DungeonAddSmallKey` | `0x3283160` | `0x32522A0` |
| `DungeonSetBossKey` | `0x32830E0` | `0x3252220` |
| `DungeonSetMap` | `0x3282FE0` | `0x3252120` |
| `DungeonSetCompass` | `0x3283060` | `0x32521A0` |
| `GameDataFindStruct` | `0x9B3EB0` | `0x92D010` |
| `GameDataGetInt` | `0x17B3B0` | `0x12EE90` |
| `GameDataSetInt` | `0x9B39E0` | `0x92CB00` |
| `GameDataSetBoolByHash` | `0x682B20` | `0x631A90` |
| `GameDataSetEnumByHash` | `0x3E0980` | `0x3FD5A0` |
| `EventRequestInit` | `0xD79F10` | `0xD57E20` |
| `EventRequest` | `0xD7A820` | `0xD58730` |
| `ActorSetPosition` | `0x944E70` | `0x94B5F0` |
| `ActorSetTransform` | `0xC6FD60` | `0xDD1110` |
| `FrameworkFrame` | `0x3B4EA90` | `0x3B30360` |
| `WmSetTime` | `0x34522D0` | `0x342AC10` |

## What carries over and what doesn't

- **Anything that patches `main` at an address works on one build only.** The update rebuilt
  `main`: functions moved by different amounts (from 2.8 MB earlier to 0.4 MB later), some
  swapped order, `.text` grew by 0x5F980 bytes. Read-only data moved in a few blocks (+0x649xx to
  +0x65C08), data and `.bss` in two (+0x65CA8, +0x70460). No single offset converts one build's
  addresses to the other's. So the 1.x First Person / FPV Drone zips (IPS patches) are 1.1.1 only;
  on 1.0.0 the emulator skips their patch (it is named for the 1.1.1 build).
- **Core mods carry over unchanged.** They ask Core for names (`kae_sym`, `kae_field`), and Core
  answers from the pack of the build it runs in. From Core 0.8.4 both packs exist and Core's zip
  holds its patch for both builds.
- **The code itself barely changed.** Of 3,000 function starts sampled in 1.1.1, 47 (1.6 %) have
  no match in 1.0.0 with addresses masked; the rest are the same instructions with the same struct
  offsets. Where checked (the camera view function, the actor chain in `ActorHolder`,
  `CctChangePosition`), field offsets are the same.
- **What really changed** among the pack's names: `PouchAddContent` (in 1.0.0 the item event
  returns from it without the separate notification 1.1.1 has, per sloperinaGZ) and the dungeon
  item setters `DungeonSetMap` / `DungeonSetCompass` / `DungeonSetBossKey` (1.0.0's only set the
  flag; 1.1.1's make one more call when the value is true). The movement update (hook point
  `Actor.MoveUpdate`) was recompiled with a different stack layout; its first two instructions,
  where Core hooks it, are the same.
- **Tested 17 November (Fritchii v5.8.4):** Core 0.8.4 on 1.0.0 finds the build and Link, its
  Mods menu and Slopped Up Sloperina work. Fritchii shows 1.0.0 as a black picture with or without
  mods (an emulator problem). Mouse Grab 0.3.0 crashes there: it calls 1.1.1's `ActorHolder`
  address itself instead of asking Core.
- Hookshot-style aliases (`f_806d2530`) name an address, so each build has its own: a mod asking
  for 1.1.1's alias gets 0 on 1.0.0. Use the plain names.
- **Not checked yet:** romfs. The update ships the whole romfs again (186,583 files against
  1.0.0's 185,994); whether the files the data mods change differ between the versions isn't
  known. Fritchii's built-in patches (Dynamic FPS, Max Resolution) exist for 1.1.1 only.

## What 1.1.1 adds for Zelda Notes (checked 17 November 2026)

- **Code:** Nintendo's online game-service library (`NintendoSDK_NPLN`, with its Google API part
  and `libcurl`; `nn.npln.auth.v1.Auth.ValidateToken`, `nn.npln.leaderboard.v1.LeaderboardService/BatchRegisterScores`),
  `nn::nifm::SubmitNetworkRequestAndWait`, SSL. None of it is in 1.0.0's `main`.
- **romfs:** `Sequence/ZeldaNotes.110.module.ainb` (the setup screen: it reads and sets the save
  field `OptionData.ZeldaNoteState`, connects to the network and shows the app guide),
  `UI/Layout2Archive/ZeldaNotes...`, navigation marker models and textures. The field
  `OptionData.ZeldaNoteState` already exists in 1.0.0's save list.
- **Save data:** 2,438 new fields in `GameDataList` (882 Bool, 1,029 Bool64bitKey, 260 Int, 254 Struct,
  6 Binary, ...). In a save played on 1.1.1, `progress.sav` (per slot) holds 1,104 of them
  (850 Bool, 252 Int, 2 UInt; names not known), and **`option.sav` (one per user, next to the
  slots) holds two new rolling logs**, written even with Zelda Notes never set up
  (`OptionData.ZeldaNoteState` = `NotSet`) and offline:
  - a 24,576-byte log of 1,024 events, 24 bytes each: time, type, two name hashes, two values
    (the names in `main`: `SPExHistoryTimeSecs`, `...Types`, `...NameHashes1/2`, `...ValueInt1/2`);
  - a 16,384-byte log of 1,024 positions, 16 bytes each: time, a packed position, a scene hash,
    a floor / room code (`SPExPositionTimeSecs`, `...PosCodes`, `...SceneHashes`, `...FloorRoomCodes`).
  The times are real-world seconds since 1 January 2026 (UTC): in the save checked, the newest
  entry is the second `option.sav` was written. Four smaller new binary fields (512 / 1,024 bytes)
  were empty. Binary fields are stored as `[u32 size][bytes]` at the offset their table entry gives.
- So the data the app shows is gathered and kept by the game itself, in the save; the network part
  only sends it once Zelda Notes is set up.

## Getting a plain 1.0.0 `main`

Switch 2 dumps hold `main` ZBIC-compressed. The simplest way to a plain copy is the emulator:
Fritchii (Lichii, Eden) has **Configure → Filesystem → Patch Manager → Dump Decompressed NSOs**.
Turn the 1.1.1 update off for the game (Configure Game → Add-Ons), start it to the title screen,
and `dump/0400486024DEC000/nso/main-33FA6C2C….nso` appears in the emulator's data folder. Turn
both back afterwards.

That file is the NSO header (0x100 bytes, still the compressed one's, flags 0xFF) followed by the
whole module image, `.bss` included (0x4E30000 bytes for 1.0.0). The flat `main.bin` the tools
take is the file from offset 0x100 on; `tools/flatten_nso.py` refuses it because of the header
flags. A dump of 1.1.1 made the same way is byte for byte the same as an unpacked 1.1.1 `main`
laid out by `flatten_nso.py`, so the method gives the plain game code, with no mod patches in it.

## The port: `tools/port_pack.py`

    python3 tools/port_pack.py symbols/e0f3ccfa.toml main-1.1.1.bin main-1.0.0.bin --version 1.0.0 --out draft.toml

- **Functions and hook points**: the first 12 to 64 instructions of the 1.1.1 entry, with every
  address in them masked (branch targets, adrp pages, literal loads, and the low 12 bits of an add
  / ldr / str right after an adrp), searched in 1.0.0's `.text`. One match is the answer. Struct
  offsets are not masked, so a match also means the code uses the same fields. No match or
  several: through the function's callers (each caller matched, then its `bl` / `b` read). A hook
  point's instruction must be the same word in both builds.
- **Globals**: the code that loads them (adrp + add / ldr) is matched and the address read from
  1.0.0's copy of it. Every reference agreed for all four (34 to 36 votes each).
- **Vtables**: their function pointers are ported and the sequence looked for in 1.0.0's data
  (pointers in `main`'s data are stored in place; its relocations are RELR).
- **Fields**: copied, marked "not checked".

The draft for 1.0.0 found 53 of 55 entries. Checked against sloperinaGZ's own 1.0.0 addresses
(found independently): every one that overlaps is the same, and `vtable.Actor` is its
`vt_linkobj`. The two left (`DungeonSetMap`, `DungeonSetCompass`) were found by hand next to
`DungeonSetBossKey`, by the GameData flag hash each one sets. Core's hook slots and stubs went in
space surveyed for the [1.0.0 registry](../registry/33fa6c2c.toml): the last reference into
`.bss` is 0x4E2A060, and `.text`'s zero padding runs from 0x3BE6850 to 0x3BE7000.

## Adding a name

Find it on 1.1.1 and add it to `symbols/e0f3ccfa.toml` as usual, then rerun `port_pack.py` and
copy its entry into `symbols/33fa6c2c.toml` (and both `.ld` files if it has an `ld` name). If the
draft can't find it, find it by hand or leave it out: a mod that needs it still builds, says in
its README.txt which version it won't run on, and gets 0 from `kae_sym` there, so its `start`
should return an error when a name it needs is missing. `tests/test_kaegae_symbols.py` checks
each pack against its `.ld` file; `tests/test_kaegae_unit.py` checks that both packs have the same
number of names; `tests/test_kaegae_hooks.py <main.bin> <core zip>` runs Core's stub on either
build's real code.
