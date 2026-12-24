"""Real selftest: the required Toffee building blocks exist and are used.

The root environment relies on Toffee's SyncDriver, SamplingMonitor,
Scoreboard, Execution and XCommClockBackend; this checks those imports and the
concrete subclasses rather than re-implementing them.
"""

import pytest


@pytest.mark.selftest
def test_required_toffee_components_are_available():
    from toffee import (
        Bundle,
        Execution,
        RisingEdge,
        SamplingMonitor,
        Scoreboard,
        SyncDriver,
        XCommClockBackend,
    )

    from suites.backend.ctrl.testbenches.mem_ctrl.env.driver import MemCtrlDriver
    from suites.backend.ctrl.testbenches.mem_ctrl.env.monitor import MemCtrlMonitor

    assert issubclass(MemCtrlDriver, SyncDriver)
    assert issubclass(MemCtrlMonitor, SamplingMonitor)
    assert callable(Execution)
    assert callable(XCommClockBackend)
    assert callable(RisingEdge)
    assert hasattr(Scoreboard, "check")
    assert hasattr(Bundle, "bind")
