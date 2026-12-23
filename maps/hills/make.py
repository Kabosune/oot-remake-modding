#!/usr/bin/env python3
"""Make the three test maps for enemies on slopes: the arena with a 1 m platform, and one Wolfos on the floor beyond it.

    python3 maps/hills/make.py            writes maps/hills/made/h0.toml to h6.toml, two ramp models and ramp.png

    H1  a visible ramp (26.6 degrees) leads up to the platform. The Wolfos uses it
    H2  no visible ramp, a plain 1 m step; over it the game's own wall for enemies as a 45 degree ramp. The Wolfos stops there
    H3  H1 with a ramp of 45 degrees
    H4  H2 with the wall at 26.6 degrees
    H5  H1's ramp at 26.6 degrees, invisible and only for enemies, on a body of our own that isn't static
    H6  H5 at 45 degrees: what a block world would need at each step
    H0  no platform: two joined level faces. Only for finding out what is wrong if H1 fails

Then `python3 tools/kaemap.py build maps/hills/made/h1.toml --romfs <your dump's romfs> --out <dir>`. Everything here is our
own: no game files. The arena is maps/arena.toml without the low block in its middle. Needs numpy and pillow.

Metres; (0, 0, 0) is the ground under Link where he arrives, -z is ahead of him, y is up. Link climbs the platform's near
side (z -4), where there is no walking mesh; the ramp is on its far side, towards the Wolfos.
"""
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "made"
HALF, NEAR, FAR, TOP = 5.0, -4.0, -12.0, 1.0      # the platform: x -5 to 5, z -12 to -4, 1 m high
ROOM = 0.4                                        # metres the walking mesh stays away from drops, as in the game's meshes
RUN = 2.0                                         # metres the 26.6 degree ramps are long; the 45 degree ones are TOP long
FLOOR_END = -25.0                                 # where the floor's walking mesh ends, in front of the stage's stairs


def face(z0, y0, z1, y1):
    """A face across the platform's width (less ROOM a side), from z0 (the far end) to z1."""
    x = HALF - ROOM
    return f"[[{-x}, {y1}, {z1}], [{x}, {y1}, {z1}], [{x}, {y0}, {z0}], [{-x}, {y0}, {z0}]]"


def faces(*all_faces):
    return "enemy_faces = [\n    " + ",\n    ".join(all_faces) + "]\n"


def main():
    OUT.mkdir(exist_ok=True)
    arena = (HERE.parent / "arena.toml").read_text(encoding="utf-8").split("[[box]]")
    arena = [part for part in arena if "from = [-1, 0, -16]" not in part]
    head = arena[0].split('name = "Arena"')
    if len(arena) != 13 or len(head) != 2:
        raise SystemExit("maps/arena.toml has changed: check what is cut out of it here")
    rest = "[[box]]" + "[[box]]".join(arena[1:]).rstrip() + "\n"
    wolfos = '\n[[enemy]]\nactor = "Enemy_Wolfos"\nat = [0, 0, -20]\n'
    platform = f"\n[[box]]                         # the platform\nfrom = [{-HALF}, 0, {FAR}]\nto = [{HALF}, {TOP}, {NEAR}]\n"

    def ramp(file):
        return (f'\n[[mesh]]                        # the ramp\nfile = "{file}.obj"\n'
                '\n[[material]]\nname = "ramp"\nalbedo = "ramp.png"\nsurface = "wood"\n')

    def hidden(run, more=""):
        return (f"\n[[enemy_ramp]]                  # over the step, only for enemies\nfrom = [{-HALF}, 0, {FAR - run}]\n"
                f'to = [{HALF}, {TOP}, {FAR}]\nup = "+z"\n{more}')

    static = "static = true                   # the game's own wall: no collision in a new map, only for this test\n"

    def climb(run):
        return faces(face(FLOOR_END, 0, FAR - run, 0), face(FAR - run, 0, FAR, TOP), face(FAR, TOP, NEAR - ROOM, TOP))

    maps = {"h0": (faces(face(FLOOR_END, 0, FAR - RUN, 0), face(FAR - RUN, 0, NEAR - ROOM, 0)), ""),
            "h1": (climb(RUN), platform + ramp("ramp")),
            "h2": (climb(TOP), platform + hidden(TOP, static)),
            "h3": (climb(TOP), platform + ramp("ramp45")),
            "h4": (climb(RUN), platform + hidden(RUN, static)),
            "h5": (climb(RUN), platform + hidden(RUN)),
            "h6": (climb(TOP), platform + hidden(TOP))}
    for name, (mesh, more) in maps.items():
        text = head[0] + 'name = "Arena"\n' + mesh + head[1] + rest + more + wolfos
        (OUT / f"{name}.toml").write_text(text, encoding="utf-8", newline="\n")
    # the ramp's slope and its two sides; the platform covers its back
    for file, run in (("ramp", RUN), ("ramp45", TOP)):
        corners = [(-HALF, 0, FAR - run), (HALF, 0, FAR - run), (HALF, TOP, FAR), (-HALF, TOP, FAR), (-HALF, 0, FAR), (HALF, 0, FAR)]
        lines = [f"v {x} {y} {z}" for x, y, z in corners] + ["usemtl ramp", "f 4 3 2 1", "f 4 1 5", "f 3 6 2"]
        (OUT / f"{file}.obj").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    grain = np.random.default_rng(1).normal(0, 7, (128, 1, 1)) + np.random.default_rng(2).normal(0, 4, (128, 128, 1))
    Image.fromarray(np.clip(np.array([112, 74, 44]) + grain, 0, 255).astype(np.uint8)).save(OUT / "ramp.png")
    print(f"wrote {', '.join(f'{n}.toml' for n in maps)}, ramp.obj, ramp45.obj and ramp.png to {OUT}")


if __name__ == "__main__":
    main()
