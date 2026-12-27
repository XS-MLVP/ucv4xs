"""Register the native l2top DUT, environment and independent model fixtures."""

import os

import pytest


@pytest.fixture(scope="module")
def l2top_l2top_instance_cache():
    instances = {}
    try:
        yield instances
    finally:
        for dut in instances.values():
            dut.Finish()


def _zero_public_inputs(dut):
    port = dut.GetXPort()
    for key in port.GetKeys():
        if key == "clock":
            continue
        pin = port.Get(key)
        if pin.IsInIO():
            pin.ImmSet(0)


def _reset_cached_instance(dut):
    _zero_public_inputs(dut)
    dut.io_dft_reset_mode.ImmSet(0)
    dut.io_dft_reset_scan_mode.ImmSet(0)
    dut.io_dft_reset_lgc_rst_n.ImmSet(1)
    dut.reset.ImmSet(1)
    dut.Step(2)
    dut.reset.ImmSet(0)
    dut.Step(4)
    _zero_public_inputs(dut)


def _acquire_l2top(request, toffee_ut_sim_args, cache):
    from suites.cache.l2.dut.l2top import DUTL2TopDut

    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    if request.config.getoption("toffee_ut_waveforms", default=False):
        dut = DUTL2TopDut(*toffee_ut_sim_args(DUTL2TopDut, f"+verilator+seed+{seed}"))
        return seed, dut, True, False

    key = str(request.path)
    cached = cache.get(key)
    if cached is not None:
        _reset_cached_instance(cached)
        return seed, cached, False, True

    dut = DUTL2TopDut(*toffee_ut_sim_args(DUTL2TopDut, f"+verilator+seed+{seed}"))
    cache[key] = dut
    return seed, dut, True, True


@pytest.fixture
def l2top_registered_l2top(request, toffee_register_dut, toffee_ut_sim_args, l2top_l2top_instance_cache):
    """Register one clocked l2top instance and retain it only for no-wave batches."""
    seed, dut, initialize, reusable = _acquire_l2top(
        request, toffee_ut_sim_args, l2top_l2top_instance_cache
    )
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        if initialize:
            dut.InitClock("clock")
        yield dut
    finally:
        if not reusable:
            dut.Finish()


@pytest.fixture
def l2top_reset_asserted_before_first_eval(
    request, toffee_register_dut, toffee_ut_sim_args, l2top_l2top_instance_cache
):
    """Apply the approved functional reset before the first native evaluation."""
    seed, dut, initialize, reusable = _acquire_l2top(
        request, toffee_ut_sim_args, l2top_l2top_instance_cache
    )
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        dut.io_dft_reset_mode.value = 0
        dut.io_dft_reset_scan_mode.value = 0
        dut.io_dft_reset_lgc_rst_n.value = 1
        dut.reset.value = 1
        if initialize:
            dut.InitClock("clock")
        yield dut
    finally:
        if not reusable:
            dut.Finish()


@pytest.fixture
def l2top_native_dut(l2top_registered_l2top):
    """Start functional reset after the collector sees the registered DUT."""
    dut = l2top_registered_l2top
    dut.io_dft_reset_mode.value = 0
    dut.io_dft_reset_scan_mode.value = 0
    dut.io_dft_reset_lgc_rst_n.value = 1
    dut.reset.value = 1
    dut.Step(2)
    dut.reset.value = 0
    # Allow the three reset-release edges and one following sampling edge.
    dut.Step(4)
    return dut


@pytest.fixture
def l2top_env(l2top_native_dut, request):
    """Connect one transaction environment to the registered native fixture."""
    from suites.cache.l2.testbenches.l2top.env import L2TopEnv

    capture = request.node.get_closest_marker("selftest") is None
    return L2TopEnv(l2top_native_dut, capture=capture)


@pytest.fixture
def l2top_reference_model():
    """Predict from the frozen command alone, with a fresh answer on every call."""
    from suites.cache.l2.testbenches.l2top.model import expected_irq_levels

    return expected_irq_levels
