"""Real selftest: the environment owns one Execution and a complete ownership map."""

import pytest
from toffee import Execution

from suites.backend.ctrl.testbenches.mem_ctrl.env.bundle import PortOwnership


@pytest.mark.selftest
async def test_env_components_and_ownership(env):
    assert isinstance(env.ownership, PortOwnership)
    assert env.ownership.unclaimed_names() == ()
    assert env.clock_initialized is True
    assert env.xclock is env.dut.GetXClock()
    assert isinstance(env.execution, Execution)
    assert env.execution.transaction_snapshot_groups
