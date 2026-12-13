# -*- coding: utf-8 -*-
# This file is part of AYAB.
#
#    AYAB is free software: you can redistribute it and/or modify
#    it under the terms of the GNU General Public License as published by
#    the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.
#
#    AYAB is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU General Public License for more details.
#
#    You should have received a copy of the GNU General Public License
#    along with AYAB.  If not, see <http://www.gnu.org/licenses/>.
#
#    Copyright 2014 Sebastian Oliva, Christian Obersteiner,
#       Andreas Müller, Christian Gerbrandt
#    https://github.com/AllYarnsAreBeautiful/ayab-desktop

from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from unittest import mock

import esptool
import pytest
from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QApplication

from .. import utils
from ..firmware_flash import FirmwareFlash


@pytest.fixture(scope="module")
def qt_app() -> Iterator[QCoreApplication]:
    with pytest.MonkeyPatch.context() as monkeypatch:
        # No display is needed (nor available in CI)
        monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
        yield QApplication.instance() or QApplication([])


@pytest.fixture
def firmware_dir(tmp_path: Path) -> Path:
    """Firmware resources, with a fake Silver Reed firmware."""
    resources = Path(__file__).parents[4] / "resources" / "base" / "ayab" / "firmware"
    firmware_dir = tmp_path / "ayab" / "firmware"
    firmware_dir.mkdir(parents=True)
    (firmware_dir / "firmware.json").write_text(
        (resources / "firmware.json").read_text()
    )
    (firmware_dir / "firmware-esp32c3.bin").write_bytes(b"\xe9firmware")
    return firmware_dir


@pytest.fixture
def dialog(qt_app: QCoreApplication, firmware_dir: Path) -> FirmwareFlash:
    root = firmware_dir.parents[1]
    app_context = SimpleNamespace(get_resource=lambda path: str(root / path))
    dialog = FirmwareFlash(cast(Any, SimpleNamespace(app_context=app_context)))
    dialog.port = "PORT"
    return dialog


def select(dialog: FirmwareFlash, controller: str, version: str) -> None:
    controller_item = dialog.ui.controller_list.findItems(
        controller, Qt.MatchFlag.MatchExactly
    )[0]
    dialog.ui.controller_list.setCurrentItem(controller_item)
    dialog.controller_item_activated(controller_item)
    firmware_item = dialog.ui.firmware_list.findItems(
        version, Qt.MatchFlag.MatchExactly
    )[0]
    dialog.ui.firmware_list.setCurrentItem(firmware_item)


def test_esp32c3_is_offered(dialog: FirmwareFlash) -> None:
    controllers = [
        dialog.ui.controller_list.item(i).text()
        for i in range(dialog.ui.controller_list.count())
    ]
    assert controllers == ["uno", "esp32c3"]


def test_flash_esp32c3(dialog: FirmwareFlash, firmware_dir: Path) -> None:
    select(dialog, "esp32c3", "Silver Reed 1.11.1")
    with (
        mock.patch.object(esptool, "main") as esptool_main,
        mock.patch.object(utils, "display_blocking_popup") as popup,
    ):
        assert dialog.execute_flash_command()
    esptool_main.assert_called_once_with(
        [
            "--chip",
            "esp32c3",
            "--port",
            "PORT",
            "write-flash",
            "0x0",
            str(firmware_dir / "firmware-esp32c3.bin"),
        ]
    )
    popup.assert_called_once_with("Flashing done!")


@pytest.mark.parametrize("error", [OSError("no port"), SystemExit(2)])
def test_flash_esp32c3_error(dialog: FirmwareFlash, error: BaseException) -> None:
    select(dialog, "esp32c3", "Silver Reed 1.11.1")
    with (
        mock.patch.object(esptool, "main", side_effect=error),
        mock.patch.object(utils, "display_blocking_popup") as popup,
    ):
        assert not dialog.execute_flash_command()
    assert popup.call_args.args[1] == "error"
