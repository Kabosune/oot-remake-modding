# Textures, materials, shaders, lighting and effects

How the remake stores what things look like, what you can change today, and with which tools. Researched on 22 December 2026 for game
version 1.1.1. No game test was run for this page.

Each finding has a label:

- **Checked**: we read it in the game's files or ran a script on them. It doesn't mean it was seen in the game, unless it says so.
- **Claimed**: the linked author says so. We didn't try it.
- **Guess**: our own reading, not confirmed.

Where a number is out of 6,271 or 1,488 textures, it comes from a random sample of the 20,667 files in `Tex/`.

Already covered elsewhere, so only linked here: [romfs and compression](romfs.md), [lights at run time](lights.md),
[weather, time and wind](world.md), [the stone block's textures and model](custom-maps.md#looks-minecraft-block-textures-started-17-nov-2026),
[own models](custom-models.md).

## In short

| I want to | Can it be done today? | Start at |
|---|---|---|
| Recolour or repaint a texture | Yes, many released mods do it | [Recolour a texture](#recolour-a-texture) |
| Use higher-resolution textures | On Longshot, by its docs. As game files: risky | [Texture packs](#texture-packs) |
| Change a material's colour or glow | Yes | [Change a material](#change-a-material) |
| Recolour an effect (Navi, a sword glow) | Yes | [Recolour an effect](#recolour-an-effect) |
| Change fog, bloom, exposure or ambient light | Yes, with this repo's tools | [Change an area's look](#change-an-areas-look) |
| Write a new shader for the game itself | No tool found | [Shaders](#shaders) |
| Make a new particle effect as a game file | No tool found | [Effects](#effects) |

## Where everything is

File counts are from our list of the 1.1.1 romfs (**checked**). "Dictionary" is the zstd dictionary, see [romfs.md](romfs.md#compression).

| What | Path | Files | Dictionary |
|---|---|---:|---|
| Textures of models, terrain and effects | `Tex/<name>.bntx.zs` | 20,667 | none |
| Menu and map pictures | `UI/CustomTex`, `UI/Tex`, `UI/Layout2Archive` | 991 `.bntx` | none |
| Table of texture names that share a file | `System/Gfx/UnifyTex.Product.100.byml.zs` | 1 | `zs` |
| Materials | inside each `Model/<project>.<model>.bfres.zs` | | `zs` |
| Names behind the hashes in materials | `Shader/ExternalBinaryString.bfres.zs` | 1 | `zs` |
| Compiled shaders | `Shader/{Model,Foliage,TerrainGround,SceneMaterial}.Product.110.product.Nin_Ounce_NVN2.bfsha.zs` | 4 | `zs` |
| Shaders for the menus | `Layout2Shader/MergeShader.Product.100.Nin_Ounce_NVN2.bfsha.zs` | 1 | `zs` |
| Effects | `Effect/<owner>.Nin_Ounce_NVN2.vsetb.byml.zs` | 1,432 | `zs` |
| List of the effect files | `Effect/EffectFileInfo.Product.110.Nin_Ounce_NVN2.byml.zs` | 1 | `zs` |
| What triggers effects | `ELink2/elink2.Product.110.belnk.zs` | 1 | `zs` |
| The look of each area | `Pack/EnvPalette.pack.zs` | 274 inside | `pack` |
| Which look an area uses | `WorldMgr/WorldParam/*.bgyml` | 52 | plain |
| Sky, bloom, depth of field, colour correction, lens flare, shadows | `agl/*` | 89 | plain |
| Sets that tie those together | `gsys/EnvSetParam/*` and others in `gsys` | 37 | nearly all plain |
| Global graphics settings (resolution, water, wetness, occlusion) | `System/GameGraphics/*` in `Pack/Bootup.Nin_Ounce_NVN2.pack.zs` | 8 | `pack` |
| Fog in part of an area | `System/GameGraphics/VolumeFogAreaParam/*` | 188 | plain |
| Baked light | `Bake/Light`, `Bake/Probe`, `Bake/Scene`, and `Tex/RBake_*` | 11,951 + 1,430 | `zs`, `bkprb` |

## Textures

### The file

- **BNTX, one texture per file under `Tex/`** (checked: all 6,271 sampled). The platform tag is `Ounc`, and the
  name inside is always the file's name. The format codes match the Switch 1's.
- **The byte order inside a tile differs from the Switch 1.** A Switch 1 tool gives blocky noise. [`tools/bntx.py`](../tools/bntx.py) has
  the right order. KeroJester ran into the same thing and found the same order from Hookshot's renderer
  ([notes, section 18](https://github.com/KeroJester/HookshotMods/blob/main/RESEARCH_NOTES.md), claimed).
- **Not TXTG.** Tears of the Kingdom keeps textures as `.txtg` in `TexToGo`. Here the romfs has no `.txtg` file, though the text `.txtg` is still in
  `main` (checked). TotK texture tools need support for this game.
- **Formats** (checked, 6,271 textures): BC4 in 2,028, ASTC 5x5 in 1,456, ASTC 8x5 in 539, 8x6 in 493 and 6x6 in 367, BC5 in 262, BC7 in 246, BC1 in 197, BC6H (HDR) in 157,
  ASTC 8x8 in 157 and 12x12 in 121. BC3 and the other ASTC sizes are rare. 46 textures use format `0x15` and 23 use `0x0A`, which we didn't identify. Plain RGBA8 and RG8 are claimed by
  [zootr-nx](https://github.com/TurtIeSocks/zootr-nx) and [nx2kit](https://github.com/Santitub/nx2kit), but the sample had none.
- **Sizes** (checked): the longest side is most often 512, 768 or 1024. 29 of the 6,271 are 4096 wide or high, and the largest is 7756. Many sizes aren't powers of two.
- **Arrays:** 391 of the 6,271 hold several layers (checked). `Tex/MaterialAlb.bntx.zs` has 90 layers of 1365 x 1365 (checked). They're the terrain's colours, one per ground material
  (claimed by nx2kit). Cube maps and 3D textures also exist (claimed by Longshot and BfresStudio).
- **Mip levels:** nearly every texture has them. Baked light (`un3`, `uf3`, `t0`) and textures ending in `_Vpp` and `_Vsp` have one level (checked).

**The texture's header moves with the length of the name.** It is at `0x208` in only 34% of files, and mostly at `0x200`, `0x210` or `0x218` in the rest (checked). `tools/bntx.py`
expects `0x208`, so it stops with "not a one-texture .bntx with BRTI at 0x208" on two files out of three. The safe way is to follow the pointers: the u64 at `0x28` leads to a list,
whose first entry is the header. That worked on all 1,488 textures we tried.

### What the name tells you

The last part of the name says what the texture is for. Counts are from our file list (checked). The meanings are from
[BfresStudio's list](https://github.com/BladesawStudios/BfresStudio/blob/main/docs/reference/suffix.md) unless marked.

| Ending | Files | Meaning |
|---|---:|---|
| `_Alb` | 4,683 | Colour |
| `_Nrm` | 4,992 | Normal map |
| `_Rgh` | 3,890 | Roughness |
| `_AO` | 1,187 | Ambient occlusion |
| `_Mtl` | 948 | Metalness |
| `_RAH` | 753 | Roughness in red, occlusion in green |
| `_RMH` | 135 | Roughness in red, metalness in green |
| `_Emc`, `_Emm` | 310, 141 | Glow colour, glow mask |
| `_Thc` | 283 | Thickness, for light through skin ([KeroJester](https://github.com/KeroJester/HookshotMods/blob/main/RESEARCH_NOTES.md)) |
| `_Gn0`, `_Gn2`, `_Gn3` | 22, 45, 96 | Depends on the material: `_Gn0` is the hair's highlight gradient (zootr-nx), `_Gn2` a second normal map on young Link (KeroJester) |
| `_Fi`, `_Fc`, `_Fia`, `_Fca` | 419, 26, 85, 77 | Used by effects. Guess: intensity or colour, with or without alpha. Their usual formats fit that: BC4, BC1, BC5, BC7 |

The format usually follows from the ending (checked in the sample): `_Nrm` is ASTC 5x5 in 95% of files, `_Rgh` BC4 in 96%, `_Mtl` BC4 in 98% and `_AO` BC4 in 81%. `_Alb` varies: ASTC 8x5, 8x6,
6x6 or 8x8, BC1 or BC7, always sRGB. So look at the file you replace instead of assuming a format.

How the name starts matters too: `CmnTex_` (2,700 files) means shared by many models, and `RBake_` (1,430) is baked light.

**Shared textures are the usual trap.** The cloth of Link's cap and sleeves is also Mido's, and the adult hair highlight is every character's. Dark Link and young Link use the adult hair colour
too (claimed, [zootr-nx's file list](https://github.com/TurtIeSocks/zootr-nx/blob/main/crates/zootr/src/colors/files.rs)). To change one character only,
copy the texture under a new name of the same length and point that model at the copy. Our Minecraft blocks did exactly that and worked in the game
([how](custom-maps.md#looks-minecraft-block-textures-started-17-nov-2026)).

A model can also name a texture that has no file of its own: `UnifyTex` points that name at another file. The table is a plain BYML list of
"name = file to use" (checked). For example, `Armor_Adult_Gauntlet_Gold_Jewelry_Emc` leads to `Obj_TBox_A_03_Jewelry_Emc`, so repainting that chest texture should also change the
gauntlets. Search the table for your texture's name on the right-hand side before you change it. `byml.py` writes the table back to the same bytes. That the game follows an
edited table is not tested.

### Size and format rules

- **Same size, same format, same mip levels: safe.** Every byte count stays the same, so the resource size table needs no change. Our own renamed copies
  loaded in the game this way.
- **Another format with the same byte count works, by two authors.** KeroJester replaced ASTC 12x12 with a BC1 texture and saw it in the game. zootr-nx turns BC7 into ASTC 4x4,
  since both use 16 bytes for 4x4 pixels.
- **Another size is where reports differ.** [Asset Swapper](https://github.com/lucliner/oot-asset-swapper/blob/main/docs/asset-swap.md) saw the game stall on the loading screen
  after changing a texture's size. Longshot's docs blame files that outgrow the size table. The
  [texture tutorial](https://gamebanana.com/tuts/20573) has you make a new table. **Guess:** the stall was a missing table entry, not a ban on larger textures:
  the game's own go up to 7756 pixels (checked).
- **Rewrite every mip level**, not only the first, or the old texture shows at a distance.

## Materials

Materials sit in the `.bfres` model file (`FRES` version 10.4, checked). A material holds:

- its name, usually `Mt_...`,
- the names of its textures, in order,
- the shader archive and the shading model inside it,
- render settings, such as `opaque`, `mask`, `custom` or `translucent`,
- shader options, which are switches that pick a shader variant,
- parameters, which are numbers and colours the shader reads. They're stored by the hash of their name.

We read two rock and wood models (checked). Both use archive `Model`, shading model `model` and the render setting `field_ground`. They have 129 parameters each, 21 of them
colours or other groups of four numbers. Their textures are `_Alb`, `_Nrm`, `_Rgh` and two shared stand-ins for baked light.

Where the fields are, from the start of a material (`FMAT`). The offsets are from zootr-nx's
[`material.rs`](https://github.com/TurtIeSocks/zootr-nx/blob/main/crates/ounce-formats/src/material.rs), and they read correctly on both of our files (checked):

| Offset | What |
|---|---|
| `0x08` | Pointer to the name (u16 length, then text) |
| `0x10` | Pointer to the shader info, whose first entry points to the shader names and, at its `0x20`, the parameter table |
| `0x20` | Pointer to the texture names, with their count as a byte at `0xA2` |
| `0x40` | Pointer to the render settings |
| `0x58` | Pointer to the parameter values |

A parameter table entry is `0x18` bytes: name hash at `0x08`, place of the value at `0x10` (u16), type at `0x12`. Type `0x0F` is four floats.
The hash `68e131e72bcd91ad` is `ns_param_color0`, the first colour parameter (checked in `Shader/ExternalBinaryString`, which gives the names of 454 hashes). Most shaders use it as the
material's own colour (claimed by zootr-nx). The other general ones are `ns_param_color1` to `5`, `ns_param_scalar0` to `7` and `ns_param_vector0` and `1`.

What a few options mean (claimed by [BfresStudio](https://github.com/BladesawStudios/BfresStudio/blob/main/docs/reference/shader-options.md)):
`o_special_material_behave` is 4 for skin, 5 for hair, 6 for frozen and 8 for eyes. The `ns_..._select` options say where a value comes from: 0 to 7 a texture slot,
100 to 109 a number parameter, 110 to 119 a colour parameter, 200 and up worked out by the shader.

## Shaders

- **The game ships compiled shaders only**, in BFSHA files. The large one, `Model`, is 43 MB compressed (checked).
- **Every combination of options is a separate program.** A material can only use a combination the game already has. BfresStudio greys out the others.
- **They can be read.** nx2kit says which program draws a material, and can take it apart if NVIDIA's `nvdisasm` is installed (claimed). It also documents
  [the file layout](https://github.com/Santitub/nx2kit/blob/main/crates/nx2-formats/src/shader_archive.rs) (GPL-3.0: read it, don't copy it into this repo).
- **We found no public tool that compiles a new shader for the game.** What people do instead:
  - pick another material or option the game already has,
  - overwrite single numbers in compiled code. [Dark Link & Demise Glow](https://github.com/DenizenofWhite/DarkLink-DemiseGlow) does this for a sword effect and checks each old value first,
  - on Longshot, hook the renderer from a mod or add ReShade presets ([gfx](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding/gfx.md),
    [reshade](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding/reshade.md)). These don't carry over to emulators or a console.

## Lighting, fog, sky and post-processing

An area's look is made of several layers. Placed and moving lights are in [lights.md](lights.md).

### Env palettes: the most useful file

`Pack/EnvPalette.pack.zs` holds 274 small files (checked):

| Folder in `WorldMgr/` | Files | What |
|---|---:|---|
| `ResEnvPalette` | 191 | One look: light, fog, sky, bloom, exposure |
| `ResEnvPaletteTimeTable` | 32 | Which look at which time, and how long the blend takes |
| `ResFixedEnvPalette` | 26 | Going by the name, fixed looks for indoor areas |
| `ResEnvPaletteAreaUnique` | 13 | Going by the name, special cases per area |
| `ResWeatherInfluenceParam` | 12 | The [12 weathers](world.md#weather) |

A palette lists only what differs from its `$parent`. Across all 191 there are 87 keys (checked). What each does is read from its name, except where a test is noted:

| Group | Keys |
|---|---|
| Ambient light | `AmbientIntensity`, `HemiLightIntensity`, `HemiLightColorTop`, `HemiLightColorBottom`, `CubeMapAmbientColor` |
| Characters | `CharaLightIntensity`, `SubCharaLightIntensity`, `FieldObjCharaLightIntensity` |
| Sun and sky | `SkySunColor`, `SkySunColorIntensity`, `SkyRParam_*`, `SkyArbitraryColor*`, `EffectCloudColor0` to `3`, `CloudShadowRate` |
| Fog | `FogColor`, `FogStart`, `FogEnd`, `SfParam_*`, `VolumeFogIsEnabled`, `VolumeFogEnableFog1` / `2`, `VolumeFogParams1` / `2` |
| Camera look | `ExposureValue`, `ExposureShadowCorrect`, `BloomIntensity`, `BloomThreshold`, `WhiteBalanceTemperature`, `WhiteBalanceTint` |
| Shine and water | `SpecularIntensity`, `SSRIntensityScale`, `CausticsIntensity`, `HumidityWetRatio` |

**Seen in the game** ([test log](../mods/custom-map-tests/README.md)): raising `AmbientIntensity` and `HemiLightIntensity` brightens the Deku Tree, and lowering them darkens it.
Switching the three `VolumeFog` settings off removes its mist. [Dark Deku Tree](../mods/dark-deku-tree/README.md) is built on that. One build that
also changed `AddSpecLightIntensity`, `SubCharaLightIntensity`, `VolumeFogProbeBakeLightScale` and `CubeMapAmbientColor` crashed at startup. Some of those keys had to be added, and
which change caused it isn't known. So change values that are already there.

**How exposure works** (read in the 1.1.1 `main`, file offsets): the light is multiplied by 2^-exposure (`0x3ae6d8`, `0x3af608`), so a lower `ExposureValue` is brighter. The exposure is
`ExposureValue` + shadow in view x `ExposureShadowCorrect` + darkness of the baked light x `ExposureBakeLightCorrect` (`0x3b957c` to `0x3b9598`). With `HemiLightIsEnableExposureLink` on,
`HemiLightIntensity` goes through it too (`0x3babc0` to `0x3bac74`). The code calls `SkyLightAdhocScale`, `SkyLightBounceScale` and `DirectionalLightBounceScale` "BakeLight" values.

**Adding palettes:** the game finds them by name in `EnvPalette.pack` only and counts them itself, with room for 1,664 of each kind (`0xfb4670`). The map builder's
[`[night_light]`](map-builder.md#dark-nights) adds its own that way (S58 loads, and its night is lighter in the shade).
A longer copy of a `WorldParam` needs a larger size table entry: [what happened without one](map-builder.md#dark-nights).

### The other layers

- **`WorldMgr/WorldParam/<area>`** picks the time tables, sunrise, weather and wind. Pointing the Deku Tree at Hyrule Field's file gave it Hyrule Field's sky and daylight (seen in the game, test B52).
- **Baked light** ignores the palettes. `IsEnableBakeLight` in the scene's `GameBancParam` switches it off (seen in the game). We know of no tool that bakes new light.
- **`agl/`** has bloom, depth of field, colour correction, sky, star, lens flare and shadow settings, as loose files. **`gsys/EnvSetParam`** has 18 sets, such as
  `MainField`, `Dungeon` and `Title`. Changing the scene's `EnvSetName` alone did nothing visible in test B49. We found nobody who has changed the `agl` files.
- **`ModelSceneEnvParam`** in Bootup has about 50 global settings: occlusion on skin, hair and leaves, shadow offsets, caustics, wetness and water fog. **`ModelSceneExtensionParam`**
  has the resolution and dynamic resolution settings (names checked, effects not tried).

## Effects

- **Each owner has a bundle:** `Effect/<owner>...vsetb.byml.zs`. `static` holds the ones loaded at startup (claimed by zootr-nx). `EffectFileInfo` lists it, alone, as
  `StaticEsetb` (checked).
- **The bundle is a BYML** with `Esets` (the effect names), `Textures`, `PtclBin`, `guid` and `name` (checked on `Dm_Npc_Navi`). Its textures are ordinary `Tex/` files,
  so repainting those is the easy way in.
- **`PtclBin` is the effect data**, with the magic `BFFH`. `main` contains source paths of `vfx3`, Nintendo's effect library (checked). nx2kit describes the
  [outer container](https://github.com/Santitub/nx2kit/blob/main/crates/nx2-formats/src/bffh.rs) that `BFFH` files share. We found no public description of the effect data inside it. The older `PTCL` tools in Switch Toolbox are for other versions.
- **Colours can be found and changed in place.** zootr-nx worked out the pattern
  ([`vfx.rs`](https://github.com/TurtIeSocks/zootr-nx/blob/main/crates/ounce-formats/src/vfx.rs)): a 16-byte header, which is a name hash (u64), a kind (u32, low byte `0x09`) and the type
  `0x0C0D` (u32), then four floats: red, green, blue, 0. Values can go above 1. On `Dm_Npc_Navi` this finds exactly three colours (checked).
- **Colours that change over time** use another type, `0xA851`, with a list of keys. Some colours are inside the effect's compiled shader instead (claimed, from
  [Demise Glow's patcher](https://github.com/DenizenofWhite/DarkLink-DemiseGlow/blob/main/patcher/make_glow.py), MIT).
- **ELink2** decides which effect plays when. We found no editor shown to work with this game's version.
- **Limits:** the game plays at most 512 effects at once and silently drops the rest (claimed,
  [Longshot PR 4471](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/4471)). `ParticleConfigParam` in Bootup has `MaxEmitterSet`, `MaxEmitter` and heap sizes (checked). The PR says
  the 512 is held in three places, so that file alone isn't enough.
- **Effect files differ between 1.0.0 and 1.1.1** (claimed, [patch notes](https://github.com/tustin2121/OoT26-docs/blob/master/docs/info/mirrors/patchnotes-111.mdx)). Build an effect mod per version.

## Tools

Seen on 22 December 2026. We ran only this repo's tools. The rest is from each project's own page or source.

| Tool | Version | Licence | Good for | Shown working on this game? |
|---|---|---|---|---|
| [TKVSC](https://gamebanana.com/tools/24818) with its Ocarina add-on (Mindstormman, Bladesaw Studios) | add-on 1.0.0 | GPL-3.0 on its page | Finding a model's textures, export and import as DDS | Yes: [tutorial by Aster](https://gamebanana.com/tuts/20573) |
| [Switch Toolbox](https://github.com/KillzXGaming/Switch-Toolbox) (KillzXGaming) | latest build | GPL-3.0 | Models and textures. Its release notes list Switch 2 textures and the `Tex` folder | Yes, for models: [tutorial by Lord Bubbles](https://gamebanana.com/tuts/20479) |
| [BfresStudio](https://github.com/BladesawStudios/BfresStudio) (Bladesaw Studios) | 0.0.5-alpha | AGPL-3.0 | Materials, shader options, texture arrays, preview with the game's shaders | Lists the game as supported. Early alpha |
| [nx2kit](https://github.com/Santitub/nx2kit) (Santitub) | commit `e4ee76e` | GPL-3.0 | Command line: textures to PNG and back, material parameters, reading shaders | Author's claim |
| [zootr-nx](https://github.com/TurtIeSocks/zootr-nx) (TurtIeSocks) | 0.38.0 | GPL-3.0 | A randomizer with a Colors page: tunics, gear, Navi, HUD | Author's claim, with notes marked "seen live" |
| [RESTBL Calculator](https://gamebanana.com/tools/24830) (Mindstormman) | see page | AGPL-3.0 | The resource size table | Yes: the usual tool for released mods |
| [NoSkill's OoT Mod Studio](https://github.com/NoSkillTimbs/Oot-mod-studio) | beta, 8 December | AGPL-3.0 | Model swaps with their textures, clash checks | Author's claim |
| [Asset Swapper](https://github.com/lucliner/oot-asset-swapper) (lucliner) | 1.3.0 | GPL-3.0 | Character swaps, writes textures in place | Author's claim |
| [Dark Link & Demise Glow](https://github.com/DenizenofWhite/DarkLink-DemiseGlow) (DenizenofWhite) | 1.2.1 | MIT | A readable example of a patcher that builds from your own files | Tested by its author and players |
| [astcenc](https://github.com/ARM-software/astc-encoder) (Arm) | 5.7.1 | Apache-2.0 | Making ASTC textures | We used it for the map blocks |
| [`tools/bntx.py`](../tools/bntx.py), [`zsmod.py`](../tools/zsmod.py), [`rstb_set.py`](../tools/rstb_set.py), [`zstool.py`](../tools/zstool.py) | this repo | MIT | Looking at textures, changing palettes, the size table | Yes for the last three |

This repo is MIT. Link to the GPL and AGPL tools or run them, but don't copy their code in.

## How to

Always work on copies, and never publish the game's own files. A patcher that builds from the player's dump avoids that; Dark Deku Tree and Demise Glow
both work that way.

### Recolour a texture

This is Aster's method with TKVSC, shortened. We haven't tried it.

1. Find the actor in `Pack/Actor/`, and in it `Component/ModelInfo`. `ModelProjectName` and `FmdbName` give the model: `Model/<ModelProjectName>.<FmdbName>.bfres.zs`.
2. Open the model, click the part you want and note its material. The material lists the textures. You want the one ending in `_Alb`.
3. Export it as DDS and paint it. Save it **in the same format and size, with mip levels**.
4. Import it and save it as `romfs/Tex/<name>.bntx.zs` in your mod's folder.
5. If the file grew, make a new resource size table.

If metal comes out white or grey after a recolour, look at the `_Mtl` texture too: zootr-nx takes the shine off there so the paint shows (claimed).

Released examples: [Hero of Time Retexture](https://gamebanana.com/mods/736765) by -alpha-, [Solid Color Tunics](https://gamebanana.com/mods/750646) by LochNessHamster,
[Simple Young Link Outfit Recolors](https://gamebanana.com/mods/737915) by Wet_Band-Aid, [Tiger Camo pack](https://gamebanana.com/mods/748343) by TheTechGame, which also repaints the menu icons.

### Texture packs

- **Emulator or console:** a pack is a mod with many files in `romfs/Tex/`. Keep each at its original size, or make one size table for everything. Only one size table can be active, so
  mods that each bring their own have to be merged.
- **Longshot** also takes plain PNGs of any size, up to 8192 pixels, in `textures/<name>.png`, with a `mod.toml` that asks for `gfx.textures`. The renderer swaps them in, so the size table
  doesn't matter ([its guide](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding/textures.md)). Arrays, cube maps, 3D and HDR textures can't be replaced. The
  guide itself says it isn't confirmed in a game run that every texture is recognised.
- We found no large HD pack for this game. An upscaled pack would be made from the game's textures, so it can't be shared here. Longshot plans "upscale recipes" that run on
  the player's PC. The part that runs them isn't built yet.

### Change a material

With nx2kit, from its reference (claimed). `color3` is the fourth colour of the material `Mt_Eyebrow`:

```
nx2 import <model>.bfres --param "Mt_Eyebrow:color3=0.13,0.075,0.04,1" -o out.bfres
```

`--texture "MATERIAL:OLD=NEW"` makes a material use another of the game's textures. BfresStudio does the same with a window. Changing a value keeps the file's size.

### Recolour an effect

The5thTear's [Navi Recolours](https://gamebanana.com/mods/736583) changed three colours in Navi's effect file with a hex editor (claimed). We found three colours in `Dm_Npc_Navi` too.

1. Unpack `Effect/<owner>.Nin_Ounce_NVN2.vsetb.byml.zs` with `zstool.py x`.
2. Search for the bytes `0D 0C 00 00`, on an 8-byte step. If the four bytes before are a kind whose first byte is `09`, the 16 bytes after are red, green, blue and 0 as floats.
3. Overwrite the first three. Never add or remove bytes: everything in there is found by its position.
4. Compress it again with the `zs` dictionary (ID 1).

The only bundle named after Navi is `Effect/Dm_Npc_Navi` (checked), used by her cutscene double. Her glow in play is the effect `Npc_Navi_Wait_...` in `static`.
zootr-nx recolours both (claimed, [catalog](https://github.com/TurtIeSocks/zootr-nx/blob/main/crates/zootr/src/colors/catalog.rs)). Her body is also a model with its own materials.

### Change an area's look

Nothing but this repo's tools is needed. This turns off the Deku Tree's mist and raises its ambient light. We ran exactly these commands on a copy:

```
python3 tools/zsmod.py set Pack/EnvPalette.pack.zs out/Pack/EnvPalette.pack.zs --dict Pack/ZsDic.pack.zs "WorldMgr/ResEnvPalette/InsideTheDekuTree.game__wm__ResEnvPalette.bgyml:VolumeFogIsEnabled=false" "WorldMgr/ResEnvPalette/InsideTheDekuTree.game__wm__ResEnvPalette.bgyml:AmbientIntensity=0.5"
python3 tools/zsmod.py check out/Pack/EnvPalette.pack.zs --dict Pack/ZsDic.pack.zs
```

The unpacked size stays the same. Put the result in your mod as `romfs/Pack/EnvPalette.pack.zs`. All palettes are in this one file, so two mods that change it clash unless they are merged.
To see the keys, use `zstool.py cat`. To change a value a palette only has from its parent, edit the parent, which changes every area that uses it.

## What we proved with a script

Run on 22 December 2026 on copies outside the repo, 1.1.1 files, with this repo's tools plus `astc-encoder-py` and `texture2ddecoder`.

| Test | Result |
|---|---|
| Three textures (ASTC 8x5, ASTC 5x5, BC4): untile and retile all 10 mip levels | **Same bytes**, whole file |
| The same three: compress and unpack again | Same data |
| 1,488 random textures with `bntx.py` as it is | 489 read. **999 failed**: the header isn't at `0x208` |
| The same 1,488, with the header found by its pointer: untile and retile | 1,319 give the **same bytes**, none differ. 85 **failed**: `bntx.py` doesn't know the format. 84 arrays not tried |
| 248 of them: compress and unpack again | Same data |
| `UnifyTex` table: read and rewrite with `byml.py` | Same bytes |
| Recolour the ASTC 8x5 texture red, all mips | Same file size, first changed byte is the first pixel byte. Decoded again, the average error on the first level is 0.63 of 255 |
| Two models: read materials, then change one colour | Read correctly. File size the same, 4 bytes changed |
| `Dm_Npc_Navi` effect: find and change its colours | 3 found, 28 bytes changed, same size, reads back after compression |
| The same effect file with `tools/byml.py` | **Failed**: it doesn't know BYML type `0xA2` (the embedded effect data). Our script read the names directly |
| `EnvPalette.pack`: unpack and repack | Same bytes. All 274 files inside also rewrite to the same bytes |
| `Bootup` and `ResidentCommon` packs: unpack and repack | Same bytes |
| Change two palette values with `zsmod.py` | Same size, 5 bytes changed, `check` passes |

The formats `bntx.py` doesn't know yet: ASTC 12x12 (`0x3A`, for example `Mt_Eye_Enemy_Bubble_Emc`), 10x8 (`0x37`, `Mt_Leaf_Enemy_Dekubaba_Withered_Alb`), 10x10 (`0x38`), 12x10 (`0x39`), and the
unidentified `0x15` (`Shape_Crack_VsGanon_00_Attack_L_Vrp`) and `0x0A` (`InsideTheDekuTree`).

None of the changed files was tried in the game.

## Known limits

- Textures were checked on a large random sample. These were **not** checked beyond the few files named above: materials and their options, how many models share a texture, the insides of
  effects and shader archives, repacking packs other than the three listed, and how the size table's numbers relate to file sizes.
- Changing a texture that many models share changes all of them.
- Mods that change the same `.bfres`, effect file or `EnvPalette.pack` clash. A plain texture swap only clashes with another swap of the same texture.
- A Longshot mod in a deep folder could crash the game when a file's full path reached 260 characters, on v3.2.0 ([issue 2580](https://git.magicbean.dev/MagicBeanDev/Longshot/issues/2580), closed).
- Incomplete dumps have damaged textures ([Longshot PR 1983](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/1983)). Rule that out before blaming a mod.
- Much of the talk is on Discord servers, such as the OoT Remake Modding Hub. We didn't join any, so anything only written there is missing here.

## Open questions, most useful first

1. **Does a larger texture load with a correct size table?** It decides whether HD packs can work on emulators and consoles.
2. **How is `PtclBin` built?** With names for its fields, size, speed and lifetime could be changed, not only colours.
3. **Does the game follow an edited `UnifyTex`?** It would allow redirects without touching the model.
4. **Which palette keys are safe to add or change?** The crash in test D2 was never narrowed down.
5. **Do the loose `agl` files work as mods?** Bloom, colour correction and depth of field would then be small, separate files.
6. **How does an ELink2 entry pick an effect?** Needed to play an existing effect at a new moment.
7. **Can a shader program be added to a BFSHA?** Useful, but far off without a compiler.
8. **Which `ModelSceneEnvParam` values make a visible difference?**

## Useful game tests

One change each, on 1.1.1:

1. The stone block's colour texture recoloured, same size. Expect red stones. This proves the whole path.
2. The same texture at twice the size with a raised table entry. Expect it to load. A stuck loading screen answers question 1.
3. Navi's glow colours changed in `static`. Expect a different glow in play, and the old one in cutscenes.
4. `ExposureValue` changed in one Hyrule Field palette. Expect a brightness change at that time of day only.
5. One file in `agl/BloomParam` changed. Expect more or less glow, or nothing if the palette wins.

## Sources

All seen on 22 December 2026.

| Source | By |
|---|---|
| [Making Your First Mod: Simple Texture Edit](https://gamebanana.com/tuts/20573), [RESTBL Calculator Guide](https://gamebanana.com/tuts/20486) | Aster |
| [Model swapping with Switch Toolbox](https://gamebanana.com/tuts/20479) | Lord Bubbles |
| [BfresStudio docs](https://github.com/BladesawStudios/BfresStudio/tree/main/docs) | Bladesaw Studios |
| [nx2kit reference](https://github.com/Santitub/nx2kit/blob/main/docs/reference.md) | Santitub |
| [zootr-nx source](https://github.com/TurtIeSocks/zootr-nx) at `288a260` | TurtIeSocks |
| [HookshotMods research notes](https://github.com/KeroJester/HookshotMods/blob/main/RESEARCH_NOTES.md) | KeroJester |
| [Asset Swapper docs](https://github.com/lucliner/oot-asset-swapper/blob/main/docs/asset-swap.md) | lucliner |
| [Dark Link & Demise Glow](https://github.com/DenizenofWhite/DarkLink-DemiseGlow) | DenizenofWhite |
| [Navi Recolours](https://gamebanana.com/mods/736583) | The5thTear |
| [Longshot modding docs](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding) | Longshot contributors |
| [OoT26-docs](https://github.com/tustin2121/OoT26-docs) | tustin2121 and contributors |

Page by KaboWabo/Kabosune (me :3) with AI assistance (Claude Opus 5.6).
