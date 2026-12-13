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
#    Copyright 2013 Christian Obersteiner, Andreas Müller, Christian Gerbrandt
#    https://github.com/AllYarnsAreBeautiful/ayab-desktop

import pytest
from PySide6.QtWidgets import QApplication, QComboBox

from ..machine import Machine


def test_values_match_api() -> None:
    # machine type byte of reqInit, see the AYAB API documentation
    assert Machine.KH910_KH950.value == 0
    assert Machine.KH900_KH930_KH940_KH965.value == 1
    assert Machine.KH270.value == 2
    assert Machine.SK500.value == 3
    assert Machine.SK_OTHER.value == 4


def test_width() -> None:
    assert Machine.KH270.width == 112
    assert Machine.SK500.width == 200
    assert Machine.SK_OTHER.width == 200


def test_add_items(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    QApplication.instance() or QApplication([])
    box = QComboBox()
    Machine.add_items(box)
    # the combo box index saved in the preferences is the member value
    assert box.count() == len(Machine)
    assert box.itemText(Machine.SK500.value) == "SK500"
