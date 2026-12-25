#!/usr/bin/env python3
"""FoxStream Toolchain & ABI Integrity Verifier.

Checks (or syncs with `--sync`) that:
  1. `dm/gfx/tools/dmsh_xlate_bin/*.dll` match the in-repo C# sources (`XlateSourceSha`)
  2. `dm/gfx/tools/dmsh_chain.lock` matches the shipped DLL fingerprints
  3. `dm/gfx/nvn/dmsh_chain.h` and `dm/gfx/nvn/dmsh_chain_vk.h` match the computed hashes
  4. `dm/gfx/nvn/dmsh_abi_vk.h` pool bindings match `dm/gfx/vk_android/vka_tex.c`
  5. `android/host/catalog.py` succeeds across all shipped game profiles
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / 'dm/gfx/tools'
sys.path.insert(0, str(TOOLS))


def read_define(path: Path, name: str) -> str | None:
    if not path.is_file():
        return None
    m = re.search(rf'#define\s+{re.escape(name)}\s+"([^"]+)"', path.read_text(encoding='utf-8'))
    return m.group(1) if m else None


def sync_all(rebuild_dotnet: bool = False) -> int:
    import dmsh_chain
    import tool_lock

    if rebuild_dotnet:
        src_sha = dmsh_chain.xlate_source_sha()
        csproj = TOOLS / 'dmsh_xlate/dmsh_xlate.csproj'
        print(f'[sync] Building dmsh_xlate.csproj (XlateSourceSha={src_sha}) ...')
        r = subprocess.run(['dotnet', 'build', str(csproj), '-c', 'Release', f'-p:XlateSourceSha={src_sha}', '-v', 'minimal'], cwd=ROOT)
        if r.returncode != 0:
            return r.returncode
        out_dir = TOOLS / 'dmsh_xlate/bin/Release/net10.0'
        bin_dir = TOOLS / 'dmsh_xlate_bin'
        for fn in ('dmsh_xlate.dll', 'dmsh_xlate.pdb', 'Ryujinx.Graphics.Shader.dll', 'Ryujinx.Common.dll', 'Spv.Generator.dll'):
            src = out_dir / fn
            if src.is_file():
                shutil.copy2(src, bin_dir / fn)

    lock = TOOLS / 'dmsh_chain.lock'
    want = dict(l.rstrip('\n').split('\t', 1) for l in lock.read_text(encoding='utf-8').splitlines() if '\t' in l and not l.startswith('#'))
    for dll in ('dmsh_xlate.dll', 'Ryujinx.Graphics.Shader.dll', 'Ryujinx.Common.dll'):
        want[dll] = tool_lock.sha16(str(TOOLS / 'dmsh_xlate_bin' / dll))
    emb = tool_lock.xlate_embedded()
    src = dmsh_chain.xlate_source_sha()
    if emb != src:
        print(f'[RED] Embedded xlate_source {emb} != repo source {src}; rerun with --rebuild-dotnet', file=sys.stderr)
        return 1
    want['xlate_source'] = emb
    lines = ['# Translation chain tool fingerprints (written by tool_lock.py --update-lock; regenerate after changing tools and commit it)']
    for k in ('dmsh_xlate.dll', 'Ryujinx.Graphics.Shader.dll', 'Ryujinx.Common.dll', 'xlate_source', 'spirv-cross', 'metal_macosx', 'metal_iphoneos'):
        if k in want:
            lines.append(f'{k}\t{want[k]}')
    lock.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f'[sync] Updated dmsh_chain.lock (xlate_source={emb})')

    subprocess.run([sys.executable, str(TOOLS / 'dmsh_chain.py'), '--header'], check=True, cwd=ROOT)
    subprocess.run([sys.executable, str(TOOLS / 'vk_android_build.py'), '--header'], check=True, cwd=ROOT)
    return check_all(check_catalog=True)


def check_all(check_catalog: bool = False) -> int:
    import dmsh_chain
    import tool_lock
    import vk_android_delta as delta

    errors = []
    lock = TOOLS / 'dmsh_chain.lock'
    want = dict(l.rstrip('\n').split('\t', 1) for l in lock.read_text(encoding='utf-8').splitlines() if '\t' in l and not l.startswith('#'))
    for dll in ('dmsh_xlate.dll', 'Ryujinx.Graphics.Shader.dll', 'Ryujinx.Common.dll'):
        actual = tool_lock.sha16(str(TOOLS / 'dmsh_xlate_bin' / dll))
        if want.get(dll) != actual:
            errors.append(f'{dll}: lock={want.get(dll)} actual={actual}')
    emb = tool_lock.xlate_embedded()
    src = dmsh_chain.xlate_source_sha()
    if emb != src:
        errors.append(f'xlate_source mismatch: embedded={emb} repo={src}')
    if want.get('xlate_source') != src:
        errors.append(f'lock xlate_source mismatch: lock={want.get("xlate_source")} repo={src}')

    chain_now = dmsh_chain.version()
    chain_hdr = read_define(ROOT / 'dm/gfx/nvn/dmsh_chain.h', 'DMSH_CHAIN')
    if chain_now != chain_hdr:
        errors.append(f'DMSH_CHAIN mismatch: header={chain_hdr} computed={chain_now}')

    v_out = subprocess.check_output([sys.executable, str(TOOLS / 'vk_android_build.py'), '--version'], text=True, cwd=ROOT).strip()
    vk_hdr = read_define(ROOT / 'dm/gfx/nvn/dmsh_chain_vk.h', 'DMSH_VK_CHAIN')
    if v_out != vk_hdr:
        errors.append(f'DMSH_VK_CHAIN mismatch: header={vk_hdr} computed={v_out}')

    abi_now = delta.abi_digest()
    abi_hdr = read_define(ROOT / 'dm/gfx/nvn/dmsh_chain_vk.h', 'DMSH_VK_ABI')
    if abi_now != abi_hdr:
        errors.append(f'DMSH_VK_ABI mismatch: header={abi_hdr} computed={abi_now}')

    if check_catalog:
        tids = sorted(p.name for p in (ROOT / 'dm/games').iterdir() if p.is_dir() and re.fullmatch(r'[0-9A-Fa-f]{16}', p.name) and (p / 'game.tsv').is_file())
        with tempfile.TemporaryDirectory(prefix='fox_cat_') as td:
            r = subprocess.run([sys.executable, str(ROOT / 'android/host/catalog.py'), ','.join(tids), td], capture_output=True, text=True, cwd=ROOT)
            if r.returncode != 0:
                errors.append(f'catalog.py failed across {len(tids)} games:\n{r.stderr.strip()}')
            else:
                print(f'[OK] catalog.py validated {len(tids)} game profiles cleanly')

    if errors:
        for e in errors:
            print(f'[RED] {e}', file=sys.stderr)
        return 1
    print(f'[OK] FoxStream chain & ABI verified: xlate={src} chain={chain_now} vk_chain={v_out} vk_abi={abi_now}')
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description='FoxStream toolchain & ABI verifier')
    ap.add_argument('--sync', action='store_true', help='Update dmsh_chain.lock and chain headers')
    ap.add_argument('--rebuild-dotnet', action='store_true', help='Rebuild dmsh_xlate DLLs before syncing')
    ap.add_argument('--catalog', action='store_true', help='Also run android/host/catalog.py across all profiles')
    args = ap.parse_args()
    if args.sync:
        return sync_all(rebuild_dotnet=args.rebuild_dotnet)
    return check_all(check_catalog=args.catalog)


if __name__ == '__main__':
    raise SystemExit(main())
