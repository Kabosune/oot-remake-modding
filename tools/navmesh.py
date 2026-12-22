#!/usr/bin/env python3
"""A flat navigation mesh (.bphnm, where enemies can walk) for a custom map: one rectangle.

The game's smallest room mesh, SageRoom's, is cut down in place to a single four-sided face. Its size, types and
offsets stay as they are; only the values below and the item counts change, so no Havok writer is needed. It's read
from the user's own dump. The offsets are for game version 1.1.1 and are checked first. In the game (21 and
22 Dec 2026) a Wolfos and Stalchildren walk on it and reach Link in the arena, a Wolfos on the island, and both on a block
world, 6 m above the arrival's height and 30 m away from it.

Layout, read from the game's files (22 Dec 2026): a 0x30-byte Phive header, then a Havok tagfile. Its ITEM section is
a list of (type and flags, offset in DATA, count), 12 bytes each.
"""
import struct

SAGE_ROOM = "Phive/NavMesh/SageRoom.Nin_Ounce_NVN2.bphnm.zs"
SIZE, DATA, ITEMS = 6964, 0x50, 0x1940
# item number: (offset in the file, bytes per element, SageRoom's count, a rectangle's count)
MESH, FACES, EDGES, VERTICES, CLUSTER, TREE, NODES = 3, 10, 11, 12, 16, 20, 21
LAYOUT = {MESH: (0xF0, None, 1, 1),
          FACES: (0x1D0, 12, 12, 1),
          EDGES: (0x260, 24, 51, 4),
          VERTICES: (0x730, 16, 27, 4),
          13: (0x8E0, 4, 24, 2),             # two numbers per face, all 0
          14: (0x940, 4, 51, 4),             # one number per edge, all 0
          CLUSTER: (0xAB0, None, 1, 1),
          18: (0xAD0, 4, 12, 1),             # each face's node in the coarse route map: 0
          TREE: (0xB40, None, 1, 1),
          NODES: (0xB90, 6, 23, 1)}


def flat(sage_room, lo, hi, y):
    """SageRoom's unpacked .bphnm -> the same file with one level face from lo (x, z) to hi (x, z), world metres."""
    b = bytearray(sage_room)
    if len(b) != SIZE or b[ITEMS - 4:ITEMS] != b"ITEM":
        raise ValueError("SageRoom's navmesh isn't the one from game version 1.1.1")
    for i, (at, size, count, new) in LAYOUT.items():
        if struct.unpack_from("<2I", b, ITEMS + 12 * i + 4) != (at - DATA, count):
            raise ValueError(f"SageRoom's navmesh isn't the one from game version 1.1.1 (item {i})")
        if size:
            b[at:at + size * count] = bytes(size * count)
            struct.pack_into("<I", b, ITEMS + 12 * i + 8, new)
    at = {i: v[0] for i, v in LAYOUT.items()}
    (x0, z0), (x1, z1) = lo, hi
    struct.pack_into("<iihh", b, at[FACES], 0, -1, 4, 0)                    # first edge, no user edges, 4 edges
    for k, (x, z) in enumerate([(x1, z0), (x1, z1), (x0, z1), (x0, z0)]):
        struct.pack_into("<4f", b, at[VERTICES] + 16 * k, x, y, z, 1.0)
    for k, (start, end) in enumerate([(2, 1), (1, 0), (0, 3), (3, 2)]):     # no neighbours; 4: every SageRoom edge's flag
        struct.pack_into("<5iI", b, at[EDGES] + 24 * k, start, end, -1, -1, -1, 4)
    struct.pack_into("<3f", b, at[MESH] + 0x80, x0 - 1, y - 1, z0 - 1)      # the mesh's bounds, a metre wider
    struct.pack_into("<3f", b, at[MESH] + 0x90, x1 + 1, y + 1, z1 + 1)
    struct.pack_into("<4f", b, at[CLUSTER], (x0 + x1) / 2, y, (z0 + z1) / 2, 0)
    struct.pack_into("<Q", b, at[TREE] + 0x28, 1)                           # one tree node, a leaf for face 0
    struct.pack_into("<8f", b, at[TREE] + 0x30, x0, y, z0, 1, x1, y, z1, 1)
    b[at[NODES]:at[NODES] + 6] = bytes((0, 0xFF, 0, 0, 0, 0))
    return bytes(b)
