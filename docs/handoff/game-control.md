# Running a game test without hands

How the arena and island tests were driven on 21 December 2026: an agent started a separate copy of the emulator, played recorded
controller input, and looked at screenshots. It used only PowerShell and Python on Windows, with Fritchii v6.5 and game version 1.1.1.
The scripts are on KaboWabo's PC, not in the repo. This page is enough to use them safely or to write your own.

You need a shell on the PC that has the emulator and the game, Python with Pillow, and a model that can look at PNG files. A cloud
agent can build and check maps, but not run them.

## Rules

- **Ask the owner first, every time.** A test takes the screen and the focus until it ends, and nobody else can use the PC. A long idle
  time isn't permission: a call or a game with a controller doesn't count as input.
- **Only a separate copy of the emulator, never the real one.**
- **One driver at a time.** Check whether a copy is already running, and whose it is, before starting or closing anything.
- Stop when someone uses the PC, when another window comes to the front, when a file of the real setup changes, or after three failed
  tries at one step. Say what the last screenshot showed.

## The separate copy

- Copy the emulator's folder and put a `user` folder beside the program. That copy then keeps its own settings, saves, mods and log.
- Copied settings can still name the real folders by full path. In `user/config/qt-config.ini`, point `nand_directory`,
  `sdmc_directory`, `load_directory`, `dump_directory` and `tas_directory` at the copy. Turn `tas_enable` on and `tas_loop` off.
- Record size, time and hash of the real folders before the first start, and compare after every run.
- At each start, check that the copy writes its own `user/log/eden_log.txt` and the real log stays untouched. If not, close it at once.
- Remember the process number you started, and only ever close that one.

## Input

All game input goes through the emulator's scripted input (TAS), so no controller or simulated typing is needed. Write a file to
`user/tas/script0-1.txt`, bring the window to the front, press Ctrl+F6 (reload), then Ctrl+F5 (start). One line per frame, 60 a second:

```
30 KEY_A 0;0 0;0
36 NONE 0;0 0;0
```

That is frame, buttons, left stick, right stick. Sticks go from -32767 to 32767, up and forward positive. Join buttons with `;`, as in
`KEY_ZL;KEY_DUP`. Frames that aren't listed have nothing pressed. Hold a tap for 6 frames and let go for 14; Slopped Up Sloperina's
menu repeats a button held for 12, and at about 45 FPS it sometimes counted a 6-frame tap twice; 3 frames were reliable there.

Before each step, check that nobody has used the mouse or keyboard since your last one (`GetLastInputInfo`), and that the window in
front belongs to your process.

## Looking

- Copy the window's area from the screen after each step, look at the picture, then choose the next step. Never play several menu
  steps blindly: a recorded warp through a menu once went to the Market, and the game froze.
- Slopped Up Sloperina's watches show Link's x, y, z, facing, speed and camera angle. Map coordinates are those numbers minus
  (0.219, 101.0, 14.711), for maps from the map builder.
- World Tools shows the clock and sets the time.
- "Game: n FPS" in the bottom bar is the game's speed. In a freeze another number can still say 60.

## One test

1. With the copy closed, put one map in `user/load/0400486024DEC000`, next to KaeGae Core, Slopped Up Sloperina and World Tools. Move
   the other map out; don't delete it.
2. Start the copy and wait for the launcher or the title screen (15 to 25 seconds before the first look). A new mod can be listed
   switched off: look for `DisableNewMods` in the log, close the copy, and take the mod off `[DisabledAddOns]` in `qt-config.ini`.
3. Load a save that stands in front of the Deku Tree door as a child. The save list is sorted by time and leaving a map saves
   automatically, so check the row before pressing A. In the game, the load question starts on Cancel.
4. Wait until the position shows; the screen can stay black for more than 18 seconds. Then hold forward until Link is through the door.
5. **Loaded:** position near 0.22, 101.00, 14.08, hearts and item icon on screen, and a short walk changes the position.
   **Improper loading:** black, no control. The pause menu isn't drawn then and has Save above Load, so restart the copy. **Freeze:** "Game: 0 FPS", and `Hang report` or repeated `Pulse: 0 frames` in the log.
6. When testing the way out, let go of the stick as the screen fades. Holding it walks Link straight back in.
7. Close your copy, read its log for new kinds of errors, and compare the real folders again.

Harmless in the log, seen in good runs too: `ReportUnmappedRead`, `aes_util`, `Cannot decrypt`, `GPU split owner`, `Unmapped Write64`.

**Not tried:** a locked or sleeping screen.
