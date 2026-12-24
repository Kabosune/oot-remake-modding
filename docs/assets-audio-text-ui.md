# Audio, text, menus and cutscenes

How the game stores its sound, words, screens and cutscenes, what you can change today, with which tools, and what nobody has
worked out yet. Game 1.1.1, read on 22 December 2026. All links were seen that day.

How sure each statement is:

- **Checked**: we read it from the game's files (or its file list) with a script. Nothing on this page was tried in the game by us, except
  the menu text test in [romfs.md](romfs.md#text-toolsmsbtmodpy).
- **Author**: the linked project says so. "Author, in game" means they say they saw it work.
- **Guess**: we think so, and nobody has shown it.

The sound and font files were opened in a second round the same day; the numbers are [below](#what-we-checked-in-the-sound-and-font-files).
Not opened yet: `.blarc`, `.buil`, `.bslnk`, the movies and the music table. What this page says about their inside is **author**.

## What you can do today

| You want to | Can it be done? | With what | How sure |
|---|---|---|---|
| Change a line of text | yes | [msbtmod](romfs.md#text-toolsmsbtmodpy), TKVSC, OoT Mod Studio | seen in game by us |
| Add a new line of text | yes | a new label in the message file | file checked by us; in game by others |
| Translate the game | yes, by replacing one of the 16 languages | text, fonts and a few pictures | author: released translations |
| Swap a song or a sound | yes | TKVSC, or the Longshot mod API | author, in game |
| Add a song with a new name | yes, experimental | ootrando/ootrr's music packs | author |
| Swap spoken lines | yes | TKVSC | author: released mods |
| Change button icons and menu pictures | yes | TKVSC (see [textures](assets-textures.md)) | author: many released mods |
| Move, add or hide parts of a menu | yes, new | snaildev99's layout tool | author, in game |
| Swap a movie | yes | any AV1 or VP9 encoder | author, in game |
| Change or add a conversation | yes | Longshot patches, Ocarina Forge, evfl | author, in game on Longshot |
| Edit a real-time cutscene | read and write a whole file | evfl | nobody has shown one in the game |

## The files

Sizes and counts are from the 1.1.1 file list (**checked**). "Dict" is the zstd dictionary, see [romfs.md](romfs.md).

| Where | What | Count | Dict |
|---|---|---|---|
| `Sound/Resource/*.bars.zs` | sound banks | 1,152 | none |
| `Sound/Resource/Stream/*.bwav` | long sounds: `BGM_*` music 349, `SE_*` effects 8,474, `NV_*` gameplay voices 8,922 | 18,652 | not compressed |
| `Voice/Resource/<language>_*.bars.zs` | banks for spoken lines, 100 per voice language | 900 | none |
| `Voice/Resource/Stream/*.bwav` | spoken lines | 7,726 | not compressed |
| `SLink2/slink2.*.bslnk.zs` | which sound plays for what | 1 | |
| `Sound/Bgm/bgm.Product.111.byml.zs` | music table | 1 | |
| `Mals/<language>.Product.110.sarc.zs` | all text | 16 | 1 |
| `Font2/` | fonts: `.bfotf` 20, `.bfttf` 9, `.bfarc` 5 | 34 | 1 |
| `UI/Layout2Archive/` | menu layouts `.blarc` 4, their pictures `.bntx` 3 | 7 | 1 for `.blarc` |
| `UI/Tex/Icon`, `IconSh` | item icons and their shadows | 257 | none |
| `UI/CustomTex/Map`, `BossName` | map pictures 281, boss name cards 450 | 731 | |
| `Event/EventFlow/*.bfevfl.zs` | conversations and cutscenes | 914 | 1 |
| `Event/Movie/*.webm` | pre-made movies, 1.64 GB | 26 | not compressed |

**Languages (checked).** Text: `CNzh EUde EUen EUes EUfr EUit EUnl EUpl EUru JPja KRko TWzh USen USes USfr USpt`. Voices: `EUde EUes EUfr
EUit JPja USen USes USfr USpt`. `USfr` has only 21 voice streams against 940 for each of the others, and no gameplay voices of its own, so
it probably borrows `EUfr` (**guess**).

## Audio

### Formats

- **`.bwav`** is one sound at 48 kHz, as DSP-ADPCM or Opus. Music is ADPCM, and 346 of the 349 songs are stereo (**checked**, all of them).
  Spoken lines are nearly all Opus: 498 of the 500 we sampled (**checked**).
  [MuteCutsceneVA](https://github.com/isGami/MuteCutsceneVA) counts 7,677 Opus and 48 ADPCM (author).
- **`.bars`** is a bank (version `0x102`): one info record (`AMTA`, version 5) per sound, sorted by the CRC32 of the sound's name, plus a
  `BWAV` block (**checked**). What that block holds depends on the sound:

| Sound | In the bank | Checked on |
|---|---|---|
| short sound | all of it (author), and usually no loose file | 6,719 records without the "stream" mark; 143 of them do have a loose file |
| long effect or gameplay voice | the header and the first 14,336 samples | 397 of 400 sampled; two Opus sounds have 49,152 and one sound has 0 |
| music | **only the header**, with 0 samples | 334 of the 347 songs in `BGM_Static`; the other 13, mostly jingles, have 14,336 samples |
| spoken line | **only the header** | 250 of 250 sampled |

  An earlier version of this page said every long sound has its first 14,336 samples in the bank. That's wrong for music and spoken lines.
- **`slink2`** (magic `XLNK`) links an actor or event to sound names. The voice of an actor goes through it too.
- **Volume** has a tree of groups: `Root` over `Demo`, `System`, `Fanfare`, `Bgm`, `World` and `Default` (author:
  [oot-remake-multiplayer](https://github.com/daurosk/oot-remake-multiplayer), `docs/game-study.md`).

### The trap: change the bank too

A long sound has its header in two places: in the `.bwav` and in the bank. The header holds the decoding table, the length and the loop
points. If you replace only the `.bwav`, the game decodes your song with the old table, and it comes out badly distorted. With both
replaced it plays cleanly (author, in game: [ItZPomme/OOTRR](https://github.com/ItZPomme/OOTRR), `docs/GAME_KNOWLEDGE.md`).

**Checked in the files:** the bank's copy of the decoding table is the same as the stream's for all 347 songs, and for 1,125 of 1,129 sampled
effects. Only the sample count, the data offset and a "this is only the start" mark differ. The checksum in the bank is the one of the
whole stream. Whether the game compares it is not checked by us (author: it doesn't).

For music the bank is `BGM_Static.bars`, except for `BGM_LonLonRanch_Vocal_Child` and `_Adult`, which are in another bank.

### Replace a sound

1. Open the bank in [TKVSC](https://github.com/BladesawStudios/totk-vscode) with its
   [Ocarina of Time add-on](https://gamebanana.com/tools/24818). It takes wav, mp3, ogg and flac, sets loop points, and updates the bank
   and the loose `.bwav` together.
2. Put both files in your mod at the same paths.
3. Raise the bank's row in the size table if it grew ([RESTBL Calculator](https://gamebanana.com/tools/24830),
   [guide](https://gamebanana.com/tuts/20486)). `.bwav` files have no row.

Aster's [Simple Sound Edit](https://gamebanana.com/tuts/20575) shows this with pictures.

### Add a song

[ootrando/ootrr](https://github.com/ootrando/ootrr) (its `randomizer/cosmetics/src/music_pack` folder) adds songs under **new names**:
a record in `BGM_Static.bars`, a new `.bwav`, the name added to `slink2`, and a music event pointed at it. Its rule: a stream plays only if a
loaded bank has a record with its name. They call it experimental. The files fit that rule: all 18,652 streams in `Sound` have a record in a
bank (**checked**).

### Which music plays where

- **Checked:** `RSDB/GameAnalyzedEventInfo` lists the music of 325 events (51 songs) and the voice banks of 80. It's a quick way to find
  the sounds of a cutscene. The puzzle-solved jingle, `BGM_ReadRiddle`, is in 220 of them.
- **Checked:** the `Bootup` pack holds music settings per area: enemy battle music by distance (with a 10 second wait before the normal
  song resumes), Kakariko's volume along a path, the Lost Woods ocarina that leads you, ambience, and hit and landing sounds.
- **Author (OOTRR):** the music table has 112 entries. Many songs are layers or sections: Hyrule Field is a graph of 64 pieces of 14 seconds.
  Swapping one file doesn't swap such a song.
- **Author (OOTRR):** rebuilding the whole music table lost the Fire Temple's music, so change values in place.
- **Author (ootrr):** battle music is `BgmName` in `BattlePresentationParam`, in the enemy's actor pack.
- Song notes for the ocarina: [tuning.md](tuning.md).

### Turning the game's music down from a mod

The game does it by "ducking": named reasons, each with a list of sound groups and how far down they go. Every request adds one to the reason's count and every release takes one away, so
mods and the game don't undo each other. In 1.1.1 (**checked** in the code of the commands `SeqOneShotRequestDucking` `0x832faf90` and `SeqOneShotReleaseDucking` `0x832fa2c0`, and in the game by the
[Emotes prototype](../mods/emotes/README.md) on 23 December 2026):

- The manager is `[S+0x60]` with `S = [[0x84ca06d0]]` (a pointer to a pointer). Check every step for null.
- Down: `0x80d41a00(manager, const char **name)`. Back: `0x81019230(manager, const char **name, bool at_once)`. `0x80f5a940` sets the count to 0 whoever asked: leave it alone.
- The reason's object has its count at `+0xF0` and flags at `+0xE8` (bit 1 = in use).
- The names are the keys of `ManualDucking` in `Sound/Group/GroupSetting.Product.111.byml.zs` (a big-endian BYML), in UTF-8. `Dm:Bgmミュート(即フェード)` takes all music
  to 0 in 0.2 s and brings it back in 2 s; `オカリナ演奏中` (the ocarina is played) does it in 1.5 and 0.8 s.

A mod can also play sound of its own: the game's sdk lets it open one more `nn::audio` output stream, 48 kHz, 16 bit, stereo ([music.c](../mods/emotes/src/music.c)).

### Mods to learn from

[Raise BGM Volume](https://gamebanana.com/mods/753490) by Resoami (one volume file),
[Quiet Hyrule](https://gamebanana.com/mods/741636) by fungiazz (only the music table),
[Classic Puzzle Solved Jingle](https://gamebanana.com/mods/744905) (one bank, one stream),
[Classic Hit Sounds](https://gamebanana.com/mods/743107) by sonofsilvanus,
[Classic Link Voice](https://gamebanana.com/mods/738175) by kuledawg (also `slink2` and animation files), and
[Japanese Navi](https://gamebanana.com/mods/737343) by Aster (1.0.0 and 1.1.1).
Many sound mods carry audio ripped from other games. Learn from how they are built, and don't copy the audio.

## Text and fonts

### Text

`Mals/<language>` is an archive of MSBT files. The format and `tools/msbtmod.py` are in [romfs.md](romfs.md#text-toolsmsbtmodpy).

| Folder | Files | What |
|---|---|---|
| `EventFlowMsg` | 454 | conversations and cutscene lines |
| `LayoutMsg` | 40 | fixed words on each screen |
| `ChallengeMsg` | 20 | quests |
| `NpcTerrorMsg` | 16 | what people say when frightened |
| `ActorMsg` | 4 | names of items, enemies and people |
| `StaticMsg` | 3 | shared words |
| `StaffRollMsg` | 2 | credits |
| `LocationMsg` | 1 | area names |

**Adding a line works in the file (checked).** A label's place in a message file comes from this hash, on 32 bits:

    h = 0
    for each byte of the label:  h = h * 0x492 + byte
    bucket = h mod (number of buckets)

It was right for all 21,138 labels in `USen`. Rebuilding every label table from it gave identical bytes in 540 of 540 files. We added a test
label to `LocationMsg/Location.msbt` and repacked: it read back, and every other file was unchanged. `msbtmod.py` can't add labels yet.
In game (author, on Longshot): [Ocarina Forge](https://github.com/glinesbdev/ocarina-forge) adds an area name this way.

**Codes inside text.** `USen` uses 34 kinds. Most have no confirmed meaning:

| Code (group:type) | Uses (checked) | Meaning (author: TKVSC's tag list, Forge's notes) |
|---|---|---|
| 3:0 | 11,190 | emotion |
| 5:1 | 7,516 | pause |
| 4:0 | 6,991 | talk animation |
| 0:3 | 6,937 | colour |
| 0:4 | 4,607 | page break |
| 0:2 | 1,532 | text size |
| 1:4 | | icon |
| 2:x | | a value put in by the game, such as a name or a price |
| 0:0 | | small reading aid over Japanese characters |

**Limits.** No box in `USen` has more than three lines, and the longest line is 73 characters (author: Forge). Screen words are read
once at start (author: Forge). Longer text doesn't make a talk box wait longer (author: [Hugga](https://gamebanana.com/mods/753969)).

### Fonts and translations

- `.bfotf` (OpenType) and `.bfttf` (TrueType) are normal fonts behind a simple scramble. **Checked:** all 29 use the same key, the one in
  [sloperina-findings.md](sloperina-findings.md), and unscramble to a valid font. Tears of the Kingdom has a second key for `.bfttf`; this
  game doesn't use it.
- `.bfarc` is a SARC archive with 11 small `.buif` files (`BFFH`, like the layouts), such as `Normal`, `Number` and `ZeldaGlyphPlain`
  (**checked**, all 5). There's a common one, and one each for `CNzh`, `EUru`, `KRko` and `TWzh`. They probably say which fonts make up each text style (guess).
- TKVSC can replace fonts, and [BFontSharp](https://github.com/BladesawStudios/BFontSharp) reads and writes them (author). A
  [Chinese font swap](https://gamebanana.com/mods/757906) by vickyyang1982 replaces five `.bfttf` files.
- Button icons in text come from the `External` font and from `Common.bntx`.
- Translations out now: Ukrainian by [rashevskyv](https://gamebanana.com/mods/742522) and by
  [SAN4EZDREAMS](https://gamebanana.com/mods/738835), Czech by [ZIPEEK](https://gamebanana.com/mods/742028), Turkish by
  [HarunSins](https://gamebanana.com/mods/740265). All of them replace a language the game has. A full one changes the text, the fonts, the
  boss name cards, the title logo and the credits table. We found nobody who added a 17th language.

## Menus, HUD and icons

- `UI/Layout2Archive/Common.*.blarc` holds the layouts and `Common.*.bntx` the pictures: 878 of them
  ([sloperina-findings.md](sloperina-findings.md)).
- A layout is a **`.buil`** file (`BFFH`, type `Nintendo.Ui.ResModels.LayoutResData`). It's not the older `.bflyt`, so older layout
  editors don't open it.
- **snaildev99 worked the format out:** [OoT-Character-Select](https://github.com/snaildev99/OoT-Character-Select) (MIT),
  `tools/layout.py` and `tools/uiedit.py`. The author says all the game's layouts rebuild byte for byte. The tool copies and adds parts,
  and changes position, size, visibility and animations. Positions are on a 3840 x 2160 screen, with 0,0 in the middle and up as plus.
  Their mod adds a page to the pause menu, tested on Lichii and Fritchii (author, in game).
- **A new screen** needs a copy of a layout in the archive, a layout category, a `RSDB/UIScreen` row and its words
  (author: oot-remake-multiplayer, `tools/puppet_pack/coop_menu.py`, GPL-3.0).
- **Checked:** `RSDB/UIScreen` lists the game's 62 screens with their layout, class and sort order. For example `PlayerStatus_00` (hearts),
  `DoCommand_00` (the action button), `MenuOverlay_00`, `Talk_00`, `Location_00`, `MapMenu_00`, `Ocarina_00`, `Title_00`, `GameOver_00`.
- **Checked:** Navi's hints are 246 small files in the `NaviBallonMess` pack, with their text labels, conditions, priority and delay.
- Item icons are one picture per file in `UI/Tex/Icon`, so they are easy to replace. Tools made for the first Switch read these pictures
  wrongly: see [textures](assets-textures.md).

**Mods that replace `Common.bntx` or `Common.blarc` clash with each other**, because each brings the whole file. Merge them with
[OwlMerger](https://github.com/BladesawStudios/OwlMerger) (AGPL-3.0) or [OoT Remake Mod Merger](https://gamebanana.com/tools/24858).

To learn from: [Classic UI](https://gamebanana.com/mods/737280) by kuledawg (layouts and pictures; some users report crashes),
[button icons](https://gamebanana.com/mods/737848) by bhasenes36, [Lost Minimap](https://gamebanana.com/mods/741365) by KiLLerBoY-001.
You can also draw your own overlay in code: [modules.md](modules.md).

## Cutscenes and events

There are three kinds.

**1. Movies.** 26 `.webm` files: AV1, 60 frames a second, no sound (author: YeetYeeter's [guide](https://gamebanana.com/tuts/20551)). The sound
must come from separate files (guess). To replace one, keep the name and leave out the audio track. There's no size table row. YeetYeeter's
[1998 menu video](https://gamebanana.com/mods/743249) is reported working on a real Switch 2 with 1.0.0. vterra's
[Cutscene Lag Fix](https://gamebanana.com/mods/738115) has all 26 as VP9 at 720p, for Lichii.
**Checked:** `MovieFileName` in `RSDB/EventSetting` has 210 different names, but only 26 have a file. A name there doesn't mean the scene is a movie.

**2. Flowcharts** (640, author: Forge) are conversations and event logic: actions, checks and branches.
**3. Timelines** (261) are real-time cutscenes: clips with a start and a length. (13 flows are there twice, which makes 914 files.) Both are `.bfevfl` files, version bytes `00 04 00 00`.
More in [event-flow.md](event-flow.md).

- **Checked:** we wrote a small reader from Forge's description and ran it on one flowchart (`Dm_Zora_0010`, from an earlier edit of ours): 17 actors, 42
  actions, 239 events, 12 entry points, no link pointing outside the file. We didn't write or change one.
- **Tools:** [evfl](https://github.com/zeldamods/evfl) 1.3.0 (GPL-2.0-or-later) reads and writes this version, and
  [EvflSharp](https://github.com/BladesawStudios/EvflSharp) (AGPL-3.0) does too. The layout is written down in Ocarina Forge's `docs/formats.md` (MIT).
- **Longshot** can change a flow from a small text patch, without shipping the game's file
  ([docs](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding/files.md)): add an action, a branch on a flag, or
  change values. Timelines can only be replaced whole.
- **Seen in game by Forge's author, on Longshot:** a changed conversation, one that sets a flag, and a conversation under a **new name**.

### Add a conversation

1. Write the flow, and its lines in a message file. Talk actions name a line as `<message file>:<label>`.
2. Add a row for it to `RSDB/EventSetting` **and** to `RSDB/GameAnalyzedEventInfo`. Without the second one the talk is skipped (author: Forge).
3. Point the person's schedule at it (`EventEntry` in `AIScheduleParam`).

An open Longshot change would build all this from plain data ([3794](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3794)).

## Tools

| Tool | For | Version seen | Licence |
|---|---|---|---|
| [TKVSC](https://github.com/BladesawStudios/totk-vscode) and its [game add-on](https://gamebanana.com/tools/24818) | sound, text, fonts, pictures, song notes | 1.0.3, add-on 1.0.0 | GPL-3.0 |
| [NoSkill's OoT Mod Studio](https://gamebanana.com/tools/25229) | sound, dialogue, schedules, merging | beta | AGPL-3.0 |
| [snaildev99's layout tools](https://github.com/snaildev99/OoT-Character-Select) | `.buil` menus | 22 Nov | MIT |
| [ootrando/ootrr](https://github.com/ootrando/ootrr) | adding music | 0.9.1 | GPL-3.0 |
| [ItZPomme/OOTRR](https://github.com/ItZPomme/OOTRR) | swapping music, format notes | 22 Dec | MIT |
| [MuteCutsceneVA](https://github.com/isGami/MuteCutsceneVA) | cutscene voices, format notes | 26 Nov | MIT |
| [Ocarina Forge](https://github.com/glinesbdev/ocarina-forge) | conversations, format notes | 22 Dec | MIT |
| [evfl](https://github.com/zeldamods/evfl) | event files | 1.3.0 | GPL-2.0-or-later |
| BladesawStudios libraries: [BfAudioSharp](https://github.com/BladesawStudios/BfAudioSharp), [MsbtSharp](https://github.com/BladesawStudios/MsbtSharp), [BFontSharp](https://github.com/BladesawStudios/BFontSharp), [RstbSharp](https://github.com/BladesawStudios/RstbSharp) | sound, text, fonts, size table | Oct to Dec | AGPL-3.0 |
| [XLinkSharp](https://github.com/BladesawStudios/XLinkSharp), [xlink2](https://github.com/dt-12345/xlink2) | sound links; written for older games, this one not stated | Dec | AGPL-3.0, GPL-3.0 |
| `tools/msbtmod.py`, `tools/zsmod.py` | text; tables and packs | this repo | MIT |

This repo is MIT. Only code from the MIT projects can be reused here, with credit. For the others, read and link.

**Size table.** Going by RstbSharp, a row is the unpacked size rounded up to 32, plus: `0x248` for most `.bars` and `0x268` for some large ones, `0x110` for `.bfevfl`, `0x1030` for
`.blarc`, `0x2048` for menu `.bntx`, `0x138` for `.sarc`, `0x108` for `.byml` (author). `.webm` and `.bwav` have no row.

## Known limits

- One mod per whole file: text, `Common` pictures, `slink2`, `BGM_Static` and the size table are single files that many mods need.
  Longshot's patches avoid this. Emulators and consoles need a merger.
- Most in-game results above are from one platform. Longshot's patches don't exist elsewhere, but the finished files might work there (guess).
- Longshot played changed `.bwav` streams wrongly until a fix on 28 November, so use a newer build.
- Some of the knowledge is on private Discords (Bladesaw Studios, OOTRR, Squadala). We didn't read those.

## What we checked in the sound and font files

Read with our own scripts from an extracted 1.1.1 game, 22 December 2026. No file was changed, and nothing was played.

| Files | Read | Result |
|---|---|---|
| `Sound` streams, headers only | all 349 songs, 700 of the others | all `BWAV` version 1 at 48 kHz. Five of the 700 are Opus with six channels |
| `Voice` streams, headers only | 500 of 7,726 | all `BWAV` version 1 at 48 kHz: 498 Opus, 2 ADPCM |
| `Sound` banks | all 1,152 | every bank opened, and every stream has a record |
| `Voice` banks | 60 of 900 | every bank opened |
| Name hash and `AMTA` version in banks | 4,236 records in 201 banks | CRC32 of the name and version 5 on every one |
| Fonts | all 29, and all 5 `.bfarc` | one key, valid fonts |

This repo's `zsmod.py` unpacked all of these banks and fonts, and `zstool.py` listed the five `.bfarc`, without a failure.

**Not checked by us:** layouts (`.buil`) and the claim that they rebuild byte for byte; `slink2`; the music table and the Hyrule Field pieces; the
volume groups; the movies' codec and missing sound; timelines and their time unit; the size table numbers; `.casset`; the longest text line. We
also haven't tried this repo's tools on repacking a broad set of files. Earlier repack tests covered four packs and the `USen` text, all identical.

## Open questions, most useful first

1. Does a changed or new event flow run on an emulator or a console? Only Longshot has been shown.
2. Does a new song name work on a custom map, outside the randomizer?
3. Does a new area name show on one of our custom maps? The file part is done.
4. Can a timeline be edited, and in what unit is its time?
5. Can a spoken line be added for a new conversation? Nobody has shown one.
6. What happens when a file outgrows its size table row: a crash, or nothing?
7. Can a 17th language be added, or only swapped?
8. What are `.casset` files, and most of the text codes?

## Game tests worth doing

One at a time, on a copy of the setup:

1. A new `LocationMsg` label on a custom map: does the area card show it?
2. One changed flow in Fritchii: does Longshot's result hold?
3. One song replaced with the bank and stream both changed.
4. One HUD part moved in a `.buil`: does it move, and does the pause menu still open?
5. One movie as VP9 and one as AV1.
