# Blender trial scripts

Throwaway code behind [blender-import.md](../blender-import.md), kept as a starting point for a real importer. Paths are hard-coded:
output goes to `/tmp/w/spike`, and `conv.py` and `lim.py` expect branch `claude/project-thread-ylf9dj` checked out at `/tmp/w/isl`.

| Script | What it does |
|---|---|
| `make.py`, `make2.py` | Build a small test scene in Blender and export it as `.glb` (`pip install bpy`; 5.3.1 worked with Python 3.13). `make2.py` also moves and turns the spawn |
| `conv.py` | Turns that `.glb` into the map builder's input: a map file, OBJ and PNG |
| `lim.py` | Measures vertex rounding and collision file size |
