"""BusErrorUnit fixtures registered by the suite-root conftest."""

import os

import pytest

from ..checker import LinkChecker
from ..env import Environment
from ..env.native import initialize, load_native_dut
from ..model import State


@pytest.fixture
def bus_error_simulation_seed():
    seed = int(os.environ.get("UCV_SEED", "1"))
    if not 1 <= seed <= 2_147_483_647:
        raise ValueError(f"native seed outside [1, 2147483647]: {seed}")
    return seed


@pytest.fixture
def bus_error_native_dut(toffee_register_dut, bus_error_simulation_seed, request, tmp_path):
    DUT, argv = load_native_dut(bus_error_simulation_seed)
    dut = DUT(argv, waveform_filename=str(tmp_path / "bus_error_unit.fst"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("ucv_seed", bus_error_simulation_seed))
        initialize(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def bus_error_env(bus_error_native_dut, request):
    capture = request.node.get_closest_marker("selftest") is None
    with Environment(bus_error_native_dut, capture=capture) as bench:
        yield bench


@pytest.fixture
def bus_error_reference_model():
    return State()


@pytest.fixture
def bus_error_model_checker():
    from toffee import Scoreboard

    def new_ledger():
        return LinkChecker(Scoreboard("bus_error_unit.modelcheck"))

    return new_ledger


@pytest.fixture
def bus_error_pinned_register_path(bus_error_native_dut):
    from ..env.register_path import register_path

    return lambda: register_path(bus_error_native_dut)


@pytest.fixture
def bus_error_quiet_startup_dut(toffee_register_dut, bus_error_simulation_seed, request, tmp_path):
    """Keep the ordinary initialization sequence unchanged for other nodes."""
    DUT, argv = load_native_dut(bus_error_simulation_seed)
    dut = DUT(argv, waveform_filename=str(tmp_path / "bus_error_unit.fst"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("ucv_seed", bus_error_simulation_seed))
        dut.InitClock("clock")
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def bus_error_startup_env(bus_error_quiet_startup_dut):
    from ..env.startup import startup_environment

    return lambda defaults: startup_environment(bus_error_quiet_startup_dut, defaults)
