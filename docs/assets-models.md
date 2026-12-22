# Models, skeletons, animations and cloth

How the remake stores Link, characters, enemies, items and objects, how the game ties an actor to its model and animations, and what
you can swap or add today. Researched on 22 December 2026 for game version 1.1.1. No game test was run for this page.

Each finding has a label:

- **Checked**: we read it in the game's files or ran a script on them. It doesn't mean it was seen in the game, unless it says so.
- **Claimed**: the linked author says so, sometimes with a game test of their own. We didn't try it.
- **Guess**: our own reading, not confirmed.

Already covered elsewhere, so only linked here: [compression, packs and the size table](romfs.md), [the animation graph format](asb.md),
[Link's ragdoll, faces and voices](ragdoll-and-animation.md), [own map models and collision](custom-models.md),
[maps from Blender](blender-import.md). Textures and materials: [assets-textures.md](assets-textures.md).

## In short

| I want to | Can it be done today? | Start at |
|---|---|---|
| Make a weapon, item or character bigger or smaller | Yes, one number in its actor pack | [Resize](#resize-something) |
| Give an actor another model from the game | Yes, by its actor pack. For Link, use a tool | [Swap for another game model](#swap-for-another-game-model) |
| Edit a character, enemy or item in Blender | Yes, many released mods do it | [Edit a model in Blender](#edit-a-model-in-blender) |
| Play as another character, or an imported one | Yes, with a tool or a finished mod | [Swap Link](#swap-link) |
| Change what an animation looks like | Yes | [Swap or import an animation](#swap-or-import-an-animation) |
| Add a new clip, used by a new action | Partly: the clip can be added, but something has to play it | [Limits](#known-limits) |
| Give a swapped character moving hair or a skirt | Yes, by borrowing cloth the game has | [Cloth](#cloth-hair-skirts-capes) |
| Make cloth from scratch | No tool shown working in the game | [Open questions](#open-questions-most-useful-first) |

## Where everything is

File counts are from our list of the 1.1.1 romfs (**checked**).

| What | Path in the romfs | Files | Format |
|---|---|---:|---|
| Models | `Model/<Project>.<Fmdb>.bfres.zs` | 6,409 | BFRES 10.4 |
| Animation sets | `Model/<Project>.anim.bfres.zs` | 1,427, of which 702 are cutscene sets (`Dm_...`) | BFRES 10.4, no model inside |
| Skeletons for retargeting | `Model/<set>.Skeleton.bfres.zs` | 55 | BFRES with only a skeleton (**claimed**, [OOTR_Blender](https://github.com/Tzeentchnet/OOTR_Blender)) |
| Duplicates in another packing | `Model/*.bfres.mc` | 5 | mesh codec. Each has a `.bfres.zs` twin: use that |
| Animation graphs | `AS/<name>.root.asb.zs` | 919 | [ASB](asb.md) |
| Animation events | `AnimationEvent/Animation/<set>.anim.baev.zs` (459) and `AnimationEvent/AsNode/<name>.root.baev.zs` (457) | 916 | `.baev`, contents not read |
| Cloth and hair | `Phive/Cloth/<name>.Nin_Ounce_NVN2.bphcl` | 171, not compressed | Havok, in Nintendo's Phive wrapper |
| Which of those an actor uses | `Pack/Actor/<Actor>.pack.zs` | 8,373 | SARC of small BYML files |
| The same facts again, for all actors | `RSDB/ActorInfo.Product.111.rstbl.byml.zs` | 1, with 8,363 rows | BYML |
| Textures | `Tex/<name>.bntx.zs` | 20,667 | separate files, found by the name in the material |

Name prefixes of the models: `Land_` (level pieces), `Obj_`, `Npc_`, `Item_`, `Enemy_`, `Armor_` (Link's tunics, boots, gauntlets and masks), `Animal_`,
`Weapon_`, `Dm_` (cutscene copies), `Player_`. A model ending in `_fracture` is the broken version of a breakable thing (**guess**, from the names).

## How an actor finds its model and animations

An actor is a pack of small files. One file lists the parts, and each part points to the next file. This is young Link, read from his pack (**checked**):

```
Pack/Actor/Player_Child.pack.zs
  Actor/Player_Child...ActorParam.bgyml          $parent: Player_Base (anything not listed here comes from the parent)
    ModelInfoRef  -> Component/ModelInfo/Player_Child...      ModelProjectName + FmdbName = Player_Child, Player_Child
                       = Model/Player_Child.Player_Child.bfres.zs
    AnimationRef  -> Component/AnimationParam/Player_Child... AnimationResources: 6 sets, in order:
                       Player_Child_Demo_Animation, _01_, _02_, _03_, _04_, _Cba_Animation
                       = Model/<set>.anim.bfres.zs
    ASRef         -> AS/Player_Child.root.asb                 (outside the pack) which clip plays when
    PhysicsRef    -> Component/Physics/... -> Phive/ControllerSetParam/Player_Child...
                       ClothList        -> Phive/Cloth/Player_Child.Nin_Ounce_NVN2.bphcl
                       Cloth            -> Phive/ClothParam/Player_Child...        20 cloth meshes, 41 collision shapes
                       ClothReaction    -> Phive/ClothReaction/...                 one per cloth mesh
                       HelperBoneList   -> Phive/HelperBoneParam/Player_Child...
                       RagdollStructure -> Phive/Ragdoll/Structure/Player_Child...
```

- **`Work/...gyml` means the same file as `...bgyml` in the pack or romfs.** `Work/Phive/Cloth/X.phcl` is `Phive/Cloth/X.Nin_Ounce_NVN2.bphcl`. (**Checked** for Link's files.)
- **The model name is in two places.** `ActorInfo` repeats the model, the animation sets, a bounding box and two heap sizes for every actor (**checked**). ocarina-forge changes both places,
  but says it didn't test whether the game needs that ([formats.md](https://github.com/glinesbdev/ocarina-forge/blob/main/docs/formats.md)). For a real swap, change both.
- **One model often serves several actors.** 7,227 actors have a model, and there are 6,253 different models (**checked**). Editing a model file changes every actor that uses it. Changing the pack changes one.
  For example `Weapon_Sword_Kokiri` (in Link's hand) and `Item_Sword_Kokiri` (the pick-up) share a model, and young Link shares his with the pause menu's Link, `PouchPlayer_Child`.
- **Every model named in `ActorInfo` exists in the romfs** (**checked**), so the naming rule above holds for the whole game.
- **1,296 actors name animation sets, 446 different ones** (**checked**).
- **Cutscene sets are not in the actor's list.** A `Dm_<scene>_<character>` set belongs to a cutscene and is played straight onto the model (**claimed**, OoT Mod Studio's
  [glossary](https://github.com/NoSkillTimbs/Oot-mod-studio/blob/main/GLOSSARY.md)). A character swap can look right in play and wrong in cutscenes for that reason.

**Link's equipment is not part of his model.** Sword, shield, sheath, bow, masks, boots, gauntlets and the Goron and Zora tunics are actors of their own. Simple pieces hang on one
bone (`Weapon_L`, `Weapon_R`, `Pod_A`, `Pod_B`). Tunics, boots and gauntlets are bound bone by bone, so they keep Link's shape on any body, and they hide some of the wearer's materials by name.
(**Claimed**, snaildev99's [notes](https://github.com/snaildev99/OoT-Character-Select/blob/main/docs/NOTES.md), which list all 21 slots.)

## The formats

### Models (BFRES 10.4)

**Checked** on two level pieces with one bone each: version bytes `00 04 0a 00`, the offsets below, and that textures are only named, not inside. Unpacking and recompressing one of them gave back the same data.
**Checked** on one skinned model, young Link's: the same version bytes, the FMDL skeleton pointer and counts, and the FSKL row. He has 309 bones, 25 shapes and 25 materials. That is three files out of 6,409, so other models could still differ. The rest is from [OOTR_Blender's format page](https://github.com/Tzeentchnet/OOTR_Blender/blob/main/docs/asset-formats/bfres.md) (MIT) and
[ocarina-forge's](https://github.com/glinesbdev/ocarina-forge/blob/main/docs/formats.md) (MIT).

| Where | What |
|---|---|
| header `+0x28` | the model (FMDL). `+0x18` and `+0x1C`: relocation table offset and file size |
| FMDL `+0x18`, `+0x38`, `+0x68` | skeleton, materials, then the counts of vertex buffers (`+0x68`), shapes (`+0x6A`) and materials (`+0x6C`), u16 each |
| FSKL `+0x10`, `+0x38` | bone array, bone count. A bone is `0x58` bytes, its parent at `+0x22` |
| FMAT `+0x20`, `+0xA3` | texture names, texture count. A material is `0xB0` bytes |

Useful to know (**claimed**, unless marked):

- A vertex stores which bones move it by the skeleton's own slot number, up to 8 bones. Each shape also lists the bones it uses (forge, asset swapper). The first shape of young Link's model does use 8 (**checked**, that shape only).
- Characters have three detail levels per shape. A new shape can point all three at the same triangles (asset swapper). Young Link's first shape has three (**checked**, that shape only).
- **98 `Npc_` models share Link's 60 body bone names** (`Skl_Root`, `Spine_1`, `Arm_1_L` and so on), which is why so many characters can wear his animations. 15 enemies and others also have the 21 core bones: Skull Kid, Stalfos,
  Gibdo, ReDead, both Moblins, the Iron Knuckles, Wolfos, Koume and Kotake, Twinrova, Ganon and the cow (snaildev99).
- The game finds bones and materials by name. Link's code needs a material called `Mt_Hairs`; without it the game crashes (snaildev99).

### Animations (FSKA)

- A set holds many clips. 1,284 of the 1,427 sets have skeletal clips, 22,875 in all. The others hold only material or visibility animation, such as blinking (**claimed**, OOTR_Blender).
- **Clips bind to bones by name while the game runs**, so a clip works on any model with the same bone names. A clip writes each bone's position, turn and size outright, so it also puts Link's limb lengths on
  whoever plays it (**claimed**, snaildev99).
- **Clips play at 60 frames a second** (**claimed** by [Longshot](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding/assets.md) and [PhysicsTool](https://github.com/KB0MB/PhysicsTool/blob/main/docs/OOT.md)).
  Longshot's converter used 30 until 22 December, and clips made that way play twice as fast.
- **The game can fit a set to another body by itself.** An animation set marked `IsRetarget` is played from its `.Skeleton` file onto the actor's model. Only 19 actors use it: young Epona on adult Epona's
  set, the big Stalchild and big Leever on the normal ones, Nabooru on the general Gerudo set, Biggoron, Medigoron, Darunia's son and a few more (**checked** in `ActorInfo`). Mod authors use the same switch for Link (**claimed**).
- Faces are clips too. Half of Link's body clips also move his face (**claimed**, snaildev99).

### Which clip plays when (ASB)

The clip only holds movement. The [animation graph](asb.md) turns a command such as `Wait` into a clip name. That gives two ways to change an animation: put new movement under the old clip name, or
point the graph at another clip name.

### Cloth, hair, skirts, capes

- One cloth file per character holds all of it: skirt, sleeves, hair, earrings and straps, each as a mesh called `SimulationMesh_<part>`. 166 of the 171 files have the same name as a model (**checked**).
- The file starts with a `Phive` header of `0x30` bytes, then a Havok tagfile (`TAG0`), SDK `20250200` (**checked** in young Link's file only). A small parameter list follows it
  (**claimed**, OoT Mod Studio and PhysicsTool; both say all 171 files were read).
- **Cloth finds its bones by name** and moves the `Ph_...` bones. It assumes the model's rest pose, so moving a joint without fixing the cloth file bends the cloth (**claimed**, OoT Mod Studio).
- **The actor's pack must list the same cloth meshes as the file.** With the wrong list, the hair stays a solid block (**claimed**, OoT Mod Studio).
- A second system, helper bones, moves things like the hips and the ankle twist with the joints. It isn't simulation: `Phive/HelperBoneParam` in the pack says which joint drives which bone (**claimed**, snaildev99).
- Softer or stiffer cloth: `Phive/ClothParam` has a preset per mesh (`hair`, `satin`, `leather`...) and numbers on top of it (**claimed**, snaildev99).

## Tools

Seen on 22 December 2026. We ran only this repo's tools. The rest is from each project's own page or source.

| Tool | Version | Licence | Good for | Shown working on this game? |
|---|---|---|---|---|
| [OoT Mod Studio](https://github.com/NoSkillTimbs/Oot-mod-studio) (NoSkillMods) | beta, 8 December | AGPL-3.0 | The widest one: play as any character, import FBX / glTF / OBJ / DAE / Blender / N64 models, swap and import clips, cloth, size table. Windows | Its source notes which parts were seen in the game and which weren't |
| [Switch Toolbox](https://github.com/KillzXGaming/Switch-Toolbox) (KillzXGaming) | latest build | GPL-3.0 | Export and replace a model as FBX | Yes: [tutorial by Lord Bubbles](https://gamebanana.com/tuts/20479). Link's animations look wrong in it ([issue 759](https://github.com/KillzXGaming/Switch-Toolbox/issues/759)) and some models don't draw ([760](https://github.com/KillzXGaming/Switch-Toolbox/issues/760)) |
| [Switch-2-Toolbox](https://github.com/OctoSquiddy/Switch-2-Toolbox) (OctoSquiddy) | 26 October | GPL-3.0 | A Toolbox fork that reads and writes version 10 clips | No: made for Splatoon Raiders and Mario Kart World, before this game came out |
| [BfresStudio](https://github.com/BladesawStudios/BfresStudio) (Bladesaw Studios) | 0.0.5-alpha | AGPL-3.0 | Models and clips in and out as glTF, renaming bones, detail levels | Lists the game as supported. Early alpha |
| [Asset Swapper](https://github.com/lucliner/oot-asset-swapper) (lucliner) | 1.3.0 | GPL-3.0 | A new body on a game character, with automatic bone matching | Yes, by its author. No cloth, and no rigid things such as weapons |
| [OOTR_Blender](https://github.com/Tzeentchnet/OOTR_Blender) (Tzeentchnet) | 0.6.1 | MIT | Looking at models, clips and levels in Blender 5.2 | Import only. The best open description of the clip format |
| [ocarina-forge](https://github.com/glinesbdev/ocarina-forge) (glinesbdev) | commit `bedbc97` | MIT | Your own glTF mesh, rigged too, with a picture, on one chosen actor. For Longshot | Yes, by its author: spheres for pots, a rigged figure on Fado |
| [Longshot's mod tool](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding/assets.md) (Longshot contributors) | main, 22 December | GPL-3.0-or-later | A static glTF as a prop, and glTF clips (`mod anim`). Longshot only | Props yes. The guide says own models and clips aren't confirmed by a game run |
| [PhysicsTool](https://github.com/KB0MB/PhysicsTool) (KB0MB) | 2.3.6 | GPL-3.0 | Editing cloth, moving particles, helper bones | Files only. Its guide says to test in the game yourself |
| [OoT Character Select](https://github.com/snaildev99/OoT-Character-Select) (snaildev99) | 0.2.2 | MIT | A finished mod: 115 characters in the menu, and its Python scripts | Yes, by its author, on Lichii and Fritchii |
| [HookshotMods](https://github.com/KeroJester/HookshotMods) (KeroJester) | commit `52c3f18` | GPL-3.0 | A Goron Link with own model and retargeted clips, with full notes | Yes, by its author, on Hookshot |
| [RESTBL Calculator](https://github.com/BladesawStudios/RESTBLCalculator) (Mindstormman) | 1.0.2 | AGPL-3.0 | The resource size table | Yes: the usual tool for released mods |
| [`zstool.py`](../tools/zstool.py), [`zsmod.py`](../tools/zsmod.py), [`byml.py`](../tools/byml.py), [`asbtool.py`](../tools/asbtool.py), [`rstb_set.py`](../tools/rstb_set.py) | this repo | MIT | Actor packs, animation graphs, size table | Packs and size table yes |

This repo is MIT. Link to the GPL and AGPL tools or run them, but don't copy their code in. The two MIT readers (OOTR_Blender and Character Select) can be reused with their notice.

Two more that exist but don't help here: [HookyMod](https://github.com/NuxsGit/HookyMod) says it can't put models into version 10 files, and [dt-12345's asb tool](https://github.com/dt-12345/asb) reads the Tears of the Kingdom version only.

## How to

Always work on copies, and never publish the game's own files. A swap ships a changed game model, so a patcher that builds from the player's own dump is the clean way to share one. Character Select 0.2.2 and forge both do that.

### Resize something

`ModelInfo` has an optional `DebugModelScale`. KeroJester found that the game uses it, and that it scales mesh, skeleton and animations together
([notes, section 20](https://github.com/KeroJester/HookshotMods/blob/main/RESEARCH_NOTES.md)). For an actor whose file already has it, such as the Kokiri Sword, this repo's tool is enough:

```
python tools/zsmod.py set Pack/Actor/Weapon_Sword_Kokiri.pack.zs out/Pack/Actor/Weapon_Sword_Kokiri.pack.zs --dict Pack/ZsDic.pack.zs "Component/ModelInfo/Weapon_Sword_Kokiri.engine__component__ModelInfo.bgyml:DebugModelScale/X=2.0"
```

Do the same for `/Y` and `/Z` (several edits fit in one command). The file keeps its size, so no size table is needed. **Checked** by script, not in the game. Reach and hit shapes are set elsewhere, so they most likely stay the same (**guess**).

Link's `ModelInfo` has no such line, and adding one makes the file longer. KeroJester gave him a `ModelInfo` of his own, because the pause menu's Link shares the original and got cropped.

### Swap for another game model

1. In the actor's pack, set `ModelProjectName` and `FmdbName` in its `ModelInfo` to the other model's names.
2. Set the same two names in its `RSDB/ActorInfo` row. If the new model is bigger, raise the row's `ModelAabbMax` / `ModelAabbMin` and its two heap sizes as well.
3. If the names have a different length, the pack can grow a lot more than you'd expect: see [what we proved](#what-we-proved-with-a-script). Raise its size table entry.

This suits simple things such as weapons and objects. A character also needs matching bones, animation sets and cloth, so use a tool for those.

### Edit a model in Blender

Lord Bubbles' [tutorial](https://gamebanana.com/tuts/20479) with Switch Toolbox, shortened. We haven't tried it.

1. Set Toolbox up with the game's dictionaries ([how](romfs.md#compression)).
2. Copy the `.bfres.zs` out of your dump. Open the copy, right-click the model and export it as `.fbx`.
3. Edit it in Blender. Keep the bone names, and keep the number of bones per vertex. Clear the scale after import; on export it may have to go back to 0.01.
4. Right-click the model in Toolbox and replace it with your file. Check that every mesh still has the right material.
5. Save it to `romfs/Model/` in your mod's folder, under the same name.
6. If the file grew, make a new size table with the RESTBL Calculator.

Released examples: [1998 - Link Overhaul](https://gamebanana.com/mods/741655), [Familiar Foes](https://gamebanana.com/mods/741660) (Lizalfos, Gibdo, ReDead, Deku Baba and others) and [Familiar Faces](https://gamebanana.com/mods/742439)
by HugAMuffin, and [Long Biggoron Sword](https://gamebanana.com/mods/758298) by diegolix29. Their pages don't say which tools were used.

### Swap Link

- **Play as a character of the game:** OoT Mod Studio's swap, or [Character Select](https://github.com/snaildev99/OoT-Character-Select). Finished single swaps: [Playable Zelda](https://gamebanana.com/mods/739361) and
  [Malon](https://gamebanana.com/mods/739480) by ascendantlight.
- **Play as something from outside:** OoT Mod Studio or Asset Swapper. [Playable Revali](https://gamebanana.com/mods/755973) by EdgemasterFR shows how far it can go: own model, own flight animations and moving braids.

If you build one by hand, these are the traps the authors hit (**claimed**):

- Keep all of Link's bones and `Mt_Hairs`, even unused.
- Change `PouchPlayer_Child` or `_Adult` too, or the pause menu shows someone else.
- Link's clips overwrite limb lengths. Either change the lengths in every clip (KeroJester), put helper bones in the model (snaildev99), or use `IsRetarget` (snaildev99 and OoT Mod Studio).
- Adding `IsRetarget` makes the pack's `AnimationParam` file longer. That inner file has **its own size table entry**, and leaving it alone froze the adult on the loading screen (snaildev99).
- A bigger model needs a bigger size table entry, and more bones or shapes need the actor's two heap sizes raised.
- A deeper body clips through the sword and shield. Their position comes from the animation, so moving `Pod_A` in the model does nothing (lucliner).

### Swap or import an animation

- **Another clip in the same place:** change the clip name in the animation graph. The new name must be in the file's string list and in one of the actor's animation sets. This one is easy to script and doesn't change the file's
  size if the name is already in the graph. [What we proved](#what-we-proved-with-a-script) has the exact edit.
- **New movement under the old name:** OoT Mod Studio's Animation tab, or BfresStudio's "Replace in". The game keeps asking for the same clip and gets the new one.
- **By script** (**claimed**, KeroJester): the game also accepts plain curves (float keys, straight lines between them), so a writer doesn't need Nintendo's compressed kinds. KeroJester put 24 of Majora's Mask's Goron clips on Link this way.
- Keep the clip's length if something is timed to it. Hits, doors and chests rely on it.
- For a set that you rewrite, the string block has to stay last, with its size and count right. An early version of OoT Mod Studio got that wrong, and every character was drawn wrong.

[Flip Jump](https://gamebanana.com/mods/745321) by TheTechGame is a released mod with hand-made clips, for both Links.

### Give a swap moving hair or a skirt

Take the cloth file, the cloth list and the cloth settings of the character the model came from, and make sure the `Ph_` bones they use are in the model. Character Select does it for 110 of its 115 characters, OoT Mod Studio does it for you.
Long dresses need extra work, because Link's sword stance is wider than theirs.

## What we proved with a script

On scratch copies outside the repo, with files already extracted from a 1.1.1 dump. No game test.

| Test | Result |
|---|---|
| Unpack and repack 5 actor packs unchanged (Player_Child, Player_Adult, Npc_Navi, two swords) | Identical bytes, all 5 |
| Read and rewrite every BYML in four of them with `byml.py` | 786 of 796 identical. **10 refused**: `byml.py` can't write one kind of number-keyed map (node `0x20`), used in `DamageParameters`, `ConditionParam` and the `BSA` settings |
| Kokiri Sword's `ModelInfo` pointed at `Weapon_Sword_Master` (a name of the same length) | Works: 6 bytes differ, the pack stays 24,056 bytes |
| The same, pointed at `Weapon_Sword_Biggoron` (2 letters longer) | Reads back right, but **the pack grew from 24,056 to 32,248 bytes**, past its size table entry of 24,376. `zsmod.py`'s packer has to guess each file's alignment from where it sat, and guessed 8,192 for one |
| Kokiri Sword's `DebugModelScale` set to 2.0 | Same size, reads back as 2.0, `zsmod.py check` passes |
| One node of an animation graph pointed at another clip name in the same file (King Zora's cutscene graph, from an earlier test mod) | 1 byte changed, same size, `asbtool.py check` passes before and after |
| Header fields of two level models against the table above | All match. Recompressing one gives back the same data |

The clip edit: for a SkeletalAnimation element (type 3), the word at `param block + 4` is the clip name's offset in the string pool. Overwrite it with another name's offset.

**Not checked by us.** The full 1.1.1 files are available for checking, but only a little of that has been done: the header, skeleton and first shape of young Link's model, and the header of his cloth file. Still open:

- anything inside a clip (FSKA), including the clip counts and the 60 frames a second
- the insides of cloth files, and whether each actor's pack lists the same cloth meshes as its file
- how many characters share Link's bone names, and which models have a `Mt_Hairs` material
- vertex data, and detail levels and bones per vertex beyond that one shape
- this repo's tools on a broad sample. The results above are from a handful of files

Until then, those statements rest on the linked projects.

## Known limits

- **One size table for all mods.** Only one can be active, so mods that each ship one have to be merged ([romfs.md](romfs.md#the-resource-size-table)).
- **New clips need something to play them.** Longshot's guide says new clip names aren't supported yet, because nothing there edits the animation graph. We found no tool that adds commands to an ASB, only ones that change names.
- **Shapes can't have shape keys.** The game ships no shape animation at all (**claimed**, OOTR_Blender), so faces have to be done with bones.
- **A mesh keeps the material it is put on.** A new look may need several changed textures ([ocarina-forge](https://github.com/glinesbdev/ocarina-forge/blob/main/docs/formats.md)).
- **Collision doesn't follow the model.** A pot turned into a big sphere can be walked into (forge). For solid shapes see [custom-models.md](custom-models.md).
- **Limits per part:** 65,535 vertices in Asset Swapper, 200,000 for Longshot's props. 1,023 frames per clip in Longshot's converter, and by default in OoT Mod Studio's.
- **Swapping Link in the middle of the game** needs code: the game keeps his model until an age change or a return to the title (snaildev99).

## Open questions, most useful first

1. **Does the game follow a changed `ModelInfo` alone, or does `ActorInfo` have to match?** It decides how simple every item and enemy swap can be.
2. **What does the game do when a pack or model outgrows its size table entry?** Reports range from a missing model to an endless loading screen.
3. **Can an animation graph get a new command?** With that, new moves and emotes become data. The rules are in [asb.md](asb.md#editing-by-hand); nobody has shown one working.
4. **Can `IsRetarget` give an enemy another enemy's moves?** The game does it between close relatives only.
5. **Cloth from scratch.** PhysicsTool can convert Tears of the Kingdom cloth to this game's format, but says it hasn't been validated in the game.
6. **Enemy ragdolls.** Settings exist for them ([ragdoll notes](ragdoll-and-animation.md)); which enemies use them isn't known.
7. **What is in the `AnimationEvent/` files?** One folder follows the animation sets, the other the animation graphs, going by their names. Probably the footsteps, hit windows and effects that belong to a clip (**guess**). An imported clip would need them.
8. **1.0.0 and 1.1.2 or later:** nothing on this page was checked there.

## Useful game tests

One change each. Not run.

1. The Kokiri Sword at double size (`DebugModelScale` only). Look in Link's hand, on his back and in the pause menu.
2. The Kokiri Sword with the Master Sword's model, by `ModelInfo` alone. Then again with the `ActorInfo` row changed too. This answers question 1.
3. King Zora's cutscene graph with one clip name swapped. Watch that cutscene.
4. `Enemy_Stalchild` with `DebugModelScale` 1.5, against the big Stalchild. Watch its feet, its reach and where it can be hit.
5. The Biggoron version of test 2, with the pack's size table entry left alone and then raised. This answers part of question 2.

## Sources

All seen on 22 December 2026.

- Format write-ups: [OOTR_Blender](https://github.com/Tzeentchnet/OOTR_Blender/tree/main/docs/asset-formats) by Tzeentchnet, [Character Select's notes](https://github.com/snaildev99/OoT-Character-Select/blob/main/docs/NOTES.md) by snaildev99,
  [HookshotMods' research notes](https://github.com/KeroJester/HookshotMods/blob/main/RESEARCH_NOTES.md) by KeroJester, [ocarina-forge's formats](https://github.com/glinesbdev/ocarina-forge/blob/main/docs/formats.md) by glinesbdev,
  [Asset Swapper's guide](https://github.com/lucliner/oot-asset-swapper/blob/main/docs/asset-swap.md) and [changelog](https://github.com/lucliner/oot-asset-swapper/blob/main/CHANGELOG.md) by lucliner,
  [PhysicsTool's OoT guide](https://github.com/KB0MB/PhysicsTool/blob/main/docs/OOT.md) by KB0MB.
- Read in source: [OoT Mod Studio](https://github.com/NoSkillTimbs/Oot-mod-studio) by NoSkillMods, commit `1a92d62`. Its code comments hold the cloth and clip findings used here.
- [Longshot's asset guide](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding/assets.md) and [PR 3819](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3819) by snaildev99, merged on 20 December.
- General: [EPD Wiki: Bfres](https://epd.zeldamods.org/wiki/Bfres), for versions 10.0 and 10.2, not this game's 10.4. [BfresLibrary](https://github.com/KillzXGaming/BfresLibrary) (MIT) by KillzXGaming.
- Lord Bubbles' tutorial points to the "OoT Remake Modding Hub" Discord for help. We didn't join, so anything only said there is missing here.
