"""Targeted probes for the native slice1 fixture lifecycle."""

import os

import sys
import weakref

import pytest

try:
    from suites.cache.l2.dut.slice1 import DUTSlice_1Dut
except ImportError:
    from suites.cache.l2.dut.slice1 import DUTSlice_1Dut


_FINISH_STATES = []


@pytest.fixture(scope="module", autouse=True)
def finish_probe():
    """Check that both cases reach Finish from the root fixture teardown."""
    _FINISH_STATES.clear()
    yield
    assert len(_FINISH_STATES) == 2
    assert [state["fixture_calls"] for state in _FINISH_STATES] == [1, 1]
    _FINISH_STATES.clear()


def _watch_finish(slice1_native_dut):
    state = {"fixture_calls": 0}
    dut_ref = weakref.ref(slice1_native_dut)
    original_finish = type(slice1_native_dut).Finish

    def tracked_finish(*args, **kwargs):
        caller = sys._getframe(1)
        if caller.f_code.co_name == 'slice1_native_dut' and caller.f_code.co_filename.endswith(
            "fixtures.py"
        ):
            state["fixture_calls"] += 1
        dut = dut_ref()
        if dut is None:
            raise RuntimeError("native DUT was released before Finish")
        return original_finish(dut, *args, **kwargs)

    slice1_native_dut.Finish = tracked_finish
    _FINISH_STATES.append(state)
    return state


@pytest.mark.selftest
def test_native_fixture_normal_release(slice1_native_dut, request):
    """The root fixture supplies the current native DUT and finishes it normally."""
    assert type(slice1_native_dut) is DUTSlice_1Dut
    assert type(slice1_native_dut).__module__.endswith("dut.slice1")
    assert type(slice1_native_dut.dut).__name__ == "DutUnifiedBase"
    assert slice1_native_dut.SIMULATOR == "verilator"
    expected_seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    assert dict(request.node.user_properties)["toffee_ut_seed"] == expected_seed
    state = _watch_finish(slice1_native_dut)
    assert state["fixture_calls"] == 0


@pytest.mark.selftest
@pytest.mark.xfail(
    reason="intentional body exception verifies fixture cleanup",
    raises=RuntimeError,
    strict=True,
)
def test_native_fixture_exceptional_release(slice1_native_dut):
    """A body exception still reaches the root fixture's Finish cleanup."""
    assert type(slice1_native_dut) is DUTSlice_1Dut
    state = _watch_finish(slice1_native_dut)
    assert state["fixture_calls"] == 0
    raise RuntimeError("intentional fixture cleanup probe")
