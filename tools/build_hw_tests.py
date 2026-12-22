#!/usr/bin/env python3
"""Build the real-hardware test zips for issue #2 into releases/hardware-test/.

    python3 tools/build_hw_tests.py                   # kaiHEN Switch 2 test builds (default)
    python3 tools/build_hw_tests.py --target ns2jb    # legacy ns2jb-modloader test builds
    python3 tools/build_hw_tests.py --target all      # both

kaiHEN builds (SD layout: /kaihen/contents/0400486024dec000/exefs/subsdk1):

  kaegae-core-<version>-kaihen            The subsdk1 of releases/kaegae-core.zip, byte for byte, without the .ips
                                          files (step 1 of the test plan in docs/switch2-hardware.md)
  kaegae-core-<version>-kaihen-load-only  The same source with KAE_LOAD_ONLY: its start returns at once (step 2)

The older kaegae-core-kaihen-load-only.zip and kaegae-core-kaihen-no-debug-log.zip (Core 0.9.2) are outdated.
They stay as they are because issue #2 links to them; nothing here builds them any more.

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
import kaemod  # noqa: E402
import ns2jb  # noqa: E402

OUT = REPO / "releases" / "hardware-test"
PY = sys.executable

VERSION = kaemod.core_version()
KAIHEN_FOLDER = "/kaihen/contents/0400486024dec000"
KAIHEN_INSTALL = (f"\nBefore: close the game and take these off the microSD card (move them to a computer to keep them):\n"
                  f"  {KAIHEN_FOLDER}/   the whole folder, with any older subsdk1 or main in it\n"
                  "  /kaihen/exefs_patches/   only the folders in it that hold KaeGae or First Person patches\n"
                  "Then copy the kaihen folder in this zip to the root of the card, merging it with the one there.\n"
                  f"The module has to end up at {KAIHEN_FOLDER}/exefs/subsdk1\n"
                  "Only one test at a time. The plan, and what each result means:\n"
                  "https://github.com/Kabosune/oot-remake-modding/blob/main/docs/switch2-hardware.md#4-tests-for-the-tester\n"
                  "Results: https://github.com/Kabosune/oot-remake-modding/issues/2\n")
KAIHEN_CORE = (f"kaegae-core-{VERSION}-kaihen", f"KaeGae Core {VERSION} for kaiHEN, test step 1",
               f"The released KaeGae Core {VERSION} (the same module as in kaegae-core.zip), without its .ips files:\n"
               "kaiHEN skips those for this game. So the hook points are off and most mods don't run with it.\n"
               "Not tried on a console yet.\n"
               "Test: start the game, load a save, press - and + together. The Mods menu should open.\n")
KAIHEN_LOAD_ONLY = (f"kaegae-core-{VERSION}-kaihen-load-only", f"KaeGae Core {VERSION} for kaiHEN, test step 2 (load only)",
                    "Only needed if step 1 crashes at the logo. The same Core, but its start returns at once, so it does\n"
                    "nothing: no Mods menu, nothing to see. Not tried on a console yet.\n"
                    "Test: does the game start and play as normal?\n")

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


def build_kaihen():
    layout = dict(root="kaihen", lowercase_title=True, include_ips=False)
    with tempfile.TemporaryDirectory() as tmp:
        load_only = Path(tmp) / "load-only.zip"
        subprocess.run([PY, str(REPO / "tools/kaemod.py"), "--define", "KAE_LOAD_ONLY", "--out", str(load_only)], check=True,
                       stdout=subprocess.DEVNULL)
        for source, (slug, title, note) in ((REPO / "releases/kaegae-core.zip", KAIHEN_CORE), (load_only, KAIHEN_LOAD_ONLY)):
            files = ns2jb.convert(source, OUT / f"{slug}.zip", f"{title} (Ocarina of Time, Switch 2)\n\n{note}{KAIHEN_INSTALL}",
                                  **layout)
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
        build_kaihen()
    if a.target in ("ns2jb", "all"):
        build_group(NS2JB_BUILDS, NS2JB_INSTALL)


if __name__ == "__main__":
    main()
