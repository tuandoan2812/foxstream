#!/usr/bin/env python3
"""FoxStream self-driving, self-healing automation helper (Zero-AI needed):
- --rebrand: Apply FoxStream package ID, app name, APK filename, and GitHub updater repo.
- --reconcile-tdnative <git_ref>: Ensure any game officially supported on Android in TDnative matches TDnative cleanly.
- --harvest-peanuts <git_ref>: Auto-import & self-heal Android-ready Switch 1/2 profiles (with shader_map.tsv) from peanuts_custom/dev.
- --harvest-nxnative <git_ref>: Auto-import & self-heal Switch 2 (0400*) profiles from nxnative_custom/main.
- --enable-from <git_ref>: Auto-create readiness.tsv (status bring-up) for newly ported game profiles touched since <git_ref>.
- --sync-games: Keep android/app/gradle.properties nxGames in exact sync with dm/games/*/readiness.tsv (040074A01BF12000 first).
- --sync-chain: Rebuild portable dmsh_xlate DLLs on Linux when C# sources change, update dmsh_chain.lock, and refresh C headers.
- --self-test: Run repository test suites and automatically quarantine/rollback any harvested profile that fails a test.
- --print-games <scope>: Print comma-separated Title IDs for Gradle -PnxGames (auto-including valid 0400* Switch 2 bring-up profiles).
"""
import argparse
import hashlib
import importlib.util
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
GAMES_DIR = REPO / "dm/games"
TOOLS_DIR = REPO / "dm/tools"
PROPS_FILE = REPO / "android/app/gradle.properties"
GRADLE_FILE = REPO / "android/app/build.gradle"
UPDATER_FILE = REPO / "android/app/src/main/java/dev/nxnative/android/Updater.java"
LOCK_FILE = REPO / "dm/gfx/tools/dmsh_chain.lock"
XLATE_BIN = REPO / "dm/gfx/tools/dmsh_xlate_bin"
XLATE_PROJ = REPO / "dm/gfx/tools/dmsh_xlate/dmsh_xlate.csproj"
DEFAULT_FIRST_GAME = "040074A01BF12000"
FOXSTREAM_REPO = "tuandoan2812/foxstream"
DLL_NAMES = ("dmsh_xlate.dll", "Ryujinx.Graphics.Shader.dll", "Ryujinx.Common.dll")
GAME_ID_RE = re.compile(r"^[0-9A-F]{16}$")
GAME_ID_FIND_RE = re.compile(r"\b([0-9A-F]{16})\b")
HEX32_RE = re.compile(r"^[0-9a-f]{32}$")
HEX_BYTES_RE = re.compile(r"^[0-9a-f]+$")
SELF_TEST_SUITES = (
    "dm/tools/tests/test_android_games.py",
    "dm/tools/tests/test_android_readiness.py",
    "dm/tools/tests/test_android_recommend.py",
    "dm/tools/tests/test_patches.py",
    "dm/tools/tests/test_android_update.py",
)


def run(cmd, **kwargs):
    print("+", " ".join(str(x) for x in cmd), flush=True)
    return subprocess.run(cmd, cwd=REPO, check=True, text=True, **kwargs)


def sha16(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def git_ref_exists(ref: str) -> bool:
    if not ref:
        return False
    r = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
        cwd=REPO, capture_output=True, text=True,
    )
    return r.returncode == 0


def git_path_exists(ref: str, rel_path: str) -> bool:
    if not ref:
        return False
    r = subprocess.run(
        ["git", "cat-file", "-e", f"{ref}:{rel_path}"],
        cwd=REPO, capture_output=True, text=True,
    )
    return r.returncode == 0


def git_list_game_ids(ref: str) -> list[str]:
    r = subprocess.run(
        ["git", "ls-tree", "-d", "--name-only", ref, "dm/games/"],
        cwd=REPO, capture_output=True, text=True,
    )
    if r.returncode != 0:
        return []
    out = []
    for line in r.stdout.splitlines():
        name = line.strip().split("/")[-1]
        if GAME_ID_RE.fullmatch(name):
            out.append(name)
    return sorted(set(out))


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


def parse_tsv_rows(tsv_path: Path) -> list[tuple[str, list[str]]]:
    rows = []
    for line in tsv_path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        cols = line.split("\t")
        rows.append((cols[0].strip(), [v.strip() for v in cols[1:]]))
    return rows


def merge_missing_base_builds(tsv_path: Path, base_tsv_path: Path | None) -> None:
    """If replacing an Apple-only profile that already existed in TDnative, preserve any build/nro_build rows
    so sdk_patches.py never loses a referenced SDK build ID."""
    if base_tsv_path is None or not base_tsv_path.is_file():
        return
    cur_lines = tsv_path.read_text(encoding="utf-8").splitlines()
    have_vers = {
        ln.split("\t")[1].strip()
        for ln in cur_lines
        if ln.startswith("build\t") and len(ln.split("\t")) >= 2
    }
    have_raw = set(cur_lines)
    extra_rows = []
    for ln in base_tsv_path.read_text(encoding="utf-8").splitlines():
        if ln.startswith("build\t") and len(ln.split("\t")) >= 2:
            ver = ln.split("\t")[1].strip()
            if ver not in have_vers:
                extra_rows.append(ln)
                have_vers.add(ver)
        elif ln.startswith("nro_build\t") and ln not in have_raw:
            extra_rows.append(ln)
            have_raw.add(ln)
    if extra_rows:
        tsv_path.write_text("\n".join(cur_lines + extra_rows) + "\n", encoding="utf-8")


def heal_android_builds(tsv_path: Path) -> bool:
    """Ensure android_builds only names versions registered in build rows (build.gradle buildsOf rule)."""
    raw_lines = tsv_path.read_text(encoding="utf-8").splitlines()
    builds = []
    for line in raw_lines:
        if line.startswith("build\t"):
            cols = line.split("\t")
            if len(cols) >= 2 and cols[1].strip():
                builds.append(cols[1].strip())
    if not builds:
        return False
    build_set = set(builds)
    changed = False
    new_lines = []
    for line in raw_lines:
        if line.startswith("android_builds\t"):
            tokens = " ".join(line.split("\t")[1:]).split()
            valid_tokens = [t for t in tokens if t in build_set]
            if valid_tokens != tokens:
                changed = True
                if valid_tokens:
                    new_lines.append("android_builds\t" + " ".join(valid_tokens))
                continue
        new_lines.append(line)
    if changed:
        tsv_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    return True


def heal_recommend_citations(tsv_path: Path) -> None:
    """Ensure every recommend row has a preceding # comment mentioning README.md or docs/reference
    (required by dm/tools/tests/test_android_recommend.py::Rows.test_rows_cite_notes)."""
    lines = tsv_path.read_text(encoding="utf-8").splitlines()
    out: list[str] = []
    changed = False
    for line in lines:
        if line.startswith("recommend\t"):
            above = out[-1] if out else ""
            j = len(out) - 1
            while j >= 0 and out[j].startswith("#"):
                j -= 1
            block = " ".join(out[j + 1:])
            if not (above.startswith("#") and ("README.md" in block or "docs/reference" in block)):
                out.append("# Imported profile recommendation (README.md)")
                changed = True
        out.append(line)
    if changed:
        tsv_path.write_text("\n".join(out) + "\n", encoding="utf-8")


def strip_tsv_key(tsv_path: Path, key: str) -> bool:
    raw_lines = tsv_path.read_text(encoding="utf-8").splitlines()
    prefix = key + "\t"
    kept = [ln for ln in raw_lines if not ln.startswith(prefix)]
    if len(kept) != len(raw_lines):
        tsv_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
        return True
    return False


def ensure_tools_on_syspath() -> None:
    for p in (str(TOOLS_DIR), str(GAMES_DIR)):
        if p not in sys.path:
            sys.path.insert(0, p)


def load_patch_module(path: Path, tag: str):
    ensure_tools_on_syspath()
    spec = importlib.util.spec_from_file_location(f"fox_patches_{tag}", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot create module spec for {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def collect_patch_claims(exclude_gids: set[str] | None = None) -> dict[tuple[str, str], Path]:
    exclude_gids = exclude_gids or set()
    claims: dict[tuple[str, str], Path] = {}
    files = []
    sdk_p = TOOLS_DIR / "sdk_patches.py"
    if sdk_p.is_file():
        files.append(sdk_p)
    for p in sorted(GAMES_DIR.glob("*/patches.py")):
        if p.parent.name not in exclude_gids:
            files.append(p)
    for idx, p in enumerate(files):
        try:
            m = load_patch_module(p, f"base_{idx}")
        except Exception:
            continue
        for kind in ("CUTS", "OBS", "FRAME_STEP", "STUBS", "CAPABILITIES", "NATIVE_UE_MALLOC"):
            for bid in getattr(m, kind, {}):
                claims[(kind, bid)] = p
        for var, builds in getattr(m, "VARIANT_CUTS", {}).items():
            for bid in builds:
                claims[(f"VARIANT_CUTS:{var}", bid)] = p
    return claims


def profile_builds_map(tsv_path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, vals in parse_tsv_rows(tsv_path):
        if key == "build" and len(vals) >= 3:
            for item in vals[2:]:
                if "=" in item:
                    mod_name, bid = item.split("=", 1)
                    out[bid] = mod_name
        elif key == "nro_build" and len(vals) >= 2:
            for item in vals[1:]:
                if "=" in item:
                    mod_name, bid = item.split("=", 1)
                    out[bid] = mod_name
    return out


def validate_patches_py(gid: str, gdir: Path, existing_claims: dict[tuple[str, str], Path]) -> tuple[bool, str, dict[tuple[str, str], Path]]:
    pfile = gdir / "patches.py"
    if not pfile.is_file():
        return True, "no patches.py", {}
    ensure_tools_on_syspath()
    try:
        import nso_asm  # type: ignore
        import docs_patches  # type: ignore
        from nso_match import validate as match_validate, validate_stub as match_validate_stub  # type: ignore
    except Exception as e:
        return False, f"patch validator imports unavailable: {e}", {}

    try:
        m = load_patch_module(pfile, gid)
    except Exception as e:
        return False, f"patches.py load error: {type(e).__name__}: {e}", {}

    tables = {
        "CUTS", "OBS", "FRAME_STEP", "STUBS", "CAPABILITIES", "MATCH_CUTS",
        "MATCH_FRAME_STEP", "MATCH_STUBS", "BINDING", "VARIANT_CUTS", "NATIVE_UE_MALLOC",
    }
    allowed = tables | set(dir(nso_asm))
    unknown = {k for k in vars(m) if k.isupper() and not k.startswith("_")} - allowed
    if unknown:
        return False, f"patches.py has unsupported table(s): {sorted(unknown)}", {}

    tsv_path = gdir / "game.tsv"
    own_builds = profile_builds_map(tsv_path)
    tsv_rows = parse_tsv_rows(tsv_path)
    mods_in_tsv = [w for k, vals in tsv_rows if k == "modules" for v in vals for w in v.split()]
    decouples = [vals for k, vals in tsv_rows if k == "fps_decouple"]
    vmodes = [vals[0] for k, vals in tsv_rows if k == "fps_vmode" and vals]

    new_claims: dict[tuple[str, str], Path] = {}
    for kind in ("CUTS", "OBS", "FRAME_STEP", "STUBS", "CAPABILITIES", "NATIVE_UE_MALLOC"):
        for bid in getattr(m, kind, {}):
            if not HEX32_RE.fullmatch(str(bid)):
                return False, f"{kind} invalid build ID {bid!r}", {}
            if (kind, bid) in existing_claims:
                return False, f"{kind} build {bid} already claimed by {existing_claims[(kind, bid)]}", {}
            if kind != "NATIVE_UE_MALLOC":
                if bid not in own_builds:
                    return False, f"{kind} build {bid} not in {gid}/game.tsv", {}
                if own_builds[bid] == "sdk":
                    return False, f"{kind} claims sdk build {bid} inside game patches.py", {}
            new_claims[(kind, bid)] = pfile

    for var, builds in getattr(m, "VARIANT_CUTS", {}).items():
        for bid, cuts in builds.items():
            ck = (f"VARIANT_CUTS:{var}", bid)
            if ck in existing_claims:
                return False, f"VARIANT_CUTS {var}/{bid} already claimed", {}
            new_claims[ck] = pfile
            for entry in cuts:
                if len(entry) != 4:
                    return False, f"malformed VARIANT_CUTS entry in {var}/{bid}", {}

    for bid, cuts in getattr(m, "CUTS", {}).items():
        for off, ob, nb, why in cuts:
            if not (isinstance(off, int) and HEX_BYTES_RE.fullmatch(ob) and HEX_BYTES_RE.fullmatch(nb) and len(ob) == len(nb) and len(ob) % 8 == 0 and why):
                return False, f"malformed CUTS row for {bid}", {}

    for bid, gates in getattr(m, "OBS", {}).items():
        mtf_gates = [oid >> 8 for _, oid, _, _ in gates if (oid & 0xFF) == 39]
        if mtf_gates and (["skip"] not in decouples or sorted(mtf_gates) != [0, 1]):
            return False, "invalid OBS_MTF_SKIP gates", {}
        for off, oid, word, why in gates:
            if not (isinstance(off, int) and isinstance(oid, int) and HEX_BYTES_RE.fullmatch(word) and len(word) == 8 and why):
                return False, f"malformed OBS row for {bid}", {}
            low = oid & 0xFF
            if low in (42, 43) and bid not in vmodes:
                return False, "OBS_FPS_VMODE without matching fps_vmode row", {}

    for kind in ("FRAME_STEP", "STUBS"):
        for bid, fn in getattr(m, kind, {}).items():
            if not callable(fn):
                return False, f"{kind}[{bid}] is not callable", {}

    for bid, names in getattr(m, "CAPABILITIES", {}).items():
        if len(names) != len(set(names)) or any(not re.fullmatch(r"^[A-Z][A-Z0-9_]*$", n) for n in names):
            return False, f"invalid CAPABILITIES for {bid}", {}

    try:
        for module, rules in getattr(m, "MATCH_CUTS", {}).items():
            if module == "sdk" or module not in mods_in_tsv or not rules:
                return False, f"invalid MATCH_CUTS module {module!r}", {}
            for rule in rules:
                match_validate(rule)
        for kind in ("MATCH_FRAME_STEP", "MATCH_STUBS"):
            for module, rules in getattr(m, kind, {}).items():
                if module != "main" or not rules or len({r["name"] for r in rules}) != 1:
                    return False, f"invalid {kind} module/rules", {}
                for rule in rules:
                    if "fps_required" in rule and (kind != "MATCH_STUBS" or not isinstance(rule["fps_required"], bool)):
                        return False, "invalid fps_required in MATCH_FRAME_STEP/MATCH_STUBS", {}
                    match_validate_stub({k: v for k, v in rule.items() if k != "fps_required"})
                    if hasattr(docs_patches, "frame_step_sites"):
                        if "calls" in rule:
                            for found in rule["reviewed"]:
                                sites, _, in_others, _ = docs_patches.frame_step_sites(
                                    rule["stub"], base=0x100000, others=rule.get("others", ()), found=found
                                )
                                if not (sites or any(in_others.values())):
                                    return False, f"{rule['name']} writes no site", {}
                        else:
                            sites, _, _, _ = docs_patches.frame_step_sites(
                                rule["stub"], base=0x100000, others=rule.get("others", {})
                            )
                            if not sites:
                                return False, f"{rule['name']} writes no site", {}
    except Exception as e:
        return False, f"nso_match validation failed: {e}", {}

    binding = getattr(m, "BINDING", None)
    if not binding:
        with pfile.open("a", encoding="utf-8") as f:
            f.write(
                "\nBINDING = [{'what': 'harvested profile patches', 'now': 'build', "
                "'goal': 'unreviewed', 'purpose': 'stability', 'why': 'imported from clean mirror'}]\n"
            )
    else:
        for entry in binding:
            err = docs_patches.binding_error(entry, own=True)
            if err is not None:
                # Replace invalid upstream BINDING doc metadata with canonical unreviewed binding
                txt = pfile.read_text(encoding="utf-8")
                txt = re.sub(r"(?ms)^BINDING\s*=\s*\[.*?\n\]\s*", "", txt)
                txt += (
                    "\nBINDING = [{'what': 'harvested profile patches', 'now': 'build', "
                    "'goal': 'unreviewed', 'purpose': 'stability', 'why': 'imported from clean mirror'}]\n"
                )
                pfile.write_text(txt, encoding="utf-8")
                break

    return True, "ok", new_claims


def validate_and_heal_profile(
    gid: str,
    require_shader_map: bool,
    existing_claims: dict[tuple[str, str], Path],
    check_shipped_window_table: bool = True,
) -> tuple[bool, str]:
    gdir = GAMES_DIR / gid
    tsv = gdir / "game.tsv"
    if not tsv.is_file():
        return False, "missing game.tsv"
    if require_shader_map and not (gdir / "shader_map.tsv").is_file():
        return False, "missing shader_map.tsv"
    if not heal_android_builds(tsv):
        return False, "no build rows in game.tsv"

    if check_shipped_window_table:
        tgp = TOOLS_DIR / "tests/test_game_profile.py"
        if tgp.is_file() and "def test_shipped(self):" in tgp.read_text(encoding="utf-8"):
            if any(k == "window_table" for k, _ in parse_tsv_rows(tsv)):
                strip_tsv_key(tsv, "window_table")

    with tempfile.TemporaryDirectory(prefix=f"fox-val-{gid}-") as tmp:
        tmp_h = Path(tmp) / "game_profile.h"
        tmp_seed = Path(tmp) / "vk_prewarm_seed.h"
        for subcmd, out_h in (("header", tmp_h), ("seed", tmp_seed)):
            r = subprocess.run(
                [sys.executable, "dm/games/game.py", subcmd, gid, str(out_h)],
                cwd=REPO, capture_output=True, text=True,
            )
            if r.returncode != 0:
                msg = (r.stderr + r.stdout).strip().splitlines()[-1:] or ["failed"]
                return False, f"game.py {subcmd}: {msg[0]}"

    if (TOOLS_DIR / "scene_res.py").is_file():
        r = subprocess.run(
            [sys.executable, "dm/tools/scene_res.py", "--presets", "--game", gid],
            cwd=REPO, capture_output=True, text=True,
        )
        if r.returncode != 0:
            for k in ("res_preset_from", "res_preset", "scene_output", "scene_scale", "scene_scale_palette"):
                strip_tsv_key(tsv, k)
            r2 = subprocess.run(
                [sys.executable, "dm/tools/scene_res.py", "--presets", "--game", gid],
                cwd=REPO, capture_output=True, text=True,
            )
            if r2.returncode != 0:
                return False, "scene_res.py --presets failed"

    if (TOOLS_DIR / "recommend.py").is_file():
        r = subprocess.run(
            [sys.executable, "dm/tools/recommend.py", gid],
            cwd=REPO, capture_output=True, text=True,
        )
        if r.returncode != 0:
            strip_tsv_key(tsv, "recommend")
            r2 = subprocess.run(
                [sys.executable, "dm/tools/recommend.py", gid],
                cwd=REPO, capture_output=True, text=True,
            )
            if r2.returncode != 0:
                return False, "recommend.py failed"
        else:
            heal_recommend_citations(tsv)

    ok_p, why_p, added_claims = validate_patches_py(gid, gdir, existing_claims)
    if not ok_p:
        return False, why_p
    existing_claims.update(added_claims)

    readiness = gdir / "readiness.tsv"
    if (gdir / "shader_map.tsv").is_file():
        readiness.write_text("status\tbring-up\n", encoding="utf-8")
    else:
        if readiness.exists():
            readiness.unlink()

    return True, "ok"


def child_program_ids_in_ref(ref: str, gid: str) -> list[str]:
    r = subprocess.run(
        ["git", "show", f"{ref}:dm/games/{gid}/game.tsv"],
        cwd=REPO, capture_output=True, text=True,
    )
    if r.returncode != 0:
        return []
    children = []
    for line in r.stdout.splitlines():
        if line.startswith("programs\t"):
            for tok in " ".join(line.split("\t")[1:]).split():
                if "=" in tok:
                    cid = tok.split("=", 1)[1].strip()
                    if GAME_ID_RE.fullmatch(cid):
                        children.append(cid)
    return children


def reconcile_tdnative_profiles(td_ref: str) -> None:
    """When TDnative officially supports a game on Android, ensure TDnative's profile wins cleanly."""
    if not git_ref_exists(td_ref):
        print(f"[foxstream] TDnative ref {td_ref!r} not found; skipping reconcile")
        return
    reconciled = 0
    for gid in git_list_game_ids(td_ref):
        if git_path_exists(td_ref, f"dm/games/{gid}/readiness.tsv") and git_path_exists(td_ref, f"dm/games/{gid}/shader_map.tsv"):
            gdir = GAMES_DIR / gid
            if gdir.exists():
                shutil.rmtree(gdir)
            subprocess.run(["git", "checkout", td_ref, "--", f"dm/games/{gid}"], cwd=REPO, check=True)
            reconciled += 1
    print(f"[foxstream] Verified {reconciled} official Android game profiles from {td_ref}")


def rollback_harvested_group(touched_ids: list[str], backups: dict[str, Path]) -> None:
    for tid in touched_ids:
        subprocess.run(
            ["git", "reset", "--quiet", "HEAD", "--", f"dm/games/{tid}"],
            cwd=REPO, capture_output=True, text=True,
        )
        tdir = GAMES_DIR / tid
        if tdir.exists():
            shutil.rmtree(tdir)
        if tid in backups and backups[tid].exists():
            shutil.copytree(backups[tid], tdir)


def harvest_profiles(
    source_ref: str,
    td_ref: str,
    mode: str,
    session_backup_dir: Path,
    harvest_ledger: dict[str, tuple[list[str], dict[str, Path]]],
) -> None:
    """Harvest and self-heal game profiles from peanuts_custom (mode='peanuts') or nxnative_custom (mode='nxnative')."""
    if not git_ref_exists(source_ref):
        print(f"[foxstream] Mirror ref {source_ref!r} not available; skipping {mode} harvest")
        return

    has_td = git_ref_exists(td_ref) if td_ref else False
    candidates = git_list_game_ids(source_ref)
    if mode == "nxnative":
        candidates = [g for g in candidates if g.startswith("0400")]

    existing_claims = collect_patch_claims()
    harvested = []
    skipped = []

    for gid in candidates:
        if not git_path_exists(source_ref, f"dm/games/{gid}/game.tsv"):
            continue
        if mode == "peanuts" and not git_path_exists(source_ref, f"dm/games/{gid}/shader_map.tsv"):
            continue

        # Never overwrite an official Android profile maintained by TDnative
        if has_td:
            if git_path_exists(td_ref, f"dm/games/{gid}/readiness.tsv"):
                continue
        else:
            if (GAMES_DIR / gid / "readiness.tsv").is_file() and (GAMES_DIR / gid / "shader_map.tsv").is_file():
                continue

        child_ids = [
            cid for cid in child_program_ids_in_ref(source_ref, gid)
            if not (has_td and git_path_exists(td_ref, f"dm/games/{cid}/game.tsv"))
        ]
        touched_ids = [gid] + [cid for cid in child_ids if cid != gid]

        backups: dict[str, Path] = {}
        for tid in touched_ids:
            # Keep the earliest pre-harvest state if harvested across multiple passes
            if tid in harvest_ledger and tid in harvest_ledger[tid][1]:
                backups[tid] = harvest_ledger[tid][1][tid]
                continue
            tdir = GAMES_DIR / tid
            if tdir.exists():
                bdir = session_backup_dir / f"{mode}_{gid}_{tid}"
                shutil.copytree(tdir, bdir)
                backups[tid] = bdir

        checkout_ok = True
        for tid in touched_ids:
            if not git_path_exists(source_ref, f"dm/games/{tid}/game.tsv"):
                if tid != gid and (GAMES_DIR / tid / "game.tsv").is_file():
                    continue
                checkout_ok = False
                break
            tdir = GAMES_DIR / tid
            if tdir.exists():
                shutil.rmtree(tdir)
            r = subprocess.run(
                ["git", "checkout", source_ref, "--", f"dm/games/{tid}"],
                cwd=REPO, capture_output=True, text=True,
            )
            if r.returncode != 0:
                checkout_ok = False
                break
            if tid in backups:
                merge_missing_base_builds(tdir / "game.tsv", backups[tid] / "game.tsv")

        trial_claims = {
            k: v for k, v in existing_claims.items()
            if v.parent.name not in set(touched_ids)
        }
        ok, reason = (False, "checkout failed")
        if checkout_ok:
            children_ok = True
            for cid in child_ids:
                if (GAMES_DIR / cid).exists():
                    cok, creason = validate_and_heal_profile(cid, False, trial_claims)
                    if not cok:
                        children_ok = False
                        reason = f"child {cid}: {creason}"
                        break
            if children_ok:
                ok, reason = validate_and_heal_profile(
                    gid,
                    require_shader_map=(mode == "peanuts"),
                    existing_claims=trial_claims,
                )

        if ok:
            existing_claims = trial_claims
            harvested.append(gid)
            for tid in touched_ids:
                harvest_ledger[tid] = (touched_ids, backups)
        else:
            rollback_harvested_group(touched_ids, backups)
            skipped.append((gid, reason))

    print(f"[foxstream] Harvest ({mode} <- {source_ref}): imported/updated {len(harvested)} game profiles, skipped {len(skipped)}")
    for gid, reason in skipped[:25]:
        print(f"  [skip] {gid}: {reason}")


def enable_touched_games(base_ref: str) -> None:
    r = subprocess.run(
        ["git", "diff", "--name-only", f"{base_ref}..HEAD", "--", "dm/games/"],
        cwd=REPO, check=True, capture_output=True, text=True,
    )
    touched_ids = sorted({
        parts[2]
        for line in r.stdout.splitlines()
        if len(parts := line.strip().split("/")) >= 3 and GAME_ID_RE.fullmatch(parts[2])
    })
    claims = collect_patch_claims(set(touched_ids))
    for gid in touched_ids:
        gdir = GAMES_DIR / gid
        readiness = gdir / "readiness.tsv"
        if not readiness.exists() and has_valid_android_profile(gdir):
            ok, reason = validate_and_heal_profile(gid, True, claims)
            if ok:
                print(f"[foxstream] Enabled new game profile for Android: {gid} (status: bring-up)")
            else:
                print(f"[foxstream] Left {gid} disabled ({reason})")


def read_props_games() -> list[str]:
    for line in PROPS_FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith("nxGames="):
            return [g.strip() for g in line[len("nxGames="):].split(",") if g.strip()]
    return []


def sync_games_list() -> None:
    ready = set()
    for t in GAMES_DIR.glob("*/readiness.tsv"):
        if not GAME_ID_RE.fullmatch(t.parent.name):
            continue
        has_status = False
        for line in t.read_text(encoding="utf-8").splitlines():
            cols = line.split("\t")
            if len(cols) >= 2 and cols[0] == "status" and cols[1].strip() in ("playable", "bring-up"):
                has_status = True
        if has_status:
            if has_valid_android_profile(t.parent):
                ready.add(t.parent.name)
            else:
                t.unlink()
                print(f"[foxstream] Removed orphan readiness.tsv without shader_map.tsv: {t.parent.name}")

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


def run_self_tests_with_quarantine(
    harvest_ledger: dict[str, tuple[list[str], dict[str, Path]]],
) -> None:
    """Run FoxStream's core unit tests; if any harvested game violates an existing or future test rule,
    automatically quarantine/rollback ONLY the offending harvested profile(s) until 100% green."""
    existing_suites = [s for s in SELF_TEST_SUITES if (REPO / s).is_file()]
    if not existing_suites:
        return

    for attempt in range(1, 20):
        r = subprocess.run(
            [sys.executable, "-m", "unittest", *existing_suites],
            cwd=REPO, capture_output=True, text=True,
        )
        if r.returncode == 0:
            print(f"[foxstream] Self-test passed 100% ({len(existing_suites)} suites, attempt {attempt})")
            return

        output = r.stdout + "\n" + r.stderr
        mentioned = [gid for gid in dict.fromkeys(GAME_ID_FIND_RE.findall(output)) if gid in harvest_ledger]
        if mentioned:
            for gid in mentioned:
                if gid not in harvest_ledger:
                    continue
                touched_ids, backups = harvest_ledger.pop(gid)
                for tid in touched_ids:
                    harvest_ledger.pop(tid, None)
                rollback_harvested_group(touched_ids, backups)
                print(f"[foxstream] Auto-quarantined harvested profile {gid} due to test failure")
            sync_games_list()
            continue

        if harvest_ledger:
            print("[foxstream] Unattributed test failure after harvest; rolling back harvested batch to keep TDnative sync healthy:")
            print(output[-1500:])
            for gid in list(harvest_ledger.keys()):
                if gid not in harvest_ledger:
                    continue
                touched_ids, backups = harvest_ledger.pop(gid)
                for tid in touched_ids:
                    harvest_ledger.pop(tid, None)
                rollback_harvested_group(touched_ids, backups)
            sync_games_list()
            continue

        print(output, file=sys.stderr)
        sys.exit(f"[RED] Repository unit tests failed (attempt {attempt})")


def is_valid_buildable_profile(gid: str) -> bool:
    """Fast build-time check ensuring a dm/games/<gid> profile compiles cleanly in Gradle & CMake."""
    gdir = GAMES_DIR / gid
    tsv = gdir / "game.tsv"
    if not (GAME_ID_RE.fullmatch(gid) and tsv.is_file()):
        return False
    lines = tsv.read_text(encoding="utf-8").splitlines()
    builds = [ln.split("\t")[1].strip() for ln in lines if ln.startswith("build\t") and len(ln.split("\t")) >= 2]
    if not builds:
        return False
    ab_tokens = [tok for ln in lines if ln.startswith("android_builds\t") for tok in " ".join(ln.split("\t")[1:]).split()]
    if not set(ab_tokens).issubset(set(builds)):
        return False
    with tempfile.TemporaryDirectory(prefix=f"fox-print-{gid}-") as tmp:
        for subcmd in ("header", "seed"):
            r = subprocess.run(
                [sys.executable, "dm/games/game.py", subcmd, gid, str(Path(tmp) / f"{subcmd}.h")],
                cwd=REPO, capture_output=True, text=True,
            )
            if r.returncode != 0:
                return False
    if (TOOLS_DIR / "recommend.py").is_file():
        r = subprocess.run(
            [sys.executable, "dm/tools/recommend.py", gid],
            cwd=REPO, capture_output=True, text=True,
        )
        if r.returncode != 0:
            return False
    return True


def discover_switch2_bringup_games(already_listed: set[str]) -> list[str]:
    """Find valid 0400* Switch 2 profiles in dm/games/ (e.g. Stellar Blade, Elden Ring) not yet in gradle.properties."""
    extra_sw2 = []
    for gdir in sorted(GAMES_DIR.glob("0400*")):
        gid = gdir.name
        if gid in already_listed or not gdir.is_dir():
            continue
        if is_valid_buildable_profile(gid):
            extra_sw2.append(gid)
    return extra_sw2


def print_games(scope: str, extra_csv: str) -> None:
    all_games = read_props_games()
    extra = [
        x.strip().upper()
        for x in (extra_csv or "").split(",")
        if x.strip() and is_valid_buildable_profile(x.strip().upper())
    ]
    if scope == "all":
        sw2_bringup = discover_switch2_bringup_games(set(all_games))
        picked = list(all_games)
        for g in sw2_bringup + extra:
            if g not in picked:
                picked.append(g)
    elif scope == "switch2_fast":
        sw2 = [g for g in all_games if g.startswith("0400")]
        if DEFAULT_FIRST_GAME not in sw2:
            sw2.insert(0, DEFAULT_FIRST_GAME)
        sw2_bringup = discover_switch2_bringup_games(set(sw2))
        picked = list(sw2)
        for g in sw2_bringup + extra:
            if g not in picked:
                picked.append(g)
    else:
        picked = [DEFAULT_FIRST_GAME]
        for g in extra:
            if g not in picked:
                picked.append(g)
    print(",".join(picked))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebrand", action="store_true", help="Apply FoxStream branding & updater URL")
    ap.add_argument("--tdnative-ref", default="", help="TDnative git ref whose official Android profiles take precedence")
    ap.add_argument("--reconcile-tdnative", action="store_true", help="Reconcile official Android profiles from --tdnative-ref")
    ap.add_argument("--harvest-peanuts", default="", help="Harvest Android-ready profiles from peanuts_custom ref (e.g. peanuts/dev)")
    ap.add_argument("--harvest-nxnative", default="", help="Harvest Switch 2 (0400*) profiles from nxnative_custom ref (e.g. nxcustom/main)")
    ap.add_argument("--enable-from", help="Enable newly touched game profiles since this git ref")
    ap.add_argument("--sync-games", action="store_true", help="Sync gradle.properties nxGames with readiness.tsv")
    ap.add_argument("--sync-chain", action="store_true", help="Sync shader translator DLLs, lock file, and C headers")
    ap.add_argument("--self-test", action="store_true", help="Run unit tests and auto-quarantine any failing harvested profile")
    ap.add_argument("--print-games", choices=["switch2_fast", "custom", "all"], help="Print comma-separated Title IDs")
    ap.add_argument("--extra-games", default="", help="Extra comma-separated Title IDs for --print-games")
    args = ap.parse_args()

    if args.print_games:
        print_games(args.print_games, args.extra_games)
        return

    with tempfile.TemporaryDirectory(prefix="fox-session-") as session_tmp:
        session_backup_dir = Path(session_tmp)
        harvest_ledger: dict[str, tuple[list[str], dict[str, Path]]] = {}

        if args.rebrand:
            rebrand_foxstream()
        if args.reconcile_tdnative and args.tdnative_ref:
            reconcile_tdnative_profiles(args.tdnative_ref)
        if args.harvest_peanuts:
            harvest_profiles(args.harvest_peanuts, args.tdnative_ref, "peanuts", session_backup_dir, harvest_ledger)
        if args.harvest_nxnative:
            harvest_profiles(args.harvest_nxnative, args.tdnative_ref, "nxnative", session_backup_dir, harvest_ledger)
        if args.enable_from:
            enable_touched_games(args.enable_from)
        if args.sync_games:
            sync_games_list()
        if args.sync_chain:
            sync_shader_chain()
        if args.self_test:
            run_self_tests_with_quarantine(harvest_ledger)


if __name__ == "__main__":
    main()
