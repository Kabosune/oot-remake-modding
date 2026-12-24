Forest Course 1.0.0 (Ocarina of Time remake, Switch 2, game version 1.1.1)

A hard obstacle course in the trees, made for the Web Shooters mod. This download has no game files in it:
your computer makes the map from your own dump of the game.

You need
  - game version 1.1.1 and the romfs folder extracted from your own dump of it (about 26 GB)
  - Python 3.11 or newer
  - KaeGae Core 0.9.4 and Web Shooters 0.1.2, installed and switched on

Install (Windows; press Enter after each command)
  1. Unzip this download into a folder with a short path. Open the folder "Forest Course" that has build.py in it,
     click the address bar, type cmd and press Enter.
  2. python -m pip install numpy pillow zstandard astc-encoder-py
  3. python build.py --romfs "C:\path\to\your\romfs"
     It takes about 7 minutes and is quiet for most of them. It ends with "Done." and the place of a new folder: KaeGae Map - Forest Course
  4. Close the emulator and copy the folder "KaeGae Map - Forest Course" into its load\0400486024DEC000 folder
     (Fritchii: %APPDATA%\fritchii\load\0400486024DEC000).
  5. Open the emulator and switch the map on in the game's Add-Ons.
Keep the built folder to yourself: it holds changed game files.

In the game
  - Way in: the door to the Deku Tree in Kokiri Forest. Way out: right behind Link where he arrives.
  - L + D-pad right puts the web shooters on. Hold ZR to shoot a web and swing, let go to fly off.
    Shoot at the orange knots.

Don't use it together with another custom map, Dark Deku Tree, or another mod that has its own size table or changes
Pack/EnvPalette.pack. To remove it, leave the map, save, and switch it off or delete its folder.

Everything else: https://github.com/Kabosune/oot-remake-modding/blob/main/mods/forest-course/README.md
Licence: MIT (LICENSE). An unofficial fan project, not affiliated with or endorsed by Nintendo.
