/* Addresses in main for build E0F3CCFAF50065AE4EA01EB5AEB13B1A45DA3348 (v131072 / "1.1.1").
   Module base is taken as 0x80020000, the same base Hookshot uses, so f_XXXXXXXX names line up.
   main offset = address - 0x80020000.  IPS offset = main offset + 0x100.
   See docs/address-map.md for what each one is and how it was found. */

/* --- vtables (compare against [object]) --- */
VT_VIEW          = 0x84c18a88;  /* camera view: matrix +0x08, eye +0x60 (f64x3), target +0x78 (f64x3) */
VT_ACTOR         = 0x84b45e18;  /* physics actor handed to the movement update; pos +0x31c, rot 3x4 +0x328 */
VT_PLAYER        = 0x84b6c460;  /* player-type object; resource name at [[obj+0x10]+0x58] = "Player" */
VT_CCT           = 0x84c54f10;  /* Link's physics character controller: [[[[[actor+0x270]+80]+32]+16]+8] */
VT_PLAYER_GAME_PARAM = 0x84b8d200; /* game__player__PlayerGameParam */

/* --- functions --- */
CCT_CHANGE_POSITION = 0x806d2530; /* f_806d2530(controller, float pos[4]): moves a character controller (vtable slot +0xe8) */
POUCH_ADD_CONTENT               = 0x8112d570; /* adds a content (an item, ammo, rupees and so on) to the pouch */
POUCH_GET_CONTENT_NUM           = 0x805b63e0; /* returns how many of a content the pouch holds, by the content's actor name */
POUCH_INFO_FIND                 = 0x805aed10; /* finds a content's pouch info by its actor name */
POUCH_CATEGORY_FROM_STRING      = 0x8015fdd0; /* converts a pouch category name to its number: bool (u32* out, const char** name) */
POUCH_PUSH_PICKED_UP            = 0x80c8f620; /* pushes a picked-up item's content into the pouch */
PICKUP_HANDLER                  = 0x82eaa1e0; /* handles an item pickup */
DROP_READ_PARAMS                = 0x80bf1c00; /* reads a placed actor's drop parameters (Drop__DropActor) */
QUERY_SET_GET_EVENT_REQUEST_ARG = 0x82b00750; /* QuerySetGetEventRequestArg(node, request) */
EVFL_PROCESS_CONTEXT            = 0x81248840; /* processes an EventFlow flowchart context: runs its actions, queries and subflows */
EVFL_BUILD_CONTEXT              = 0x8124a0a0; /* builds an EventFlow context */
EVFL_MARK_ENTRIES               = 0x8124abe0; /* marks the entries reachable from one EventFlow entry: bool (err*, flowcharts*, bitsets*, u32 flowchart, u64 entry) */
EVFL_BIND_ACTION                = 0x80d5c9a0; /* adds an action handler to an EventFlow binding, by the action's name */
EVFL_BIND_QUERY                 = 0x8124b4a0; /* adds a query handler to an EventFlow binding, by the query's name */
BANC_LOAD                       = 0x80c1ba50; /* loads a Banc (an area's placements) */
WINDOW_SET_MESSAGE              = 0x80a8c460; /* sets a talk window's message from a message file and label */
DUNGEON_ADD_SMALL_KEY           = 0x832a3160; /* adds small keys: (dungeon manager, int count) */
DUNGEON_SET_BOSS_KEY            = 0x832a30e0; /* sets the boss key: (dungeon manager, bool) */
DUNGEON_SET_MAP                 = 0x832a2fe0; /* sets the map: (dungeon manager, bool) */
DUNGEON_SET_COMPASS             = 0x832a3060; /* sets the compass: (dungeon manager, bool) */
BOOLEXP_EVALUATE                = 0x804029e0; /* evaluates a GameData BoolExp (a condition expression) */
BOOLEXP_COMPARE_ENUM_ORDER      = 0x804248f0; /* compares the order of two enum values for the BoolExp evaluators */
SHOP_IS_SOLD_OUT                = 0x80bb88d0; /* checks whether a shop's goods slot is sold out: (owner link, index, ...) */
GAMEDATA_FIND_STRUCT            = 0x809d3eb0; /* finds a GameData struct: (manager, Key* out, u32 struct hash) */
GAMEDATA_GET_BOOL               = 0x80199f70; /* gets a GameData bool: (manager, bool* out, Key*, u32 member hash) */
GAMEDATA_GET_INT                = 0x8019b3b0; /* gets a GameData int: (manager, int* out, Key*, u32 member hash) */
GAMEDATA_GET_ENUM               = 0x8019bf90; /* gets a GameData enum: (manager, u32* out, Key*, u32 member hash) */
GAMEDATA_SET_BOOL               = 0x80628a10; /* sets a GameData bool: (manager, bool value, Key*, u32 member hash) */
GAMEDATA_SET_INT                = 0x809d39e0; /* sets a GameData int: (manager, int value, Key*, u32 member hash) */
GAMEDATA_SET_BOOL_BY_HASH       = 0x806a2b20; /* sets a GameData bool by its hash: (manager, bool value, u32 hash) */
GAMEDATA_SET_ENUM_BY_HASH       = 0x80400980; /* sets a GameData enum by its hash: (manager, u32 value, u32 hash) */
EVENT_REQUEST_INIT              = 0x80d99f10; /* constructs an EventRequest */
EVENT_REQUEST                   = 0x80d9a820; /* requests an event: bool (EventMgr*, EventRequest*) */
ACTOR_SET_POSITION              = 0x80964e70; /* sets an actor's position: (Actor*, const float pos[3], bool) */
ACTOR_SET_TRANSFORM             = 0x80c8fd60; /* sets an actor's transform: (Actor*, const float mtx[12], bool) */
FRAMEWORK_FRAME                 = 0x83b6ea90; /* runs one frame of the game framework (slot 28 of the vtable at 0x84c83f80) */
PLAYER_APPLY_GROUND_SPEED       = 0x80953c30; /* multiplies base_speed * GroundSpeedScale and sets linear velocity */
PLAYER_PARAM_GET_GROUND_SPEED_SCALE = 0x80953d80; /* PlayerGameParam::getGroundSpeedScale (+0x2a0) */
PLAYER_PARAM_GET_JUMP_HEIGHT    = 0x80e47200; /* PlayerGameParam::getJumpHeight (+0x334) */
SCENEMGR_GET_CURRENT_SCENE      = 0x80b4af20; /* SceneMgr_GetCurrentScene(mgr) -> [mgr+0x1f0] */
SCENEMGR_GET_COMPONENT          = 0x8007fd90; /* SceneMgr_GetComponentByIndex(mgr, index) -> [[scene+0x58]+index*8] */
SCENE_GET_DUNGEONMGR            = 0x80b4afc0; /* Scene_GetDungeonMgr(scene) -> index 31 (+0xf8) */
SCENEMGR_GET_WARPMGR            = 0x828347e0; /* SceneMgr_GetWarpMgr(mgr) -> index 22 (+0xb0) */
SCENEMGR_GET_OCARINAMGR         = 0x806aac40; /* SceneMgr_GetOcarinaMgr(mgr) -> index 32 (+0x100) */
WORLDMGR_SET_TIME               = 0x834722d0; /* WorldMgr::setTime(mgr, ...) */
WORLDMGR_SET_WEATHER            = 0x83474fb0; /* WorldMgr::setWeather(mgr, name, weatherId) */
TIMEMGR_GET_CURRENT_TIME        = 0x802c8de0; /* TimeMgr::getCurrentTime(mgr) -> u32 seconds (0..86400) */
TIMEMGR_IS_PAUSED               = 0x8006cd50; /* TimeMgr::isPaused(mgr) -> bool */
SCENEMGR_GET_STATIC_COMPOUND_MGR = 0x809d5f90; /* SceneMgr_GetStaticCompoundBodyMgr(mgr) -> index 10 (+0x50) */
BANCLOAD_PARSE_PLACED_ACTOR     = 0x83b12ea0; /* BancLoad_ParsePlacedActor(out_0x78, actorNode) */
ACTOR_GET_PLAYER_COMP           = 0x80964e50; /* Actor_GetPlayerComponent(actor) -> [[actor+0x270]+0x358] */
ACTOR_GET_EQUIPMENT_PLAYER_COMP = 0x80853d70; /* Actor_GetEquipmentPlayerComponent(actor) -> [[actor+0x270]+0x1f8] */
PLAYER_COMP_GET_CURRENT_MP      = 0x804d7b10; /* PlayerComponent::getCurrentMP(comp) -> s32 [comp+0x1bbc] */
EXECUTE_PLAYER_BOOTS_CHANGE     = 0x827b88b0; /* ExecutePlayerBootsChange::enter (writes [playerComp+0x7e8]) */
POUCHMGR_SYNC_EQUIPMENT         = 0x80f401b0; /* PouchMgr::SyncEquipment(pouchMgr, isOnlyPouchPlayer) */
EQUIPMENTMGR_CREATE_OR_APPLY_SLOT = 0x82e16c80; /* EquipmentMgr::CreateOrApplySlot(ctx, slotIndex, ...) */
OCARINAMGR_CHECK_MELODIES       = 0x832b7bd8; /* OcarinaMgr::CheckMelodies(mgr, ...) */
MELODY_SCORE_MATCH_NOTES        = 0x832b86a0; /* MelodyScore::MatchNotes(score, notes, count) */
BGMMGR_REQUEST_BGM_CHANGE       = 0x833767f0; /* BgmMgr::RequestBgmChange(mgr, bgmName, fadeSec, delaySec, bool) */
BGMMGR_STOP_BGM                 = 0x83376650; /* BgmMgr::StopBgm(mgr, bgmName, fadeSec, bool) */
ACTOR_PLACEMENT_REQUEST_SPAWN   = 0x80392a70; /* ActorPlacementMgr::RequestSpawn(placementMgr, &name, param_0xA0, &req, 1, ...) */
ACTOR_SPAWN_REQ_FINALIZE        = 0x8038fbd0; /* ActorSpawnRequest::Finalize(req, activateFlag, NULL) -> Actor* */
UISCREENMGR_GET_SCREEN_BY_HASH  = 0x80857240; /* UIScreenMgr::GetScreenByHash(uiMgr, hash) -> UIScreen* */
UI_PLAYER_STATUS_SET_PRO_MODE   = 0x80a97e70; /* UIPlayerStatusScreen::SetProModeVisibility(screen, isVisible) */
MESSAGE_DIALOG_CLEAR_MESSAGE    = 0x834071f0; /* MessageDialogScreen::ClearMessage(screen) */
EUI_ANIM_GET_CURRENT_FRAME      = 0x802f2b70; /* eui::Anim::getCurrentFrame(anim) -> f32 */
EUI_ANIM_GET_MAX_FRAME          = 0x802f1340; /* eui::Anim::getMaxFrame(anim) -> u32 */
EUI_ANIM_SET_FRAME              = 0x802f2d90; /* eui::Anim::setFrame(anim, frame) */
EUI_PANE_SET_ALPHA              = 0x802f8ac0; /* eui::Pane::setAlpha(pane, alpha) */
CAMERA_UPDATE                   = 0x83561fc0; /* Camera::update(camera) */
PROJECTION_EXTRACT_CAMERA_PARAMS = 0x80f905a0; /* Projection::extractCameraParameters(proj, &near, &far, &aspect, &fovyRad, &offset) */
ACTOR_GET_ATTENTION_RECEIVER    = 0x82c44740; /* Actor_GetAttentionReceiverComponent(actor) -> [[actor+0x270]+0x158] */
ATTENTION_RECEIVER_GET_LOCKON_TARGET = 0x82de68e0; /* AttentionReceiverComponent::getLockOnTargetActorLink(rcv) */
ACTOR_GET_ATTENTION_SENDER      = 0x82c44760; /* Actor_GetAttentionSenderComponent(actor) -> [[actor+0x270]+0x160] */
EVENT_ENTRY_UPDATE_CHECK_FINISHED = 0x80aca2a0; /* EventEntry::UpdateAndCheckFinished(entry) -> bool (true = event finished, terminate) */
SKIP_SETTING_GET_IS_DISABLE_PTR = 0x83b5b8f0; /* engine::event::SkipSetting::getIsDisableSkipPtr(setting) -> bool* */
SKIP_SETTING_IS_DISABLE_SKIP    = 0x83c2ed60; /* engine::event::SkipSetting::isDisableSkip(setting) -> bool (return at 0x83c2eda0) */
EVENT_ENTRY_FORCE_KILL          = 0x83b5af30; /* EventEntry_ForceKill(entry) */
SCENEMGR_GET_AUTOSAVEMGR        = 0x80bc7880; /* SceneMgr_GetAutoSaveMgr(sceneMgr) -> index 12 (+0x60) */
AUTOSAVEMGR_REQUEST_SAVE        = 0x80bc7730; /* AutoSaveMgr::RequestSave(mgr, requestType, locationParam) */
AUTOSAVEMGR_LOAD_TEMP_SAVE      = 0x83297350; /* AutoSaveMgr::LoadTemporarySave(mgr) */
AUTOSAVEMGR_IS_READY            = 0x80facc10; /* AutoSaveMgr::IsReady(mgr) -> bool */
ACTOR_GET_LIFE_COMP             = 0x80853e00; /* Actor_GetLifeComponent(actor) -> [[actor+0x270]+0x2b8] */
LIFE_COMP_SUBTRACT_HP_SITE      = 0x804bdcdc; /* HP subtraction instruction (sub w12, w10, w9) inside LifeComponent::update (f_804bd8c0) */
LIFE_COMP_SET_LIFE              = 0x82e67f60; /* LifeComponent::setLife(lifeComp, lifeData) */
LIFE_COMP_SET_INVINCIBLE        = 0x808f75e0; /* LifeComponent::setInvincible(lifeComp, enable, tagPtr) */
EXECUTE_PLAYER_USE_NAYRU_LOVE   = 0x82833b30; /* ExecutePlayerUseNayruLove::enter */
EXECUTE_PLAYER_NAYRU_LOVE_GUARD = 0x8281d450; /* ExecutePlayerReactionNayruLoveGuard::enter */
SCENE_GET_OWNED_HORSE_MGR       = 0x8102dcd0; /* Scene_GetOwnedHorseMgr(scene) -> index 17 (+0x88) */
SCENE_GET_OWNED_HORSE_MGR_IF_ALLOWED = 0x80b5cc40; /* Scene_GetOwnedHorseMgrIfAllowed(scene) (checks bit 5 of [scene+0x490] at 0x80b5cc7c) */
ACTOR_GET_HORSE_COMP            = 0x82c3d690; /* Actor_GetHorseComponent(actor) -> [[actor+0x270]+0x2a0] */
ACTOR_GET_QUADRUPED_COMP        = 0x82c3f6a0; /* Actor_GetQuadrupedComponent(actor) -> [[actor+0x270]+0x388] */
OWNED_HORSE_NOTIFY_SONG_LISTENERS = 0x832bf480; /* OwnedHorseMgr::NotifyEponaSongListeners(mgr) */
HOOKSHOT_INIT_SHOT              = 0x8305faa0; /* Hookshot::initShot (computes max reach [hookshot+0x6c] and speed [hookshot+0x70]) */
HOOKSHOT_UPDATE_CHAIN_EXTENSION = 0x83062060; /* Hookshot::updateChainExtension (updates [hookshot+0x68]) */
HOOKSHOT_EVALUATE_HIT_TYPE      = 0x830650d0; /* Hookshot::evaluateHitType (writes [ctrl+0x6dc]; surface check at 0x83065198) */
NAVIMGR_CHECK_HINT_TRIGGER      = 0x80787630; /* NaviMgr::checkHintTrigger (compares [naviMgr+0x14100] at 0x80787680) */
NPC_FAIRY_MODULE_UPDATE         = 0x808b2000; /* NpcFairyModule::update (sets FairyColor [module+0x84] at 0x808b3b74) */
POUCHMGR_CONSUME_FAIRY_REVIVAL  = 0x833c81a0; /* PouchMgr::consumeFairyForRevival(pouchMgr) */
POUCHMGR_GET_BOTTLE_ITEM        = 0x80424b80; /* PouchMgr::getBottleItem(pouchMgr, slotIdx) -> itemId */
POUCHMGR_SET_BOTTLE_ITEM        = 0x833c7280; /* PouchMgr::setBottleItem(pouchMgr, slotIdx, itemId) */
PLAYERMGR_INIT_AGE              = 0x83a53a20; /* PlayerMgr::InitAge(playerMgr, isAdult) (writes [playerMgr+0x5c0]) */
ACTOR_PLACEMENT_RESOLVE_PLAYER_NAME = 0x80964800; /* ActorPlacementMgr::ResolvePlayerActorName(ctx) */
SCENEMGR_INITIALIZE_SCENE       = 0x80b4b860; /* SceneMgr::InitializeScene(sceneMgr) (reads Sequence_IsChildhood 0xcea220d3) */
HOLD_IS_CHILDHOOD_OR_ADULTHOOD  = 0x832021f0; /* HoldIsChildhoodOrAdulthood::execute */
POUCH_ITEM_PARAM_LOAD_BYML      = 0x833c2500; /* PouchItemParam::loadByml (loads IsUsableAdult +0x48 at 0x833c25f8, IsUsableChild +0x49 at 0x833c2658) */
POUCH_ITEM_PARAM_GET_USABLE_ADULT = 0x80a8ffd0; /* PouchItemParam::getIsUsableAdultPtr(param) -> &param->mIsUsableAdult (+0x48) */
POUCH_ITEM_PARAM_GET_USABLE_CHILD = 0x80a92a80; /* PouchItemParam::getIsUsableChildPtr(param) -> &param->mIsUsableChild (+0x49) */
UI_MAP_IS_WARP_MELODY_USABLE    = 0x83403bc0; /* UIMapScreen::isWarpMelodyUsableAtCurrentEra */
PLAYER_CHECK_ENV_IMMUNITY       = 0x82e054f0; /* Player::checkEnvironmentImmunity(playerActor, hazardId) (0=Heat, 5=Water, 12=Cold) */
PLAYER_GET_DIVE_DEPTH           = 0x83044740; /* Player::getDiveDepth (reads PlayerStatus.DiveDepth 0xcfc9e270) */
EXECUTE_PLAYER_SWIM_DIVE_UPDATE = 0x8282e760; /* ExecutePlayerSwimDive::update (depth limit check at 0x8282ea38) */
PLAYER_IS_EQUIP_IRON_BOOTS      = 0x82d2d680; /* Player::IsEquipIronBoots -> [playerComp+0x7f0] == 1 */
POUCH_SUB_CONTENT               = 0x833c4fa0; /* POUCH_SUB_CONTENT(pouchMgr, &itemName, amount) (Infinite Ammo patch at 0x833c4fc8) */
POUCHMGR_GET_WALLET_MAX_RUPEES  = 0x80a876a0; /* PouchMgr::getWalletMaxRupees(pouchMgr) -> 99/200/500 */
POUCHMGR_UPDATE_RUPEE_COUNTER   = 0x8007ebe0; /* PouchMgr::updateRupeeCounter(pouchMgr) (drains [pouchMgr+0x3bd4]) */
BOW_CONSUME_ON_HAND_ARROW       = 0x82e1f2d0; /* Bow::consumeOnHandArrow (decrement at 0x82e1f710) */
QUERY_IS_COMPLETE_GOLD_TOKEN    = 0x82a4bce0; /* QueryIsCompleteGoldToken::execute (checks >= 100 at 0x82a4bd84) */
POUCHMGR_GET_HEART_PIECE_NUM    = 0x80a8d9c0; /* PouchMgr::getHeartPieceNum(pouchMgr) -> 0..3 */
HUD_RENDER_DOUBLE_DEFENSE_LOOP  = 0x833dbd80; /* HUD_RenderDoubleDefenseLoop (renders white outline on 20 hearts) */
ENEMY_MUSEUM_EXCHANGE_POUCH     = 0x828f7e10; /* OneShotExchangeEnemyMuseumPouchAndState::execute */
POUCHMGR_RESTORE_ENEMY_MUSEUM   = 0x833cb1a0; /* PouchMgr::restoreFromEnemyMuseum(pouchMgr) */
BOSSRUSH_SET_BEST_TIME_INFO     = 0x82951750; /* OneShotSetBestTimeInfoForBossRush::execute */
DREAMWORLD_SET_WARP_POINT       = 0x82953f30; /* OneShotSetDreamWorldWarpPoint::execute */
QUERY_SHOP_ITEM_IS_SOLD_OUT     = 0x80bb87a0; /* QueryShopItemIsSoldOut::execute (Never Sold Out patch at 0x80bb8844) */
SHOP_IS_SOLD_OUT_DAILY          = 0x80bb8410; /* ShopIsSoldOut_Daily */
POUCH_CAN_AFFORD_RUPEES         = 0x80a87540; /* Pouch_CanAffordRupees(pouchMgr, price, mode) -> bool */
PLAYER_CURRENT_RUPEE_CHANGE     = 0x80596c60; /* PlayerCurrentRupeeChange */
TIMERMGR_GET_INSTANCE           = 0x832d0260; /* TimerMgr::GetInstance() -> *0x84e13918 */
TIMERMGR_UPDATE                 = 0x832cdb40; /* TimerMgr::Update(timerMgr) */
QUERY_PLAYER_IS_EQUIP_SINK_LURE = 0x82ae4b60; /* QueryPlayerIsEquipSinkLure::execute */
EXECUTE_PLAYER_CHARGE_WAIT_UPDATE = 0x80951ec0; /* ExecutePlayerChargeWait::update (charges [playerComp+0x178c]) */
EXECUTE_PLAYER_CHARGE_ATTACK_ENTER = 0x827e6ac0; /* ExecutePlayerChargeAttack::enter */
WEAPON_TYPE_TO_STRING           = 0x83269290; /* WeaponTypeToString(weaponType) -> const char* */
CHANGE_IS_CAUSE_DURABILITY_DMG  = 0x828df0d0; /* OneShotChangeIsCauseDurabilityDamageOnTgHit::execute */
QUERY_DISABLE_SHIELD_DEKU_BURN  = 0x82a2d980; /* QueryGetDisableShieldDekuBurningFromGameBancParam::execute */

/* --- globals --- */
CAMMGR_SLOT      = 0x84ca6bc0;  /* [[slot]] = camera manager; +0x20 count, +0x28 cameras; [cameras][0]+0x78 = gameplay view */
POUCHMGR_PTR                    = 0x84e98e28; /* the PouchMgr pointer variable */
GAMEDATAMGR_PTR                 = 0x84ea42a8; /* the GameDataMgr pointer variable */
EVENTMGR_PTR                    = 0x84eb4840; /* the EventMgr pointer variable */
SCENEMGR_PTR                    = 0x84eb7648; /* the SceneMgr pointer variable */
WORLDMGR_PTR                    = 0x84e9eab0; /* the WorldMgr pointer variable ([worldMgr+0x578] = TimeMgr*) */
GLOBAL_GAME_PARAM_TABLE_PTR     = 0x84e8c7a8; /* the GlobalGameParameterTable pointer variable ([+0x20] = MelodyScoreBook*) */
BGMMGR_PTR                      = 0x84dfa6b0; /* the BgmMgr (altoBgmMgr) pointer variable */
SOUNDMGR_PTR                    = 0x84e40c08; /* the SoundMgr pointer variable */
AREABGMMGR_PTR                  = 0x84df39e8; /* the AreaBgmMgr pointer variable */
ACTORMGR_PTR                    = 0x84eb0d90; /* the ActorMgr pointer variable */
ACTOR_PLACEMENT_MGR_PTR         = 0x84eb1888; /* the ActorPlacementMgr pointer variable */
PLAYERMGR_PTR                   = 0x84e9cfa8; /* the PlayerMgr pointer variable ([+0x590] = pos, [+0x5c0] = isAdult) */
UISCREENMGR_PTR                 = 0x84ea4518; /* the UIScreenManager pointer variable */
MESSAGEDIALOG_CTRL_PTR          = 0x84e990b8; /* the MessageDialogCtrl pointer variable */
ATTENTIONMGR_PTR                = 0x84e44b28; /* the AttentionMgr (Z-Targeting) pointer variable */
TIMERMGR_PTR                    = 0x84e13918; /* the TimerMgr singleton instance (s_TimerMgr) */

/* --- imports (PLT stubs: adrp x16 / ldr x17 / add x16 / br x17, 16 bytes each) --- */
PLT_GETNPAD_STYLESET = 0x83c627e0; /* nn::hid::GetNpadStyleSet(uint const&) (by its use in f_834893d0) */
PLT_GETNPAD_JOYDUAL  = 0x83c627f0; /* nn::hid::GetNpadStates(NpadJoyDualState*, int, uint const&) */
PLT_GETNPAD_FULLKEY  = 0x83c62800; /* nn::hid::GetNpadStates(NpadFullKeyState*, int, uint const&) */
PLT_GETNPAD_JOYLEFT  = 0x83c62810; /* nn::hid::GetNpadStates for style bit 3 (Joy-Con left, by its use) */
PLT_GETNPAD_JOYRIGHT = 0x83c62820; /* nn::hid::GetNpadStates for style bit 4 (Joy-Con right, by its use) */
PLT_GETNPAD_HANDHELD = 0x83c62830; /* nn::hid::GetNpadStates(NpadHandheldState*, int, uint const&) */
PLT_GETKEYBOARD      = 0x83c64810; /* nn::hid::GetKeyboardState(KeyboardState*): keys bitset at +0x10 */
PLT_GETMOUSESTATES   = 0x83c64800; /* nn::hid::GetMouseStates(MouseState*, int): returns the number written */
PLT_GETSIXAXIS       = 0x83c628a0; /* nn::hid::GetSixAxisSensorStates(SixAxisSensorState*, int, SixAxisSensorHandle const&) */
GAME_MOUSE_READ_RET  = 0x83b487b0; /* where the game's one GetMouseStates call returns (in f_83b48780) */

/* --- hook sites used by mods in this repo (resume = site + 4) --- */
HOOK_VIEW        = 0x804e5068;  /* in f_804e48c0, right after the view matrix is written: ldr x8, [x19, #0x20] */
HOOK_VIEW_RET    = 0x804e506c;
HOOK_ACTOR       = 0x82c41720;  /* in f_82c415e0 (movement update), x19 = actor: add x23, x19, #0x328 */
HOOK_ACTOR_RET   = 0x82c41724;
HOOK_VIEW2       = 0x804e506c;  /* in f_804e48c0, the instruction after HOOK_VIEW: cbz x8, 0x804e5b78 */
HOOK_VIEW2_RET   = 0x804e5070;
HOOK_VIEW2_TAKEN = 0x804e5b78;  /* where that cbz goes */
HOOK_MOVE        = 0x82c415e0;  /* f_82c415e0's first instruction: pacibsp; x0 = actor */
HOOK_MOVE_RET    = 0x82c415e4;
MOVE_SECOND_RET  = 0x82c415e8;  /* after the movement update's second instruction (str d10, [sp, #-0x80]!) */

/* --- free memory claimed by mods in this repo (see docs/memory-map.md) --- */
FP_STATE         = 0x84ebfc00;  /* 0x40 bytes of unused .bss (zeroed at boot) */
DRONE_STATE      = 0x84ebfd00;  /* 0x100 bytes, FPV drone */
PROBE_STATE      = 0x84ebfb00;  /* 0x100 bytes, mouse-grab's input probe (retired; Kaepora's hook slots now) */
KP_HOOK_SLOTS    = 0x84ebfb00;  /* Kaepora Core: one 8-byte function pointer per hook point, set by the module */
/* 0x84ebfe00..0x84ec0000 belongs to Lichii's built-in patches (Dynamic FPS state): keep out */
