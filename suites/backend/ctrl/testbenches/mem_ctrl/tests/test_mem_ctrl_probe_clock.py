"""Real selftest: clock init happens once and the exported pin is preferred.

A generated wrapper needs exactly one `InitClock("clock")`; a second call would
double-register the pin.  Edge triggers should use the real exported clock pin
when it is available.
"""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.memctrl_env import _ensure_dut_clock, _resolve_clock_source


class _FakePin:
    def W(self):
        return 1


class _FakeDut:
    def __init__(self):
        self.clock = _FakePin()
        self.init_calls = 0

    def InitClock(self, name):
        assert name == "clock"
        self.init_calls += 1


class _FakeXClock:
    clk = 0


@pytest.mark.selftest
def test_clock_init_is_idempotent_and_pin_is_preferred():
    dut = _FakeDut()
    assert _ensure_dut_clock(dut) is True
    assert dut.init_calls == 1
    assert _ensure_dut_clock(dut) is False
    assert dut.init_calls == 1

    xclock = _FakeXClock()
    assert _resolve_clock_source(dut, xclock) is dut.clock
    assert _resolve_clock_source(object(), xclock) is xclock
