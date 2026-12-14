"""Download the firmwares listed in firmware.json.

Every entry of `firmware.json` (the list offered by the flash dialog) names a
version and a file: the file is downloaded from the GitHub release of that
version, in the repository of its machine type (see `SOURCES`). firmware.json
is thus the only place where firmware versions are set.

Run it from anywhere: `mise run firmware`, or `python scripts/fetch_firmware.py`.
Only the Python standard library is used, so it works the same on every OS.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path
from typing import IO, NamedTuple
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parent.parent
FIRMWARE_DIR = ROOT / "src" / "main" / "resources" / "base" / "ayab" / "firmware"
RETRIES = 3


class Source(NamedTuple):
    repository: str
    tag_format: str  # release tag, from the version given in firmware.json


SOURCES = {
    "brother": Source("AllYarnsAreBeautiful/ayab-firmware", "{version}"),
    "silverreed": Source("MathKnitting/silverreed-firmware", "v{version}"),
}


class HTTPSOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Refuse to follow a redirect to anything but HTTPS."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: object,
        newurl: str,
    ) -> urllib.request.Request | None:
        if not newurl.startswith("https://"):
            raise URLError(f"refusing redirect to non-HTTPS URL: {newurl}")
        return super().redirect_request(
            req, fp, code, msg, headers, newurl  # type: ignore[arg-type]
        )


OPENER = urllib.request.build_opener(HTTPSOnlyRedirectHandler)


def download(url: str, destination: Path) -> None:
    for attempt in range(1, RETRIES + 1):
        try:
            with OPENER.open(url, timeout=60) as response:
                data: bytes = response.read()
        except HTTPError as error:
            # 4xx (e.g. no such release or file): retrying will not help
            if error.code < 500 or attempt == RETRIES:
                sys.exit(f"Error: could not download {url}: {error}")
        except URLError as error:
            if attempt == RETRIES:
                sys.exit(f"Error: could not download {url}: {error}")
        else:
            if not data:
                sys.exit(f"Error: empty file downloaded from {url}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            return
        time.sleep(2 * attempt)


def main() -> None:
    with open(FIRMWARE_DIR / "firmware.json") as file:
        machine_types = json.load(file)["machine_type"]
    for machine, machine_data in machine_types.items():
        source = SOURCES.get(machine)
        if source is None:
            sys.exit(f"Error: no firmware repository known for {machine!r}")
        for entries in machine_data["controllers"].values():
            for entry in entries:
                tag = source.tag_format.format(version=entry["version"])
                destination = FIRMWARE_DIR / entry["file"]
                url = (
                    f"https://github.com/{source.repository}/releases/download/"
                    f"{tag}/{destination.name}"
                )
                print(f"{source.repository} {tag}: {entry['file']}")
                download(url, destination)


if __name__ == "__main__":
    main()
