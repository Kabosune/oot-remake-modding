# For agents working in this repo

Read this first, then the doc for your task. Working on custom maps? Start at [docs/handoff/README.md](docs/handoff/README.md).

## What this is

Research notes, tools and mods for the Ocarina of Time remake (Switch 2, 2026). Everything targets game version 1.1.1 unless a
page says otherwise. [README.md](README.md) lists the mods, the docs and the layout. Core mods are C; map mods are romfs data
built with Python.

## Rules

- **No game files, ever.** No dumps, executables, keys, saves or extracted assets, and nothing built from them (map mods
  included). Names, offsets and numbers are fine. The repo is public.
- **No personal details:** no user folders, local paths, emails or chat links in files or commit messages.
- **Never guess an address.** Check it against your own dump before using it. Module base is `0x80020000`, so
  file offset = address - `0x80020000`. Write down how you found it.
- **Say what was tested.** Keep "read from the files", "passes the tests" and "seen in the game" apart.
- **Licences:** the repo is MIT, except `mods/slopped-up-sloperina/`, `mods/web-shooters/`, `mods/movement-styles/` and `mods/emotes/` (GPL-3.0). Don't copy GPL or unlicensed code into the rest.
- **Ask KaboWabo before** starting the emulator, taking over the screen or keyboard, or changing how a released mod behaves.
  Never use their real emulator setup for tests; there is a separate copy for that.
- **One change per game test**, so a failure points at one cause.
- Fetch before you start and before you push. Merge `main` into a branch; don't rebase or force-push one that is pushed.
- Commits use the author name and GitHub noreply address already in `git log`. AI-assisted commits end with
  `Co-Authored-By: <model> <address>` and carry no session link.
- New mods claim their memory in [docs/memory-map.md](docs/memory-map.md).

## Local notes

KaboWabo's main checkout has a `project-notes/` folder that is never committed, so a new worktree doesn't have it.
`git worktree list` shows the main checkout first. Read `project-notes/STATUS.md` there for the whole project's state, and
`project-notes/map-work.md` for the map test setup on that PC. `project-notes/game-control.md` has the exact commands for running a game
test there; the method itself is in [docs/handoff/game-control.md](docs/handoff/game-control.md). Treat them as notes, and check what
may have changed.

## Tests without game files

`python3 tests/test_byml.py`, `test_zsmod.py`, `test_msbtmod.py`, `test_navmesh.py`, `test_emoteclip.py`, `test_emotepack.py`, `test_kaegae_tools.py`, `test_kaegae_symbols.py`,
`test_kaegae_unit.py` (needs clang), `test_course.py` (needs clang; run `maps/forest/make.py` first) and `test_kaegae_modules.py` (needs clang, lld, llvm and Unicorn). Python 3.11 or newer.
