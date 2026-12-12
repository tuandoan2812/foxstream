#!/usr/bin/env python3
"""FoxStream automation helper:
- --rebrand: Apply FoxStream package ID, app name, APK filename, and GitHub updater repo.
- --enable-from <git_ref>: Auto-create readiness.tsv (status bring-up) for newly ported game profiles touched since <git_ref>.
- --sync-games: Keep android/app/gradle.properties nxGames in exact sync with dm/games/*/readiness.tsv (040074A01BF12000 first).
- --sync-chain: Rebuild portable dmsh_xlate DLLs on Linux when C# sources change, update dmsh_chain.lock without clobbering Apple Metal rows, and refresh dmsh_chain.h + dmsh_chain_vk.h.
- --print-games <scope>: Print comma-separated Title IDs for Gradle -PnxGames.
"""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
GAMES_DIR = REPO / "dm/games"
PROPS_FILE = REPO / "android/app/gradle.properties"
GRADLE_FILE = REPO / "android/app/build.gradle"
UPDATER_FILE = REPO / "android/app/src/main/java/dev/nxnative/android/Updater.java"
LOCK_FILE = REPO / "dm/gfx/tools/dmsh_chain.lock"
XLATE_BIN = REPO / "dm/gfx/tools/dmsh_xlate_bin"
XLATE_PROJ = REPO / "dm/gfx/tools/dmsh_xlate/dmsh_xlate.csproj"
DEFAULT_FIRST_GAME = "040074A01BF12000"
FOXSTREAM_REPO = "tuandoan2812/foxstream"
DLL_NAMES = ("dmsh_xlate.dll", "Ryujinx.Graphics.Shader.dll", "Ryujinx.Common.dll")


def run(cmd, **kwargs):
    print("+", " ".join(str(x) for x in cmd), flush=True)
    return subprocess.run(cmd, cwd=REPO, check=True, text=True, **kwargs)


def sha16(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def rebrand_foxstream() -> None:
    bg = GRADLE_FILE.read_text(encoding="utf-8")
    bg_orig = bg
    bg_replacements = [
        (
            'def nxLabel = providers.gradleProperty(\'nxLabel\').getOrElse(nxApp ? "Banana Native $nxApp" : \'\')',
            'def nxLabel = providers.gradleProperty(\'nxLabel\').getOrElse(nxApp ? "FoxStream $nxApp" : \'\')',
        ),
        (
            "applicationId nxLive ? 'dev.bananative.android' : nxPlay ? 'dev.nxnative.android.play' : nxApp ? \"dev.nxnative.android.$nxApp\" : 'dev.nxnative.android'",
            "applicationId nxLive ? 'dev.foxstream.android' : nxPlay ? 'dev.foxstream.android.play' : nxApp ? \"dev.foxstream.android.$nxApp\" : 'dev.foxstream.android.test'",
        ),
        (
            "resValue 'string', 'app_name', nxPlay || nxLive ? 'Banana Native' : nxApp ? nxLabel : 'Banana Native test'",
            "resValue 'string', 'app_name', nxPlay || nxLive ? 'FoxStream' : nxApp ? nxLabel : 'FoxStream test'",
        ),
        (
            "rename { nxLive ? \"banana-native-${nxVersion}${nxMinSdk < 33 ? '-android12' : ''}.apk\" : nxPlay ? 'nxnative-android-play.apk' : nxApp ? \"nxnative-android-${nxApp}.apk\" : 'nxnative-android.apk' }",
            "rename { nxLive ? \"foxstream-${nxVersion}${nxMinSdk < 33 ? '-android12' : ''}.apk\" : nxPlay ? 'foxstream-android-play.apk' : nxApp ? \"foxstream-android-${nxApp}.apk\" : 'foxstream-android.apk' }",
        ),
    ]
    for old, new in bg_replacements:
        if old in bg:
            bg = bg.replace(old, new, 1)
    if bg != bg_orig:
        GRADLE_FILE.write_text(bg, encoding="utf-8")
        print("[foxstream] Rebranded android/app/build.gradle -> FoxStream (dev.foxstream.android)")
    else:
        print("[foxstream] android/app/build.gradle already branded as FoxStream")

    up = UPDATER_FILE.read_text(encoding="utf-8")
    old_up = "if (BuildConfig.NX_LIVE) return UpdateCheck.SOURCES;"
    new_up = f'if (BuildConfig.NX_LIVE) return java.util.Collections.singletonList(UpdateCheck.github("{FOXSTREAM_REPO}"));'
    if old_up in up:
        up = up.replace(old_up, new_up, 1)
        UPDATER_FILE.write_text(up, encoding="utf-8")
        print(f"[foxstream] Pointed Updater.java -> {FOXSTREAM_REPO}")
    else:
        print(f"[foxstream] Updater.java already pointed to {FOXSTREAM_REPO}")


def has_valid_android_profile(game_dir: Path) -> bool:
    tsv = game_dir / "game.tsv"
    smap = game_dir / "shader_map.tsv"
    if not (tsv.is_file() and smap.is_file()):
        return False
    return any(line.startswith("build\t") for line in tsv.read_text(encoding="utf-8").splitlines())


def enable_touched_games(base_ref: str) -> None:
    r = subprocess.run(
        ["git", "diff", "--name-only", f"{base_ref}..HEAD", "--", "dm/games/"],
        cwd=REPO, check=True, capture_output=True, text=True,
    )
    touched_ids = sorted({
        parts[2]
        for line in r.stdout.splitlines()
        if len(parts := line.strip().split("/")) >= 3 and len(parts[2]) == 16
    })
    for gid in touched_ids:
        gdir = GAMES_DIR / gid
        readiness = gdir / "readiness.tsv"
        if not readiness.exists() and has_valid_android_profile(gdir):
            readiness.write_text("status\tbring-up\n", encoding="utf-8")
            print(f"[foxstream] Enabled new game profile for Android: {gid} (status: bring-up)")


def read_props_games() -> list[str]:
    for line in PROPS_FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith("nxGames="):
            return [g.strip() for g in line[len("nxGames="):].split(",") if g.strip()]
    return []


def sync_games_list() -> None:
    ready = set()
    for t in GAMES_DIR.glob("*/readiness.tsv"):
        for line in t.read_text(encoding="utf-8").splitlines():
            cols = line.split("\t")
            if len(cols) >= 2 and cols[0] == "status" and cols[1].strip() in ("playable", "bring-up"):
                if has_valid_android_profile(t.parent):
                    ready.add(t.parent.name)

    lines = PROPS_FILE.read_text(encoding="utf-8").splitlines()
    current = read_props_games()

    ordered = []
    if DEFAULT_FIRST_GAME in ready:
        ordered.append(DEFAULT_FIRST_GAME)
    for g in current:
        if g in ready and g not in ordered:
            ordered.append(g)
    for g in sorted(ready):
        if g not in ordered:
            ordered.append(g)

    new_line = "nxGames=" + ",".join(ordered)
    new_lines = [new_line if l.startswith("nxGames=") else l for l in lines]
    new_text = "\n".join(new_lines) + "\n"
    if new_text != PROPS_FILE.read_text(encoding="utf-8"):
        PROPS_FILE.write_text(new_text, encoding="utf-8")
        print(f"[foxstream] Updated {PROPS_FILE.relative_to(REPO)} ({len(ordered)} games)")
    else:
        print(f"[foxstream] nxGames already in sync ({len(ordered)} games)")


def parse_lock() -> tuple[list[str], dict[str, str]]:
    raw_lines = LOCK_FILE.read_text(encoding="utf-8").splitlines()
    kv = {}
    for line in raw_lines:
        if "\t" in line and not line.startswith("#"):
            k, v = line.split("\t", 1)
            kv[k] = v
    return raw_lines, kv


def sync_shader_chain() -> None:
    want_sha = subprocess.check_output(
        [sys.executable, "dm/gfx/tools/dmsh_chain.py", "--xlate-source-sha"],
        cwd=REPO, text=True,
    ).strip()
    raw_lines, lock = parse_lock()

    dll_mismatch = any(
        not (XLATE_BIN / dll).is_file() or sha16(XLATE_BIN / dll) != lock.get(dll)
        for dll in DLL_NAMES
    )
    need_rebuild = (lock.get("xlate_source") != want_sha) or dll_mismatch

    if need_rebuild:
        if not shutil.which("dotnet"):
            sys.exit("[RED] dotnet (.NET 10 SDK) is required to rebuild dmsh_xlate_bin after shader translator changes")
        print(f"[foxstream] Rebuilding dmsh_xlate portable DLLs for xlate_source={want_sha} ...")
        with tempfile.TemporaryDirectory(prefix="fox-xlate-") as tmp:
            run([
                "dotnet", "publish", str(XLATE_PROJ),
                "-c", "Release", "-nologo", "-v", "quiet",
                "-o", tmp, f"-p:XlateSourceSha={want_sha}",
            ])
            for name in (*DLL_NAMES, "dmsh_xlate.deps.json", "dmsh_xlate.runtimeconfig.json"):
                src = Path(tmp) / name
                if src.is_file():
                    shutil.copy2(src, XLATE_BIN / name)

        chk = subprocess.check_output(
            ["dotnet", str(XLATE_BIN / "dmsh_xlate.dll"), "--source-sha"],
            cwd=REPO, text=True,
        ).strip()
        if chk != want_sha:
            sys.exit(f"[RED] Embedded source sha mismatch: got {chk}, expected {want_sha}")

        updates = {dll: sha16(XLATE_BIN / dll) for dll in DLL_NAMES}
        updates["xlate_source"] = want_sha
        out_lines = []
        for line in raw_lines:
            if "\t" in line and not line.startswith("#"):
                k, _ = line.split("\t", 1)
                if k in updates:
                    out_lines.append(f"{k}\t{updates[k]}")
                    continue
            out_lines.append(line)
        LOCK_FILE.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
        print(f"[foxstream] Updated {LOCK_FILE.relative_to(REPO)}")

    run([sys.executable, "dm/gfx/tools/dmsh_chain.py", "--header"])
    run([sys.executable, "dm/gfx/tools/vk_android_build.py", "--header"])


def print_games(scope: str, extra_csv: str) -> None:
    all_games = read_props_games()
    extra = [x.strip().upper() for x in (extra_csv or "").split(",") if x.strip()]
    if scope == "all":
        picked = all_games + [g for g in extra if g not in all_games]
    elif scope == "switch2_fast":
        sw2 = [g for g in all_games if g.startswith("0400")]
        picked = sw2 + [g for g in extra if g not in sw2]
    else:
        base = [DEFAULT_FIRST_GAME]
        picked = base + [g for g in extra if g not in base]
    print(",".join(picked))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebrand", action="store_true", help="Apply FoxStream branding & updater URL")
    ap.add_argument("--enable-from", help="Enable newly touched game profiles since this git ref")
    ap.add_argument("--sync-games", action="store_true", help="Sync gradle.properties nxGames with readiness.tsv")
    ap.add_argument("--sync-chain", action="store_true", help="Sync shader translator DLLs, lock file, and C headers")
    ap.add_argument("--print-games", choices=["switch2_fast", "custom", "all"], help="Print comma-separated Title IDs")
    ap.add_argument("--extra-games", default="", help="Extra comma-separated Title IDs for --print-games")
    args = ap.parse_args()

    if args.print_games:
        print_games(args.print_games, args.extra_games)
        return
    if args.rebrand:
        rebrand_foxstream()
    if args.enable_from:
        enable_touched_games(args.enable_from)
    if args.sync_games:
        sync_games_list()
    if args.sync_chain:
        sync_shader_chain()


if __name__ == "__main__":
    main()
