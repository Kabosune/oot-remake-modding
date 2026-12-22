# Items and quests: how they work and how to change them

How items, shops, chests, drops, quests and the save fit together, what you can change or add today, and what nobody knows yet.
Researched on 22 December 2026 for game version 1.1.1. **No game test was run for this page.**

Each finding has a label:

- **Checked**: we read it in the game's files (a full extracted 1.1.1 romfs, `main`, and real 1.1.1 saves). That shows what the files say, not what happens in the game.
- **Claimed**: the linked author says so. "In game" means they say they saw it. We didn't try it. Each claim has one source unless two are named.
- **Guess**: our own reading, not confirmed.

Covered elsewhere, so only linked: [actors, chests and save names from other projects](actors-items-quests.md),
[text, icons and conversations](assets-audio-text-ui.md), [models](assets-models.md), [event scripts](event-flow.md),
[damage and healing numbers](tuning.md), [packs, tables and the size table](romfs.md), [`ChallengeMgr` and starting events](sloperina-findings.md#quests-and-events).

## In short

| You want to | Today | With plain files | How sure |
|---|---|---|---|
| Change what a chest gives | yes | one field in the map file | claimed, in game |
| Change a price, a shop's stock or a carry limit | yes | the item's or shopkeeper's pack, and often one table row | fields checked, effect not |
| Change damage | yes | `AttackParam` in the attacker's pack; swords probably by a table field | fields checked, sword part a guess |
| Give or take an item in a script | yes | copy a script that already does it | claimed, in game |
| Give an item from code | yes | needs a module (`PouchAddContent`) | claimed, in game |
| Add an item as a changed copy | yes | 1 pack, 3 table rows, texts, icon, save fields | claimed, in game, for pickups and chest items |
| Give a new item its own new use | not from files | needs code | guess |
| Change a quest | yes | its event script and its `Challenge` row | files checked |
| Add a side quest | should work | about 8 files ([outline](#a-new-side-quest-the-smallest-version)) | outline from checked files, never run by us |

## Giving and taking items

### What an item needs besides its pouch entry

Every item has a row in `RSDB/PouchActorInfo` (395 rows, **checked**). Owning it is spread over several save fields:

| Item | Also needs | How sure |
|---|---|---|
| Any item | `PouchData.<item>.StockNum` and `IsGet.<item>`. 104 of the 395 rows have the first, 193 the second | fields checked; "needs both to show" claimed by sloperinaGZ |
| Bow, slingshot | the small quiver or bullet bag | claimed, in game: OOTRR |
| Bombs | a bomb bag. Adding bombs without one gives the bag (`SmallBagActor` in the row) | field checked; effect claimed, in game: OOTRR |
| Bombs, to hold them | strength: with `PlayerStatus.LiftGrade` at None a pulled bomb vanishes after 0.1 s | claimed: Squadala; OOTRR also asks for the Goron Bracelet |
| Bracelet, gauntlets | `PlayerStatus.LiftGrade` | claimed by two: OOTRR, Squadala |
| Bigger bags, quivers, wallets | the upgrade item itself, not only the number. The bag in use is the text field `CurrentExpansionActor_<kind>` | claimed by two: OOTRR, sloperinaGZ |
| Ocarina | to be equipped as well (`PlayerStatus.EquipOcarina`) | claimed: sloperinaGZ |
| Bottles | go in one of five slots, `BottleInfo.Bottle<A to E>` | claimed: Squadala |
| Maps, compasses, keys | `DungeonInfo.<dungeon>.*`. Adding them to the pouch does nothing | claimed: sloperinaGZ |

**One item can have two names (checked).** The table row and the stored name can differ. `Item_Mask_Bunny`'s row in `ActorInfo` says
`ActorName: Armor_Child_Mask_Bunny`, and there is no `PouchData.Item_Mask_Bunny`. The same goes for the gauntlets, boots and Lens of Truth
(`Item_GlassTruth` is `Armor_GlassTruth`). Look up `ActorInfo` before asking the save about an item.

### From an event script

This is the safest way, because the game's own scripts do it. What `GetPouchContent.bfevfl` does (**checked**):

1. `EventTriggerSetForGetWindow`
2. `OpenGetWindow`
3. open the rupee display if needed
4. `PouchSystemActor.EventTriggerAddOrRemovePouchContent` with `Actor`, `Num` 1 and `IsGetEvent`

- **To give an item**, call an entry the game already uses. `NpcCommon:NpcCommon_HandOver_NpcToPlayer_NoDisplay` (30 uses, item in `ReveiveItem`,
  the game's spelling) and `GetPouchContent:GetPouchContentByActorName` (32 uses) both take the item's name.
- **To take one**, use the same action with `Num: -1`. The eye drops are taken this way in `Dm_DeathMtTrail_0050` (**checked**). No script in the game takes
  more than one at a time, so for three, repeat the action.
- **Special cases have their own entries** (**checked**): bottles, the Longshot and the Iron Boots among them. Bottle contents use `EventTriggerPushToEmptyBottle` and
  `EventTriggerRemoveFromSpecificBottle`.
- **To ask** if Link has something: `EventQueryIsExistInPouch` (155 uses). Answer 0 means yes, 1 means no (claimed: OOTRR).
- **To ask how many**: `EventQueryIsGameDataInt` on `PouchData.<item>.StockNum`, as `Dm_SY_Get` does for Skulltula tokens. Three answers: 0 less, 1 equal, 2 more
  (the name and the three answers are **checked**, their meaning is our reading of the Poe buyer's script).
- **Rupees and hearts**: `EventTriggerIncreaseRupee`, `EventTriggerHealLife`, `EventTriggerHealLifeMax`.

### From code

| Function | Address | Notes |
|---|---|---|
| `PouchAddContent` | `0x8112d570` | adds an item. A negative count does nothing (claimed: sloperinaGZ) |
| `PouchGetContentNum` | `0x805b63e0` | how many Link has |
| remove | `0x833c4fa0` | claimed: sloperinaGZ. Checked here only that a function starts there |
| `PouchEquip` | `0x80a9acd0` | equips by name; tested in the game by us for [Equip Anything](../mods/equip-anything/README.md) |

The ones with a name are in [our symbol pack](../symbols/e0f3ccfa.toml). sloperinaGZ's ocarina, screen refresh and "put the gear on again" calls are in its
[findings](https://github.com/PracticeROM/sloperina). Text fields such as `EquipOcarina` have to go through the game's own
write queue (claimed: Squadala). On Longshot, `longshot/items` has grant, remove and set equipment, so no address is needed.

### What freezes or closes the game

All claimed by OOTRR, in game on Longshot:

- **Missing text.** An item without `<item>_GetMessage` or `<item>_GetCaption` blocks the game when it is picked up.
- **Calling `GetPouchContent` from the ground-pickup script** crashes. Doing only the add step with the bow froze Link. Doing the steps above in order worked.
- **An ocarina as the gift of a cutscene** crashed, because that scene looks for a held item that isn't there.
- **Asking too early.** Right after giving an item, the script still gets the old answer. They wait three frames.
- **A shopkeeper linked to an item that doesn't exist** crashes when you talk.
- **More than 38 different drops on one map** overflow a preload list. The table tag `skipDropPreLoad` avoids it.

## Changing items

Every field below is **checked** to exist with these values. We haven't seen the changes in the game. [`tools/zsmod.py`](romfs.md#changing-values-toolszsmodpy) changes numbers
in packs and tables. `<item>` is the actor's name, and packs are `Pack/Actor/<item>.pack.zs`.

| Change | File and field | Example |
|---|---|---|
| Damage of a thrown or shot thing | its pack, `GameBalance/AttackParam/*`: `BaseAttackPower` × `DamageMultiplier` per attack | Boomerang 1, bomb 2 |
| Damage of a sword or bow | `RSDB/PouchActorInfo`: `EquipmentPerformance` (**guess** that this is the damage) | Kokiri 1, Master 2, Biggoron 4, broken 1; slingshot 1, bow 2 |
| Extra damage of a move | `Player_Adult` and `Player_Child` packs, `AttackParam/Player`: `DamageMultiplier` | jump attack and full spin attack 2.0 |
| What hurts an enemy, and its life | its pack, `Life/DamageParameters` (`DamageRates`) and `Life/LifeParameters` (`MaxLife`) | Stalchild 2 life |
| Ammo limit | the bag's pack, `GameParameter/ExpansionMaxNumActor`: `MaxNum`, **and** `PouchActorInfo`: `AfterExpansionMaxNum` | bombs 20 / 30 / 40, quivers 30 / 40 / 50, wallets 200 / 500 / 1,000 |
| Limit without a bag | `PouchActorInfo`: `FixedMaxNum` | magic beans 10 |
| Price | the item's pack, `GameParameter/PriceParam`: `BuyingPrice`, **and** `PouchActorInfo`: `BuyingPrice` | `Shop_BombBundle_01` 35 |
| How many a bundle gives | `PouchActorInfo`: `BundleActor`, `BundleActorNum` | |
| Healing and magic | `PouchActorInfo`: `HitPointRecover`, `MPRecover`, `MPMax` | Din's Fire sets magic to 24 |
| Shop stock | the shopkeeper's pack, `Component/ShopParam`: `GoodsList` | Kokiri shop has 8 goods |
| Boomerang range and speed | its pack, `GameParameter/Boomerang` | |

- **Limits and prices are stored twice.** The pack and the table agree for all 17 limits. Prices agree too, except that the masks' packs say 0 and their
  table rows have none. We don't know which copy the game reads, so change both.
- **The numbers behind swords are a guess**, but a good one: Link's `AttackParam` has a base of 0, so the weapon's strength has to come from somewhere else. The Hard Mode mod's
  reforged sword hits for 6 instead of 4, which fits Biggoron's 4 ([page](https://gamebanana.com/mods/742264)).

**Shops.** A `GoodsList` entry has `Actor`, `StockNum` (-1 is endless) and, for some, `Release` with the flag that unlocks it (**checked**). Claimed by OOTRR, in game:

- A new item must be in `GoodsList` **and** linked to the shopkeeper in the map.
- Never add `Release` to an entry that has none: endless loading or a crash.
- `StockNum` 1 didn't stop repeat sales. They use a "sold" flag of their own.
- A price offset can make the price go below zero.

**Chests.** The item is `Drop__DropActor` on the chest in the map file. We counted 203 chests with that field across all maps (**checked**). The "if Link
already has it" version is only on 8 chests, all `Obj_TBox_A_06`, which matches OOTRR's claim that other chests ignore it. Details: [chests](actors-items-quests.md#chests).

**Enemy and pot drops (checked).** An enemy's pack has `Component/DropParam`, which names a `Drop/DropTable`, which names `Drop/DropSubTable` files. A sub-table lists
`DropActorName`, `DropProbability` and `DropCreateCount`. The Stalchild's low table is 10 / 10 / 80, with 80 for a green rupee. To change a single placed pot or enemy instead,
set `Drop__DropActor` or `Drop__DropTable` on it in the map file.

## Adding an item as a changed copy

The trick everyone uses is to copy an item that already does nearly what you want, under a new name.

### With plain files (emulators and consoles)

| # | File | What to add |
|---|---|---|
| 1 | `Pack/Actor/<new>.pack.zs` | the copied pack, with the item's own files and the references to them renamed. The Boomerang's has 14 files |
| 2 | `RSDB/ActorInfo` | a copy of the row: model, animation, memory size (`InstanceHeapSize`) |
| 3 | `RSDB/GameActorInfo` | a copy of the row |
| 4 | `RSDB/PouchActorInfo` | a copy of the row with your price, limits and `AssignableItem` |
| 5 | `RSDB/Tag` | a copy of the actor's tags. It is a bit table, not rows, so it needs a tool of its own |
| 6 | `Mals/<language>`: `ActorMsg/PouchContent.msbt` | `<new>_Name`, `_Caption`, `_GetMessage`, `_GetCaption`, and `_ShopCaption` if sold. Do it in all 16 languages |
| 7 | `UI/Tex/Icon/<new>` and `UI/Tex/IconSh/<new>_Sh` | the icon and its shadow |
| 8 | `UI/Pouch/PouchTable` | the item on a menu button, if it should be in the pause menu. Most items also have a `Pouch_<item>` pack, the menu's 3D model |
| 9 | `GameData/GameDataList` | `IsGet.<new>`, `HavePlayedGetEvent.<new>`, `PouchData.<new>` and `PouchData.<new>.StockNum`, if the game has to remember it. Read [saves](#saves) first |
| 10 | `System/Resource/ResourceSizeTable` | a row for every new or grown file |

Then put it in the world: a chest, a shop or a script. That makes about ten files, most of which other mods change too.

**Checked:** all 395 items have rows in the three RSDB tables, which are sorted by name. The Boomerang has all four texts and both icons. The
save fields follow the pattern in row 9, which was built from the game's items. Which rows are really required is mostly claimed.

Traps (claimed by OOTRR, in game unless noted):

- **New `PouchActorInfo` names must sort after `Weapon_Sword_Master`**, the last row. Otherwise the menu showed an Ice Arrow under the bow that Link didn't have.
  The table is sorted by name, so start yours with something like `ZZ_`, as they do.
- **A copy without its tags** can misbehave. Their copied shopkeeper fell through the floor.
- **A copied event script** needs the name inside it changed too, or the chest never opens.
- **A file that outgrows its size row** can crash. Ours crashed at startup when `PouchTable` grew by 424 bytes ([details](../mods/equip-anything/README.md)).

They have made renamed chest items and ground items this way, in game. For a simple pickup they copy `Obj_Heart_Container`.

### What Longshot adds

- `content.item({ from, name, icon, slot, pouch, rows, params })` makes rows 1 to 8 on the player's PC, so nothing from the game is shipped and mods don't overwrite each other's tables
  ([docs](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding/content.md#items)).
- It is marked preview. No game run has shown a new item in a menu slot with its icon, and it can't yet add the saved `IsGet` flag for a new item (claimed: Longshot).
- An open change, [3934](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3934), works on items too. It wasn't merged on 22 December.

The finished files are ordinary romfs files, so nothing in rows 1 to 10 should need Longshot itself (**guess**). Only its scripts do.

## Equipment, C-buttons and the item wheel

**The menu's list (checked).** `UI/Pouch/PouchTable` has the pages `ItemArray` (24 buttons), `EquipmentArray` (15), `CollectArray` (14), and small ones for ocarinas, medals and stones.
A button names its place in the layout (`BtnName`) and its items: `ActorShort`, the menu model `PouchActorShort`, `IsUsableChild` and `IsUsableAdult`. Several
items can share a button, as the Biggoron, giant and broken swords do. A new button also needs a new place in the menu layout.

**What a button holds (checked).** An item goes on a C-button if its row has `AssignableItem` (143 rows do). That is one value from a fixed list of 55: `Bow`, `Boomerang`,
`BottleA` to `BottleE`, `HoverBoot`, `Amiibo` and so on. The save keeps the choice in four fields with that same list. Two are saved and named: `PlayerStatus.AssignableItem.Child` (`0xA0029837`)
and `.Adult` (`0xBC32CE24`); the names are from Squadala.

So the button stores **a kind of item, not the item itself**. A new item has to share a kind the game has. A new Boomerang copy with kind `Boomerang` would
then compete with the real one for the same button (**guess**).

**Using it.** Pressing the button makes Link's AI act on the kind. The script commands `QueryGetSelectedAssignableItem` (`0x82a3d940`), `QueryPlayerGetSelectedItem` (`0x82ae3fa0`) and
`OneShotPlayerSetSelectedItem` (`0x82930d60`) are in our [command table](script-commands.md).

**The wheel** is the screen `ShortCut_00`. It keeps its own copy of the buttons while open and writes it back when it closes, so a mod that changes buttons
at that moment loses its change (claimed: sloperinaGZ). [Item Wheel & C-button Items](https://gamebanana.com/mods/752827) already changes this with code. It
keeps its choices in a small file beside the save, which leaves the save untouched.

**Ways to a new use**, easiest first (all **guesses**, nobody has shown them on an emulator):

1. Give a copy an existing kind and change its numbers: a stronger boomerang, a faster hookshot. No code.
2. Swap what it shoots: `ShootableActor` in the `PouchActorInfo` row (arrows name `NormalArrow`, the slingshot `Item_DekuSeed`). No code.
3. Hook the read of the selected item in a module, and when it is yours, do your own thing and tell the game "nothing selected".
   `QueryGetSelectedAssignableItem` is the first place to look. We haven't traced who calls it.

## Quests

### The parts

| Part | Where | What it does |
|---|---|---|
| The quest | `RSDB/Challenge`, 45 rows | name, list of `Steps`, who asks (`RequestActor`), where, category |
| Its stage | GameData Enum `Step_<quest>` | `NotReady`, each step, `Complete`. Saved |
| Its conditions | GameData BoolExp `<quest>_IsAfter_<step>_Exp`, `<quest>_IsCompleted_Exp` | ready-made yes / no answers for maps, schedules and scripts |
| Story flags | GameData Bool | things that happened: [list](event-flow.md) |
| Scripts | `Event/EventFlow/*.bfevfl` | talk, choices, rewards, and moving the stage on |
| Who is where | `Component/AIScheduleParam` | a character's day, and which event starts when you talk or come near |
| The link between them | `RSDB/EventSetting` and `RSDB/GameAnalyzedEventInfo` | event name to script file and entry |

**Checked:**

- All 45 quests have a `Step_` field, and its values are exactly `NotReady`, the quest's steps, `Complete`.
- Scripts move a quest with `ChallengeSystemActor.EventExecuteProgressChallengeStep` (287 uses: `ChallengeName`, `StepName`) and back with
  `EventExecuteRollbackChallengeStep` (39).
- A step can name `Participants`: a character and the schedule they follow during that step. This is how people move around for a quest.
- 168 rows of `EventSetting` have names made of numbers. They are `<quest>_<step>_<actor>_...`, each the murmur3 hash of the name: what happens when you
  talk to that person, or come near, during that step. Four more look the same but match no quest.
- Quests hidden from the Adventure Log have `IsListAdventureLog: false`. The other 21 have a text file `ChallengeMsg/Info_<quest>`, except `SageOfLight`.

**"After" probably means past that step.** OOTRR saw `DoorOfTime_IsAfter_Step01_Exp` answer no while the quest was at `Step01`. The files agree: six quests have an
`_IsAfter_NotReady_Exp`, which would always be yes otherwise. Test before you rely on it.

**Writing `Step_<quest>` in the save isn't enough.** People don't move, because `ChallengeMgr` keeps its own copy ([details](sloperina-findings.md#quests-and-events)). Use the script action.

### Changing a quest

- **Reward, or what it asks for:** its script. Look for the give action and the query before it.
- **Order or skipping:** move or add the progress action. Check who else reads the quest's conditions first: a skipped step can leave a person missing.
- **Where people stand:** the schedule named by the step, or its `ConditionFlag`.
- **What opens in the world:** the BoolExp the map's logic reads.

Changing a step's name means changing it in the table, the `Step_` values, the conditions and every script. Leave names alone.

### A new side quest, the smallest version

The simplest quest in the game is the Poe buyer, `SubEvent_GhostShop`. Its name is in only three files: its script, `GetPouchContent`, and `RSDB/Challenge`. Beyond
that it has GameData fields and one text file (**checked**). It has two steps, `Ready` and `Playing`, no `Participants`, and isn't in the Adventure Log.

What it does (**checked**): you talk to the buyer, the script adds 100 points to a saved number, moves the quest to its next step, compares the number, and gives a bottle
at 500 points and a gold rupee at 1,000.

**Worked outline: "Bring the shopkeeper three Deku Nuts, get a piece of heart".** This is a plan from the files, not a tested mod. Names starting with `KW_` are ours.

| # | File | What |
|---|---|---|
| 1 | `RSDB/Challenge` | copy the `SubEvent_GhostShop` row as `KW_NutFavour`; steps `Ready` and `Playing`; change `RequestActor` and `RequestLocation`; keep `IsListAdventureLog: false` |
| 2 | `GameData/GameDataList` | Enum `Step_KW_NutFavour` (`NotReady`, `Ready`, `Playing`, `Complete`), saved, copied from the Poe buyer's. BoolExp `KW_NutFavour_IsCompleted_Exp` only if something needs it. New saved fields also need [the save sizes raised](#saves) |
| 3 | `Event/EventFlow/KW_NutFavour.bfevfl` | the script below, copied from a small talk script, with its inner name changed |
| 4 | `Mals/<language>`: `EventFlowMsg/KW_NutFavour.msbt` | its lines, in every language |
| 5 | `RSDB/EventSetting` | row `KW_NutFavour_D_T`: `FlowchartFileName`, `EntryPointName: Talk`, the rest copied from the Poe buyer's row |
| 6 | `RSDB/GameAnalyzedEventInfo` | a row with the same name, and `SubFlowList` naming every script yours calls |
| 7 | the person's `AIScheduleParam` | the `OnPlayerTalk` entry's `EventName` becomes `KW_NutFavour_D_T` |
| 8 | the size table | rows for the new and grown files |

The script's entry `Talk`:

1. Is `Step_KW_NutFavour` already `Complete` (`EventQueryIsGameDataEnum`)? Say thanks and end.
2. Is it `NotReady`? Ask the favour, progress to `Ready`, end.
3. Does Link have three nuts (`EventQueryIsGameDataInt` on `PouchData.Item_DekuNut.StockNum`)? If not, remind him and end.
4. Take them: `EventTriggerAddOrRemovePouchContent`, `Item_DekuNut`, `Num: -1`, three times.
5. Progress to `Complete`, **then** give the reward through a hand-over entry, so the quest can't pay twice.

To go smaller, leave out file 1 and use one saved flag instead of the Enum. The game then doesn't track a quest, but a one-time favour doesn't need it.
A person who already has a quest talk may ignore the schedule's entry, because of the numbered rows above (**guess**), so choose someone plain.

**With Longshot** you can write the script and tables as patches instead. Open changes [3938](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3938) (quests),
[3939](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3939) (quest log), [3893](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3893) (campaigns) and
[3794](https://git.magicbean.dev/MagicBeanDev/Longshot/pulls/3794) (conversations) would make this much shorter. None was merged on 22 December.

**Shown to work by others:** [Majora's Mask](https://gamebanana.com/mods/740716) by Lunixx adds a mask and a side quest and runs on emulators (claimed). Its installer merges the
same kinds of file as above. [Biggoron's Forge Quest](https://gamebanana.com/mods/742264) by timeskip5 does a quest with flags.

## Saves

**How `progress.sav` is built (checked on real 1.1.1 saves).** A header, then pairs of `(name hash, value)` grouped by type, then a block for texts and lists. The pairs hold every
saved field in `GameDataList`. A list at the end holds the 64-bit keys that are switched on, which
remember placed things such as a heart taken (list checked on six saves; the meaning is Longshot's). Nothing in it says which mod wrote what.

| A mod that | Adds to the save | After removing it |
|---|---|---|
| changes numbers, prices, drops, shops | nothing | back to normal (**guess**) |
| changes what a chest gives | nothing new; Link keeps the item | fine if the item is the game's own (**guess**) |
| adds a saved flag, number or quest | 8 bytes for each field | the game should skip names it doesn't know (**guess**, see below) |
| adds an item Link can own or equip | the fields above, and maybe the item's **name** in `PlayerStatus.Equip...` | the riskiest: the save can name an item that no longer exists. Nobody has reported what happens |
| adds a map | the place Link saved in | see [custom maps](custom-maps.md) |

**Adding saved fields.** The two sources sound as if they disagree, but they fit together:

- Longshot refuses any new saved flag except the 64-bit kind, because the others move the save's offsets and need a fix-up.
- OOTRR adds normal saved flags and does that fix-up. For each field it adds 8 to `SaveDataOffsetPos`, `SaveDataSize`, `AllDataSaveOffset` and `AllDataSaveSize` in the list's `MetaData`.
  An old save then gets the default value for the new field (claimed; their flags are used in game).
- The 1.1.1 update itself added about 1,100 fields to old saves ([game versions](game-versions.md)), so the game can take a save with fewer fields than its list. That doesn't show the reverse.

**Staying safe:**

1. Copy the whole save folder before trying a mod that adds items, quests or flags.
2. Start your field names with your mod's name, never reuse a game flag, and never rename one after release.
3. Before removing a mod that adds equipment, take it off, take it off the C-buttons, and save away from the mod's own places.
4. If you can, keep your data outside the save: a small file of your own, as the item wheel mod does, or KaeGae's settings for simple switches.
5. Don't hand out items by default value. A default only counts for a new save (claimed: OOTRR).

**Tool note.** `GameDataList` is big-endian. [`tools/zstool.py`](../tools/zstool.py) reads it, `tools/byml.py` refuses it, so our tools can't write it yet.

## Our flag list and ootrr's

We compared [`story-flags.tsv`](data/story-flags.tsv) with ootrr's [`data/flag_names.tsv`](https://github.com/ootrando/ootrr/blob/main/data/flag_names.tsv) (GPL-3.0, so linked and not copied).
All of this is **checked**, by hashing every name (murmur3, seed 0) and looking it up in the 1.1.1 `GameDataList`.

| | Ours | ootrr's |
|---|---|---|
| Names | 2,422 | 4,061 |
| Hash to a real field | 2,399 | 4,061, all with the right type |
| Not a field | 23: placeholders that scripts fill in, such as `GameDataName` | 0 |

- **Overlap: none.** Ours are the names written out in event scripts. Theirs are names that can't be read directly and were worked out from hashes. The lists complete each other.
- All 4,061 names are new to us. The biggest groups are dungeon room steps (2,913), opened chests (206), automatic logic flags (153), killed Gold Skulltulas (100) and events already played (86).
- Together they name 6,460 of the 26,654 fields. Of the rest, 11,657 are 64-bit keys that never had a readable name in the list.
- Our other pages say 2,423 names. That counted the header line.

## Open questions, most useful first

1. **What happens when a save names an item the game doesn't have?** It decides how safe every new-item mod is.
2. **Which copy does the game read, pack or table,** for prices and limits?
3. **Does a new side quest made only of files run on an emulator?** Majora's Mask suggests yes.
4. **Is `EquipmentPerformance` the sword's damage?**
5. Where does Link's code turn the selected kind into an action, and can one hook there add a new one?
6. Does the game skip unknown names in the save's pairs, or refuse the save?
7. What are the four numbered event rows that match no quest?
8. 1.0.0 and 1.1.2 or later: nothing here was checked there.

## Useful game tests

One change each, on a copied save. Not run.

1. **Sword damage.** `EquipmentPerformance` of the Kokiri Sword from 1 to 4. Count the hits on a Stalchild (2 life) and on something tougher.
2. **Price copy.** Change a shop item's price in the table only, then in the pack only. Which one does the shop show?
3. **Limit copy.** The same with the small bomb bag: 20 to 35.
4. **Drop.** Swap the Stalchild's green rupee for a blue one. Kill ten.
5. **Two-line quest.** Change only the Poe buyer's first reward. Does the emulator run a changed script?
6. **New saved flag.** Add one Bool with the sizes raised, load an old save, save, remove the mod, load again.
7. **New item, then remove the mod.** Do test 6 with a copied tunic or shield that Link is wearing.

## Sources

All seen on 22 December 2026. Only facts were taken, no code.

| Source | Licence | Read at |
|---|---|---|
| [ItZPomme/OOTRR](https://github.com/ItZPomme/OOTRR), `docs/GAME_KNOWLEDGE.md` and its save code | MIT | `a6e1aeb` |
| [ootrando/ootrr](https://github.com/ootrando/ootrr), `data/flag_names.tsv` | GPL-3.0 | `ac51690` |
| [PracticeROM/sloperina](https://github.com/PracticeROM/sloperina), findings | GPL-3.0 | `0459b7a` |
| Squadala: [daurosk/oot-remake-multiplayer](https://github.com/daurosk/oot-remake-multiplayer), `docs/items.md` | GPL-3.0 | `b07b700` |
| [Longshot's modding docs](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/modding) and the open changes linked above | GPL-3.0-or-later | `90d2936` |
| [Majora's Mask](https://gamebanana.com/mods/740716) 1.0.2 by Lunixx, [Biggoron's Forge Quest](https://gamebanana.com/mods/742264) 1.4.0 by timeskip5, [Item Wheel & C-button Items](https://gamebanana.com/mods/752827) 1.3 by PossibleYam | see each page | mod pages only |

Also worth a look: [Bank](https://gamebanana.com/mods/756154) by jeremysolo and a_cow_says, [Business Scrubs Sell Magic Beans](https://gamebanana.com/mods/746427) by Zelding37,
[Wind Gear](https://gamebanana.com/mods/742970) by saityro (a fourth tunic and a third pair of boots), [Side Quest Log](https://github.com/fdelaesp/longshot-side-quest-log) by fdelaesp (MIT)
and [Clawshot](https://github.com/hiKareeem/Clawshot) by hiKareeem (MIT).

Written by KaboWabo/Kabosune (me :3) with AI assistance (Claude Opus 5.6).
