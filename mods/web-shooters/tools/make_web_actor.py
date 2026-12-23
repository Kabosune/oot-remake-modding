#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Makes the romfs part of Web Shooters' real webs: the actor KaeGae_WebThread, which has no model and only owns the thread
a Skulltula hangs from. The mod (src/strand.c, web_opt_real) asks for it by name, starts the game's effect "HangingWeb" on it
and stretches that between Link's hand and the wall.

    python3 mods/web-shooters/tools/make_web_actor.py <your 1.1.1 romfs> <mod folder> [--on-top-of <another mod's romfs>]

It reads the files of your own game and writes <mod folder>/romfs/. The output is made from game files: never put it in the
repo, and don't share it. ActorInfo, GameActorInfo and the size table are whole files, so two mods that change them can't be
used side by side; --on-top-of starts from the other mod's copies (a custom map, say) and keeps its changes.
Without this part the mod draws its webs itself. Needs: pip install zstandard
"""
import argparse, bisect, pathlib, struct, sys, zlib

REPO = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'tools'))
import byml, zsmod, zstool  # noqa: E402

NAME = 'KaeGae_WebThread'
EFFECTS = 'Enemy_Skulltula'                              # whose effects it may start
BASE = 'EftLoc_BottomOfTheWell_Bubble_PoisonBog_00'      # an actor of the game that is only an effect
FAR = 'EftLoc_BasicThunder_00'                           # its ActorInfo row: an effect that stays loaded far away
PACK = 'Pack/Actor/{}.pack.zs'
ACTORINFO = 'RSDB/ActorInfo.Product.111.rstbl.byml.zs'
GAMEACTORINFO = 'RSDB/GameActorInfo.Product.111.rstbl.byml.zs'
SIZES = 'System/Resource/ResourceSizeTable.Product.111.Nin_Ounce_NVN2.rsizetable.zs'
HEAP = 0x10000                                           # the small effect actors have 6 to 11 KB; two threads need more


def make_files(files):
    """{path in the pack: bytes} of BASE -> those of our actor."""
    out = {}
    for path, raw in files.items():
        value = byml.loads(raw)
        if path.startswith('Actor/'):
            parts = value['Components']
            parts['ELinkRef'] = parts['ELinkRef'].replace(BASE, NAME)
            parts['PreActorSettingRef'] = '?ActorSystem/PreActorSetting/ActorOnly.game__actor__PreActorSetting.bgyml'
            parts['GameLifeConditionRef'] = '?ActorSystem/GameLifeCondition/Landmark05km.game__actor__LifeCondition.bgyml'
        elif path.startswith('Component/ELink/'):
            value['UserName'] = EFFECTS
        else:
            raise ValueError(f'{BASE} has a part this tool does not know: {path}')
        out[path.replace(BASE, NAME)] = byml.dumps(value)
    if len(out) != 2:
        raise ValueError(f'{BASE} should have two parts, not {len(out)}')
    return out


def add_row(rows, row):
    """The table with the row in its place (the game searches by __RowId, in order); an older one of ours goes."""
    rows = [r for r in rows if r['__RowId'] != row['__RowId']]
    ids = [r['__RowId'] for r in rows]
    if ids != sorted(ids):
        raise ValueError('the table is not sorted by __RowId')
    rows.insert(bisect.bisect_left(ids, row['__RowId']), row)
    return rows


def actor_row(rows):
    row = dict(next(r for r in rows if r['__RowId'] == FAR))
    row.pop('SLinkUserName', None)
    row.update(__RowId=NAME, ELinkUserName=EFFECTS, InstanceHeapSize=type(row['InstanceHeapSize'])(HEAP))
    return row


class Sizes:
    """The resource size table: how much memory each file may take. A file without an entry crashes the game."""
    def __init__(self, raw):
        if raw[:6] != b'RESTBL' or struct.unpack_from('<I', raw, 6)[0] != 1:
            raise ValueError('not a size table')
        n = struct.unpack_from('<I', raw, 14)[0]
        self.head, self.tail = bytearray(raw[:22]), bytes(raw[22 + 8 * n:])
        self.rows = dict(struct.unpack_from('<II', raw, 22 + 8 * i) for i in range(n))

    def get(self, path):
        return self.rows.get(zlib.crc32(path.removesuffix('.zs').encode()), 0)

    def need(self, path, size):
        self.rows[zlib.crc32(path.removesuffix('.zs').encode())] = max(self.get(path), size + 7 & ~7)

    def dump(self):
        struct.pack_into('<I', self.head, 14, len(self.rows))
        return bytes(self.head) + b''.join(struct.pack('<II', *r) for r in sorted(self.rows.items())) + self.tail


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('romfs', type=pathlib.Path)
    ap.add_argument('out', type=pathlib.Path)
    ap.add_argument('--on-top-of', type=pathlib.Path)
    args = ap.parse_args()
    if REPO == args.out.resolve() or REPO in args.out.resolve().parents:
        sys.exit('the output is made from game files: pick a folder outside the repo')
    dicts = zsmod.dicts_by_id(args.romfs / 'Pack/ZsDic.pack.zs')

    def read(rel, other=True):
        path = args.on_top_of / rel if other and args.on_top_of and (args.on_top_of / rel).is_file() else args.romfs / rel
        if not path.is_file():
            sys.exit(f'{path} is missing: this needs the romfs of version 1.1.1')
        return zsmod.unzs(path.read_bytes(), dicts)      # (bytes, dictionary)

    base, did = read(PACK.format(BASE), False)
    sarc = zstool.Sarc(base)
    old = {str(n): bytes(sarc.read(n)) for n in sarc.names()}
    new = make_files(old)
    pack = zsmod.sarc_pack(new, like=base)
    sizes = Sizes(read(SIZES)[0])
    vanilla = Sizes(read(SIZES, False)[0])
    for path in old:
        name = path.replace(BASE, NAME)
        sizes.need(name, (vanilla.get(path) or 4096) + max(0, len(new[name]) - len(old[path])) + 1024)
    sizes.need(PACK.format(NAME), max(vanilla.get(PACK.format(BASE)), len(pack)) + 1024)
    done = {PACK.format(NAME): (pack, did)}
    for rel, make in ((ACTORINFO, actor_row), (GAMEACTORINFO, lambda rows: {'__RowId': NAME})):
        raw, table_did = read(rel)
        rows = byml.loads(raw)
        data = byml.dumps(add_row(rows, make(rows)))
        sizes.need(rel, max(vanilla.get(rel) + max(0, len(data) - len(read(rel, False)[0])), len(data)) + 512)
        done[rel] = (data, table_did)
    done[SIZES] = (sizes.dump(), read(SIZES)[1])
    for rel, (data, d) in done.items():
        path = args.out / 'romfs' / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(zsmod.zs(data, d, dicts))
        if zsmod.unzs(path.read_bytes(), dicts)[0] != data:
            sys.exit(f'{path}: does not read back')
        print(f'{rel}: {len(data)} bytes')
    print('done: switch the mod\'s "real webs" on to use it')


if __name__ == '__main__':
    main()
