# Address map (main, build E0F3CCFA)

Base `0x80020000`. `main offset = address - 0x80020000`, `IPS offset = main offset + 0x100`.
Machine-readable copy: [`symbols/e0f3ccfa.ld`](../symbols/e0f3ccfa.ld).

"Source" says where a finding comes from. **Hookshot** means it's used in
[Hookshot](https://github.com/NotRexed/Hookshot)'s `host/` or `nx2/oot_patches.py` (and works there).
**Disasm** means it was read from the disassembly here. **Untested** means nobody has confirmed it
in game yet.

## Segments

| | Range (module offset) | Notes |
|---|---|---|
| .text | `0x0000000..0x3C461D0` | zero padding to `0x3C47000` is executable: the shared code cave |
| .rodata | `0x3C47000..0x484C080` | |
| .data | `0x484D000..0x4D46B80` | |
| .bss | `0x4D46B80..0x4EA0000` | nothing in the game references past `0x4E9A4C8` |

## Functions

| Address | What | Source |
|---|---|---|
| `f_804e48c0` | Builds a camera view's matrix from its eye / target / up. `x0` = camera, `[x0+0x18]` = view (kept in `x20`). | Hookshot, Disasm |
| `0x804e5068` | Inside `f_804e48c0`, first instruction after the matrix is stored (also the join point when eye == target). Hook site for First Person. | Hookshot, Disasm |
| `f_82c415e0` | Movement update for a physics actor, `x0` = actor (kept in `x19`). Runs for Link every frame. | Hookshot, Disasm |
| `0x82c41720` | Inside `f_82c415e0`, after the early setup, on every path. Hook site for First Person. | Disasm |
| `0x82c415e0` | `f_82c415e0`'s first instruction (`pacibsp`). Arguments `x0..x3`, `x0` = actor. Hook site for FPV Drone's carry, which calls `f_806d2530` from here. | Disasm |
| `f_806d2530` | Physics controller `ChangePosition(controller, float pos[4])` (vtable slot `+0xe8` of `0x84c54f10`; the 4th float is 0). Controller = `[[[[[actor+0x270]+80]+32]+16]+8]`, the chain `OneShotPhysicsCctChangePosition` follows. Hookshot's flight cheat and FPV Drone's carry call it to move Link. | Hookshot |
| `f_804bd8c0` | Writes an actor's life (hearts) with a compare-and-swap. | Hookshot |
| `f_80857620` | `holder(actor)` = `[[[[actor+0x270]+0x50]+0x20]+0x10]`, no null checks. | Disasm, tested |
| `f_806188c0` | Finds a component of `holder` by type; with Link's holder it returns the ragdoll component. | Disasm, tested |
| `f_83238d30` | Starts a ragdoll: `(ragdoll, request)`; see [ragdoll-and-animation.md](ragdoll-and-animation.md). | Disasm, tested |
| `f_83239090` | Ends it: `(ragdoll, {actor, 0})`. | Disasm, tested |
| `f_83237d70` | Hands the controller's velocity to every ragdoll body (shows where the bodies are). | Disasm |
| `f_8014dbe0` | Sets a physics body's linear velocity `(body, f32[3], 0)`. | Disasm, tested |
| `f_80142750` | Reads it `(body, f32 out[3], 1)`. | Disasm |
| `f_802222a0` | Plays an AS command from a request (faces, voices, animations). | Disasm |
| `f_80aed6d0` | Index of a partial slot by name (`actor, &name`). | Disasm, tested |
| `f_80b1e140` | Steps a text pane's letter animation (text speed). | Hookshot |
| `f_828d4a70` | `OneShotAddOrRemovePouchContent`: add / remove an inventory item by actor name. | Hookshot |
| `f_831f3200` | Dynamic resolution apply block. | Hookshot |
| `f_804d6db0` | Is the actor child Link? `(actor)` → bool. Fast path `[[actor+0x270]+0x358]+0x1c5d` (bit 8 valid, bit 0 child), else GameData. Used by `QueryPlayerIsChild`. | Disasm |
| `f_80853d60` | Script command → the actor it runs on: `[[[cmd+8]+8]+0x1f0]`. | Disasm |
| `0x82959ea0` | `OneShotSetModelVisible` execute (vtable `0x84a548d0` slot 39): `model = [[actor+0x270]+0x260]`, writes the visible byte `+0xe5`, sets bit `0x800` of `+0x120`. | Disasm |
| `0x82be6cd0` | Debug printer for why an actor isn't drawn: flags `[[actor+0x380]+8]` bit 8 Demo, 9 TL(SelectiveFC), 10 Model, 11 Event, 12 ActorVisibleOffByEvent, 23 ModelAlphaLink. | Disasm |
| `f_834893d0` | The game's controller polling, once per frame. For each Npad id (players `0..count-1`, then handheld `0x20`) it calls `GetNpadStyleSet`, then `GetNpadStates(buf, 16, &id)` for each style present (bit 0 FullKey, 1 Handheld, 2 JoyDual, 3 JoyLeft, 4 JoyRight; bits 12–14 also go to JoyDual / Left / Right). `buf` is the start of a per-controller record, `0xec0` bytes apart; 16 states × `0x28` end at `+0x280`. Each `GetNpadStates` stub has this as its only caller. | Disasm |
| `0x804e506c` | Inside `f_804e48c0`, the instruction after First Person's site: `cbz x8, 0x804e5b78`. The matrix is final and not read yet. Hook site for FPV Drone. | Disasm |
| `f_8112d570` | Adds a content (an item, ammo, rupees and so on) to the pouch. Every item the player gets passes through this function. `x0` = pouch manager, `x1` = holder of the content's actor name, `x2` = category, `w3` = count, `w4` = acquire type. The function starts with `pacibsp`, so an inline hook goes at entry + 4. Also in [sloperina-findings](sloperina-findings.md). | Disasm, in game |
| `f_805b63e0` | Returns how many of a content the pouch holds, by the content's actor name. | Disasm, in game |
| `f_805aed10` | Finds a content's pouch info by its actor name. | Disasm, in game |
| `f_8015fdd0` | Converts a pouch category name to its number: `bool (u32* out, const char** name)`. | Disasm, in game |
| `f_80c8f620` | Pushes a picked-up item's content into the pouch. | Disasm, in game |
| `f_82eaa1e0` | Handles an item pickup. The function fills the get event request with `bl f_810040f0`. | Disasm, in game |
| `f_80bf1c00` | Reads a placed actor's drop parameters (`Drop__DropActor`). Chests read their contents from these parameters. | Disasm, in game |
| `f_82b00750` | `QuerySetGetEventRequestArg(node, request)`. The treasure-box node calls this function at `0x82b010a0`. | Disasm, in game |
| `f_81248840` | Processes an EventFlow flowchart context: runs its actions, queries and subflows. | Disasm, in game |
| `f_8124a0a0` | Builds an EventFlow context. The function marks the entries a flowchart reaches and binds the actions and queries of those entries. | Disasm, in game |
| `f_8124abe0` | Marks the entries reachable from one EventFlow entry: `bool (err*, flowcharts*, bitsets*, u32 flowchart, u64 entry)`. | Disasm, in game |
| `f_80d5c9a0` | Adds an action handler to an EventFlow binding, by the action's name. | Disasm, in game |
| `f_8124b4a0` | Adds a query handler to an EventFlow binding, by the query's name. | Disasm, in game |
| `f_80c1ba50` | Loads a Banc (an area's placements). The function calls the placement parser `f_83b12ea0`. | Disasm, in game |
| `f_80a8c460` | Sets a talk window's message from a message file and label. After the lookup, the window holds a pointer to the raw message (MSBT tags included) at `+0x318` and the message length in bytes (s32) at `+0x320`. Replacing both changes the text the window shows. | Disasm, in game |
| `f_832a3160` | Adds small keys: `(dungeon manager, int count)`. | Disasm, in game |
| `f_832a30e0` | Sets the boss key: `(dungeon manager, bool)`. | Disasm, in game |
| `f_832a2fe0` | Sets the map: `(dungeon manager, bool)`. | Disasm, in game |
| `f_832a3060` | Sets the compass: `(dungeon manager, bool)`. | Disasm, in game |
| `f_804029e0` | Evaluates a GameData BoolExp (a condition expression). | Disasm, in game |
| `f_804248f0` | Compares the order of two enum values for the BoolExp evaluators. The result is +1 for before, 0 for equal and -1 for after. | Disasm, in game |
| `f_80bb88d0` | Checks whether a shop's goods slot is sold out: `(owner link, index, ...)`. | Disasm |
| `f_809d3eb0` | Finds a GameData struct: `(manager, Key* out, u32 struct hash)`. | Disasm, in game |
| `f_80199f70` | Gets a GameData bool: `(manager, bool* out, Key*, u32 member hash)`. | Disasm, in game |
| `f_8019b3b0` | Gets a GameData int: `(manager, int* out, Key*, u32 member hash)`. | Disasm, in game |
| `f_8019bf90` | Gets a GameData enum: `(manager, u32* out, Key*, u32 member hash)`. | Disasm, in game |
| `f_80628a10` | Sets a GameData bool: `(manager, bool value, Key*, u32 member hash)`. | Disasm, in game |
| `f_809d39e0` | Sets a GameData int: `(manager, int value, Key*, u32 member hash)`. | Disasm, in game |
| `f_806a2b20` | Sets a GameData bool by its hash: `(manager, bool value, u32 hash)`. Use it for bools outside structs. | Disasm, in game |
| `f_80400980` | Sets a GameData enum by its hash: `(manager, u32 value, u32 hash)`. | Disasm, in game |
| `f_80d99f10` | Constructs an EventRequest. | Disasm, in game |
| `f_80d9a820` | Requests an event: `bool (EventMgr*, EventRequest*)`. | Disasm, in game |
| `f_80964e70` | Sets an actor's position: `(Actor*, const float pos[3], bool)`. | Disasm |
| `f_80c8fd60` | Sets an actor's transform: `(Actor*, const float mtx[12], bool)`. | Disasm |
| `f_83b6ea90` | Runs one frame of the game framework (slot 28 of the vtable at `0x84c83f80`). The function runs the frame-rate controller, then the frame's calc and draw. A hook here gets a callback every frame. | Disasm, in game |
| `f_806d78c0` | `ExecutePlayerMove::enter` (slot 10 of `0x849e5440`): sets movement flags `0x40100` in `[player+0xe50]`, `0x100000` in `[player+0x28]`, and `0x8000` in `[player+0xe54]`. | Gemini (Disasm) |
| `f_80954390` | `ExecutePlayerMove::update` (slot 11 of `0x849e5440`): processes stick magnitude (`[player+0xa0]`, deadzone `0.05f`), forced-walk clamp (`0.80f` when `[player+0xe41] & 0x10`), uphill slope speed factor (`0x80954f50`, `[0.65..1.0]`), and dispatches `MoveSpeed` to the AS blackboard. | Gemini (Disasm) |
| `f_80958e80` | `ExecutePlayerMove::exit` (slot 12 of `0x849e5440`): resets `SpeedScale` (`+0x1dc`) to `1.0f` and `SubSpeed` (`+0x1e0`) to `0.0f`. | Gemini (Disasm) |
| `f_80953c30` | Computes and applies Link's ground velocity: reads motion base speed (`vtable+0x138`), looks up `PlayerGameParam` (hash `0x6b7e094a`), calls `getGroundSpeedScale` (`f_80953d80`), multiplies `base_speed * GroundSpeedScale`, and calls `SetLinearVelocity` (`vtable+0x148`). | Gemini (Disasm) |
| `f_80953d80` | `PlayerGameParam::getGroundSpeedScale(param)` → `float*` (`+0x2a0`, override flag byte `+0x561`). | Gemini (Disasm) |
| `f_80ea8c10` | `PlayerGameParam::getHoverBootsMoveSpeed(param)` → `float*` (`+0x310`, override flag byte `+0x626`). | Gemini (Disasm) |
| `f_80e3f0a0` | `PlayerGameParam::getJumpGravityScale(param)` → `float*` (`+0x330`, override flag byte `+0x562`). | Gemini (Disasm) |
| `f_80e47200` | `PlayerGameParam::getJumpHeight(param)` → `float*` (`+0x334`, override flag byte `+0x563`). | Gemini (Disasm) |
| `f_80e46ca0` | `PlayerGameParam::getRollingMaxSpeed(param)` → `float*` (`+0x3e8`, override flag byte `+0x609`). | Gemini (Disasm) |
| `f_80e3f540` | `PlayerGameParam::getRollingMaxSpeedHeavy(param)` → `float*` (`+0x3ec`, override flag byte `+0x60a`). | Gemini (Disasm) |
| `f_80e47d60` | `PlayerGameParam::getSwimDashSpeedMps(param)` → `float*` (`+0x4c4`, override flag byte `+0x5be`). | Gemini (Disasm) |
| `f_80b4af20` | `SceneMgr_GetCurrentScene(SceneMgr*)` → `Scene*` (`[mgr+0x1f0]`). | Gemini (Disasm) |
| `f_8007fd90` | `SceneMgr_GetComponentByIndex(SceneMgr*, u32 index)` → `void*` (`[[[mgr+0x1f0]+0x58] + index*8]`, bounds-checked against `[scene+0x50]`). | Gemini (Disasm) |
| `f_80b4afc0` | `Scene_GetDungeonMgr(Scene*)` → `DungeonMgr*` (scene component index 31, `[scene+0x58]+0xf8`). | Gemini (Disasm) |
| `f_828347e0` | `SceneMgr_GetWarpMgr(SceneMgr*)` → `WarpMgr*` (scene component index 22, `[scene+0x58]+0xb0`). | Gemini (Disasm) |
| `f_832d0540` | `WarpMgr_ForbidSet(WarpMgr*)`: increments `forbidWarpCount` (`[warpMgr+0xac]`). | Gemini (Disasm) |
| `f_832d0570` | `WarpMgr_CancelForbidSet(WarpMgr*)`: decrements `forbidWarpCount` (`[warpMgr+0xac]`). | Gemini (Disasm) |
| `f_832d0c70` | `WarpMgr_CanUseFaroreWind(WarpMgr*)` → `bool`. | Gemini (Disasm) |
| `f_806aac40` | `SceneMgr_GetOcarinaMgr(SceneMgr*)` → `OcarinaMgr*` (scene component index 32, `[scene+0x58]+0x100`). | Gemini (Disasm) |
| `f_80bebf30` | `SceneMgr_GetTimerMgr(SceneMgr*)` → `TimerMgr*` (scene component index 19, `[scene+0x58]+0x98`). | Gemini (Disasm) |
| `f_80b4b7b0` | `Scene_GetAutoPlacementMgr(Scene*, 35)` → `AutoPlacementMgr*` (scene component index 35, `[scene+0x58]+0x118`). | Gemini (Disasm) |
| `f_828d7ba0` | `AutoPlacementMgr_RequestDisappearAll(AutoPlacementMgr*)`: purges dynamically spawned field actors. | Gemini (Disasm) |
| `f_828d7e20` | `AutoPlacementMgr_RequestSunSongNight(AutoPlacementMgr*)`: triggers nocturnal spawn table transition. | Gemini (Disasm) |
| `f_834722d0` | `WorldMgr::setTime(WorldMgr*, ...)`: sets time of day and triggers timeline transitions. | Gemini (Disasm) |
| `f_83474fb0` | `WorldMgr::setWeather(WorldMgr*, const char* name, u32 weatherId)`: sets weather (`0`=Clear, `1`=Cloudy, `2`=Rain, `3`=HeavyRain, `4`=SpecialFog). | Gemini (Disasm) |
| `f_81216060` | `WorldMgr::switchTimeMgr(WorldMgr*, u32 index)`: switches `[worldMgr+0x578]` between `timeMgrs[0..3]` (`+0x558..+0x570`). | Gemini (Disasm) |
| `f_802c8de0` | `TimeMgr::getCurrentTime(TimeMgr*)` (slot 6 of `0x84c123a0`): returns `u32` seconds (`0..86400`) from `TimeData` (`+0x28`, or `+0x58` during timeline transition). | Gemini (Disasm) |
| `f_8006cd50` | `TimeMgr::isPaused(TimeMgr*)` (slot 7 of `0x84c123a0`): returns `[[timeMgr+0xd48]+0x40] != 0`. | Gemini (Disasm) |
| `f_83443fa0` | `TimeMgr::isOnDayChange(TimeMgr*)` (slot 8 of `0x84c123a0`): returns `[[timeMgr+0xd48]+0x38] != 0`. | Gemini (Disasm) |
| `f_83444070` | `TimeMgr::getTimeSpeed(TimeMgr*)` (slot 27 of `0x84c123a0`): returns `f32` `[timeMgr+0x6c0]`. | Gemini (Disasm) |
| `f_803d9650` | `TimeMgr::getWeather(TimeMgr*)` (slot 30 of `0x84c123a0`): returns active weather enum `0..4`. | Gemini (Disasm) |
| `f_809d5f90` | `SceneMgr_GetStaticCompoundBodyMgr(SceneMgr*)` → `StaticCompoundBodyMgr*` (scene component index 10, `[scene+0x58]+0x50`). | Gemini (Disasm) |
| `f_80715ae0` | `StaticCompoundBodyMgr::update` (slot 6 of `0x84bc1fe8`): per-frame 8×8 grid streaming update based on camera/player position. | Gemini (Disasm) |
| `f_807131f0` | `StaticCompoundBodyMgr::loadBphsc`: loads `.bphsc` static compound physics body resources. | Gemini (Disasm) |
| `f_83b12ea0` | `BancLoad_ParsePlacedActor(PlacedActorInfo* out_0x78, BymlNode* actorNode)`: parses `Translate`, `Rotate`, `Scale`, `Gyaml`, `Name`, `Hash`, `SRTHash`, `GroupGUID`, `Dynamic`, `Phive`, and `Bakeable` from `.bcett.byml`. | Gemini (Disasm) |
| `f_80964e50` | `Actor_GetPlayerComponent(Actor*)` → `PlayerComponent*` (`[[actor+0x270]+0x358]`, component slot 107). | Gemini (Disasm) |
| `f_80853d70` | `Actor_GetEquipmentPlayerComponent(Actor*)` → `EquipmentPlayerComponent*` (`[[actor+0x270]+0x1f8]`, component slot 63). | Gemini (Disasm) |
| `f_804d7b10` | `PlayerComponent::getCurrentMP(PlayerComponent*)` → `s32` (`[playerComp+0x1bbc]`). | Gemini (Disasm) |
| `f_827b88b0` | `ExecutePlayerBootsChange::enter`: writes equipped boots (`0`=Kokiri, `1`=Heavy, `2`=Hover) to `[playerComp+0x7e8]` and updates physics flags at `[playerComp+0xe4c]`. | Gemini (Disasm) |
| `f_80f401b0` | `PouchMgr::SyncEquipment(PouchMgr*, bool isOnlyPouchPlayer)`: reads equipped items from `GameDataMgr` and calls `EquipmentMgr::CreateOrApplySlot` (`f_82e16c80`). | Gemini (Disasm) |
| `f_82e16c80` | `EquipmentMgr::CreateOrApplySlot(ctx, u32 slotIndex, ...)`: spawns/attaches equipment actor for slot (`0`=Weapon, `6`=Shield, `7`=Armor, `8`=Boots, `16`=Ocarina). | Gemini (Disasm) |
| `f_832b7bd8` | `OcarinaMgr::CheckMelodies(OcarinaMgr*, ...)`: matches played note buffer (`+0x158`) against `MelodyScoreBook` (`[[0x84e8c7a8]+0x20]`) and Scarecrow's Song (`+0x478`). | Gemini (Disasm) |
| `f_832b86a0` | `MelodyScore::MatchNotes(MelodyScore*, const u32* notes, u32 count)` → `bool`. | Gemini (Disasm) |
| `f_832b8c90` | `OcarinaMgr::IsPlayedNote(OcarinaMgr*, s32 expectedNote)` → `bool` (compares `[ocarinaMgr+0x23c]`). | Gemini (Disasm) |
| `f_832b8d00` | `OcarinaMgr::SaveScarecrowSong(OcarinaMgr*)`: copies 8 notes (`32` bytes) into `[ocarinaMgr+0x478]`. | Gemini (Disasm) |
| `f_833767f0` | `BgmMgr::RequestBgmChange(BgmMgr*, const char* bgmName, float fadeSec, float delaySec, bool)`: requests BGM track playback on `*0x84dfa6b0`. | Gemini (Disasm) |
| `f_83376650` | `BgmMgr::StopBgm(BgmMgr*, const char* bgmName, float fadeSec, bool)`: stops BGM track. | Gemini (Disasm) |
| `f_80b35440` | `AreaBgmMgr::RequestAreaBgm(AreaBgmMgr*, u32 mode)`: switches area BGM on `*0x84df39e8`. | Gemini (Disasm) |
| `f_80392a70` | `ActorPlacementMgr::RequestSpawn(ActorPlacementMgr*, const char** ppActorName, ActorSpawnParam* param_0xA0, ActorSpawnRequest** ppOutReq, u32 flags, ...)`: issues a runtime dynamic actor spawn request (`"Pack/Actor/" + name + ".pack"`). | Gemini (Disasm) |
| `f_8038fbd0` | `ActorSpawnRequest::Finalize(ActorSpawnRequest* req, u32 activateFlag, void* unk)` → `Actor*`: when `req->status == 3`, locks `[actorMgr+0x3c8]` and `[req+0x10]`, activates `[req+0x08]`, and returns the live `Actor*`. | Gemini (Disasm) |
| `f_80857240` | `UIScreenMgr::GetScreenByHash(UIScreenMgr*, u32 screenNameHash)` → `UIScreen*`: looks up screen index in `[uiMgr+0x48]` and returns `[[uiMgr+0x10] + index*8]` (e.g. `0x5c7f1c3c` = `PlayerStatus_00`, `0xf91df64d` = `MessageDialog_00`). | Gemini (Disasm) |
| `f_80a97e70` | `UIPlayerStatusScreen::SetProModeVisibility(UIPlayerStatusScreen*, bool isVisible)`: updates GameData bool `0xf685e8e0` and fades HUD subpanes (`+0x318..+0x338`). | Gemini (Disasm) |
| `f_80a97ff0` | `UIPlayerStatusScreen::RefreshContents(UIScreen*)` (vtable slot 98 `+0x310`): forces immediate HUD element refresh. | Gemini (Disasm) |
| `f_80a8c460` | `MessageDialogScreen::SetMessage(MessageDialogScreen*, const char* fileName, const char* labelName)`: loads MSBT entry via `f_80a8b060` into `[screen+0x318]` (length at `+0x320`). | Gemini (Disasm) |
| `f_834071f0` | `MessageDialogScreen::ClearMessage(MessageDialogScreen*)`: clears `[screen+0x318]` and `[screen+0x320]`. | Gemini (Disasm) |
| `f_802f2b70` | `eui::Anim::getCurrentFrame(anim)` → `f32` (`[anim+0x18]`). | Gemini (Disasm) |
| `f_802f1340` | `eui::Anim::getMaxFrame(anim)` → `u32` (`[[anim]+0x28]`). | Gemini (Disasm) |
| `f_802f2d90` | `eui::Anim::setFrame(anim, f32 frame)`: seeks animation frame directly (seeking `[dialog+0x2b8]` to `maxFrame` completes typewriter text instantly). | Gemini (Disasm) |
| `f_802ee030` | `eui::Anim::play(anim, bool isLoop, f32 speed)`: sets playback speed at `[anim+0x10]` and starts animation. | Gemini (Disasm) |
| `f_802f8ac0` | `eui::Pane::setAlpha(pane, f32 alpha)`: writes float alpha to `[pane+0x74]`. | Gemini (Disasm) |
| `f_83561fc0` | `Camera::update(Camera*)`: updates camera view, calls `Projection::extractCameraParameters` (`f_80f905a0`), converts `Fovy` from radians to degrees (`* 57.29578f`), and writes derived `Near`/`Far`/`Fovy`/`Aspect` into `[camera+0x1f0]`. | Gemini (Disasm) |
| `f_80f905a0` | `Projection::extractCameraParameters(proj, float* near, float* far, float* aspect, float* fovyRad, Vector2f* offset)`: queries vtable slots 4..7 (`+0x20..+0x38`) on `[camera+0x80]`. | Gemini (Disasm) |
| `f_82c44740` | `Actor_GetAttentionReceiverComponent(Actor*)` → `AttentionReceiverComponent*` (`[[actor+0x270]+0x158]`, component slot 43). | Gemini (Disasm) |
| `f_82de68e0` | `AttentionReceiverComponent::getLockOnTargetActorLink(rcv)`: extracts currently Z-targeted `Actor*` via `*(*[rcv+0x80] + 0x00) + 0x08` when `([rcv+0x108] & ~1) == 2`. | Gemini (Disasm) |
| `f_82c44760` | `Actor_GetAttentionSenderComponent(Actor*)` → `AttentionSenderComponent*` (`[[actor+0x270]+0x160]`, component slot 44). | Gemini (Disasm) |
| `f_80b52450` | `QueryAttentionSenderGetCheckIsLockedOn`: checks if an enemy's `AttentionSenderComponent` (`+0x134`) matches `[AttentionMgr+0xb70]->targetId`. | Gemini (Disasm) |
| `f_80aca2a0` | `EventEntry::UpdateAndCheckFinished(EventEntry*)` → `bool`: advances event execution and returns `true` (`1`) when the event is finished and should terminate (patching to `mov w0, #1; ret` aborts all events on frame 0!). | Gemini (Disasm, in game) |
| `f_83b5b8f0` | `engine::event::SkipSetting::getIsDisableSkipPtr(SkipSetting*)` → `bool*`: called by `EventFlowchart::start` (`0x80eac2d8`), `EventTimeline::start` (`0x83b5afd0`), and `EventMovie::start` (`0x83b5e8b0`) to set or clear `0x4000000` (Skip Enabled bit 26 of `[EventContext+0x3b8]`). NOPing `csel x8, xzr, x8, ne` at `0x80eac2e0`, `0x83b5afd8`, and `0x83b5e8b8` enables skipping any cutscene with `+`. | Gemini (Disasm) |
| `f_83c2ed60` | `engine::event::SkipSetting::isDisableSkip(SkipSetting*)` → `bool`: virtual getter returning `[setting+0x39] & 1` at `0x83c2eda0` (`and w0, w8, #1`; patch to `mov w0, wzr`). | Gemini (Disasm) |
| `f_83b5af30` | `EventEntry_ForceKill(EventEntry*)`: invokes `(*(entry->target + 0x220))->vtable[11]()` to immediately abort an active event. | Gemini (Disasm) |
| `f_80bc7880` | `SceneMgr_GetAutoSaveMgr(SceneMgr*)` → `AutoSaveMgr*` (scene component index 12, `[scene+0x58]+0x60`). | Gemini (Disasm) |
| `f_80bc7730` | `AutoSaveMgr::RequestSave(AutoSaveMgr*, u32 requestType, void* locationParam)`: triggers a save (`requestType = 6` for autosave, `1` for manual/transition save). | Gemini (Disasm) |
| `f_83297350` | `AutoSaveMgr::LoadTemporarySave(AutoSaveMgr*)`: sets `[[autoSaveMgr+0x140]+0x48] = 1` to reload temporary checkpoint state. | Gemini (Disasm) |
| `f_80facc10` | `AutoSaveMgr::IsReady(AutoSaveMgr*)` → `bool`: returns `true` when save/load operation is complete (`[[autoSaveMgr+0x130]+0x04] == 0`). | Gemini (Disasm) |
| `f_80853e00` | `Actor_GetLifeComponent(Actor*)` → `LifeComponent*` (`[[actor+0x270]+0x2b8]`, component slot 87, size `0x1d20`). | Gemini (Disasm) |
| `f_804bd8c0` | `LifeComponent::update(LifeComponent*)`: processes healing (`0x804bec80` `ldadd` on `[[lifeComp+0x1c10]+8]`), checks invincibility bit 8 of `[lifeComp+0x1d18]` at `0x804bdcc8`, subtracts accumulated damage at `0x804bdcdc` (`sub w12, w10, w9`), and commits via atomic `cas` at `0x804bdcf8`. | Gemini (Disasm) |
| `f_82e67f60` | `LifeComponent::setLife(LifeComponent*, const LifeData*)`: stages a pending HP change (`[lifeComp+0x2c..+0x3c]`). | Gemini (Disasm) |
| `f_808f75e0` | `LifeComponent::setInvincible(LifeComponent*, bool enable, const u32* tagPtr)`: increments/decrements invincibility ref count at `[lifeComp+0x1c70]`. | Gemini (Disasm) |
| `f_82833b30` | `ExecutePlayerUseNayruLove::enter`: sets `[playerComp+0xe38]` bit 2 (`0x04`) and initializes Nayru's Love timer (`[playerComp+0x1bc0] = 120` frames via `f_82ea1020`). | Gemini (Disasm) |
| `f_8281d450` | `ExecutePlayerReactionNayruLoveGuard::enter`: sets `[playerComp+0xe50]` bit 8 (`0x100`) and dispatches `"PlayerGuard"`, negating incoming damage before `LifeComponent`. | Gemini (Disasm) |
| `f_8102dcd0` | `Scene_GetOwnedHorseMgr(Scene*)` → `OwnedHorseMgr*` (scene component index 17, `[scene+0x58]+0x88`, size `0x7e8`). | Gemini (Disasm) |
| `f_80b5cc40` | `Scene_GetOwnedHorseMgrIfAllowed(Scene*)` → `OwnedHorseMgr*`: checks scene restriction bit 5 (`[scene+0x490] & 0x20`) at `0x80b5cc7c` (`tbnz w8, #5, #0x80b5ccd0`); NOPing `0x80b5cc7c` (IPS32 `0x0b3cd7c`) allows calling Epona in any area. | Gemini (Disasm) |
| `f_82c3d690` | `Actor_GetHorseComponent(Actor*)` → `HorseComponent*` (`[[actor+0x270]+0x2a0]`, component slot 84, size `0x178`). | Gemini (Disasm) |
| `f_82c3f6a0` | `Actor_GetQuadrupedComponent(Actor*)` → `QuadrupedComponent*` (`[[actor+0x270]+0x388]`, component slot 113, size `0x3a0`). | Gemini (Disasm) |
| `f_82e5d170` | `HorseComponent::RegisterToOwnedHorseMgr`: spawns `"Animal_Epona_Adult"` via `ActorPlacementMgr` (`*0x84eb1888`) and registers it with `OwnedHorseMgr` (`f_832bd990`). | Gemini (Disasm) |
| `f_832bf480` | `OwnedHorseMgr::NotifyEponaSongListeners(OwnedHorseMgr*)`: notifies registered Epona's Song listeners (`[mgr+0x2b0]`). | Gemini (Disasm) |
| `f_8305faa0` | `Hookshot::initShot`: computes max reach length (`[hookshot+0x6c]`) and max speed (`[hookshot+0x70]`) using `60.0f` multiplier at `0x830600c8` (`mov w8, #0x42700000`). | Gemini (Disasm) |
| `f_83062060` | `Hookshot::updateChainExtension`: advances `[hookshot+0x68]` chain length toward `[hookshot+0x6c]` using `HookshotChaseRateShootSpeed` (`f_82db9340`). | Gemini (Disasm) |
| `f_830650d0` | `Hookshot::evaluateHitType`: determines `HookshotHitType` (`[ctrl+0x6dc]`: `1`=Wood Surface, `2`=Damage, `3`=Climbable, `5`=Target Actor). Patching `0x83065198` (`tbnz w8, #6` → `b #0x830651d8`) and `0x83065178` (`b.ne` → `nop`) enables "Hookshot Anything". | Gemini (Disasm) |
| `f_80787630` | `NaviMgr::checkHintTrigger`: compares elapsed hint timer `[naviMgr+0x14100]` against the stage threshold table at `0x83f1fa64` (`[0, 30, 45, 90, 120, 120, 150, 210]` sec); patching `0x80787684` (`b.le` → `b #0x80787688`, IPS32 `0x0767784`) silences Navi's hint callouts. | Gemini (Disasm) |
| `f_808b2000` | `NpcFairyModule::update` (slot 18 of `0x84a05580`): fetches `FairyColor` (`1`=Red, `2`=Blue, `3`=Green, `4`=Yellow, `5`=Purple, `6`=White), writes `[module+0x84]` at `0x808b3b74`, and updates XLink property `0xa656dcda`. | Gemini (Disasm) |
| `f_804bd6b0` | `PlayerLifeRevivalCheck`: called on fatal damage (`0x804bed10`) to check if Link has a bottled fairy to trigger auto-revival. | Gemini (Disasm) |
| `f_833c81a0` | `PouchMgr::consumeFairyForRevival(PouchMgr*)`: scans bottle slots `0x0e..0x11` and `0x32` via `f_80424b80` for Item ID `9` (`Item_Bottle_Fairy`), replaces it with Empty Bottle (`1`) via `f_833c7280`, and sets `[pouchMgr+0x3b4d] = 1`. | Gemini (Disasm) |
| `f_80424b80` | `PouchMgr::getBottleItem(PouchMgr*, u32 slotIndex)` → `u32 itemId` (`1`=Empty Bottle, `9`=Fairy). | Gemini (Disasm) |
| `f_833c7280` | `PouchMgr::setBottleItem(PouchMgr*, u32 slotIndex, u32 itemId)`. | Gemini (Disasm) |
| `f_83a53a20` | `PlayerMgr::InitAge(PlayerMgr*, u32 isAdult)`: writes `[playerMgr+0x5c0] = isAdult` (`0`=Child, `1`=Adult) and configures Child vs. Adult Phive manifolds/controllers. | Gemini (Disasm) |
| `f_80964800` | `ActorPlacementMgr::ResolvePlayerActorName(PlacementContext*)`: resolves `"Player_Base"` to `"Player_Child"` (`0x83dad4ef`) or `"Player_Adult"` (`0x83cd5a40`) based on `[ctx+0x70]`. | Gemini (Disasm) |
| `f_80b4b860` | `SceneMgr::InitializeScene(SceneMgr*)`: queries GameData bool `Sequence_IsChildhood` (hash `0xcea220d3` at `0x80b4bc64`) and caches `isChildhood` at `[sceneMgr+0x80]`. | Gemini (Disasm) |
| `f_804d6db0` | `PlayerComponent::isChild(PlayerComponent*)` → `bool`: returns `[playerComp+0x1c5d] & 1`. | Gemini (Disasm) |
| `f_833c2500` | `PouchItemParam::loadByml`: deserializes item age-restriction fields `IsUsableAdult` (`[param+0x48]`, has-flag `+0x4b`, at `0x833c25f8`) and `IsUsableChild` (`[param+0x49]`, has-flag `+0x4c`, at `0x833c2658`). Patching `0x833c25f8` (`strb w21, [x20, #0x48]; strb w21, [x20, #0x4b]; nop`) and `0x833c2658` (`strb w21, [x20, #0x49]; strb w21, [x20, #0x4c]; nop`), plus `0x82e16918` (`nop`) and `0x82e16d94` (`b #0x82e16e88`), allows both Child and Adult Link to equip/use all items and equipment. | Gemini (Disasm) |
| `f_80a8ffd0` | `PouchItemParam::getIsUsableAdultPtr(PouchItemParam*)` → `bool*` (`&param->mIsUsableAdult` at `+0x48`). | Gemini (Disasm) |
| `f_80a92a80` | `PouchItemParam::getIsUsableChildPtr(PouchItemParam*)` → `bool*` (`&param->mIsUsableChild` at `+0x49`). | Gemini (Disasm) |
| `f_83403bc0` | `UIMapScreen::isWarpMelodyUsableAtCurrentEra`: checks whether map warp is usable at Link's current age; patching `0x83403bc0` (`mov w0, #1; ret`) allows map warping at any age. | Gemini (Disasm) |
| `f_82e054f0` | `Player::checkEnvironmentImmunity(Actor* player, u32 hazardId)` → `bool`: checks `[[[player+0x1b0]+0x4a8]+0x08]` (`hazardId 0`=Heat/Bit 0, `5`=Underwater Drowning/Bit 1, `12`=Freezing/Bit 2). Patching `0x82e054f0` to `mov w0, #1; ret` (IPS32 `0x02de55f0`) grants infinite underwater breath & heat immunity without tunics. | Gemini (Disasm) |
| `f_83044740` | `Player::getDiveDepth`: reads GameData `PlayerStatus` (`0x060890b0`) field `DiveDepth` (`0xcfc9e270`: `3.0f` default, `6.0f` Silver Scale, `9.0f` Golden Scale). | Gemini (Disasm) |
| `f_8282e760` | `ExecutePlayerSwimDive::update`: compares dive depth at `0x8282ea34` (`fcmp s0, s1; b.le #0x8282e964` at `0x8282ea38`); NOPing `0x8282ea38` (IPS32 `0x0280eb38`) uncaps dive depth. | Gemini (Disasm) |
| `f_82d2d680` | `Player::IsEquipIronBoots` → `bool`: returns `[playerComp+0x7f0] == 1`. | Gemini (Disasm) |
| `f_805c8a30` | `PouchActorInfo::loadIsUsableSelectItemInWater`: writes `u8 [itemRecord+0xf8]` at `0x805c8a50` (`cset w8, ne`); patching `0x805c8a50` to `mov w8, #1` (`28 00 80 52`, IPS32 `0x005a8b50`) enables using all items underwater with Iron Boots. | Gemini (Disasm) |
| `f_833c4fa0` | `POUCH_SUB_CONTENT(PouchMgr*, const SafeString& itemName, s32 amount)`: central consumable/ammo subtraction dispatcher called by Bow (`0x82e205b0`), Deku Stick (`0x82e19c70`), Deku Nut (`0x82e1cdb0`), Slingshot (`0x82e1ce38`), and Bomb/Bombchu (`0x832ceea0`). Patching `0x833c4fc8` (`mov w22, w2` → `mov w22, wzr` `F6 03 1F 2A`, IPS32 `0x033a50c8`) plus `0x82e1f710` (`sub w8, w8, #1` → `nop` `1F 20 03 D5`, IPS32 `0x02dff810`) grants universal Infinite Ammo & Consumables. | Gemini (Disasm, in game) |
| `f_80a876a0` | `PouchMgr::getWalletMaxRupees(PouchMgr*)` → `s32`: checks acquired wallet upgrades (`Item_Wallet_Small` `0x6e5bc9a0` = `99`, `Item_Wallet_Medium` `0x4b48913f` = `200`, `Item_Wallet_Large` `0x1af0f4da` = `500`). | Gemini (Disasm) |
| `f_8007ebe0` | `PouchMgr::updateRupeeCounter(PouchMgr*)`: drains atomic `[pouchMgr+0x3bd4]` (`pendingRupeeDelta`), clamps against `getWalletMaxRupees`, and updates `PlayerStatus.CurrentRupee` (`0xc995bbb8`). | Gemini (Disasm) |
| `f_82e1f2d0` | `Bow::consumeOnHandArrow`: decrements live quiver arrow counter at `0x82e1f710` (`sub w8, w8, #1`) before calling `POUCH_SUB_CONTENT` (`f_833c4fa0`). | Gemini (Disasm, in game) |
| `f_82a4bce0` | `QueryIsCompleteGoldToken::execute`: queries `PouchData.Item_Token_Gold.StockNum` (`0x04735978`) and checks `>= 100` (`cmp w8, #0x64` at `0x82a4bd84`). | Gemini (Disasm) |
| `f_82902040` | `OneShotGoldTokenDeadAfter::execute`: writes `"GoldTokenGmdHash"` (`0x83cebc86`) so collected Gold Skulltula tokens stay despawned. | Gemini (Disasm) |
| `f_80a8d9c0` | `PouchMgr::getHeartPieceNum(PouchMgr*)` → `s32`: calls `POUCH_GET_CONTENT_NUM` (`f_805b63e0`) for `Obj_Heart_Piece` and clamps to `0..3`. | Gemini (Disasm) |
| `f_833dbd80` | `HUD_RenderDoubleDefenseLoop`: loops over all 20 heart widgets (`f_833dcaa0`) to draw the white Double Defense outline (`PlayerStatus.IsDefenseUP` `0x56bbe07c`). | Gemini (Disasm) |
| `f_828f7e10` | `OneShotExchangeEnemyMuseumPouchAndState::execute`: backs up waking-world inventory and applies the Hall of Fallen Foes (`EnemyMuseum` / `BossRush`) preset (`IsContinuous`, `IsMQ`, `EnemyActor`, `IsChild`). | Gemini (Disasm) |
| `f_82943ef0` | `OneShotRestorePouchFromEnemyMuseum::execute`: calls `PouchMgr::restoreFromEnemyMuseum` (`f_833cb1a0`) on leaving the Dream World. | Gemini (Disasm) |
| `f_833cb1a0` | `PouchMgr::restoreFromEnemyMuseum(PouchMgr*)`: restores waking-world inventory after a Hall of Fallen Foes / Boss Rush rematch. | Gemini (Disasm) |
| `f_82938a70` | `OneShotRecordBestTimeForDreamWorld::execute`: records personal best rematch frame time (`BestTimeFrameGD`) for an individual Hall of Fallen Foes boss/enemy. | Gemini (Disasm) |
| `f_82951750` | `OneShotSetBestTimeInfoForBossRush::execute`: commits gauntlet completion time (`BossRush01`, `BossRush02`, `BossRushFull`) to GameData and `UIChallengeMenuScreen`. | Gemini (Disasm) |
| `f_82953f30` | `OneShotSetDreamWorldWarpPoint::execute`: configures bed warp anchors (`IsAccessFromBed`, `ChildBancWithBed`, `AdultBancWithBanc`) for entering/exiting the Hall of Fallen Foes. | Gemini (Disasm) |
| `f_80bb87a0` | `QueryShopItemIsSoldOut::execute`: combines `ShopIsSoldOut_Daily` (`f_80bb8410`), `ShopIsSoldOut_Tertiary` (`f_80bb8c20`), and `ShopIsSoldOut` (`f_80bb88d0`) at `0x80bb8844` (`orr w20, w8, w0`). Patching `0x80bb8844` (IPS32 `0x0b98944`) to `mov w20, wzr` (`F4 03 1F 2A`) makes shop items **Never Sold Out**. | Gemini (Disasm, in game) |
| `f_80bb8410` | `ShopIsSoldOut_Daily`: checks session/daily shop stock limits. | Gemini (Disasm) |
| `f_80a87540` | `Pouch_CanAffordRupees(PouchMgr*, s32 price, u32 mode)` → `bool`: compares wallet balance against `price`. Patching `0x80a87540` (IPS32 `0x0a67640`) to `mov w0, #1; ret` (`20 00 80 52 C0 03 5F D6`) allows buying any shop item with 0 Rupees. | Gemini (Disasm, in game) |
| `f_80596c60` | `PlayerCurrentRupeeChange`: modifies player rupee balance (`"PlayerCurrentRupeeChange(->%d)"` at `0x83dad326`). | Gemini (Disasm) |
| `f_805c7c60` | `PriceParam::load`: parses `BundleActorNum` (`+0xc4`), `BuyingPrice` (`+0xc8`), and `SellingPrice` (`+0xec`). | Gemini (Disasm) |
| `f_832d0260` | `TimerMgr::GetInstance()` → `TimerMgr*` (`*0x84e13918`, GOT `0x84ca0f60`). | Gemini (Disasm) |
| `f_832cdb40` | `TimerMgr::Update(TimerMgr*)`: main-loop frame timer step (`slot3` of `0x84bc2160`). | Gemini (Disasm) |
| `f_82ae4b60` | `QueryPlayerIsEquipSinkLure::execute`: checks whether Link is using the Sinking Lure (`Weapon_SinkingLure`) in the Fishing Pond. | Gemini (Disasm) |
| `f_80951ec0` | `ExecutePlayerChargeWait::update`: increments Spin Attack charge timer `[playerComp+0x178c]` toward `PlayerGameParam.ChargeTimeLevel2to3` (`+0x178`, default `90` frames). | Gemini (Disasm) |
| `f_827e6ac0` | `ExecutePlayerChargeAttack::enter`: unleashes level 1 (`"ChargeAttack"`) or level 2 Great Spin (`f_80993500`) attack. | Gemini (Disasm) |
| `f_83269290` | `WeaponTypeToString(u32 weaponType)` → `const char*`: maps `0`=`SwordKokiri`, `1`=`SwordMaster`, `2`=`SwordMasterTrue`, `3`=`SwordBigGoronGiant`, `4`=`SwordGiantBroken`, `5`=`DekuStick`, `6`=`Others` (`0x83f2cc68`). | Gemini (Disasm) |
| `f_828df0d0` | `OneShotChangeIsCauseDurabilityDamageOnTgHit::execute`: sets bit 7 of `[actor+0x28]` to decrement weapon durability (`Giant's Knife` `MaxLife: 8`, `Deku Stick` `MaxLife: 1`). | Gemini (Disasm) |
| `f_82a2d980` | `QueryGetDisableShieldDekuBurningFromGameBancParam::execute`: reads `GameBancParam.DisableShieldDekuBurning` (`+0x342`). | Gemini (Disasm) |

All ~5,200 script commands (`OneShot*`, `Query*`, `Execute*`, ...) and their functions are in
[`symbols/e0f3ccfa-commands.csv`](../symbols/e0f3ccfa-commands.csv); see [script-commands.md](script-commands.md).

More functions, globals and object layouts found by sloperinaGZ (GameData, pause manager, actor
manager, controller collision and velocity, UI) are in [sloperina-findings.md](sloperina-findings.md).

## Globals

| Address | What | Source |
|---|---|---|
| `0x84ca6bc0` | Pointer to the camera manager pointer. See [structures](structures.md#camera-manager). | Hookshot |
| `0x84c9e180` | `GameDataMgr` singleton slot | Hookshot |
| `0x84c9e090` | `EventMgr` singleton slot | Hookshot |
| `0x84e98e28` | The `PouchMgr` pointer variable. | Disasm, in game |
| `0x84ea42a8` | The `GameDataMgr` pointer variable. The GOT slot at `0x84c9e180` points here. | Disasm, in game |
| `0x84eb4840` | The `EventMgr` pointer variable. The GOT slot at `0x84c9e090` points here. | Disasm, in game |
| `0x84eb7648` | The `SceneMgr` pointer variable (GOT slot `0x84c9e178`). `[mgr+0x1f0]` = current `Scene*`, `[scene+0x50]` = component count, `[scene+0x58]` = component pointer array. | sloperina, Gemini (Disasm) |
| `0x84e9eab0` | The `WorldMgr` pointer variable (GOT slot `0x84c9e898`). `[worldMgr+0x578]` = `TimeMgr*` (vtable slot 6 `+0x30` returns current day/night ticks). | Gemini (Disasm) |
| `0x84e8c7a8` | The `GlobalGameParameterTable` pointer variable (`[+0x20]` = `MelodyScoreBook*`, vtable `0x84ba31d0`). | Gemini (Disasm) |
| `0x84dfa6b0` | The `BgmMgr` (`altoBgmMgr`) pointer variable (GOT slot `0x84c9f3f8`, vtable `0x84c441a8`). | Gemini (Disasm) |
| `0x84e40c08` | The `SoundMgr` pointer variable (GOT slot `0x84c9e818`). | Gemini (Disasm) |
| `0x84df39e8` | The `AreaBgmMgr` pointer variable (GOT slot `0x84c9e620`). | Gemini (Disasm) |
| `0x84eb0d90` | The `ActorMgr` pointer variable (GOT slot `0x84c9dc40`, vtable `0x84b38d10`, size `0x470`). | sloperina, Gemini (Disasm) |
| `0x84eb1888` | The `ActorPlacementMgr` pointer variable (GOT slot `0x84c9f3e0`), passed as `x0` to `f_80392a70` to spawn actors dynamically. | Gemini (Disasm) |
| `0x84e9cfa8` | The `PlayerMgr` pointer variable (GOT slot `0x84c9e2a8`). `[playerMgr+0x590]` = Link's `f32[3]` world position; `[playerMgr+0x5c0]` = `u8 isAdult` (`0`=Child, `1`=Adult). | Gemini (Disasm) |
| `0x84ea4518` | The `UIScreenManager` pointer variable (GOT slot `0x84c9e098`). `[uiMgr+0x08]` = screen count, `[uiMgr+0x10]` = `UIScreen**` array, `[uiMgr+0x48]` = MurmurHash3_32 screen lookup map. | Gemini (Disasm) |
| `0x84e990b8` | The `MessageDialogCtrl` pointer variable (GOT slot `0x84c9e908`). | Gemini (Disasm) |
| `0x84e44b28` | The `AttentionMgr` (Z-Targeting manager) pointer variable (`0xea8` bytes; active target ID at `+0xb48`, primary target entry at `+0xb70`, 3D reticle world pos at `+0xbf4..+0xbfc`). | Gemini (Disasm) |
| `0x84e13918` | The `TimerMgr` singleton instance (`s_TimerMgr`, GOT slot `0x84ca0f60`, init flag at `0x84e13920`, vtable `0x84bc2160`). | Gemini (Disasm) |

## Vtables

| Address | Class | Source |
|---|---|---|
| `0x84c18a88` | Camera view (matrix, eye, target) | Hookshot, Disasm |
| `0x84b45e18` | Physics actor passed to `f_82c415e0` (has position + rotation) | Hookshot |
| `0x84b6c460` | Player-type actor / `LifeComponent` (Link and others: check the resource name) | Hookshot, sloperina |
| `0x84c54f10` | Link's physics character controller | Hookshot |
| `0x84b8d200` | `game__player__PlayerGameParam` (slot 7 `f_83029910` binder, slot 8 `f_80e3fa80` loader) | Gemini (Disasm) |
| `0x849e5440` | `ExecutePlayerMove` (`slot10` `0x806d78c0`, `slot11` `0x80954390`, `slot12` `0x80958e80`) | Gemini (Disasm) |
| `0x84b23fc8` | `SelectorPlayerSchedulerDebug` (`slot9` `0x80dc3b20`, `slot24` `0x82b54890`, `slot27` `0x82b54960`) | Gemini (Disasm) |
| `0x84bc0d00` | `DungeonMgr` (scene component 31, `0x23d0` bytes) | Gemini (Disasm) |
| `0x84bc2248` | `WarpMgr` (scene component 22, `0xd0` bytes) | Gemini (Disasm) |
| `0x84bc1978` | `OcarinaMgr` (scene component 32, `0x27680` bytes) | Gemini (Disasm) |
| `0x84bc16e0` | `NaviMgr` (scene component 34, `0x17d48` bytes) | Gemini (Disasm) |
| `0x84c13bd8` | `WorldMgr` (`0x40d8` bytes) | Gemini (Disasm) |
| `0x84c123a0` | `TimeMgr` (`0x1360` bytes) | Gemini (Disasm) |
| `0x84bc1fe8` | `StaticCompoundBodyMgr` (scene component 10, `0x4440` bytes) | Gemini (Disasm) |
| `0x84c62718` | `phive::ControllerSetParam` (`slot7` `0x80636040` binder, `slot8` `0x80632e50` loader) | Gemini (Disasm) |
| `0x84c66708` | `phive::ShapeParam` (`slot8` `0x80632e50` loader) | Gemini (Disasm) |
| `0x84ba31d0` | `MelodyScoreBook` (`[[0x84e8c7a8]+0x20]`) | Gemini (Disasm) |
| `0x84c441a8` | `altoBgmMgr` (`*0x84dfa6b0`) | Gemini (Disasm) |
| `0x84b38d10` | `ActorMgr` (`*0x84eb0d90`, `0x470` bytes) | Gemini (Disasm) |
| `0x84c0ba40` | `UIPlayerStatusScreen` (`PlayerStatus_00`, hash `0x5c7f1c3c`) | Gemini (Disasm) |
| `0x84c09608` | `MessageDialogScreen` (`MessageDialog_00`, hash `0xf91df64d`, `0x6b0` bytes) | Gemini (Disasm) |
| `0x84c0a828` | `UIOcarinaScreen` (`Ocarina_00`, hash `0x958b13a0`) | Gemini (Disasm) |
| `0x84c03078` | `UIActionGuideScreen` (`ActionGuide_00`, hash `0xb116cfbc`) | Gemini (Disasm) |
| `0x84c06c40` | `UIEventSkipScreen` (`EventSkip_00`) | Gemini (Disasm) |
| `0x84c9a990` | `engine__event__SkipSetting` (`+0x39` `u8 isDisableSkip`) | Gemini (Disasm) |
| `0x84b6c400` | `LifeComponent` primary vtable (secondary at `0x84b6c460`, `0x1d20` bytes) | Gemini (Disasm) |
| `0x84b93400` | `game__gamebalance__AttackParamElement` (`0x150` bytes; `f32 mDamageMultiplier` bound at `+0x112`, default `1.0f` at `0x83f21d78`) | Gemini (Disasm) |
| `0x84b9b9d0` | `game__life__KnockBackParam` (extra smash rates bound at `+0x50..+0x55`, defaults at `0x83f245f0`) | Gemini (Disasm) |
| `0x84bc1b28` | `OwnedHorseMgr` (scene component 17, `0x7e8` bytes) | Gemini (Disasm) |
| `0x84b6c018` | `HorseComponent` (`[[actor+0x270]+0x2a0]`, slot 84, `0x178` bytes) | Gemini (Disasm) |
| `0x84b6ec08` | `QuadrupedComponent` (`[[actor+0x270]+0x388]`, slot 113, `0x3a0` bytes) | Gemini (Disasm) |
| `0x84b9b270` | `game__horse__HorseGlobalParam` (`0x210` bytes; `HorseGearSpeeds` at `+0x170`, `JumpHeight` at `+0x198`, `MaxDistanceXZForCallDirect` at `+0x1f4`) | Gemini (Disasm) |
| `0x84b8f080` | `game::component::Hookshot` (secondary at `0x84b8f190`; chain length `+0x68`, max reach `+0x6c`, max speed `+0x70`, hit type `+0x6dc`) | Gemini (Disasm) |
| `0x84b5f8d0` | `game::component::HookshotParam` (`0x178` bytes, binder `0x82d45980`) | Gemini (Disasm) |
| `0x84b64018` | `game::component::ShootableParam` (binder `0x82db1650`) | Gemini (Disasm) |
| `0x84ba4150` | `game::player::Boomerang` (binder `0x8319e560`) | Gemini (Disasm) |
| `0x84b5cdd8` | `game::component::BowParam` (binder `0x80adbbd0`) | Gemini (Disasm) |
| `0x84bc2160` | `TimerMgr` (`slot3` `0x832cdb40` `Update`, `slot5` `0x832d02f0` `GetName`) | Gemini (Disasm) |
| `0x84c061a8` | `UIEnemyInfoScreen` (`EnemyInfo_00`, Hall of Fallen Foes 3D monster viewer & rematch screen) | Gemini (Disasm) |
| `0x84c04f60` | `UIChallengeMenuScreen` (`ChallengeMenu_01`, Boss Rush gauntlet progression & records) | Gemini (Disasm) |
| `0x84c106c8` | `UITimerScreen` (`MiniGameTimer_00`, real-time minigame & Boss Rush timer HUD) | Gemini (Disasm) |

## Imports (PLT stubs → GOT slots)

| Stub | GOT | Function |
|---|---|---|
| `0x83c627e0` | `0x84cdf5b8` | `nn::hid::GetNpadStyleSet(uint const&)` (by its use) |
| `0x83c627f0` | `0x84cdf5c0` | `nn::hid::GetNpadStates(NpadJoyDualState*, int, uint const&)` |
| `0x83c62800` | `0x84cdf5c8` | `nn::hid::GetNpadStates(NpadFullKeyState*, int, uint const&)` |
| `0x83c62810` | `0x84cdf5d0` | `nn::hid::GetNpadStates` for Joy-Con left (style bit 3, by its use) |
| `0x83c62820` | `0x84cdf5d8` | `nn::hid::GetNpadStates` for Joy-Con right (style bit 4, by its use) |
| `0x83c62830` | `0x84cdf5e0` | `nn::hid::GetNpadStates(NpadHandheldState*, int, uint const&)` |
| `0x83c64810` | `0x84ce05d0` | `nn::hid::GetKeyboardState(KeyboardState*)` (the game reads it itself at `0x83b48820`) |

Each stub is `adrp x16` / `ldr x17, [x16, #slot]` / `add x16` / `br x17`. Patching the final
`br x17` into a branch to your own code wraps the import with `x17` already holding the real
function, at a function-call boundary (FPV Drone does this).

The full import list is easy to regenerate from `.rela.plt` (`DT_JMPREL`). Every Switch 2 module
also uses packed `DT_RELR` relocations for its own pointers.
