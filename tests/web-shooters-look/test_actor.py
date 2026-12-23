#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Tests mods/web-shooters/tools/make_web_actor.py on made-up files. With a romfs and the tool's output it checks those too:

    python3 tests/web-shooters-look/test_actor.py [<1.1.1 romfs> <the tool's mod folder>]
"""
import pathlib, struct, sys, zlib

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / 'mods/web-shooters/tools'), str(REPO / 'tools')]
import byml, zsmod, zstool  # noqa: E402
import make_web_actor as m  # noqa: E402


def raises(f, *a):
    try:
        f(*a)
    except ValueError:
        return True
    return False


def made_up():
    param = {'Components': {'ELinkRef': f'?Component/ELink/{m.BASE}.bgyml', 'PreActorSettingRef': '?x', 'GameLifeConditionRef': '?y', 'LODRef': '?z'}}
    files = {f'Actor/{m.BASE}.bgyml': byml.dumps(param), f'Component/ELink/{m.BASE}.bgyml': byml.dumps({'UserName': m.BASE})}
    new = m.make_files(files)
    assert sorted(new) == [f'Actor/{m.NAME}.bgyml', f'Component/ELink/{m.NAME}.bgyml']
    parts = byml.loads(new[f'Actor/{m.NAME}.bgyml'])['Components']
    assert parts['ELinkRef'] == f'?Component/ELink/{m.NAME}.bgyml' and 'ActorOnly' in parts['PreActorSettingRef'] and parts['LODRef'] == '?z'
    assert byml.loads(new[f'Component/ELink/{m.NAME}.bgyml']) == {'UserName': 'Enemy_Skulltula'}
    assert raises(m.make_files, {**files, 'AI/x.ainb': byml.dumps({'a': 1})}) and raises(m.make_files, {})

    rows = [{'__RowId': 'A'}, {'__RowId': m.FAR, 'InstanceHeapSize': 5, 'SLinkUserName': 's', 'ELinkUserName': 'e'}, {'__RowId': 'Z'}]
    row = m.actor_row(rows)
    assert row == {'__RowId': m.NAME, 'InstanceHeapSize': m.HEAP, 'ELinkUserName': 'Enemy_Skulltula'} and rows[1]['SLinkUserName'] == 's'
    once = m.add_row(rows, row)
    assert [r['__RowId'] for r in once] == ['A', m.FAR, m.NAME, 'Z'] and m.add_row(once, row) == once
    assert raises(m.add_row, rows[::-1], row)

    entries = sorted((zlib.crc32(p.encode()), s) for p, s in {'a/b.byml': 800, 'c.byml': 16}.items())
    raw = b'RESTBL' + struct.pack('<IIII', 1, 160, 2, 1) + b''.join(struct.pack('<II', *e) for e in entries) + b'n' * 164
    sizes = m.Sizes(raw)
    assert sizes.dump() == raw and sizes.get('a/b.byml.zs') == 800
    sizes.need('a/b.byml.zs', 100); sizes.need('c.byml', 17); sizes.need('new.zs', 9)
    back = m.Sizes(sizes.dump())
    assert (back.get('a/b.byml'), back.get('c.byml'), back.get('new')) == (800, 24, 16) and back.tail == b'n' * 164
    assert list(back.rows) == sorted(back.rows) and raises(m.Sizes, b'nothing like it at all......')


def real(romfs, out):
    dicts = zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
    read = lambda root, rel: zsmod.unzs((root / rel).read_bytes(), dicts)[0]
    for rel in (m.ACTORINFO, m.GAMEACTORINFO):
        old, new = byml.loads(read(romfs, rel)), byml.loads(read(out / 'romfs', rel))
        assert [r for r in new if r['__RowId'] != m.NAME] == old and len(new) == len(old) + 1, rel
    old, new = m.Sizes(read(romfs, m.SIZES)), m.Sizes(read(out / 'romfs', m.SIZES))
    assert new.tail == old.tail and all(new.rows[k] >= v for k, v in old.rows.items())
    assert len(new.rows) == len(old.rows) + 3
    sarc = zstool.Sarc(read(out / 'romfs', m.PACK.format(m.NAME)))
    assert all(new.get(n) > len(sarc.read(n)) for n in sarc.names()) and len(sarc.names()) == 2
    for rel in (m.PACK.format(m.NAME), m.ACTORINFO, m.GAMEACTORINFO):
        assert new.get(rel) >= len(read(out / 'romfs', rel)), rel
    print('the made files: ok, only the new actor was added')


made_up()
print('actor tool: ok')
if len(sys.argv) == 3:
    real(*map(pathlib.Path, sys.argv[1:]))
