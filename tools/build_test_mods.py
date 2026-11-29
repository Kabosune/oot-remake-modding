#!/usr/bin/env python3
"""Build and install verified IPS32 test mods for OoT 2026 (v1.1.1, build E0F3CCFA).

Each mod's original bytes are verified against dump/main.bin using tools/nxpatch.py before
writing the IPS32 patch into Fritchii's load directory.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import nxpatch  # noqa: E402

TITLE_ID = "0400486024DEC000"
BUILD_ID = "E0F3CCFAF50065AE4EA01EB5AEB13B1A45DA3348"
BASE = nxpatch.BASE
MAIN_BIN = REPO / "dump" / "main.bin"
FRITCHII_LOAD = Path(r"C:\Users\a2kwo\AppData\Roaming\fritchii\load") / TITLE_ID

# Every patch entry is: (vaddr, new_bytes, expected_original_bytes, comment)
TEST_MODS = {
    "[Gemini Test 1] Universal Cutscene Skip": {
        "id": "gemini.universal-cutscene-skip",
        "description": "Enables skipping any cutscene, timeline, or movie by pressing + (SkipSetting::IsDisableSkip -> false).",
        "patches": [
            (
                0x80EAC2E0,
                bytes.fromhex("1f2003d5"),  # nop
                bytes.fromhex("e813889a"),  # csel x8, xzr, x8, ne
                "EventFlowchart::start: keep bit 26 (0x4000000 = Skip Enabled) even when IsDisableSkip != 0",
            ),
            (
                0x83B5AFD8,
                bytes.fromhex("1f2003d5"),  # nop
                bytes.fromhex("e813889a"),  # csel x8, xzr, x8, ne
                "EventTimeline::start: keep bit 26 (0x4000000 = Skip Enabled) even when IsDisableSkip != 0",
            ),
            (
                0x83B5E8B8,
                bytes.fromhex("1f2003d5"),  # nop
                bytes.fromhex("e813889a"),  # csel x8, xzr, x8, ne
                "EventMovie::start: keep bit 26 (0x4000000 = Skip Enabled) even when IsDisableSkip != 0",
            ),
            (
                0x83C2EDA0,
                bytes.fromhex("e0031f2a"),  # mov w0, wzr
                bytes.fromhex("00010012"),  # and w0, w8, #1
                "engine::event::SkipSetting::isDisableSkip: always return false (0)",
            ),
        ],
    },
    "[Gemini Test 2] Infinite Ammo and Consumables": {
        "id": "gemini.infinite-ammo",
        "description": "Arrows, Bombs, Bombchus, Deku Sticks, Deku Nuts, and Slingshot Seeds never decrease.",
        "patches": [
            (
                0x833C4FC8,
                bytes.fromhex("f6031f2a"),  # mov w22, wzr
                bytes.fromhex("f603022a"),  # mov w22, w2
                "POUCH_SUB_CONTENT: zero out subtraction amount",
            ),
            (
                0x82E1F710,
                bytes.fromhex("1f2003d5"),  # nop
                bytes.fromhex("08050051"),  # sub w8, w8, #1
                "Bow::consumeOnHandArrow: do not decrement live arrow counter",
            ),
        ],
    },
    "[Gemini Test 3] Hookshot Anything": {
        "id": "gemini.hookshot-anything",
        "description": "Hookshot and Longshot latch onto any wall, floor, tree, or actor.",
        "patches": [
            (
                0x83065178,
                bytes.fromhex("1f2003d5"),  # nop
                bytes.fromhex("41020054"),  # b.ne #0x830651c0
                "Hookshot::evaluateHitType: treat any actor hit as grapple target",
            ),
            (
                0x83065198,
                bytes.fromhex("10000014"),  # b #0x830651d8
                bytes.fromhex("08023037"),  # tbnz w8, #6, #0x830651d8
                "Hookshot::evaluateHitType: treat any surface collision as wood/hookable",
            ),
        ],
    },
    "[Gemini Test 4] Call Epona Anywhere and Unrestricted Items": {
        "id": "gemini.epona-and-items-anywhere",
        "description": "Allows calling Epona in any outdoor area and using/equipping all items across both Child & Adult Link, underwater, and on horseback.",
        "patches": [
            (
                0x80B5CC7C,
                bytes.fromhex("1f2003d5"),  # nop
                bytes.fromhex("a8022837"),  # tbnz w8, #5, #0x80b5ccd0
                "Scene_GetOwnedHorseMgrIfAllowed: bypass scene horse restriction bit",
            ),
            (
                0x805C8A48,
                bytes.fromhex("1f2003d5"),  # nop
                bytes.fromhex("81000054"),  # b.ne #0x805c8a58
                "PouchActorInfo: always write IsUsableSelectItemInWater",
            ),
            (
                0x805C8A50,
                bytes.fromhex("28008052"),  # mov w8, #1
                bytes.fromhex("e8079f1a"),  # cset w8, ne
                "PouchActorInfo: set IsUsableSelectItemInWater = 1",
            ),
            (
                0x805C8A70,
                bytes.fromhex("1f2003d5"),  # nop
                bytes.fromhex("81000054"),  # b.ne #0x805c8a80
                "PouchActorInfo: always write IsUsableSelectItemRiding",
            ),
            (
                0x805C8A78,
                bytes.fromhex("28008052"),  # mov w8, #1
                bytes.fromhex("e8079f1a"),  # cset w8, ne
                "PouchActorInfo: set IsUsableSelectItemRiding = 1",
            ),
            (
                0x833C25F8,
                bytes.fromhex("95220139952e01391f2003d5"),  # strb w21, [x20, #0x48]; strb w21, [x20, #0x4b]; nop
                bytes.fromhex("00013fd61f04007120060054"),  # blr x8; cmp w0, #1; b.eq #0x833c26c4
                "PouchItemParam::loadByml: force IsUsableAdult = 1 for all items",
            ),
            (
                0x833C2658,
                bytes.fromhex("95260139953201391f2003d5"),  # strb w21, [x20, #0x49]; strb w21, [x20, #0x4c]; nop
                bytes.fromhex("00013fd61f04007120030054"),  # blr x8; cmp w0, #1; b.eq #0x833c26c4
                "PouchItemParam::loadByml: force IsUsableChild = 1 for all items",
            ),
            (
                0x82E16918,
                bytes.fromhex("1f2003d5"),  # nop
                bytes.fromhex("c8000037"),  # tbnz w8, #0, #0x82e16930
                "EquipmentMgr::createOrApplySlot: allow Child Link to equip Quiver/Bow",
            ),
            (
                0x82E16D94,
                bytes.fromhex("3d000014"),  # b #0x82e16e88
                bytes.fromhex("a0070036"),  # tbz w0, #0, #0x82e16e88
                "EquipmentMgr::createOrApplySlot: allow Child Link to equip Iron/Hover Boots",
            ),
            (
                0x83403BC0,
                bytes.fromhex("20008052c0035fd6"),  # mov w0, #1; ret
                bytes.fromhex("7f2303d5ffc300d1"),  # pacibsp; sub sp, sp, #0x30
                "UIMapScreen::isWarpMelodyUsableAtCurrentEra: allow map warp at any age",
            ),
        ],
    },
    "[Gemini Test 5] Free Shop Items and Never Sold Out": {
        "id": "gemini.free-shops",
        "description": "Shop items can be bought with 0 Rupees and never sell out.",
        "patches": [
            (
                0x80A87540,
                bytes.fromhex("20008052c0035fd6"),  # mov w0, #1; ret
                bytes.fromhex("7f2303d5ff0301d1"),  # pacibsp; sub sp, sp, #0x40
                "Pouch_CanAffordRupees: always return true",
            ),
            (
                0x80BB8844,
                bytes.fromhex("f4031f2a"),  # mov w20, wzr
                bytes.fromhex("1401002a"),  # orr w20, w8, w0
                "QueryShopItemIsSoldOut: force soldOut = 0",
            ),
        ],
    },
    "[Gemini Test 6] Infinite Breath, Heat Immunity, Deep Dive and Silence Navi": {
        "id": "gemini.env-immunity-and-quiet-navi",
        "description": "Grants underwater breath & volcano heat immunity without tunics, uncapped dive depth, and silences Navi timer hints.",
        "patches": [
            (
                0x82E054F0,
                bytes.fromhex("20008052c0035fd6"),  # mov w0, #1; ret
                bytes.fromhex("085442f9680000b5"),  # ldr x8, [x0, #0x4a8]; cbnz x8, #0x82e05500
                "Player::checkEnvironmentImmunity: always return true",
            ),
            (
                0x8282EA38,
                bytes.fromhex("1f2003d5"),  # nop
                bytes.fromhex("6df9ff54"),  # b.le #0x8282e964
                "ExecutePlayerSwimDive::update: bypass DiveDepth limit",
            ),
            (
                0x80787684,
                bytes.fromhex("1f2003d5"),  # nop
                bytes.fromhex("6d000054"),  # b.le #0x80787690
                "NaviMgr::checkHintTrigger: never branch to hint trigger",
            ),
        ],
    },
}


def main():
    assert MAIN_BIN.exists(), f"Missing {MAIN_BIN}"
    FRITCHII_LOAD.mkdir(parents=True, exist_ok=True)

    for folder_name, spec in TEST_MODS.items():
        records = []
        hook_addrs = []
        for vaddr, new_bytes, orig_bytes, comment in spec["patches"]:
            assert len(new_bytes) == len(orig_bytes), f"Length mismatch at {vaddr:#x}"
            mod_off = vaddr - BASE
            records.append((mod_off, new_bytes, orig_bytes))
            hook_addrs.append(f'"{mod_off:#x}"')

        # Strictly verify original bytes in dump/main.bin
        nxpatch.verify(records, MAIN_BIN)
        ips_bytes = nxpatch.ips32(records)

        mod_dir = FRITCHII_LOAD / folder_name
        exefs_dir = mod_dir / "exefs"
        exefs_dir.mkdir(parents=True, exist_ok=True)
        ips_path = exefs_dir / f"{BUILD_ID}.ips"
        ips_path.write_bytes(ips_bytes)

        manifest = (
            f"# Generated by tools/build_test_mods.py\n"
            f"manifest = 1\n\n"
            f'id       = "{spec["id"]}"\n'
            f'name     = "{folder_name}"\n'
            f'version  = "1.0.0"\n'
            f'authors  = ["Gemini 4 Argon & Hydrogen"]\n'
            f'license  = "MIT"\n\n'
            f"[game]\n"
            f'title = "{TITLE_ID}"\n\n'
            f"[build.{BUILD_ID}]\n"
            f'ips   = "exefs/{BUILD_ID}.ips"\n'
            f'hooks = [{", ".join(hook_addrs)}]\n'
        )
        (mod_dir / "mod.toml").write_text(manifest, encoding="utf-8")

        readme_lines = [
            f"{folder_name}",
            f"{spec['description']}",
            "",
            "Patched sites:",
        ]
        for vaddr, new_bytes, orig_bytes, comment in spec["patches"]:
            readme_lines.append(
                f"  - {vaddr:#010x} (file +{vaddr - BASE:#x}): {orig_bytes.hex()} -> {new_bytes.hex()} ({comment})"
            )
        (mod_dir / "README.txt").write_text("\n".join(readme_lines) + "\n", encoding="utf-8")
        print(f"Installed & verified: {mod_dir} ({len(ips_bytes)} B IPS32)")


if __name__ == "__main__":
    main()
