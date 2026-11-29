#!/usr/bin/env python3
"""Build the real-hardware test zips for issue #2 into releases/hardware-test/.

    python3 tools/build_hw_tests.py                   # kaiHEN Switch 2 test builds (default)
    python3 tools/build_hw_tests.py --target ns2jb    # legacy ns2jb-modloader test builds
    python3 tools/build_hw_tests.py --target all      # both

kaiHEN builds (SD layout: /kaihen/contents/0400486024dec000/exefs/subsdk1):

  kaegae-core-kaihen-load-only      Core subsdk1 with fixed NSO0 header, no svcOutputDebugString,
                                    and kp_module_init returning immediately (tests loading only)
  kaegae-core-kaihen-no-debug-log   Full Core subsdk1 with fixed NSO0 header and no svcOutputDebugString
                                    (tests - + + Mods menu via GOT hooks, without needing .ips)

ns2jb-modloader builds (legacy):

  first-person-no-keyboard          First Person without the keyboard read (no , . / ; keys)
  first-person-no-keyboard-no-hide  ... and without hiding Link
  mouse-grab-load-only              Core + Mouse Grab whose start returns at once (does nothing)
  mouse-grab-no-debug-log           Mouse Grab with Core's log off (no svcOutputDebugString)

Needs what the normal builds need (clang, ld.lld, llvm-nm, llvm-objcopy, Python 3.11+).
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import ns2jb  # noqa: E402

OUT = REPO / "releases" / "hardware-test"
PY = sys.executable

KAIHEN_BUILDS = [
    ("kaegae-core-kaihen-load-only", "KaeGae Core (kaiHEN load only)",
     [REPO / "tools/kaemod.py", "--define", "KAE_LOAD_ONLY"],
     "Hardware test (kaiHEN): KaeGae Core subsdk1 with a fixed NSO0 header (ModuleNameOffset=0,\n"
     "ModuleNameSize=0), no svcOutputDebugString, and kp_module_init returning immediately.\n"
     "Nothing visible changes in the game. If the game boots and plays normally, Switch 2 +\n"
     "kaiHEN loads the extra subsdk1 cleanly.\n"),
    ("kaegae-core-kaihen-no-debug-log", "KaeGae Core (kaiHEN no debug log)",
     [REPO / "tools/kaemod.py", "--define", "KAE_NO_DEBUG_OUT"],
     "Hardware test (kaiHEN): Full KaeGae Core subsdk1 with a fixed NSO0 header and debug\n"
     "logging switched off (no svcOutputDebugString). No .ips files are included because\n"
     "kaiHEN currently skips .ips patches on ZBIC-compressed NSOs (like OoTR's main).\n"
     "Press - and + together in-game to test opening the Mods menu (only needs GOT hooks).\n"),
]

KAIHEN_INSTALL = ("\nInstall: copy the kaihen folder in this zip to the root of the microSD card, merging\n"
                  "it with the one there. Only one test at a time: remove any previous subsdk1 first\n"
                  "(/kaihen/contents/0400486024dec000/exefs/subsdk1).\n"
                  "Game versions 1.0.0 and 1.1.1. Results: https://github.com/Kabosune/oot-remake-modding/issues/2\n")

NS2JB_BUILDS = [
    ("first-person-no-keyboard", "First Person (no keyboard)",
     [REPO / "mods/first-person/build.py", "--no-height-keys"],
     "Hardware test: First Person with no keyboard read at all. R3 toggles first person as usual;\n"
     "Link is always hidden (the ; key is gone with the keyboard).\n"),
    ("first-person-no-keyboard-no-hide", "First Person (no keyboard, no hide)",
     [REPO / "mods/first-person/build.py", "--no-height-keys", "--no-hide"],
     "Hardware test: First Person with no keyboard read and without hiding Link (he stays visible).\n"),
    ("mouse-grab-load-only", "Mouse Grab (load only)",
     [REPO / "mods/mouse-grab/build.py", "--bundle", "--define", "KAE_LOAD_ONLY"],
     "Hardware test: the module is loaded and does nothing. If the game boots and plays normally,\n"
     "loading the extra subsdk1 is fine on the console. Nothing visible changes in the game.\n"),
    ("mouse-grab-no-debug-log", "Mouse Grab (no debug log)",
     [REPO / "mods/mouse-grab/build.py", "--bundle", "--define", "KAE_NO_DEBUG_OUT"],
     "Hardware test: Mouse Grab with KaeGae Core's debug log switched off (it never calls\n"
     "svcOutputDebugString). Otherwise the same as the Core 0.3 Mouse Grab test build of 11 November.\n"),
]

NS2JB_INSTALL = ("\nInstall: copy the ns2jb-modloader folder in this zip to the root of the microSD card, merging\n"
                 "it with the one there. Only one test at a time: remove the previous test's files first\n"
                 "(ns2jb-modloader/exefs_patches/<its name>/ and ns2jb-modloader/contents/0400486024DEC000/).\n"
                 "Game version 1.1.1 only. Results: https://github.com/Kabosune/oot-remake-modding/issues/2\n")


def build_group(builds, install_note, **convert_kw):
    with tempfile.TemporaryDirectory() as tmp:
        for slug, name, cmd, note in builds:
            emu = Path(tmp) / f"{slug}.zip"
            subprocess.run([PY, *map(str, cmd), "--name", name, "--out", str(emu)], check=True,
                           stdout=subprocess.DEVNULL)
            files = ns2jb.convert(emu, OUT / f"{slug}.zip",
                                  f"{name} (Ocarina of Time, Switch 2)\n\n{note}{install_note}", **convert_kw)
            print(f"{slug}.zip")
            for f in files:
                print("  ", f)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--target", choices=("kaihen", "ns2jb", "all"), default="kaihen",
                   help="which hardware-test layout to build (default: kaihen)")
    a = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.target in ("kaihen", "all"):
        build_group(KAIHEN_BUILDS, KAIHEN_INSTALL, root="kaihen", lowercase_title=True, include_ips=False)
    if a.target in ("ns2jb", "all"):
        build_group(NS2JB_BUILDS, NS2JB_INSTALL)


if __name__ == "__main__":
    main()
