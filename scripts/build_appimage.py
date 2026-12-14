"""Package the frozen Linux app (`fbs freeze`, in target/AYAB) as an AppImage.

The AppDir (target/AppDir) contains the frozen app in opt/ayab, started by
linux-build/appimage/AppRun, with the desktop file, icon and AppStream
metadata of linux-build/appimage. It is packed by appimagetool with the
AppImage type 2 runtime, both pinned to a release and checked by sha256.

The frozen app bundles the libraries of the build machine except glibc: the
AppImage runs on Linux distributions whose glibc is at least as recent.

Run it from anywhere, on Linux x86_64, after `mise run build:freeze`:
`mise run build:appimage`. The result is target/AYAB-x86_64.AppImage.
"""

from __future__ import annotations

import hashlib
import os
import platform
import shutil
import stat
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "target"
FROZEN_APP = TARGET / "AYAB"
APPDIR = TARGET / "AppDir"
OUTPUT = TARGET / "AYAB-x86_64.AppImage"
TOOLS = TARGET / "appimage-tools"
FILES = ROOT / "linux-build" / "appimage"
DESKTOP_FILE = "com.ayab_knitting.ayab.desktop"
METAINFO_FILE = "ayab.appdata.xml"
ICON = "ayab.png"  # must match `Icon=` in the desktop file

APPIMAGETOOL = (
    "https://github.com/AppImage/appimagetool/releases/download/1.9.1/"
    "appimagetool-x86_64.AppImage",
    "ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0",
)
RUNTIME = (
    "https://github.com/AppImage/type2-runtime/releases/download/20251108/"
    "runtime-x86_64",
    "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d",
)


def fetch(url: str, sha256: str) -> Path:
    """Download a pinned file (once) and check its hash."""
    path = TOOLS / url.rsplit("/", 1)[-1]
    if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != sha256:
        print(f"downloading {url}", flush=True)
        with urllib.request.urlopen(url, timeout=120) as response:
            data: bytes = response.read()
        if hashlib.sha256(data).hexdigest() != sha256:
            sys.exit(f"Error: hash mismatch for {url}")
        TOOLS.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def make_appdir() -> None:
    shutil.rmtree(APPDIR, ignore_errors=True)
    shutil.copytree(FROZEN_APP, APPDIR / "opt" / "ayab", symlinks=True)

    shutil.copy(FILES / "AppRun", APPDIR / "AppRun")
    (APPDIR / "AppRun").chmod(0o755)

    # appimagetool wants the desktop file and the icon at the root
    for name, subdirectory in [
        (DESKTOP_FILE, "usr/share/applications"),
        (ICON, "usr/share/icons/hicolor/128x128/apps"),
        (METAINFO_FILE, "usr/share/metainfo"),
    ]:
        (APPDIR / subdirectory).mkdir(parents=True, exist_ok=True)
        shutil.copy(FILES / name, APPDIR / subdirectory / name)
        if name != METAINFO_FILE:
            shutil.copy(FILES / name, APPDIR / name)


def main() -> None:
    if sys.platform != "linux" or platform.machine() != "x86_64":
        sys.exit("Error: the AppImage is built on Linux x86_64")
    if not (FROZEN_APP / "AYAB").is_file():
        sys.exit(f"Error: {FROZEN_APP}/AYAB not found: run `mise run build:freeze`")

    appimagetool = fetch(*APPIMAGETOOL)
    runtime = fetch(*RUNTIME)
    make_appdir()

    OUTPUT.unlink(missing_ok=True)
    subprocess.run(
        [appimagetool, "--runtime-file", runtime, "--no-appstream", APPDIR, OUTPUT],
        check=True,
        # No FUSE needed (e.g. in a container) to run appimagetool itself
        env={**os.environ, "ARCH": "x86_64", "APPIMAGE_EXTRACT_AND_RUN": "1"},
    )
    print(f"created {OUTPUT}")


if __name__ == "__main__":
    main()
