# Emote clips: Fortnite-style dances as neutral data

How the two public GTA VI emote mods store and get their dances, and two tools: [tools/emoteclip.py](../tools/emoteclip.py) turns one clip you
already have into plain JSON, [tools/emotepack.py](../tools/emotepack.py) turns a folder of dances and songs into a pack for the Emotes mod. Written 23 December 2026. This page covers the data only: playing a clip on
Link is separate work, and what this page measures was measured in the files, not in the game.

**No clips are in this repo, and none may be added.** The emotes and icons belong to Epic Games and the songs to their labels or Epic; a converted copy is still theirs. The
licences of the mods below cover their code, not the dances. The test clips and songs are made by the tests. These two tools are MIT, like the repo; the Emotes mod with its
converter `bake.py` is GPL-3.0.

## Short answer

- The Floss comes across whole: 66 bones, 48 frames at 30 fps, a clean 1.6 s loop, feet planted. Drawn as a stick figure from the converted file it is
  clearly the Floss.
- Of the 157 emotes in VI-Emotes 2.0.1, **120 go through the same tool**. 102 pass every check and 18 have at least one sudden turn to look at first.
  The other 37 are in an older clip version without a rest pose.
- A player needs **either** a VI-Emotes download **or** their own Fortnite install plus an exporter. The tool reads only the first today.

## Where the data comes from

| | [VI-Emotes](https://github.com/skicarver522/VI-Emotes) (MIT, commit `2e2627a`, release 2.0.1) | [GTA-6-Emotes](https://github.com/dreddsy/GTA-6-Emotes) (GPL-3.0, commit `8272d7f`) |
|---|---|---|
| Ships dances | Yes, 209 `.vian` files in the release (not in the repo) | Makes them from the player's own Fortnite |
| Source | Older ones from a Red Dead Redemption 2 emote mod, newer ones from Fortnite's files (their words) | Fortnite's `Paks` folder, through CUE4Parse |
| Needs Fortnite | No | Yes, with the current keys and mappings, which it downloads |
| Emotes | 157 on the wheel | a list of 203 "that work" (their words) |
| Its converter | Only the one for version 3 (Red Dead) is published; the one that makes version 4 isn't | All of it |

Read from their code and files. Neither mod was run, and there was no Fortnite on the PC, so GTA-6-Emotes' export wasn't tried.

### The .vian format, version 4

Little-endian, no compression.

| Offset | What |
|---|---|
| `0x00` | `VIAN`, u32 version, f32 fps, u32 frames, u32 bones, u32 loops, u32 first loop frame, u32 flags (bit 0: metres) |
| `0x20` | 9 floats: which way the clip's right, forward and up point |
| `0x44` | per bone `0x2C` bytes: u32 name hash (joaat, lower case), u32 second name to try, i32 parent, i32 child, u32 flags, 3 floats rest direction to that child, 3 floats palm direction (hands) |
| then | per frame: 3 floats hip movement from rest, then 4 floats (x, y, z, w) per bone |

- **A rotation is the bone's turn away from the source's rest pose, in the clip's own space**, not relative to its parent. So
  `new = turn x (rest of the target bone, first pointed the way the source bone points at rest)`. That first step matters: the rest pose has the arms down
  and out, not a T.
- The clips are Z up and face -Y, with the character's left on +X. The stored forward leans about one degree; the tool snaps it to the axis.
- The skeleton is GTA's bone names: hips, 7 spine, 2 neck, head, and per side collarbone, upper arm, forearm, hand, 19 finger bones, thigh, shin, foot, toe.
- **There are no bone lengths**, and no rest directions for the spine and fingers.
- Loop: the intro plays once, then from the first loop frame to the end. The last frame is one step before the loop start, not a copy of it. VI-Emotes blends the
  last frames when a loop doesn't close.
- Version 3 (Red Dead) stores whole rotations of bones that lie along their X axis and has no rest pose. The roll of each bone would have to be worked out first.

### How GTA-6-Emotes gets a dance out of Fortnite

1. The emote item (`EID_Floss`) names a **montage**, the recipe of the emote. The montage's `FullBody` track names the animations, `FullBodyInMotion` the version for walking, and
   an additive track small corrections. Each is exported as `.psa` (ActorX): local rotation and position for every bone and frame, **with the rest pose and bone lengths**.
2. **Loop:** a montage has named sections. The one whose next section is itself is the loop, and its start time is the loop point; the section after it ends the loop. Separate `_intro` and
   `_loop` animations are joined. If the seam is still off by more than a few degrees it looks for a matching frame or adds a closing one.
3. **Music:** it follows the montage's sound references to the sound files. By its comments, old emotes such as the Floss have none, so it looks for a music file with a matching name.
   Newer music needs an extra decoder (`radadec.exe`).

## The tool

```
python3 tools/emoteclip.py info <clip.vian> ...                          which files can be converted
python3 tools/emoteclip.py convert <clip.vian> <out.json> --name Floss   convert and check
python3 tools/emoteclip.py check <out.json>                              check again
```

Python only, nothing to install. Keep the output outside the repo. `python3 tests/test_emoteclip.py` tests it.

**Output, version 1:** `version`, `name`, `fps`, `frame_count`, `loop`, `loop_start_frame` (only with an intro), `bones` (`name`, `parent`, `rest_translation`,
`rest_rotation`) and `frames` (`root_translation`, `rotations`). Rotations are x, y, z, w, relative to the parent, whole and not differences. Right-handed, Y up,
facing +Z, left on +X, metres.

- Every `rest_rotation` is zero turn, so a bone's rotation multiplied up its parents is its turn from rest.
- **Bone lengths and the places of spine and fingers are ordinary human proportions we made up** (thigh + shin 0.86 m, `--leg` changes it). The rotations don't depend on them.
- `root_translation` is the hips. For Link, scale its movement by his leg length / 0.86.

## Packs: dances with their songs

[tools/emotepack.py](../tools/emotepack.py) turns a folder of your own dances and songs into one folder for the Emotes mod.

```
python3 tools/emotepack.py <your folder> <pack folder>
```

**Your folder** has an `emotes.txt`, one emote a line in wheel order (8 a page), and the files:

```
# id         | name on the wheel | options
floss        | Floss             | fit=16:3
takethel     | Take the L
mydance      | My Dance          | volume=80
```

- **Id:** a-z, 0-9, `-` and `_`, at most 24 characters. **Name:** at most 24 Latin letters. `volume` goes from 0 to 100. At most 64 emotes, eight pages.
- **Dance:** `<id>.vian`, or `<id>.json` in the format above.
- **Song:** `<id>.wav` (repeats whole), or `<id>-intro.wav` and `<id>-loop.wav`. No song is fine. Only `.wav`: convert other files first.
- **Limits:** a song at most 10 minutes with its repeats, a dance at most 1 MB as `.kemote` (80 seconds at 30 frames a second), 1 to 240 frames a second.
- **From VI-Emotes:** unpack its release and put `emotes.txt` in the `scripts` folder. The tool finds `vi_emotes/poses/<id>.vian` and `vi_emotes/rdr/<id>/intro.wav` and `loop.wav`
  there. The ids are the file names in `poses`.

**The pack** has `<id>.kemote` (the dance as the mod reads it), `<id>.wav` and `list.txt`. The mod's own converter, `mods/emotes/tools/bake.py`, makes the `.kemote` files; a checkout
without it gets `.json` files, which the mod can't read. A line of `list.txt`:

```
floss | Floss | music=floss.wav | loop=0.000000-25.200000
```

The file and its limits are the ones the [mod](../mods/emotes/README.md#the-pack) reads. A pack of eight dances with songs has been seen working in the game (23 December 2026).

`loop` is the part of the song that repeats, in seconds; what comes before it plays once. `volume` is a percentage.

An emote with a problem is left out and named; the others still get their pack. A second run writes over the first. Files it doesn't need any more are named and left for
you to delete, and a folder the tool didn't make is never written to.

**What it does to a song:** 48 kHz, 16-bit, stereo, all songs about equally loud (-17 dB on average, peaks at most -1 dB). Songs that were compressed once often end in 10 to 20 ms of silence, which
ticks at every repeat; that gap is filled from the sound on both sides.

**Keeping time.** The mod leads the dance's time after the song's own play position. For that to hold after many repeats, the song's loop has to be a whole number of dance loops, so the tool
changes the **dance's** speed a little, never the song's. It does that alone if the change is at most 1 %, and all of it together is at most 0.1 seconds and a tenth of one
dance loop. Otherwise it leaves the emote out and asks for `fit=dance loops:song loops`, because only listening tells which one is on the beat. The Floss needs it: its song (8.4 s) isn't a whole number of dances (1.6 s). `fit=16:3` plays the dance 1.6 % faster; the beats
measured in the song repeat every 0.525 s, which is that speed and not the original one.

## What was checked

**Measured on the real Floss** (VI-Emotes 2.0.1, `floss.vian`, kept off the repo):

| Check | Result |
|---|---|
| Bones, frames | 66, 48 at 30 fps |
| Rotations | unit length to 7e-8, no sign flips |
| Biggest turn in one frame | 31.8 degrees (upper arm, mid-swing), no jumps |
| Last frame back to the first | 11.0 degrees, 1.0 cm: smaller than this dance's biggest step |
| Lowest foot joint | -2.0 to +0.3 cm from the floor |
| Planted feet, whole dance | each stays within 1 cm sideways, 3 cm front to back |
| Left and right | left hand and foot on +X at rest, toes on +Z, knees never bend backwards |

The feet also test the made-up legs: with 0.80 to 0.86 m they stand still sideways, with 0.6 m they slide 6 cm and with 1.0 m 4 to 5 cm.

**Left and right, the weak spot:** a fully mirrored source would pass all of that, because the Floss is nearly the same both ways. In `takethel.vian` the right hand is the
one held near the head, which is how we remember Take the L. That is from memory, not from a Fortnite recording.

**All 209 files:** 143 are version 4 and convert, 14 of them walking versions. 22 have a sudden turn (45 degrees more than twice the steps around it), mostly
fingers and hands. It could be a fast move or a fault in the source; nobody has looked at them.

**Eight dances with their songs**, all from the same release and kept off the repo: Floss, Take the L, Billy Bounce, Gangnam Style, The Macarena, The Robot, The Renegade and Bye Bye Bye.

| | Result |
|---|---|
| Dance | All pass the checks above: no jumps, loops close, left and right in place, feet at the floor (Take the L, Gangnam Style and The Macarena hop). The hips move at most 35 cm along the floor in either direction |
| Look | Stick figures of each were looked at, twelve moments a dance. All eight are recognisable |
| Song loop | 2, 4 or 16 whole dance loops each, less than a sample off after 1000 repeats (worked out, not played) |
| Speed of the dance | Unchanged for six (Bye Bye Bye by less than 0.001 %), Floss +1.6 %, The Robot -0.3 % |
| Place where the song repeats | five had a silent gap of 9 to 19 ms, filled. At the repeat the wave jumps less than it does inside the song, in all eight |

**Nobody has listened to them.** The beat was measured for the Floss only. For the others we take it from the lengths: song and dance loops of the release already match.

## What carries over and what doesn't

| Carries over | Doesn't, or needs work |
|---|---|
| Turns of all limbs, spine, head and fingers | Bone lengths: hands that touch the body or each other will miss a little on Link, more as a child |
| Hip movement, scaled by leg length | Foot contact: VI-Emotes also moves the feet onto the floor while playing, the clip alone doesn't |
| Intro and loop point | 7 spine bones and 5 bones per palm: a skeleton with fewer has to take the total turn, not each part |
| Walking versions (as a separate clip) | Walking speed is in the mod's own list, not in the clip |
| Music, from its own files (see [Packs](#packs-dances-with-their-songs)) | Faces, props, cloth |
| | Group emotes: each part is a clip, but placing the partners is the mod's job |

## What a player would need

1. **Without Fortnite:** download VI-Emotes themselves and make a pack from it. Works today for 120 emotes. We can't ship or host the clips.
2. **With their own Fortnite:** export `.psa` files with GTA-6-Emotes' exporter or FModel. `emoteclip.py` doesn't read `.psa` yet. It would be the better source: real bone
   lengths, a full rest pose and the loop points in the montage. Not started, because there was no real file to test against.

A mod can be released with an empty emote folder and these tools, never with the dances or songs.

## Credits

- [VI-Emotes](https://github.com/skicarver522/VI-Emotes) by skicarver522 (MIT): the `.vian` format, read from its source.
- [GTA-6-Emotes](https://github.com/dreddsy/GTA-6-Emotes) by dreddsy (GPL-3.0): how emotes come out of Fortnite, and the idea of applying turns from the rest pose. Read only, no code used.
- KaboWabo/Kabosune (me :3), AI assistance (Claude Opus 5.6)
