# The forest course

`maps/forest.toml` is a hard obstacle course in the trees, made for trying out [Web Shooters](../mods/web-shooters/README.md) the same way every time. Seven sections
wind in from the edge of a walled wood to one giant tree in the middle. Every model and texture is our own.

**Status (23 Dec 2026): run in the game.** It loads, every leg has been landed at least once with webs, and the climb to the finish works. Child Link, game 1.1.1, on an emulator, with a
script at the controls and each leg started from its platform; nobody has played the whole course in one go. [What was seen](#seen-in-the-game).

![The course from above, drawn outside the game](images/forest-course.jpg)

```
python3 maps/forest/make.py                 # models and textures, about half a minute
python3 tests/test_course.py                # flies and walks the course with the mod's own code; needs clang
python3 tools/kaemap.py build maps/forest.toml --romfs <your dump's romfs> --out <dir>
python3 maps/forest/picture.py view.png --eye 0 3.5 6 --at 0 9 -40      # a look around, without the game
```

It's a romfs mod like the other maps: no Core and no module slot of its own (Web Shooters needs both). Use one map at a time, and not together with Dark Deku Tree:
both change `Pack/EnvPalette.pack` ([why](map-builder.md#dark-nights)). **The way in** is Kokiri Forest's Deku Tree door, the way out is behind Link where he arrives.

## The route

Shoot at the **orange knots**. All distances are in metres; the gap is from edge to edge. "Time to let go" is how long the button may come up with the leg still
working, web by web: the shortest of child and adult Link under the mod's rule for this map, from `tests/test_course.py`.

| Section | Looks | Gap | Lands on | Time to let go | What it tests |
|---|---|---|---|---|---|
| 1a, 1b Sprout Grove | Green oaks | 20, 21 | 8.0 and 7.2 wide | 0.85 s, 0.70 s | Warm-up: one web, one landing |
| 2 Redwood Run | Red giants, brown ground | 92 straight, 3 webs | 6.4 wide | 1.00, 1.70, 1.30 s | Speed and chained webs |
| 3 The Elbow | Violet corkscrew trees | 58 round a fat trunk, 2 webs | 6.4 wide | 1.00, **0.20 to 0.35 s** | Turning in mid swing |
| 4a Goldcrown | Pale birches, gold ground | 17 | 3.6 wide | 1.40 s | A small landing |
| (on foot) | Blue mushrooms, a beam | Half-metre hops, at a run | A beam 0.7 wide, rising from 8 to 9.6 m | - | Hops and balance |
| 4b Goldcrown | | 30 | **3.2 wide** | **0.20 s** | A far, small landing |
| 4c Needle's Eye | A trunk grown into a ring | 33 | 4.4 wide | **0.25 s** | Through a hole 10.4 m across |
| 5 Rootgate | Dark roots, two gates | 41 | 4.8 wide | **0.30 s** | Swinging under something, twice |
| 6 Slate Wall | A plain blue-grey cliff | 49, 10 up | **A ledge 3.0 wide** | **0.25 s** | Running into a wall, a landing against it |
| 7a King's Clearing | One white giant, red leaves | 83, 2 webs | 3.4 wide | 2.80, 0.60 s | Few anchors, open air |
| (on foot) | A ramp round the trunk | - | The finish, 31 m up, with a golden ball | - | A climb |
| 7b The Long Drop | A blue circle on the grass | 38 out, 31 down | 12 wide | 1.55 s | A long fall and a landing |

With the default settings every leg can be done, also on the collision read back out of a built mod. There the Elbow's time was 0.20 instead of 0.35 s and the
others were the same, so take these numbers as good to about 0.15 s. The tightest are 4b, the Elbow, 4c and 6. If the mod ever treats this map's collision as fixed ground ([below](#what-webs-hold-on-to-here)),
4b gets 0.15 s for child Link and all the others 0.35 s or more.

**Falling** costs height, not the run: there is ground everywhere under the course. Ramps wind up to A, B, C, D, E, F2, H, I and J, so 4b, 5, 6 and 7a each start from a platform with a way
up. F and G have none (go back to E or F2), and K, the ledge on the giant tree, can only be reached through the air.

**Other places:** the hill in the clearing has a 20 degree slope for landings and skids. A knot above the arrival (the "Way out" leg) swings Link from platform A through the exit's
area, for trying to leave in mid swing. A warp in mid swing has a known problem: it can pull Link back.

## Seen in the game

One session on 23 December, Core 0.9.4 and Web Shooters 0.1.1, everything at its default settings. A helper mod steered and let go at set times, so these are a script's tries, not a player's.

| | Seen |
|---|---|
| Loading | Three of three fresh starts with the map as it is now, five of five with the first build. Link stands at the arrival with HUD and control. Out to Kokiri Forest and back in works on foot |
| Frame rate | 60 at the arrival, at the finish and at night. Dips to 40 to 50 in some flights through Redwood Run and King's Clearing, with the graphics chip slowed down by heat (88 °C). Kokiri Forest ran at 50 then |
| On foot | All nine ramps, the hill, and the finish ramp from K to the top. The hops and the beam: two of two at a run, none of two at half speed. He slid off the ramp to D once at a full run |
| Dusk and night | 16:16 to 3:39 looked at: everything can be read, 3:39 is dim |
| Leaving through the exit after a swing | He let go at the "Way out" knot and fell through the exit: Kokiri Forest, with control, not pulled back |
| Slate Wall | Straight on, he hits the wall and hangs there. Along it, he kept about 20 m/s right beside the wall for 1.5 s. Whether that looks like a wall run wasn't judged |
| Skid | Landed at 21 to 26 m/s at the foot of the hill and slid to a stop within 6 to 8 m. Not tried on the steep part |

**The legs.** All misses were put down to the script's timing or steering; nothing in the map was found in the way.

| Leg | Landed | Misses before, and why |
|---|---|---|
| 1a | Yes | 1: let go too late |
| 1b, 4a, 4c, 5, 6, 7b | Yes, first try | None |
| 2 | Yes, more than once | 6: 5 while the script turned the camera too slowly, 1 timing |
| 3 The Elbow | Twice | About 14 before the first, 1 more before the second: slow camera, then timing |
| 4b | Twice | 1: 0.1 s too early |
| 7a | Twice | 14: 11 slow camera, 3 timing. 1 more afterwards |

So the Elbow and 7a are the hard ones. 7a felt tighter than its 0.60 s in the table above: letting go 0.1 s later on both webs missed.

**Changed after the first try in the game:** the finish ramp had a gap of about 1 m at K and ran into the side of the finish 1.4 m below its top, so the finish couldn't be reached on foot; now it can. The hops
were about 0.9 m, and he mostly dropped instead of jumping; now they're half a metre, each a little lower than the last. `tests/test_course.py` now also checks the way from K to the finish.

## What webs hold on to here

- **Webs attach** (seen in the game). The map builder's collision sits on the layer `GroundObject`, one of those the mod's rays look for (`RAY_LAYERS` in `game.c`). Every solid trunk, branch, rock and the
  ground takes a web, whatever its `surface`. Leaves and thin branches have no collision: webs, Link and the camera go through.
- **But the mod takes the whole map for a movable actor.** Seen: its log says "actor" for every web here. The reason, from the code: our collision hosts have `Kinematic` bodies, because `Static` ones [get no collision](custom-maps.md#collision-what-the-round-1-tests-showed-12-nov-2026)
  in a new scene. `mover_of` in `game.c` only counts bodies that can never move as fixed ground. So on **every** custom map (the dragging was seen, the rest is from the code):

  | | The game's own ground | Our maps |
  |---|---|---|
  | A web less than 5 m up, or flatter than about 20 degrees | Swings | **Drags Link along the ground towards it** |
  | A web on level ground | Not possible | Possible, and it drags him |
  | Letting go in front of a wall | Throws him over its edge | Doesn't |
  | The point he swings around | 2 m out from the wall, and moved towards his line of flight | Exactly where the web sticks |

  That's why all knots are at least 14 m above their platform and steeper than 25 degrees, and all but Rootgate's hang free of their tree. A swing here is therefore not exactly a swing in Hyrule.

  | Web, in the game | What happened |
  |---|---|
  | At the orange knots | A proper swing, about 20 m/s |
  | 3 m up a trunk, 8.6 m away | Pulled 1.2 m along the ground, then stopped |
  | 11 m up, 39 m away (about 16 degrees) | Dragged about 26 m along the ground, up to 21 m/s |
  | On level ground | It sticks and drags him about 3 m |

  **A fix would belong in the mod and isn't made:** `mover_of` could treat the map builder's hosts as fixed ground, by their actor name. This map's are `KaeGae_Forest_Mesh_00` to `_11`; a map made of boxes has
  `<name>_Host_00` and so on, so both count. About 5 to 10 lines and a test; where the name is stored needs checking first. The course still works then, by its test: 4b gets a little tighter.

## How it was sized

One web at the default settings, from the mod's own code: a web finds its hold up to 48 m away (up to 79 m from high up), he flies at 21 m/s at most, and 1.5 s pass between two webs. So:

- The knots of a chain are 30 m or more apart.
- One web carries him over about 1.9 times the distance to the knot, plus 10 m.
- He leaves a platform about 2 m above its height, so something to swing under has to be well above the platform before it.

`tests/test_course.py` flies each leg with `swing.c` against the map's collision triangles, for both sizes of Link, and tries every moment to let go. **It is a skilled pilot:** it steers with the stick while
it comes down. With the stick only pushed forward, most of the hard landings don't work. It uses a stand-in for the game's own walking and camera, so the times are a guide, not a promise.

The same test walks over the whole map in 0.4 m steps: from every place he can walk or drop to, the rim of the cliffs too, there is a way back to the arrival, and nowhere does he step off into nothing. It would miss
a crack narrower than its steps. The hops and the beam to F2 are measured on their own: rim to rim at most 0.6 m, never up, nothing in the way. That's a measurement; whether he makes them was only seen in the game.
An unseen fence stands on the rim. Someone who webs up and over it falls out of the world, and the game should put him back at the entrance, as on the island.

## Size

| | This map | Seen working before |
|---|---|---|
| Visible triangles | 194,322 in 24 models | 191,870 in 12 (S42, 60 FPS) |
| Most vertices in one model | 57,245 | 52,176; the limit is 65,535 |
| Collision hosts | 12, up to 6,059 triangles each | 16; one with 28,228 triangles (the island) |
| Own pictures | 72 | 21 (the island) |

The map is 218 x 214 m. Because of that the map builder warns that the models span over 128 m, so vertices far from the middle are rounded to 6 cm or more. Its effect on the look wasn't checked closely.

## Not checked

Adult Link in the game (the test outside it passes for both), the whole route in one run and walking off a ramp straight into the next leg, leaving with the web still attached, the camera right at the cliffs, webbing
over the rim, whether he can walk off when he lands the Elbow short (he once stood 4.5 m up on E's trunk or ramp), sound, enemies (there are none), Longshot, game 1.0.0 and a real Switch 2.
