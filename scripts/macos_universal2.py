"""Make the native dependencies of the virtual environment universal2 (macOS).

The macOS app is built for both x86_64 and arm64 (`universal2`, see
src/build/settings/mac.json), so every native library it bundles must contain
both architectures. uv installs the wheels of the build machine only (arm64).

For every installed distribution whose wheel is neither pure Python nor
universal2, this script takes the wheels of its locked version from uv.lock
(URLs and hashes) and replaces the installed one with:
* the universal2 wheel, when the project publishes one
* otherwise the x86_64 and arm64 wheels, fused with `delocate-fuse`

Afterwards, `uv run` must not sync the environment again (it would put the
arm64 wheels back): use `uv run --no-sync` or `UV_NO_SYNC=1`.

Run it in the project environment, on macOS with a universal2 Python:
`mise run build:universal2`. Used by the macOS job of build-multi-os.yml.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import urllib.request
from pathlib import Path
from typing import Any, NamedTuple

ROOT = Path(__file__).resolve().parent.parent
LOCK_FILE = ROOT / "uv.lock"
DELOCATE = "delocate==0.11.0"
PYTHON = f"cp{sys.version_info.major}{sys.version_info.minor}"  # e.g. cp311
MACOS_PLATFORM = re.compile(r"^macosx_(\d+)_(\d+)_(\w+)$")


class Wheel(NamedTuple):
    filename: str
    url: str
    sha256: str
    python_rank: int  # 0: built for this Python version, 1: abi3, 2: pure
    macos: tuple[int, int]  # minimum macOS version
    arch: str  # x86_64, arm64, universal2...


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def python_rank(python_tags: str, abi_tag: str) -> int | None:
    """How well a wheel fits this Python (lower is better), None if not."""
    tags = python_tags.split(".")
    if PYTHON in tags and abi_tag != "abi3":
        return 0
    if abi_tag == "abi3":
        versions = [int(t[3:]) for t in tags if re.fullmatch(r"cp3\d+", t)]
        if any(v <= sys.version_info.minor for v in versions):
            return 1
    if abi_tag == "none" and ("py3" in tags or f"py3{sys.version_info.minor}" in tags):
        return 2
    return None


def macos_wheels(package: dict[str, Any]) -> list[Wheel]:
    """The wheels of a locked package that fit this Python on macOS."""
    wheels = []
    for entry in package.get("wheels", []):
        filename = entry["url"].rsplit("/", 1)[-1]
        python_tags, abi_tag, platforms = filename[: -len(".whl")].split("-")[-3:]
        rank = python_rank(python_tags, abi_tag)
        if rank is None:
            continue
        algorithm, _, digest = entry["hash"].partition(":")
        if algorithm != "sha256":
            continue
        for platform in platforms.split("."):
            match = MACOS_PLATFORM.match(platform)
            if match:
                macos = (int(match.group(1)), int(match.group(2)))
                wheels.append(
                    Wheel(filename, entry["url"], digest, rank, macos, match.group(3))
                )
    return wheels


def best(wheels: list[Wheel], arch: str) -> Wheel | None:
    """The wheel for this architecture with the best Python and macOS fit."""
    candidates = [w for w in wheels if w.arch == arch]
    if not candidates:
        return None
    return min(candidates, key=lambda w: (w.python_rank, w.macos))


def is_native(distribution: importlib.metadata.Distribution) -> bool:
    """True if the installed wheel is neither pure Python nor universal2."""
    wheel_metadata = distribution.read_text("WHEEL") or ""
    platforms = [
        line.rsplit("-", 1)[-1]
        for line in wheel_metadata.splitlines()
        if line.startswith("Tag:")
    ]
    return bool(platforms) and not any(
        p == "any" or p.endswith("_universal2") for p in platforms
    )


def download(wheel: Wheel, directory: Path) -> Path:
    print(f"  downloading {wheel.filename}", flush=True)
    with urllib.request.urlopen(wheel.url, timeout=120) as response:
        data: bytes = response.read()
    if hashlib.sha256(data).hexdigest() != wheel.sha256:
        sys.exit(f"Error: hash mismatch for {wheel.url}")
    path = directory / wheel.filename
    path.write_bytes(data)
    return path


def main() -> None:
    if sys.platform != "darwin":
        sys.exit("Error: universal2 wheels are only needed on macOS")
    with open(LOCK_FILE, "rb") as file:
        locked = {
            (normalize(p["name"]), p["version"]): p
            for p in tomllib.load(file)["package"]
        }

    with tempfile.TemporaryDirectory() as temporary:
        downloads = Path(temporary) / "downloads"
        output = Path(temporary) / "universal2"
        downloads.mkdir()
        output.mkdir()

        for distribution in sorted(
            importlib.metadata.distributions(), key=lambda d: d.metadata["Name"]
        ):
            if not is_native(distribution):
                continue
            name = normalize(distribution.metadata["Name"])
            package = locked.get((name, distribution.version))
            if package is None:
                sys.exit(f"Error: {name} {distribution.version} is not in uv.lock")
            print(f"{name} {distribution.version}", flush=True)

            wheels = macos_wheels(package)
            universal2 = best(wheels, "universal2")
            x86_64, arm64 = best(wheels, "x86_64"), best(wheels, "arm64")
            if universal2 is not None:
                download(universal2, output)
            elif x86_64 is not None and arm64 is not None:
                # The fused wheel takes the name of the first one: arm64, which
                # is installable on the (arm64) build machine
                subprocess.run(
                    [
                        "uvx",
                        "--from",
                        DELOCATE,
                        "delocate-fuse",
                        download(arm64, downloads),
                        download(x86_64, downloads),
                        "-w",
                        output,
                    ],
                    check=True,
                )
            else:
                sys.exit(
                    f"Error: {name} {distribution.version} has neither a universal2"
                    " wheel nor both x86_64 and arm64 wheels for this Python"
                )

        fused = sorted(output.glob("*.whl"))
        if fused:
            uv = shutil.which("uv") or sys.exit("Error: uv not found")
            subprocess.run(
                [uv, "pip", "install", "--python", sys.executable]
                + ["--reinstall", "--no-deps", *map(str, fused)],
                check=True,
            )
        else:
            print("All the native dependencies are already universal2")


if __name__ == "__main__":
    main()
