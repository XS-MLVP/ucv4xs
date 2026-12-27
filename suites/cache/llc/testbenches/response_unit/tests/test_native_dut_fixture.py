"""Self-check the native_dut fixture wiring and teardown paths."""

import pytest

from suites.cache.llc.testbenches.response_unit.tests import fixtures as root_conftest
from suites.cache.llc.dut.response_unit import DUTResponseUnitDut


_FINISHED = []
_SEEN = []


@pytest.fixture(scope="module", autouse=True)
def record_finish():
    """Record every Finish call made by DUT instances in this module."""
    original = DUTResponseUnitDut.Finish

    def recording_finish(self):
        _FINISHED.append(id(self))
        return original(self)

    DUTResponseUnitDut.Finish = recording_finish
    try:
        yield _FINISHED
    finally:
        DUTResponseUnitDut.Finish = original


def _raw_fixture(fixture_obj):
    """Return the undecorated generator function behind a pytest fixture."""
    getter = getattr(fixture_obj, "_get_wrapped_function", None)
    if callable(getter):
        return getter()
    for attribute in ("_fixture_function", "__wrapped__"):
        candidate = getattr(fixture_obj, attribute, None)
        if callable(candidate):
            return candidate
    raise AssertionError(f"cannot unwrap fixture definition: {fixture_obj!r}")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_dut_is_real_package_dut(response_unit_native_dut):
    """The fixture must hand over the compiled ResponseUnit class and its pins."""
    assert type(response_unit_native_dut) is DUTResponseUnitDut
    assert type(response_unit_native_dut).__module__.endswith("dut.response_unit")
    assert response_unit_native_dut.GetSimulator() == "verilator"
    assert hasattr(response_unit_native_dut, "clock")
    assert hasattr(response_unit_native_dut, "reset")
    assert id(response_unit_native_dut) not in _FINISHED, "Finish must run only during teardown"
    _SEEN.append(id(response_unit_native_dut))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_dut_released_after_body_failure(
    request, toffee_register_dut, response_unit_toffee_ut_sim_args
):
    """A failing body still runs the fixture teardown and releases its DUT.

    The fixture generator is driven explicitly so the body exception can be
    observed while the self-check itself still passes (no xfail needed).
    """
    generator = _raw_fixture(root_conftest.response_unit_native_dut)(
        request, toffee_register_dut, response_unit_toffee_ut_sim_args
    )
    dut = next(generator)
    try:
        assert type(dut) is DUTResponseUnitDut
        assert id(dut) not in _FINISHED
        _SEEN.append(id(dut))
    finally:
        # a failing test body surfaces as RuntimeError from the yielded fixture
        with pytest.raises(RuntimeError, match="deliberate body failure"):
            generator.throw(RuntimeError("deliberate body failure"))
    assert id(dut) in _FINISHED, "teardown Finish did not run after a body failure"


@pytest.mark.selftest
@pytest.mark.envcheck
def test_both_teardown_paths_called_finish(record_finish):
    """Both the passing and failing bodies must have reached Finish."""
    assert len(_SEEN) == 2, "expected one DUT per selftest body"
    missing = [ident for ident in _SEEN if ident not in record_finish]
    assert not missing, f"Finish not observed for DUT instances: {missing}"
