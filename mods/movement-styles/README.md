# Movement Styles

The movement of Quake, bunny hopping, Apex Legends and Deadlock for Link in the Ocarina of Time remake, running on
[KaeGae Core](../../api/README.md). The movement itself is the solver, climbing and grapple of
[portable-mods](https://github.com/Kabosune/portable-mods), its files used as they are.

**Download: [`movement-styles.zip`](https://github.com/Kabosune/oot-remake-modding/raw/main/releases/movement-styles.zip)** (0.2.1). It needs
[KaeGae Core](https://github.com/Kabosune/oot-remake-modding/raw/main/releases/kaegae-core.zip) 0.9.4 installed as well, and game version **1.1.1**: on 1.0.0 it says so in the
log and stays off.

**Status, 23 December 2026: 0.2.1 works in the game** (1.1.1, child Link, in Fritchii, played by hand in the Apex style). Quake and bhop were
seen in the game in 0.1.x only. Deadlock, Quake CPMA, Everything and adult Link haven't been tried in the game at all: see [What was tested](#what-was-tested).

**Known fault:** running over the top edge of a ladder makes Link fall instead of climbing down. Switch the mod off before you climb down one.

It starts switched off, and until it is switched on nothing about Link or his buttons is changed.

## Installing

1. Close the emulator. Install `kaegae-core.zip` (0.9.4) if you don't have it yet. Replace an older Core's whole folder.
2. `python3 tools/kaegae.py install releases/movement-styles.zip` puts the mod in and picks a free module slot. By hand: copy the zip's `0400486024DEC000` folder into the
   emulator's load folder, and if another mod already uses `exefs/subsdk2`, rename this one's to a free `subsdk3` ... `subsdk8`.
3. Open the emulator again and switch the mod on in the game's Add-Ons.
4. In the game, press L + D-pad down (or F3) to switch the movement on. It starts in the bhop style; L + D-pad up picks the next one, and so does the mod's page in the Mods menu.

It has only been played in Fritchii.

## Controls

| | Controller | Keyboard and mouse |
|---|---|---|
| Switch it on / off | L + D-pad down | F3 |
| Next style | L + D-pad up | |
| Jump; hold it to hop on | the game's own jump button: X, or B with the game's option Swap Jump Controls | Space, or the mouse wheel down |
| Crouch, slide | the game's put away button: B, or X with that option | C or left Ctrl |
| The style's own move: grapple, ledge boost (Apex), dash (Deadlock, Everything) | L | Q |
| Tap strafe (Apex, Everything) | flick the stick right after a jump | mouse wheel up |

Why these: X already means jump to anyone who plays the game. Put away is a button you don't need while running, and standing still it is the game's as before. L is taken only in styles
with a move of their own, and R opens the same item bar. By default Y (attack), ZR (use item) and R are left alone.

All of them can be changed on the mod's page in the Mods menu (- and + together). The game doesn't see jump while the mod is on, so there is never a second jump of its own on top.
Everything else is the game's as always:

- **A** on the ground gives Link back for a moment, so talking, doors, lifting and rolling work. A jump ends that moment. Held down to dash, he is back in the style's movement after a
  third of a second.
- **ZL** on the ground too: while you target, Link is the game's, his shield and his jump included.
- In deep water he swims as always, and ladders and climbable walls in front of him are the game's too.
- Pushing against a wall, and standing still, as well. He is taken again as soon as you move on.

## Styles

| | Runs at | What it does |
|---|---|---|
| Quake | 9.5 m/s | Quake 3: every hop with a strafe adds speed, up to the top speed in the settings |
| Quake CPMA | 10 m/s | the Challenge ProMode kind: faster gains with a side strafe, and steering in the air without losing speed |
| **Bhop (Half-Life)**, the default | 8.5 m/s | bunny hopping: hold jump, swing from side to side. Turns hard in the air, gains a little with each swing |
| Apex Legends | 7.5 m/s | slides, slide jumps, tap strafes, wall bounces, climbing, mantles, superglides, a grapple |
| Deadlock | 7.2 m/s | slides, wall bounces, and dashes from a stamina bar that can run into a jump |
| Everything | 9 m/s | portable-mods' "Custom" mix: hops, slides, dashes and wall bounces together |

Child Link's own run is about 4.5 m/s (measured in the game). These are portable-mods' numbers, a metre there being a metre here; its author's approximations, not values out of those games.

**Run before you jump.** As in the originals, jumping from standing gets you next to nowhere, above all with jump held in the Half-Life style (about 1 m/s).

**Jumping** is easier than in the originals, on purpose. A press counts for a quarter of a second, also while Link is still the game's; just off an edge he can still jump;
holding the button hops on in every style; and running uphill he jumps as high as on flat ground. In Apex, an edge the jump clears anyway is jumped, a higher one climbed.
From standing he goes straight up, about 1.1 to 1.3 m.

**Air strafing with a stick.** In those games you strafe by turning the view with the mouse while holding a side key. With a stick and a camera behind Link that
isn't possible, so by default the mod turns the view it gives the solver for you: push the stick to one side of where he flies, then to the other. The solver doesn't know the
difference and gets no extra speed. It can be switched off ("Air strafe help").

## Settings

Style, buttons, keyboard and mouse keys, air strafe help, tap strafing with the stick, holding jump to hop on (on, off, or only in the styles that had it), jump height, top speed (30 m/s), size of the movement, climbing, superglide help, grapple,
fall damage, speed readout (off, speed, details), and for testing: how Link is moved, whether he is turned in the air, a detailed log.

- **Fall damage** on: hopping down a hill doesn't count as one long fall, but after a drop of more than 6 m the landing is the game's, with what it does to him then.
- **Superglide help**: in Apex the crouch has to come in the frame after the jump. Here it may come 80 ms later. 0 makes it as strict as the original.

## With other mods

With **Web Shooters** on, ZR shoots and X jumps, and nothing clashes. If you put jump on a button another mod takes (ZR, say), the mod notices at the first press, jumps with a free
button meanwhile (X if it can) and says on the screen which one. When the button is free again, it goes back. When a web takes Link, or FPV Drone flies, this mod lets go at once and stays away until
the game gets your controls again. Two mods never move him together. Only Web Shooters has been tested for this, in the stand-in for the game; FPV Drone hides the controls in the same way.

## What was tested

**Played by hand**, 23 December 2026, build 0.2.1, Apex, about a minute and a quarter with the mod on, next to six other mods. The player says it works. From the log:

| | |
|---|---|
| Jump button | the game's option was read ("the game jumps with X"); 19 jumps and 31 hops |
| No second jump | the game's own jump counter went up once in that time, while Link was the game's |
| Apex | 12 wall bounces, 5 climbs (0.4 to 1.6 m), a slide from 7.7 to 11.5 m/s |
| Given back and taken again | a hard landing, climbing, standing; given back for deep water at the end |
| Cost | 0.16 to 0.29 ms a frame event |

**Seen in the game with scripted input**, 22 December 2026, builds 0.1.0 to 0.1.3, in Kokiri Forest, Hyrule Field and Castle Town:

| | |
|---|---|
| Off | he walks as always, and the buttons are his own again after switching off |
| Speed | the log's speed is the real one: 8.5 m/s logged, 8.0 to 9.0 m a second by his position, at 45 frames a second and at 15 |
| Bhop | 14 hops with the stick swung from side to side: 8.5 to 11.4 m/s |
| Quake | the same for 10 hops: 9.5 to 27.9 m/s |
| Apex | slide 7.6 to 11.4 m/s, slide jump 13.1, wall bounces, the grapple with its rope (17.3 m/s) |
| Given back and taken again | talking, targeting, ledges, deep water, ladders, a fall of 7 m, through the gate into Castle Town |
| Web Shooters 0.1.1 | a web takes him out of a run at once; when a web finds nothing, he is this mod's again |
| Looks | he runs and jumps with the game's own animations and faces where he goes; no shaking seen |
| Cost | the frame rate in one place was about the same with the mod on and off (32 to 34 a second, measured with 0.1.0); ours takes up to 0.2 ms a frame event |

Not seen in the game: Deadlock, CPMA and Everything, mantle jumps, superglides, tap strafes, keyboard and mouse, adult Link, jumping with B (Swap Jump Controls on), and 0.2.1 together with
webs. All of those only pass on the PC.

On the PC:

- the same keys through portable-mods' own solver and through this mod's core at 20 to 240 frames a second: the speed after 5 s is the same within 2 %, the place within 1 m.
  With uneven frames he is up to 5 % faster, because keys land later;
- the sandbox's own numbers for a slide jump, tap strafes and a superglide;
- stairs, slopes, ceilings, a moving platform and 60 mazes at up to 30 m/s: he never ends up in a wall;
- the built module on the real Core with a stand-in for the game: the same speeds at 20, 30 and 60 frames a second as on the PC, 13 reasons to give Link back, a pause, a warp, another area,
  together with Web Shooters;
- jumping: from standing, up slopes of 10 to 40 degrees, on stairs, with the button held, pressed early, pressed while the game had him, over low edges, in all six styles or in Apex;
  and with Web Shooters worn. The same tests fail on 0.1.3: at 20 degrees its Apex jump was 0.4 m high instead of 1.2, and at 30 he ended up in the ground;
- the game's jump button: X and B as the option says, also when it changes while playing; one press gives exactly one jump, the game's or ours, from standing, around the end of targeting
  and of a talk, and when the game has just begun its own; settings saved by older versions; A tapped and held.

The game's own controls are from published guides ([Vulkk](https://vulkk.com/2026/11/06/the-legend-of-zelda-ocarina-of-time-controls-guide/),
[GameWith](https://gamewith.net/zelda-ocarina-of-time/76415)). That X starts the game's jump, and A a roll, is also in a log of the game.

Known: running over the top edge of a ladder he falls instead of climbing down. Slipping off an edge the game may catch him there
while the mod still holds him; it lets go after about half a second.

## Changes

- **0.2.1**: the jump button is the game's own, X or B, and it follows the game's option. Crouch moved from R to put away, so R and ZR are the game's again. Old settings files get the new
  buttons by themselves, except where you had picked one. Holding A to dash no longer takes the movement away. The game's own jump, already begun, goes on instead of being cut off.
- **0.2.0**: jumping. A hill no longer eats the jump. Presses aren't lost any more after the action button, just before he is free or just before he lands. Holding jump hops on in Apex
  and Deadlock too. X jumps while Web Shooters have ZR, and a web that finds nothing doesn't stop him. Low edges are jumped in Apex, not climbed. New settings: the second jump button, jump height.
  A line in the log for each jump press that came to nothing.
- **0.1.3**: hanging on a ladder he stays the game's (pulling down or jumping made him drop off). Ladders are found between the rungs too. A jump or crouch button still held when
  he is given back is no new press for the game: R in water opened the item bar.
- **0.1.2**: in deep water he swims; 0.1.0 let him run along the bottom. 0.1.1 tried to find the water with a ray, which hits none.
- **0.1.1**: ladders are noticed; 0.1.0 ran through them. Wedged in between two walls he is given back.
- **0.1.0**: the first one.

## In the log

Lines start with `movement:`. Every 10 seconds while it is on:

```
movement: 10 s, Bhop (Half-Life), moved Link in 280 of 600 frames: 16.7 ms a frame, longest 21; ours 0.150 ms; 12.0 rays, most 60; top speed 11.6 m/s
```

With the detailed log on, a jump press that comes to nothing says why: `movement: jump ignored: targeting`, `a ladder`, `in the air` and so on. `jump left to the game` means the game saw that press too.

(The numbers are made up. A frame is Core's frame event; in Web Shooters' test it came twice for each picture of the game.)

## How it works

| File | What it does |
|---|---|
| [portable/](portable) | portable-mods' solver, traversal and grapple, byte for byte (commit `2c80611`), MIT |
| [src/move.c](src/move.c), [src/move.h](src/move.h) | the core: 120 steps a second whatever the frame rate, collision with rays, climbing, the stick's help, taking Link and giving him back |
| [src/main.c](src/main.c) | joins the parts on Core's events, moves Link, draws the readout and the rope |
| [src/game.c](src/game.c) | rays, actors, turning Link, his falls, whether he is free: Web Shooters' file |
| [src/settings.c](src/settings.c) | the settings page, buttons, keyboard and mouse |
| math.h, string.h, ctype.h | the few library functions portable/ needs; a module has no C library |

The mod claims no code cave and no memory of the game. What it knows about the game is in [docs/physics-rays.md](../../docs/physics-rays.md).

Left out of portable-mods' movement: the pogo mod (its own character, combat and camera), a lower body while he crouches (he slides standing up), and new animations.

## Building and testing

```
python3 tools/kaemod.py mods/movement-styles --no-core --name "Movement Styles" --out movement-styles.zip
python3 tests/test_movement_styles.py         # the core, next to the original solver
python3 tests/test_movement_styles_game.py    # the module in a fake game
```

## Licence and credits

GPL-3.0 ([LICENSE](LICENSE)), unlike most of this repository, because `src/game.c` comes from [Web Shooters](../web-shooters/README.md). `portable/` is MIT
([its LICENSE](portable/LICENSE)). No code or files from Quake, Half-Life, Apex Legends or Deadlock are in it.

- [portable-mods](https://github.com/Kabosune/portable-mods): the movement
- KaboWabo/Kabosune (me :3): idea, direction, in-game testing
- AI assistance (Claude Opus 5.6)
