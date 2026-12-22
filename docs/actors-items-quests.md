# Actors, items and quests: what other projects found

Collected on 22 December 2026 from public repositories, for anyone starting on enemies, characters, items or
quests. All of it is for game 1.1.1 (`E0F3CCFA`). sloperinaGZ's findings on the same subjects have
[their own page](sloperina-findings.md#new-up-to-0020-read-22-december-2026).

How to read it:

- **Checked here** means we compared it with our own dump: the place in `main`, the file list, or a name's hash.
  **None of this page was tried in the game by us.**
- **Author: in game** and **author: files** are what the author says they did. **Guess** is a guess.
- Addresses are `main+offset`; add `0x80020000` for this repo's form.
- Most of these projects are GPL-3.0 and this repo is MIT. Facts can be used; their code can't be copied into a mod here.

Sources:

| Short name | Project | Licence | Read at |
|---|---|---|---|
| Squadala | [daurosk/oot-remake-multiplayer](https://github.com/daurosk/oot-remake-multiplayer), `docs/` | GPL-3.0 | `b07b700` |
| OOTRR | [ItZPomme/OOTRR](https://github.com/ItZPomme/OOTRR), `docs/GAME_KNOWLEDGE.md` | MIT | `a6e1aeb` |
| ootrr | [ootrando/ootrr](https://github.com/ootrando/ootrr), `data/` | GPL-3.0 | `ac51690` |
| zootr-nx | [TurtIeSocks/zootr-nx](https://github.com/TurtIeSocks/zootr-nx) | GPL-3.0 | `288a260` |
| Longshot | [docs/modding](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding) | GPL-3.0-or-later | 22 December |

## Finding actors in memory

From Squadala's `docs/objects.md`. The author says the list, the life chain and the hash were read in a running game.

| What | Where | Checked here |
|---|---|---|
| Actor manager | `*(main+0x4E91888)` | sloperinaGZ and Longshot use the same slot |
| List of every live actor | `[[main+0x4E91888]+0x118]+0x670`: a ring of nodes `{next, previous, owner}`, count at `+0x10` | no |
| An actor's own node | `actor+0x538`. A few entries aren't actors: skip a node that isn't its owner's `+0x538` | no |
| Name | `char *` at `actor+0x260` | no; sloperinaGZ says the same |
| Component table | `actor+0x270` | no; sloperinaGZ says the same |
| Life, maximum life | s32 at `[[[actor+0x270]+0x2B8]+0x1C10]+8` and the same through `+0x1C18`. Four per heart for Link | no |
| Placement hash (which placed object it is) | u64 at `[actor+0x3D8]+0x88`; all ones for an actor made at run time | no; sloperinaGZ says the same |

- The list changes while you read it from another thread. They throw a walk away when its length isn't the count.
- `main+0x49D8C0` applies damage each frame. It is `SetActorLife` in our [address map](address-map.md).
- Writing life directly holds, and writing 0 runs the game's own death with its drop (author: in game, a ReDead).

## Enemies

Health, weaknesses, drops, characters, bosses and adding your own: [Enemies and characters](enemies-characters.md).

**How an enemy thinks** (Squadala, author: files). It has two parts. A brain
(`<Enemy>.brain.root.ainb`) picks a phase: fight, wait, go home. A scheduler (`BSA/SchedulerParam/<Enemy>`) turns
the phase into a container, whose AI asks for **action verbs**: the moves.

- Every actor shares one list of 282 verbs. Their names are in a pointer table at `main+0x4B4ABC8`. **Checked here:**
  read from our dump, entry 0 is `None`, 1 `Walk`, 4 `Run`, 40 `Wait`, 84 `Swim`, 95 `Appear`, 96 `Disappear`,
  112 `BasicAttack`, 134 `InterruptSmallHit`, 141 `InterruptDie`, 234 `Crawl`, and 281 is the last.
- A move is asked for through `main+0xC08F0`. Checked here only that a function starts there and is called from 9 places.
  Squadala drives enemies with it from a controller.

**The enemy museum.** `Enemy_*_Dictionary` actors are posed copies for the in-game enemy book. They have no fight in
them, so leave them out of any list of enemies to spawn. Squadala counts 113; our file list has 104
packs whose names end in `_Dictionary`, so the count depends on how you search.

**Swapping one enemy for another** (zootr-nx, `crates/zootr/src/enemies/shuffle.rs`): change only the placed actor's
`Gyaml` in the map file and keep its `Hash`, links and parameters. Doors and chests that wait for that enemy's death
still work, because they look at the hash. Only swap within the same habitat: ground and air mix, walls and
water stay apart. It keeps some kinds as they are where a check or a script depends on them (the Gerudo thieves, the
Big Poe, Business Scrubs, the Skull Kid).

**Data to look things up in**, instead of measuring it again:

- zootr-nx `crates/zootr-logic/data/actors/enemies.toml`: what hurts each kind, with evidence, and `guess = true` where
  it's a guess. Example: a Beamos dies to explosives, the Hammer or its own reflected laser.
- ootrr `data/enemy_kinds.json`: size, room it needs, floor / wall / water, whether it works when spawned alone, its drop table.
  `enemy_placements.json` and `enemy_fight_cards.json` go with it.
- [OoT26-docs](https://github.com/tustin2121/OoT26-docs): health of 141 actors, damage tables, boss AI (no licence shown: link only).

**Placed characters of your own** (Longshot's `actors.md` and `content.md`, author's claims). A new actor is a renamed copy
of an existing pack. Things that went wrong for them:

- A copied character with `DefaultMoveState: "Free"` falls through the floor.
- The name shown when you target one is the text `<actor>_Name` in `ActorMsg/Npc.msbt`.
- Characters load within 180 of Link and run within 80.

## Chests

From OOTRR; author: in game, on Longshot, unless marked.

- **What a chest gives** is `Dynamic.Drop__DropActor` in its map entry. Any item works in any chest.
- **"If Link already has it, give something else"** needs the chest type `Obj_TBox_A_06`. Set `Drop__CheckActor` (what to
  look for) and `Drop__DropActor_Substitute` (what to give then). A plain `Obj_TBox_A_01` with the same fields ignores them.
- **Ice traps** are a chest type of their own, `Obj_TBox_A_04`. It can't hold an item. There are six in the game (author:
  files). Child Link can't be frozen, because `Player_Child` has `IsEnableFrozen` set to false (author: files); the trap
  only hurts him.
- **Open or closed** is saved through the GameData struct `IsTreasureBoxOpen`, one member per chest. The member's key is the
  murmur3 hash of the chest's `Hash` written as a decimal number. A new chest without a member closes again when the area reloads.
- Checked here: packs for `Obj_TBox_A_01` to `_04`, `_06` and `Obj_TBox_GlassTruth_A_01` are in our file list. There is no `_05`.

## Items and the save

GameData names, from Squadala's `docs/items.md`. The key is the murmur3 hash (seed 0) of the name. **Checked here:** nine
of their hashes, marked with a star, come out the same when we hash the name. What the values do is their claim.

| What | Name | Notes |
|---|---|---|
| Item owned, or how many | `PouchData.<item>.StockNum` | Int. Heart pieces: `PouchData.Obj_Heart_Piece.StockNum` (`0x51EC97B3`) * |
| Ever picked up | `IsGet.<item>` | Bool. Songs have only this, no pouch entry: `IsGet.Item_Melody_StormSong` (`0x2B39DD4F`) * |
| Rupees | `PlayerStatus.CurrentRupee` (`0xA77921D7`) * | Int |
| Life, maximum life | `PlayerStatus.Life` (`0x31AB5580`) *, `.MaxLife` (`0xFBE01DA1`) * | Int, quarter hearts |
| Maximum magic | `PlayerStatus.MPMax` (`0x12D63A97`) * | Int |
| Strength | `PlayerStatus.LiftGrade` (`0x59979321`) * | None / Low / Middle / High |
| Diving depth | `PlayerStatus.DiveDepth` (`0x61466C21`) * | Float |
| Sword in hand | `PlayerStatus.EquipWeapon` (`0xA95A3521`) * | an actor's name |
| Dungeon items | `DungeonInfo.<dungeon>.IsGetMap`, `.IsGetCompass`, `.IsGetBossKey`, `.SmallKeyNum` | |

Traps for anyone giving items (OOTRR, author: in game):

- **Strength needs two writes.** Adding only the gauntlet or bracelet to the pouch gives one that lifts nothing; `LiftGrade`
  has to change too.
- Better items aren't replaced by worse ones, **except the ocarina**: getting the Fairy Ocarina replaces the Ocarina of Time.
- The pouch is a few frames late. A script that asks "does Link have it?" right after giving it gets the old answer; they wait three frames.
- Giving a bow or slingshot through the wrong get-item step froze Link or closed the game. Copy a script that already gives that item.
- A GameData entry's `DefaultValue` only counts for a new save.

## Quests

- **Setting a quest's step by writing the save isn't enough.** The game keeps every quest's stage in `ChallengeMgr`, and characters'
  schedules ask that. sloperinaGZ found the function that sets it: [details](sloperina-findings.md#quests-and-events).
- **Flags by script:** our [event flow page](event-flow.md) has 2,422 flags with the scripts that use them. ootrr's `data/flag_names.tsv` has
  about 4,000 names, and its DevTools show who reads and writes each one. We haven't compared the two lists.
- **A new conversation or quest needs new files**: an event flow, its text, and rows in the tables that name them. Longshot has an open
  pull request that builds these from plain data ([3794](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3794)).
- Working mods to learn from: Majora's Mask's side quest and Side Quest Log, both in the [community list](community.md#enemies-characters-items-and-quests).
