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

import unittest
from unittest.mock import Mock

from ..engine.communication import ConnectionLostError
from ..engine.engine import Engine
from ..engine.engine_fsm import Operation, State
from ..engine.output import Output


class TestEngineRun(unittest.TestCase):
    """`Engine.run()` must always give the UI back (#747)."""

    def setUp(self):
        # Engine is a QDockWidget: run its `run` method on a stand-in
        self.engine = Mock()
        self.engine.control.notification = Output.NONE

    def test_connection_lost_while_knitting(self):
        self.engine._Engine__operate.side_effect = ConnectionLostError("gone")
        Engine.run(self.engine, Operation.KNIT)
        self.engine._Engine__feedback.handle.assert_called_once_with(
            Output.ERROR_CONNECTION_LOST
        )
        assert self.engine.control.state == State.FINISHED
        self.engine.control.stop.assert_called_once()
        self.engine.emit_operation_finisher.assert_called_once_with(Operation.KNIT)

    def test_connection_lost_while_testing(self):
        self.engine._Engine__operate.side_effect = ConnectionLostError("gone")
        Engine.run(self.engine, Operation.TEST)
        assert self.engine.control.state == State.FINISHED
        self.engine.control.stop.assert_called_once()
        self.engine.emit_operation_finisher.assert_called_once_with(Operation.TEST)

    def test_unexpected_error_still_finishes_operation(self):
        self.engine._Engine__operate.side_effect = RuntimeError("bug")
        with self.assertRaises(RuntimeError):
            Engine.run(self.engine, Operation.KNIT)
        self.engine.control.stop.assert_called_once()
        self.engine.emit_operation_finisher.assert_called_once_with(Operation.KNIT)

    def test_normal_end(self):
        Engine.run(self.engine, Operation.KNIT)
        self.engine._Engine__feedback.handle.assert_not_called()
        self.engine.control.stop.assert_called_once()
        self.engine.emit_operation_finisher.assert_called_once_with(Operation.KNIT)
