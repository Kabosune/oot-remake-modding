# KaeGae changelog

Until API 1.0 anything here may still change. From 0.6 Core runs mods built for its own API
version and for older ones back to the oldest it still supports (0.5 for Core 0.6 to 0.8);
before 0.6 the version had to match exactly.

How the numbers move (from 0.8): **new functions or events for mods raise the middle number**
(0.9, 0.10, 0.11, ...), because that is the number Core checks before it runs a mod. **Core
changes that give mods nothing new** (the mod loader, fixes, menu and drawing work) raise the last
one (0.8.1, 0.8.2, ...). 1.0 comes when the basics won't need a redesign (the mod format, the
event and settings shapes, how mods are loaded, real hardware, the 1.0.0 symbol pack), not when
every feature is in: after 1.0, new Cores never break older mods.

## Web Shooters 0.1.2: better animations, and a hookshot look (23 December 2026; works in Fritchii on 1.1.1; `releases/web-shooters.zip`)

- New animations for child and adult Link, and now and then he looks at the camera. **Animations** is now Full (the default), Minimal (one calm pose) or Off; a saved setting keeps its meaning.
- **Swing with: Hookshot** shoots the game's own hookshot and chain instead of a web. Only a look; Webs is the default.
- On maps made with the map builder webs now swing him; before, low or flat ones dragged him over the ground.
- In the game: KaboWabo played a test build with these animations and is happy with them. [What was seen, and what wasn't](../mods/web-shooters/README.md#what-has-been-seen-in-the-game).
- Core doesn't change: it still runs on the released 0.9.4, on 1.1.1 only.

## Movement Styles 0.2.1: jumping (23 December 2026; works in Fritchii on 1.1.1, played in the Apex style; `releases/movement-styles.zip`)

Played by hand, 0.1.3 felt as if Link was stuck to the floor. The game has a jump button of its own (X, or B with its option Swap Jump Controls), and now that is the mod's jump too.
He also jumps as high uphill as on flat ground, presses aren't lost while the game has him, and holding jump hops on in every style. Crouch is on put away, so R and ZR are the game's again.
Core and Web Shooters don't change. Details in the [mod's README](../mods/movement-styles/README.md#changes).

## Movement Styles 0.1.0: a new mod (22 December 2026)

[Movement Styles](../mods/movement-styles/README.md) (`kabosune.movement-styles`): the movement of Quake, bunny hopping, Apex Legends and Deadlock for Link, with portable-mods' own solver.
GPL-3.0. Made for the released Core 0.9.4, on 1.1.1 only.

## Emotes 0.3.0: a new mod, a wheel of dances with music (23 December 2026; works in Fritchii on 1.1.1; `releases/emotes.zip`)

[Emotes](../mods/emotes/README.md) now has a wheel of eight dances a page, read from `kaegae/emotes/` on the SD card, and plays a song with each. No dance or song comes with it: players make [their own pack](../mods/emotes/README.md#making-it-work-step-by-step-windows-fritchii). Core doesn't change.

- Hold D-pad down (it was L + X, but L alone opens the game's item bar), pick with a stick, let go. B cancels, R turns the page.
- The song is streamed from the card and leads the dance. The game's own music is turned down meanwhile. Settings for both, and for the volume.
- D-pad down is only taken from the game when the wheel can open. In a talk, a menu, on Epona and so on the game gets it.
- If a song stops halfway he dances on and the game's own music comes back.
- It stays off in Longshot, where it can't read its files yet, and on 1.0.0. Both are only tested outside the game.
- Now under GPL-3.0: parts of it come from Web Shooters.
- He no longer dances with a bomb or anything else in his hands.
- His rest pose is read from the running game, so `link_rest.h` and its numbers are gone.

## Emotes 0.2.0: a prototype (23 December 2026; works in Fritchii on 1.1.1; no download)

[Emotes](../mods/emotes/README.md) (`kabosune.emotes`) plays one emote on Link's own bones, on the released Core 0.9.4. No animation comes with it. Core doesn't change.
In the game: child and adult Link, his feet stay put, and he goes back to normal when he moves, fights, is hurt or a menu opens. Known flaw: it also starts while he holds a bomb.

## Web Shooters 0.1.1: a new mod (22 December 2026; works in Fritchii on 1.1.1; `releases/web-shooters.zip`)

[Web Shooters](../mods/web-shooters/README.md) (`kabosune.web-shooters`): Spider-Man's web shooters with Fortnite's way of swinging, a port of dreddsy's GTA-6-Webshooters, GPL-3.0.
It runs on the released Core 0.9.4, on 1.1.1 only.

- In the game (Fritchii v6.5, Core 0.9.4, 22 December 2026), from the logs: webs, swings, skids, landings and the poses, as child Link, and an area change while flying. Not in the logs:
  adult Link, talking in mid swing, being dragged. [The whole list](../mods/web-shooters/README.md#what-has-been-seen-in-the-game).
- 0.1.0, never released, ran 1.63 times too fast: it took the system's clock for 19.2 MHz, but [it runs at 31.25 MHz](../docs/physics-rays.md#the-clock-and-when-he-is-drawn).
- Known weak point: the animations are good, but not perfect yet.

## Core 0.9.5 (not released, no download): names for bones, rays and effects (22 December 2026; passes the module tests, not tried in the game)

**Players need Core 0.9.4**, the newest one there is to download. This is only the number in the source. Only the symbol packs changed. No mod needs it: [Web Shooters](../mods/web-shooters/README.md), which they were found for, also runs on 0.9.4.

- Bones: `ModelUnitFindBone`, `ModelUnitSetLocal`, `ModelUnitGetLocal`, `ModelUnitGetWorld`, `ModelUnitCalcWorld`.
- Rays, effects and sounds, actors: `PhysicsRayCast`, `vtable.RayQuery`, `vtable.RayFilter`, `RidingPtr`, `XLinkSearchAndEmit`, `ELinkHandleFade`, `SLinkHandleFade`,
  `XLinkEventPools`, `XLinkEventPoolStrides`, `ActorCreateRequest`, `ActorCreateMgrPtr`, `ActorTreeMgrPtr`.
- For 1.1.1 and 1.0.0. They were read from the game's files ([how](../docs/physics-rays.md)); Web Shooters uses the same rays and bones in the game, but with the addresses built into it, not by these names.

## Slopped Up Sloperina 0.4.2: stays on where the game's code can't be read (22 December 2026; works in Fritchii on 1.1.1, not tried on a real Switch 2; `releases/slopped-up-sloperina.zip`)

Core is unchanged (0.9.4), and nothing else in the mod changed.

- **Its version check asks Core** (`kae_game_build`) instead of reading `main + 4`, which is in `main`'s execute-only code. Where that read is refused, as a
  real Switch 2 probably does, 0.4.1 and older said "unsupported Ocarina of Time build" and switched themselves off. It didn't crash: the mod asks
  the system before each read. It still refuses every version but 1.0.0 and 1.1.1.
  With Core 0.9.4 that goes by `main`'s whole build ID; older Cores only look at two addresses.
- **It needs Core 0.9** (0.9.4 on a real Switch 2), not 0.7 as its pages said. 0.4.1 already did: Cores 0.7 and 0.8 switch it off as built for a newer Core.
- Its other reads of `main` were gone through: all are in read-only data or data, the code is only called. The memory viewer and the watches can be pointed at
  code by the player; they ask first and show `??` or `-`.
- Tests: strict console mode (`main`'s code unreadable) now runs all of Sloperina's tests, where it used to expect the mod to be off. New, in both modes: it stays off with
  a build Core doesn't know, and with one Core knows but Sloperina doesn't.
- In the game (Fritchii, 1.1.1, Core 0.9.4, 22 December 2026): it starts, its menu opens on the title screen and in play, a warp to Hyrule Field works, and a changed
  setting is kept after a restart. Fritchii lets the game's code be read, so this doesn't show that the console problem is fixed. Not tried with 0.4.2: a real Switch 2,
  Longshot, and 1.0.0 in the game.

## Core 0.9.4: the likely startup crashes on a real Switch 2 (22 December 2026; works in the game on 1.1.1, 22 December; `releases/kaegae-core.zip`)

Contains 0.9.3. Mods built for 0.5 to 0.9 run as before. The reasons and the evidence: [switch2-hardware.md](../docs/switch2-hardware.md).

**Updating: replace the whole old KaeGae Core folder**, `subsdk1` and the `.ips` files together, and keep only one Core folder switched on. With 0.9.2 and 0.9.4
on together nothing crashed in Fritchii (both orders), but all three hook points were off: First Person, Moon Jump and FPV Drone showed as "Unavailable", and Equip Anything
and Mouse Grab said "On" but did nothing.

**Seen in the game** (Fritchii, 1.1.1, 22 December): Core alone, then with First Person 2.0.1, Moon Jump 0.1.0, Equip Anything 1.0.1, Slopped Up Sloperina 0.4.1,
FPV Drone 2.0.1 and Mouse Grab 0.4.1, and all of them with World Tools 0.1.1 at once. The new marker reached `main` (`marker of this Core's .ips at main+0x484c100: found`).
**Not seen:** game 1.0.0 (module tests, and a start on the real `main` in a test, only) and a real Switch 2. Fritchii lets Core read
`main`'s code, so that run doesn't show what a console does. The same goes for Longshot, where it works in v4.0.0, v4.2.0 and nightly-1801
(1.1.1, 22 December): [README](../README.md#installing-on-longshot-native-pc-recomp).

- **Core no longer reads `main`'s code to start.** It is marked execute-only, and a console may refuse the read. This is
  the most likely reason for the reported crash at the logo.
- **Every system call lists all registers it may change** (`api/include/kae_svc.h`): the likely next crash. Mods that make
  system calls need a rebuild: FPV Drone 2.0.1, Mouse Grab 0.4.1 and Slopped Up Sloperina 0.4.1, released with this Core.
- **The hook points know their own `.ips` where `main`'s code can't be read.** The patch leaves a 16-byte marker in the padding after
  `main`'s read-only data (`tools/kaemod.py`, `hook_marker`; `[core] hook-marker` in the packs; claimed in `registry/`). Without this Core's
  marker they stay off there. Without that check, 0.9.3's new camera hook with 0.9.2's `.ips` would have crashed the game.
- **The hook slots moved** inside Core's claim (1.1.1 `0x4E9FB00` to `0x4E9FBC0`, 1.0.0 `0x4E2FB00` to `0x4E2FBC0`), and the tag before each stub is
  `KPHOOK03`. With an old Core folder still switched on, its `.ips` can end up on top of the new one; its stubs now find empty slots and do
  nothing, instead of calling this Core with the wrong arguments.
- **"Not checked" is not "in place".** The log says `hook point on, NOT CHECKED: ...` when only the marker was seen, and mods can ask
  `kae_has("hookpoints.checked")`. One more line says whether the marker was found, in emulators too.
- **An unknown build is refused by its full build ID**, read from `main`'s own header. Before, a small update that left two addresses
  in place would have been taken for a version Core knows.
- A module header (`MOD0`) with all thirteen words, and an import slot is only changed when it is writable.
- Tests: a strict console mode (registers lost, `main`'s code unreadable) for all module tests, and `tests/test_kaegae_console.py`, which
  checks the built modules and starts Core on a real `main` with the right, an old, another mod's and no `.ips`.

## Core 0.9.3: a safer camera hook (released only as part of 0.9.4; works in Longshot v4.2.0, nightly-1801 and v4.0.0 on 1.1.1, 21-22 December)

No new API: mods don't change.

- **`Camera.View` hands the camera and view over on the stack** (`api/core/hookpoints.S`,
  `api/core/view_entry.S`). Core used to read them from `x19` and `x20`. The calling convention
  passes nothing in those, and Longshot from v4.2.0 (its #4240) no longer promises them at a call
  through a pointer. A precaution, not a crash fix: Core 0.9.2 works there too (seen on v4.2.0 and
  nightly-1801), because Longshot still stores both before it reaches Core's stub. The stub is one
  instruction shorter than before.
- The tag in front of each stub is now `KPHOOK02`, so a new Core with an old `.ips` (or the other way
  round) turns its hook points off instead of misreading the stack.
- `tests/test_kaegae_modules.py` hides `x19`-`x28` from Core's hooks, the worst the calling
  convention allows. 0.9.2 crashes in that test (not in the game).

## Core 0.9.2: Longshot v4.0.0 compatibility (6 December 2026; works in Longshot v4.0.0 on 1.1.1, 6 December; `releases/kaegae-core.zip`)

No new API: mods built for 0.5 to 0.9 run as before (the last number moves). Core and all KaeGae
mod release zips are rebuilt with `-fno-jump-tables` for Longshot v4.0.0's AOT lifter; Switch 2
and Fritchii / Eden behaviour is unchanged. Tested live in Longshot v4.0.0 on 1.1.1 (`E0F3CCFA`)
with Speedometer, First Person and the Mods menu.

- **No jump tables in `subsdk*` modules** (`tools/kaemod.py`): Core and all mods now build with
  `-fno-jump-tables` so Longshot's AOT lifter handles switch statements without crashing.
- **Relocated `Camera.View` hook point** (`symbols/`, `registry/`, `api/core/hookpoints.S`): moved
  from `f_804e48c0+0x7a8` (`0x4C5068` on 1.1.1 / `0x6641C8` on 1.0.0) to `+0x830` (`0x4C50F0` /
  `0x664250`), staying clear of Longshot's own `camera.view` hook site while keeping the same
  behaviour on both game versions.
- **Dynamic PLT stubs for GOT-wrapped imports** (`tools/kaemod.py`, `symbols/`, `registry/`): the
  8 PLT stubs Core wraps through `main`'s GOT (`GetNpadStyleSet`, 5× `GetNpadStates`,
  `GetSixAxisSensorStates`, `nvnBootstrapLoader`) are patched at `+8` from `add` to `adds x16` so
  Longshot's AOT lifter keeps `.got.plt` dispatch dynamic instead of constant-folding past Core's
  wrappers.
- **Longshot runtime detection & memory/storage handling** (`api/core/core.h`, `platform.c`,
  `settings.c`, `keyboard.c`): detects Longshot via `svcGetInfo(RandomEntropy)`, accepts
  Longshot's alias region in `kp_readable()` (since Longshot's `svcQueryMemory` omits
  `AllocateAddressRegion` / VAMM ranges), saves settings to cache storage slot 15
  (`kaegae/settings.txt`) instead of `MountSdCardForDebug`, and skips unimplemented keyboard reads.
- **`L + Plus` Mods menu chord on Longshot** (`api/core/menu.c`, `api/menu/kae_menu.*`): because
  Longshot reserves `Minus + Plus` for its own menu, Core opens and closes the Mods menu with
  **`L + Plus`** on Longshot (with `Plus` suppressed from the game so the pause menu does not
  toggle) and updates the footer/About hints accordingly.

## Core 0.9.1: the NSO header fix, versions on the About tab (29 November 2026; works in the game on 1.1.1, 29 November; `releases/kaegae-core.zip`)

No new API: mods built for 0.5 to 0.9 run as before (the last number moves). Tested in Fritchii
on 1.1.1 (29 November) with the usual mods; 1.0.0 not tried in the game.

- **NSO0 header** (`tools/mknso.py`, every Core and core mod module): offsets `0x1C` and `0x2C`
  are `ModuleNameOffset` and `ModuleNameSize`, not segment alignments. They held `1, 1`, a module
  name inside the header, which kaiHEN on Switch 2 rejects as an invalid NSO (issue #2). Now
  `0, 0`: no module name. Emulators didn't mind either way.
- **The Mods menu's About tab** starts with Core's version ("KaeGae Core 0.9.1") and the game
  version and build Core found ("Game 1.1.1, build E0F3CCFA"), so players can see which Core they
  have without opening the log.

## Core 0.9.0: the pouch, for Equip Anything (17 November 2026; works in the game on 1.1.1, 18 November; `releases/kaegae-core.zip`)

API 0.9: new things for mods (the middle number moves). Mods built for 0.5 to 0.8 keep running.
Built on 0.8.6: World Tools' names are in this build. Tested in Fritchii v6.1 on 1.1.1 (18
November) with Equip Anything 1.0.1, World Tools, First Person, FPV Drone, Mouse Grab and Slopped
Up Sloperina; on 1.0.0 only the module tests and the patch check against the real 1.0.0 main.
The mod loader moves to the next free number again.

- **Hook point `Pouch.Equip`** (slot 2, stub `kp_hook_equip`): the second instruction of the
  game's `PouchEquip` (1.1.1 `0xA7ACD0`, 1.0.0 `0xA12F60`), the function the pause menu and the
  game's own code (area loads, events: 21 callers) use to put an item into one of Link's
  `PlayerStatus.Equip...` slots. The stub hands the module the arguments and the return address
  and returns from `PouchEquip` without running it when the module says so. A hook point may now
  carry a `menu = "lo..hi"` range in its pack (the pause menu's code); Core uses it to tell the
  menu's calls from the game's. Checked against both real `main` images; the 1.1.1 stubs now fill
  Core's 240 bytes exactly.
- **`kae_on_pouch_equip`** (event `pouch_equip`): the item's name, `from_menu`, `equipped` (it
  already is in its slot), `handled`, the game's mode. Return 1 to skip the game's equip.
- **`kae_pouch_unequip(name)`** (the menu's own `PouchUnequip`: empties the item's slot) and
  **`kae_pouch_is_equipped(name)`**. `kae_has("event.pouch_equip")`, `kae_has("pouch")`.
- **Names in both packs**: `PouchEquip`, `PouchIsEquipped`, `PouchUnequip`; fields for the
  pause menu's table as the game parsed it (`PouchMgr.ui`, `PouchUi.table`, `PouchTable.pages`,
  `PouchButton.items`, `PouchItem.name`, `PouchItem.usable_child`, `PouchItem.usable_adult`).
  Their 1.0.0 addresses come from `tools/port_pack.py` (all matched); the fields' code (the age
  and page getters) is byte for byte the same in 1.0.0.
- **Equip Anything 1.0** (`mods/equip-anything`) uses all of it: any age can equip, and picking
  an equipped item again takes it off, both as Mods menu switches. 1.0.1 fixed its tunic bug (the
  mod's own, not Core's: see its README). It replaces its 0.x romfs file,
  size table entry and patch to main.
- Module tests: a fake `PouchEquip`, its two helpers and a caller inside the menu range, on both
  fake game versions; Equip Anything on a fake menu table.

## Core 0.8.6: names for World Tools (17 November 2026; its names work in the game on 1.1.1 as part of the 0.9.0 test build, 18 November; 0.8.6 itself wasn't run and wasn't released: the release zip went from 0.8.5 to 0.9.0)

Core only, nothing new for mods' API (still 0.8). This takes the number the mod loader was
planned under; the mod loader moves to the next free one.

- **Six names and three fields in both symbol packs**, for the world state: the global
  `WorldMgrPtr`; `WmSetTime`, `WmSetWeather`, `WmResetWeather`, `WmSetWind`, `WmResetWind` (the
  functions the game's own event actions `ExecuteWmSetTime`, `OneShotWmSetWeatherForFlowchart`,
  `ExecuteWmSetWindForFlowchart` and their resets call); fields `WorldMgr.state`,
  `WorldState.time_slot`, `WorldState.weather_slot` (the virtual calls that read the time and the
  weather). Their 1.0.0 addresses come from `tools/port_pack.py` (every one matched). **World
  Tools 0.1.0** (`mods/world-tools`) asks for them; it needs this Core.

## Core 0.8.5: names for Mouse Grab, and guard rails for every game version (17 November 2026; works in the game, 17 November, Fritchii, 1.0.0 and 1.1.1)

Core only, nothing new for mods' API (still 0.8).

In the game (Fritchii v5.8.4, 17 November): on both 1.0.0 and 1.1.1, Core 0.8.5 loads, Mouse Grab
0.4.0 finds all its names and works (KaboWabo: "all mods work, even the mouse grab"), and
Slopped Up Sloperina, First Person and FPV Drone start. Release zips: `kaegae-core.zip` 0.8.5,
`mouse-grab.zip` 0.4.0.

- **Eleven more names in both symbol packs**, the game calls Mouse Grab used to make by 1.1.1
  offset: `RagdollFind`, the four `RagdollDownPrep*` steps of the ragdoll-down node,
  `RagdollReaction` / `RagdollReactionIsActive` / `RagdollReactionEnd`, and the globals
  `IdentityQuatPtr`, `RagdollDownNamesPtr`, `GameCameraPtr`. Their 1.0.0 addresses come from
  `tools/port_pack.py` (rerun on the grown 1.1.1 pack, it agrees with every entry) except
  `GameCameraPtr` (sloperinaGZ's 1.0.0 address). **Mouse Grab 0.4.0** asks for them, so it runs
  on both versions; it needs this Core.
- **The build warns about raw offsets.** A mod that calls `kae_game_base()` reads the game at
  addresses of its own, which belong to one version: `tools/kaemod.py` says so, and the mod's
  README.txt says it's tied to one version.
- **`[game] tested`** in a mod's `mod.toml`: the game versions its author tried it on, copied into
  the built folder's `mod.toml` and README.txt ([MANIFEST.md](MANIFEST.md)).
- The module tests run every test once per game version (a fake 1.1.1 game, then a fake 1.0.0
  one), and [README.md](README.md#running-on-every-game-version) has the rules for a mod that runs
  on every version.

## Core 0.8.4: game version 1.0.0 (17 November 2026; works in the game, 17 November, Fritchii, 1.0.0 and 1.1.1)

Core only, nothing new for mods (API still 0.8). The same mod folders run on both game versions.

In the game (Fritchii v5.8.4, 17 November): on 1.0.0 Core finds the build, both hook points go in,
Slopped Up Sloperina, First Person and FPV Drone start, Core finds Link, his controller and its
body, and the Mods menu and Sloperina work. Fritchii shows 1.0.0 as a black picture, with or without
any mod, so the camera mods couldn't be judged by eye there. On 1.1.1, 0.8.4 runs as 0.8.3 did.
Mouse Grab 0.3.0 crashes on 1.0.0 when switched on: it uses 1.1.1 addresses of its own.

- **A symbol pack for 1.0.0** ([`symbols/33fa6c2c.toml`](../symbols/33fa6c2c.toml), main build
  `33FA6C2C…`): every name the 1.1.1 pack has, at its 1.0.0 address (44 functions, 4 globals, 5
  vtables, 27 fields, both hook points). Core already picked its pack by the build it finds itself
  in; on 1.0.0 it used to find none and do nothing. Ported with the new `tools/port_pack.py`
  against a 1.0.0 main dumped by Fritchii; how each entry was found is on its `port` line, and
  [docs/game-versions.md](../docs/game-versions.md) has the comparison.
- **Core's patch to main for both builds.** The zip holds `exefs/33FA6C2C….ips` next to
  `exefs/E0F3CCFA….ips`; the emulator applies the one for the build it runs. The 1.0.0 stubs sit
  in 1.0.0's own code cave (`0x3BE6900`), its hook slots at `0x4E2FB00`
  ([`registry/33fa6c2c.toml`](../registry/33fa6c2c.toml)). The 1.1.1 patch is byte for byte
  0.8.3's. Each pack now says where its stubs go (`[core] hook-code`) and what each hook point's
  instruction is (`stub`, `replaces`); `tools/kaemod.py` builds one patch per pack that has them.
- **Packs may be incomplete.** A mod that needs a name one version's pack lacks still builds; the
  build warns, the mod's README.txt says which version it won't run on, and on that version Core
  gives it no address for the name (`kae_sym` returns 0). Missing from every pack is still an error.
- **`tools/port_pack.py`**: ports a pack to another build of main (both as flat images): functions
  by their code with the addresses masked (or through their callers), globals through the code
  that loads them, vtables through the functions in them. Writes a draft pack to check by hand.
- Real differences between the versions, not just in where things are: the 1.1.1 update changed
  `PouchAddContent` and the dungeon item setters (`DungeonSetMap` / `Compass` / `BossKey`); the
  pack notes say how. Hookshot-style aliases (`f_806d2530`) name an address, so they differ per
  build: mods should ask for the plain names.

## Core 0.8.3: Instant + (14 November 2026; works in the game, 14 November, Fritchii)

Core only, nothing new for mods (API still 0.8).

- **Instant +**, a new switch on Core's own page (the About tab), off by default. On, a + pressed
  while - isn't held goes to the game on its first frame instead of after the 4-frame chord
  window, so the game's pause menu opens at once. The Mods menu then opens with - held first, then
  + (or both together). See [MODS-MENU.md](MODS-MENU.md#instant--core-083).

## Core 0.8.2: the game's pause menu closes again (14 November 2026; works in the game, 14 November, Fritchii)

Core only, nothing new for mods (API still 0.8).

- **A lone + (or -) reached the game twice**, so the game's own menu (+) closed and opened again
  straight away. The Mods menu steps once a frame from the *last* frame's reads, so the first
  frame of a new + went to the game before the menu knew of it; the menu then held + back for its
  chord window (the game saw it let go) and let it through or played it back afterwards: a second
  press. Core now also holds back a - or + that is new since the menu's last step. The first frame
  of the Minus + Plus chord no longer reaches the game either.

## Core 0.8.1: the field of view works (12 November 2026; works in the game, 14 November, Fritchii)

Core only, nothing new for mods (API still 0.8).

- **`KaeView.fovy` now changes the picture.** 0.8.0 wrote the view's projection (its angle at the
  view's +0x130, sead's sine / cosine / tangent and dirty flags); the game overwrote it a few
  instructions after the hook point, so the FOV settings did nothing (KaboWabo, 12 Nov). Read in
  1.1.1's main (`f_804e48c0`, `0x804e52d4..0x804e5348`): the game fills the projection each frame
  from **its camera's own values** (camera +0x134 near, +0x138 far, +0x13C fovy, +0x140 aspect,
  +0x144 offset), with sin / cos / tan and the dirty flag. Core now reads and writes the camera's
  fovy (`Camera.fovy`, `Camera.aspect` in the symbol pack) and the game does the rest.
- Core has a third version number of its own (`KAE_CORE_PATCH`), shown in the log, the About tab
  and its manifest. Mods still only check the first two.
- First Person 2.0.1: Look speed goes from 25 to 100 % (above 100 did nothing at full stick: the
  game's top turning speed doesn't change by scaling the stick).

## Core 0.8, API 0.8: the camera view event (11 November 2026; loads in the game, 12 November)

Only additions: mods built for 0.5 to 0.7 run unchanged. In Fritchii on 12 Nov both hook points
are in place and First Person 2.0 and FPV Drone 2.0 work; whether the FOV setting holds is still to check.

- **`kae_on_view(fn, user, priority)`**: the gameplay camera's view each frame, right after the
  game has built it and before anything is drawn with it. The `KaeView` has the view matrix (3
  rows of 4: right, up, back, each with its translation), the eye and look-at point, the vertical
  field of view and the aspect. Change `matrix` to move or turn the view, `fovy` to zoom: Core puts
  them back after the last subscriber. Only the gameplay view comes here (menus and previews
  don't), picked out the way First Person and FPV Drone always did (the view's vtable and camera 0
  of the camera manager). `kae_has("event.view")`, and `kae_has("view.fovy")` for the field of view.
- **A second hook point, `Camera.View`**, in `f_804e48c0` right after a view's matrix is written:
  **the instruction First Person 1.x hooks** (`0x804e5068`). So First Person 1.x and Core 0.8 can't
  be installed together (`kaegae check` says so); First Person 2 replaces it on Core. FPV Drone
  1.x hooks the next instruction and still works next to Core. The stub in main keeps x16, x17,
  x29, x30; Core's entry (`core/view_entry.S`) keeps every other register, the flags, FPCR / FPSR.
  Each stub now has the `KPHOOK01` tag in front of it.
- **The field of view** (didn't work, fixed in 0.8.1) is the view's sead `PerspectiveProjection` (found by sloperinaGZ): Core
  writes the angle and its half's sine, cosine and tangent, sets the two "dirty" flags so the game
  works the matrices out again, and scales their x / y scales in case they are read first. The
  flags and the matrices are from sead's layout, **not checked against main**. If the game sets
  its own FOV again later in the frame, the change won't hold: the in-game test will tell.
- New symbol pack fields: `View.position`, `View.look_at`, `View.projection`, `View.fovy`,
  `View.aspect`, and Link's model (`Components.model`, `Model.visible`, `Model.flags`) for hiding him.
- Tested on a PC: every register kept across the hook point, only the gameplay view, matrix and
  FOV written back, First Person 2 and FPV Drone 2 end to end.

## Core 0.7, API 0.7: keyboard keys (11 November 2026; tested in the game on 12 November)

Only additions: mods built for 0.5 and 0.6 run unchanged (the first real use of 0.6's rule).

- **Every binding gets a keyboard key.** The Mods menu has a Keyboard column next to the
  controller one, on a mod's page and on the Controls tab: Left / Right picks the cell, A waits for
  a key, Y takes the key away (keys have no default), B gives up. Two actions on one key are shown
  in orange, as two on the same buttons are. Saved in `kaegae/settings.txt` as a second line,
  `Save position (key) = F5`. Key names: letters, digits, `F1`-`F12`, `Space`, `Enter`, `Left`,
  `Num 7` and the like (USB HID usages, which is how `nn::hid` reports them; any other is
  `Key 123`).
- **`kae_binding_held(item)`, `kae_binding_pressed(item)`**: a binding, from its buttons or its
  key. Read from the system right away, so it also works in a loop that holds the game's thread
  (Slopped Up Sloperina's frame advance).
- **Mods written before 0.7 get keys without a rebuild**: while a key is held, Core adds its
  binding's buttons to the input every mod is handed and takes them out before the game gets it.
  Once a mod asks `kae_binding_held` / `_pressed` about an item, that item's key adds nothing.
- **Bindings can use the sticks as directions** (`KAE_LS_LEFT` ... `KAE_RS_DOWN`, bits 16-23), shown
  as `RS Down` and so on. Slopped Up Sloperina's menu combination is R + RS Down.
- **The keyboard is set up before it is read.** The sdk's `nn::hid::GetKeyboardState` stops the
  game if `nn::hid::InitializeKeyboard` wasn't called first (read in the game's sdk module: its
  detail function returns `0xa2ca`, and the public one aborts on any error). That is the main
  suspect for First Person's R3 crash on a console (issue #2), which reads the keyboard without
  it. Core calls `InitializeKeyboard` once, on the game's thread, the first time something needs
  a key, and reads nothing when nothing is bound to a key and the menu is closed.
- **A Keyboard switch on the About tab** (`[kaegae.core]` `Keyboard = 0` in the settings file):
  off, Core never sets up or reads the keyboard. `kae_has("keyboard")` says whether it's on.
- Core's own settings are a section of the settings file, `[kaegae.core]`.
- Tested on a PC (module tests in an emulated game): keys from the file, a 0.5-style mod (Hello)
  getting its buttons, a 0.7 mod by `kae_binding_held` / `_pressed`, the game not seeing them,
  the switch, a system without keyboard functions, the keyboard never read before it's set up.
- Tested in the game (Fritchii v5.8.4, game 1.1.1, 12 November): works, with Slopped Up Sloperina
  0.4.0 on it.

## Slopped Up Sloperina 0.4.0: its shortcuts on Core's page (11 November 2026; tested in the game on 12 November)

Built for API 0.7, so it needs Core 0.7.

- gz's 12 shortcuts are bindings on its page in Core's Mods menu, rebindable, each with a keyboard
  key: open / close the menu (R + RS Down), back (R + D-left), save / load position (R + D-up /
  down), levitate (L3), frame advance (L) and run (L + L3), timer start / stop and reset, lag
  counter reset, jump height reset, watches show / hide. gz's own "frame advance button" (L / R)
  setting moves the binding.
- In its menu: arrow keys move, Enter chooses (L), Backspace goes back (B). Fixed keys, read only
  while its menu is open and Core's Keyboard switch is on.
- Button prompts under its menu, as sloperinaGZ shows them in the game's style: "select L, return
  R + d-pad left, close R + right stick down", from the bindings as they are set: buttons as key
  caps, the d-pad and the sticks as small pictures.
- Tested in the game (Fritchii v5.8.4, game 1.1.1, on Core 0.7, 12 November): works.

## Core 0.6, API 0.6 (11 November 2026; tested in the game the same day)

The version rule, so new Cores stop breaking older mods. Mods built for 0.5 run unchanged.

- **A newer Core runs older mods.** Same major version, a minor no newer than Core's, and no
  older than the oldest minor Core still runs (`KP_API_OLDEST_MINOR`, 5 for now; raised only when
  a change really breaks older mods). After 1.0 that is the usual rule: same major, any older
  minor. A mod built for a newer API than the installed Core is still switched off, with the
  reason on its line in the Mods menu.
- **`kae_settings_sized(name, items, count, item_size)`**: `KaeItem` is the one structure without
  its own size, so the size of one item now comes with the array, and `KaeItem` can grow later.
  The header's `kae_settings` is a macro that calls it, so mods change nothing in their source;
  the plain `kae_settings` stays for mods built for 0.5.
- `kaegae check` and `install` use the same rule. Folders built from now on say
  `requires = ["kaegae.core>=0.6"]`; the older `==0.5` is read as "built for 0.5". A mod's
  `mod.toml` `[core] api` is the oldest API it is written for; it can be built with a newer header.
- The log's start line is plain `Core 0.6 loaded, ...` again.
- Tested in an emulated game: the released Slopped Up Sloperina 0.2.1 and Mouse Grab 0.2.0 zips,
  built for 0.5, start on Core 0.6 (`tests/kaegae/old-mods`). In the game (Fritchii v5.8.4): five
  mods built for 0.5 (Mouse Grab 0.3.0, Slopped Up Sloperina 0.3.0, drunk mode, speedometer, moon
  jump) all start on Core 0.6 and work.

## Slopped Up Sloperina 0.3.0: sloperinaGZ on Core (11 November 2026; tested in the game the same day)

Same API (0.5) and Core (0.5.2); runs on Core 0.6 too. Works in the game (Fritchii v5.8.4, game
1.1.1, on Core 0.6).

- **Slopped Up Sloperina is now PracticeROM's sloperinaGZ 0.0.4.2, ported**: its menus, warps,
  inventory, flags, cheats, watches, levitate, frame advance and memory viewer, started and driven by
  Core (frame, input and draw events) instead of its own patch and GOT hooks, and drawn by Core in
  gz's style. GPL-3.0, its own `LICENSE`; the rest of the repository stays MIT. What changed from
  their code: `mods/slopped-up-sloperina/README.md`.
- The 0.2 mod (input display, position, levitate) lives on as `tests/kaegae/player-test`
  (`kaegae.player-test`), the module test of `player_move` and `kae_player_*`.
- `tools/kaemod.py`: a core mod's `[core]` may give `cflags` for its own sources, and a mod's
  manifest `ship = [...]` files to put in the released folder (Slopped Up Sloperina's LICENSE).
  `libc.c` is compiled with Core's flags, not the mod's.
- Tests: the fake system module has a small C library (`tests/kaegae/fake_libc.c`: printf, maths,
  nn::hid::detail, the SD card calls sloperinaGZ makes), the emulator answers SleepThread and
  GetInfo, and `sdk_rects` keeps 16384 rectangles.

## Three showcase mods (11 November 2026)

New core mods on API 0.5, written against the public API only (no game addresses), each in its own
module and release zip. Core unchanged. All three work in Fritchii (KaeGae Core 0.6, game 1.1.1).

- **Moon Jump** 0.1.0 (`kabosune.moon-jump`, `releases/moon-jump.zip`): gravity scale, jump boost,
  hold L + A to fly up, a top falling speed.
- **Speedometer** 0.1.0 (`kabosune.speedometer`, `releases/speedometer.zip`): Link's speed, top speed,
  rise / fall, a coloured bar; units and corner in its settings.
- **Drunk Mode** 0.1.0 (`kabosune.drunk-mode`, `releases/drunk-mode.zip`): a wobbling movement stick,
  mirrored / flipped / swapped sticks, A and B swapped.

## Slopped Up Sloperina 0.2.1 (11 November 2026)

Sloped Up Sloperina is now **Slopped Up Sloperina**. No change in behaviour; Core unchanged.

- Mod id `kabosune.sloped-up-sloperina` → `kabosune.slopped-up-sloperina`, folder
  `mods/slopped-up-sloperina/`, release zip `slopped-up-sloperina.zip`, installed folder
  `Slopped Up Sloperina`. Entries below use the new name.
- Its saved settings are under the old id in `kaegae/settings.txt`: rename the
  `[kabosune.sloped-up-sloperina]` section to keep them. Remove the old `Sloped Up Sloperina`
  folder from the load folder when installing this one.

## Core 0.5.2 (11 November 2026; tested in the game the same day)

Same API (0.5): mods need no rebuild.

- **The Mods menu's settings are saved between runs**: each mod on or off, and every setting and
  binding on its page, in `kaegae/settings.txt` on the SD card (in Fritchii:
  `%APPDATA%\fritchii\sdmc\kaegae\settings.txt`). Plain text, one `[mod id]` section per mod and
  one `Label = value` line per setting, so it can be edited by hand. Read on the game's first frame
  (values are clamped to their range, bad lines skipped), written when the menu closes after a
  change. Lines of mods that aren't installed are kept.
- Core uses the system's own file functions (`nn::fs` in the sdk module, names checked against
  the game's sdk). If any is missing or the SD card can't be opened, saving is off, the log says
  why once, and the menu works as before. `nn::fs` would stop the game on some errors, so Core
  turns its auto-abort off around its own calls (and back on after).
- The start line says `Core 0.5 loaded (build 0.5.2, settings saved)`.
- Tested in Fritchii v5.8.4: settings changed in the menu came back after closing and reopening
  the emulator, and the file was written to `sdmc\kaegae\settings.txt`.

## Core 0.5.1 (11 November 2026)

Same API (0.5), a fix in Core only: mods need no rebuild.

- **The game could hang** (freeze for good, no crash) a few seconds after an area loaded, with
  Core 0.5, Slopped Up Sloperina and Mouse Grab on. Core's locks only spun while waiting; the game
  runs threads of different priorities on one core, so a thread spinning on a lock held by a
  lower-priority one kept it from ever running again. 0.5 takes these locks far more often (it
  looks at every actor's movement update to find Link), so it hit this often. Locks now spin
  briefly and then sleep between tries. Tested in the game: no hang in 7 minutes of play with area
  loads, levitate, and Link ragdolled and thrown six times.
- The start line in the log says `Core 0.5 loaded (build 0.5.1, locks sleep)`.

## Draft 0.9, API 0.5 (11 November 2026; tested in the game the same day, with Core 0.5.1)

Link, from Core.

- **`player_move`** (`kae_on_player_move`): Link's own movement update, with a `KaePlayer` (his
  actor, player object, character controller, its physics body, his position). This is the event
  the design called `player_update`.
- **`kae_player_of(actor)`** for an `actor_move` function that needs to tell Link from other actors.
- **`kae_player_move`**, **`kae_player_velocity`**, **`kae_player_set_velocity`**: the game's own
  character controller move, and its body's velocity. `kae_has("player")`,
  `kae_has("event.player_move")`.
- The walk from an actor to Link, which Slopped Up Sloperina, Mouse Grab and FPV Drone each wrote
  out with their own offsets, is now in Core once (`core/player.c`), and its offsets are fields of
  the symbol pack (`Actor.components`, `Player.movement`, `Cct.body` ...), so a pack for 1.0.0 covers
  every mod at once. New pack entries: `vtable.CctBody` and those fields. `CctBody.velocity`
  (`+0xE0`) is from sloperinaGZ's write-up and has not been checked against main by us; Core
  refuses values that can't be a speed.
- **Slopped Up Sloperina 0.2.0** uses these and has no game offset left in it. Levitate now takes
  away Link's falling speed every update he is held up (0.1.0 only lifted him, and gravity won).
- Mouse Grab is rebuilt for API 0.5 from the same source (it still finds Link itself).
- API 0.5: mods built for 0.4 need a rebuild.

## Draft 0.8: the new names (11 November 2026)

No change in behaviour. The standard **Kaepora** is now **KaeGae**, Kaepora Core is **KaeGae Core**,
and Super Sloperina is **Slopped Up Sloperina**. Older entries below use the new names too.

- Mod ids: `kaepora.core` → `kaegae.core`, `kaepora.hello` → `kaegae.hello`, `kaepora.built` →
  `kaegae.built`, `kabosune.super-sloperina` → `kabosune.slopped-up-sloperina`. A manifest that
  requires `kaepora.core` must say `kaegae.core` now.
- Files: `tools/kaegae.py` (was `kaepora.py`) and `tools/kaegae_*.py`, `api/include/kaegae.h` (was
  `kaepora.h`: change the `#include`), `tests/test_kaegae_*.py`, `mods/slopped-up-sloperina/`.
- Release zips: `kaegae-test.zip`, `kaegae-hello-without-core.zip`, `slopped-up-sloperina.zip`.
- The log prefix is `kaegae:`; environment variables `KAEGAE_TARGET`, `KAEGAE_LOAD_DIR`.
- Kept: the `kae_*` functions, `KAE_*` names and `Kae*` types, so a mod's code only needs the new
  `#include`. Modules built before the rename still link to the new Core.

## Draft 0.7: the tools for levels 1 and 2 (11 November 2026)

No change to Core or its API. Everything here runs on a PC.

- **`tools/kaegae.py`**: `check` (which installed mods can't be on together, and why), `install`
  (check first, then copy), `remove`, `list`, `inspect` (what a patch writes and whose space that
  is), `init` (write a `mod.toml` for an existing mod), `registry`, `targets`.
- **The manifest is specified**: [MANIFEST.md](MANIFEST.md). Changes from the draft example: the
  ranges a patch fills are `code` (was `cave`, since padding slots count too); `[modules]` names
  each `exefs/subsdkN`; `[relations] requires` takes a version (`"kaegae.core==0.3"`); romfs files
  need no listing.
- **The registry exists**: `registry/e0f3ccfa.toml` for 1.1.1, with the free spaces and every known
  claim, including mods outside the standard and the emulators' built-in patches.
  `registry/33fa6c2c.toml` for 1.0.0 holds the one claim known there.
- First Person and FPV Drone have manifests, and their zips carry them (the patches are byte for
  byte the same). `tools/kaemod.py` writes a manifest into every folder it builds.
- **A mod without Core in its folder**: `tools/kaemod.py <mod> --no-core`. `kaegae install` gives
  such a mod a free module slot. Not tried in the game yet.
- **`kaegae build`** makes one resource size table from the requests in every mod's manifest
  (`[[romfs-patch]] kind = "size-table"`), from the player's own dump, as a mod folder of its own.
  On a real dump it reproduces the table Slow King Zora v4 was given by hand.
- The emulator's folder is no longer assumed to be `%APPDATA%\eden`: Fritchii v5.8 moved to
  `%APPDATA%\fritchii`. The tools take `--target` or `--load-dir`; the docs name both.
- Found by the first real `check`: Fritchii v5.8.3's built-in "Water ripples at any frame rate"
  patch uses `main+0x3C46E00`, inside First Person's range. With First Person on, Fritchii leaves
  its fix out (its log says so). Recorded in the registry and the memory map; not resolved.

## Draft 0.6, API 0.4 (10 November 2026; tested in the game on 11 November)

The Mods menu runs inside Core.

- **The Mods menu** ([MODS-MENU.md](MODS-MENU.md)) opens with - and + together. It lists every mod
  with its version, switches a mod off and on with X (a mod that is off gets no events), and shows
  a mod's page of settings. While it is open the game sees no buttons or sticks, whatever a mod's
  input function does.
- **`kae_settings(name, items, count)`** gives the calling mod its page: toggles, choices, numbers,
  button bindings and actions (`KaeItem`). The mod reads `value` / `binding` from its own array;
  Core calls `changed` after the player changes one. **`kae_menu_open()`**, `kae_has("menu")`, and
  the button names `KAE_A` ... `KAE_DOWN`.
- The menu's code is `menu/kae_menu.c`, the same file the host tests build; inside Core it draws
  with `kae_draw_rect` and `kae_draw_text` instead of its own picture renderer.
- Not yet: settings aren't saved between runs, and the reminder line on the game's pause menu.
- API 0.4: mods built for 0.3 need a rebuild.

## Draft 0.5, API 0.3 (10 November 2026; tested in the game)

Text and small pictures.

- **`kae_draw_text`, `kae_text_width`, `kae_text_height`**: text in a built-in 8 x 16 font
  ([Spleen](https://github.com/fcambus/spleen) by Frederic Cambus, BSD 2-Clause, in
  `core/font/`), at whole-number scales. UTF-8; the font carries ASCII and Latin-1.
- **`kae_draw_image`**: a picture of 0xAARRGGBB pixels at a whole-number scale. A pixel is drawn
  solid or left out (alpha below 0x80): made for pixel art such as cursors and icons.
- In the game (Fritchii v5.7, 1.1.1): Hello's text and picture show; NVN reports free command
  memory; 131 rectangles took 9028 bytes of command memory, about 69 bytes each.
- Both are drawn as rectangles, the one kind of drawing proven in the game, so nothing new is asked
  of the game's graphics library. Smooth text in the game's own font and pictures blended over the
  game are a later step behind the same functions.
- Core now takes up to 8192 rectangles a frame (128 before). It keeps to the amount of command
  memory per rectangle that is proven in the game, asks NVN how much room is left beyond that, and
  leaves rectangles out instead of overrunning. If the game's heap won't give the larger drawing
  memory (2.5 MB), Core falls back to the old amount. The log says how many command bytes the
  fullest frame took.
- The pack for 1.1.1 gains 38 symbols contributed by gleedgleed (the pouch, GameData, EventFlow,
  event requests, dungeon items, actor position and transform, the framework's frame function).
- `tests/test_kaegae_symbols.py` checks that a pack and its linker file agree, and fails when the
  linker file has a vtable, function or global the pack lacks.
- API 0.3: mods built for 0.2 need a rebuild (0.x versions don't mix).

## Draft 0.4, API 0.2 (10 November 2026)

Core is now its own module with a public API, instead of a skeleton compiled together with one mod.

- **API 0.2** (`include/kaegae.h`): `KAE_MOD`, `kae_register`; events `kae_on_frame`,
  `kae_on_input`, `kae_on_draw`, `kae_on_actor_move`, each with any number of subscribers in
  priority order; `kae_draw_rect`; `kae_sym`, `kae_field`, `kae_game_base`, `kae_game_version`,
  `kae_game_build`; `kae_has`, `kae_api_version`; `kae_motion_direction`; `kae_logf` / `KAE_LOG`;
  `kae_alloc` / `kae_free`; `kae_readable`.
- **Two ways to load a mod**, from the same source: its own module (`subsdk2` to `subsdk8`), or
  linked into Core's (`--bundle`). `tools/kaemod.py` builds both.
- **Symbol packs** exist: `symbols/<build>.toml`, compiled into Core. They also tell Core how to
  recognise each build. The pack for 1.1.1 has the first functions, vtables and fields.
- **Input without a patch**: Core wraps main's `GetNpadStates` and `GetNpadStyleSet` imports by
  name. That gives the `frame` and `input` events.
- A mod's imports from Core are weak, so a mod without Core loads and does nothing.
- Design changes: a mod's `start` runs at the first call from the game rather than "after every
  module is loaded" being detected some other way; the hook-point event for the movement update is
  called `actor_move` (it runs for every actor, not only Link); 0.x versions don't mix.
- Not yet: `kae_hook` and the hook-point generator, input bindings, config, text drawing, the
  `view` / `player_update` / `scene_change` / `pause_change` events, a pack for 1.0.0.

## Draft 0.3 (9 November 2026)

Both game versions, 1.0.0 and 1.1.1, are supported by the design.

## Draft 0.2

1.1.1 taken as the final game version.

## Draft 0.1

The first design: three levels, the manifest, the registry, Core. The Mods menu's code and tests.
