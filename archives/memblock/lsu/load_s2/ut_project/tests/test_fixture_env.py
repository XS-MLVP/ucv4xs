"""Environment self-check for the root native DUT fixture (not DUT functional credit)."""

import pytest

from dut.LoadUnitS2 import DUTLoadUnitS2
from env import LoadUnitS2Env


@pytest.mark.selftest
def test_native_dut_fixture_lifecycle(native_dut):
    """The per-test fixture exposes the real compiled DUT after reset."""
    assert isinstance(native_dut, DUTLoadUnitS2)
    assert native_dut.GetSimulator() == "verilator"
    assert native_dut.io_pipeOut_valid.value == 0


@pytest.mark.selftest
async def test_env_fixture_wraps_native_dut(env, native_dut):
    """The environment fixture owns the same native DUT inside its Execution."""
    assert isinstance(env, LoadUnitS2Env)
    assert env.dut is native_dut
    assert env.active
    await env.reset()
    assert env.dut.io_pipeOut_valid.value == 0
    await env.idle(1)
    result = await env.finish(timeout_cycles=4)
    assert result["cycles"] >= 3
