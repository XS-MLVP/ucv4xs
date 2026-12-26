"""Root pytest fixture registration for the PTW ToffeeUT project."""

import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.ptw.env.ucagent import (
    MockBitmap,
    MockH,
    MockLLConsumer,
    MockMem,
    MockPmp,
    MockRespConsumer,
    PtwEnv,
)


@pytest.fixture
def uca_ptw_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own, register and release one real native PTW DUT per test."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTPTW = ucagent_native_class("ptw", "PtwDut")
    dut = DUTPTW(*toffee_ut_sim_args(DUTPTW, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def uca_ptw_mock_mem():
    """Provide a fresh memory responder for one test."""
    return MockMem()


@pytest.fixture
def uca_ptw_mock_h():
    """Provide a fresh two-stage (H) translator responder for one test."""
    return MockH()


@pytest.fixture
def uca_ptw_mock_bitmap():
    """Provide a fresh bitmap checker responder for one test."""
    return MockBitmap()


@pytest.fixture
def uca_ptw_mock_pmp():
    """Provide a fresh protection checker response source for one test."""
    return MockPmp()


@pytest.fixture
def uca_ptw_mock_ll():
    """Provide a fresh LLPTW handoff consumer for one test."""
    return MockLLConsumer()


@pytest.fixture
def uca_ptw_mock_resp():
    """Provide a fresh response consumer for one test."""
    return MockRespConsumer()


@pytest.fixture
def uca_ptw_mock_peripherals(uca_ptw_mock_mem, uca_ptw_mock_h, uca_ptw_mock_bitmap, uca_ptw_mock_pmp, uca_ptw_mock_ll, uca_ptw_mock_resp):
    """Group the peripheral stand-ins owned by the PTW environment."""
    mock_mem = uca_ptw_mock_mem
    mock_h = uca_ptw_mock_h
    mock_bitmap = uca_ptw_mock_bitmap
    mock_pmp = uca_ptw_mock_pmp
    mock_ll = uca_ptw_mock_ll
    mock_resp = uca_ptw_mock_resp
    return {
        "mem": mock_mem,
        "h": mock_h,
        "bitmap": mock_bitmap,
        "pmp": mock_pmp,
        "ll": mock_ll,
        "resp": mock_resp,
    }


@pytest.fixture
async def uca_ptw_env(uca_ptw_native_dut, request, ut_check, uca_ptw_mock_peripherals):
    """Provide the clocked PTW transaction environment for one real test."""
    native_dut = uca_ptw_native_dut
    mock_peripherals = uca_ptw_mock_peripherals
    is_selftest = (
        request.node.get_closest_marker("selftest") is not None
        or request.node.get_closest_marker("envcheck") is not None
    )
    environment = PtwEnv(
        native_dut,
        ut_check=ut_check,
        coverage=False if is_selftest else None,
        mem=mock_peripherals["mem"],
        h=mock_peripherals["h"],
        bitmap=mock_peripherals["bitmap"],
        pmp=mock_peripherals["pmp"],
        ll=mock_peripherals["ll"],
        resp=mock_peripherals["resp"],
    )
    async with environment:
        yield environment
