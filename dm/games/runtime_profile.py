"""The bounded Android runtime-profile ABI. No game-specific patches are inferred."""
import json
import re

# Values exported by game.header_one, with the same meaning as compiled profiles.
# Bounds also generate the native loader checks (bytes for memory quantities).
NUMBERS = {
    'PROGRAM_ID': (1, 0xffffffffffffffff), 'NMOD': (1, 16),
    'MEM_RESERVE': (0x40000000, 0x1000000000),
    'MEM_ALIAS': (0, 0x1000000000), 'MEM_STACK': (0x10000, 0x40000000),
    'APP_POOL': (0x10000000, 0x400000000), 'SYS_RESOURCE': (0, 0x40000000),
    'CORE_MASK': (1, 0xff), 'PAD_LAYOUT': (0, 2), 'OPMODE': (0, 1),
}
STRINGS = ('ID', 'NAME', 'ROMFS_MARKER')
FIELDS = set(NUMBERS) | set(STRINGS) | {'MODULES'}
SCHEMA = 'foxstream-profile-1'


def export(g, directory):
    import game
    if not re.fullmatch(r'(01|04)[0-9A-F]{14}', g.id) or int(g.id[-2:], 16):
        raise ValueError('runtime profiles require an AArch64 main program title ID')
    values = dict(re.findall(r'^#define DM_GAME_(\w+) (.+)$', game.header_one(g), re.M))
    lines = ['schema\t' + SCHEMA]
    for key in sorted(FIELDS):
        if key == 'MODULES':
            modules = g.words('modules')
            if len(modules) > 16 or 'main' not in modules or any(not re.fullmatch(r'main|sdk|subsdk\d{1,2}', m) for m in modules):
                raise ValueError('unsupported runtime module list')
            value = ' '.join(modules)
        elif key in STRINGS:
            value = json.loads(values[key])
        else:
            value = str(int(values[key].removesuffix('ull'), 0))
            lo, hi = NUMBERS[key]
            if not lo <= int(value) <= hi:
                raise ValueError(f'{key} is outside the runtime profile bounds')
        if any(ord(c) < 32 for c in value) or len(value.encode('utf-8')) > 1024:
            raise ValueError(f'invalid runtime profile text: {key}')
        lines.append(key + '\t' + value)
    reserve, alias, stack = (int(values[k].removesuffix('ull'), 0) for k in ('MEM_RESERVE', 'MEM_ALIAS', 'MEM_STACK'))
    if alias + stack + 0x10000000 >= reserve:
        raise ValueError('runtime memory partition has no heap region')
    build_rows = []
    for version, row in g.builds().items():
        if not version.isdigit(): raise ValueError('invalid version')
        modules = [f'{m}={bid}' for m, bid in row.items() if m != 'display']
        if any(not re.fullmatch(r'(main|sdk|subsdk\d{1,2})=[0-9a-f]{32,64}', m) for m in modules):
            raise ValueError('invalid module build ID')
        build_rows.append(version + ' ' + ' '.join(modules))
    directory.mkdir(parents=True, exist_ok=True)
    def put(name, text):
        path = directory / name
        pending = path.with_suffix('.partial')
        pending.write_text(text, encoding='utf-8')
        pending.replace(path)
    put('native.tsv', '\n'.join(lines) + '\n')
    # Written last: publication marker consumed by the launcher only after both files exist.
    put('launcher.tsv', '\t'.join((g.id, g.get('name'), '0', '', ';'.join(build_rows), '', 'bring-up')) + '\n')


def generic(game, root, sw2):
    g = object.__new__(game.Game)
    g.id = ('04' if sw2 else '01') + '0' * 14
    g.dir = root / '.runtime-defaults' / g.id  # deliberately no shader recipes or game cuts
    g.rows = [(k, [v]) for k, v in {
        'title_id': g.id, 'program_id': g.id, 'name': 'Unlisted game',
        'modules': 'main sdk', 'romfs_marker': '', 'mem_reserve': '0x140000000',
        'mem_alias': '0x10000000', 'mem_stack': '0x10000000',
        'app_pool': '0x240000000' if sw2 else '0xCD500000',
    }.items()]
    g.rows.append(('build', ['0', '?', 'main=' + '0' * 32]))
    return g
