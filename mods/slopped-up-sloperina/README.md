# Slopped Up Sloperina

**Download: [slopped-up-sloperina.zip](https://github.com/Kabosune/oot-remake-modding/raw/main/releases/slopped-up-sloperina.zip)**, and [KaeGae Core](https://github.com/Kabosune/oot-remake-modding/raw/main/releases/kaegae-core.zip), which it needs (install both; see [Install](#install)).

[sloperinaGZ](https://github.com/PracticeROM/sloperina), PracticeROM's gz-style practice menu for the
Ocarina of Time remake, running as a mod on [KaeGae Core](../../api/README.md). It's their code
(release 0.0.4.2), ported: KaeGae Core starts it, runs it every frame, hands it the controller and
draws for it, so it sits next to other KaeGae mods instead of taking the game's hooks for itself.

**Licence: GPL-3.0-or-later** ([LICENSE](LICENSE)), because sloperinaGZ is. KaeGae Core and most
of the other mods are MIT; [Web Shooters](../web-shooters/README.md) and [Emotes](../emotes/README.md) are GPL-3.0 as well.

**Status, 22 December 2026: version 0.4.2.** Passes the module tests on game 1.0.0 and 1.1.1, also with the game's code unreadable.
Works in the game in Fritchii (22 December 2026, game 1.1.1, on KaeGae Core 0.9.4): it starts, the menu opens on the title screen and in play, a warp to Hyrule Field
works, and a changed setting is kept after a restart. Most of its other menus weren't tried with this version. **Not tried yet: a real Switch 2, Longshot, and game 1.0.0 in the
game.** Fritchii lets the game's code be read, so that run doesn't show whether the problem below is fixed on a console.

**0.4.2: the version check no longer reads the game's code.** Up to 0.4.1 the mod read a word of `main`'s code to tell the game version. That code is marked
execute-only, so a real Switch 2 probably refuses the read, and the mod then switched itself off ("unsupported Ocarina of Time build" in the log).
It now asks KaeGae Core which version runs, and still switches itself off on any but 1.0.0 and 1.1.1. From Core 0.9.4 that answer comes from `main`'s whole build ID;
older Cores only look at two addresses. On a console it needs **Core 0.9.4 or newer**: older Cores do the same kind of read themselves. Background: [switch2-hardware.md](../../docs/switch2-hardware.md).

0.4.1 works in the real game (22 December 2026, Fritchii, game 1.1.1, on KaeGae Core 0.9.4): the menu opens, moves, selects and goes
back, a warp to Hyrule Field works, and a changed setting is still there after a restart. Most of its menus and game 1.0.0 weren't tried
with that version.

0.4.0 worked too (12 November, Fritchii v5.8.4, game 1.1.1, on KaeGae Core 0.7), with its shortcuts rebindable on Core's page, keyboard keys and the button
prompts under its menu. 0.3.0, the first port, worked the same way on Core 0.6 (11 November). Its PC
emulator test passes too (it starts on game 1.1.1, opens and draws its menu, hides the controller
from the game while the menu is open). **Game versions 1.0.0 and 1.1.1** from KaeGae Core 0.8.4: the mod
keeps sloperinaGZ's offsets for both, and Core 0.8.4 is the first that runs mods on 1.0.0. It
started and its menu worked on 1.0.0 in Fritchii (17 November 2026). Its locks are 1.1.1 only.

**0.4.1 (22 December 2026): Longshot**, the native PC port. 0.4.0 crashes there at startup, because
Longshot has no SD card to mount. 0.4.1 keeps its files in Longshot's cache storage and reads the
controller through the function Longshot has. Elsewhere it does what 0.4.0 did. Its system calls also got complete
register lists ([why](../../docs/switch2-hardware.md)). It works on Longshot v4.0.0, v4.2.0 and nightly-1801 (22 December 2026,
game 1.1.1): the menu opens, a warp to Hyrule Field works, and a setting is kept after a restart. Most of its
other menus and cheats weren't tried there. Installing: [main README](../../README.md#installing-on-longshot-native-pc-recomp).

## What it does

What sloperinaGZ does; its [manual](https://github.com/PracticeROM/sloperina/blob/master/docs/MANUAL.md)
describes every menu. In short: warps to any map and entrance, inventory, equipment, quest items and
upgrades, story flags and dungeon items, cheats, Link's age, save / load position, levitate, watches
(position, speed, timers, any memory address), the input display, frame advance, a memory viewer,
the air walls and enemies' health shown in the world, the dive tests, translations of the menu.

- **Open the menu:** R + right stick down (gz's R + C-down). Same again to close it; B goes back.
- **Move:** D-pad up / down; change a value: D-pad left / right; **select: L**. The prompts under the
  menu show select, return and close as they're bound now. On a keyboard (from
  0.4.0, in an emulator): the arrow keys, Enter to select, Backspace to go back.
- **Rebind its shortcuts, or give them keyboard keys** (from 0.4.0): KaeGae Core's Mods menu (- and
  + together) → Slopped Up Sloperina. Twelve of them: open / close the menu, back, save / load
  position (R + D-up / down), levitate (L3), frame advance (L) and run (L + L3), the timer, the lag
  counter, the jump height and showing the watches.
- KaeGae Core's own Mods menu (- and + together) lists it and can switch it off; while that menu is
  open this one holds still.

## What's different from sloperinaGZ

- **Drawn by KaeGae Core in gz's style**, with Core's 8 x 16 font: the menu, watches, log and input
  display as panels of text, the air walls and enemy health bars as rectangles. sloperinaGZ's own
  look (the game's font, buttons, pictures and see-through backdrop, drawn with the game's UI shader)
  isn't there, so the settings menu has no "style" option. A background opacity of 0% means none;
  anything else is drawn solid, since Core can't blend yet.
- **No X / Y / Z locks.** They need sloperinaGZ's patch to main (stubs for the game's stores of Link's
  position), which this mod doesn't have.
- **Runs at a different moment of the frame:** Core's frame event (when the game reads the
  controllers), not sloperinaGZ's hook on the game's GameData unlock. Everything that changes the game
  goes through the same functions as in sloperinaGZ; whether all of them are as happy to be called
  from here is the main thing the first test in the game has to show.
- **Its own folder on the SD card:** `SloppedUpSloperina/` (settings, log, translations). If it has no
  settings yet it reads sloperinaGZ's `sloperinaGZ/settings.ini`, so yours carry over. On Longshot
  (0.4.1) the folder is in its cache storage, `cache/15/`, next to KaeGae Core's settings.
- The input display shows the sticks as two boxes instead of a drawing of the controller; items have
  no pictures.

## Install

Needs KaeGae Core 0.9 or later (0.9.4 or later on a real Switch 2; Cores 0.7 and 0.8 switch it off as built for a newer Core), installed once from its own download. Install both:

```
python3 tools/kaegae.py install releases/kaegae-core.zip releases/slopped-up-sloperina.zip
```

or copy both zips' folders into the emulator's mod folder for the game by hand (in Fritchii,
`%APPDATA%\fritchii\load\0400486024DEC000\`). It needs no `.ips` of its own. sloperinaGZ itself can
stay installed (tested: both run and both menus draw, sloperinaGZ's on top), but they're the same
menu on the same buttons, so it's simplest to turn one of them off.

## Changes to sloperinaGZ's sources

The GPL asks that changes are marked. `src/` is sloperinaGZ's `src/ootgz/` at release 0.0.4.2
(commit `0cc9c8f`), with:

- **Left out:** `nvn.c`, `gpuui.c`, `nativeui.c`, `overlayui.c`, `uishader.c`, `scenedepth.c`,
  `gamefont.c`, `gameimage.c`, `gamefile.c`, `astc.c`, `zstd.c`, `font.c`, `got.c`, `crt0.S` and
  `third_party/` (their drawing, their GOT hooks and module start).
- **New:** `kaedraw.c` / `kaedraw.h` (drawing the published panels and rectangles with Core),
  `platform_extra.c` (`sqrtf`, and `gameimage_lost` for the left-out pictures), `build_info.h`
  (versions, made by their Makefile there).
- **Changed:** `ootgz.c` (start and frame from Core's events; no patch checks; the game version from Core), `input.c` / `input.h`
  (the game's copy of the controller edited in Core's input event instead of through main's GOT;
  gz's shortcuts as bindings on Core's page, with keys, and the keyboard in the menu),
  `position.c` / `levitate.c` / `watches.c` (the shortcuts read as those bindings),
  `lock.c` (locks off), `gfx.c` / `settings.c` / `menus.c` (gz's style only; the text size choices),
  `sdfs.h` (the SD card folder; Longshot's cache storage, with `settings.c` / `settings.h`), `menus.c` / `settings.c` / `sys.c` / `memview.c` (the mod's name in
  titles and the log).

## How it's built

`python3 tools/kaemod.py mods/slopped-up-sloperina --no-core` (clang, as every KaeGae mod). sloperinaGZ's
game offsets for both versions stay its own table (`src/z64hd_builds.h`), rather than Core's symbol
pack. Which of the two is used follows from the build ID Core found (`kae_game_build`). The module test in `tests/test_kaegae_modules.py` runs
it against the fake game.

## Credits

- **sloperinaGZ** by PracticeROM: Kieran Monaghan, with Yves, FantaTanked, Ec1ipse, Tom Lube,
  waze3174, Meta // Cam, simonMettler2000, Volvagia ([their contributors](CONTRIBUTORS-sloperinaGZ.md)
  and [thanks](THANKS-sloperinaGZ.md)). All of the practice menu is their work.
- KaboWabo/Kabosune (me :3): the port's idea, direction, in-game testing
- AI assistance (Claude Opus 5.5): the port to KaeGae Core
- AI assistance (Claude Opus 5.6): the version check in 0.4.2
