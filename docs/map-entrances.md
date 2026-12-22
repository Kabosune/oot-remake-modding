# Giving a custom map its own entrance, minimap and name

Researched 22 December 2026. **Nothing here has been tried in the game.**

A custom map can very likely have its own entrance, no wrong minimap and its own area name using data files alone. Only a minimap picture of its own may need a KaeGae Core C mod.

Nothing here has been tried in the game yet. Findings come from the 1.1.1 game files and the main program, read without changing them. “Confirmed” means it is there in the files or code, or was seen in an earlier game test. “Guess” means it follows from that but needs a test.

## First test

Change one setting in the arena and enter it through the Deku Tree door as before. In the arena’s `GameBancParam`, point `DungeonParam` at `DreamWorld` instead of `InsideTheDekuTree`.

- **Pass:** the arena loads, the Deku Tree minimap is gone, and the way out still works.
- **Also write down:** whether the minimap frame disappears, stays empty, or keeps the Kokiri Forest picture, and what the pause map shows.
- **If it fails to load:** remove the `DungeonParam` line instead. 30 of the game’s 80 scenes have none.

This goes first because it is one line, uses a route that already works, and fixes a known flaw in the map builder.

## Own entrance

There are two ways to free the Deku Tree door: borrow a spare door in the Lost Woods, or place a new one. Borrowing is the safer first step.

### Confirmed

- A door can point to a brand-new scene. The Deku Tree door already does this for the arena.
- The child Lost Woods has 9 unnamed “wrong way” doors that all lead back to Kokiri Forest. Losing one costs the player almost nothing.
- The game has 168 doors, and 151 of them share one logic file, `Common_FieldDungeonEntranceSet_bad1`. A new door does not need new logic.
- `OptimizeChangeBancUnits`, the list of neighbouring scenes, does not need the new scene. The arena works without being on Kokiri’s list.

A full door is made of these parts:

| Part | What it does |
| --- | --- |
| `FieldAndDungeonEntranceEventRequestActor` | The door: names the next scene, the start position and the leave and arrive events |
| `Area` | The box Link walks into. The Deku Tree’s is about 5.6 × 7.7 × 4.4 |
| `DestinationAnchor` named `FieldDungeonEntranceGo` | Where Link walks to as the screen fades |
| `DestinationAnchor` named `HorsePos` | A spot in front of the door |
| An `AiGroups` entry | Ties the box and the door to the shared logic |
| `FarDeleteGroups` and `SimultaneousGroups` entries | List the box and the door together |
| A start position in the scene on the other side | Where Link appears. It goes in the scene and in both `StartPos` tables (`Banc` and `AoC1`) |

### Guesses

- Repointing a Lost Woods door should work like the Deku Tree door. Its leave and arrive events are Lost Woods versions, so they should be swapped for the ones the Deku Tree door uses.
- A new door should work if every part is copied with new, unique hashes. No earlier test has added one.
- A stone arch made from the map builder’s blocks could mark a new door. A clear spot in Kokiri Forest still has to be picked in the game.
- Adult Link would need the same edit in the adult scenes, which were not checked.

## Minimap

The arena shows the Deku Tree minimap because its settings still name the Deku Tree as its dungeon.

### Confirmed

- The code takes the map name from the file named in `DungeonParam` (`main` offset `0x58e460`). If that is missing or marked as field data, it uses the scene’s own name.
- `DreamWorld` is marked as field data. More than 20 boss rematch stages use it.
- The map name is checked against a fixed list of 30. For a name that isn’t on it, the minimap setup stops without choosing a picture (`0xb25da0`).
- Dungeon rooms have an `IsInvisibleMiniMap` flag in `MapParam`. The game turns it on for one room each in Dodongo’s Cavern, the Shadow Temple and the Spirit Temple.

### Guesses

- Pointing `DungeonParam` at `DreamWorld` should remove the Deku Tree minimap. What stays on screen is unknown, because the code only shows that no new picture is chosen.
- If an empty frame or an old picture stays, two things are worth trying: the logic step `OneShotSetDisplayMiniMap`, or a room entry with `IsInvisibleMiniMap` on.
- `DungeonParam` also feeds rooms, keys and dungeon items, so keys and the pause menu may behave differently. A map with locked doors needs its own check.
- A picture of its own can’t be added under a new name, because the list is fixed in the program. The options are replacing the picture of a listed name, which also changes it in the original place, or a Core C hook at `0x58d700`, `0xd5c0` or `0xb2fce0`.

## Area name

The game does show an area name, and it comes from an object placed in the scene, so a custom map can have one.

### Confirmed

- A large `LocationArea` object in the scene triggers the name when Link enters it. It holds a location name such as `KokiriForest`.
- That name has a row in the `Location` table, which has 36 rows, and a text entry in `LocationMsg/Location.msbt` for each of the 16 language files.
- The scene’s `BaseLocation` setting and its entry in the `LocationArea` table also carry the name.
- The map builder keeps the Deku Tree’s `BaseLocation` and table entry but leaves out the `LocationArea` object.

### Guesses

- A new name should need a new `Location` row, a new text entry per language, a `LocationArea` object, and matching `BaseLocation` and table entries.
- The game tracks whether each location has been visited (`IsVisitLocation`). A new name may need its own saved flag, and this is the most likely thing to fail.
- If a new name fails, reusing an existing location still shows that location’s name. Changing its text would also change it in the original place.

## Recommended order

Test one change per build, so that a failure points at one cause.

1. **Minimap:** change `DungeonParam` as described under First test.
2. **Borrowed door:** restore the Deku Tree door and point one Lost Woods “wrong way” door at the arena. Check that the Deku Tree opens normally again. The arena’s way out can keep leading to Kokiri Forest, where that Lost Woods door led anyway.
3. **New door:** place a full door in Kokiri Forest with its own return position. If it works, add an entrance setting to the map builder so each map file names its own door.
4. **Area name:** add the new location name, with an existing name as the fallback.
5. **Own minimap picture:** leave this for last. It is the only step likely to need C.

## Details for building it

Offsets are file offsets in the decompressed `main`. Coordinates are x, y, z. Field and enum values stored as numbers are murmur3
hashes (32-bit, seed 0) of the name, for example `Kinematic` = 4269567940. A change to a table under `Banc/BancBasedResource`
usually needs the same change in `AoC1/Banc/BancBasedResource`.

### Doors
- Fields on the door actor (`Dynamic`): `FirstEventName` (e.g. `Dm_SY_BancChangeGo`), `NextBancParamNameChild`, `NextBancParamNameAdult`, `NextStartPosName`, `NextEventName` (e.g. `Dm_SY_BancChangeArrive`). Optional: `InitEventName`, `InitEventFlag`, `AddEvent*`, `IsNoDisplayMapIcon`, `IsChangableAirPos`.
- The door actor sits about 12 m above the ground. Its `Hash` equals `Phive.Placement.ID`. It also has `SRTHash` and 2 `Links` of type `Reference` (Name/Gyaml), one to each DestinationAnchor.
- Deku Tree door's trigger `Area`: scale 5.62 x 7.74 x 4.4 at 97.9, 114.6, -28.8.
- `AiGroups` entry: unique `Hash`; `Logic` = `Logic/Module/Common_FieldDungeonEntranceSet/Common_FieldDungeonEntranceSet_bad1.logic.module.ain`; `References` Path `Area_6674` -> Area hash, `FieldAndDungeonEntranceEventRequestActor_57cf` -> door hash. All 3,803 AiGroup hashes in the game are unique.
- Kokiri Forest (child) doors: `FrontDekuTree` 92.4, 127.6, -27.5; `KokiriForest_FrontOfLostWood` -30.8, 132.7, -62.2; `LostWoodBridge_FrontOfHyruleField` -127.9, 126.9, -38.4.
- Kokiri Forest start positions: `FrontDekuTree` 90.0, 115.5, -27.9; `KokiriForest_FrontOfLostWood` -32.3, 121.1, -65.8; `WarpFromDekuTree` 72.2, 113.9, -25.5; the unnamed one at Link's bed -46.1, 118.5, 15.4.
- Lost Woods (child) wrong-way doors: (0,112,-9.5) (24,112,9.5) (14.5,112,-24) (47.9,112,-14.5) (57.5,112,-48.1) (57.5,112,-72) (47.9,112,-81.5) (14.5,112,-72) (24,112,-62.5). They use `Dm_SY_BancChangeGo_LostWood` and `Dm_SY_BancChangeArrive_Kokiri`.
- `Dm_SY_BancChangeGo.bfevfl` is a file. The per-door variants (`..._LostWood` and so on) have no file of that name. Guess: they are entry points inside shared scripts.
- Optional map icon: `MapIconEntranceAnchor` (`IconType`, `IconRotate`, `IsVisible`, `Location`) and `EntranceAnchor` in `MapParam`.

### Minimap code
- 0x58e460 dungeon name from DungeonParam (field +0xc8, "is set" flag +0x3c1). 0x58aac0 fallback to the scene's own name.
- 0x58d700 gets the name, with special cases for Hyrule Field and Graveyard. 0xd5c0 turns it into a number; 0x1e means not found. 0x586d00 = is it a dungeon.
- 0xb25da0 minimap setup, called from 0xb25c80; returns at once on 0x1e. 0xb2a5f0 -> 0xb2fce0 builds the texture path.
- Dungeon textures: `UI/CustomTex/Map/Dungeon/<Name>_<Floor>_Main.bntx` (also _State, _Alpha, _Back, _Grad, _All; `MQ_` prefix in Master Quest). Field: `UI/CustomTex/Map/Field/[Mini_]<Name>_<Child|Adult>_00.bntx`.
- `IsHideAllMapIcon` is in GameBancParam (+0x35b). MapParam is parsed at 0x111b9d0.
- Earlier test S8 removed DungeonParam but stalled because entrance actors were missing, so it says nothing about the minimap.

### Area name
- The `LocationArea` actor holds `Dynamic: {Location: <name>}`, a big `Scale` and optionally a `Presence` flag. Its AI, `LocationArea.root.ainb`, calls `OneShotRequestOpenLocationUI` (code at 0x9b41f0).
- `Location` row id = `Work/Location/<Name>.game__location__Location.gyml`, sorted by `__RowId`. `DisplayType` hashes: 121762225 = Dungeon, 427232017 = LargeZone, unset = Zone.
- Text: `Mals/<lang>.Product.110.sarc.zs` -> `LocationMsg/Location.msbt`, label = location name. `tools/msbtmod.py` can't add a label yet, but [how to is known](assets-audio-text-ui.md#text).

### Not checked
Adult doors, a clear spot for a new door in Kokiri, and whether `DestinationAnchor` or `StartPos` actors need extra data.
