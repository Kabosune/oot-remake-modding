# Community projects (as of 22 December 2026)

The game came out on 5 November 2026, and things are moving daily. Links go to each project's own
page, which is where to check what's current. Everything here was looked at on 21 or 22 December 2026.

**What a project does is its author's claim** unless it says we checked or tried it. We haven't run
most of these. "No licence shown" means link to it, don't copy it. Technical findings from these projects
are in [actors, items and quests](actors-items-quests.md), [What sloperinaGZ found](sloperina-findings.md)
and [game versions](game-versions.md).

## Running it

| Project | What | Notes |
|---|---|---|
| [zortos293/Lichii](https://github.com/zortos293/Lichii) | Switch 2 emulator (Eden / yuzu family) | loads exefs IPS and romfs mods from `load/<title id>/`; has built-in OoT patches. Newest build seen: 731 (20 December) |
| Fritchii | a Lichii build with OoT visual fixes | what this repo's mods are tested on. Newest seen: v6.5 (22 November) |
| [ItsNotRexed/Hookshot](https://github.com/ItsNotRexed/Hookshot) (v3.0.2, GPL-3.0) | static recompilation to native Windows / Linux | the old NotRexed/Hookshot link is gone. Has cheats (free camera, flight, teleport, inventory) whose findings this repo builds on |
| [Longshot](https://git.magicbean.dev/MagicBeanDev/Longshot) (v4.2.0, GPL-3.0-or-later) | native PC static recompilation (a continuation of Hookshot) with its own [mod API](#longshots-mod-api) | loads exefs `subsdk*` modules and `.ips` patches. KaeGae Core 0.9.2 and the KaeGae mods ran on v4.0.0 with game 1.1.1 (`e0f3ccfa`, open the Mods menu with `L + +`). Core 0.9.2 and a 0.9.3 test build also ran on v4.2.0 and nightly-1801. Newer Cores: [README](../README.md#installing-on-longshot-native-pc-recomp) |
| [Triforce](https://triforceproject.com) ([source](https://git.triforceproject.com/triforce/source)) | another native port by static recompilation | [NX2navi](https://github.com/tangerineturtle1/NX2navi) (last release 0.12.0, 15 November) merged into it and is no longer developed. [TechPowerUp](https://www.techpowerup.com/354592/zelda-ocarina-of-time-remake-gets-a-native-pc-port-through-static-recompilation) |
| [pixl27/ProjectReLink](https://github.com/pixl27/ProjectReLink) (v0.7.9.5, GPL-3.0) | recompilation | |
| [STS78721/OOT-MASTERSWORD](https://github.com/STS78721/OOT-MASTERSWORD) (0.3.0, GPL-3.0) | recompilation | knows game 1.1.3 |
| [Sacrappy/HeyListen](https://github.com/Sacrappy/HeyListen) (v0.4.4, GPL-3.0) | recompilation | |
| [NovaOOT/OOT-PC](https://github.com/NovaOOT/OOT-PC) (MIT, based on NX2navi) | recompilation with a debug menu | shows invisible walls, void-out zones, trigger zones and enemy health over the game. Last change 20 November |
| [seedds/nxnative](https://github.com/seedds/nxnative) (MIT) | several games on Apple devices | has the most detailed public notes on 1.1.3. [cheemu21/kid-with-sword-remake](https://github.com/cheemu21/kid-with-sword-remake) is an iPhone / Mac app made from it |
| [riyadhHDA/wichforks](https://github.com/riyadhHDA/wichforks) | guide to which emulator fork to use for which game | |

## Longshot's mod API

Longshot has its own mods, separate from `subsdk` modules: a folder with TypeScript and data, installed from
its mod list. They run on Longshot only, not on emulators or a console. For anyone writing one:
[actors](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding/actors.md),
[new content](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding/content.md)
(new actors, items and maps made as changed copies of the game's),
[items](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding/items.md), and the
[mod store](https://longshot-mods.magicbean.dev/).

Not merged when we looked, so it may change:
[campaigns](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3893) (a story of its own, chosen at the title
screen), the [mapmaking toolbox](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3949) (20 pull requests; its
author says it is being restructured) and [conversations as data](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3794).

## Mods

| Project | What |
|---|---|
| this repo | see the [mod list](../README.md#mods) |
| [PracticeROM/sloperina](https://github.com/PracticeROM/sloperina) (sloperinaGZ, GPL-3.0) | a gz-style practice menu: warps, inventory, cheats, watches, memory viewer, frame advance. A `subsdk9` module plus a small IPS. v0.0.20 (19 December) is for 1.0.0 and 1.1.1. A user reports it running on a real Switch 2 ([issue 20](https://github.com/PracticeROM/sloperina/issues/20)) through [ns2jb-gz-loader](https://github.com/JakeButf/ns2jb-gz-loader) (GPL-2.0). Its `docs/FINDINGS.md` documents the game's data ([our summary](sloperina-findings.md)) |
| [daurosk/oot-remake-multiplayer](https://github.com/daurosk/oot-remake-multiplayer) (Squadala!, v0.15.1, GPL-3.0) | online co-op, and playing as enemies you have beaten. Game 1.1.1. Its `docs/` folder is a large reference on actors, items and flags |
| [Heroes of Time](https://gamebanana.com/mods/752224) by Hotoni | co-op, and a roguelite mode with generated dungeons |
| [ReTracedGames' OcarinaVR](https://github.com/ReTracedGames/OcarinaVR) (GPL-3.0) | VR through OpenXR |
| [kuribox/OOT-SuperHeroBoostMod](https://github.com/kuribox/OOT-SuperHeroBoostMod) (MIT) | gameplay tweaks as a `subsdk9` module, plus a mod merger. `docs/RE-NOTES.md` has notes on hooks and the HUD |
| [craftycorvid/oot-mod](https://github.com/craftycorvid/oot-mod) | ultrawide 21:9 / 32:9 (IPS32) |
| [TheCraZyDuDee/Ocarina-of-Time-Remake-Mods](https://github.com/TheCraZyDuDee/Ocarina-of-Time-Remake-Mods) | fixed 30 / adaptive / variable FPS (IPS32) |

**Made with or for KaeGae:** [OcarinaPlayer](https://gamebanana.com/mods/747979) by WeslieRainbow (plays 302 songs on the
ocarina with real button presses; needs Core 0.9 or newer) and
[a custom build of Core 0.9.0](https://gamebanana.com/tools/25078) by PomPom500 (not ours, so its bugs aren't either).

### Randomizers

The ones we read target game 1.1.1. Even if you don't want a randomizer, these are the best public notes on where items are
and what they need.

| Project | What | Worth reading |
|---|---|---|
| [ootrando/ootrr](https://github.com/ootrando/ootrr) (v0.9.1, GPL-3.0) | web page and app, Archipelago | DevTools: 3D map, logic graph, and which scripts read and write each flag. `data/flag_names.tsv` has about 4,000 recovered flag names; `data/enemy_*.json` has enemy sizes, placements and weaknesses |
| [TurtIeSocks/zootr-nx](https://github.com/TurtIeSocks/zootr-nx) (v0.38.0, GPL-3.0) | app, Archipelago, plando, enemy shuffle | `enemies.toml`: what hurts each enemy, with the evidence for each line |
| [ItZPomme/OOTRR](https://github.com/ItZPomme/OOTRR) (MIT) | randomizer built on the PC | `docs/GAME_KNOWLEDGE.md` and `docs/FORMATS.md`, which mark each fact as seen in game, read from the files, or a guess |
| [hiKareeem/Clawshot](https://github.com/hiKareeem/Clawshot) (MIT) | randomizer | `plans/03-game-data.md`: chests, Gold Skulltulas, heart pieces, shops and gifts by area |
| [Mozencaz/OotrR](https://github.com/Mozencaz/OotrR) (MIT), [Goggles-of-Truth](https://github.com/AbyssDragonModding/Goggles-of-Truth) (Apache-2.0), [RAjeux/OOT-Remake-Archipelago](https://github.com/RAjeux/OOT-Remake-Archipelago) (GPL-3.0) | more randomizers and Archipelago links | not read in detail |

### Enemies, characters, items and quests

| Mod | What | Runs on |
|---|---|---|
| [Smart Enemies](https://github.com/fdelaesp/longshot-smart-enemies), [Nemesis](https://github.com/fdelaesp/longshot-nemesis), [Side Quest Log](https://github.com/fdelaesp/longshot-side-quest-log) by fdelaesp (MIT) | enemies that adapt to how you fight; named enemies who hunt you; a quest list in the pause menu | Longshot 4.1.0+ |
| [NPC Spawner / Custom NPCs](https://gamebanana.com/mods/751542) by merydiano | place characters of your own | Longshot |
| [Dark Future](https://gamebanana.com/mods/755930) by Blubbi | elemental enemies, patrols and a hidden boss in the adult Hyrule Field | see its page |
| [Stalchild Curfew](https://gamebanana.com/mods/745992) by squirrelstyx | changes Stalchild spawning through the files in our [enemy spawning](enemy-spawning.md) page | romfs |
| [No Hand Holding - Enemies](https://gamebanana.com/mods/744858) by kuledawg | harder enemies | see its page |
| [Majora's Mask](https://gamebanana.com/mods/740716) by Lunixx | a new wearable mask with its own side quest | game 1.1.1, emulators too |
| [Hard Mode: Biggoron's Forge Quest](https://gamebanana.com/mods/742264) by timeskip5 | a new quest | see its page |
| [Castle Town / Kakariko Bank](https://gamebanana.com/mods/756154) by jeremysolo, posted by a_cow_says | a bank for rupees | see its page |
| [Business Scrubs Sell Magic Beans](https://gamebanana.com/mods/746427) by Zelding37 | a new shop item | see its page |
| [Item Wheel & C-button Items](https://gamebanana.com/mods/752827) by PossibleYam | another way to pick items | see its page |

GameBanana had 299 mods for the game on 22 December, most of them outfits, models, textures and music.

## Tools

| Project | What |
|---|---|
| [Owl Object Map](https://objmap-oot.zeldamods.org/) | web map of every placed object |
| [Event viewer](https://eventviewer-oot.zeldamods.org/) | the game's event flows as graphs, in the browser |
| [OoTR Collision Viewer](https://oot-collision-viewer.hyrule-field-lab.workers.dev) | the maps' collision, in the browser |
| [oot26-save-editor](https://github.com/mrissaoussama/oot26-save-editor), [oot26-tools](https://github.com/mrissaoussama/oot26-tools) | save editor; collision and void viewer, and an actor list |
| [Text compare tool](https://jakebutf.github.io/oot-text-tool/) | the game's text, side by side |
| [glinesbdev/ocarina-forge](https://github.com/glinesbdev/ocarina-forge) (0.2.0, MIT) | turns your dump into a Godot project for editing maps, and exports Longshot mods |
| [KeroJester's OoT Remake Map Tools](https://github.com/KeroJester/HookshotMods/blob/main/blender/README.md) (0.17.2, experimental, GPL-3.0) | Blender add-on that edits the game's maps and builds new ones, for Longshot and Hookshot |
| [NoSkill's OoT Mod Studio](https://github.com/NoSkillTimbs/Oot-mod-studio) (beta, AGPL-3.0) | one app for models, audio, dialogue, characters' schedules and merging mods |
| [Greenhook Scene Editor](https://gamebanana.com/tools/25053) (CC BY-NC-ND), [3D Map Viewer](https://gamebanana.com/tools/25088) | scene editor for Longshot; map viewer |
| [Hyrule Editor & OoT Model Editor](https://gamebanana.com/tools/25343) (0.1.0 beta, CC BY-NC-ND) | model viewer and editor |
| [KillzXGaming/Switch-Toolbox](https://github.com/KillzXGaming/Switch-Toolbox) | opens models and textures (needs the game's `ZsDic.pack.zs`, see [romfs.md](romfs.md)) |
| [BladesawStudios/BfresStudio](https://github.com/BladesawStudios/BfresStudio) (0.0.5-alpha, AGPL-3.0) | model viewer and editor that lists this game; imports and exports glTF. An early alpha |
| [TKVSC - Ocarina of Time](https://gamebanana.com/tools/24818) | an extension for TKVSC, the Tears of the Kingdom tool for audio, texture and text files; works on this game's dump (any update) |
| [RESTBL Calculator](https://gamebanana.com/tools/24830) (AGPL-3.0) | makes the resource size table for your mods, for every game version |
| [OoT Remake Mod Merger](https://gamebanana.com/tools/24858), [Link's Toolbox](https://gamebanana.com/tools/24982) (MIT), [moose-modder's mod manager](https://github.com/moose-modder/oot-remake-mod-manager) (GPL-3.0) | merging and managing mods |
| [ClaudioSchmidt/hsml](https://github.com/ClaudioSchmidt/hsml) (HSML 2.1.5, MIT-0) | code mod loader and one shared mod menu, for the PC ports and emulators; game 1.1.1 |

### On a real Switch 2

| Project | What |
|---|---|
| [ouncebrew/kaihen](https://github.com/ouncebrew/kaihen) (kaiHEN, 20261201.1) | custom firmware for Switch 2 with its own mod loading from the SD card, added `subsdk` modules included |
| [SebaaMG/ns2jb-modloader](https://github.com/SebaaMG/ns2jb-modloader) (v0.3.5) | loads romfs / exefs mods on a jailbroken Switch 2 |
| [Ben216k/Chlorine](https://github.com/Ben216k/Chlorine) (GPL-2.0) | crash reporter for kaiHEN. Could tell us where a mod crashed on a console; not tried ([our notes](switch2-hardware.md)) |

### Guides

On GameBanana: [swapping models with Switch Toolbox](https://gamebanana.com/tuts/20479),
[the resource size table](https://gamebanana.com/tuts/20486), [cutscene videos](https://gamebanana.com/tuts/20551), and
Aster's texture and sound guides ([1](https://gamebanana.com/tuts/20573), [2](https://gamebanana.com/tuts/20575)).

## Background

- [tustin2121/OoT26-docs](https://github.com/tustin2121/OoT26-docs): glitches, file formats, what changed in each game version, enemy
  and boss health, damage tables, and a list of actors that can be spawned. It shows no licence, so link to it rather than copying.
- Engine: ModuleSystem, as in Tears of the Kingdom ([reported](https://mynintendonews.com/2026/11/06/zelda-ocarina-of-time-remake-codenamed-owl-it-uses-modulesystem-game-engine-same-used-for-zelda-tears-of-the-kingdom/) from oatmealdome's findings).
- [MacNativeGames issue #1773](https://github.com/ly05010419/MacNativeGames/issues/1773): notes from bringing the game up on another runtime (ZBIC, boot, NVN2).

**Looked for on 22 December and not found:** a game version after 1.1.3, a full decompilation, a zeldamods wiki for this
game, and a published all-new map that runs on emulators. A lot of the talk happens on Discord servers (PracticeROM, Magic
Bean, the randomizers', Squadala's), which we didn't read, so this list misses whatever is only there.
