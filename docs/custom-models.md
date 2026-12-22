# Custom models and collision for OoT Remake maps

Researched 21 December 2026, before the first game test.

> **Since then (game test of 21 December):** both work in the game. On the island map the models and textures are visible, Link stands
> on the mesh collision, walks up the ramp and is stopped by the arch's pillars. The tools are [`tools/phsh.py`](https://github.com/Kabosune/oot-remake-modding/blob/claude/project-thread-ylf9dj/tools/phsh.py) and
> [`tools/kaemesh.py`](https://github.com/Kabosune/oot-remake-modding/blob/claude/project-thread-ylf9dj/tools/kaemesh.py) on branch `claude/project-thread-ylf9dj`. The two-shape experiment
> below was not run; the island map took its place. Current state: [handoff](handoff/README.md).

Fully custom collision looks reachable. The collision format can now be read and written outside the game, and an existing tool already puts new geometry into the game’s models. No custom collision mesh has been tried in the game yet, so that is the next experiment.

## Confirmed

### Collision files (.bphsh)

- **The format is readable and writable.** Every 12th collision mesh in the 1.1.1 dump was read, 490 of 5,877. All 490 came back byte for byte when rebuilt.
- **Own triangles can become a collision file.** 123 game shapes were turned into plain triangles and rebuilt with a new search tree. All kept the same triangles and materials, and passed the rules the game’s own files follow. A 100 × 100 m hilly terrain with 20,000 triangles came to about 504 KB.
- **The files are self-contained.** The Havok type table is identical in all 490. Vertices sit on a grid of 1/512 m, about 2 mm. A mesh is cut into sections of at most 256 vertices, and one triangle can’t be longer than 128 m.
- **Size table entries are simple.** Each of the 490 needs its file size plus 368 or 384 bytes.
- **The public wiki layout is slightly off for this game.** It covers Havok 2023.2. Here the main fields sit 8 to 16 bytes earlier, and offsets count from the field that holds them.

### Something to carry the collision

- **Mesh collision works without the baked scene file.** 92 of the game’s `Obj_` objects put a mesh file on a Kinematic body, such as the rotating floor in the Shadow Temple. That is the same body type as the flag copies that already carry the box maps.
- **The switch is one entry.** The flag’s `ShapeParam` lists `Polytope` parts. A mesh object lists `PhshMesh` with a `PhshMeshPath` instead.
- **Baked collision has a public map too.** Another team moved a baked piece inside a `.bphsc` file and documented the layout. A Kokiri sign worked in game. A house facade fix had not been retested.

### Models

- **New geometry in the game’s models has been done.** Asset Swapper writes glTF, OBJ or FBX geometry into character models, including models bigger than the original. Its author reports in-game results. It keeps the game’s materials and doesn’t support rigid props yet.
- **I found no finished tool that makes new map pieces for emulators.** Longshot's nightlies since 20 December turn a glTF into a static prop with a fitted box collision ([PR 3819](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3819)). Whole maps and collision from a mod's own model are still open there ([3284](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3284), [3804](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3804)). KeroJester's Blender add-on builds maps from own models for Longshot and Hookshot ([comparison](blender-import.md#a-blender-map-editor-already-exists)). ocarina-forge's plan for own models is still open. None of these was tried here.
- **Textures should keep the original’s size and format.** Asset Swapper’s author saw the game stall on loading when a texture’s size or format changed. The Minecraft map’s blocks already use same-size textures.

## Guesses and risks

- **The game accepts a generated file.** Likely, because the files follow the same rules, but only a game test can show it.
- **The flag host accepts a mesh shape.** Likely, because other objects use the same body type. The flag itself has only been tried with boxes.
- **Seams may catch Link’s feet.** The game marks triangles that lie inside a smooth surface. The generator leaves those marks at zero, which the game also does for many triangles. Small bumps when running over seams are possible.
- **Large maps on a moving body may cost more.** Box maps ran fine this way with 9,397 boxes. Meshes should be lighter per triangle, but that is not measured.
- **Static map models are easier than characters.** They have one bone and no skin weights. The model writer still has to be built or adapted.
- **Enemies and companions still lack a navmesh.** Nothing here changes that.

## Next experiment: two shapes side by side

One test build answers the biggest open question. It uses the arena scene and two copies of the flag host, each marked with a stone block.

1. Host A points at an unchanged collision file from the game, such as the Deku Tree root.
2. Host B points at a generated file: a ramp leading onto a small hill.
3. Walk Link onto both.

| A solid | B solid | Meaning |
| --- | --- | --- |
| Yes | Yes | Custom collision works. Next is a matching model. |
| Yes | No | The host is fine and the generated file needs fixing. |
| No | No | The flag can’t carry a mesh. Try a host that already does, such as the Shadow Temple rotating floor. |
| No | Yes | Unexpected. Check that host A’s setup is right. |

If custom collision works, the model step is to put the same hill into a copy of the stone block’s `.bfres`, keeping its material and textures. After that, both can come from one `.glb` file.

The script is now `tools/phsh.py` (same code, linked above). It reads, checks, exports to OBJ, and builds from OBJ. The 490-file and 123-shape checks ran on its first version. The cleaned-up version was rechecked on the Deku Tree root and on 1 to 39, 161, 400 and 900 triangles.

## Sources

| Source | What it gives | Reuse |
| --- | --- | --- |
| [EPD Wiki: Bphsh](https://epd.zeldamods.org/wiki/Bphsh) | The collision mesh layout, for Havok 2023.2 | Reference |
| [PhiveConverter](https://github.com/nvnprogram/PhiveConverter) | OBJ to `.bphsh` and back for Splatoon 3, no emulator needed | No licence shown, so don’t copy its code |
| [FiveX](https://github.com/nvnprogram/FiveX) | The older version, which runs inside Splatoon 3 | GPL-2.0 |
| [ocarina-forge PR 43](https://github.com/glinesbdev/ocarina-forge/pull/43) | The baked collision layout for this game | Reference |
| [ocarina-forge issue 47](https://github.com/glinesbdev/ocarina-forge/issues/47) | An open plan for importing glTF models, still open on 21 December. Forge can make new maps from the game’s own pieces ([PR 99](https://github.com/glinesbdev/ocarina-forge/pull/99)) | Reference |
| [Asset Swapper](https://github.com/lucliner/oot-asset-swapper) | New geometry in this game’s character models ([limits](https://github.com/lucliner/oot-asset-swapper/blob/main/docs/asset-swap.md), [changelog](https://github.com/lucliner/oot-asset-swapper/blob/main/CHANGELOG.md)) | GPL-3.0, and this repo is MIT, so don’t copy its code in |
| [Switch-2-Toolbox](https://github.com/OctoSquiddy/Switch-2-Toolbox) | Opens and saves the same model version; importing through its window is untested | GPL-3.0 |

Game file facts come from KaboWabo’s own 1.1.1 dump, read only. The [GameBanana model swapping tutorial](https://gamebanana.com/tuts/20479) covers changing an existing model: export it as FBX from Switch Toolbox, edit it in Blender, replace the model in Toolbox, and run the [RESTBL Calculator](https://gamebanana.com/tools/24830) if the file grew. Not tried here.
