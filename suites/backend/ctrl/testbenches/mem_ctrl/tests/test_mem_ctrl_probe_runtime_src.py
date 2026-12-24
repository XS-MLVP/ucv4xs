"""Real selftest: the environment advances through one Execution only.

After a short interaction the monitor must have produced exactly one snapshot
per driven edge, and the environment source must not call `dut.Step`.
"""

import inspect

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.memctrl_env import MemCtrlEnv
from suites.backend.ctrl.testbenches.mem_ctrl.env.transactions import CsrConfig


@pytest.mark.selftest
async def test_single_advancer_counter(env):
    await env.reset(cycles=1)
    await env.send_csr(CsrConfig(no_spec_load=0))
    await env.hold(cycles=2)

    assert env.driver.cycles > 0
    assert env.monitor.observations == env.driver.cycles
    assert env.samples == env.driver.cycles

    source = inspect.getsource(MemCtrlEnv)
    assert "dut.Step" not in source
