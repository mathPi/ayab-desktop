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
#    https://github.com/AllYarnsAreBeautiful/ayab-desktop

from typing import Iterator
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QApplication

from ..engine.communication import ConnectionLostError, Token
from ..engine.engine_fsm import State
from ..hw_test import HardwareTestDialog


@pytest.fixture(autouse=True)
def app(monkeypatch: pytest.MonkeyPatch) -> Iterator[QApplication]:
    # No display is needed (nor available in CI)
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def dialog() -> Iterator[HardwareTestDialog]:
    dialog = HardwareTestDialog(Mock())
    control = Mock()
    control.state = State.RUN_TEST
    dialog.open(control)
    yield dialog
    dialog.close()


def control_of(dialog: HardwareTestDialog) -> Mock:
    control: Mock = dialog._HardwareTestDialog__control  # type: ignore[attr-defined]
    return control


def test_operation_finished_closes_the_dialog(dialog: HardwareTestDialog) -> None:
    """The connection was lost during the test (#747): the dialog goes away."""
    dialog.operation_finished()
    assert not dialog.isVisible()
    assert control_of(dialog).state == State.FINISHED


def test_operation_finished_after_quit_does_nothing(
    dialog: HardwareTestDialog,
) -> None:
    dialog.reject()
    write = control_of(dialog).com.write_API6
    write.reset_mock()
    dialog.operation_finished()
    write.assert_not_called()


def test_quit_sends_quit_command(dialog: HardwareTestDialog) -> None:
    dialog.reject()
    control_of(dialog).com.write_API6.assert_any_call(bytearray([Token.quitCmd.value]))
    assert not dialog.isVisible()


def test_quit_closes_the_dialog_when_connection_lost(
    dialog: HardwareTestDialog,
) -> None:
    control_of(dialog).com.write_API6.side_effect = ConnectionLostError("gone")
    dialog.reject()
    assert not dialog.isVisible()
    assert control_of(dialog).state == State.FINISHED


def test_command_survives_connection_lost(dialog: HardwareTestDialog) -> None:
    control_of(dialog).com.write_API6.side_effect = ConnectionLostError("gone")
    dialog._beep_button.click()  # type: ignore[attr-defined]
    assert dialog.isVisible()
