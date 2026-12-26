"""Project root fixtures for the LqMaskModule Toffee UT project.

This module is the single fixture registration point for the project. Every
test receives its own freshly created native DUT instance, which is registered
with the ToffeeUT runner before simulation advances and is always finished on
both normal and exceptional teardown paths.
"""

import os

import pytest

from dut.LqMaskModule import DUTLqMaskModule, StringVector
from dut.LqMaskModule import xspcomm as _xspcomm
from env import LqMaskEnv


def _requested_seed(request):
    """Return the seed requested by RunToffee / pytest configuration."""
    for option in ("toffee_ut_seed", "--toffee-ut-seed", "toffee_seed", "seed", "--toffee-seed", "--seed"):
        try:
            value = request.config.getoption(option)
        except (ValueError, AttributeError):
            continue
        if value is not None:
            return int(value)
    for env_name in ("TOFFEE_SEED", "TOFFEE_UT_SEED", "UCAGENT_SEED"):
        value = os.environ.get(env_name)
        if value:
            return int(value)
    return 1


def _build_dut(seed):
    """Construct the native DUT, wiring the requested seed into argv and XSeed."""
    seed = int(seed)
    _xspcomm.XSeed(seed)
    argv = [f"+verilator+seed+{seed}"]
    string_argv = StringVector()
    for item in argv:
        string_argv.push_back(item)
    for args in ((argv,), (string_argv,), (len(argv), string_argv), (len(argv), argv)):
        try:
            return DUTLqMaskModule(*args)
        except TypeError:
            continue
    return DUTLqMaskModule()


def _drive_idle(dut):
    """Initialize all DUT inputs to their idle (zero) value."""
    for name in (
        "io_wen_0",
        "io_wen_1",
        "io_wen_2",
        "io_waddr_0",
        "io_waddr_1",
        "io_waddr_2",
        "io_wdata_0",
        "io_wdata_1",
        "io_wdata_2",
        "io_violationMdata_0",
        "io_violationMdata_1",
    ):
        getattr(dut, name).Set(0)


@pytest.fixture()
def requested_seed(request):
    return _requested_seed(request)


@pytest.fixture()
def native_dut(request, toffee_register_dut):
    seed = _requested_seed(request)
    request.node.user_properties.append(("toffee_ut_seed", int(seed)))
    dut = _build_dut(seed)
    try:
        toffee_register_dut(dut)
        dut.InitClock("clock")
        _drive_idle(dut)
        dut.RefreshComb()
        yield dut
    finally:
        dut.Finish()


@pytest.fixture()
async def env(native_dut):
    """Per-test transaction environment; owns Execution before DUT teardown."""
    async with LqMaskEnv(native_dut) as environment:
        yield environment
