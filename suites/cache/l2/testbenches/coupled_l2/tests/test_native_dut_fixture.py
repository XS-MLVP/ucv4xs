"""Smoke-check the CoupledL2 native fixture's startup and cleanup paths."""

import os

import pytest

from .fixtures import coupled_l2_registered_coupled as registered_coupled_fixture


def _fixture_body(fixture):
    getter = getattr(fixture, "_get_wrapped_function", None)
    if getter is not None:
        return getter()
    return getattr(fixture, "__wrapped__", fixture)


@pytest.mark.selftest
def test_native_dut_starts_quiescent(coupled_l2_native_dut, pytestconfig, request):
    """Check the fixture hands off the simulated pins in idle functional mode."""
    assert coupled_l2_native_dut.clock.value == 0
    assert coupled_l2_native_dut.reset.value == 0
    assert coupled_l2_native_dut.auto_mmioBridge_mmio_in_a_valid.value == 0
    assert coupled_l2_native_dut.io_dft_ram_aux_clk.value == 0
    assert coupled_l2_native_dut.io_dft_ram_aux_ckbp.value == 0

    properties = dict(request.node.user_properties)
    seed = pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    if seed is None:
        seed = 1
    assert properties["toffee_ut_seed"] == seed
    assert properties["native_verilator_seed_arg"] == f"+verilator+seed+{seed}"


@pytest.mark.selftest
def test_registered_coupled_releases_on_normal_and_error_exit(
    pytestconfig, record_property, monkeypatch
):
    """Observe Finish on both generator completion and an injected body error."""
    from suites.cache.l2.dut.coupled_l2 import DUTCoupledL2Dut

    fixture_body = _fixture_body(registered_coupled_fixture)
    original_finish = DUTCoupledL2Dut.Finish
    finished = []
    registered = []

    def record_finish(instance):
        finished.append(id(instance))
        return original_finish(instance)

    monkeypatch.setattr(DUTCoupledL2Dut, "Finish", record_finish)

    def register(dut):
        registered.append(id(dut))

    normal = fixture_body(pytestconfig, register, record_property)
    normal_dut = next(normal)
    assert isinstance(normal_dut, DUTCoupledL2Dut)
    assert registered[-1] == id(normal_dut)
    assert finished == []
    with pytest.raises(StopIteration):
        next(normal)
    assert finished == [id(normal_dut)]

    failing = fixture_body(pytestconfig, register, record_property)
    failing_dut = next(failing)
    assert isinstance(failing_dut, DUTCoupledL2Dut)
    assert registered[-1] == id(failing_dut)
    before = len(finished)
    with pytest.raises(RuntimeError, match="intentional body failure"):
        failing.throw(RuntimeError("intentional body failure"))
    assert finished[before:] == [id(failing_dut)]
