"""Self-checks for the root native_dut fixture; not DUT functional credit."""

import os

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


class _AbnormalExit(RuntimeError):
    pass


def _load_project_conftest():
    from . import fixtures
    return fixtures


def _raw_fixture_function(fixture):
    inner = getattr(fixture, "_fixture_function", None)
    if inner is not None:
        return inner
    return getattr(fixture, "__wrapped__", fixture)


def _fake_request(seed):
    return SimpleNamespace(
        config=SimpleNamespace(getoption=lambda name, **kwargs: seed),
        node=SimpleNamespace(user_properties=[]),
    )


def _install_finish_spy(dut, events):
    original_finish = dut.Finish

    def recording_finish():
        events.append(("finish", type(dut).__name__))
        return original_finish()

    dut.Finish = recording_finish


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_dut_fixture_delivers_built_package(slice_native_dut, request):
    """The public fixture hands over this run's native DUTSlice_4Dut and seed property."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    assert ("toffee_ut_seed", seed) in request.node.user_properties
    assert type(slice_native_dut).__name__ == "DUTSlice_4Dut"
    assert slice_native_dut.SIMULATOR == "verilator"
    assert callable(slice_native_dut.Finish)
    assert callable(slice_native_dut.GetXClock)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_dut_fixture_registers_and_releases_on_normal_exit(
    toffee_register_dut, toffee_ut_sim_args
):
    """Normal fixture exit registers before yield and calls Finish on teardown."""
    fixture_func = _raw_fixture_function(_load_project_conftest().slice_native_dut)
    request = _fake_request(seed=1)
    events = []

    def register_spy(instance):
        events.append(("register", type(instance).__name__))
        return toffee_register_dut(instance)

    generator = fixture_func(request, register_spy, toffee_ut_sim_args)
    dut = next(generator)
    try:
        assert events == [("register", "DUTSlice_4Dut")]
        assert ("toffee_ut_seed", 1) in request.node.user_properties
        _install_finish_spy(dut, events)
    finally:
        generator.close()
    assert events == [("register", "DUTSlice_4Dut"), ("finish", "DUTSlice_4Dut")]


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_dut_fixture_releases_on_abnormal_exit(toffee_register_dut, toffee_ut_sim_args):
    """An exception raised in the test body still reaches Finish via the fixture."""
    fixture_func = _raw_fixture_function(_load_project_conftest().slice_native_dut)
    request = _fake_request(seed=1)
    events = []

    def register_spy(instance):
        events.append(("register", type(instance).__name__))
        return toffee_register_dut(instance)

    generator = fixture_func(request, register_spy, toffee_ut_sim_args)
    dut = next(generator)
    _install_finish_spy(dut, events)
    with pytest.raises(_AbnormalExit):
        generator.throw(_AbnormalExit("simulated test-body failure"))
    assert events == [("register", "DUTSlice_4Dut"), ("finish", "DUTSlice_4Dut")]
