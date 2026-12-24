"""Root fixtures for the IssueQueueFaluFmul native DUT.

This is the single fixture registration point.  ``dut`` owns the native device,
``checker`` holds the independent comparator, and ``env`` assembles the one
driver, one same-edge monitor, the coverage model and the checker inside a
single ``Execution`` (the only time advancer).
"""

import pytest

from toffee import RisingEdge, XCommClockBackend

import suites.backend.fp_region.testbenches.iq_falu_fmul.coverage as coverage_module

from suites.backend.fp_region.testbenches.iq_falu_fmul.checker import IssueQueueFaluFmulChecker

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueFaluFmul = _ucv_load_dut_class('iq_falu_fmul')
from suites.backend.fp_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('iq_falu_fmul')

from suites.backend.fp_region.testbenches.iq_falu_fmul.env import (
    CycleMonitor,
    IssueQueueFaluFmulEnv,
    IssueQueueFaluFmulInputs,
    build_input_bundle,
    build_output_bundle,
    validate_port_ownership,
)


@pytest.fixture()
def iq_falu_fmul__native_seed(pytestconfig):
    """Requested native/stimulus seed supplied by the ToffeeUT runner."""

    return int(pytestconfig.getoption("toffee_ut_seed", default=1))


@pytest.fixture()
def iq_falu_fmul__rng(iq_falu_fmul__native_seed):
    """Constrained-random generator seeded with the same requested seed."""

    native_seed = iq_falu_fmul__native_seed
    import random

    return random.Random(native_seed)


@pytest.fixture()
def iq_falu_fmul__dut(toffee_register_dut, iq_falu_fmul__native_seed, record_property):
    # The generated DutUnifiedBase exposes no seed constructor argument, so the
    # requested seed is applied through the simulator's XSeed hook (the same
    # global RNG used by $random/RANDOMIZE_REG_INIT).  Record the value actually
    # used so cases.json declares it; this declaration alone is not claimed as
    # proof that native argv carried the seed.
    native_seed = iq_falu_fmul__native_seed
    xsp.XSeed(native_seed)
    record_property("toffee_ut_seed", native_seed)
    device = DUTIssueQueueFaluFmul()
    # The generated wrapper adds the whole port group to its XClock but not the
    # clock pin itself; without InitClock the pin is never driven, so no
    # synchronous register would ever update (only async reset would).
    device.InitClock("clock")
    toffee_register_dut(device)
    try:
        device.reset.value = 1
        device.Step(2)
        device.reset.value = 0
        device.Step(1)
        yield device
    finally:
        device.Finish()


@pytest.fixture()
def iq_falu_fmul__native_dut(iq_falu_fmul__dut):
    dut = iq_falu_fmul__dut
    return dut


@pytest.fixture()
def iq_falu_fmul__input_bundle(iq_falu_fmul__dut):
    """Driven input bundle over every exported input pin (clock excluded)."""

    dut = iq_falu_fmul__dut
    return build_input_bundle(dut)


@pytest.fixture()
def iq_falu_fmul__output_bundle(iq_falu_fmul__dut):
    """Observed output bundle over every exported output pin."""

    dut = iq_falu_fmul__dut
    return build_output_bundle(dut)


@pytest.fixture()
def iq_falu_fmul__port_ownership(iq_falu_fmul__dut, iq_falu_fmul__input_bundle, iq_falu_fmul__output_bundle):
    """Resolved port ownership after cross-checking the real export."""

    dut = iq_falu_fmul__dut
    input_bundle = iq_falu_fmul__input_bundle
    output_bundle = iq_falu_fmul__output_bundle
    return validate_port_ownership(dut, input_bundle, output_bundle)


@pytest.fixture()
def iq_falu_fmul__checker():
    """Independent comparator; expectations come from the caller, not the DUT."""

    return IssueQueueFaluFmulChecker()


@pytest.fixture()
async def iq_falu_fmul__env(iq_falu_fmul__dut, iq_falu_fmul__input_bundle, iq_falu_fmul__output_bundle, iq_falu_fmul__checker):
    """Assemble the transaction environment inside a single Execution."""

    dut = iq_falu_fmul__dut
    input_bundle = iq_falu_fmul__input_bundle
    output_bundle = iq_falu_fmul__output_bundle
    checker = iq_falu_fmul__checker
    clock = dut.GetXClock()
    backend = XCommClockBackend(clock)
    driver = IssueQueueFaluFmulInputs(clock, input_bundle)
    monitor = CycleMonitor(RisingEdge(clock), input_bundle, output_bundle)
    coverage_model = coverage_module.CoverageModel()
    coverage_model.bind_signal_groups(clock, dut)

    environment = IssueQueueFaluFmulEnv(
        dut=dut,
        backend=backend,
        driver=driver,
        monitor=monitor,
        coverage_model=coverage_model,
        checker=checker,
    )

    async with environment:
        yield environment
