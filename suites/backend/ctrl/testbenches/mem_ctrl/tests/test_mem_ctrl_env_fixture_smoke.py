"""Facility self-check for the root MemCtrl environment (not DUT credit).

This test exercises only the 8.6 facility: one advancer, same-edge sampling,
the closed-form contract equations, and the top_reg coverage sampling path.
It does not claim any MemCtrl functional scenario beyond those equations.
"""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.transactions import CsrConfig


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_single_advancer_csr_contract_and_coverage(env):
    await env.reset(cycles=2)

    # Sample a: all eight request lanes are idle and the registered CSR image
    # is the reset default (no_spec_load=0).  A same-edge snapshot reflects the
    # register state from *before* this edge, so shouldWait is 0 here.
    await env.send_csr(CsrConfig(no_spec_load=0))
    idle = env.last_snapshot
    assert idle.pin("reset") == 0
    assert [idle.dispatch_req(i).valid for i in range(8)] == [0] * 8
    assert [idle.dispatch_resp(i).should_wait for i in range(8)] == [0] * 8
    assert [idle.dispatch_resp(i).strict_should_wait for i in range(8)] == [0] * 8

    # Sample b accepts no_spec_load=1, but the same-edge outputs still reflect
    # the pre-edge register (0).  The registered effect appears one edge later.
    await env.send_csr(CsrConfig(no_spec_load=1))
    pre = env.last_snapshot
    assert [pre.dispatch_resp(i).should_wait for i in range(8)] == [0] * 8

    await env.hold()
    forced = env.last_snapshot
    assert [forced.dispatch_resp(i).should_wait for i in range(8)] == [1] * 8

    # The hold edge above also accepts the idle image (no_spec_load=0), so the
    # release of the forced wait is likewise visible one edge later.
    await env.send_csr(CsrConfig(no_spec_load=0))
    released = env.last_snapshot
    assert [released.dispatch_resp(i).should_wait for i in range(8)] == [0] * 8

    await env.hold()
    settled = env.last_snapshot
    assert [settled.dispatch_resp(i).should_wait for i in range(8)] == [0] * 8

    status = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert status.failed == 0
    assert not status.violations
    assert status.sampling_stride > 0
    assert env.samples == env.driver.cycles
    assert env.coverage_samples >= 2
    assert not env.monitor.consumer_errors
    report = env.coverage_groups["memctrl.top_reg"].report()
    assert report is not None
