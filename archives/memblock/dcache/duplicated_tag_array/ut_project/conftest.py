"""Project-root pytest fixtures for the real native DuplicatedTagArray DUT.

This is the single fixture-registration entry for the project (see
workspace.json).  Every test that depends on `dut` gets a freshly constructed
native Verilator wrapper, registered with Toffee before any clock is advanced,
initialised/reset, and unconditionally finished on normal or failing paths.
"""

from __future__ import annotations

import os

import pytest

from dut.DuplicatedTagArray import DUTDuplicatedTagArray, xsp


def _requested_seed(request) -> int:
    """Read the RunToffee requested seed without inventing a different one."""
    for fixture_name in ("toffee_seed", "native_seed", "requested_seed", "seed"):
        try:
            value = request.getfixturevalue(fixture_name)
        except Exception:
            continue
        if value is not None:
            return int(value)

    config = getattr(request, "config", None)
    if config is not None:
        for option in ("--toffee-ut-seed", "--toffee-seed", "--seed"):
            try:
                value = config.getoption(option)
            except Exception:
                continue
            if value is not None:
                return int(value)
        for attr in ("toffee_ut_seed", "toffee_seed", "seed"):
            value = getattr(getattr(config, "option", None), attr, None)
            if value is not None:
                return int(value)

    for env_name in ("TOFFEE_SEED", "TOFFEE_UT_SEED", "UCAGENT_SEED", "XSEED"):
        value = os.environ.get(env_name)
        if value not in (None, ""):
            return int(value)

    return 1


def _set_idle_inputs(dut: DUTDuplicatedTagArray) -> None:
    """Drive legal functional-idle inputs before reset/scan.

    DFT/clock-control inputs stay 0 in functional mode; all valid enables are
    low and MBIST request is idle.
    """
    dut.reset.value = 0
    for port in range(4):
        getattr(dut, f"io_read_{port}_valid").value = 0
    dut.io_write_valid.value = 0
    dut.boreChildrenBd_bore_req.value = 0
    dut.boreChildrenBd_bore_writeen.value = 0
    dut.boreChildrenBd_bore_readen.value = 0
    dut.boreChildrenBd_bore_all.value = 0
    for suffix in (
        "ram_hold",
        "ram_bypass",
        "ram_bp_clken",
        "ram_aux_clk",
        "ram_aux_ckbp",
        "ram_mcp_hold",
        "cgen",
    ):
        for index in range(8):
            name = (
                f"sigFromSrams_bore_{suffix}"
                if index == 0
                else f"sigFromSrams_bore_{index}_{suffix}"
            )
            getattr(dut, name).value = 0


def _reset_dut(dut: DUTDuplicatedTagArray) -> None:
    """Apply high-active reset, then release and let the 256-set scan finish."""
    dut.reset.value = 1
    dut.Step(2)
    dut.reset.value = 0
    dut.Step(258)


@pytest.fixture
def run_seed(request) -> int:
    """Expose the RunToffee requested seed to constrained-random tests."""
    return _requested_seed(request)


@pytest.fixture
def native_dut(request, toffee_register_dut, record_property):
    """Create, register, reset and finish one real native DUT per test."""
    seed = _requested_seed(request)
    # The generated native wrapper's DutUnifiedBase does not accept a bare
    # integer constructor argument; apply the requested seed through the
    # xspcomm runtime seed hook and instantiate the real no-argument wrapper.
    xsp.XSeed(seed)
    dut = DUTDuplicatedTagArray()
    try:
        record_property("toffee_ut_seed", seed)
        toffee_register_dut(dut)
        dut.InitClock("clock")
        _set_idle_inputs(dut)
        _reset_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def dut(native_dut):
    """Alias the single registered native DUT instance for this test."""
    return native_dut


@pytest.fixture
async def env(native_dut):
    """Yield the transaction environment with one shared Execution."""
    from env import DuplicatedTagArrayEnv

    environment = DuplicatedTagArrayEnv(native_dut)
    async with environment:
        yield environment
