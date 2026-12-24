#coding=utf8
"""Shared pytest fixtures for the GPAMem Toffee unit-test project.

This file is the single fixture registration point for the project.  One real
native GPAMem instance is created per test, its clock pin is initialized, and a
single toffee.Execution inside GPAMemEnv owns every driver, the all-pin monitor
and the accepted coverage groups.  Release order is:

    environment / Execution -> clock backend -> native DUT

The native wrapper constructor forwards positional arguments to
DutUnifiedBase and has no single-integer seed overload, so the DUT is created
without a seed argument.  This project does not claim that a requested seed was
applied by the native constructor.
"""

import pytest

from toffee import XCommClockBackend

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTGPAMem = _ucv_load_dut_class('gpa_mem')

from suites.backend.ctrl.testbenches.gpa_mem.env import GPAMemAgent, GPAMemEnv, build_bundle


@pytest.fixture()
async def gpa_mem__gpamem_env():
    """Create, enter and release one real GPAMem environment."""
    dut = DUTGPAMem()
    # The clock pin must be registered before the backend is built; otherwise
    # the XClock has no clock signal and the DUT never advances.
    dut.InitClock("clock")
    backend = None
    env = None
    try:
        backend = XCommClockBackend(dut.GetXClock())
        bundle = build_bundle(dut)
        env = GPAMemEnv(dut=dut, backend=backend, bundle=bundle)
        await env.__aenter__()
        yield env
    finally:
        if env is not None:
            await env.__aexit__(None, None, None)
        if backend is not None:
            backend.close()
        dut.Finish()


@pytest.fixture()
async def gpa_mem__gpamem_agent(gpa_mem__gpamem_env):
    """Return the stable transaction API over the one real environment."""
    gpamem_env = gpa_mem__gpamem_env
    return GPAMemAgent(gpamem_env)
