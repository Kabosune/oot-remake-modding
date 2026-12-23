#!/usr/bin/env python3
"""Make the test maps for enemies on slopes and block hills: the arena with a platform or a hill, and one Wolfos beyond it.

    python3 maps/hills/make.py            writes the maps, two ramp models and ramp.png to maps/hills/made

    H1  a visible ramp (26.6 degrees) leads up to the platform
    H3  H1 with a ramp of 45 degrees
    H5  H1's ramp at 26.6 degrees, invisible and only for enemies
    H6  H5 at 45 degrees: what a block world needs at each step
    K1  H6 with its walking mesh cut into 36 faces: too many for SageRoom's file, so tools/navfile.py writes it, with three route groups
    K2  a hill of 1 m blocks with `[enemy_hills]`: three steps in a row on all sides, inner and outer corners, a path two blocks
        wide between walls to one platform and a path one block wide to another

H1 to H6 work in the game (22 Dec 2026): the Wolfos goes up and down. Three more are gone: H0 (no slope) wasn't needed, and H2 and
H4 used the game's own wall for enemies, which most likely has no collision in a new map (docs/map-builder.md). K1 and K2 haven't been in the game yet.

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


def pieces(z0, y0, z1, y1, across, along):
    """The same as `face`, cut into across x along faces."""
    if across == along == 1:
        return [face(z0, y0, z1, y1)]
    x = [round(-(HALF - ROOM) + 2 * (HALF - ROOM) * i / across, 4) for i in range(across + 1)]
    z = [round(z0 + (z1 - z0) * i / along, 4) for i in range(along + 1)]
    return [f"[[{a}, {y1}, {d}], [{b}, {y1}, {d}], [{b}, {y0}, {c}], [{a}, {y0}, {c}]]"
            for c, d in zip(z, z[1:]) for a, b in zip(x, x[1:])]


# K2's hill: (corner, corner, what). Link comes from +z, the Wolfos starts beyond it
HILL = [((-6, 0, -20), (6, 1, -11), "the hill: three steps in a row on every side"), ((-5, 0, -19), (5, 2, -12), None), ((-4, 0, -18), (4, 3, -13), None),
        ((-2, 0, -22), (2, 1, -20), "a spur: two inner corners"),
        ((-4, 0, -13), (-2, 3, -7), "a path two blocks wide, between two walls, to platform A"), ((-5, 0, -12), (-4, 5, -8), None), ((-2, 0, -12), (-1, 5, -8), None),
        ((-6, 0, -7), (-2, 3, -3), None),
        ((3, 0, -13), (4, 3, -7), "a path one block wide to platform B: too narrow for the Wolfos"), ((3, 0, -7), (7, 3, -3), None)]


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

    def hidden(run):
        return (f"\n[[enemy_ramp]]                  # over the step, only for enemies\nfrom = [{-HALF}, 0, {FAR - run}]\n"
                f'to = [{HALF}, {TOP}, {FAR}]\nup = "+z"\n')

    def climb(run, across=1, along=1):
        return faces(*(p for args, n in (((FLOOR_END, 0, FAR - run, 0), along), ((FAR - run, 0, FAR, TOP), 1),
                                         ((FAR, TOP, NEAR - ROOM, TOP), along - 2 if along > 2 else 1)) for p in pieces(*args, across, n)))

    maps = {"h1": (climb(RUN), platform + ramp("ramp")),
            "h3": (climb(TOP), platform + ramp("ramp45")),
            "h5": (climb(RUN), platform + hidden(RUN)),
            "h6": (climb(TOP), platform + hidden(TOP)),
            "k1": (climb(TOP, 4, 5), platform + hidden(TOP))}
    for name, (mesh, more) in maps.items():
        text = head[0] + 'name = "Arena"\n' + mesh + head[1] + rest + more + wolfos
        (OUT / f"{name}.toml").write_text(text, encoding="utf-8", newline="\n")
    hill = "".join(f"\n[[box]]{f'                         # {what}' if what else ''}\nfrom = {list(lo)}\nto = {list(hi)}\n" for lo, hi, what in HILL)
    text = head[0] + 'name = "Arena"\nenemy_hills = {}\n' + head[1] + rest + hill + '\n[[enemy]]\nactor = "Enemy_Wolfos"\nat = [4, 0, -23.5]\n'
    (OUT / "k2.toml").write_text(text, encoding="utf-8", newline="\n")
    # the ramp's slope and its two sides; the platform covers its back
    for file, run in (("ramp", RUN), ("ramp45", TOP)):
        corners = [(-HALF, 0, FAR - run), (HALF, 0, FAR - run), (HALF, TOP, FAR), (-HALF, TOP, FAR), (-HALF, 0, FAR), (HALF, 0, FAR)]
        lines = [f"v {x} {y} {z}" for x, y, z in corners] + ["usemtl ramp", "f 4 3 2 1", "f 4 1 5", "f 3 6 2"]
        (OUT / f"{file}.obj").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    grain = np.random.default_rng(1).normal(0, 7, (128, 1, 1)) + np.random.default_rng(2).normal(0, 4, (128, 128, 1))
    Image.fromarray(np.clip(np.array([112, 74, 44]) + grain, 0, 255).astype(np.uint8)).save(OUT / "ramp.png")
    print(f"wrote {', '.join(f'{n}.toml' for n in [*maps, 'k2'])}, ramp.obj, ramp45.obj and ramp.png to {OUT}")


if __name__ == "__main__":
    main()
