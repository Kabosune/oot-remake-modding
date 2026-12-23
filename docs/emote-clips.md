# Emote clips: Fortnite-style dances as neutral data

How the two public GTA VI emote mods store and get their dances, and [tools/emoteclip.py](../tools/emoteclip.py), which turns one clip you
already have into plain JSON that a mod for Link can use. Written 23 December 2026. This page covers the data only: playing a clip on
Link is separate work, and **nothing here has been seen in the game**.

**No clips are in this repo, and none may be added.** Emotes, their music and icons belong to Epic Games, and a converted copy is still theirs. The
licences of the mods below cover their code, not the dances. The test clips are made by hand in the test. This tool is MIT, like the repo.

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

## What carries over and what doesn't

| Carries over | Doesn't, or needs work |
|---|---|
| Turns of all limbs, spine, head and fingers | Bone lengths: hands that touch the body or each other will miss a little on Link, more as a child |
| Hip movement, scaled by leg length | Foot contact: VI-Emotes also moves the feet onto the floor while playing, the clip alone doesn't |
| Intro and loop point | 7 spine bones and 5 bones per palm: a skeleton with fewer has to take the total turn, not each part |
| Walking versions (as a separate clip) | Walking speed is in the mod's own list, not in the clip |
| | Faces, props, cloth, and the music, which is separate files |
| | Group emotes: each part is a clip, but placing the partners is the mod's job |

## What a player would need

1. **Without Fortnite:** download VI-Emotes themselves and point the tool at a `.vian`. Works today for 120 emotes. We can't ship or host the clips.
2. **With their own Fortnite:** export `.psa` files with GTA-6-Emotes' exporter or FModel. `emoteclip.py` doesn't read `.psa` yet. It would be the better source: real bone
   lengths, a full rest pose and the loop points in the montage. Not started, because there was no real file to test against.

A mod can be released with an empty emote folder and this tool, never with the dances.

## Credits

- [VI-Emotes](https://github.com/skicarver522/VI-Emotes) by skicarver522 (MIT): the `.vian` format, read from its source.
- [GTA-6-Emotes](https://github.com/dreddsy/GTA-6-Emotes) by dreddsy (GPL-3.0): how emotes come out of Fortnite, and the idea of applying turns from the rest pose. Read only, no code used.
- KaboWabo/Kabosune (me :3), AI assistance (Claude Opus 5.6)
