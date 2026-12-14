"""Stamp the application version into the sources before a build.

* `src/main/resources/base/ayab/package_version`: the full version (e.g.
  `v1.0.0-beta1`), shown in the window title and the About dialog
* `src/build/settings/base.json`: the `PACKAGE_VERSION` placeholder is
  replaced by the bare `X.Y.Z` version, as fbs does not support suffixes

The version is the one given as argument, or else `git describe --tags`.

base.json is versioned: this is meant for CI builds. Locally, run
`git checkout src/build/settings/base.json` afterwards.

Run it from anywhere: `mise run version [VERSION]`, or
`python scripts/set_version.py [VERSION]`.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_VERSION_FILE = (
    ROOT / "src" / "main" / "resources" / "base" / "ayab" / "package_version"
)
BASE_SETTINGS = ROOT / "src" / "build" / "settings" / "base.json"
PLACEHOLDER = "PACKAGE_VERSION"
SEMVER = re.compile(r"^v?(\d+\.\d+\.\d+)")


def git_describe() -> str:
    return subprocess.run(
        ["git", "describe", "--tags"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version", nargs="?", help="default: git describe --tags")
    version = parser.parse_args().version or git_describe()

    match = SEMVER.match(version)
    if match is None:
        sys.exit(f"Error: {version!r} does not start with an X.Y.Z version")

    settings = BASE_SETTINGS.read_text()
    if PLACEHOLDER not in settings:
        sys.exit(f"Error: no {PLACEHOLDER} placeholder in {BASE_SETTINGS}")

    PACKAGE_VERSION_FILE.write_text(version + "\n")
    BASE_SETTINGS.write_text(settings.replace(PLACEHOLDER, match.group(1)))
    print(f"package_version: {version}, fbs version: {match.group(1)}")


if __name__ == "__main__":
    main()
