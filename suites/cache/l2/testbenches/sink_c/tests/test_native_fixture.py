"""Lifecycle and seed wiring checks for the real native fixture."""

import pytest

from suites.cache.l2.dut.sink_c import DUTSinkCDut, libUT_SinkCDut

pytestmark = pytest.mark.selftest


class InjectedClockError(RuntimeError):
    """A fixture setup failure injected after the DUT has been registered."""


def test_native_fixture_bootstrap(sink_c_native_dut):
    assert type(sink_c_native_dut) is DUTSinkCDut
    assert sink_c_native_dut.GetXClock().clk == 3
    assert sink_c_native_dut.reset.value == 0


@pytest.mark.parametrize(
    ("option", "seed", "fail_setup"),
    [(None, 1, False), (17, 17, False), (23, 23, True), (0, None, False)],
    ids=["default", "override", "reset-error", "invalid"],
)
def test_native_fixture_lifecycle(request, monkeypatch, option, seed, fail_setup):
    # Controls at pytest's option boundary. The signed runner uses its task seed.
    monkeypatch.setattr(request.config.option, "toffee_ut_seed", option, raising=False)
    native_new = libUT_SinkCDut._UT_SinkCDut.new_DutUnifiedBase
    native_finish = libUT_SinkCDut._UT_SinkCDut.DutUnifiedBase_Finish
    events = []
    constructed_handles = set()

    def traced_new(argv):
        native_instance = native_new(argv)
        constructed_handles.add(int(native_instance))
        events.append(("constructed", tuple(argv)))
        return native_instance

    def traced_finish(dut):
        result = native_finish(dut)
        # Older wrappers can be collected while the process-wide spy is active.
        if int(dut.this) in constructed_handles:
            events.append(("finished",))
        return result

    monkeypatch.setattr(libUT_SinkCDut._UT_SinkCDut, "new_DutUnifiedBase", traced_new)
    monkeypatch.setattr(libUT_SinkCDut._UT_SinkCDut, "DutUnifiedBase_Finish", traced_finish)
    if fail_setup:
        def fail_clock(_dut, _name):
            raise InjectedClockError("injected before reset edges")

        monkeypatch.setattr(DUTSinkCDut, "InitClock", fail_clock)

    if seed is None:
        with pytest.raises(ValueError, match=r"toffee_ut_seed must be an integer"):
            request.getfixturevalue('sink_c_native_dut')
        assert events == []
        return

    construction = ("constructed", ("sink_c", f"+verilator+seed+{seed}"))
    if fail_setup:
        with pytest.raises(InjectedClockError, match="injected before reset edges"):
            request.getfixturevalue('sink_c_native_dut')
        assert events == [construction, ("finished",)]
        return

    def assert_finished():
        assert events[:2] == [construction, ("finished",)]

    # Pytest unwinds the lifecycle fixture before this finalizer.
    request.addfinalizer(assert_finished)
    dut = request.getfixturevalue('sink_c_native_dut')
    assert dut.GetXClock().clk == 3
    assert events == [construction]
