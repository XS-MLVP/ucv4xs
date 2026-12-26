"""Root pytest fixtures for the BitMapFreeList_3 Toffee UT project.

The root conftest.py is the single fixture registration point. Each test gets a
fresh real native DUT, registered with the Toffee runtime before any simulation
advance, and released through Finish() on both normal and exception paths.
Release order is Execution/components, then Backend, then DUT.
"""

from __future__ import annotations

import os

import pytest

from toffee import Execution, XCommClockBackend
from dut.BitMapFreeList_3 import DUTBitMapFreeList_3
from env import BitMapFreeListEnv


def _requested_seed(request) -> int:
    """Return the seed requested by RunToffee/pytest, defaulting to 1."""
    value = None
    try:
        value = request.config.getoption("toffee_ut_seed")
    except (ValueError, AttributeError):
        value = None
    if value is None:
        for env_name in ("TOFFEE_SEED", "TOFFEE_UT_SEED"):
            env_value = os.environ.get(env_name)
            if env_value not in (None, ""):
                value = env_value
                break
    return int(value) if value is not None else 1


def _native_argv(seed: int) -> list[str]:
    """Native constructor argv carrying the requested Verilator seed."""
    return [f"+verilator+seed+{int(seed)}"]


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register, and deterministically release the real native DUT."""
    seed = _requested_seed(request)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    dut = None
    try:
        dut = DUTBitMapFreeList_3(_native_argv(seed))
        toffee_register_dut(dut)
        dut.InitClock("clock")
        yield dut
    finally:
        if dut is not None:
            dut.Finish()


@pytest.fixture
def requested_seed(request) -> int:
    """Same requested seed used for the native DUT constructor."""
    return _requested_seed(request)


@pytest.fixture
def backend(native_dut):
    """Own the XComm clock backend for one test and close it before the DUT."""
    backend = XCommClockBackend(native_dut.GetXClock())
    try:
        yield backend
    finally:
        backend.close()


@pytest.fixture
async def execution(backend):
    """Own the Toffee Execution context and close it before the backend."""
    async with Execution(backend) as execution:
        yield execution


@pytest.fixture
async def env(native_dut, backend):
    """Real-DUT transaction environment sharing one Execution; closes before backend."""
    environment = BitMapFreeListEnv(native_dut, backend)
    async with environment as active:
        yield active
