#!/usr/bin/env python3
"""FoxStream Shader & Runtime Log Auditor (Layer 3 / Layer 4 diagnostic tool).

Inspects a Vulkan shader build output (`_vk_build.json`, `index.json`, `dmsh_vk.lib`)
and/or an Android device run log (`<tid>-*.log`) to report:
  - Shader translation pass rate and grouped failure causes
  - Bindless pool usage (`tex_pool`, `img_pool`, `tbuf_pool`) and SPIR-V capabilities
  - Device `[RED]` lines, missing shader dispatches, and Vulkan driver / frame-gen state
  - Optional full `spirv-val --target-env vulkan1.3` verification via `vk_android_build.py --check`
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def norm_err(err: str) -> str:
    return re.sub(r'\b[0-9a-f]{16}\b|%\d+|\d+', '#', (err or '').strip())


def audit_build(lib_dir: Path, check_spirv: bool = False) -> int:
    build_json = lib_dir / '_vk_build.json'
    index_json = lib_dir / 'index.json'
    vk_lib = lib_dir / 'dmsh_vk.lib'
    rc = 0

    if build_json.is_file():
        rows = json.loads(build_json.read_text(encoding='utf-8'))
        total = len(rows)
        ok = [r for r in rows if r.get('st') == 'ok']
        bad = [r for r in rows if r.get('st') != 'ok']
        pct = (100.0 * len(ok) / total) if total else 0.0
        print(f'=== FoxStream Shader Audit: {lib_dir} ===')
        print(f'Translated: {len(ok):,} / {total:,} ({pct:.2f}%), Failed: {len(bad):,}')
        if bad:
            by_st = collections.Counter(r.get('st', '?') for r in bad)
            print('Failure stages:', ', '.join(f'{k}={v}' for k, v in by_st.most_common()))
            grouped = collections.Counter((r.get('st', '?'), norm_err(r.get('err', ''))) for r in bad)
            examples = {}
            for r in bad:
                key = (r.get('st', '?'), norm_err(r.get('err', '')))
                examples.setdefault(key, (r.get('key', '?'), r.get('err', '')))
            print('Top failure causes:')
            for (st, _), cnt in grouped.most_common(12):
                ex_k, ex_e = examples[(st, _)]
                print(f'  [{st}] {cnt:5d}x  e.g. {ex_k}: {ex_e[:140]}')

    if index_json.is_file():
        idx = json.loads(index_json.read_text(encoding='utf-8'))
        shaders = idx.get('shaders', {})
        kinds = collections.Counter()
        caps = collections.Counter()
        unk_shaders = 0
        for s in shaders.values():
            has_unk = False
            for b in s.get('bindings', ()):
                k = b.get('kind', '?')
                kinds[k] += 1
                if k == '?':
                    has_unk = True
            if has_unk:
                unk_shaders += 1
            for c in s.get('caps', ()):
                caps[c] += 1
        print(f'Index metadata: game={idx.get("game")} chain={idx.get("chain")} vk_chain={idx.get("vk_chain")} entries={len(shaders):,}')
        pool_summary = ', '.join(f'{k}={kinds[k]}' for k in ('tex_pool', 'samp_pool', 'img_pool', 'tbuf_pool', 'tbuf_ubo', 'img_ubo') if kinds[k])
        print(f'Bindless & pool bindings: {pool_summary or "none"} (unknown-kind shaders: {unk_shaders})')
        nonu = ', '.join(f'{c}={caps[c]}' for c in sorted(caps) if 'NonUniform' in c or 'ImageBuffer' in c or 'StorageImage' in c)
        if nonu:
            print(f'Key Vulkan capabilities: {nonu}')
        if unk_shaders:
            rc = 1

    if check_spirv and vk_lib.is_file():
        vkb = ROOT / 'dm/gfx/tools' / ('vk_android_win.py' if os.name == 'nt' else 'vk_android_build.py')
        env = os.environ.copy()
        if not env.get('SPIRV_VAL'):
            for cand in (shutil.which('spirv-val'), r'D:\VulkanSDK\Bin\spirv-val.exe'):
                if cand and Path(cand).is_file():
                    env['SPIRV_VAL'] = str(cand)
                    break
        print(f'Running spirv-val verification on {vk_lib} ...')
        r = subprocess.run([sys.executable, str(vkb), '--check', str(vk_lib)], env=env)
        if r.returncode != 0:
            rc = r.returncode

    return rc


def audit_log(log_path: Path) -> int:
    text = log_path.read_text(encoding='utf-8', errors='replace')
    lines = text.splitlines()
    reds = collections.Counter()
    missing_shaders = set()
    driver_lines = []
    bindless_lines = []
    for ln in lines:
        if '[RED]' in ln:
            reds[norm_err(ln.split('[RED]', 1)[1])] += 1
            m = re.search(r'shader ([0-9a-f]{16})', ln)
            if m and ('not in' in ln or 'skipped' in ln or 'refused' in ln):
                missing_shaders.add(m.group(1))
        if any(k in ln for k in ('bindless tables:', 'Vulkan 1.', 'Turnip', 'Adreno', 'LSFG', 'ZeroFG')):
            if len(driver_lines) < 12:
                driver_lines.append(ln.strip())
        if 'bindless tables:' in ln:
            bindless_lines.append(ln.strip())
    print(f'=== FoxStream Device Log Audit: {log_path.name} ({len(lines):,} lines) ===')
    for d in driver_lines[:8]:
        print(' ', d[:160])
    print(f'Unique [RED] patterns: {len(reds)}, missing/refused shader keys: {len(missing_shaders)}')
    for msg, cnt in reds.most_common(12):
        print(f'  {cnt:5d}x  [RED] {msg[:150]}')
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description='FoxStream shader library & device log auditor')
    ap.add_argument('--lib-dir', type=Path, help='Shader library directory containing _vk_build.json / dmsh_vk.lib')
    ap.add_argument('--log', type=Path, help='Android device run log file')
    ap.add_argument('--check-spirv', action='store_true', help='Validate every module inside dmsh_vk.lib with spirv-val')
    args = ap.parse_args()
    if not args.lib_dir and not args.log:
        ap.error('Provide --lib-dir and/or --log')
    rc = 0
    if args.lib_dir:
        rc |= audit_build(args.lib_dir, args.check_spirv)
    if args.log:
        rc |= audit_log(args.log)
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
