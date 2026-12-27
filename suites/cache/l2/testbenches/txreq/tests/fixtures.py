"""Function-scoped fixtures for the managed TXREQ project."""

from __future__ import annotations

import os
import random

import pytest
import pytest_asyncio



def pytest_configure(config):
    config.addinivalue_line(
        "markers", "modelcheck: input-side reference model and discrimination checks"
    )


@pytest.fixture
def txreq_seed():
    """Share the runner-requested seed with Python and native random sources."""
    return int(os.environ.get("UCV_SEED", os.environ.get("TOFFEE_UT_SEED", "1")))


@pytest.fixture
def txreq_rng(txreq_seed):
    """Provide a reproducible Python random source for real DUT scenarios."""
    return random.Random(txreq_seed)


@pytest.fixture(scope="function")
def txreq_model(request):
    """Own one in-memory ledger per case, independent of native resources."""
    from suites.cache.l2.testbenches.txreq.model import TxreqModel
    model = TxreqModel()
    yield model
    # Pytest releases the ledger on teardown. Never reset away a pending UID
    # or obscure an earlier setup or test failure with a second exception.
    report = request.node.stash.get(_CALL_REPORT, None)
    if report is not None and report.passed:
        model.require_finished()


@pytest.fixture
def txreq_precondition(request):
    """Select the simulation comparison on a test using env with
    @pytest.mark.parametrize("txreq_precondition", ["high", "low"], indirect=True).
    Each case gets a fresh DUT. Unparametrized tests keep the ordinary reset.
    """
    if not hasattr(request, "param"):
        return None
    if request.param not in ("high", "low"):
        raise ValueError("TXREQ simulation precondition must be 'high' or 'low'")
    return request.param


# Difftest bcd505b3, common/args.h and verilator/verilator.cpp reset_cycle.
_RESET_CYCLES = 50


def _write_now(pin, value):
    mode = pin.GetWriteMode()
    try:
        pin.AsImmWrite()
        pin.value = value
    finally:
        pin.SetWriteMode(mode)


def _simulation_reset(dut, first_reset):
    """Run the paired simulator setup before handing the clock to Execution."""
    from suites.cache.l2.testbenches.txreq.env import _IDLE_INPUTS, _check_inputs, reset_to_idle
    clock = dut.GetXClock()
    if clock.IsControlled() or clock.GetHalfTick() != 0:
        raise RuntimeError("TXREQ preconditioning requires a fresh, unowned clock")

    for name in (*_IDLE_INPUTS, "clock"):
        _write_now(getattr(dut, name), 0)
    _write_now(dut.reset, first_reset)
    # Same native non-clock evaluation as txreq-initial-reset-probe.py.
    dut.dut.RefreshComb()
    trace = [_check_inputs(dut, "first evaluation", 0, first_reset)]
    if clock.GetHalfTick() != 0:
        raise AssertionError("TXREQ first evaluation advanced the clock")

    def half_step():
        tick = clock.GetHalfTick()
        clock.StepHalf()
        if clock.GetHalfTick() != tick + 1:
            raise AssertionError(f"TXREQ reset did not advance one half tick from {tick}")

    for cycle in range(1, _RESET_CYCLES + 1):
        _write_now(dut.reset, 1)
        dut.dut.RefreshComb()
        _check_inputs(dut, f"reset {cycle} before rise", 0, 1)
        half_step()
        # A falling-first XClock can start with a low-to-low alignment tick.
        # Count only an observed rise followed by an observed fall.
        if cycle == 1 and int(dut.clock.value) == 0:
            _check_inputs(dut, "initial low half tick", 0, 1)
            half_step()
        trace.append(_check_inputs(dut, f"reset {cycle} rise", 1, 1))
        half_step()
        trace.append(_check_inputs(dut, f"reset {cycle} fall", 0, 1))
        _write_now(dut.reset, 0)
        dut.dut.RefreshComb()
        trace.append(_check_inputs(dut, f"reset {cycle} release", 0, 0))
    if len(trace) != 1 + 3 * _RESET_CYCLES:
        raise AssertionError(f"TXREQ reset trace has {len(trace)} readbacks")
    print(f"TXREQ first_reset={first_reset} reset_cycles={_RESET_CYCLES} "
          f"release_half_tick={clock.GetHalfTick()}")
    return tuple(trace)


@pytest.fixture
def txreq_native_dut(toffee_register_dut, request, txreq_seed, txreq_precondition):
    """Yield the registered DUT after reset and release it on every exit."""
    from suites.cache.l2.dut.txreq import DUTTxreqDut
    from suites.cache.l2.testbenches.txreq.env import _IDLE_INPUTS, _check_inputs, reset_to_idle
    seed = txreq_seed
    declared_seed = request.node.get_closest_marker("native_seed")
    if declared_seed is not None and declared_seed.args != (seed,):
        raise ValueError("TXREQ native_seed marker must match the requested run seed")
    argv = f"+verilator+seed+{seed}"
    trace_native = txreq_precondition is not None or any(
        request.node.get_closest_marker(role) for role in ("envcheck", "api")
    )
    mode = getattr(request, "param", None)
    if mode is not None:
        assert txreq_precondition is not None and mode in (0, 1)
        argv = ["txreq", argv, f"+verilator+rand+reset+{mode}"]
        request.node.user_properties.append(("startup_mode", mode))
    dut = DUTTxreqDut(argv)
    try:
        # The runner owns the per-node native coverage and waveform paths.
        if txreq_precondition is None:
            toffee_register_dut(dut)
        else:
            # Observe the runner's actual binding before the first evaluation.
            # Picker can report an empty GetCoveragePath even after SetCoverage.
            paths = []
            set_coverage = dut.SetCoverage

            def record_binding(filename):
                result = set_coverage(filename)
                paths.append(os.fspath(filename))
                return result

            wave_paths = []
            set_waveform = dut.SetWaveform

            def record_waveform(filename):
                result = set_waveform(filename)
                wave_paths.append(os.fspath(filename))
                return result

            with pytest.MonkeyPatch.context() as registration:
                registration.setattr(dut, "SetCoverage", record_binding)
                registration.setattr(dut, "SetWaveform", record_waveform)
                toffee_register_dut(dut)
            print(f"TXREQ registered waveform: format={dut.GetWaveFormat()!r} "
                  f"paths={wave_paths!r}")
            reported = dut.dut.GetCoveragePath()
            if len(paths) != 1 or not paths[0] or (reported and reported != paths[0]):
                raise RuntimeError(
                    f"TXREQ requires one registered native coverage path: {paths!r}, {reported=}"
                )
            print(f"TXREQ registered native coverage: {paths[0]}, {reported=}")
        request.node.user_properties.append(("toffee_ut_seed", seed))
        dut.InitClock("clock")
        dut._txreq_simulation_reset_trace = reset_to_idle(
            dut, precondition=txreq_precondition, simulation_reset=_simulation_reset
        )
        if txreq_precondition is not None:
            request.node.user_properties.append(("txreq_precondition", txreq_precondition))
        if trace_native:
            print(f"declared_native_seed: {seed}")
            print(f"DUTTxreqDut constructor argv: {argv}")
        yield dut
    finally:
        dut.Finish()
        if trace_native:
            print("DUTTxreqDut.Finish returned")


_CALL_REPORT = pytest.StashKey[pytest.TestReport]()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    if call.when == "call":
        item.stash[_CALL_REPORT] = outcome.get_result()


@pytest_asyncio.fixture
async def txreq_env(txreq_native_dut, request):
    """Release Toffee components and backend before native_dut calls Finish."""
    from suites.cache.l2.testbenches.txreq.env.agent import TxreqEnv
    capture = request.node.get_closest_marker("selftest") is None
    try:
        async with TxreqEnv(
            txreq_native_dut, capture=capture,
            reset_trace=txreq_native_dut._txreq_simulation_reset_trace,
        ) as txreq:
            yield txreq
            report = request.node.stash.get(_CALL_REPORT, None)
            if capture and (report is None or report.passed):
                txreq.require_complete()
    finally:
        if txreq_native_dut.GetXClock().IsControlled():
            raise AssertionError("TXREQ backend retained clock control after session exit")
