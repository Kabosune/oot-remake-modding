# Emotes (prototype)

One Fortnite-style emote on Link in the Ocarina of Time remake, running on [KaeGae Core](../../api/README.md). It was made to find out how well
such emotes carry over to him. They do: he dances the Floss as a child and as an adult.

**This is a prototype, not a release: there is no download, and it comes without any animation.** The mod is our own code (MIT). The dances belong
to Epic Games, so no clip, music or icon is in the repo and none may be added. You bring a clip, or make the made-up test one below.

**Status, 23 December 2026:** works in Fritchii v6.5 on game 1.1.1 with the released Core 0.9.4. On 1.0.0 it is written to say so in the log and stay off (not tried).

## Trying it

1. Make an emote file. `python3 mods/emotes/tools/make_test_clip.py test.json` writes a made-up one. For a real clip, see [Clips](#clips).
2. `python3 mods/emotes/tools/bake.py test.json emote.kemote`, and put `emote.kemote` in `kaegae/emotes/` on the (emulated) SD card.
3. `python3 tools/kaemod.py mods/emotes --no-core --name "Emotes" --out emotes.zip`, then `python3 tools/kaegae.py install emotes.zip`.
4. In the game, stand still and press **L + X**. Press it again, move, or press any other button to stop. The right stick and R3 still turn the camera.

The button is on the Mods menu, where it can be changed. "Detailed log" there writes his bones, feet and the time taken four times a second.

## When it stops

The combination again, any other button, the left stick, being hurt or losing health, the Mods menu, an event or talk, riding, water, climbing, ledges, leaving the
ground, being moved more than 25 cm, his model being made again (another area), or the game not updating him for a while. Then his bones go back to the game's within 0.15 seconds.
The same reasons keep it from starting. What the mod can't read counts as a reason too. It writes nothing but bone matrices and one pointer in his model, nothing in a save,
and it only ever opens its emote file for reading.

## What has been seen in the game

One session on 23 December 2026 in a separate Fritchii copy, driven by recorded inputs and read from the log and pictures.

| | Seen |
|---|---|
| The Floss from all sides, child and adult | yes. One loop ran for 204 seconds |
| The finished bones are the ones asked for | yes: 0.00 degrees off |
| Feet on the ground | yes. Ankles at 5 to 7 cm for the child (6 cm standing), 9 to 11 cm for the adult (10.6 cm); they don't slide |
| Cap, tunic, sword, shield | they follow. The arm behind his back passes close to the shield; whether it cuts into it wasn't measured |
| Sword and shield drawn | he dances with them in his hands |
| Stopped by the combination, the stick, B, an attack, the pause menu, the Mods menu | yes, back to normal each time |
| Stopped by a hit (his own bomb) | yes |
| A loading screen | pressing it as one begins is refused. After three area loads the emote worked on the new Link |
| Cost | 21 to 43 microseconds a frame. 41 to 42 updates a second in the same place with it on and off |
| **Holding a bomb over his head** | **a known flaw: it still starts, and the bomb hangs from his hand** (it still goes off, and that ends the emote). The [state bit](../../docs/physics-rays.md#what-link-is-busy-with) for carrying stays 0 |
| A cutscene or talk that begins while he dances, riding Epona, swimming, climbing, ledges, death | not tried in the game; the tests below cover them with stand-ins |
| A slope or stairs under his feet | not checked: the feet stay at the height of his own ground point |
| Game version 1.0.0, a real console, Longshot, other mods that pose him | not tried |

## How it works

Every frame the game works out Link's joints, then one function turns them into world matrices for drawing, cloth, cap and gear. The mod gives **that one model** a copy of its
function table with that single function replaced: it writes our joints, then calls the game's. So the game's animation keeps running underneath, and everything that
hangs on him follows by itself. When the emote is over the game's own table goes back. (An older try, on the branch `emote-mod`, asked the game's animation system for a
pose instead. Link only twitched, because his own animations ask again every frame.)

**His skeleton.** The child has 309 bones and the adult 327, and the names of the joints are the same. The mod writes 20 body and 30 finger joints and leaves all others alone:

| | Hangs on | Moved by |
|---|---|---|
| Cap, hair, collar, sleeves, skirt, belts, boot strings (`Ph_*`) | head, chest, arms, waist, shins | the game's cloth |
| Sword and shield in his hands | `Weapon_L`, `Weapon_R` on the wrists | separate actors that follow |
| Sword and shield on his back, things on the belt | `Pod_A` on the chest, `Pod_B` on the waist | the same |

**His proportions.** A clip is stored as turns away from a T pose, so bone lengths don't matter. The hips' movement and the places of the feet are stored in leg lengths; each
foot is put under Link's own hip and the knee is worked out from there, with the hips lowered if a leg can't reach. The child's leg is 0.44 m, the adult's 0.70 m.

**With [Web Shooters](../web-shooters/README.md)**, which poses the same model: while that mod has him, this one refuses. Read in the code, not tried together.

| File | |
|---|---|
| [src/main.c](src/main.c) | buttons, when it may run, fades |
| [src/pose.c](src/pose.c) | the function table, putting a clip on Link |
| [src/clip.c](src/clip.c) | reading and checking the emote file |
| `src/link_rest.h` | his joints at rest, made from the romfs by [tools/make_rest.py](tools/make_rest.py) |

## Clips

**The neutral format** (`.json`): `version` 1, `name`, `fps`, `frame_count`, `loop`, `loop_start_frame` if it isn't 0, `bones` (`name`, `parent`, `rest_translation`,
`rest_rotation`) and `frames` (`root_translation`, and `rotations` for every bone). Rotations are `[x, y, z, w]` relative to the parent. Metres, Y up, facing +Z, his left is +X.
The bone names are in [tools/make_test_clip.py](tools/make_test_clip.py). The last frame is one step before the frame the loop goes back to.

**The mod's format** (`.kemote`, little endian): `KEMO`, u16 version 1, u16 bones (50), u32 frames, u32 first frame of the loop, float frames a second, u32 loops, 32 bytes of name. Then
436 bytes a frame: 50 rotations of four s16 (character space, away from a T pose), the hips' movement and the places of the left and right foot (three floats each, in leg lengths).
At most 1 MB, which is over a minute.

## Tests

```
python3 tests/test_emotes.py --plain     # or --console; add child, adult or rest for one part
python3 tests/test_emotes.py --plain --clip <file.json>
```

The real module and the real Core on a stand-in for the game, without game files: the pose and the feet on both Links, 19 ways to end it, an area change, a model another mod has, broken files.

## What a full emote wheel would take

Sizes are guesses next to this prototype (about 700 lines of C).

| Part | Size | |
|---|---|---|
| **The wheel** | small to medium, 300 to 500 lines | Hold a button, point with the right stick, let go. Core already draws text and shapes over the game. No pictures: icons would be someone's artwork |
| **More emotes** | small in code, open-ended in care | Read a folder of `.kemote` files, loading one when it's picked. The Floss takes 21 kB. Each dance needs a look on both Links. Ones that travel, lie down, spin or use props need more: root movement, a check for walls, bending the feet to the ground |
| **Music** | medium, 200 to 400 lines | **A mod can play its own sound.** Web Shooters opens its own `nn::audio` output in the game, next to the game's. Emotes would stream a file from the SD card the same way. Not tried here: long streams, turning the game's music down, pausing. The songs are licensed; players would have to bring their own |
| **NPCs joining in** | large, and a research job first | 98 `Npc_` models share Link's 60 body bone names, so the same clips should fit after measuring each rest pose. Open: finding the ones nearby, how their models are laid out in memory, keeping them from walking or talking, and giving every one back safely. Start with one Kokiri |
| **Clips for players** | the real obstacle | Nobody can be given Epic's dances. Either players convert their own, or the mod ships dances we made ourselves |

Worth it as wheel, own dances and a folder for more. Leave NPCs for later.

## Credits

- KaboWabo/Kabosune (me :3)
- AI assistance (Claude Opus 5.6)
- The bone functions were found for [Web Shooters](../web-shooters/README.md). That mod is GPL-3.0 and none of its code is in here.
- The idea comes from [VI-Emotes](https://github.com/skicarver522/VI-Emotes) (MIT) and [GTA-6-Emotes](https://github.com/dreddsy/GTA-6-Emotes) (GPL-3.0). No code of theirs is in here.
