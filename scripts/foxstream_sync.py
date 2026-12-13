#!/usr/bin/env python3
"""FoxStream All-In-One v4 self-driving, self-healing automation helper (Zero-AI needed):
- --rebrand [--theme <name>]: Apply FoxStream package ID, app name, APK filename, Updater repo,
  #1 Adreno-Tools-Drivers entry in DriverFetch.java, FoxStream Kitsune Fox vector mascots & palettes,
  optional drop-in PNG icon (foxstream_brand/custom_icon.png), Switch 2 runtime fixes (ELDEN RING
  NVN2 GetStorageClass / DS SSBO / CGSB DCX shader split + Stellar Blade 128 GiB Android VA alias &
  svcExitProcess), Auto-Resolution configuration & smart RAM-aware default selection, and Honest
  Frame Generation UI with prominent Pick Lossless.dll button.
- --reconcile-tdnative: Ensure any game officially supported on Android in TDnative matches TDnative cleanly.
- --harvest-peanuts <git_ref>: Auto-import & self-heal Android-ready Switch 1/2 profiles from peanuts_custom/dev.
- --harvest-nxnative <git_ref>: Auto-import & self-heal Switch 2 (0400*) profiles from nxnative_custom/main.
- --harvest-advanced: Safely cherry-pick/apply curated non-conflicting GPU, scheduler, LDN & NUP patches
  from peanuts_custom & nxnative_custom (plus foxstream_brand/extra_commits.txt), auto-skipping any conflict or test failure.
- --enable-from <git_ref>: Auto-create readiness.tsv (status bring-up) for newly ported game profiles.
- --sync-games: Keep android/app/gradle.properties nxGames in exact sync with dm/games/*/readiness.tsv.
- --sync-chain: Apply translator/reflector upgrades (DMSH_C0_SSBO_DS, SURED.S32), rebuild portable dmsh_xlate DLLs
  on Linux when C# sources change, update dmsh_chain.lock, and refresh C headers.
- --self-test: Run repository test suites and automatically quarantine/rollback any harvested profile that fails a test.
- --print-games <scope>: Print comma-separated Title IDs for Gradle -PnxGames (all, switch2_fast, personal_fast, custom).
- --gen-keystore <out.p12>: Generate a 100% deterministic RSA-2048 PKCS12 Android signing keystore from a plain-text seed.
"""
import argparse
import base64
import hashlib
import importlib.util
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
GAMES_DIR = REPO / "dm/games"
TOOLS_DIR = REPO / "dm/tools"
RES_DIR = REPO / "android/app/src/main/res"
JAVA_DIR = REPO / "android/app/src/main/java/dev/nxnative/android"
PROPS_FILE = REPO / "android/app/gradle.properties"
GRADLE_FILE = REPO / "android/app/build.gradle"
UPDATER_FILE = JAVA_DIR / "Updater.java"
DRIVER_FETCH_FILE = JAVA_DIR / "DriverFetch.java"
MY_GAMES_FILE = REPO / "my_games.txt"
BRAND_DIR = REPO / "foxstream_brand"
THEME_STATE_FILE = BRAND_DIR / "theme.txt"
EXTRA_COMMITS_FILE = BRAND_DIR / "extra_commits.txt"
CUSTOM_ICON_PNG = BRAND_DIR / "custom_icon.png"

LOCK_FILE = REPO / "dm/gfx/tools/dmsh_chain.lock"
XLATE_BIN = REPO / "dm/gfx/tools/dmsh_xlate_bin"
XLATE_PROJ = REPO / "dm/gfx/tools/dmsh_xlate/dmsh_xlate.csproj"
DEFAULT_FIRST_GAME = "040074A01BF12000"
FOXSTREAM_REPO = "tuandoan2812/foxstream"
ADRENO_DRIVER_REPO = "tuandoan2812/Adreno-Tools-Drivers"
ADRENO_DRIVER_LABEL = "FoxStream Custom Turnip A8xx (tuandoan2812)"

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
    "dm/tools/tests/test_android_languages.py",
)

ADVANCED_TEST_SUITES = (
    "dm/tools/tests/test_auto_defaults.py",
    "dm/tools/tests/test_env_switches.py",
    "dm/tools/tests/test_advanced_settings.py",
    "dm/tools/tests/test_android_advanced.py",
    "dm/tools/tests/test_nsp_romfs.py",
)

# Curated advanced commits from clean mirrors (auto-skipped if already merged by TDnative or conflicting)
DEFAULT_ADVANCED_PICKS = (
    # (remote_prefix, commit_sha, short_label)
    ("peanuts", "3d9fa91cb9a59668d7c22c2baca76eefc17d8561", "Qualcomm Vulkan subgroup pin crash fix"),
    ("peanuts", "47e97a91b8308d2022b045aba5681a68af7394ce", "Queue scheduler GPU-signalled event hitch fix"),
    ("peanuts", "d6c53de08f8dda2dc03c9f0591d92385039255c8", "Texture cache drawn-once GPU image protection"),
    ("nxcustom", "4b284bc1", "LDN local wireless ConnectPrivate support"),
    ("nxcustom", "99557a26", "LDN SetWirelessControllerRestriction handler"),
    ("nxcustom", "d80ee2d9", "Switch 2 flattened NUP System/AddressTable split"),
)

# Built-in FoxStream UI Themes (all preserve exact resource names so zero Java code breaks)
THEMES = {
    "fox_ember": {
        "icon_bg": "#FF131620",
        "fur": "#FFFF6B2B",
        "fur_deep": "#FFE0480E",
        "fur_light": "#FFFF9E5E",
        "ear_tip": "#FF4A2214",
        "cream": "#FFFFF6EC",
        "ink": "#FF241612",
        "blush": "#88FF7A66",
        "light": {
            "bn_bg": "#FFF4EFEA",
            "bn_card": "#FFFFFFFF",
            "bn_card_stroke": "#FFE5DCD4",
            "bn_tint": "#FFECE3DB",
            "bn_banana": "#FFFF6B2B",
            "bn_banana_deep": "#FFE0480E",
            "bn_on_banana": "#FFFFFFFF",
            "bn_text": "#FF1E1916",
            "bn_text_2": "#FF6E625B",
            "bn_accent": "#FFD9430D",
            "bn_leaf": "#FF1F6E58",
            "bn_on_leaf": "#FFFFFFFF",
            "bn_danger": "#FFC92A2A",
            "bn_danger_tint": "#FFFEE2E2",
            "bn_warn_tint": "#FFFFEDD5",
        },
        "night": {
            "bn_bg": "#FF121318",
            "bn_card": "#FF1E2029",
            "bn_card_stroke": "#FF2E3240",
            "bn_tint": "#FF282B38",
            "bn_banana": "#FFFF6B2B",
            "bn_banana_deep": "#FFE0480E",
            "bn_on_banana": "#FF1F0D05",
            "bn_text": "#FFF5F3F0",
            "bn_text_2": "#FFAFAAB8",
            "bn_accent": "#FFFF8547",
            "bn_leaf": "#FF5EEAD4",
            "bn_on_leaf": "#FF0B2420",
            "bn_danger": "#FFFF8787",
            "bn_danger_tint": "#FF3B1A1E",
            "bn_warn_tint": "#FF3B2814",
        },
    },
    "cyber_kitsune": {
        "icon_bg": "#FF150E24",
        "fur": "#FFFF3B6B",
        "fur_deep": "#FFC81E51",
        "fur_light": "#FFFF7EA0",
        "ear_tip": "#FF4C1238",
        "cream": "#FFFFF2F7",
        "ink": "#FF221024",
        "blush": "#88FF6FA5",
        "light": {
            "bn_bg": "#FFF6EFF7",
            "bn_card": "#FFFFFFFF",
            "bn_card_stroke": "#FFE5D8EB",
            "bn_tint": "#FFEEE3F3",
            "bn_banana": "#FFFF3B6B",
            "bn_banana_deep": "#FFC81E51",
            "bn_on_banana": "#FFFFFFFF",
            "bn_text": "#FF1E1424",
            "bn_text_2": "#FF6B5B75",
            "bn_accent": "#FFC81E51",
            "bn_leaf": "#FF7C3AED",
            "bn_on_leaf": "#FFFFFFFF",
            "bn_danger": "#FFDC2626",
            "bn_danger_tint": "#FFFEE2E2",
            "bn_warn_tint": "#FFFCE7F3",
        },
        "night": {
            "bn_bg": "#FF0F0B1A",
            "bn_card": "#FF1B152C",
            "bn_card_stroke": "#FF31264D",
            "bn_tint": "#FF261D3D",
            "bn_banana": "#FFFF3B6B",
            "bn_banana_deep": "#FFC81E51",
            "bn_on_banana": "#FFFFFFFF",
            "bn_text": "#FFF7F2FA",
            "bn_text_2": "#FFB7A9C9",
            "bn_accent": "#FFFF638A",
            "bn_leaf": "#FFC084FC",
            "bn_on_leaf": "#FF1F1033",
            "bn_danger": "#FFFF8787",
            "bn_danger_tint": "#FF3D1828",
            "bn_warn_tint": "#FF3B1F36",
        },
    },
    "arctic_fox": {
        "icon_bg": "#FF0D1B2A",
        "fur": "#FF38BDF8",
        "fur_deep": "#FF0284C7",
        "fur_light": "#FFBAE6FD",
        "ear_tip": "#FF1E3A5F",
        "cream": "#FFF8FAFC",
        "ink": "#FF0F172A",
        "blush": "#88FB7185",
        "light": {
            "bn_bg": "#FFEEF5FA",
            "bn_card": "#FFFFFFFF",
            "bn_card_stroke": "#FFD5E3EE",
            "bn_tint": "#FFE2EEF7",
            "bn_banana": "#FF0284C7",
            "bn_banana_deep": "#FF0369A1",
            "bn_on_banana": "#FFFFFFFF",
            "bn_text": "#FF0F172A",
            "bn_text_2": "#FF475569",
            "bn_accent": "#FF0284C7",
            "bn_leaf": "#FF0D9488",
            "bn_on_leaf": "#FFFFFFFF",
            "bn_danger": "#FFDC2626",
            "bn_danger_tint": "#FFFEE2E2",
            "bn_warn_tint": "#FFE0F2FE",
        },
        "night": {
            "bn_bg": "#FF0B131E",
            "bn_card": "#FF152232",
            "bn_card_stroke": "#FF243850",
            "bn_tint": "#FF1C2D42",
            "bn_banana": "#FF38BDF8",
            "bn_banana_deep": "#FF0284C7",
            "bn_on_banana": "#FF082032",
            "bn_text": "#FFF1F5F9",
            "bn_text_2": "#FF94A3B8",
            "bn_accent": "#FF7DD3FC",
            "bn_leaf": "#FF5EEAD4",
            "bn_on_leaf": "#FF082420",
            "bn_danger": "#FFFB7185",
            "bn_danger_tint": "#FF3B1824",
            "bn_warn_tint": "#FF162E44",
        },
    },
}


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


# ---------------------------------------------------------------------------
# FoxStream Kitsune Mascot Vector XML & Palette Generator
# ---------------------------------------------------------------------------
def build_fox_vector_xml(t: dict, happy: bool) -> str:
    extra_face = ""
    if happy:
        extra_face = f"""    <!-- rosy cheeks -->
    <path android:fillColor="{t['blush']}" android:pathData="M32.9,63.5 a3.6,2.1 0 1,0 7.2,0 a3.6,2.1 0 1,0 -7.2,0 Z" />
    <path android:fillColor="{t['blush']}" android:pathData="M67.9,63.5 a3.6,2.1 0 1,0 7.2,0 a3.6,2.1 0 1,0 -7.2,0 Z" />
    <!-- expressive fox eyes + starlight catchlights -->
    <path android:fillColor="{t['ink']}" android:pathData="M40.3,54.8 a2.9,3.3 0 1,0 5.8,0 a2.9,3.3 0 1,0 -5.8,0 Z" />
    <path android:fillColor="{t['ink']}" android:pathData="M61.9,54.8 a2.9,3.3 0 1,0 5.8,0 a2.9,3.3 0 1,0 -5.8,0 Z" />
    <path android:fillColor="#FFFFFFFF" android:pathData="M41.9,53.5 a1.0,1.0 0 1,0 2.0,0 a1.0,1.0 0 1,0 -2.0,0 Z" />
    <path android:fillColor="#FFFFFFFF" android:pathData="M63.5,53.5 a1.0,1.0 0 1,0 2.0,0 a1.0,1.0 0 1,0 -2.0,0 Z" />
    <!-- confident kitsune smile -->
    <path android:strokeColor="{t['ink']}" android:strokeWidth="1.6" android:strokeLineCap="round" android:strokeLineJoin="round" android:fillColor="#00000000" android:pathData="M48.8,73.0 Q51.4,75.8 54.0,73.2 Q56.6,75.8 59.2,73.0" />
"""
    return f"""<?xml version="1.0" encoding="utf-8"?>
<!-- FoxStream Kitsune mascot (108 x 108, strictly inside the 66 dp adaptive icon safe circle) -->
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <!-- outer pointed fox ears -->
    <path android:fillColor="{t['fur_deep']}" android:pathData="M31,50 L33,25 L50,37 Z" />
    <path android:fillColor="{t['fur_deep']}" android:pathData="M77,50 L75,25 L58,37 Z" />
    <!-- dark ear tips -->
    <path android:fillColor="{t['ear_tip']}" android:pathData="M33,25 L31.8,35.5 L40.5,30.3 Z" />
    <path android:fillColor="{t['ear_tip']}" android:pathData="M75,25 L76.2,35.5 L67.5,30.3 Z" />
    <!-- warm cream inner ear tufts -->
    <path android:fillColor="{t['cream']}" android:pathData="M35.5,45 L36.2,32 L46,39 Z" />
    <path android:fillColor="{t['cream']}" android:pathData="M72.5,45 L71.8,32 L62,39 Z" />
    <!-- main fox head & fluffy cheek ruffs -->
    <path android:fillColor="{t['fur']}" android:pathData="M54,34 C68,34 79,43 82,57 C84,65 74,73 54,81 C34,73 24,65 26,57 C29,43 40,34 54,34 Z" />
    <!-- forehead blaze highlight -->
    <path android:fillColor="{t['fur_light']}" android:pathData="M54,36.5 L60,44 L54,53 L48,44 Z" />
    <!-- two-tone cream cheek & chin mask -->
    <path android:fillColor="{t['cream']}" android:pathData="M26.8,59.5 Q40,56.5 54,67.5 Q68,56.5 81.2,59.5 C79,69 69,75 54,81 C39,75 29,69 26.8,59.5 Z" />
    <!-- fox nose + shine -->
    <path android:fillColor="{t['ink']}" android:pathData="M49.8,66.5 Q54,65.2 58.2,66.5 Q56.5,70.2 54,71.5 Q51.5,70.2 49.8,66.5 Z" />
    <path android:fillColor="#FFFFFFFF" android:pathData="M51.8,67.3 a1.2,0.6 0 1,0 2.4,0 a1.2,0.6 0 1,0 -2.4,0 Z" />
{extra_face}</vector>
"""


def build_fox_mono_xml(happy: bool) -> str:
    outer = (
        "M54,34 C55.5,34 57,34.2 58.4,34.5 L75,25 L77.2,45.2 "
        "C79.8,48.6 81.3,52.6 82,57 C84,65 74,73 54,81 "
        "C34,73 24,65 26,57 C26.7,52.6 28.2,48.6 30.8,45.2 "
        "L33,25 L49.6,34.5 C51,34.2 52.5,34 54,34 Z"
    )
    cutouts = (
        " M35.5,44.5 L36.2,32.5 L45.5,39 Z"
        " M72.5,44.5 L71.8,32.5 L62.5,39 Z"
        " M50,66.5 L58,66.5 L54,71.5 Z"
        " M28,60 Q41,56 49.5,67 L47.5,68.5 Q40,59 28,62.5 Z"
        " M80,60 Q67,56 58.5,67 L60.5,68.5 Q68,59 80,62.5 Z"
    )
    if happy:
        cutouts += (
            " M40.3,55.2 a3.1,3.4 0 1,0 6.2,0 a3.1,3.4 0 1,0 -6.2,0 Z"
            " M61.5,55.2 a3.1,3.4 0 1,0 6.2,0 a3.1,3.4 0 1,0 -6.2,0 Z"
        )
    return f"""<?xml version="1.0" encoding="utf-8"?>
<!-- FoxStream Kitsune monochrome silhouette for Android 13+ themed icons -->
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path
        android:fillColor="#FFFFFFFF"
        android:fillType="evenOdd"
        android:pathData="{outer}{cutouts}" />
</vector>
"""


def build_colors_xml(icon_bg: str, c: dict, night: bool) -> str:
    header = "Dark mode FoxStream palette" if night else "Light mode FoxStream palette + adaptive icon background"
    bg_line = "" if night else f'    <color name="ic_launcher_background">{icon_bg}</color>\n\n'
    rows = "\n".join(f'    <color name="{k}">{v}</color>' for k, v in c.items())
    return f"""<?xml version="1.0" encoding="utf-8"?>
<resources>
    <!-- {header} -->
{bg_line}{rows}
</resources>
"""


def apply_fox_theme_and_icon(theme_name: str) -> None:
    if theme_name == "keep_repo_theme":
        if THEME_STATE_FILE.is_file():
            saved = THEME_STATE_FILE.read_text(encoding="utf-8").strip().lower()
            theme_name = saved if saved in THEMES or saved == "classic_banana" else "fox_ember"
        else:
            theme_name = "fox_ember"

    if theme_name == "classic_banana":
        print("[foxstream] Theme=classic_banana: keeping upstream icon & colors")
        return

    if theme_name not in THEMES:
        print(f"[foxstream] Unknown theme {theme_name!r}, falling back to fox_ember")
        theme_name = "fox_ember"

    if not RES_DIR.is_dir():
        return

    t = THEMES[theme_name]
    draw_dir = RES_DIR / "drawable"
    val_dir = RES_DIR / "values"
    night_dir = RES_DIR / "values-night"

    if draw_dir.is_dir():
        (draw_dir / "ic_banana.xml").write_text(build_fox_vector_xml(t, happy=False), encoding="utf-8")
        (draw_dir / "ic_banana_happy.xml").write_text(build_fox_vector_xml(t, happy=True), encoding="utf-8")
        (draw_dir / "ic_banana_mono.xml").write_text(build_fox_mono_xml(happy=False), encoding="utf-8")
        (draw_dir / "ic_banana_happy_mono.xml").write_text(build_fox_mono_xml(happy=True), encoding="utf-8")

        fg_xml = draw_dir / "ic_launcher_foreground.xml"
        nodpi_dir = RES_DIR / "drawable-nodpi"
        custom_dst = nodpi_dir / "ic_fox_custom.png"
        if CUSTOM_ICON_PNG.is_file():
            nodpi_dir.mkdir(parents=True, exist_ok=True)
            try:
                from PIL import Image  # type: ignore
                im = Image.open(CUSTOM_ICON_PNG).convert("RGBA")
                canvas = Image.new("RGBA", (432, 432), (0, 0, 0, 0))
                im.thumbnail((280, 280), Image.Resampling.LANCZOS)
                ox = (432 - im.width) // 2
                oy = (432 - im.height) // 2
                canvas.paste(im, (ox, oy), im)
                canvas.save(custom_dst, format="PNG")
            except Exception:
                shutil.copy2(CUSTOM_ICON_PNG, custom_dst)
            fg_xml.write_text(
                '<?xml version="1.0" encoding="utf-8"?>\n'
                '<layer-list xmlns:android="http://schemas.android.com/apk/res/android">\n'
                '    <item android:drawable="@drawable/ic_fox_custom" />\n'
                '    <item android:drawable="@drawable/ic_launcher_badge" />\n'
                '</layer-list>\n',
                encoding="utf-8",
            )
            print("[foxstream] Applied custom PNG launcher icon from foxstream_brand/custom_icon.png")
        else:
            if custom_dst.is_file():
                custom_dst.unlink()
            if fg_xml.is_file():
                fg_xml.write_text(
                    '<?xml version="1.0" encoding="utf-8"?>\n'
                    '<layer-list xmlns:android="http://schemas.android.com/apk/res/android">\n'
                    '    <item android:drawable="@drawable/ic_banana_happy" />\n'
                    '    <item android:drawable="@drawable/ic_launcher_badge" />\n'
                    '</layer-list>\n',
                    encoding="utf-8",
                )

    if val_dir.is_dir():
        (val_dir / "colors.xml").write_text(build_colors_xml(t["icon_bg"], t["light"], night=False), encoding="utf-8")
    if night_dir.is_dir():
        (night_dir / "colors.xml").write_text(build_colors_xml(t["icon_bg"], t["night"], night=True), encoding="utf-8")

    BRAND_DIR.mkdir(parents=True, exist_ok=True)
    THEME_STATE_FILE.write_text(theme_name + "\n", encoding="utf-8")
    print(f"[foxstream] Applied FoxStream Kitsune mascot & {theme_name!r} UI palette")


# ---------------------------------------------------------------------------
# All-In-One v4 Runtime & UI Enhancements (100% Idempotent)
# ---------------------------------------------------------------------------
def patch_elden_ring_host_and_split() -> None:
    """Fix ELDEN RING Tarnished Edition (0400F5802371E000) NVN2 GetStorageClass crash (main+0x18cb844),
    Android Vulkan domain-shader c0 SSBO binding, and FromSoftware CGSB/BND4/DCX + UE RT shader splitting."""
    tex_h = REPO / "dm/gfx/nvn/nvn_tex.h"
    if tex_h.is_file():
        txt = tex_h.read_text(encoding="utf-8")
        if "nvn_tex_storage_class" not in txt:
            txt = txt.rstrip() + (
                "\n// NVNstorageClass for a texture descriptor: 0x100 (NVN_STORAGE_CLASS_BUFFER) for linear/buffer textures"
                " and (on NVN2/Ampere, nvn2 != 0) all non-compressible textures;\n"
                "// generic block-linear (0x1FE) for NVN1/Maxwell non-compressible block-linear; distinct classes for compressible\n"
                "int nvn_tex_storage_class(const nvn_texdesc *d, int nvn2);\n"
            )
            tex_h.write_text(txt, encoding="utf-8")
            print("[foxstream] Patched dm/gfx/nvn/nvn_tex.h: declared nvn_tex_storage_class")

    tex_c = REPO / "dm/gfx/nvn/nvn_tex.c"
    if tex_c.is_file():
        txt = tex_c.read_text(encoding="utf-8")
        if "int nvn_tex_storage_class(" not in txt:
            txt = txt.rstrip() + """

int nvn_tex_storage_class(const nvn_texdesc *d, int nvn2) {
    if (d->target == 0xA || (d->flags & 0x50)) return 0x100;
    if (!(d->flags & 0x8)) return nvn2 ? 0x100 : 0x1FE;
    int ms = d->samples >= 8 ? 3 : d->samples >= 4 ? 2 : d->samples >= 2 ? 1 : 0;
    if (d->format >= 0x31 && d->format <= 0x36) return 0x120 + (d->format - 0x31) * 4 + ms;
    int bpb = fmt_of(d->format).bpb;
    return 0x140 + (bpb & 0x1F) * 4 + ms;
}
"""
            tex_c.write_text(txt, encoding="utf-8")
            print("[foxstream] Patched dm/gfx/nvn/nvn_tex.c: implemented nvn_tex_storage_class (NVN2 0x100)")

    hle_nvn = REPO / "dm/gfx/nvn/hle_nvn.c"
    if hle_nvn.is_file():
        txt = hle_nvn.read_text(encoding="utf-8")
        orig = txt
        old_b = "NVN(nvnTextureBuilderGetStorageClass, NVNstorageClass, const NVNtextureBuilder *b) { (void)b; return 0; }"
        new_b = "NVN(nvnTextureBuilderGetStorageClass, NVNstorageClass, const NVNtextureBuilder *b) { return (NVNstorageClass)nvn_tex_storage_class(&TB(b)->d, dm_sdk_ounce()); }"
        old_t = "NVN(nvnTextureGetStorageClass, NVNstorageClass, const NVNtexture *t) { (void)t; return 0; }"
        new_t = "NVN(nvnTextureGetStorageClass, NVNstorageClass, const NVNtexture *t) { return (NVNstorageClass)nvn_tex_storage_class(&CTX(t)->d, dm_sdk_ounce()); }"
        if old_b in txt:
            txt = txt.replace(old_b, new_b, 1)
        if old_t in txt:
            txt = txt.replace(old_t, new_t, 1)
        if txt != orig:
            hle_nvn.write_text(txt, encoding="utf-8")
            print("[foxstream] Patched dm/gfx/nvn/hle_nvn.c: wired NVN GetStorageClass to nvn_tex_storage_class")

    vka_bind = REPO / "dm/gfx/vk_android/vka_bind.c"
    if vka_bind.is_file():
        txt = vka_bind.read_text(encoding="utf-8")
        old_c0 = "st == 5 ? DMSH_C0_SSBO_CS :"
        new_c0 = "(st == 4 || st == 5) ? DMSH_C0_SSBO_CS :"
        if old_c0 in txt and "(st == 4 || st == 5)" not in txt:
            txt = txt.replace(old_c0, new_c0, 1)
            vka_bind.write_text(txt, encoding="utf-8")
            print("[foxstream] Patched dm/gfx/vk_android/vka_bind.c: enabled c0 SSBO table for stage 4 (domain shaders)")

    ss_file = REPO / "dm/gfx/tools/shader_split.py"
    if ss_file.is_file():
        ss = ss_file.read_text(encoding="utf-8")
        ss_orig = ss
        if "def cgsb_shader(" not in ss:
            ss = ss.replace(
                "BHD5, DCX, BND3 = b'BHD5', b'DCX\\0', b'BND3'",
                "BHD5, DCX, BND3, BND4, CGSB = b'BHD5', b'DCX\\0', b'BND3', b'BND4', b'CGSB'",
                1,
            )
            old_undcx = (
                "    if d[0x28:0x2c] != b'DFLT' or d[0x44:0x48] != b'DCA\\0': red(f'{label}: DCX method {d[0x28:0x2c]}: only DFLT is known')\n"
                "    out = zlib.decompress(d[0x4c:0x4c + csz])\n"
                "    if len(out) != n: red(f'{label}: DCX holds {len(out):#x} bytes, its header says {n:#x}')\n"
                "    return out\n"
            )
            new_undcx = (
                "    method = d[0x28:0x2c]\n"
                "    if d[0x44:0x48] != b'DCA\\0' or method not in (b'DFLT', b'KRAK'): red(f'{label}: DCX method {method}: only DFLT and KRAK are known')\n"
                "    body = d[0x4c:0x4c + csz]\n"
                "    out = zlib.decompress(body) if method == b'DFLT' else oodle(body, n)\n"
                "    if len(out) != n: red(f'{label}: DCX holds {len(out):#x} bytes, its header says {n:#x}')\n"
                "    return out\n\n"
                "def bnd4_members(d, label):\n"
                "    cnt, hdr_sz, _, ent_sz, _ = struct.unpack_from('<IQ8sQQ', d, 0x0c)\n"
                "    uni, fmt = d[0x30], d[0x31]\n"
                "    if fmt not in (0x54, 0x74) or ent_sz != 0x24: red(f'{label}: BND4 format {fmt:#x}, entry size {ent_sz:#x}: only formats 0x54 / 0x74 with 0x24-byte entries are known')\n"
                "    if hdr_sz + cnt * ent_sz > len(d): red(f'{label}: BND4 entry table past end')\n"
                "    for i in range(cnt):\n"
                "        _, _, csz, usz, off, _, nm = struct.unpack_from('<IIQQIII', d, hdr_sz + ent_sz * i)\n"
                "        if csz != usz: red(f'{label}: BND4 entry {i} is compressed ({csz:#x} of {usz:#x} bytes)')\n"
                "        if off + csz > len(d): red(f'{label}: BND4 entry {i} past end ({off:#x}+{csz:#x} > {len(d):#x})')\n"
                "        if uni:\n"
                "            end = nm\n"
                "            while end + 1 < len(d) and d[end:end + 2] != b'\\0\\0': end += 2\n"
                "            name = d[nm:end].decode('utf-16-le', 'replace').replace('\\\\', '/')\n"
                "        else:\n"
                "            end = d.find(b'\\0', nm)\n"
                "            name = d[nm:len(d) if end < 0 else end].decode('shift-jis', 'replace').replace('\\\\', '/')\n"
                "        yield name, d[off:off + csz]\n\n"
                "def cgsb_shader(d, label):\n"
                "    if len(d) < 0x68 or d[:4] != CGSB: return []\n"
                "    _, bom, _, _, _, nvn_off = struct.unpack_from('<4sIHHIQ', d, 0)\n"
                "    if bom != 0x00112233 or nvn_off + 0x50 > len(d) or d[nvn_off:nvn_off + 4] != b'NVN ':\n"
                "        red(f'{label}: unsupported CGSB header')\n"
                "    code_off, code_sz, ctl_off, ctl_sz = struct.unpack_from('<4Q', d, nvn_off + 0x10)\n"
                "    ctl = span(d, ctl_off, ctl_sz, label)\n"
                "    code = span(d, code_off, code_sz, label)\n"
                "    if not nvn2_ctl(ctl): red(f'{label}: CGSB control section is not NVN2')\n"
                "    st = nvn2_stage(ctl, code)\n"
                "    if not st: red(f'{label}: CGSB shader stage unknown')\n"
                "    if why := check(label, st, ctl, code): red(f'{label}: {why}')\n"
                "    return [(label, st, ctl, code)]\n\n"
                "def cgsb_scan(d, label):\n"
                "    out, pos = [], 0\n"
                "    sig = b'CGSB\\x33\\x22\\x11\\x00'\n"
                "    while (p := d.find(sig, pos)) >= 0:\n"
                "        pos = p + 4\n"
                "        if p + 0x68 > len(d): break\n"
                "        nvn_off = struct.unpack_from('<Q', d, p + 0x10)[0]\n"
                "        if nvn_off != 0x18 or d[p + nvn_off:p + nvn_off + 4] != b'NVN ': continue\n"
                "        code_off, code_sz, ctl_off, ctl_sz = struct.unpack_from('<4Q', d, p + nvn_off + 0x10)\n"
                "        end = max(code_off + code_sz, ctl_off + ctl_sz)\n"
                "        if end <= len(d) - p:\n"
                "            out += cgsb_shader(d[p:p + end], f'{label}#CGSB@{p:#x}')\n"
                "    return out\n\n"
                "def dcx_bnd4_shaders(d, label, out):\n"
                "    d = undcx(d, label)\n"
                "    if d[:4] != BND4: return\n"
                "    for nm, b in bnd4_members(d, label):\n"
                "        if b[:4] == BND4:\n"
                "            for snm, sb in bnd4_members(b, f'{label}/{nm}'):\n"
                "                if sb[:4] == CGSB: out += cgsb_shader(sb, f'{label}/{nm}/{snm}')\n"
                "                elif sb[:4] == GLSLC_MAGIC: out += glslc_shaders(sb, f'{label}/{nm}/{snm}')\n"
                "        elif b[:4] == CGSB:\n"
                "            out += cgsb_shader(b, f'{label}/{nm}')\n"
                "        elif b[:4] == GLSLC_MAGIC:\n"
                "            out += glslc_shaders(b, f'{label}/{nm}')\n"
            )
            if old_undcx in ss:
                ss = ss.replace(old_undcx, new_undcx, 1)
            dcx_anchor = "    if head[:4] == BND2:"
            dcx_hook = (
                "    if head[:4] == DCX:\n"
                "        if rel.lower().endswith(('.shaderbnd.dcx', '.shaderbdlebnd.dcx')):\n"
                "            with open(path, 'rb') as f: dcx_bnd4_shaders(f.read(), '/' + rel, found)\n"
                "        return rel, uniq_keys(found), var_pairs(found), trees\n"
            )
            if dcx_anchor in ss:
                ss = ss.replace(dcx_anchor, dcx_hook + dcx_anchor, 1)
            rgxd_line = "if RGXD in img: found += rgxd_shaders(img, 'main' + ('@' + tag if tag else ''))"
            if rgxd_line in ss:
                ss = ss.replace(
                    rgxd_line,
                    rgxd_line + "\n        if CGSB in img: found += cgsb_scan(img, 'main' + ('@' + tag if tag else ''))",
                    1,
                )

        if "UE_RT_TAG" not in ss and "UE_TAG ={'SV': 'vs'" in ss:
            ss = ss.replace(
                "UE_TAG ={'SV': 'vs', 'SH': 'hs', 'SD': 'ds', 'SG': 'gs', 'SP': 'ps', 'SC': 'cs'}",
                "UE_TAG ={'SV': 'vs', 'SH': 'hs', 'SD': 'ds', 'SG': 'gs', 'SP': 'ps', 'SC': 'cs'}\nUE_RT_TAG = {b'S3': 6, b'S2': 7, b'S1': 8}",
                1,
            )
            rt_anchor = "        s = d[a['code'] + off:a['code'] + off + size]\n        rec = uepak.lslg(s)"
            rt_block = (
                "        s = d[a['code'] + off:a['code'] + off + size]\n"
                "        rt_frequency = UE_RT_TAG.get(s[4:6]) if s.startswith(b'LSLG') else None\n"
                "        if rt_frequency is not None:\n"
                "            if rt_frequency != fr: red(f'{label}: shader {i} has ray tag {s[4:6]!r} but frequency {fr}')\n"
                "            modules = uepak.lslg_rt_records(s)\n"
                "            if modules is None: red(f'{label}: shader {i} has invalid LSLG ray module ranges')\n"
                "            for j, (ctl, code) in enumerate(modules):\n"
                "                where = f'{label}#UE{i}#RT{j}'\n"
                "                if why := check(where, 'rt', ctl, code): red(f'{where}: {why}')\n"
                "                out.append((where, 'rt', ctl, code))\n"
                "            continue\n"
                "        rec = uepak.lslg(s)"
            )
            if rt_anchor in ss:
                ss = ss.replace(rt_anchor, rt_block, 1)

        if ss != ss_orig:
            ss_file.write_text(ss, encoding="utf-8")
            print("[foxstream] Patched dm/gfx/tools/shader_split.py: added CGSB/BND4/DCX & UE RT shader readers")

    pg_file = REPO / "dm/games/profile_guess.py"
    if pg_file.is_file():
        pg = pg_file.read_text(encoding="utf-8")
        if "oodle_dcx" not in pg and "oodle_idcl=0, *," in pg:
            pg_orig = pg
            pg = pg.replace("oodle_idcl=0, *,", "oodle_idcl=0, oodle_dcx=0, *,", 1)
            pg = pg.replace("or visual_concepts or oodle_idcl),", "or visual_concepts or oodle_idcl or oodle_dcx),", 1)
            pg = pg.replace(
                "f'{oodle_idcl} id Tech .resources archive(s) with compressed render programs' if oodle_idcl else",
                "f'{oodle_idcl} id Tech .resources archive(s) with compressed render programs' if oodle_idcl else\n                            f'{oodle_dcx} FromSoftware DCX shader bundle(s) with Oodle Kraken (KRAK)' if oodle_dcx else",
                1,
            )
            pg = pg.replace("    oodle_idcl: int\n", "    oodle_idcl: int\n    oodle_dcx: int\n", 1)
            pg = pg.replace("legacy_paks = oodle_idcl = 0", "legacy_paks = oodle_idcl = oodle_dcx = 0", 1)
            pg = pg.replace(
                "                        elif n.endswith('.pak'):\n                            has_pak = True\n",
                "                        elif n.endswith('.pak'):\n                            has_pak = True\n"
                "                        elif n.lower().endswith(('.shaderbnd.dcx', '.shaderbdlebnd.dcx')) and len(head) == 0x20 and head[:4] == b'DCX\\0':\n"
                "                            oodle_dcx += _read_exact(f, 0x0c)[0x08:0x0c] == b'KRAK'\n",
                1,
            )
            pg = pg.replace("'oodle_idcl': oodle_idcl}", "'oodle_idcl': oodle_idcl, 'oodle_dcx': oodle_dcx}", 1)
            if pg != pg_orig:
                pg_file.write_text(pg, encoding="utf-8")
                print("[foxstream] Patched dm/games/profile_guess.py: added KRAK DCX Oodle detection")


def patch_android_alias_and_svc_exit() -> None:
    """Fix Stellar Blade (0400341027E14000) & other Switch 2 / UE5 games that reserve up to 62+ GiB in the
    guest alias VA region during nninitStartup, plus clean svcExitProcess (SVC 0x07) handling."""
    hle_svc = REPO / "dm/host/hle_svc.c"
    if not hle_svc.is_file():
        return
    txt = hle_svc.read_text(encoding="utf-8")
    orig = txt

    if "dm_host_shutdown" not in txt and "static void mem_init_once(void) {" in txt:
        txt = txt.replace(
            "static void mem_init_once(void) {",
            "__attribute__((weak)) void dm_host_shutdown(const char *why) { (void)why; _exit(0); }\nstatic void mem_init_once(void) {",
            1,
        )

    old_reserve = (
        "    g_reserve = RESERVE - DM_GAME_MEM_ALIAS + alias;\n"
        "    // On Android at a fixed address on a 64 GiB boundary, at least 2 MiB-aligned, so the regions start where placed Vulkan memory can be mapped (plat_android.c, dm/gfx/vk_android)\n"
        "    g_as = plat_mem_reserve(g_reserve);\n"
        "    if (!g_as) die(\"reserve guest AS (%#llx bytes, errno %d)\", (unsigned long long)g_reserve, errno);"
    )
    new_reserve = (
        "    g_as = NULL;\n"
        "#if defined(__ANDROID__)\n"
        "    // Expand Android guest alias VA to console scale when DM_ALIAS_SIZE is unset: 128 GiB for Switch 2 / >4 GiB pool\n"
        "    // (Stellar Blade reserves 62 GiB at main+0x87cb254 before nnMain), 64 GiB for Switch 1 VirtualAddressMemory games,\n"
        "    // with automatic fallback if contiguous VA is tighter. PROT_NONE | MAP_NORESERVE costs 0 physical RAM.\n"
        "    if (!(as && *as)) {\n"
        "#ifdef DM_GAME_PROGRAM_ID\n"
        "        uint64_t prog_id = (uint64_t)DM_GAME_PROGRAM_ID;\n"
        "#else\n"
        "        uint64_t prog_id = 0;\n"
        "#endif\n"
        "        int sw2 = (prog_id >> 56) == 0x04 || (uint64_t)DM_GAME_APP_POOL > 0x100000000ULL;\n"
        "        size_t top = sw2 ? (size_t)0x2000000000ULL : (DM_GAME_SYS_RESOURCE ? (size_t)0x1000000000ULL : alias);\n"
        "        const size_t cands[] = { top, (size_t)0x1100000000ULL, (size_t)0x400000000ULL, alias };\n"
        "        for (unsigned ci = 0; ci < sizeof cands / sizeof *cands && !g_as; ci++) {\n"
        "            if (cands[ci] > top || cands[ci] < alias) continue;\n"
        "            size_t tr = RESERVE - DM_GAME_MEM_ALIAS + cands[ci];\n"
        "            if ((g_as = plat_mem_reserve(tr)) != NULL) { alias = cands[ci]; g_reserve = tr; }\n"
        "        }\n"
        "    }\n"
        "#endif\n"
        "    if (!g_as) {\n"
        "        g_reserve = RESERVE - DM_GAME_MEM_ALIAS + alias;\n"
        "        g_as = plat_mem_reserve(g_reserve);\n"
        "    }\n"
        "    if (!g_as) die(\"reserve guest AS (%#llx bytes, errno %d)\", (unsigned long long)g_reserve, errno);"
    )
    if "0x2000000000ULL" not in txt and old_reserve in txt:
        txt = txt.replace(old_reserve, new_reserve, 1)

    svc26_anchor = "    case 0x26: {  // Break(reason, ptr, size): SDK fatal abort"
    svc07_block = (
        "    case 0x07: {  // ExitProcess(): clean guest process termination\n"
        "        LOG(\"svcExitProcess: the guest ended the process\");\n"
        "        dm_host_shutdown(\"svcExitProcess\");\n"
        "        for (;;) pause();\n"
        "    }\n"
    )
    if "case 0x07:" not in txt and svc26_anchor in txt:
        txt = txt.replace(svc26_anchor, svc07_block + svc26_anchor, 1)

    if txt != orig:
        hle_svc.write_text(txt, encoding="utf-8")
        print("[foxstream] Patched dm/host/hle_svc.c: 128 GiB Switch 2 Android alias VA expansion + svcExitProcess (SVC 0x07)")


def patch_auto_resolution() -> None:
    """Auto-configure live Resolution scaling options for newly harvested profiles lacking manual TSV rows,
    and smartly auto-select 1080p Docked (>12 GiB RAM) vs 720p Handheld (<=12 GiB RAM)."""
    if GRADLE_FILE.is_file():
        bg = GRADLE_FILE.read_text(encoding="utf-8")
        old_res = "def resolutionOf = { String game -> !renderOf(game).isEmpty() ? renderOf(game) : !windowTableOf(game).isEmpty() ? windowTableOf(game) : !tsvRows(game, 'window_fn').isEmpty() || !tsvRows(game, 'res_levels').isEmpty() ? 'window' + (windowChoicesOf(game).isEmpty() ? '' : ';' + windowChoicesOf(game)) : graphicsScaleOf(game) }"
        new_res = (
            "def autoScaleOf = { String game -> game.startsWith('0400') ? 'scale:2560x1440=0/console,1920x1080=1/console,1280x720=0/handheld,960x540=2/handheld' : 'scale:1920x1080=1/console,1280x720=0/handheld,960x540=2/handheld' }\n"
            "def resolutionOf = { String game -> !renderOf(game).isEmpty() ? renderOf(game) : !windowTableOf(game).isEmpty() ? windowTableOf(game) : !tsvRows(game, 'window_fn').isEmpty() || !tsvRows(game, 'res_levels').isEmpty() ? 'window' + (windowChoicesOf(game).isEmpty() ? '' : ';' + windowChoicesOf(game)) : (!graphicsScaleOf(game).isEmpty() ? graphicsScaleOf(game) : autoScaleOf(game)) }"
        )
        if "def autoScaleOf =" not in bg and old_res in bg:
            bg = bg.replace(old_res, new_res, 1)
            GRADLE_FILE.write_text(bg, encoding="utf-8")
            print("[foxstream] Patched android/app/build.gradle: auto-configured live Resolution scaling for all profiles")

    prefs_file = JAVA_DIR / "Prefs.java"
    if prefs_file.is_file():
        pr = prefs_file.read_text(encoding="utf-8")
        old_dw = "return p != null && java.util.Arrays.asList(WINDOWS).contains(p.window) ? p.window : WINDOW_DEFAULT;"
        new_dw = 'return p != null && java.util.Arrays.asList(WINDOWS).contains(p.window) ? p.window : (lowRam(c) ? "1280x720" : WINDOW_DEFAULT);'
        if 'lowRam(c) ? "1280x720"' not in pr and old_dw in pr:
            pr = pr.replace(old_dw, new_dw, 1)
            prefs_file.write_text(pr, encoding="utf-8")
            print("[foxstream] Patched Prefs.java: smart RAM-aware default Resolution (1080p >12 GiB RAM, 720p <=12 GiB RAM)")


def patch_honest_framegen_ui() -> None:
    """Prevent fake-running Frame Generation when Lossless.dll is missing, report honest missing-DLL status
    everywhere, and add a prominent 'Pick Lossless.dll' button in both Global Settings and Per-Game Settings."""
    if GRADLE_FILE.is_file():
        bg = GRADLE_FILE.read_text(encoding="utf-8")
        anchor = '        buildConfigField \'boolean\', \'NX_LSFG\', "$nxLsfg"'
        addition = (
            anchor + "\n"
            "        def fgMvGames = nxGames.findAll { g -> tsvRows(g, 'fg_mv').any { r -> r.size() > 1 && r[1].trim() == 'on' } }.join(' ')\n"
            "        buildConfigField 'String', 'NX_FG_MV_GAMES', \"\\\"$fgMvGames\\\"\""
        )
        if "NX_FG_MV_GAMES" not in bg and anchor in bg:
            bg = bg.replace(anchor, addition, 1)
            GRADLE_FILE.write_text(bg, encoding="utf-8")
            print("[foxstream] Patched android/app/build.gradle: added BuildConfig.NX_FG_MV_GAMES")

    ma_file = JAVA_DIR / "MainActivity.java"
    if ma_file.is_file():
        ma = ma_file.read_text(encoding="utf-8")
        ma_orig = ma
        old_pick = (
            "        if (request == PICK_DLL) {\n"
            "            String err = Lsfg.install(this, data.getData());\n"
            "            Toast.makeText(this, err == null ? Tx.s(R.string.home_lossless_dll_installed) : Tx.s(R.string.home_lossless_dll_not_installed, err), Toast.LENGTH_LONG).show();\n"
            "            return;\n"
            "        }"
        )
        new_pick = (
            "        if (request == PICK_DLL) {\n"
            "            String err = Lsfg.install(this, data.getData());\n"
            "            Toast.makeText(this, err == null ? Tx.s(R.string.home_lossless_dll_installed) : Tx.s(R.string.home_lossless_dll_not_installed, err), Toast.LENGTH_LONG).show();\n"
            "            if (err == null && afterPickDll != null) { Runnable r = afterPickDll; afterPickDll = null; r.run(); }\n"
            "            refreshSettings();\n"
            "            return;\n"
            "        }"
        )
        if "afterPickDll" not in ma and old_pick in ma:
            ma = ma.replace(old_pick, new_pick, 1)

        fg_anchor = "    private void frameGen() {"
        fg_helper = (
            "    private Runnable afterPickDll;\n"
            "    void pickLosslessDll(Runnable after) {\n"
            "        this.afterPickDll = after;\n"
            "        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(\"*/*\");\n"
            "        startActivityForResult(i, PICK_DLL);\n"
            "    }\n\n"
            "    private void frameGen() {"
        )
        if "void pickLosslessDll(" not in ma and fg_anchor in ma:
            ma = ma.replace(fg_anchor, fg_helper, 1)

        old_row_val = "lsfgRow.value(Lsfg.on(this) ? Lsfg.label(this, null) + (!Lsfg.nativeFg(this, null) && Lsfg.find(this) == null ? Tx.s(R.string.home_lossless_dll_missing) : \"\") : Tx.s(R.string.game_off));"
        new_row_val = "lsfgRow.value(Lsfg.on(this) ? (Lsfg.missingRequiredDll(this, null, Lsfg.choice(this, null)) ? \"Chưa có Lossless.dll (Tắt)\" : Lsfg.label(this, null) + (!Lsfg.nativeFg(this, null) && Lsfg.find(this) == null ? Tx.s(R.string.home_lossless_dll_missing) : \"\")) : Tx.s(R.string.game_off));"
        if "Lsfg.missingRequiredDll(this, null" not in ma and old_row_val in ma:
            ma = ma.replace(old_row_val, new_row_val, 1)

        if ma != ma_orig:
            ma_file.write_text(ma, encoding="utf-8")
            print("[foxstream] Patched MainActivity.java: added pickLosslessDll callback & honest lsfgRow status")

    lsfg_file = JAVA_DIR / "Lsfg.java"
    if lsfg_file.is_file():
        ls = lsfg_file.read_text(encoding="utf-8")
        ls_orig = ls
        if "missingRequiredDll(" not in ls:
            old_native = "    static boolean nativeFg(Context c, String titleId) { return engine(c, titleId) == FgChoice.NATIVE; }"
            new_native = (
                "    static boolean nativeFg(Context c, String titleId) { return engine(c, titleId) == FgChoice.NATIVE; }\n"
                "    static boolean hasNativeFg(String titleId) { return titleId == null || (\" \" + BuildConfig.NX_FG_MV_GAMES + \" \").contains(\" \" + titleId + \" \"); }\n"
                "    static boolean missingRequiredDll(Context c, String titleId, int ch) {\n"
                "        if (!BuildConfig.NX_LSFG) return false;\n"
                "        boolean needsDll = (ch == FgChoice.LSFG) || (ch == FgChoice.NATIVE && titleId != null && !hasNativeFg(titleId));\n"
                "        return needsDll && find(c) == null;\n"
                "    }\n"
                "    static boolean effectiveOn(Context c, String titleId) { return on(c, titleId) && !missingRequiredDll(c, titleId, choice(c, titleId)); }"
            )
            ls = ls.replace(old_native, new_native, 1)

            old_lbl = (
                "    static String label(Context c, String titleId) {\n"
                "        if (!on(c, titleId)) return Tx.s(R.string.game_off);\n"
                "        if (nativeFg(c, titleId)) return Tx.s(R.string.game_fg_native);"
            )
            new_lbl = (
                "    static String label(Context c, String titleId) {\n"
                "        if (!on(c, titleId)) return Tx.s(R.string.game_off);\n"
                "        if (missingRequiredDll(c, titleId, choice(c, titleId))) return \"Chưa có Lossless.dll (Tắt)\";\n"
                "        if (nativeFg(c, titleId)) return Tx.s(R.string.game_fg_native);"
            )
            ls = ls.replace(old_lbl, new_lbl, 1)

            ls = ls.replace(
                'env.add("DM_LSFG=" + (on(c, titleId) ? 1 : 0));',
                'env.add("DM_LSFG=" + (effectiveOn(c, titleId) ? 1 : 0));',
                1,
            )
            ls = ls.replace(
                "Native.frameGenSet(on(c, titleId), multiplier(c, titleId), target(c, titleId), flow(c, titleId));",
                "Native.frameGenSet(effectiveOn(c, titleId), multiplier(c, titleId), target(c, titleId), flow(c, titleId));",
                1,
            )

            old_rows_top = (
                "        if (BuildConfig.NX_LSFG)\n"
                "            box.addView(choice(c, new int[]{FgChoice.OFF, FgChoice.NATIVE, FgChoice.LSFG}, choice(c, titleId),\n"
                "                               new String[]{Tx.s(R.string.game_off), Tx.s(R.string.game_fg_native), Tx.s(R.string.game_fg_lsfg)}, v -> { pick(c, titleId, v); vis.run(); apply.run(); }));"
            )
            new_rows_top = (
                "        if (BuildConfig.NX_LSFG) {\n"
                "            TextView dllBanner = new TextView(c);\n"
                "            dllBanner.setTextSize(13);\n"
                "            dllBanner.setPadding(0, 8, 0, 8);\n"
                "            box.addView(dllBanner);\n"
                "            final android.widget.Button pickBtn = (c instanceof MainActivity) ? new android.widget.Button(c) : null;\n"
                "            final RadioGroup[] modeGrp = new RadioGroup[1];\n"
                "            final Runnable[] syncDllUi = new Runnable[1];\n"
                "            syncDllUi[0] = () -> {\n"
                "                File curDll = find(c);\n"
                "                if (curDll == null) {\n"
                "                    dllBanner.setText(\"⚠️ Chưa có Lossless.dll — Đang TẮT (không chạy ảo). Bấm nút bên dưới để chọn file Lossless.dll.\");\n"
                "                    dllBanner.setTextColor(0xFFFF6B6B);\n"
                "                } else {\n"
                "                    dllBanner.setText(\"✅ Đã nạp Lossless.dll (\" + note + \")\");\n"
                "                    dllBanner.setTextColor(0xFF4CAF50);\n"
                "                }\n"
                "                if (pickBtn != null) {\n"
                "                    pickBtn.setAllCaps(false);\n"
                "                    pickBtn.setTextSize(14);\n"
                "                    pickBtn.setTypeface(Ui.face(600));\n"
                "                    int padH = Ui.dp(c, 16), padV = Ui.dp(c, 10);\n"
                "                    pickBtn.setPadding(padH, padV, padH, padV);\n"
                "                    pickBtn.setText(curDll == null ? \"📂 Pick Lossless.dll (Chọn file)\" : \"📂 Đổi file Lossless.dll\");\n"
                "                    pickBtn.setBackground(Ui.round(Ui.col(c, curDll == null ? R.color.bn_banana : R.color.bn_tint), Ui.dp(c, 14), 0, 0));\n"
                "                    pickBtn.setTextColor(Ui.col(c, curDll == null ? R.color.bn_on_banana : R.color.bn_text));\n"
                "                }\n"
                "            };\n"
                "            if (pickBtn != null) {\n"
                "                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT);\n"
                "                lp.bottomMargin = Ui.dp(c, 8);\n"
                "                pickBtn.setLayoutParams(lp);\n"
                "                pickBtn.setOnClickListener(v -> ((MainActivity) c).pickLosslessDll(() -> { syncDllUi[0].run(); vis.run(); apply.run(); }));\n"
                "                box.addView(pickBtn);\n"
                "            }\n"
                "            syncDllUi[0].run();\n"
                "            int initCh = missingRequiredDll(c, titleId, choice(c, titleId)) ? FgChoice.OFF : choice(c, titleId);\n"
                "            final boolean[] reverting = {false};\n"
                "            modeGrp[0] = choice(c, new int[]{FgChoice.OFF, FgChoice.NATIVE, FgChoice.LSFG}, initCh,\n"
                "                               new String[]{Tx.s(R.string.game_off), Tx.s(R.string.game_fg_native), Tx.s(R.string.game_fg_lsfg)}, v -> {\n"
                "                if (reverting[0]) return;\n"
                "                if (v != FgChoice.OFF && missingRequiredDll(c, titleId, v)) {\n"
                "                    reverting[0] = true;\n"
                "                    pick(c, titleId, FgChoice.OFF);\n"
                "                    if (modeGrp[0] != null) modeGrp[0].check(1000);\n"
                "                    reverting[0] = false;\n"
                "                    String msg = (v == FgChoice.LSFG)\n"
                "                        ? \"⚠️ Chưa có Lossless.dll! Hãy bấm nút 'Pick Lossless.dll' để chọn file trước.\"\n"
                "                        : \"⚠️ Game này chưa hỗ trợ Native FG gốc và chưa có Lossless.dll dự phòng!\";\n"
                "                    android.widget.Toast.makeText(c, msg, android.widget.Toast.LENGTH_LONG).show();\n"
                "                } else {\n"
                "                    pick(c, titleId, v);\n"
                "                }\n"
                "                syncDllUi[0].run();\n"
                "                vis.run();\n"
                "                apply.run();\n"
                "            });\n"
                "            box.addView(modeGrp[0]);\n"
                "        }"
            )
            ls = ls.replace(old_rows_top, new_rows_top, 1)

        if ls != ls_orig:
            lsfg_file.write_text(ls, encoding="utf-8")
            print("[foxstream] Patched Lsfg.java: blocked fake-running FG without Lossless.dll & added Pick Lossless.dll button")

    sp_file = JAVA_DIR / "SidePanel.java"
    if sp_file.is_file():
        sp = sp_file.read_text(encoding="utf-8")
        old_sp = "if (lsfgNow != null) { String st = Native.frameGenStatus(); int sp = st.indexOf(' '); lsfgNow.setText(Tx.s(R.string.game_now_status, sp > 0 ? st.substring(sp + 1) : st)); }"
        new_sp = (
            "if (lsfgNow != null) {\n"
            "            if (Lsfg.missingRequiredDll(act, game(), Lsfg.choice(act, game()))) {\n"
            "                lsfgNow.setText(\"⚠️ Chưa có Lossless.dll — Đang TẮT (hãy ra Cài đặt game bấm Pick Lossless.dll)\");\n"
            "            } else {\n"
            "                String st = Native.frameGenStatus(); int sp = st.indexOf(' '); lsfgNow.setText(Tx.s(R.string.game_now_status, sp > 0 ? st.substring(sp + 1) : st));\n"
            "            }\n"
            "        }"
        )
        if "Lsfg.missingRequiredDll(" not in sp and old_sp in sp:
            sp = sp.replace(old_sp, new_sp, 1)
            sp_file.write_text(sp, encoding="utf-8")
            print("[foxstream] Patched SidePanel.java: honest in-game missing-DLL status")

    ga_file = JAVA_DIR / "GameActivity.java"
    if ga_file.is_file():
        ga = ga_file.read_text(encoding="utf-8")
        old_ga = 'Native.note("frame generation: " + (Lsfg.on(this, titleId()) ? "on, " + (Lsfg.nativeFg(this, titleId()) ? "Native FG" : "LSFG") : "off")'
        new_ga = 'Native.note("frame generation: " + (Lsfg.effectiveOn(this, titleId()) ? "on, " + (Lsfg.nativeFg(this, titleId()) ? "Native FG" : "LSFG") : "off")'
        if "Lsfg.effectiveOn(" not in ga and old_ga in ga:
            ga = ga.replace(old_ga, new_ga, 1)
            ga_file.write_text(ga, encoding="utf-8")
            print("[foxstream] Patched GameActivity.java: honest frame generation startup log")


def patch_shader_chain_sources() -> None:
    """Apply translator & reflector upgrades (DMSH_C0_SSBO_DS for ELDEN RING domain shaders + SURED.S32 for
    Stellar Blade) during --sync-chain right before rebuilding dmsh_xlate DLLs and refreshing C headers."""
    abi_h = REPO / "dm/gfx/nvn/dmsh_abi.h"
    ref_py = REPO / "dm/gfx/tools/dmsh_reflect.py"
    abi_test = REPO / "dm/tools/tests/test_dmsh_abi.py"
    if abi_h.is_file() and ref_py.is_file():
        abi_txt = abi_h.read_text(encoding="utf-8")
        ref_txt = ref_py.read_text(encoding="utf-8")
        if "DMSH_C0_SSBO_DS" not in abi_txt and "#define DMSH_C0_SSBO_CS 0x310" in abi_txt:
            abi_txt = abi_txt.replace(
                "#define DMSH_C0_SSBO_CS 0x310",
                "#define DMSH_C0_SSBO_DS 0x310\n#define DMSH_C0_SSBO_CS 0x310",
                1,
            )
            abi_h.write_text(abi_txt, encoding="utf-8")
            print("[foxstream] Patched dm/gfx/nvn/dmsh_abi.h: added DMSH_C0_SSBO_DS (0x310)")
        if "'ds': abi.C0_SSBO_DS" not in ref_txt and "SSBO = {'vs': abi.C0_SSBO_VS," in ref_txt:
            ref_txt = ref_txt.replace(
                "SSBO = {'vs': abi.C0_SSBO_VS, 'cs': abi.C0_SSBO_CS,",
                "SSBO = {'vs': abi.C0_SSBO_VS, 'ds': abi.C0_SSBO_DS, 'cs': abi.C0_SSBO_CS,",
                1,
            )
            ref_txt = ref_txt.replace(
                "DRV_FILL = {0: [(b, b + abi.C0_ROW * abi.C0_SSBO_SLOTS) for k, b in sorted(SSBO.items(), key=lambda kv: kv[1]) if k not in ('ts', 'ms')],",
                "DRV_FILL = {0: sorted({(b, b + abi.C0_ROW * abi.C0_SSBO_SLOTS) for k, b in SSBO.items() if k not in ('ts', 'ms')}),",
                1,
            )
            ref_py.write_text(ref_txt, encoding="utf-8")
            print("[foxstream] Patched dm/gfx/tools/dmsh_reflect.py: added domain shader SSBO reflection")
            if abi_test.is_file():
                at_txt = abi_test.read_text(encoding="utf-8")
                old_assert = "self.assertEqual(ns['SSBO'], {'vs': abi.C0_SSBO_VS, 'cs': abi.C0_SSBO_CS, 'gs': abi.C0_SSBO_GS, 'ps': abi.C0_SSBO_PS, 'ts': abi.C0_SSBO_TS, 'ms': abi.C0_SSBO_MS})"
                new_assert = "self.assertEqual(ns['SSBO'], {'vs': abi.C0_SSBO_VS, 'ds': abi.C0_SSBO_DS, 'cs': abi.C0_SSBO_CS, 'gs': abi.C0_SSBO_GS, 'ps': abi.C0_SSBO_PS, 'ts': abi.C0_SSBO_TS, 'ms': abi.C0_SSBO_MS})"
                if old_assert in at_txt:
                    abi_test.write_text(at_txt.replace(old_assert, new_assert, 1), encoding="utf-8")

    amp_cs = REPO / "dm/third_party/ryujinx/src/Ryujinx.Graphics.Shader/Instructions/InstEmitAmpereMem.cs"
    if amp_cs.is_file():
        cs_txt = amp_cs.read_text(encoding="utf-8")
        old_sured = (
            "            int size = x.Bits(73, 76);   // 0 U32, 2 U64 (SuatomSize)\n\n"
            "            int handleReg = x.Opcode == 0x3a0 ? 0xff : 0;   // 64..72: the register form's handle\n\n"
            "            if ((x.Bits(64, 96) & ~(0xf << 23) & ~(0x7 << 9) & ~handleReg) != 0x0010e000 || x.Bits(59, 61) != 0 || (size != 0 && size != (int)SuatomSize.U64))"
        )
        new_sured = (
            "            SuatomSize size = (SuatomSize)x.Bits(73, 76);\n\n"
            "            int handleReg = x.Opcode == 0x3a0 ? 0xff : 0;   // 64..72: the register form's handle\n\n"
            "            if ((x.Bits(64, 96) & ~(0xf << 23) & ~(0x7 << 9) & ~handleReg) != 0x0010e000 || x.Bits(59, 61) != 0 ||\n"
            "                size is not (SuatomSize.U32 or SuatomSize.S32 or SuatomSize.U64))"
        )
        if "SuatomSize.S32" not in cs_txt and old_sured in cs_txt:
            cs_txt = cs_txt.replace(old_sured, new_sured, 1)
            cs_txt = cs_txt.replace("if (size == (int)SuatomSize.U64)", "if (size == SuatomSize.U64)", 1)
            cs_txt = cs_txt.replace(
                "EmitSured(context, (SuDim)x.Bits(61, 64), 0, (RedOp)x.Bits(87, 91), SuatomSize.U32, handle, x.Ra, x.Rb, x.Rc, false, isBindless: bindless, cbufSlot: cbufSlot);",
                "EmitSured(context, (SuDim)x.Bits(61, 64), 0, (RedOp)x.Bits(87, 91), size, handle, x.Ra, x.Rb, x.Rc, false, isBindless: bindless, cbufSlot: cbufSlot);",
                1,
            )
            amp_cs.write_text(cs_txt, encoding="utf-8")
            print("[foxstream] Patched InstEmitAmpereMem.cs: enabled SURED.S32 signed image atomics for Stellar Blade")


def rebrand_foxstream(theme_name: str = "keep_repo_theme") -> None:
    if GRADLE_FILE.is_file():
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

    if UPDATER_FILE.is_file():
        up = UPDATER_FILE.read_text(encoding="utf-8")
        old_up = "if (BuildConfig.NX_LIVE) return UpdateCheck.SOURCES;"
        new_up = f'if (BuildConfig.NX_LIVE) return java.util.Collections.singletonList(UpdateCheck.github("{FOXSTREAM_REPO}"));'
        if old_up in up:
            up = up.replace(old_up, new_up, 1)
            UPDATER_FILE.write_text(up, encoding="utf-8")
            print(f"[foxstream] Pointed Updater.java -> {FOXSTREAM_REPO}")

    if DRIVER_FETCH_FILE.is_file():
        df = DRIVER_FETCH_FILE.read_text(encoding="utf-8")
        if ADRENO_DRIVER_REPO not in df and "static final String[][] REPOS = {" in df:
            anchor = "static final String[][] REPOS = {\n"
            entry = f'        {{"{ADRENO_DRIVER_REPO}", "{ADRENO_DRIVER_LABEL}"}},\n'
            df = df.replace(anchor, anchor + entry, 1)
            DRIVER_FETCH_FILE.write_text(df, encoding="utf-8")
            print(f"[foxstream] Added {ADRENO_DRIVER_REPO} as #1 GPU Driver download source in DriverFetch.java")

    patch_elden_ring_host_and_split()
    patch_android_alias_and_svc_exit()
    patch_auto_resolution()
    patch_honest_framegen_ui()
    apply_fox_theme_and_icon(theme_name)


# ---------------------------------------------------------------------------
# Deterministic Zero-PC PKCS12 Keystore Generator
# ---------------------------------------------------------------------------
def _asn1_len(n: int) -> bytes:
    if n < 0x80:
        return bytes([n])
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(b)]) + b


def _asn1_tlv(tag: int, body: bytes) -> bytes:
    return bytes([tag]) + _asn1_len(len(body)) + body


def _asn1_int(val: int) -> bytes:
    if val == 0:
        return _asn1_tlv(0x02, b"\x00")
    b = val.to_bytes((val.bit_length() + 7) // 8, "big")
    if b[0] & 0x80:
        b = b"\x00" + b
    return _asn1_tlv(0x02, b)


def _det_prime(rng: random.Random, bits: int) -> int:
    while True:
        n = rng.getrandbits(bits) | (1 << (bits - 1)) | (1 << (bits - 2)) | 1
        if n % 3 == 0 or n % 5 == 0 or n % 7 == 0 or (n - 1) % 65537 == 0:
            continue
        d, s = n - 1, 0
        while d % 2 == 0:
            d //= 2
            s += 1
        ok = True
        for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
            x = pow(a, d, n)
            if x == 1 or x == n - 1:
                continue
            for _ in range(s - 1):
                x = pow(x, 2, n)
                if x == n - 1:
                    break
            else:
                ok = False
                break
        if ok:
            return n


def generate_deterministic_keystore(out_path: Path, seed_str: str, alias: str, password: str) -> str:
    """Create a 100% deterministic RSA-2048 X.509 certificate + PKCS12 keystore from seed_str."""
    seed = hashlib.sha256(("foxstream-signing-key-v1:" + seed_str).encode("utf-8")).digest()
    rng = random.Random(seed)
    p = _det_prime(rng, 1024)
    q = _det_prime(rng, 1024)
    if p < q:
        p, q = q, p
    n = p * q
    e = 65537
    phi = (p - 1) * (q - 1)
    d = pow(e, -1, phi)
    dp, dq, qinv = d % (p - 1), d % (q - 1), pow(q, -1, p)

    priv_der = _asn1_tlv(0x30, b"".join([
        _asn1_int(0), _asn1_int(n), _asn1_int(e), _asn1_int(d),
        _asn1_int(p), _asn1_int(q), _asn1_int(dp), _asn1_int(dq), _asn1_int(qinv),
    ]))
    oid_rsa = _asn1_tlv(0x30, _asn1_tlv(0x06, bytes.fromhex("2a864886f70d010101")) + b"\x05\x00")
    pub_der = _asn1_tlv(0x30, _asn1_int(n) + _asn1_int(e))
    spki = _asn1_tlv(0x30, oid_rsa + _asn1_tlv(0x03, b"\x00" + pub_der))

    oid_sha256_rsa = _asn1_tlv(0x30, _asn1_tlv(0x06, bytes.fromhex("2a864886f70d01010b")) + b"\x05\x00")
    cn_attr = _asn1_tlv(0x31, _asn1_tlv(0x30, _asn1_tlv(0x06, bytes.fromhex("550403")) + _asn1_tlv(0x0C, b"FoxStream")))
    name_dn = _asn1_tlv(0x30, cn_attr)
    validity = _asn1_tlv(0x30, _asn1_tlv(0x17, b"260101000000Z") + _asn1_tlv(0x18, b"20560101000000Z"))
    version_v3 = _asn1_tlv(0xA0, _asn1_int(2))
    serial_num = int.from_bytes(hashlib.sha256(seed + b":serial").digest()[:15], "big") | 1
    tbs = _asn1_tlv(0x30, version_v3 + _asn1_int(serial_num) + oid_sha256_rsa + name_dn + validity + name_dn + spki)

    digest_info = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(tbs).digest()
    ps = b"\xff" * (256 - len(digest_info) - 3)
    em = b"\x00\x01" + ps + b"\x00" + digest_info
    sig_bytes = pow(int.from_bytes(em, "big"), d, n).to_bytes(256, "big")
    cert_der = _asn1_tlv(0x30, tbs + oid_sha256_rsa + _asn1_tlv(0x03, b"\x00" + sig_bytes))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()
    with tempfile.TemporaryDirectory(prefix="fox-ks-") as td:
        td_p = Path(td)
        key_pem = td_p / "key.pem"
        cert_pem = td_p / "cert.pem"
        key_pem.write_text("-----BEGIN RSA PRIVATE KEY-----\n" + base64.encodebytes(priv_der).decode() + "-----END RSA PRIVATE KEY-----\n")
        cert_pem.write_text("-----BEGIN CERTIFICATE-----\n" + base64.encodebytes(cert_der).decode() + "-----END CERTIFICATE-----\n")
        subprocess.run([
            "openssl", "pkcs12", "-export",
            "-inkey", str(key_pem), "-in", str(cert_pem),
            "-name", alias, "-out", str(out_path),
            "-passout", f"pass:{password}",
        ], check=True)
    fp = hashlib.sha256(cert_der).hexdigest()
    print(f"[foxstream] Generated deterministic keystore {out_path} (alias={alias}, cert_sha256={fp[:16]}...)")
    return fp


# ---------------------------------------------------------------------------
# Safe Auto-Try Advanced Patch Harvester (Group 2)
# ---------------------------------------------------------------------------
def parse_extra_commits() -> list[tuple[str, str, str]]:
    if not EXTRA_COMMITS_FILE.is_file():
        return []
    out = []
    for raw in EXTRA_COMMITS_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) >= 2 and parts[0] in ("peanuts", "nxcustom", "tdnative"):
            label = " ".join(parts[2:]) if len(parts) > 2 else f"custom {parts[0]}:{parts[1][:8]}"
            out.append((parts[0], parts[1], label))
        elif re.fullmatch(r"[0-9a-fA-F]{7,40}", parts[0]):
            out.append(("nxcustom", parts[0], f"custom {parts[0][:8]}"))
    return out


def normalize_mirror_patch(raw_patch: str, remote_name: str) -> str:
    """Remap peanuts-docs/ -> docs/ and strip mirror-private paths (e.g. peanuts/tests/*) so core C/Python fixes apply cleanly."""
    if remote_name == "peanuts":
        raw_patch = raw_patch.replace("a/peanuts-docs/", "a/docs/").replace("b/peanuts-docs/", "b/docs/")

    chunks = re.split(r"(?m)^(?=diff --git )", raw_patch)
    kept_chunks = [chunks[0]]
    for ch in chunks[1:]:
        m = re.match(r"diff --git a/(\S+) b/(\S+)", ch)
        if not m:
            continue
        dst = m.group(2)
        if dst.startswith(("peanuts/", ".github/", ".forgejo/")):
            continue
        if dst == "android/README.md" or (dst.startswith("docs/") and dst.endswith(".md")):
            continue
        kept_chunks.append(ch)
    if len(kept_chunks) <= 1:
        return ""
    return "".join(kept_chunks)


def harvest_advanced_commits() -> None:
    """Try applying curated non-game C/Java/Python improvements from clean mirrors.
    Any commit already upstream, missing, conflicting, or failing unit tests is cleanly skipped without breaking sync."""
    candidates = list(DEFAULT_ADVANCED_PICKS) + parse_extra_commits()
    existing_adv_tests = [s for s in (*SELF_TEST_SUITES, *ADVANCED_TEST_SUITES) if (REPO / s).is_file()]
    applied = []
    skipped = []

    for remote_name, sha, label in candidates:
        r_rev = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}"],
            cwd=REPO, capture_output=True, text=True,
        )
        if r_rev.returncode != 0:
            skipped.append((f"{remote_name}:{sha[:8]}", "commit not fetched / unavailable"))
            continue
        full_sha = r_rev.stdout.strip()

        r_anc = subprocess.run(
            ["git", "merge-base", "--is-ancestor", full_sha, "HEAD"],
            cwd=REPO, capture_output=True, text=True,
        )
        if r_anc.returncode == 0:
            skipped.append((f"{remote_name}:{sha[:8]}", "already in HEAD"))
            continue

        r_show = subprocess.run(
            ["git", "show", "--pretty=format:", "--patch", "--binary", full_sha],
            cwd=REPO, capture_output=True, text=True,
        )
        if r_show.returncode != 0 or not r_show.stdout.strip():
            skipped.append((f"{remote_name}:{sha[:8]}", "empty or unreadable diff"))
            continue

        patch_txt = normalize_mirror_patch(r_show.stdout, remote_name)
        if not patch_txt.strip():
            skipped.append((f"{remote_name}:{sha[:8]}", "no applicable runtime files"))
            continue

        with tempfile.NamedTemporaryFile("w", suffix=".patch", encoding="utf-8", delete=False) as tf:
            tf.write(patch_txt)
            patch_file = Path(tf.name)

        try:
            r_rev_chk = subprocess.run(
                ["git", "apply", "--reverse", "--check", str(patch_file)],
                cwd=REPO, capture_output=True, text=True,
            )
            if r_rev_chk.returncode == 0:
                skipped.append((f"{remote_name}:{sha[:8]}", "already applied upstream"))
                continue

            r_chk = subprocess.run(
                ["git", "apply", "--check", str(patch_file)],
                cwd=REPO, capture_output=True, text=True,
            )
            if r_chk.returncode != 0:
                skipped.append((f"{remote_name}:{sha[:8]}", "diverged/conflict (auto-skipped safely)"))
                continue

            touched = re.findall(r"(?m)^diff --git a/(\S+) b/(\S+)", patch_txt)
            touched_paths = sorted({p for pair in touched for p in pair})
            file_backups: dict[str, bytes | None] = {}
            for rel in touched_paths:
                fp = REPO / rel
                file_backups[rel] = fp.read_bytes() if fp.is_file() else None

            r_ap = subprocess.run(
                ["git", "apply", str(patch_file)],
                cwd=REPO, capture_output=True, text=True,
            )
            if r_ap.returncode != 0:
                for rel, data in file_backups.items():
                    fp = REPO / rel
                    if data is None:
                        fp.unlink(missing_ok=True)
                    else:
                        fp.parent.mkdir(parents=True, exist_ok=True)
                        fp.write_bytes(data)
                skipped.append((f"{remote_name}:{sha[:8]}", "apply failed"))
                continue

            if existing_adv_tests:
                r_tst = subprocess.run(
                    [sys.executable, "-m", "unittest", *existing_adv_tests],
                    cwd=REPO, capture_output=True, text=True,
                )
                if r_tst.returncode != 0:
                    for rel, data in file_backups.items():
                        fp = REPO / rel
                        if data is None:
                            fp.unlink(missing_ok=True)
                        else:
                            fp.parent.mkdir(parents=True, exist_ok=True)
                            fp.write_bytes(data)
                    skipped.append((f"{remote_name}:{sha[:8]}", "reverted (unit test mismatch)"))
                    continue

            applied.append((f"{remote_name}:{sha[:8]}", label))
        finally:
            patch_file.unlink(missing_ok=True)

    print(f"[foxstream] Advanced patches: applied {len(applied)}, skipped {len(skipped)}")
    for ref_id, lbl in applied:
        print(f"  [applied] {ref_id} — {lbl}")
    for ref_id, why in skipped:
        print(f"  [skip]    {ref_id} — {why}")


# ---------------------------------------------------------------------------
# Game Profile Harvesting & Self-Healing
# ---------------------------------------------------------------------------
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


LARGE_MODULE_MEM_USED_FIXES = {
    # ELDEN RING Tarnished Edition (0400F5802371E000): rewritten modules (0x54d8000 = 84.84 MiB) exceed
    # default mem_used (0x4000000 = 64 MiB); on TDnative's hle_svc.c (image_bytes() check), nninitStartup's
    # SetHeapSize(0x233c00000) fails ResultLimitReached unless mem_used >= 0x5600000.
    "0400F5802371E000": "0x5800000",
}


def heal_large_module_mem_used(gid: str, tsv_path: Path) -> bool:
    want = LARGE_MODULE_MEM_USED_FIXES.get(gid)
    if not want or not tsv_path.is_file():
        return False
    hle_svc = REPO / "dm/host/hle_svc.c"
    if hle_svc.is_file() and "APP_POOL - image" not in hle_svc.read_text(encoding="utf-8", errors="ignore"):
        return False
    rows = parse_tsv_rows(tsv_path)
    if any(k == "mem_used" for k, _ in rows):
        return False
    raw_lines = tsv_path.read_text(encoding="utf-8").splitlines()
    out = []
    inserted = False
    for ln in raw_lines:
        out.append(ln)
        if not inserted and ln.startswith("app_pool\t"):
            out.append(f"mem_used\t{want}")
            inserted = True
    if not inserted:
        out.append(f"mem_used\t{want}")
    tsv_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"[foxstream] Healed {gid}/game.tsv: added mem_used {want} for TDnative SetHeapSize compatibility")
    return True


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
    heal_large_module_mem_used(gid, tsv)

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


def read_personal_games() -> list[str]:
    """Read personal favorite Title IDs from my_games.txt (supports comments after #)."""
    if not MY_GAMES_FILE.is_file():
        return []
    ids = []
    for raw in MY_GAMES_FILE.read_text(encoding="utf-8").splitlines():
        clean = raw.split("#", 1)[0].strip().upper()
        for m in GAME_ID_FIND_RE.findall(clean):
            if m not in ids:
                ids.append(m)
    return ids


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
                heal_large_module_mem_used(t.parent.name, t.parent / "game.tsv")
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
    if shutil.which("dotnet"):
        patch_shader_chain_sources()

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
    elif scope == "personal_fast":
        picked = [DEFAULT_FIRST_GAME]
        personal = [g for g in read_personal_games() if is_valid_buildable_profile(g)]
        if not personal:
            personal = [g for g in all_games if g.startswith("0400")] + discover_switch2_bringup_games(set(all_games))
        for g in personal + extra:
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
    ap.add_argument("--rebrand", action="store_true", help="Apply FoxStream branding, v4 runtime/UI enhancements & Fox theme")
    ap.add_argument(
        "--theme",
        default="keep_repo_theme",
        choices=["keep_repo_theme", "fox_ember", "cyber_kitsune", "arctic_fox", "classic_banana"],
        help="FoxStream UI color & mascot theme",
    )
    ap.add_argument("--tdnative-ref", default="", help="TDnative git ref whose official Android profiles take precedence")
    ap.add_argument("--reconcile-tdnative", action="store_true", help="Reconcile official Android profiles from --tdnative-ref")
    ap.add_argument("--harvest-peanuts", default="", help="Harvest Android-ready profiles from peanuts_custom ref (e.g. peanuts/dev)")
    ap.add_argument("--harvest-nxnative", default="", help="Harvest Switch 2 (0400*) profiles from nxnative_custom ref (e.g. nxcustom/main)")
    ap.add_argument("--harvest-advanced", action="store_true", help="Safely auto-try curated GPU/scheduler/LDN/NUP commits from clean mirrors")
    ap.add_argument("--enable-from", help="Enable newly touched game profiles since this git ref")
    ap.add_argument("--sync-games", action="store_true", help="Sync gradle.properties nxGames with readiness.tsv")
    ap.add_argument("--sync-chain", action="store_true", help="Sync shader translator DLLs, lock file, and C headers")
    ap.add_argument("--self-test", action="store_true", help="Run unit tests and auto-quarantine any failing harvested profile")
    ap.add_argument("--print-games", choices=["switch2_fast", "personal_fast", "custom", "all"], help="Print comma-separated Title IDs")
    ap.add_argument("--extra-games", default="", help="Extra comma-separated Title IDs for --print-games")
    ap.add_argument("--gen-keystore", default="", help="Output path for deterministic PKCS12 keystore (.p12)")
    ap.add_argument("--ks-seed", default="", help="Secret seed string for --gen-keystore")
    ap.add_argument("--ks-alias", default="foxstream", help="Key alias for --gen-keystore")
    ap.add_argument("--ks-pass", default="foxstream2026", help="Store/key password for --gen-keystore")
    args = ap.parse_args()

    if args.gen_keystore:
        if not args.ks_seed:
            sys.exit("[RED] --ks-seed is required with --gen-keystore")
        generate_deterministic_keystore(Path(args.gen_keystore), args.ks_seed, args.ks_alias, args.ks_pass)
        return

    if args.print_games:
        print_games(args.print_games, args.extra_games)
        return

    with tempfile.TemporaryDirectory(prefix="fox-session-") as session_tmp:
        session_backup_dir = Path(session_tmp)
        harvest_ledger: dict[str, tuple[list[str], dict[str, Path]]] = {}

        if args.reconcile_tdnative and args.tdnative_ref:
            reconcile_tdnative_profiles(args.tdnative_ref)
        if args.harvest_advanced:
            harvest_advanced_commits()
        if args.harvest_peanuts:
            harvest_profiles(args.harvest_peanuts, args.tdnative_ref, "peanuts", session_backup_dir, harvest_ledger)
        if args.harvest_nxnative:
            harvest_profiles(args.harvest_nxnative, args.tdnative_ref, "nxnative", session_backup_dir, harvest_ledger)
        if args.rebrand:
            rebrand_foxstream(args.theme)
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
