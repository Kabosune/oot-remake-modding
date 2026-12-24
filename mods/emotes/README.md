# Emotes

A wheel of dances for Link in the Ocarina of Time remake, with music. Hold D-pad down, pick one, let go, and he dances. Child and adult Link both can. It runs on
[KaeGae Core](../../api/README.md).

**The mod comes without any dance or song.** You make your own pack from files you have; the steps are below. The well-known Fortnite dances belong to Epic Games and the songs to their
labels, so they aren't in the download or in this repo, and none may be added.

**Download: [`emotes.zip`](https://github.com/Kabosune/oot-remake-modding/raw/main/releases/emotes.zip)** (0.3.0). It needs [KaeGae Core](https://github.com/Kabosune/oot-remake-modding/raw/main/releases/kaegae-core.zip) 0.9.4 and game version **1.1.1**.

**Status, 23 December 2026: works in Fritchii on 1.1.1 with Core 0.9.4.** KaboWabo played it that day and calls it perfect. The [limits](#known-limits) are below.

## Making it work, step by step (Windows, Fritchii)

You need Python 3.11 or newer from [python.org](https://www.python.org/downloads/). Type each command into PowerShell (Start menu, type `powershell`) and press Enter after each.

**1. Get the files.** Make a folder `C:\OoT-Emotes`. Download [this repo as a zip](https://github.com/Kabosune/oot-remake-modding/archive/refs/heads/main.zip), open it, and drag the folder
`oot-remake-modding-main` out of it into `C:\OoT-Emotes`. The two mods and the pack tool are in there. Then go to that folder:

```
cd C:\OoT-Emotes\oot-remake-modding-main
```

**2. Install KaeGae Core and Emotes.** Close Fritchii first.

```
py tools\kaegae.py install releases\kaegae-core.zip releases\emotes.zip --target fritchii
```

**3. Make a folder for your dances,** and put a made-up test dance in it, so you can see that everything works:

```
mkdir C:\OoT-Emotes\my-dances
```

```
py mods\emotes\tools\make_test_clip.py C:\OoT-Emotes\my-dances\test.json
```

**4. Put your own dances and songs in the same folder,** if you have any. A dance is a `.vian` file (version 4) or a `.json` file in [our format](#clips), its song a `.wav` file with the same name:
`mydance.vian` and `mydance.wav`. Use only a-z, 0-9, `-` and `_` in the names. A dance without a song is fine.

**5. Write the list.** This opens Notepad; say Yes when it asks to make a new file:

```
notepad C:\OoT-Emotes\my-dances\emotes.txt
```

One dance a line: the file's name, then `|`, then the name for the wheel. Leave the second line out if you only have the test dance. Save and close.

```
test | Test swing
mydance | My Dance
```

**6. Make the pack:**

```
py tools\emotepack.py C:\OoT-Emotes\my-dances C:\OoT-Emotes\pack
```

At the end it says how many worked, such as `2 of 2 emotes in ...`. A dance it can't use is named, with the reason. If a dance and its song don't fit together, it asks for `fit=`:
[Emote clips](../../docs/emote-clips.md#packs-dances-with-their-songs) explains that and the other options.

**7. Copy the pack to the emulator's SD card:**

```
mkdir -Force $env:APPDATA\fritchii\sdmc\kaegae\emotes
```

```
copy C:\OoT-Emotes\pack\* $env:APPDATA\fritchii\sdmc\kaegae\emotes
```

**8. Switch the mods on and dance.** Open Fritchii, right-click the game, Properties, Add-Ons, and tick KaeGae Core and Emotes. In the game, stand still and **hold D-pad down**, pick with the right stick,
let go.

For new dances later, repeat steps 4 to 7. The wheel reads the card each time it opens, so the game can stay on. Keep a pack made from someone else's dances to yourself.

## Playing

Pick with either stick (your left thumb is on the D-pad, so the right one). **B** closes the wheel, **R** turns the page when there are more than eight.

**The mod takes D-pad down** while the wheel can open, so the game doesn't get that press. Whenever the wheel can't open (a talk, a menu, riding, something in his hands and so on), the
game gets D-pad down as usual. Pick another button in the Mods menu if you need it.

Moving, or pressing any button, ends the dance. The right stick and R3 still turn the camera. Hold D-pad down during a dance to pick another one.
While the wheel is open the game sees no buttons and no sticks, so Link doesn't walk, attack or use an item.

| Setting (Mods menu) | |
|---|---|
| Emote wheel | the buttons, or a key. Two buttons work too, but leave L out: held alone it opens the game's item bar, and that pauses everything |
| Music | on or off |
| Music volume | 0 to 100, 45 at first |
| Quieten the game's music | only while a dance has its own song |
| Detailed log | bones, feet, music and time taken, four times a second |

## Known limits

- **Game version 1.1.1 only.** On 1.0.0 it says so in the log and stays off.
- **It stays off in Longshot,** because it can't read its files there yet.
- **Not tried on a real console.**
- **Not while the web shooters are on.** With [Web Shooters](../web-shooters/README.md) on his wrists the wheel says his model isn't free. Take them off first.
- **Module slots.** When all slots are taken it has to share one, for example with [Flashlight & Lantern](../flashlight-lantern/README.md): then only one of the two can be switched on. The installer
  says when no slot is free.
- **R and L while the wheel is open** also reach other mods: with D-pad down held, R loads a saved position in Slopped Up Sloperina and L switches Movement Styles on or off. (Read from the code.)
  With eight dances or fewer you don't need R. Or give the wheel another button.
- With sword and shield drawn, he dances with them in his hands. In some dances the shield then covers his face. Put them away first.
- His feet don't follow the ground, so on a steep slope one should float or sink in (read from the code; the slope tried was too gentle to show it).
- The wheel's edges are stepped, because Core can only draw rectangles.
- With two buttons as the binding, both have to go down at about the same time if one of them does something by itself.

## When it stops

Any button, the left stick, being hurt or losing health, the Mods menu, a pause, an event or talk, riding, water, climbing, ledges, something in his hands, leaving the
ground, being moved more than 25 cm, his model being made again (another area), or the game not updating him for a while. Then his bones go back to the game's within 0.15 seconds,
the song fades within 0.1 seconds, and the game's music comes back over two seconds. The same reasons keep the wheel from opening, with a short message saying why. In a talk or an event there is
only a line in the log, because D-pad down moves the choice there.
What the mod can't read counts as a reason too. It writes nothing but bone matrices and one pointer in his model, nothing in a save, and only ever opens its files for reading.

## The pack

`kaegae/emotes/list.txt`, UTF-8, one dance a line in wheel order, `#` for comments:

```
floss | Floss | music=floss.wav | loop=0.000000-25.200000 | volume=80
```

- The first field is the file's name without `.kemote` (a-z, 0-9, `-`, `_`, at most 24), then the name on the wheel (at most 24 letters, ASCII and Latin-1). The rest can be left out.
- `music`: a WAV, 48000 Hz, 16 bit, stereo, at most 10 minutes. `loop`: the part that repeats, in seconds, at least 0.1 long; what comes before it plays once. Without it the whole file repeats.
  `volume`: percent, at most 100.
- At most 64 dances and 16 kB.
- No list, an empty one, a line that isn't understood, a missing or damaged file: a message on the screen or a grey field on the wheel, and a line in the log. A dance whose song can't be
  played is danced without it. If a song stops halfway (the card fails or is too slow, or the sound stream takes nothing for a second), he dances on and the game's music comes back.

## What has been seen in the game

**Played by KaboWabo** in Fritchii on 23 December 2026, with this version and a pack of eight dances with songs: they call it perfect.

**In tests before that:** Fritchii v6.5, game 1.1.1, Core 0.9.4, 23 December 2026, read from the log, from pictures and from recordings of the PC's sound. Played by scripted button presses, with a pack of eight dances and
their songs that isn't in the repo. The table is from the first version of the wheel; what changed after a review was played again and is listed below it.

| | |
|---|---|
| The wheel | opens, picks with either stick, turns pages, cancels with B. With A, Y, ZR, ZL, the D-pad and the stick pressed while it was open, Link stayed where he was and did nothing |
| Eight dances, child and adult | all sixteen play and look right from the front. His joints are within 0.01 degrees of the dance, no toe goes below the floor |
| Music | starts with the dance, repeats without a gap, the dance is within 5 ms of it. The volume setting and the off switch work |
| The game's music | about 10 dB quieter in Hyrule Field during a dance (what is left is wind and water), and back afterwards, however the dance ended |
| Ten minutes of one dance with music | the recorded song is sample-exact apart from one shift of 5 ms at its start; no gap in the stream. 48 to 49 updates a second. A frame longer than 50 ms came 5 times, the longest was 80 ms |
| Time taken | the pose about 50 microseconds a frame, once 0.5 ms. The eight dances are read in 30 to 40 ms when the wheel opens |
| Ended by | a button, walking, the pause menu, the Mods menu, an enemy's hit, a talk that began, another area. Each time his bones and the music went back |
| Refused | holding a bomb, holding a chicken, riding Epona, in the air, while an area loads or a talk runs |
| Ground | a flat step, a flight of stairs, a grassy slope |
| No list, an empty one, a damaged dance, a missing dance, a missing song, a wrong line | a message each, no crash |
| With Web Shooters 0.1.1 | see below |

**Played again with the present version,** the same day:

- Child: the Floss with music, the wheel opened over it for two seconds and cancelled with B. The song went on without a hole. Then another dance picked over it: its own song started and the game's music
  stayed down.
- Adult: the Floss with music. On both, the dance stayed within 3 ms of the song and his bones went back exactly.
- D-pad down in a talk with Ingo moved the choice and showed no message. On Epona the wheel stayed closed with "Not now: he is riding".
- Missing and damaged dance files and a missing song: no crash.
- Once, just after a talk, a dance was picked and nothing happened. It worked in all 16 tries after that. By the log's times the test script very likely let go of D-pad down too early, not the mod.

**Only in the tests:** a song that is lost halfway, his skeleton changing inside the same model, staying off on 1.0.0 and in Longshot.

**Not seen:** a story cutscene (a talk and an arrival use the same check), pots and rocks (the same check as the bomb and the chicken), swimming, climbing and ledges, a real console, Longshot, game version 1.0.0.

## How it works

Every frame the game works out Link's joints, then one function turns them into world matrices for drawing, cloth, cap and gear. The mod gives **that one model** a copy of its
function table with that single function replaced: it writes our joints, then calls the game's. So the game's animation keeps running underneath, and everything that
hangs on him follows by itself. When the dance is over the game's own table goes back. (An older try, on the branch `emote-mod`, asked the game's animation system for a
pose instead. Link only twitched, because his own animations ask again every frame.)

**His skeleton.** The child has 309 bones and the adult 327, and the names of the joints are the same. The mod writes 20 body and 30 finger joints and leaves all others alone:

| | Hangs on | Moved by |
|---|---|---|
| Cap, hair, collar, sleeves, skirt, belts, boot strings (`Ph_*`) | head, chest, arms, waist, shins | the game's cloth |
| Sword and shield in his hands | `Weapon_L`, `Weapon_R` on the wrists | separate actors that follow |
| Sword and shield on his back, things on the belt | `Pod_A` on the chest, `Pod_B` on the waist | the same |

**His proportions.** A clip is stored as turns away from a T pose, so bone lengths don't matter. The hips' movement and the places of the feet are stored in leg lengths; each
foot is put under Link's own hip and the knee is worked out from there, with the hips lowered if a leg can't reach. How his bones stand at rest is read from the skeleton the
running game has loaded for him ([src/rest.c](src/rest.c)), so the repo holds no numbers measured from the game's files.

**Something in his hands.** The [state bit for carrying](../../docs/physics-rays.md#what-link-is-busy-with) stays 0 for a bomb, so the mod asks the part of Link that lifts things instead.

**Music.** The mod opens its own `nn::audio` output stream next to the game's. One thread reads the SD card into a buffer of 2.7 seconds, another keeps about 60 ms queued in the stream, so
the game itself never waits for a file. The song is the clock: the dance runs on the game's time and is led after the sample that can be heard, a little faster or slower.
The game's own music is turned down with the game's own request for that ("ducking"), which counts its users, and the request is taken back whenever the dance ends.

**With [Web Shooters](../web-shooters/README.md)**, which poses the same model: only one of them has Link at a time. While the web shooters are on, the wheel says his model isn't free; put on during a dance, they end
the dance. Taken off, he dances again. Seen in the game with 0.1.1, including a swing in between.

| File | |
|---|---|
| [src/main.c](src/main.c) | buttons, when it may run, starting and ending |
| [src/wheel.c](src/wheel.c) | the wheel and the messages |
| [src/pack.c](src/pack.c) | the SD card: the list, a dance, the song |
| [src/music.c](src/music.c) | the audio stream, and the game's music |
| [src/pose.c](src/pose.c), [src/rest.c](src/rest.c), `src/link_bones.h` | the function table, his skeleton, putting a dance on Link |
| [src/clip.c](src/clip.c) | checking a dance and finding its frames |

## Clips

**The neutral format** (`.json`): `version` 1, `name`, `fps`, `frame_count`, `loop`, `loop_start_frame` if it isn't 0, `bones` (`name`, `parent`, `rest_translation`,
`rest_rotation`) and `frames` (`root_translation`, and `rotations` for every bone). Rotations are `[x, y, z, w]` relative to the parent. Metres, Y up, facing +Z, his left is +X.
The bone names are in [tools/make_test_clip.py](tools/make_test_clip.py). The last frame is one step before the frame the loop goes back to.

**The mod's format** (`.kemote`, little endian): `KEMO`, u16 version 1, u16 bones (50), u32 frames, u32 first frame of the loop, float frames a second, u32 loops, 32 bytes of name. Then
436 bytes a frame: 50 rotations of four s16 (character space, away from a T pose), the hips' movement and the places of the left and right foot (three floats each, in leg lengths).
At most 1 MB, which is over a minute.

## Tests

```
python3 tests/test_emotes.py --plain     # or --console; add child, adult, rest, wheel, pair, files, music, song or off for one part
python3 tests/test_emotes.py --plain child adult --clip <file.json>
```

The real module and the real Core on a stand-in for the game, without game files and with made-up dances and songs: the pose and the feet on both Links, every reason to end it, an area
change, new bones in the same model, a model another mod has, the wheel, what the game sees of D-pad down for each reason not to open it, broken files and lists, a card that fails or hangs, a song
that is lost, the song sample by sample, and staying off on 1.0.0 and in Longshot.

## What is left

- **NPCs joining in:** large, and research first. 98 `Npc_` models share Link's 60 body bone names, so the same clips should fit after measuring each rest pose. Open: finding the ones nearby, keeping
  them from walking or talking, and giving every one back safely.
- **Dances that travel, lie down or use props** need more: root movement, a check for walls.
- **Feet on a slope,** and putting sword and shield away by itself.
- **Dances we may give away:** nobody can be given Epic's, so they would have to be ones we make ourselves.

## Credits and licence

**GPL-3.0** ([LICENSE](LICENSE)), this whole folder, because parts of it come from Web Shooters, which is GPL-3.0. The dances and songs aren't covered by it and aren't in here.

- KaboWabo/Kabosune (me :3)
- AI assistance (Claude Opus 5.6)
- **dreddsy**, for [GTA-6-Webshooters](https://github.com/dreddsy/GTA-6-Webshooters) (GPL-3.0). Our [Web Shooters](../web-shooters/README.md) is a port of it, and from that port come the maths
  (`src/maths.h`, `tools/rig.py`), the way onto Link's model and the checks whether he is busy.
- **skicarver522**, for [VI-Emotes](https://github.com/skicarver522/VI-Emotes) (MIT): the idea of the emote wheel, and the layout of its `.vian` clips, which
  [tools/emoteclip.py](../../tools/emoteclip.py) reads. None of its code is in here.
- dreddsy's [GTA-6-Emotes](https://github.com/dreddsy/GTA-6-Emotes) (GPL-3.0) was read for how dances come out of Fortnite. None of its code is in here.
- [tools/emotepack.py](../../tools/emotepack.py) makes the packs. It and `emoteclip.py` are MIT, like the rest of the repo.
