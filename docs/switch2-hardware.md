# Running on a real Switch 2

What it takes for KaeGae Core and the mods to run on a console instead of an emulator, for
[issue 2](https://github.com/Kabosune/oot-remake-modding/issues/2). Written 21 December 2026 from the source code of the
loaders, public documentation, our shipped zips and the 1.1.1 `main`, `rtld` and `sdk`. **Nothing here was run on a console**: the only console
results are the tester's reports in the issue.

Each claim is marked **confirmed** (read directly in a file or source), **likely** (the evidence points one way, not seen on a
console) or **unknown**.

## Short version

- **Most likely cause of both crashes: our code reads the game's code as data, and the console doesn't allow that.** 1.1.1's
  `main` is marked execute-only: the processor may run its code, but reading it as data is an error. Emulators seem to let the
  read through.
- Core does such a read at the very start, before its first log line. First Person 1.x did its first one on the R3 press.
  That fits when each of them crashed.
- **The debug log is not the cause**, and the NSO header fix probably wasn't either. See [corrections](#corrections-to-what-we-told-the-tester).
- **Next:** fix Core first (three small changes, below), then ask for one test. The zips there now aren't worth the tester's
  time: `no-debug-log` still does the forbidden read.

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
- The patched `main` is a game file. Each player has to make it from their own dump. It can never be in a zip of ours.

A better way in the long run: from 20261201, kaiHEN can write to a game's code on request of a module in that game
(`KaihenRoCommand_WriteCode`). [exlaunch-ounce](https://github.com/ouncebrew/exlaunch-ounce) uses it. Core could place its own
hooks that way, with no `.ips` and no replaced `main`.

## 2. The claims in the last issue comment

Read from the shipped zips in `releases/hardware-test/`, not from the build script.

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

Numbers 1 to 3 could crash the game at startup, the most likely first. Numbers 4 to 6 come later in the game.

### 1. Reading `main`'s code (likely the crash)

| Evidence | Mark |
|---|---|
| 1.1.1's `main` has flag `0x40`; two format references call it execute-only memory: [Switchbrew](https://switchbrew.org/wiki/NSO0), [nintendo-formats](https://nintendo-formats.com/libs/switch/nso0.html) | confirmed |
| Switchbrew says newer Switch 2 games may use it, for the main module only | confirmed that it says so |
| The game's 15.8 million code words contain no load that reads a constant from the code section, which is what a compiler does for execute-only code | confirmed |
| The game's own `rtld` and `sdk` handle a module whose code can't be read: they then take the module header from the start of its read-only data. 1.1.1's `main` has that second header at `0x3C47000` | confirmed |
| Core reads `main + 4`, in the code section, at startup (`api/core/core.c:17`), before its first log line | confirmed |
| First Person 1.x keeps its number constants in the code section. The first one is read right after the R3 check, **before** the keyboard read and with either hide setting. Both First Person test zips still have them | confirmed |
| ns2jb-modloader keeps flag `0x40` when it patches `main` ([`lazy-nso.c`](https://github.com/SebaaMG/ns2jb-modloader/blob/50d473e/native/lazy-nso.c)), so First Person ran with it | confirmed |
| The console really refuses these reads for this game | likely |

What speaks against it: exlaunch-ounce only recognises modules whose code is readable, and one of its source comments
mentions this game. Its notes don't say which game its full test ran on, or that it read `main`'s code. One crash code would
settle it: `2168-0002` (data abort) fits this explanation, `2168-0008` would be a forbidden system call.

Three files in Core do it: `core.c:17`, `imports.c:37` (`module + 4`) and `hooks.c:38` and `45` (the check for our own patch). The
mods' own code wasn't searched completely.

### 2. A module header that is too short (likely a real bug, unknown whether this game trips on it)

Our `MOD0` header (`api/core/crt0.S`) ends after the module object. Newer SDK modules have six more fields
([Switchbrew](https://switchbrew.org/wiki/MOD)). In our modules, text strings sit where those fields should be
(**confirmed**). kaiHEN's `attach` had the same fault: when a game asked for its list of modules, the SDK used that data as
offsets and the game crashed ([pull request 80](https://github.com/ouncebrew/kaihen/pull/80)). `main` doesn't contain the name
of that function (**confirmed**), but the SDK has it and may call it itself (**unknown**). Even the load-only build has this fault.

### 3. A read-only import table (unlikely)

See section 2. The game's own code leaves these slots writable. If something else locked them, Core's first write would crash
the game.

### 4. NVN drawing (unknown)

Core uses the function list and object layout of the first Switch, with oversized objects. Alignment rules, memory flags or
command sizes may be stricter on the console. This would show later: at the first drawn frame, not at the logo.

### 5. Mouse and keyboard (likely harmless at startup)

- Core sets up the keyboard before reading it, so the abort we feared shouldn't happen.
- Mouse Grab reads the mouse without setting it up itself. It relies on the game having done so.
- Whether Joy-Con 2 mouse mode arrives through `GetMouseStates` is **unknown**. The game also imports separate `Nmouse` and
  `Jcms` functions, so the cursor may simply not move.

### 6. Saving settings (likely fails, without a crash)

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

## Suggested fixes (not made yet)

1. **Don't read `main`'s code.** The symbol packs already hold the place of `MOD0`, which is in readable memory: check with
   `svcQueryMemory` that it can be read, then look for `MOD0` there. Use the same address in `imports.c`. In `hooks.c`, leave
   the hook point off when the code can't be read.
2. **Complete the `MOD0` header** in `api/core/crt0.S`, as pull request 80 does for `attach`: an empty read-only range, a
   module name and the build ID, then zeros.
3. **Check that an import slot is writable** before changing it, and leave that feature off if it isn't. This is only a
   safeguard: the slots should be writable. If they aren't, the game starts without a Mods menu instead of crashing.
4. **Only if a test shows that the slots can't be written**, which isn't expected: Core could export `nvnBootstrapLoader`
   and the controller functions under their own
   names. exlaunch-ounce's notes say `rtld` looks names up in load order and added modules come before `sdk`, so `main`
   should then be linked to Core directly. Not tried.
5. **First Person 1.x and other code placed inside `main`:** build constants with instructions instead of loading them from
   the code section. First Person 2.x is a module of its own, whose code and data are readable.

An emulator can't prove fixes 1 to 3. Testing `main` with its code marked unreadable in the module tests would catch new reads.

## 4. Tests for the tester

Ask for nothing until fixes 1 to 3 are in. Then, one at a time, on 1.1.1, with no other mods for this game. On a kaiHEN build
newer than 20261201.1, turn `attach` off for the game, so that a crash can only be ours. In `sdmc:/kaihen/config/kaihen.ini`:

```ini
[game.0400486024dec000]
attach = 0
```

| Step | Do | Result and meaning |
|---|---|---|
| **1. Fixed Core, no `.ips`** | Start the game, load a save, press `-` and `+` together | **Menu opens:** loading, import slots and drawing all work. Go to step 3 |
| | | **Game runs, no menu:** loading works. The import slots weren't changed: not found, or not writable. Find out which before trying fix 4. No step 2 needed |
| | | **Crash at the logo:** note the error code, do step 2 |
| | | **Crash later, or when the menu opens:** drawing. Note the error code and stop |
| **2. Fixed load-only** (only after a crash at the logo) | Start the game | **Runs:** the crash is in what Core does at startup. **Crashes:** the console doesn't accept the module itself |
| **3. Fixed Core with its hooks, and First Person 2.x** | Press R3 in the game | Shows whether the hook points work. It needs hooks placed through kaiHEN, or a `main` the tester patches from their own dump |

In the best case that is two starts of the game. The error code on the crash screen is worth more than another test.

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
- 1.0.0's `main`: its flags are recorded as `0xFF` too ([game versions](game-versions.md)), but its code wasn't examined here.
