"""Self-checks for the root native DUT fixture and cleanup paths."""

import os

import pytest

import suites.cache.l2.testbenches.slice2.tests.fixtures as project_conftest
from suites.cache.l2.dut.slice2 import DUTSlice_2Dut


def _fixture_callable(fixture):
    """Return the wrapped function across supported pytest versions."""
    getter = getattr(fixture, "_get_wrapped_function", None)
    if getter is not None:
        return getter()
    return getattr(fixture, "_fixture_function", fixture)


def _run_fixture_generator(
    request,
    toffee_register_dut,
    toffee_ut_sim_args,
    *,
    raise_body_error,
):
    fixture_fn = _fixture_callable(project_conftest.slice2_native_dut)
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    sim_arg_calls = []

    def spy_sim_args(dut_class, *args):
        sim_arg_calls.append((dut_class, args))
        return toffee_ut_sim_args(dut_class, *args)

    generator = fixture_fn(request, toffee_register_dut, spy_sim_args)
    dut = next(generator)
    finish_calls = []
    original_finish = dut.Finish

    def observed_finish():
        finish_calls.append(True)
        return original_finish()

    dut.Finish = observed_finish

    if raise_body_error:
        with pytest.raises(RuntimeError, match="intentional fixture body failure"):
            generator.throw(RuntimeError("intentional fixture body failure"))
    else:
        with pytest.raises(StopIteration):
            next(generator)

    return dut, seed, sim_arg_calls, finish_calls


@pytest.mark.selftest
def test_native_dut_fixture_returns_real_package(slice2_native_dut, request):
    """The public fixture yields the real generated wrapper and records its seed."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))

    assert type(slice2_native_dut) is DUTSlice_2Dut
    assert slice2_native_dut.__class__.__module__ == "suites.cache.l2.dut.slice2"
    assert slice2_native_dut.GetSimulator() == "verilator"
    assert ("toffee_ut_seed", seed) in request.node.user_properties


@pytest.mark.selftest
def test_native_dut_fixture_normal_release(
    request,
    toffee_register_dut,
    toffee_ut_sim_args,
):
    """Normal fixture teardown calls Finish on the native wrapper."""
    dut, seed, sim_arg_calls, finish_calls = _run_fixture_generator(
        request,
        toffee_register_dut,
        toffee_ut_sim_args,
        raise_body_error=False,
    )

    assert type(dut) is DUTSlice_2Dut
    assert sim_arg_calls == [
        (DUTSlice_2Dut, (f"+verilator+seed+{seed}",)),
    ]
    assert finish_calls == [True]


@pytest.mark.selftest
def test_native_dut_fixture_exception_release(
    request,
    toffee_register_dut,
    toffee_ut_sim_args,
):
    """A fixture body exception still reaches the finally cleanup path."""
    dut, seed, sim_arg_calls, finish_calls = _run_fixture_generator(
        request,
        toffee_register_dut,
        toffee_ut_sim_args,
        raise_body_error=True,
    )

    assert type(dut) is DUTSlice_2Dut
    assert sim_arg_calls == [
        (DUTSlice_2Dut, (f"+verilator+seed+{seed}",)),
    ]
    assert finish_calls == [True]
