# Running on a real Switch 2

What it takes for KaeGae Core and the mods to run on a console instead of an emulator, for
[issue 2](https://github.com/Kabosune/oot-remake-modding/issues/2). Written 21 December 2026 from the source code of the
loaders, public documentation, our shipped zips and the 1.1.1 `main`, `rtld` and `sdk`. **Nothing here was run on a console**: the only console
results are the tester's reports in the issue.

Each claim is marked **confirmed** (read directly in a file or source), **likely** (the evidence points one way, not seen on a
console) or **unknown**.

## Short version

- **Most likely cause of both reported crashes: our code reads the game's code as data, and the console doesn't allow that.** 1.1.1's
  `main` is marked execute-only: the processor may run its code, but reading it as data is an error. Emulators seem to let the
  read through.
- Core does such a read at the very start, before its first log line. First Person 1.x did its first one on the R3 press.
  That fits when each of them crashed.
- **Core 0.9.2 has a second likely startup crash right behind it:** it expects system calls to leave some processor
  registers alone, and a console's kernel probably clears them ([details](#2-registers-lost-in-a-system-call-likely-the-next-crash)).
  Fixing only the code reads would most likely have given another crash at the logo.
- **The debug log is not the cause**, and the NSO header fix probably wasn't either. See [corrections](#corrections-to-what-we-told-the-tester).
- **Core 0.9.4 changes both** ([what changed](#fixes-in-core-094)). It works in Fritchii on 1.1.1 (22 December 2026). **Nobody has run it on a
  console, so whether it stops the crash isn't known.** Next is [one test on a console](#4-tests-for-the-tester), with
  [`kaegae-core-0.9.4-kaihen.zip`](../releases/hardware-test/kaegae-core-0.9.4-kaihen.zip).
- **The older kaiHEN zips are outdated:** `kaegae-core-kaihen-load-only.zip` and `kaegae-core-kaihen-no-debug-log.zip` are Core 0.9.2, and `no-debug-log`
  has both faults. They are only still there because issue 2 links to them.

## 1. kaiHEN since 28 November

Checked: `main` at [`94ad64a`](https://github.com/ouncebrew/kaihen/tree/94ad64a5ee27e68bcd3e2f5610e97c1947a8873f)
(19 December) and the newest release,
[20261201.1](https://github.com/ouncebrew/kaihen/releases/tag/20261201.1).

| Claim | Mark | Evidence |
|---|---|---|
| `.ips` patches on ZBIC-compressed files are still skipped | confirmed | [`codefs_nso.cpp`](https://github.com/ouncebrew/kaihen/blob/94ad64a5ee27e68bcd3e2f5610e97c1947a8873f/layeredfs/codefs_nso.cpp) returns `UnsupportedCompression`; the [README](https://github.com/ouncebrew/kaihen/blob/94ad64a5ee27e68bcd3e2f5610e97c1947a8873f/layeredfs/README.md) says so too. Only the licence header of that file changed since 28 November |
| It affects this game | confirmed | Our 1.1.1 `main` has flags `0xFF`, which includes ZBIC. Someone else hit it with 1.1.1 too: [kaiHEN issue 50](https://github.com/ouncebrew/kaihen/issues/50) |
| An added `subsdk1` is still accepted. Since 20261201 kaiHEN renumbers a mod's modules into the next free slots | confirmed | `numberModules` in [`codefs_view.cpp`](https://github.com/ouncebrew/kaihen/blob/94ad64a5ee27e68bcd3e2f5610e97c1947a8873f/layeredfs/codefs_view.cpp). The game has `subsdk0`, so ours stays `subsdk1` |
| Builds newer than 20261201.1 add kaiHEN's own `attach` module to every Switch 2 game by default | confirmed | `attach` is `0` in the [release's settings](https://github.com/ouncebrew/kaihen/blob/20261201.1/hen/README.md) and `1` on [`main`](https://github.com/ouncebrew/kaihen/blob/94ad64a5ee27e68bcd3e2f5610e97c1947a8873f/hen/README.md) |
| `attach` can crash some games | confirmed for the games listed there, unknown for this one | [kaiHEN pull request 80](https://github.com/ouncebrew/kaihen/pull/80), open |

**Is the workaround (a patched, uncompressed `main` in `exefs/`) still needed?** For anything that needs our `.ips` under
kaiHEN: yes (**confirmed**). ns2jb-modloader unpacks ZBIC itself and doesn't need it.

**Is it correct as we described it?** The folder is right, but the description left out (**likely**, from the file format):

- The header flags must match the new file: compression bits off, and the hash bits off or the hashes recalculated.
- Clearing the execute-only bit (`0x40`) as well should make `main`'s code readable. That would hide the crash described
  below, so a test with such a `main` doesn't show that Core is fixed.
  [ns2jb-gz-loader](https://github.com/JakeButf/ns2jb-gz-loader) does clear it when it patches `main`
  ([`nso_transform.cpp`](https://github.com/JakeButf/ns2jb-gz-loader/blob/main/launcher/source/nso_transform.cpp), GPL-2.0: link to it,
  don't copy it), and a sloperinaGZ user reports that practice menu working on a console with it (**confirmed** that both say so).
  sloperinaGZ also reads a marker in `main`'s code. That fits the explanation below but doesn't prove it: nobody says why the flag
  is cleared.
- The patched `main` is a game file. Each player has to make it from their own dump. It can never be in a zip of ours.

A better way in the long run: from 20261201, kaiHEN can write to a game's code on request of a module in that game
(`KaihenRoCommand_WriteCode`). [exlaunch-ounce](https://github.com/ouncebrew/exlaunch-ounce) uses it. Core could place its own
hooks that way, with no `.ips` and no replaced `main`.

## 2. The claims in the last issue comment

Read from the zips in `releases/hardware-test/` at that time (the older ones), not from the build script.

| Module | Header fields `0x1C`, `0x2C` | `svc 0x27` | BTI / PAC instructions | Hashes |
|---|---|---|---|---|
| `kaegae-core-kaihen-load-only` | 0, 0 | none | none | correct |
| `kaegae-core-kaihen-no-debug-log` | 0, 0 | none | none | correct |
| `mouse-grab-load-only` (older) | 1, 1 | one, never reached | none | correct |
| `mouse-grab-no-debug-log` (older) | 1, 1 | none | none | correct |

So both kaiHEN zips are what we said they are (**confirmed**). The reasons we gave hold up less well:

- **NSO header: fine to have fixed, probably not the crash.** kaiHEN's `InvalidNso` check only runs on a file that has a
  matching `.ips`, and ours has none (**confirmed**,
  [`codefs_ips_runtime.cpp`](https://github.com/ouncebrew/kaihen/blob/94ad64a5ee27e68bcd3e2f5610e97c1947a8873f/layeredfs/codefs_ips_runtime.cpp)).
  The common homebrew tool [`elf2nso`](https://github.com/switchbrew/switch-tools/blob/22756068dd0ed6ff9734c59cb4f99ebd3f62555b/src/elf2nso.c)
  writes the same `1, 1`, and kaiHEN builds its own `attach` module with a tool of that name. Whether Nintendo's loader minds is
  **unknown**, but this makes it **unlikely**.
- **`svcOutputDebugString`: not the crash.** The game's own `main.npdm` lists `0x27` among the system calls it may make
  (**confirmed**). It also lists every other call Core makes (`0x06`, `0x0B`, `0x1E`, `0x29`).
- **BTI: very unlikely.** Our modules contain no BTI instructions, aren't built with `-mbranch-protection`, and 1.1.1's `main`
  has no BTI instructions either (**confirmed**). [Switchbrew](https://switchbrew.org/wiki/Security_Mitigations) describes
  return-address signing for games, which doesn't affect code that doesn't use it.
- **`main`'s GOT being read-only: unlikely.** The import slots Core changes (`0x4CBF5B8`..`0x4CBF710`) lie inside the range
  that `main` gives as "read-only after relocation" (`0x484D000`..`0x4CD0000`). But `main`'s start code only makes
  `0x484D000`..`0x4CBF000` read-only, because `main` binds its imports on first use, and `rtld` has to write each slot then
  (**confirmed** in the 1.1.1 `main`, `rtld` and `sdk`; not seen on a console). Checking that a slot is writable before
  changing it is still a sensible safeguard; kaiHEN's own frame counter does so.

## 3. What can fail on a console but pass on an emulator

Numbers 1 to 4 could crash the game at startup, the most likely first. Numbers 5 to 7 come later in the game. "Core" here is
0.9.2, the last release before the fixes.

### 1. Reading `main`'s code (likely the crash)

| Evidence | Mark |
|---|---|
| 1.1.1's `main` has flag `0x40`; two format references call it execute-only memory: [Switchbrew](https://switchbrew.org/wiki/NSO0), [nintendo-formats](https://nintendo-formats.com/libs/switch/nso0.html) | confirmed |
| Switchbrew says newer Switch 2 games may use it, for the main module only | confirmed that it says so |
| The game's 15.8 million code words contain no load that reads a constant from the code section, which is what a compiler does for execute-only code | confirmed |
| The game's own `rtld` and `sdk` expect that a module's code can't be read: they ask the system for its permissions and then take the module header from the start of its read-only data instead. `main` has a copy of its header there (`1, 0x5C`; 1.1.1 at `0x3C47000`, 1.0.0 at `0x3BE7000`). Nintendo wouldn't need that if the console let the read through | confirmed (the code and the copies); that the console refuses the read is still only likely |
| Core reads `main + 4`, in the code section, at startup (`api/core/core.c:17`), before its first log line | confirmed |
| First Person 1.x keeps its number constants in the code section. The first one is read right after the R3 check, **before** the keyboard read and with either hide setting. Both First Person test zips still have them | confirmed |
| ns2jb-modloader keeps flag `0x40` when it patches `main` ([`lazy-nso.c`](https://github.com/SebaaMG/ns2jb-modloader/blob/50d473e/native/lazy-nso.c)), so First Person ran with it | confirmed |
| The console really refuses these reads for this game | likely |

What speaks against it: exlaunch-ounce only recognises modules whose code is readable, and one of its source comments
mentions this game. Its notes don't say which game its full test ran on, or that it read `main`'s code. One crash code would
settle it: `2168-0002` (data abort) fits this explanation, `2168-0008` would be a forbidden system call.

Three files in Core did it: `core.c:17`, `imports.c:37` (`module + 4`) and `hooks.c:38` and `45` (the check for our own patch). The
mods' own code wasn't searched completely; Slopped Up Sloperina's was, for 0.4.2 (its version check was the only such read made on its own).

### 2. Registers lost in a system call (likely the next crash)

A compiler keeps values in processor registers across a system call unless the code says which ones the call changes. Our lists
named only `x1`-`x7`, or nothing.

| Evidence | Mark |
|---|---|
| Atmosphere's kernel returns from a system call with `x8`-`x17` set to 0. If the thread was switched out during the call, `v0`-`v7` and `v16`-`v31` are 0 too ([source](https://github.com/Atmosphere-NX/Atmosphere/blob/master/libraries/libmesosphere/source/arch/arm64/svc/kern_svc_handlers_asm.s), labels 5 to 7) | confirmed |
| Core 0.9.2, started in the module tests on the real `main` of 1.1.1 and of 1.0.0 with those registers cleared, reads a bad address at `subsdk1+0x7bb8`. That is the setup of the Mods menu, still at startup | confirmed |
| Core's memory check (`kp_readable`), its locks, FPV Drone 2.x and Mouse Grab had the same mistake | confirmed in the built modules |
| Nintendo's Switch 2 kernel clears them too | likely |

The call in the Mods menu's setup only came with Core 0.9.2, so this doesn't explain the crash of older Cores.

### 3. A module header that is too short (a real fault, but not a crash cause in this game's own code)

Our `MOD0` header (`api/core/crt0.S`) ends after the module object. Newer SDK modules have six more fields
([Switchbrew](https://switchbrew.org/wiki/MOD)). In our modules, text strings sit where those fields should be
(**confirmed**). kaiHEN's `attach` had the same fault: when a game asked for its list of modules, the SDK used that data as
offsets and the game crashed ([pull request 80](https://github.com/ouncebrew/kaihen/pull/80)).

An earlier version of this page called this a possible crash cause for us too. It isn't one through the game's own code:

| Evidence (1.1.1's `rtld` and `sdk`) | Mark |
|---|---|
| Both read a module's first word. If it is 0 they treat the module as the older kind, and the `sdk` then doesn't use the six new fields when it is asked for a module's name (`nn::ro::GetModuleName`) | confirmed |
| `rtld` reads only the first seven words of such a header | confirmed |
| The first word of our modules is 0 (`crt0.S`), in the released ones too | confirmed |
| kaiHEN's `attach` or another tool reads the six fields without looking at that word | unknown |

The complete header stays: it is small, and right for anyone who reads it.

### 4. A read-only import table (unlikely)

See section 2. The game's own code leaves these slots writable. If something else locked them, Core's first write would crash
the game.

### 5. NVN drawing (unknown)

Core uses the function list and object layout of the first Switch, with oversized objects. Alignment rules, memory flags or
command sizes may be stricter on the console. This would show later: at the first drawn frame, not at the logo.

### 6. Mouse and keyboard (likely harmless at startup)

- Core sets up the keyboard before reading it, so the abort we feared shouldn't happen.
- Mouse Grab reads the mouse without setting it up itself. It relies on the game having done so.
- Whether Joy-Con 2 mouse mode arrives through `GetMouseStates` is **unknown**. The game also imports separate `Nmouse` and
  `Jcms` functions, so the cursor may simply not move.

### 7. Saving settings (likely fails, without a crash)

Core opens the SD card with `MountSdCardForDebug`. A shipped game may not have that permission. Core turns the
stop-on-error behaviour off around the call, so the expected result is only that settings aren't remembered.

### Low risk

- **Code signing:** an added module isn't refused as such. Mods with their own `subsdk` run on consoles
  ([kaiHEN issue 68](https://github.com/ouncebrew/kaihen/issues/68)). The signed file is `main.npdm`, which we don't replace.
- **Relocations:** only three common types, all supported by `rtld`.
- **Cache maintenance:** Core never writes code while the game runs, so none is needed. That changes if it starts to use
  kaiHEN's code writing.
- **Memory:** about 1.3 MB of its own, plus up to 2.5 MB from the game's heap once drawing starts.
- **Distance between modules:** on a console `main` and `subsdk1` can be over 300 MB apart (issue 68), too far for a direct
  jump. Core goes through full pointers, so it isn't affected.

## Fixes in Core 0.9.4

Seen in Fritchii on 1.1.1 (22 December 2026): the game starts, all three hook points are in place, and the mods that use them work. That shows the changes
don't break an emulator. It doesn't show that they help on a console, because Fritchii lets Core read `main`'s code. Not tried: game 1.0.0 in the
game (its module tests pass) and a real Switch 2.

1. **Core doesn't read `main`'s code to start.** The symbol packs already hold the place of `MOD0`, which is in readable memory:
   Core checks with `svcQueryMemory` that it can be read, then looks for `MOD0` there, and `imports.c` uses the same address.
   From there it also reads `main`'s own build ID and compares all 20 bytes with the symbol pack, so a small update that
   leaves both places where they were isn't taken for a version Core knows.
2. **Hook points work when the code can't be read, but only with this Core's own `.ips`.** The patch now also writes a 16-byte marker
   into the zero padding after `main`'s read-only data, which Core can read ([memory map](memory-map.md#marker-in-the-read-only-padding)). The marker is a hash of the
   hook stubs, and Core's module is built with the same bytes. Without it the hook points stay off: the `.ips` is missing, was
   skipped by the loader, or belongs to another Core, whose stubs may hand their arguments over differently (Core 0.9.3 and
   newer with 0.9.2's `.ips` would have crashed at the first camera update). With it they are on, and the log says `NOT CHECKED`:
   the marker doesn't show whether another mod patched the same place. Off means that seven mods don't run (First Person 2, FPV Drone 2,
   Equip Anything, Flashlight & Lantern, Mouse Grab, Moon Jump, Speedometer) and Adventure Log doesn't count distance.
3. **Complete register lists** for every system call in Core, the SDK, FPV Drone 2.x, Mouse Grab and Slopped Up Sloperina (`api/include/kae_svc.h`).
   Mods built as their own module need a rebuild to get theirs.
4. **A complete `MOD0` header** in `api/core/crt0.S`: an empty read-only range, a module name and the build ID.
5. **An import slot is only changed if it is writable;** otherwise that feature stays off. This is a safeguard: the slots should
   be writable. If they aren't, the game starts without a Mods menu instead of crashing.

`tests/test_kaegae_modules.py` runs everything a second time in a strict console mode (registers cleared, `main`'s code unreadable), and
`tests/test_kaegae_console.py` checks the built modules and can start Core on a real `main` (with the right `.ips`, an old one, another mod's and none). That catches new cases of 1 to 4. It can't
show what a console does.

## Still open

- **Whether the marker arrives on every loader.** The padding is inside `main`'s last read-only page but past the end of what its
  file stores, like the code padding that Core's stubs already use. It arrives in Fritchii (1.1.1, 22 December 2026: Core's log says
  `marker of this Core's .ips at main+0x484c100: found`). Not known for a console's loaders. If a loader leaves it out, a
  console has no hook points, and an emulator (where the code can be read) is not affected.
- **Whether Slopped Up Sloperina 0.4.2 stays on on a console.** Up to 0.4.1 it switched itself off where `main`'s code can't be read, because its version check read it. 0.4.2 takes the version from
  Core instead. It passes the module tests with the code unreadable, and works in Fritchii (1.1.1, Core 0.9.4, 22 December 2026). Fritchii lets the code be read, so that
  doesn't show the problem is fixed. A tester with a real Switch 2 has to check that it stays on and its menu opens, once Core itself starts there.
- **Only if a test shows that the slots can't be written**, which isn't expected: Core could export `nvnBootstrapLoader`
  and the controller functions under their own names. exlaunch-ounce's notes say `rtld` looks names up in load order and added
  modules come before `sdk`, so `main` should then be linked to Core directly. Not tried.
- **First Person 1.x and other code placed inside `main`:** build constants with instructions instead of loading them from
  the code section. First Person 2.x is a module of its own, whose code and data are readable.

## 4. Tests for the tester

For kaiHEN, on game 1.1.1. One step at a time, and only the steps the results ask for. **Don't use the older zips** `kaegae-core-kaihen-load-only.zip` and
`kaegae-core-kaihen-no-debug-log.zip`: they are Core 0.9.2.

| Step | Zip | When |
|---|---|---|
| **1. Core 0.9.4, no `.ips`** | [`kaegae-core-0.9.4-kaihen.zip`](../releases/hardware-test/kaegae-core-0.9.4-kaihen.zip): the same module as in the released `kaegae-core.zip` | first |
| **2. Load only** | [`kaegae-core-0.9.4-kaihen-load-only.zip`](../releases/hardware-test/kaegae-core-0.9.4-kaihen-load-only.zip): the same Core, but its start returns at once | only if step 1 crashes at the logo |
| **3. Hook points and First Person** | [`kaegae-core.zip`](../releases/kaegae-core.zip) and [`first-person.zip`](../releases/first-person.zip), and a `main` the tester patches | only if the menu opens in step 1 |
| **4. Slopped Up Sloperina** (optional) | step 1's zip, and `exefs/subsdk2` from [`slopped-up-sloperina.zip`](../releases/slopped-up-sloperina.zip) next to its `subsdk1` | only if the menu opens in step 1. R + right stick down should open its own menu |

### Before step 1, and again before each other step

1. Close the game.
2. Take these off the microSD card. Move them to a computer if you want to keep them.
   - **The whole folder `/kaihen/contents/0400486024dec000/`**, if it's there. It holds every kaiHEN mod for this game: an older `subsdk1`, other mods' modules, and a
     replaced `main`. An old `main` matters most, because it can hide the crash we're looking for.
   - In `/kaihen/exefs_patches/`, only the folders with KaeGae or First Person patches (in issue 2: `oot_kaegae-core` and `oot_first_person_no_keyboard`).
3. On a kaiHEN build newer than 20261201.1, turn `attach` off for the game, so that a crash can only be ours. In `/kaihen/config/kaihen.ini`:

   ```ini
   [game.0400486024dec000]
   attach = 0
   ```

### Steps 1 and 2: installing the zip

Unpack it and copy its `kaihen` folder to the root of the card, merging it with the `kaihen` folder there. Nothing needs renaming. The module has to end up
exactly here: `/kaihen/contents/0400486024dec000/exefs/subsdk1`. kaiHEN reads mods when a game starts, so it needs no restart itself. After a start, the last line of
`/kaihen/layeredfs/status.txt` names the folder the mods were read from: if it isn't the one above, the test didn't count.

| Step | Do | Result and meaning |
|---|---|---|
| **1** | Start the game, load a save, press `-` and `+` together | **Menu opens:** loading, import slots and drawing all work. Go to step 3 |
| | | **Game runs, no menu:** loading works. The import slots weren't changed: not found, or not writable. Find out which before having Core export the functions itself ("Still open"). No step 2 needed |
| | | **Crash at the logo:** note the error code, do step 2 |
| | | **Crash later, or when the menu opens:** drawing. Note the error code and stop |
| **2** | Start the game | **Runs:** the crash is in what Core does at startup. **Crashes:** the console doesn't accept the module itself. Note the error code |

In steps 1 and 2 the hook points are off, because kaiHEN skips our `.ips` for this game.

### Step 3: by hand

It can't be one zip of ours, because it needs a patched `main`, which is a game file. The tester makes it from their own dump: uncompressed, with all of Core's `.ips` in it (the
marker too) and the [header changes in section 1](#1-kaihen-since-28-november). Leave the execute-only bit (`0x40`) set, or the test says nothing about unreadable code. Put these three files in
`/kaihen/contents/0400486024dec000/exefs/`:

| File | From |
|---|---|
| `main` | the tester's own patched one |
| `subsdk1` | `kaegae-core.zip`, `exefs/subsdk1` |
| `subsdk2` | `first-person.zip`, `exefs/subsdk2` |

Load a save and press R3. First person switching on means the hook points work.

In the best case that is two starts of the game. The error code on the crash screen is worth more than another test.

**What was checked on a PC:** in the strict console mode, on the real `main` of 1.0.0 and 1.1.1, Core 0.9.4 starts without its `.ips` with the hook points off, and the load-only
module makes no system call and writes no memory (`tests/test_kaegae_console.py`). Neither zip has run on a console.

## Corrections to what we told the tester

- The debug log was not a likely cause: the game is allowed to make that system call.
- "kaiHEN rejects the file as `InvalidNso`" is wrong for our module. kaiHEN doesn't run that check on it.
- BTI isn't the next suspect, and we don't build with `-mbranch-protection=standard`.
- "If load-only boots and no-debug-log crashes, the GOT is read-only" doesn't follow. The read of `main`'s code comes earlier
  and explains the same result, and the game's own code leaves those slots writable.
- The keyboard was not a likely cause of the First Person crash. `first-person-no-keyboard` and
  `first-person-no-keyboard-no-hide` would probably crash on R3 as well, where their patch is applied.
- The `main` workaround needs the header changes listed in section 1.
- The kaiHEN explanation for "First Person does nothing" was right.

## What could not be checked

- Anything on a console, including whether execute-only is enforced for this game and what the crash codes were.
- Whether the SDK lists the loaded modules at startup. The game's `rtld` and `sdk` were only read for how they find modules
  and lock the import table.
- Nintendo's own loader, for its view of the old header values.
- 1.0.0's `main`: its flags are recorded as `0xFF` too ([game versions](game-versions.md)), but its code wasn't searched for constants.
- Nintendo's own kernel, for the registers it clears.
