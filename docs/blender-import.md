# Bringing Blender maps into OoT Remake

Written 22 December 2026. **A plan, not a decision:** KaboWabo hasn’t chosen between this, trying the add-on below first, or leaving it.
The `oot_` names are proposals.

Export one `.glb` file from Blender and let the map builder turn it into a playable map. Most of the builder exists already, so the first piece to build is the `.glb` importer. The island’s models, which it was waiting for, showed up in the game on 21 December.

## How it would work

1. Model the map in Blender in metres. Child Link is about 1.2 m tall.
2. Give each surface a normal Blender material with a colour picture.
3. Add an empty named `oot_spawn` where Link arrives. Its green Y arrow points where he faces.
4. Export with File > Export > glTF 2.0 as `.glb`. Turn on **Apply Modifiers** and **Custom Properties**, which are both off by default.
5. Run one command. It checks the map, draws a preview and builds the mod folder.

Today the builder takes OBJ files instead. That works for shapes, but you have to write the list of materials and textures by hand.

## A Blender map editor already exists

KeroJester’s [OoT Remake Map Tools](https://github.com/KeroJester/HookshotMods/blob/main/blender/README.md) is an experimental Blender add-on for this game. It is well ahead of us on editing, and worth trying before you build a big map. We haven’t run it; this comparison comes from its guide, as saved on 4 December.

[ocarina-forge](https://github.com/glinesbdev/ocarina-forge) edits maps in Godot instead. Its column comes from its own docs as of 21 December; we haven’t run it either.

|  | KeroJester’s add-on | ocarina-forge | Our builder |
| --- | --- | --- | --- |
| Editing | Inside Blender, with a Play in Game button | Inside Godot | Export a file, then run a command |
| Import the game’s own maps | Yes | Yes. A new map is a copy of one, or a blank one filled with the game’s pieces | No |
| Collision from your own meshes | Yes | No, on its list of what comes next | Yes. Link stands on it in the game |
| Your own models visible in the game | Yes, by its guide | No, [planned](https://github.com/glinesbdev/ocarina-forge/issues/47) | Yes, seen on the island on 21 December |
| Metal, glow and cut-out materials | Yes | Not looked at | No |
| Doors and exits | None | Exits can be moved and pointed at another map | One way in, one way out |
| Runs on | Longshot or Hookshot, with a helper mod | Longshot | Plain game files, tested in Fritchii |
| Licence | [GPL-3.0](https://github.com/KeroJester/HookshotMods) | MIT | MIT |

**Recommendation:** keep our own route. It gives you doors and works without a loader. Use the add-on to learn from and to view the game’s maps. Its licence means we can’t copy its code into this MIT repo. Forge is MIT, so its code can be reused with its notice.

Neither our builder nor the add-on makes a navmesh, the walking map enemies need, from your own meshes. Our builder can make a flat one for box floors.

## Scene rules

Use `.glb`, because one file carries everything the map needs. I exported the same small scene from Blender 5.3.1 both ways. The OBJ lost the spawn point, the custom properties and the textures packed in the Blender file. It also gave an invisible wall the wood material.

**Scale and direction.** One Blender unit is one metre and one game metre. Blender’s +Y is ahead of Link, +X is to his right and +Z is up. The exporter converts this by itself.

| In Blender | In the game |
| --- | --- |
| Any mesh | Visible and solid |
| Mesh name ending in `-colonly` | Invisible wall or simpler collision |
| Mesh name ending in `-nocol` | Visible only, for leaves and far scenery |
| Material’s Base Color, Normal and Roughness | The three textures the game model uses |
| Material property `oot_surface` | What Link walks on: `grass`, `stone`, `wood`, `sand` and so on |
| Empty `oot_spawn` | Where Link arrives and which way he faces |
| Empty `oot_exit` | The way out |
| Empty with property `oot_actor` | A game object, such as a chest |

The importer can move and turn the whole map so that `oot_spawn` lands on the game’s fixed arrival point. No spawn data has to change. In a trial with the spawn moved and turned 90°, every vertex of the visible meshes landed where it should.

Blender’s procedural textures don’t export, so bake them to pictures first.

## Limits to design around

Start with a map under about 120 m across and 20,000 collision triangles.

| Limit | Value | Basis |
| --- | --- | --- |
| Vertices per material | 65,535 | Our model writer |
| Distance from the models’ middle | 64 m, where rounding reaches 1.6 cm. At 128 m it is 3.1 cm | Measured |
| Longest collision triangle | 128 m | Collision format |
| Collision size | 20,000 triangles make 0.5 MB; 200,000 make 6.9 MB | Measured outside the game |
| Stairs | 0.25 m steps work | Game test |
| Slopes | The island’s ramp, about 28°, can be walked up. The checker assumes 45° is walkable | Game test for the ramp; 45° not tested |
| Textures | Stored at 512 × 512 for colour and roughness, 768 × 768 for normals | Our texture writer |
| Faces | Visible from the front only | Our model writer |

How many custom triangles the game draws smoothly is unknown. The island ran at 53 to 60 FPS on the test PC while Link walked up the ramp. Nothing bigger has been tried.

## What our tools still lack

| Gap | What it needs |
| --- | --- |
| Reading `.glb` | A new importer. A throwaway version already passed the builder’s layout check |
| Blender’s material names | The builder refuses names like `Grass_Green` and `wood.001`, so the importer must rename them |
| Maps over about 128 m | Cut models into 64 m tiles. Snapping vertices to 1/64 m keeps the edges closed, checked by calculation |
| Exit anywhere | Move the exit door and its trigger area together. Today it is fixed 3 to 9 m behind Link. The trigger is the `Area` that an `AiGroups` entry ties to the exit. ocarina-forge reports that moving only the exit did nothing, and that moving both, with the exit’s anchors kept, worked in the game ([formats.md](https://github.com/glinesbdev/ocarina-forge/blob/main/docs/formats.md)). Not tried here |
| Chests and other objects | A list of objects to place. A copied chest has worked in the game; other kinds need testing one by one |
| Cut-out leaves, glow and water | Other game materials to copy from. Today everything uses the stone block’s |
| Walking enemies | A writer that builds a navmesh from a mesh. I found none published. [PhiveSharp](https://github.com/BladesawStudios/PhiveSharp) (AGPL-3.0) reads, edits and rewrites Tears of the Kingdom’s; not tried on this game’s |

## Build order

**First piece: the `.glb` importer.** It is a separate script, so it doesn’t touch the model and collision tools still being tested. It reads one `.glb` and writes the map file, models and pictures the builder already accepts. It covers meshes, materials, `-colonly`, `-nocol` and `oot_spawn`. Unsupported things get a plain message naming the Blender object.

It is done when a starter `.blend` with a floor, ramp, invisible wall and moved spawn builds with no hand edits, and Link can walk it in the game.

1. Done: the island’s models are visible in the game (21 December).
2. Build the importer and the starter `.blend`.
3. Add the movable exit and chests.
4. Add 64 m tiles for bigger maps.
5. Add cut-out and glowing materials.
6. Add a small Blender panel with Check and Build buttons.

## Notes for whoever writes the importer

The trial scripts are in [blender-trial/](blender-trial/README.md). The trial passed `kaemap.py check` only, never `build` or the game.
It converted base colour pictures and a roughness number, not normal maps or roughness pictures. `-nocol` was never tried, and
nothing reads the exit and chest empties yet.

- Mirrored objects (negative scale) need their triangle winding flipped.
- glTF’s v runs down and `kaemesh.read_obj` flips v, so write `1 - v` to the OBJ.
- `read_obj` gives a mesh with no material the previous object’s material. That is how the invisible wall became wood.
- Material names must fit 16 letters or digits. Stripping other characters can make two names equal, which the trial doesn’t handle.
- The trial ignores parented objects; the real importer must apply parent transforms.

## Sources

- [Map builder guide](https://github.com/Kabosune/oot-remake-modding/blob/claude/project-thread-ylf9dj/docs/map-builder.md) and [custom map research](custom-maps.md)
- [Custom models and collision](custom-models.md)
- [OoT Remake Map Tools guide](https://github.com/KeroJester/HookshotMods/blob/main/blender/README.md) and [release 0.17.2](https://github.com/KeroJester/HookshotMods/releases/tag/blender-tools-v0.17.2). It was still the newest release of the tools on 21 December
- [ocarina-forge](https://github.com/glinesbdev/ocarina-forge): its [format notes](https://github.com/glinesbdev/ocarina-forge/blob/main/docs/formats.md), [Godot guide](https://github.com/glinesbdev/ocarina-forge/blob/main/docs/godot-project.md) and [roadmap](https://github.com/glinesbdev/ocarina-forge/blob/main/ROADMAP.md)
- [OOT Remake Importer](https://github.com/Tzeentchnet/OOTR_Blender/releases/tag/v0.6.1), another add-on that brings the game’s models and levels into Blender
- Blender 5.3.1, run for the export trials. No game was run for this plan
