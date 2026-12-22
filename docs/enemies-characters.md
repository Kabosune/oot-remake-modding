# Enemies and characters

How enemies, bosses and characters are built, which file holds what, and what it takes to add your own. Read on
22 December 2026 from the 1.1.1 files and from public projects. It goes deeper than
[actors, items and quests](actors-items-quests.md), which has the memory layout.

How sure we are:

- **Checked**: we read it from our own copy of the game files. **We haven't tried anything on this page in the game.**
- **Author**: another project says so; "in game" means they say they saw it. **One source** means nobody else confirms it.
- **Guess**: a guess.

Covered on other pages: [making and deleting actors with code, and quest steps](sloperina-findings.md),
[Stalchildren, Leevers and Guay that spawn by themselves](enemy-spawning.md), [models, clips and size](assets-models.md),
[recolours](assets-textures.md), [voices, text and conversations](assets-audio-text-ui.md),
[items, chests, quests and how much damage Link's weapons do](items-and-quests.md).

## In short

| You want to | Files only? | Where |
|---|---|---|
| Put another enemy in a map, or swap one | Yes | [Placing](#placing-an-enemy-or-character) |
| Change health, damage, weaknesses, speed, drops | Yes | [Which file holds what](#which-file-holds-what) |
| Make packs fight differently, or change when they attack | Mostly | [Behaviour](#behaviour) |
| Give an enemy a move it doesn't have | No: AI files or code | [Behaviour](#behaviour) |
| Give a character another day, spot or walk | Yes | [Characters](#characters) |
| Add a new enemy or character next to the old ones | Yes, five files | [A changed copy](#a-new-enemy-or-character-as-a-changed-copy) |
| Fight a boss somewhere else | Hard | [Bosses](#bosses-and-special-cases) |

## What there is

**Checked.** The game has 341 `Enemy_` packs and 379 `Npc_` packs. 164 of the enemy packs are museum copies with
`Dictionary` in the name: they pose and don't fight. That leaves 177, and some of those are parts (a boss's hand, an aiming point).
The map files place 1,503 enemies and 405 characters, counting the museum and boss rush stages.

Everything about one of them starts in its pack, `Pack/Actor/<name>.pack.zs`. The file `Actor/<name>…ActorParam` inside lists its
components, and each names a small settings file. A file can name a `$parent` and then holds only what differs.

## Placing an enemy or character

**In a map file.** An entry needs `Gyaml` (the actor's name), `Hash`, `SRTHash`, `Translate`, usually `Rotate`, and
`Phive.Placement.ID` with the same number as `Hash`. `Dynamic` holds extra settings, `Links` and `Rails` point at other
entries, `Presence` names a story flag that decides if it's there. **Checked**: that's how every one of the 1,908 is written.

**Swapping** is the easy way in: change only `Gyaml` and keep the rest ([details](actors-items-quests.md#enemies)).

**While playing** you need code: [the create function](sloperina-findings.md) and Longshot's `spawn`. An actor made this way
has no map entry, so it has no links, rail or anchors.

### Kinds that work on their own

ootrr tested each kind by placing it alone (author, in game, one source for most). These worked:

> Armos (`Enemy_Amos`), Baby Dodongo, Bari, Biri, Beamos, Green Bubble, both Deku Babas, Dinolfos, both Floormasters, both
> Freezards, Gibdo, Gohma egg and larva, Guay, all four Keese, Like Like, Octorok, Peahat, single Peahat larva
> (`Enemy_Peahat_Larva_Independent`), Poe, ReDead, Mad Scrub, Shabom, Shell Blade, Skullwalltula, Spike, Stalfos (also
> `_ForChild` and `_Weak`), Stinger, Torch Slug, Wolfos, White Wolfos.

The game's own placements agree for most of them. **Checked**: Armos, all Keese, Deku Babas, both Wolfos, ReDead, Beamos, Like Like,
Freezard, Spike, Torch Slug, Shell Blade and Peahat are placed with no links.
Water kinds need water, and Skullwalltulas a wall.

### Kinds that need more

| Kind | What goes wrong alone | Fix they used |
|---|---|---|
| Stalchild, Stalchild_Big | Vanishes by day or when it loses you. `StalchildParam` has `CreateStartTime` 20 and `CreateEndTime` 6 (**checked**) | Set 0 and 24, plus changes in its battle AI |
| Leever, Leever_Big | Removes itself without the spawner. `Leever_Fixed` works, but only on sand | An AI edit that skips the sand test |
| Guay_Flock, Guay_Boss | Need `Enemy_FlockGuayManager` | Use the plain Guay |
| Skull Kid | Vanishes when you come close | Blackboard value `SkullKid_IsForceNotDisappear` on, plus AI edits |
| **Miniboss Lizalfos** | **Crashes the game** (seen four times): it reads its `Scaffold` links without checking | Use the plain Lizalfos |
| Flare Dancer | Jumps toward a linked `AvoidTargetAnchor`, also not checked | Give it that link |
| Big Octo | Spins in place | `ReferenceStartPos` link about 10 m away |
| Big Poe | Creation is refused | None found |
| Gerudo Thief | Its death waits for a cutscene | A copy with another death table |
| Dark Link | Only notices you from 1.4 m | A copy that sees farther |
| Dead Hand | Needs `Enemy_DeadHand_Hand` around him | Place both |
| Wallmaster | Its grab sends you to its own dungeon's entrance | A changed copy |

All of this is ootrr's (author, in game or read from the AI files). zootr-nx agrees on three: the miniboss Lizalfos,
Wallmaster and Flare Dancer just stand there in a foreign spot. **Checked**: the game always places spear Moblins with a rail,
and the miniboss Lizalfos, Flare Dancer, Iron Knuckles, Anubis, White Bubble, Bari, plain Lizalfos and Dinolfos with links. ootrr got Bari and
Dinolfos working without theirs, so a link isn't always needed.

**Too many at once.** Ragdolls share one table of joints. ootrr allows at most 2,500 joints within 130 m: Dead Hand costs 117,
a Deku Baba 78, a Like Like or Iron Knuckle 61, a Stalfos 45 (author, one source; the limit is their choice).

**Asleep until an event.** An enemy with `IsIntendedForEventAppear` in `Dynamic` waits for an event to wake it (guess, from the name). **Checked**: most bosses, the miniboss Lizalfos
and Big Octo have it. One copied to another room could stand still forever (guess).

## Which file holds what

All **checked** in the files. Paths are inside the enemy's pack unless they start with `RSDB/`. The names in `<…>` are often the
enemy's own, but can be a parent's: follow the reference from ActorParam.

| What | File | Field |
|---|---|---|
| Health | `Life/LifeParameters/<…>` | `MaxLife`, in quarter hearts. `RSDB/GameActorInfo` repeats it |
| Weaknesses | `Life/DamageParameters/<…>` | `ExternalDamageParameters` → `DamageRates`, one number per weapon type |
| Damage it deals | `GameBalance/AttackParam/<…>` | `BaseAttackPower` (4 = one heart), and a `DamageMultiplier` per attack |
| Speed | `BSA/MovementParam/<…>` | `WalkSpeed`, `RunSpeed`, `DashSpeed`, turn speeds. Common values: 3, 8.4, 8.4 |
| Pause between attacks | `AttackInterval` files, named in `GameBalanceClientParam` | shortest and longest, for three kinds of pause |
| Distances, how many attack at once | `Game/BSA/ActionSeqContainer/<…>_LandBattle` | `AttackStartDistance`, `BaseDistance`, `AttackPermissionLimit` |
| Reaction to hits, drowning | `BSA/InterruptSeqParam/<…>` | `IsInterruptHookshot`, `IsDrownWhenInWater`, `DrownWaterDepth`… |
| How far it sees | `Component/PerceptionReceiverParam/<…>` | `SightParam`: `DiscoverHorizontalRange`, `DiscoverAngle` |
| Drops | `Component/DropParam` → `Drop/DropTable` → `Drop/DropSubTable` | `Items`: `DropActorName` or `Type`, `DropProbability`, `DropCreateCount` |
| What can kill it | `System/CombinationDataTableData/<…>DeathReasonProcedures` | `IsIgnoreThisDeathReason` for each cause of death |
| Comes back or not | `ActorGameDataSetting` in ActorParam | a shared file: `BancResetNoItemWarp` (112 enemies), `AlwaysRespawn` (29), `BancReset`, `NoRespawn` (3) |
| Size | `Component/ModelInfo/<…>` | `DebugModelScale` ([more](assets-models.md#resize-something)) |
| Battle music | `Component/BattlePresentationParam/<…>` | `BgmName` |
| Kill counter | `GameParameter/EnemyCommonParam/<…>` | `DefeatedNumGameDataName` |
| How far away it lives | `RSDB/ActorInfo` | `CalcRadius`, `DisplayRadius`, `LoadRadius` |

- ootrr's code for resized enemies changes health, attack power and speed in these pack files. We saw no change to `GameActorInfo`'s `MaxLife`
  there, so the pack most likely decides (guess).
- **The same file sits in many packs**, and every enemy that uses it carries a copy. We don't know if a change in one pack
  reaches the others. Change all copies, or make a [changed copy](#a-new-enemy-or-character-as-a-changed-copy) with files of its own.
- `DebugModelScale` doesn't resize the body or the hit shapes. ootrr writes new `Phive/ShapeParam` files for those (author).
- A file that grows needs a bigger [size table](romfs.md#the-resource-size-table) entry.

### Health and damage

**Checked.** Both in quarter hearts.

| Enemy | Health / hit | Enemy | Health / hit |
|---|---|---|---|
| Keese, Guay, Bubbles, Skullwalltula | 1 / 2 | Iron Knuckle | 34 / 12 |
| Octorok | 1 / 1 | Nabooru | 40 / 12 |
| Moblin, with club | 1 / 2, 1 / 4 | Dark Link | 12 / 0 |
| Stalchild, Big | 2 / 2, 9 / 4 | Dead Hand | 18 / 8 |
| Leever, Big | 2 / 2, 8 / 4 | Flare Dancer | 42 / 2 |
| Beamos, Skulltula, Deku Baba | 2 / 2 | Gerudo Thief | 18 / 4 |
| Tektite red, blue | 2 / 2, 3 / 2 | Poe sisters, Meg | 12 / 2, 24 / 2 |
| Floormaster | 4 / 4 | Queen Gohma | 21 / 2 |
| Dodongo, Freezard | 6 / 2 | King Dodongo | 24 / 2 |
| Peahat | 6 / 4 | Barinade | 15 / 2 |
| Torch Slug, big Green Bubble | 8 / 4 | Phantom Ganon | 42 / 12 |
| Lizalfos, Dinolfos | 9 / 2, 18 / 2 | Volvagia | 60 / 8 |
| Wolfos, White Wolfos | 9 / 2, 18 / 4 | Morpha | 48 / 4 |
| Like Like | 12 / 2 | Bongo Bongo | 56 / 12 |
| ReDead, Gibdo | 12 / 0 | Twinrova | 48 / 8 |
| Stalfos, Weak | 18 / 2, 18 / 1 | Ganondorf; Ganon, second half | 70 / 0; 36 / 16, 18 / 16 |

A hit of 0 means the damage comes from somewhere else, such as a grab or the weapon it holds (guess). Scrubs have 100 health, except the Mad
Scrub with 1.

### Weaknesses

**Checked.** `DamageRates` has a number per damage type: 1 is normal, 0 is no damage. The main types are `SmallWeapon`,
`LargeWeapon`, `ThrustWeapon`, `Hammer`, `Bomb`, `Arrow`, `SlingshotBullet`, `Boomerang`, `Hookshot`, `Fire` and `Shield`. The
game has 75 enemy tables. Some examples:

| Table | No damage from | Extra damage from |
|---|---|---|
| Stalchild, Stalfos, Wolfos, Lizalfos, Leever, Like Like, Skulltula, Tektite, Wallmaster | Boomerang, Hookshot | |
| ReDead / Gibdo, Iron Knuckle, Moblins, Gerudo Thief | Hookshot | |
| Freezard | Hookshot | Hammer, Bomb, Fire: 99 |
| Torch Slug | Slingshot, Boomerang, Hookshot | Hammer: 100 |
| Keese | | Arrow: 3 |
| Armos | both sword types, Boomerang, Shield | |
| Bari, Biri | Arrow, Slingshot | |
| Dead Hand | Slingshot, Boomerang, Hookshot | |
| Big Octo | Bomb, Slingshot, Boomerang, Fire | |
| Flare Dancer's fire body | everything but the Hookshot | |
| Queen Gohma | Arrow, Shield | |
| Koume, Kotake | all of the main types | only the other sister's beam, by a special rule |

**One table, several enemies:** five Bubbles; Lizalfos, miniboss Lizalfos and Dinolfos; the four Iron Knuckles with Nabooru; the four Stalfos;
the three ReDeads with Gibdo; the four Gerudo Thieves; the four Guay; the three Leevers; Keese with Fire and Truth Keese (Ice Keese has its own);
the three Tentacles; Tektites; Biri and Barinade's jellyfish; Baby Dodongo and the ones King Dodongo spawns; plus smaller groups of near-identical kinds.
In each case the copies in the different packs are the same.

**The table isn't everything.** Two fields, `DamageCalculatorExtensionType` and `GuardCalculatorExtensionType`, name a rule built into the
game's code for that kind. That's why a Beamos has 1 for every weapon and still shrugs off a sword (author, in game). Special cases
like the Light Arrow are in `ExternalDamageExceptionDefines`, and weak points in `HeadshotDamageParameters`.

### Drops

How the tables work and how to edit them: [items and quests](items-and-quests.md). **Checked** here:

- `LowLevelEnemy_00` gives 10% a heart, 10% ammo and 80% a green rupee. `MiddleLevelEnemy_00` gives three green rupees, `HighLevelEnemy_00` a blue one.
- `LowLevelEnemy_Ice` always gives a heart. The name says it's for enemies that die frozen (guess).
- Hearts and ammo have a `Type` (`Hp`, `ArrowOrDekuSeed`) and an empty actor name.
- 129 placed enemies have `Drop__DropTable: None`, and eight have their own `Drop__DropActor`. Three Gerudo Thieves carry their small key that way.

## Behaviour

How a fight runs, **checked** on the Stalchild:

1. The **brain** (`<name>.brain.root.ainb`) picks a brain verb: fight, wait, go home.
2. The **scheduler** (`BSA/SchedulerParam/<name>`) turns the verb into a container: `LandBattle` →
   `Enemy_Stalchild_LandBattle`.
3. The **container** (`Game/BSA/ActionSeqContainer/`) lists action sequences: come closer, circle, attack. Their settings are plain
   numbers in the file.
4. A sequence asks for **action verbs**, such as Walk, BasicAttack or Appear. `<name>.action.root.ainb` says what each one does.
5. A hit goes through `InterruptSeqParam`, which can break off whatever is running.

| Change | What it takes |
|---|---|
| Speeds, distances, pauses, sight, how many attack at once | Numbers in the files above |
| Walk instead of run while closing in | `ApproachMoveActionVerb`, `PursuitMoveActionVerb` in the container |
| Ignore the Hookshot, drown or not | Switches in `InterruptSeqParam` |
| Start or skip a phase, for example "vanish at dawn" | Editing the AINB. ootrr does it (author, in game); our repo has no AINB writer |
| A move the enemy doesn't have | Its own action graph and clips, or code |
| Take over an enemy and drive it | Code: ask for verbs through `main+0xC08F0` ([more](actors-items-quests.md#enemies)) |

- A new AINB made from scratch was refused by the game. In all 7,200 root files the first node carries a "root" flag,
  which theirs lacked (Squadala, author). Copy an existing file and change it.
- An actor with no brain verb in its scheduler does nothing by itself. Squadala uses that to make bodies a player can steer.

## Characters

**Checked** unless marked.

**The day.** A character's `AIScheduleRef` names a schedule. The game has 502: 315 loose in `Component/AIScheduleParam/` and 187 in
`Pack/AIScheduleParam.pack.zs`. A schedule has a `DefaultSchedule` and can have `ConditionalSchedule`s, each with a story flag in
`ConditionFlag`. If several flags are set, the last one wins (Longshot, author, in game).

Each has an `ActionSchedule`: a list of steps with a `StartTime` and an `ActionType`.

**Where they stand.** The `ActionType` is matched to an anchor linked from the character's map entry:

| `ActionType` | Linked entry |
|---|---|
| `Action1` to `Action10` | `AnchorAction1`, and so on |
| `Sleep1` | `AnchorSleep` |
| `GoBackHome` | `AnchorGoBackHome` |
| `Wander1` | none seen: wanders around (guess) |

Mido has four, `AnchorAction1` to `4`. Move an anchor and you move where the character goes. `MoveRadius` on the map entry is how
far the character may go from its own spot (Longshot, author), so raise it for a far anchor. 51 placed characters have a `Rails` path,
which they can walk (Longshot, author, in game). The schedule belongs to the actor, not the map entry: every placement of that actor follows it.

**Talking.** In a schedule, `EventEntry` → `OnPlayerTalk` names the conversation, and `OnNearPlayer` one that starts by itself at a
`Distance`. How to write the conversation: [Add a conversation](assets-audio-text-ui.md#add-a-conversation).

**Targeting and the A button.** `AttentionSenderRef` lists clients: `NpcStandard_Talk` (2 m), `NpcStandard_LockOn` (3.5 m) and so on. Without them
the character can't be spoken to. Sizes and angles are in sloperinaGZ's `FINDINGS.md`, 9.37 (author, in game).

**Following Link.** There is no general "follow" switch.

- The nearest thing is a schedule step with `IsChase` on. Only two characters have it: `Npc_Hylia_065_Child` (starts within 200) and
  `Npc_Hylia_030_Child` (within 50), both with a `ChaseEventName` for what happens when they reach you. `ChaseArrivalTargetDistance` on the
  map entry is how close they come; the Market's dogs use it too.
- Event scripts have `EventFollowToTargetActor` and `EventCancelFollowToTargetActor`. We haven't looked at who uses them.
- Navi has a follow system of her own, and you carry Ruto.

**What a new character needs at least:** a pack copied from an existing one, table rows, and a schedule. The smallest schedule in the game
is `Dummy`: an empty `ConditionalSchedule`, and a `DefaultSchedule` with an empty `EventEntry`. That character stands at its map entry and says nothing (guess).

Traps (Longshot, author, in game, one source):

- **Copies of some characters fall through the floor.** Their physics file ends in `_ThroughGround` (`DefaultMoveState` is `Free`). Give the copy the same
  file without that ending. Changing only `DefaultMoveState` doesn't help.
- The name shown is the text `<actor>_Name` in `ActorMsg/Npc`, and needs `HasSpeakerName` in `GameActorInfo`.
- Not every body has a run clip. A character with no walk clip stays put.
- Some walkers don't answer the talk button while they walk a path.

## Bosses and special cases

**Checked:**

- `EnemyCommonParam` has a class. 13 enemies are `Boss` and ten share another value: Big Octo, Flare Dancer, the Gerudo Thieves, Nabooru, miniboss
  Lizalfos, and Meg with her double. Dark Link has the value of a normal enemy.
- Bosses use their own brain options (`DungeonBossCommon`), have no drops, and are set to always respawn. So something else, most likely a story flag, keeps a beaten boss away (guess).
- Most bosses ignore death by falling into a pit. Most enemies don't.
- A boss's room, intro, defeat scene, heart container and blue warp are separate entries in the dungeon's map and event files.

From others:

- **The room asks the quest.** Boss rooms read and set their own dungeon's quest steps. When ootrr moved Barinade behind the Deku Tree's
  door, the fight pushed Jabu-Jabu's quest forward and Ruto was gone. They gave moved bosses their own flags (author).
- **Three randomizers move the doors, not the bosses.** With ootrr, OOTRR and zootr-nx, a boss door leads to another dungeon's boss room.
- **Bosses spawned on their own are untested.** ootrr marks every one that way. A roaming Volvagia is a separate option, and they call it unfinished.
- **Twinrova** is two actors sharing one health (`Enemy_KotakeKoumeBattleManager`), then a third. The stage's logic
  swaps them (sloperinaGZ, files).
- **Boss rush** (`Banc/DreamWorld`) has a start point for every boss, so it could be a quick place to test boss changes (guess).

## A new enemy or character as a changed copy

The game does this itself. `Enemy_Stalfos_Weak` is a Stalfos with its own model info, attack file and a few more, and `$parent` for the rest.
`Enemy_Keese_Truth` has a single file of its own. The White Wolfos is a bigger example, with its own weakness table, sounds and effects.

### The files

These are plain romfs files, the same for emulators, consoles and native ports.

| File | What to add |
|---|---|
| `Pack/Actor/<new>.pack.zs` | Everything in the old pack, plus `Actor/<new>.engine__actor__ActorParam.bgyml` with the old one as `$parent`, plus a new file for each setting you change |
| `RSDB/ActorInfo.Product.111.rstbl.byml.zs` | A copy of the old row with the new name |
| `RSDB/GameActorInfo.Product.111.rstbl.byml.zs` | The same |
| `RSDB/Tag.Product.111.rstbl.byml.zs` | The old one's tags, if it has a row there |
| `System/Resource/ResourceSizeTable.Product.111…rsizetable.zs` | Entries for the pack and each new inner file, and bigger ones for the three tables |

Then place it in a map. Only if you want them:

- New sounds or effects: `SLink2` and `ELink2`. Without them the copy uses the old one's.
- Its own kill counter: `GameData/GameDataList`. Without it the copy counts as the old enemy.
- A name or Navi hint: `ActorMsg` text. A museum entry: `Game/EnemyMuseumTable` and a `_Dictionary` pack.
- A new model: [models](assets-models.md#how-an-actor-finds-its-model-and-animations).

### Rules that are easy to get wrong

**Checked** in the game's tables:

- `ActorInfo` and `GameActorInfo` have the same 8,363 names in the same order, sorted. The new row has to be at the same place in both.
- `Tag` is a grid of bits, 4,349 actors by 167 tags. `RankTable` has to be made again: for each tag, a running count after every 32 actors.
- The size table is sorted by the name's CRC32. The pack's entry is its unpacked size, rounded up to 32, plus 312. That fits all 341 enemy packs.
- The name must not exist yet. Longshot allows at most 63 letters, digits and `_`.

Items have [an extra rule](items-and-quests.md#with-plain-files-emulators-and-consoles) about where new names sort. ootrr adds enemies in the middle of `ActorInfo` and reports no trouble.

### What we proved with a script

We made a Stalfos with 36 health and 1.5 times the size in a scratch folder, never in the game:

- four small new files, so 194 files in the pack became 198;
- a row in each table, and five new size table entries;
- read back, every other row is unchanged, the rank rule gives the game's own numbers, and the pack holds what we put in.

**Not proven:** that the game loads ours. ootrr has 37 enemies made this way and calls 31 of them working (author, in game). It writes the
same files into an ordinary mod folder, and its guide is for an emulator (Lichii). We found no report from a console.

This repo has no tool for this yet. `tools/zsmod.py` edits a pack but doesn't add files, and `tools/rstb_set.py` only raises entries that exist.
Longshot does the same from a few lines of script (`actor({ from: … })`).

**Two mods that each add an enemy both replace the same four tables**, so they have to be merged.

## Open questions, most useful first

1. Does a copied enemy work on a console? On an emulator it does, says ootrr.
2. When a settings file sits in many packs, which copy does the game read?
3. Is `MaxLife` read from the pack or from `GameActorInfo`?
4. Can a placed enemy use `Scale`? Only two museum Peahats have it.
5. Does `IsIntendedForEventAppear` alone keep a moved miniboss asleep?
6. What does it take for a character to walk after Link? `IsChase` is the lead.

## Useful game tests

One change each:

1. **Health.** Stalfos `MaxLife` 18 → 1 in its pack only. Does it die in one hit?
2. **Shared file.** Change the weakness table in the Gibdo's pack only. Do ReDeads change too?
3. **Swap.** Change one Wolfos's `Gyaml` to `Enemy_Stalfos`. Does it appear and fight?
4. **Copy.** Place a copied Stalfos, built as above. Does the area load, and is it bigger and tougher?
5. **Anchor.** Move Mido's `AnchorAction1` by 3 m. Does he stand there?
6. **Chase.** Give a Kokiri child the chase step of `Npc_Hylia_065_Child`. Does the child run after Link?

## Sources

Read on 22 December 2026. Most are GPL: facts can be used, their code can't be copied into this repo.

| Project | Licence | Read at | Used for |
|---|---|---|---|
| [ootrando/ootrr](https://github.com/ootrando/ootrr): `data/enemy_kinds.json`, `randomizer/core/src/custom_enemies/`, `boss_shuffle/`, `difficulty/` | GPL-3.0 | `ac51690` | what works alone, copies, bosses |
| [TurtIeSocks/zootr-nx](https://github.com/TurtIeSocks/zootr-nx): `crates/zootr/src/enemies/` | GPL-3.0 | `288a260` | swapping |
| [daurosk/oot-remake-multiplayer](https://github.com/daurosk/oot-remake-multiplayer) (Squadala): `docs/enemy-forms.md`, `docs/spawns.md`, `docs/dungeons-boss.md` | GPL-3.0 | `b07b700` | verbs, steering enemies, boss rooms |
| [ItZPomme/OOTRR](https://github.com/ItZPomme/OOTRR): `docs/GAME_KNOWLEDGE.md` | MIT | `a6e1aeb` | table order |
| [Longshot](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding): `content.md`, `actors.md` | GPL-3.0-or-later | 22 December | characters, schedules, copies |
| sloperinaGZ, `FINDINGS.md` 9.36, 9.37, 9.53 | see [our summary](sloperina-findings.md) | 22 December | guards, targeting, Twinrova |
| [OoT26-docs](https://github.com/tustin2121/OoT26-docs): boss AI, stun times | none shown: link only | `17d1a77` | [Twinrova's phases](https://github.com/tustin2121/OoT26-docs/blob/master/docs/info/mechanics/boss-ai.mdx) |
