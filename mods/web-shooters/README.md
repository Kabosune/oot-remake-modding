# Web Shooters

Spider-Man's web shooters with Fortnite's way of swinging, for Link in the Ocarina of Time remake, running on
[KaeGae Core](../../api/README.md). A port of [GTA-6-Webshooters](https://github.com/dreddsy/GTA-6-Webshooters) by dreddsy.

**Download: [`web-shooters.zip`](https://github.com/Kabosune/oot-remake-modding/raw/main/releases/web-shooters.zip)** (0.1.2). It needs
[KaeGae Core](https://github.com/Kabosune/oot-remake-modding/raw/main/releases/kaegae-core.zip) 0.9.4 installed as well, and game version **1.1.1**: on 1.0.0 it says so in the
log and stays off.

**Status, 23 December 2026: works in Fritchii v6.5 on 1.1.1 with Core 0.9.4.** New in 0.1.2: better animations, a calm "Minimal" choice, and the hookshot look
([what changed](#what-012-changed)).

## Installing

1. Install `kaegae-core.zip` (0.9.4) if you don't have it yet. Replace an older Core's whole folder.
2. Switch **Mouse Grab off**: it uses the left mouse button too.
3. `python3 tools/kaegae.py install releases/web-shooters.zip` puts the mod in and picks a free module slot. By hand: copy the zip's folder into the
   emulator's load folder, and if another mod already uses `exefs/subsdk2`, rename this one's to a free `subsdk3` ... `subsdk8`.
4. Close and reopen the emulator, and switch the mod on in the game's Add-Ons.

## What has been seen in the game

**0.1.2**, 23 December 2026 (Fritchii v6.5, 1.1.1, Core 0.9.4):

- KaboWabo played a test build with these animations and is happy with them.
- One test session with Animations on Full, child and adult Link: throwing upwards, one and two hands, hanging, letting go, falling, walls, landings, some skids, area changes,
  and the look at the camera. After it his eyes were corrected (they looked at the ground), Minimal was added, and a web that runs down from him got a hold of its own.
- One test session with the hookshot look, as child Link: grip, chain, hook and letting go look right. Close to a wall the chain can go through ledges.
- On a custom map (the forest course) low and flat webs swing him: 175 webs in the log, none dragged him. Maps made of boxes, and webs on something that really moves, weren't seen.
- Not reported one by one: Minimal, webs thrown downwards, sideways and backward skids, a web that runs down from him, the hookshot as adult Link and how it sounds.

**0.1.0 and 0.1.1:** from the emulator's logs of three sessions on 22 December 2026 (Fritchii v6.5, 1.1.1, Core 0.9.4, with other mods on): two with 0.1.0, then one with 0.1.1,
with every setting at its default. KaboWabo played them, and says everything works.

| | In the logs |
|---|---|
| Putting them on, webs, swings, letting go, skids, landings | yes: 73 webs in about 3 1/2 minutes with 0.1.1, 113 with 0.1.0 |
| The poses on his bones, the webs at his hand | yes, child Link: the web starts within 0.2 m of his hand in 250 of 270 samples (0.1.1); at worst it was 1.3 m off |
| The mod's own sounds | the sound stream opens; how they sound is KaboWabo's word |
| Another area | yes: with 0.1.1 from the Deku Tree to Kokiri Forest while flying, just after a web; with 0.1.0 also with a web still in his hand. He is let go, and can swing in the new area |
| Hurt, or the Mods menu opened, in mid flight | yes: he is let go and can swing again afterwards |
| Swimming, climbing | the mod noticed both and stayed out of the way; he went into them on foot, not from a web |
| Adult Link | not in these three sessions; with 0.1.2, see above |
| Talking to someone in mid swing | **no**: the only events while they were on were the area changes |
| Being dragged by something that moves | **no**: one web in 0.1.0 stuck to an actor and was let go at once. 0.1.1 dragged him on custom maps, whose ground it took for a mover; a real moving thing has only been in the module tests |
| Taking them off, jumping off a skid | **no** |
| Game version 1.0.0, a real console, Longshot | not tried |

What isn't in the logs has passed the module tests, which use stand-ins for the game.

**Speed:** in play a frame of the game took 19 to 41 ms by the emulator's own count, up to about 3 ms of it this mod (8 % at most). Putting them on made one frame about 30 ms longer.

## What 0.1.2 changed

- **Better animations**, child and adult. With two hands on the web he holds it in front of him and no longer across his face, letting go doesn't jerk his body round, landings and skids
  have weight, he turns towards a web beside or behind him, and every trick ends its own way.
- **Animations: Full, Minimal or Off.** Full is the default. Minimal is one calm pose with one hand on the web. See [Settings](#settings).
- **He looks at the camera** now and then: high in a one-handed swing, or while he hangs still. Only in Full.
- **Swing with: Webs or Hookshot.** With Hookshot the game's own hookshot and chain are shot instead of a web. Webs is the default.
- **Webs swing him on custom maps too.** In 0.1.1 a low or flat web dragged him over the ground there.
- Everywhere else he swings as in 0.1.1. The speeds, the controls and the webs' own look and sounds haven't changed.

## What 0.1.1 changed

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

**Swing with: Webs / Hookshot** (new in 0.1.2; seen in the game as child Link, not yet as an adult). Webs is the default. With Hookshot he holds the game's own hookshot in his right
hand, and its chain and hook are shot instead of a web, with the chain's own sounds. The swinging is exactly the same, and it is only a look: he isn't given a hookshot, and it
doesn't matter whether he has one, or whether he is a child. The hookshot comes out with the first shot, stays in his hand while he flies and is gone a quarter of a second
after he is on his feet. There is one chain, so he swings with one hand, and nothing stays on the wall. It needs Webs on, and Animations on Full or Minimal; if the game doesn't hand
out the hookshot's model, there are webs, the log says so, and it is tried again after half a minute.

Size of the world, web range, swing strength, gravity, wait between webs, swing camera and its strength, sound volume, own or the game's sounds, aim marker,
dust, and for testing: web timing, how Link is moved, whether he is turned, a debug overlay and a detailed log.

**Animations** has three choices: **Full** (as it comes: every swing, trick and landing has its own moves), **Minimal** (one calm pose for everything: one hand on
the web, the other arm down, no tricks and no look at the camera; only the pose changes, he swings just the same) and **Off** (Link keeps the game's own moves, which
look stuck in the air). It may be changed in mid swing. A setting saved when this was an on / off switch keeps its meaning; version 0.1.1 and older take Minimal for On.

If something goes wrong, each of these can be switched off by itself: animations, webs, own sounds, dust, swing camera, cuffs on his wrists (off to begin with),
and keeping the shoot button from the game. Sound volume 0 turns off all of the mod's sounds.

## How it works

| File | What it does |
|---|---|
| [src/web.h](src/web.h) | the interface between the parts |
| [src/swing.c](src/swing.c) | the swing core: rope, aiming, states, camera, choice of clip |
| [src/strand.c](src/strand.c), [src/sound.c](src/sound.c) | the webs on screen, dust, sounds: see [tools/README.md](tools/README.md) |
| [src/hookshot.c](src/hookshot.c) | the hookshot look: the game's hookshot and chain instead of webs |
| [src/anim.c](src/anim.c), src/clips_data.c | the animations, put on Link's bones; the clips are made with [tools/anim](tools/anim) |
| [src/main.c](src/main.c) | joins the parts on Core's events, moves Link, the camera, the overlay |
| [src/game.c](src/game.c) | the game's physics rays, the actors they hit, turning Link, his fall distance, whether he is free |
| [src/settings.c](src/settings.c) | the settings page, buttons, keyboard and mouse |
| [src/fallback.c](src/fallback.c) | weak stand-ins: a part that is linked in replaces its own |

In every one of Link's movement updates the core gets where he is and last frame's camera, and answers where he should be. The mod puts him there with
`kae_player_move` and sets his speed to zero, so that the game's gravity doesn't add up; when he is let go he gets the core's speed. All rays are
cast on the game's thread. What was found in the game for this is in
[docs/physics-rays.md](../../docs/physics-rays.md).

On a map made with the [map builder](../../docs/map-builder.md) the ground is on actors whose bodies could move by type. The mod knows them by name
(`<map>_Host_00`, `<map>_Mesh_00`) and takes them for fixed ground, so webs swing him there instead of dragging him. New in 0.1.2.
Seen in the game on the [forest course](../../docs/forest-course.md#what-webs-hold-on-to-here): 175 webs in the log, none of them on an actor.

He is let go at once in events and talks, menus, water, on ladders and ledges, while riding, carrying, hurt or dead, when an area loads, and after 3 seconds
with nothing under him. The web shooters stay on.

Link himself stays upright: the leaning is in his pose. For the animations the body in Link's model gets a copy of its function table with one function
changed, from when the web shooters are put on until about a second after they are taken off. The rules that keep this safe are at the top of `src/anim.c`.

Now and then he looks at the camera: high in a one-handed swing, or while he hangs still. It ends as soon as anything else happens. Not in Minimal.

The mod claims no code cave and no memory of the game.

## Is it slow because of this mod?

Every 10 seconds the log gets two lines, whether the web shooters are on or off:

```
web shooters: 10 s, off, at work in 0 of 600 frames: 16.7 ms a frame, longest 21; ours 0.004 ms (0.02 %), longest 0.09; 0.0 rays, most 0; 0 rectangles
web shooters: ours, us a frame: frame 0.4, input 2.1, move 0.1 (swing 0.0 with rays 0.0, pose 0.0, webs 0.0, sound 0.0), model 0.0, view 0.3, draw 0.0
```

(The numbers here are made up.) "A frame" is Core's frame event. In play it came twice for each picture of the game in the session above ("at work in" half of the frames shows
that), and then a real frame, and our part of it, is twice as long as these lines say. The percentage is right either way. The first compares a whole frame with this mod's part of it; the second splits that part by event. Long frames with a small "ours" come from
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
