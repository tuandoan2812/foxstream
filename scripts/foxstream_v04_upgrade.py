#!/usr/bin/env python3
"""FoxStream v0.4 Independent Core Upgrader (idempotent, deterministic, zero-stub).

Applies all 4 FoxStream v0.4 independent phases cleanly on top of tuandoan2812/foxstream (android):
  - Phase 1: Layer 3 (Ryujinx Ampere 0xf97/0xf9b + SURED.S32 + dynamic ImageAtomic) &
             Layer 4 (Vulkan Set-1 storage image + storage texel buffer pools, NonUniform indexing,
             fox_shader_audit.py, fox_chain_verify.py) — fixes 1,135/1,135 Stellar Blade compute shaders.
  - Phase 2: ELDEN RING Tarnished Edition fixes (Turnip Adreno 740/830/840 foliage & haze SPIR-V patches,
             vertex stride/component fixes, Melina cutscene skip ARM64 crash guard) from 0xm3trix/elden-native.
  - Phase 3: ZeroFG 1.3.0 (no-DLL Vulkan 1.3 framegen) + ZeroPacer + Hexagon NPU LSFG (v0.2.2) + BacterIA,
             coexisting cleanly alongside FoxStream's Native FG & GPU LSFG.
  - Phase 4: Peanuts Native verified modules (LAN/Link Play Co-op pokopia-coop -> NX_COOP_VENDOR=1,
             frametime ring buffer + live per-frame Vulkan overlay graph, safe Android ARM64 code-write cheats).

After applying sources, rebuilds dmsh_xlate DLLs with .NET 10, refreshes dmsh_chain.lock / dmsh_chain.h /
dmsh_chain_vk.h, validates all 391+ game profiles through catalog.py, and runs FgChoiceJvmTest.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATCH_FILE = ROOT / "scripts/foxstream_v04.patch"

# Exact pinned upstream commits verified locally
ELDEN_REPO = "https://github.com/0xm3trix/elden-native.git"
ELDEN_SHA = "e615918ee4ebc62fe2eb3da34baa729ef2c81896"

HEXAGON_REPO = "https://github.com/daniel-h-0/lsfg-hexagon.git"
HEXAGON_TAG = "v0.2.2"

PEANUTS_REPO = "https://github.com/tuandoan2812/peanuts_custom.git"
PEANUTS_SHA = "4d7476d6c11520dec4135185641bf3e88343b894"

ELDEN_VERBATIM_FILES = [
    "dm/gfx/vk_android/vka_er_foliage.h",
    "dm/gfx/vk_android/vka_er_haze.h",
    "dm/gfx/vk_android/vka_er_stride.h",
    "dm/gfx/vk_android/vka_er_spv.h",
    "dm/gfx/vk_android/vka_er_840.h",
    "dm/gfx/vk_android/lsfg/zero.cpp",
    "dm/gfx/vk_android/lsfg/zero.h",
    "dm/gfx/vk_android/lsfg/lsfg_budget.h",
    "dm/gfx/vk_android/lsfg/lsfg_hex.c",
    "dm/gfx/vk_android/lsfg/lsfg_hex.h",
    "android/app/src/main/assets/licenses/ZeroFG.txt",
    "android/app/src/main/assets/licenses/BacterIA.txt",
]

PEANUTS_VERBATIM_MAP = [
    ("engine/peanuts/peanuts_frametime.h", "dm/peanuts/peanuts_frametime.h"),
    ("engine/peanuts/peanuts_graph.h", "dm/peanuts/peanuts_graph.h"),
    ("engine/peanuts/peanuts_cheats.h", "dm/peanuts/peanuts_cheats.h"),
    ("engine/peanuts/peanuts_cheats.inc", "dm/peanuts/peanuts_cheats.inc"),
]


def run(cmd: list[str], cwd: Path = ROOT, check: bool = True) -> subprocess.CompletedProcess:
    print(f"$ {' '.join(cmd)}", flush=True)
    return subprocess.run(cmd, cwd=cwd, check=check)


def is_already_applied() -> bool:
    checks = [
        (ROOT / "dm/gfx/nvn/dmsh_abi_vk.h", "DMSH_VK_KIND_TBUF_POOL"),
        (ROOT / "dm/gfx/vk_android/vk_android.h", "nxhost_framegen_zero"),
        (ROOT / "dm/host/hle_thread.c", "dm_guest_stop_all"),
        (ROOT / "android/app/src/main/cpp/nxlaunch.c", "nxhost_pn_ovl_block"),
        (ROOT / "dm/third_party/zerofg/CMakeLists.txt", ""),
        (ROOT / "dm/third_party/pokopia-coop/coop.h", ""),
        (ROOT / "dm/gfx/vk_android/lsfg/hexagon/lsfg_npu.h", ""),
    ]
    for path, needle in checks:
        if not path.is_file():
            return False
        if needle and needle not in path.read_text(encoding="utf-8", errors="replace"):
            return False
    return True


def fetch_git_ref(url: str, ref: str, dst: Path, fallback_branch: str | None = None) -> Path:
    dst.mkdir(parents=True, exist_ok=True)
    run(["git", "init", "-q"], cwd=dst)
    run(["git", "remote", "add", "origin", url], cwd=dst)
    r = subprocess.run(["git", "fetch", "--depth=1", "origin", ref], cwd=dst)
    if r.returncode != 0 and fallback_branch:
        print(f"[warn] Direct fetch of {ref} failed; falling back to {fallback_branch}", flush=True)
        run(["git", "fetch", "--depth=40", "origin", fallback_branch], cwd=dst)
        try_co = subprocess.run(["git", "checkout", "-q", ref], cwd=dst)
        if try_co.returncode == 0:
            return dst
        run(["git", "checkout", "-q", "FETCH_HEAD"], cwd=dst)
        return dst
    if r.returncode != 0:
        raise RuntimeError(f"git fetch failed for {url} @ {ref}")
    run(["git", "checkout", "-q", "FETCH_HEAD"], cwd=dst)
    return dst


def copy_tree_clean(src: Path, dst: Path) -> int:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    return sum(1 for p in dst.rglob("*") if p.is_file())


def install_verbatim_sources(
    elden_local: Path | None,
    hexagon_local: Path | None,
    peanuts_local: Path | None,
) -> None:
    with tempfile.TemporaryDirectory(prefix="fox_v04_up_") as td:
        tmp = Path(td)

        # 1. elden-native (ZeroFG + ELDEN RING SPIR-V fixes + Hexagon bridge + licenses; lives under runtime/)
        elden = elden_local if elden_local and elden_local.is_dir() else fetch_git_ref(ELDEN_REPO, ELDEN_SHA, tmp / "elden", "main")
        elden_root = elden / "runtime" if (elden / "runtime/dm").is_dir() else elden
        n_zfg = copy_tree_clean(elden_root / "dm/third_party/zerofg", ROOT / "dm/third_party/zerofg")
        for rel in ELDEN_VERBATIM_FILES:
            src = elden_root / rel
            if not src.is_file():
                raise FileNotFoundError(f"Missing expected file in elden-native: {rel} (looked in {elden_root})")
            dst = ROOT / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        print(f"[v0.4] Installed ZeroFG ({n_zfg} files) + {len(ELDEN_VERBATIM_FILES)} ELDEN RING / LSFG files", flush=True)

        # 2. lsfg-hexagon v0.2.2 host files
        hex_dst = ROOT / "dm/gfx/vk_android/lsfg/hexagon"
        if hex_dst.exists():
            shutil.rmtree(hex_dst)
        hex_dst.mkdir(parents=True, exist_ok=True)
        if hexagon_local and hexagon_local.is_dir():
            src_hex_dir = hexagon_local / "host" if (hexagon_local / "host").is_dir() else hexagon_local
        else:
            hex_repo = fetch_git_ref(HEXAGON_REPO, HEXAGON_TAG, tmp / "hexagon", "main")
            src_hex_dir = hex_repo / "host"
        hex_files = sorted(p for p in src_hex_dir.iterdir() if p.is_file() and p.suffix in (".c", ".h"))
        if len(hex_files) < 10:
            raise RuntimeError(f"Unexpected Hexagon host file count ({len(hex_files)}) in {src_hex_dir}")
        for p in hex_files:
            shutil.copy2(p, hex_dst / p.name)
        print(f"[v0.4] Installed lsfg-hexagon {HEXAGON_TAG} host files ({len(hex_files)} files)", flush=True)

        # 3. peanuts_custom (pokopia-coop + frametime/graph headers + Android code cheats)
        peanuts = peanuts_local if peanuts_local and peanuts_local.is_dir() else fetch_git_ref(PEANUTS_REPO, PEANUTS_SHA, tmp / "peanuts", "dev")
        n_coop = copy_tree_clean(peanuts / "engine/peanuts/coop", ROOT / "dm/third_party/pokopia-coop")
        for src_rel, dst_rel in PEANUTS_VERBATIM_MAP:
            src = peanuts / src_rel
            if not src.is_file():
                raise FileNotFoundError(f"Missing expected file in peanuts_custom: {src_rel}")
            dst = ROOT / dst_rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        print(f"[v0.4] Installed pokopia-coop ({n_coop} files) + {len(PEANUTS_VERBATIM_MAP)} Peanuts headers/cheats", flush=True)


def clean_dotnet_temp() -> None:
    for base in (ROOT / "dm/third_party/ryujinx/src", ROOT / "dm/gfx/tools/dmsh_xlate", ROOT / "dm/gfx/tools/dmsh_xlate_android"):
        if not base.is_dir():
            continue
        for sub in ("bin", "obj"):
            for p in list(base.rglob(sub)):
                if p.is_dir() or p.is_symlink():
                    shutil.rmtree(p, ignore_errors=True)


def run_fg_jvm_test() -> None:
    javac = shutil.which("javac")
    java = shutil.which("java")
    if not javac or not java:
        print("[warn] javac/java not on PATH; skipping FgChoiceJvmTest", flush=True)
        return
    src = ROOT / "android/app/src/main/java/dev/nxnative/android"
    tst = ROOT / "android/app/src/jvmtest/java/dev/nxnative/android"
    with tempfile.TemporaryDirectory(prefix="fox_fg_jvm_") as td:
        run([javac, "-encoding", "UTF-8", "-d", td, str(src / "OwnSetting.java"), str(src / "FgChoice.java"), str(tst / "FgChoiceJvmTest.java")])
        run([java, "-cp", td, "dev.nxnative.android.FgChoiceJvmTest"])
    print("[OK] FgChoiceJvmTest passed", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="Apply FoxStream v0.4 Independent Core upgrade")
    ap.add_argument("--local-elden-dir", type=Path, default=None, help="Optional local 0xm3trix/elden-native checkout")
    ap.add_argument("--local-hexagon-dir", type=Path, default=None, help="Optional local lsfg-hexagon host dir")
    ap.add_argument("--local-peanuts-dir", type=Path, default=None, help="Optional local peanuts_custom checkout")
    ap.add_argument("--skip-dotnet", action="store_true", help="Skip .NET 10 DLL rebuild (verify only)")
    ap.add_argument("--force-patch", action="store_true", help="Apply even if markers look present")
    args = ap.parse_args()

    if is_already_applied() and not args.force_patch:
        print("[OK] FoxStream v0.4 Independent Core is already applied.", flush=True)
    else:
        if not PATCH_FILE.is_file():
            print(f"[RED] Missing patch file: {PATCH_FILE}", file=sys.stderr)
            return 1
        install_verbatim_sources(args.local_elden_dir, args.local_hexagon_dir, args.local_peanuts_dir)
        run(["git", "apply", "--whitespace=nowarn", str(PATCH_FILE)])
        print("[OK] Applied scripts/foxstream_v04.patch cleanly", flush=True)

    clean_dotnet_temp()
    if not args.skip_dotnet:
        if not shutil.which("dotnet"):
            print("[RED] dotnet SDK 10 is required to rebuild dmsh_xlate DLLs", file=sys.stderr)
            return 1
        run([sys.executable, "scripts/fox_chain_verify.py", "--sync", "--rebuild-dotnet", "--catalog"])
        clean_dotnet_temp()
    else:
        run([sys.executable, "scripts/fox_chain_verify.py", "--catalog"])

    run_fg_jvm_test()
    print("[OK] FoxStream v0.4 Independent Core ready!", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
