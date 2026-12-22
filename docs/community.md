# Community projects (as of 21 December 2026)

The game came out on 5 November 2026, and things are moving daily. Links go to each project's own
page, which is where to check what's current. What a project does is taken from its own page unless
it says we tried it.

## Running it

| Project | What | Notes |
|---|---|---|
| [zortos293/Lichii](https://github.com/zortos293/Lichii) | Switch 2 emulator (Eden / yuzu family) | loads exefs IPS and romfs mods from `load/<title id>/`; has built-in OoT patches |
| Fritchii | a Lichii build with OoT visual fixes | what this repo's mods are tested on |
| [ItsNotRexed/Hookshot](https://github.com/ItsNotRexed/Hookshot) (v3.0.2, GPL-3.0) | static recompilation to native Windows / Linux | the old NotRexed/Hookshot link is gone. Has cheats (free camera, flight, teleport, inventory) whose findings this repo builds on |
| [Longshot](https://git.magicbean.dev/MagicBeanDev/Longshot) (v4.2.0, GPL-3.0-or-later) | native PC static recompilation (a continuation of Hookshot) | loads exefs `subsdk*` modules and `.ips` patches. KaeGae Core 0.9.2 and the KaeGae mods ran on v4.0.0 with game 1.1.1 (`e0f3ccfa`, open the Mods menu with `L + +`). Core 0.9.2 and a 0.9.3 test build also ran on v4.2.0 and nightly-1801. Newer Cores: [README](../README.md#installing-on-longshot-native-pc-recomp) |
| [Triforce](https://triforceproject.com) ([source](https://git.triforceproject.com/triforce/source)) | another native port by static recompilation | [NX2navi](https://github.com/tangerineturtle1/NX2navi) (last release 0.12.0, 15 November) merged into it and is no longer developed. [TechPowerUp](https://www.techpowerup.com/354592/zelda-ocarina-of-time-remake-gets-a-native-pc-port-through-static-recompilation) |
| [cheemu21/kid-with-sword-remake](https://github.com/cheemu21/kid-with-sword-remake) | native iPhone / Mac app (nxnative fork) | |
| [riyadhHDA/wichforks](https://github.com/riyadhHDA/wichforks) | guide to which emulator fork to use for which game | |

## Mods

| Project | What |
|---|---|
| [craftycorvid/oot-mod](https://github.com/craftycorvid/oot-mod) | ultrawide 21:9 / 32:9 (IPS32) |
| [TheCraZyDuDee/Ocarina-of-Time-Remake-Mods](https://github.com/TheCraZyDuDee/Ocarina-of-Time-Remake-Mods) | fixed 30 / adaptive / variable FPS (IPS32) |
| [PracticeROM/sloperina](https://github.com/PracticeROM/sloperina) (sloperinaGZ) | a gz-style practice menu: warps, inventory, cheats, watches, memory viewer, frame advance. A `subsdk9` module plus a small IPS. v0.0.20 (19 December) is for 1.0.0 and 1.1.1. A user reports it running on a real Switch 2 ([issue 20](https://github.com/PracticeROM/sloperina/issues/20)) through [ns2jb-gz-loader](https://github.com/JakeButf/ns2jb-gz-loader) (GPL-2.0). Its `docs/FINDINGS.md` documents the game's data ([our summary](sloperina-findings.md)) |
| this repo | see the [mod list](../README.md#mods) |

## Tools

| Project | What |
|---|---|
| [KillzXGaming/Switch-Toolbox](https://github.com/KillzXGaming/Switch-Toolbox) | opens models and textures (needs the game's `ZsDic.pack.zs`, see [romfs.md](romfs.md)) |
| [TKVSC - Ocarina of Time](https://gamebanana.com/tools/24818) | an extension for TKVSC, the Tears of the Kingdom tool for audio, texture and text files; works on this game's dump (any update) |
| [SebaaMG/ns2jb-modloader](https://github.com/SebaaMG/ns2jb-modloader) | loads romfs / exefs mods on a jailbroken Switch 2 |
| [ouncebrew/kaihen](https://github.com/ouncebrew/kaihen) (kaiHEN, 20261201.1) | custom firmware for Switch 2 with its own mod loading from the SD card, added `subsdk` modules included |
| [ClaudioSchmidt/hsml](https://github.com/ClaudioSchmidt/hsml) (HSML 2.1.5, MIT-0) | code mod loader and one shared mod menu, for the PC ports and emulators; game 1.1.1 |
| [glinesbdev/ocarina-forge](https://github.com/glinesbdev/ocarina-forge) (0.2.0, MIT) | turns your dump into a Godot project for editing maps, and exports Longshot mods |
| [KeroJester's OoT Remake Map Tools](https://github.com/KeroJester/HookshotMods/blob/main/blender/README.md) (0.17.2, experimental, GPL-3.0) | Blender add-on that edits the game's maps and builds new ones, for Longshot and Hookshot |
| [RESTBL Calculator](https://gamebanana.com/tools/24830) (AGPL-3.0) | makes the resource size table for your mods, for every game version |
| [BladesawStudios/BfresStudio](https://github.com/BladesawStudios/BfresStudio) (0.0.5-alpha, AGPL-3.0) | model viewer and editor that lists this game; imports and exports glTF. An early alpha |

## Background

- [tustin2121/OoT26-docs](https://github.com/tustin2121/OoT26-docs): glitches, file formats and what changed in each game version. It shows no licence, so link to it rather than copying.
- Engine: ModuleSystem, as in Tears of the Kingdom ([reported](https://mynintendonews.com/2026/11/06/zelda-ocarina-of-time-remake-codenamed-owl-it-uses-modulesystem-game-engine-same-used-for-zelda-tears-of-the-kingdom/) from oatmealdome's findings).
- [MacNativeGames issue #1773](https://github.com/ly05010419/MacNativeGames/issues/1773): notes from bringing the game up on another runtime (ZBIC, boot, NVN2).
