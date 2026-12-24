# Forest Course

A hard obstacle course in the trees for [Web Shooters](../web-shooters/README.md): seven sections that wind in from the edge of a walled wood to one
giant tree in the middle, with a finish 31 m up. A map of its own behind Kokiri Forest's Deku Tree door. Every model and texture is our own.

**Download: [`forest-course.zip`](https://github.com/Kabosune/oot-remake-modding/raw/main/releases/forest-course.zip)** (1.0.0). It has no game files in it, so it isn't ready to
play as it is: **one command makes the map from your own dump** ([steps](#installing-step-by-step)).

**Status, 23 December 2026: works in Fritchii v6.5 on 1.1.1.** KaboWabo has played it and is happy with it. Not tried: adult Link, the whole course in one go, a real Switch 2,
Longshot and game 1.0.0.

![The course from above, drawn outside the game](../../docs/images/forest-course.jpg)

## What you need

- Game version **1.1.1**, and the **romfs folder extracted from your own dump** of it (about 26 GB, with folders like `Pack`, `Banc` and `System` in it).
- [Python](https://www.python.org/downloads/) 3.11 or newer.
- [KaeGae Core](https://github.com/Kabosune/oot-remake-modding/raw/main/releases/kaegae-core.zip) 0.9.4 and
  [Web Shooters](https://github.com/Kabosune/oot-remake-modding/raw/main/releases/web-shooters.zip) 0.1.2, [installed](../web-shooters/README.md#installing) and switched on. The map
  loads without them, but then there is no way across. With Web Shooters 0.1.1 low webs drag Link over the ground here.

## Installing, step by step

For Windows. Press Enter after each command.

1. Unzip `forest-course.zip` into a folder with a short path, and open the folder `Forest Course` in it, the one with `build.py`. Click the address bar, type `cmd` and
   press Enter: a black window opens in that folder.
2. Get the four Python packages it needs (only the first time):

   ```
   python -m pip install numpy pillow zstandard astc-encoder-py
   ```

3. Make the map, with the path of your own romfs folder:

   ```
   python build.py --romfs "C:\path\to\your\romfs"
   ```

   It took about 7 minutes on the PC it was tried on, and is quiet for most of them. It checks the result, ends with `Done.` and says where the new folder `KaeGae Map - Forest Course` is.
4. Close the emulator and copy that folder into its `load\0400486024DEC000` folder (Fritchii: `%APPDATA%\fritchii\load\0400486024DEC000`).
5. Open the emulator and switch the map on in the game's Add-Ons.

**Keep the built folder to yourself:** it holds changed game files (26 MB). If `python` isn't found on Linux or a Mac, use `python3`. Only Windows has been tried.

## In the game

- **In:** the door to the Deku Tree in Kokiri Forest. While the map is on, that door leads here and not to the real Deku Tree.
- **Out:** right behind Link where he arrives. It leads back to Kokiri Forest.
- **The way:** shoot at the orange knots, from platform to platform. The [picture](#forest-course) shows the order, and [the course's page](../../docs/forest-course.md#the-route) every gap.
- **Falling** costs height, not the run: there is ground everywhere under the course, and ramps lead back up to most platforms.

The map has no buttons of its own. The ones of Web Shooters:

| | Controller | Keyboard and mouse |
|---|---|---|
| Put them on / take them off | L + D-pad right | F8 |
| Shoot a web (hold; let go to fly off) | ZR | left mouse button |
| Steer | left stick | |
| Swing camera on / off | L + D-pad left | F7 |
| Jump off a skid | A | Space |

## What doesn't go together with it

- **Other custom maps** (the arena, the island, your own): they change the same door, so use one at a time.
- **[Dark Deku Tree](../dark-deku-tree/README.md)**, and any other mod that changes `Pack/EnvPalette.pack` or has its own resource size table, so `KaeGae Built Files` too. Only one of the two
  would count. Switch them off while you play here.
- **[Mouse Grab](../mouse-grab/README.md)** uses the same mouse button as Web Shooters.

**To remove it,** leave the map, save outside, and switch it off or delete `KaeGae Map - Forest Course`. The Deku Tree's door is normal again.

## For modders

The map is [`maps/forest.toml`](../../maps/forest.toml) and [`maps/forest/make.py`](../../maps/forest/make.py), built with the [map builder](../../docs/map-builder.md). `build.py` only runs those
two; `pack.py` packs the zip from this repo's files. How it was sized and tested: [docs/forest-course.md](../../docs/forest-course.md).

The map made from this zip is byte for byte the one of the game tests (Python 3.13, numpy 2.5.5, pillow 13.0.0, zstandard 0.26.0, astc-encoder-py 0.1.12). Other versions of these may
pack the files a little differently.

## Credits

KaboWabo/Kabosune (me :3), AI assistance (Claude Opus 5.6).
