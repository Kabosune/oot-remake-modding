# Webs, effects and sounds: notes

For `src/strand.c`, `src/sound.c` and the tools here. Everything is for game version 1.1.1 unless it says otherwise.
**In the game** (Fritchii v6.5, 22 December 2026): the drawn webs and our own sounds, as child Link. Not seen: the real webs, the cuffs, the game's sounds instead of ours.

## What there is

- **Drawn webs** (always there): the web is projected with the game's camera and drawn in rectangles by KaeGae Core. Near the
  camera it is a wound strand of four threads, far away one line at least a pixel wide. At most 8 rays a frame for the live
  web and its fan and 2 for a loose one hide the parts behind walls; Link hides what is behind him. It shoots out in 0.09 s, sags a little when it goes slack, thins out in
  the 0.55 s the swing core lets it fall after letting go, takes its brightness from the game's clock and fades into the haze with distance.
  A fan of threads stays on the wall for 4 seconds. Limits: no see-through colours, no real light on it, no shadow.
- **Real webs** (`web_opt_real`, off by default): the thread a Skulltula hangs from, the effect `HangingWeb`, on a small actor
  of ours, stretched between hand and wall in the way the game's `ExecuteSkulltulaSpiderThread` does. The game then draws, lights
  and hides it. It needs the romfs part from `make_web_actor.py`. Without it the mod asks for the actor once, says so in the
  log after 10 seconds and draws the webs itself.
- **Aim marker** (`web_opt_aim`), **dust** (`web_opt_dust`: Link's own effects `LandGround`, `WallHit`, `Rolling`).
- **Sounds**: worked out from noise and sines while the mod runs, through an output stream of our own that is opened at the first
  use. If that fails, or with `web_opt_own_sounds` at 0, Link's own sounds are started by name.
- **Cuffs on the wrists** (`web_opt_wrist`, **off by default**): a leather cuff between two brass rings with a small spool of
  thread, drawn like the webs, about 250 rectangles and one ray a frame for both. Only shown while the web shooters are on and
  `web_anim_hand` gives measured hands.
  - Right on the PC: it goes all the way round the forearm and only its near side is drawn, so his arm never has to cover it. It
    goes away behind walls, behind his body and when his fist points at the camera.
  - Why it is off: the cuff is 8 cm long, and at 20 m/s a hand measured one frame late is 70 cm behind him. Then it floats beside
    the arm. Whether hands and picture belong to the same frame can only be seen in the game.
  - All or nothing: a shield, a sword or half of his body in front of it doesn't cut it off.
  - The elbow is worked out from the hand and Link's measures (adult or child, told apart by how high the hands are). Better:
    `bool web_anim_elbow(int hand, V3 *world);` in `web.h`, the place of the bone `Arm_2`. `strand.c` uses it as soon as it exists.
  - A real model instead: a cuff made with `tools/kaemesh.py` in an actor like `KaeGae_WebThread` (one for each arm), whose place and
    turn are set from the bone `Arm_2` after Link's pose is done. The game would light and hide it properly. Not worth building
    before the game has shown that such an actor appears at all (`web_opt_real`).

## Connecting it

- `web_strand_init()` inside the mod's start and before `web_sound_init()`: it subscribes to `view`, `draw` and `player_move`
  itself, so `mod.toml` needs those events.
- `web_strand_draw()` and `web_sound_tick()` on the game's thread, once a frame, also while the mod is off. **Not in
  Core's draw event**: that is the render thread, and `web_strand_draw` casts rays and hands sounds and effects over to Link's update.
- The live web starts at the given hand (between both if `hand` is 1); a loose one at `WebStrand.from`, which the core moves.
- Settings to offer: `web_opt_wrist`, `web_opt_aim`, `web_opt_real`, `web_opt_dust`, `web_opt_own_sounds` (0 / 1) and `web_opt_lag` (0 to 3: how many
  camera updates the picture is behind; 1 is a guess. If webs swim against the world while the camera turns, change it).
- Under `[core.imports]`:

```toml
aligned_alloc = "main"
_ZN2nn2os9LockMutexEPNS0_9MutexTypeE = "sdk"
_ZN2nn2os11UnlockMutexEPNS0_9MutexTypeE = "sdk"
_ZN2nn5audio29GetDefaultVirtualOutputDeviceEPNS0_15AudioDeviceNameE = "sdk"
_ZN2nn5audio16OpenOutputStreamEPNS0_16OutputStreamTypeEPNS_2os11SystemEventEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEii = "sdk"
_ZN2nn5audio17StartOutputStreamEPNS0_16OutputStreamTypeE = "sdk"
_ZN2nn5audio17CloseOutputStreamEPNS0_16OutputStreamTypeE = "sdk"
_ZN2nn5audio29GetOutputStreamFreeFrameCountEPKNS0_16OutputStreamTypeE = "sdk"
_ZN2nn5audio17WriteOutputStreamEPNS0_16OutputStreamTypeEPKvi = "sdk"
```

All of these are exported on 1.0.0 and 1.1.1 (checked in both dumps).

## Names for the symbol pack

Offsets in `main` of 1.1.1 (address = offset + `0x80020000`), all read from the code, none called in a running game by us.
`strand.c` asks Core for the name first and uses its own offset only on build `E0F3CCFA`; elsewhere dust, real webs and the
game's sounds stay off and drawn webs and own sounds still work.

| Name | Offset | How it was found |
|---|---|---|
| `XLinkSearchAndEmit` | `0x43FD50` | Called by `ExecuteSkulltulaSpiderThread` with `HangingWeb`. (xlink, &name, handles, 0 effect / 1 sound / 2 both) |
| `ELinkHandleFade` | `0x7BD920` | Called when `ExecuteXLinkXlinkSearchAndEmit` ends |
| `SLinkHandleFade` | `0x7CC800` | The same place, for the sound handle: (handle, -1) |
| `XLinkEventPools` | `0x4E841B0` | Table of event pools those functions look a handle up in |
| `XLinkEventPoolStrides` | `0x4E841C0` | Next to it: the size of an event in each pool |
| `ActorCreateRequest` | `0x372A70` | Called by `ExecuteGenericRequestCreateActor`; also in Sloperina's findings |
| `ActorCreateMgrPtr` | `0x4E91888` | Its first argument there |
| `ActorTreeMgrPtr` | `0x4E90D90` | The walk over the live actors at `0x29B2D10`: mutex at +0, root at +0x38 |

Fields: an actor's XLink is `[[actor+0x270]+0x68]`, with its effect user at +0x70 and sound user at +0x78. A handle is
{s8 pool, s16 index, u32 id}; an event has its id at +0x20, scale at +0xD4, a 3 x 4 matrix at +0xE0 (y along the thread, the start in
the last column), the thread's length at +0x13C and flags at +0x1AC.

## The hookshot look

Read from the 1.1.1 files and `main`, and tried with stand-ins in `tests/test_web_shooters_game.py`.

**In the game** (Fritchii, 23 December 2026, child Link in Kakariko): the grip in his fist, the chain from the muzzle to the hook in the wall, the hook back in the muzzle
when he lets go, an area change, and taking them off in mid swing. Not seen: adult Link, the second chain (webs over 23 m), sword and shield in hand, a pause, death and cutscenes.
The sounds weren't listened to.

The game has two actors that are only a model, for its cutscenes. Neither needs a mod's files, an inventory item or a flag:

| Actor | Model | What we use |
|---|---|---|
| `Dm_Weapon_Range_Longshot` | `Item_Hookshot_Body` | the grip is at the root, the muzzle points along -x, the hook in it hangs on the bone `Tip_HookShot` (x = -0.335 m). The Longshot's parts are hidden unless an animation shows them |
| `Dm_Shootable_HookLong` | `Item_Hookshot_Chain` | the hook at the root, along +z; behind it 23 m of chain on `MainLine_00` to `_59`, each 0.383 m from the one before. Sounds `Dm_0150_HookChainMovement` and `Dm_0150_ChainReturn` in its own list |

One body and two chains are asked for when the web shooters are put on, stay with Link, and are deleted when they are taken off. A web reaches 48 m: the second
chain starts where the first one ends, and past 46 m the links are spaced wider. Bones that aren't needed yet wait in the muzzle.

As made, only the first 0.2 m of the chain shows: its material `Mt_Chain_Transparent` has a mask along the chain. The game's own animation `ChainExtend`
(`Item_Hookshot.anim`) slides it with the texture matrix `ns_tex_mtx0`, from 0 to 0.5 in x. The cutscene prop doesn't play it, so we put the matrix at 0.5. The numbers are the
model's own copy. In the file a number is named by a hash (this one `0x5E0F8E359DEB7624`); in memory that is a pointer to its real name.

| What | Offset | How it was found |
|---|---|---|
| Request's handle: done / failed / release | `0x3AAEF60` / `0xB2FB90` / `0xB2FBC0` | what `ExecuteGenericRequestCreateActor` does with its handle; they compare its state with 3 and 4 |
| handle to link | `0x26E6500` | the same place: (handle, link) |
| cancel a request | `0xB2FA30` | (handle, 1), what the same node does when it is stopped (`0x26E64D8`); it also ends the actor being made |
| link to actor / give it back / clear | `0x13D130` / `0xC660` / `0x20B6F0` | the same place; the first answers through x8 with {actor, counted}, and only for an actor that is alive |
| delete | `0x945E80` | (that answer, 0); jumps to the actor's own delete at `0xA6490` |
| `ActorSetTransform` | `0xC6FD60` | in Core's symbol pack |
| ModelUnit: show a bone | `0x3595810` | slot 0x90 of the function table at `0x4B21960`; sets a bit per bone at unit + 0xE0 |
| ModelUnit: set a whole number of a material | `0x3595B40` | slot 0x108 of the same table: (unit, material, number, value); stores it and marks it as changed |
| ModelUnit: find, set local, get local, work out | see `src/anim.c` | |

A unit has its count of materials at +0xF6 and the materials at +0x108 (0x80 bytes each), or a list of pointers to them at +0x110. A material: +0 what it was made
from (name at +8), +0x28 count of numbers, +0x48 their values. A number's entry, 24 bytes: name at +8, place of the value at +0x10, kind at +0x12 (30: a texture matrix).

A link is 24 bytes and starts as zeros with -1 at +0x10.

## Ways that don't work

- The chain of the Hookshot itself (`Weapon_Range_Hookshot`): its effects and sounds belong to that actor, and an animation stretches its model. The cutscene
  props do work, see the part above.
- The engine's debug lines: the functions are empty in this build.

## Tools and tests

- `make_web_actor.py <your 1.1.1 romfs> <mod folder>`: the actor for real webs, from your own game files. Its output must not be
  shared. It replaces three whole tables, so with a custom map use `--on-top-of <the map's romfs>`.
- `render_sounds.py <folder>`: the sounds as .wav files, to listen to.
- `python3 tests/web-shooters-look/run.py` (needs clang and zstandard): all checks; `--frames <folder>` also makes pictures of the webs.

The look of the webs and the way the sounds follow the swing are ported from
[GTA-6-Webshooters](https://github.com/dreddsy/GTA-6-Webshooters) by dreddsy (GPL-3.0, commit `59bf974`); none of its files are here.
AI assistance: Claude Opus 5.6.
