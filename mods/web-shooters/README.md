# Web Shooters

Spider-Man's web shooters with Fortnite's way of swinging, for Link in the Ocarina of Time remake, running on
[KaeGae Core](../../api/README.md). A port of [GTA-6-Webshooters](https://github.com/dreddsy/GTA-6-Webshooters) by dreddsy.

**Status, 22 December 2026: version 0.1.1, not released.** 0.1.0 was played once; 0.1.1 fixes what that test showed and has only passed its tests, which use
stand-ins for the game. **1.1.1 only**: on 1.0.0 it says so in the log and stays off. It needs KaeGae Core 0.9.4.

| | |
|---|---|
| **Seen in the game** (0.1.0, 1.1.1, Fritchii v6.5, about 50 seconds as child Link in one place, at around 10 frames a second) | putting them on, webs, swings, letting go, skids, landings, the mod's own sounds, the poses on his bones |
| **Not seen yet** | anything of 0.1.1; adult Link; another area in mid swing; talking to someone in mid swing; being dragged by something that moves; a normal frame rate; a real console |

What 0.1.1 changes:

- **The clock.** 0.1.0 took the system's clock for 19.2 MHz, but it runs at 31.25 MHz here, so everything in the mod went 1.63 times too fast. Now the mod asks the
  system. Swings are slower than in 0.1.0: that is the original's speed.
- **A slow frame can't make the next one slower.** At most four steps of the swing are worked out per frame (in the tests at most 108 rays; 0.1.0 needed up to 320 in the
  game). Below 7.5 frames a second he therefore flies slower than the clock.
- **Taken off it does next to nothing**: it looks at the buttons and leaves. No rays, no sound, nothing about his model.
- **Webs, hands and the swing camera go with the picture of him.** The game draws his model where he was put one frame ago; in 0.1.0 the webs and the camera were ahead of it.
- **Two lines in the log every 10 seconds**, also while off: see below.

## Controls

| | Controller | Keyboard and mouse |
|---|---|---|
| Put them on / take them off | L + D-pad right | F8 |
| Shoot a web (hold; let go to fly off) | ZR | left mouse button |
| Steer | left stick | |
| Swing camera on / off | L + D-pad left | F7 |
| Jump off a skid | A | Space |

Every button can be changed on the mod's page in the Mods menu (- and + together), and given another key. The keys above are read by the
mod itself and can be switched off there. F7 stands in for the original's F9, which also changes Fritchii's GPU accuracy. Core's Keyboard switch has to be on
for the keys, and the emulator has to pass the mouse on for the mouse button.

They start taken off, and until they are put on nothing about Link is changed.

While the web shooters are on, the game doesn't see ZR (there is a switch for that). While they hold Link it sees only the right stick, + and -.
Mouse Grab uses the left mouse button too: switch one of them off.

## Settings

Size of the world, web range, swing strength, gravity, wait between webs, swing camera and its strength, sound volume, own or the game's sounds, aim marker,
dust, and for testing: web timing, how Link is moved, whether he is turned, a debug overlay and a detailed log.

If something goes wrong, each of these can be switched off by itself: animations, webs, own sounds, dust, swing camera, cuffs on his wrists (off to begin with),
and keeping the shoot button from the game. Sound volume 0 turns off all of the mod's sounds.

## How it works

| File | What it does |
|---|---|
| [src/web.h](src/web.h) | the interface between the parts |
| [src/swing.c](src/swing.c) | the swing core: rope, aiming, states, camera, choice of clip |
| [src/strand.c](src/strand.c), [src/sound.c](src/sound.c) | the webs on screen, dust, sounds: see [tools/README.md](tools/README.md) |
| [src/anim.c](src/anim.c), src/clips_data.c | the animations, put on Link's bones; the clips are made with [tools/anim](tools/anim) |
| [src/main.c](src/main.c) | joins the parts on Core's events, moves Link, the camera, the overlay |
| [src/game.c](src/game.c) | the game's physics rays, the actors they hit, turning Link, his fall distance, whether he is free |
| [src/settings.c](src/settings.c) | the settings page, buttons, keyboard and mouse |
| [src/fallback.c](src/fallback.c) | weak stand-ins: a part that is linked in replaces its own |

In every one of Link's movement updates the core gets where he is and last frame's camera, and answers where he should be. The mod puts him there with
`kae_player_move` and sets his speed to zero, so that the game's gravity doesn't add up; when he is let go he gets the core's speed. All rays are
cast on the game's thread. What was found in the game for this is in
[docs/physics-rays.md](../../docs/physics-rays.md).

He is let go at once in events and talks, menus, water, on ladders and ledges, while riding, carrying, hurt or dead, when an area loads, and after 3 seconds
with nothing under him. The web shooters stay on.

Link himself stays upright: the leaning is in his pose. For the animations the body in Link's model gets a copy of its function table with one function
changed, from when the web shooters are put on until about a second after they are taken off. The rules that keep this safe are at the top of `src/anim.c`.

The mod claims no code cave and no memory of the game.

## Is it slow because of this mod?

Every 10 seconds the log gets two lines, whether the web shooters are on or off:

```
web shooters: 10 s, off, at work in 0 of 600 frames: 16.7 ms a frame, longest 21; ours 0.004 ms (0.02 %), longest 0.09; 0.0 rays, most 0; 0 rectangles
web shooters: ours, us a frame: frame 0.4, input 2.1, move 0.1 (swing 0.0 with rays 0.0, pose 0.0, webs 0.0, sound 0.0), model 0.0, view 0.3, draw 0.0
```

(The numbers here are made up.) The first compares a whole frame with this mod's part of it; the second splits that part by event. Long frames with a small "ours" come from
somewhere else, with one exception: what our rectangles cost the graphics card isn't in it, only how many there are.

## Building and testing

```
python3 tools/kaemod.py mods/web-shooters --no-core --name "Web Shooters" --out web-shooters.zip
python3 tests/test_web_shooters.py         # the swing core
python3 tests/web-shooters-look/run.py    # webs and sounds
python3 tests/web-shooters-anim/test_anim.py   # the animations
python3 tests/test_web_shooters_game.py    # the module in a fake game
```

## Licence and credits

GPL-3.0 ([LICENSE](LICENSE)), unlike most of this repository, because it is a port of GPL-3.0 code. No files from Fortnite, GTA or Marvel are in it.

- [dreddsy](https://github.com/dreddsy/GTA-6-Webshooters): the original, commit `59bf974`
- KaboWabo/Kabosune (me :3): idea, direction, in-game testing
- AI assistance (Claude Opus 5.6)
