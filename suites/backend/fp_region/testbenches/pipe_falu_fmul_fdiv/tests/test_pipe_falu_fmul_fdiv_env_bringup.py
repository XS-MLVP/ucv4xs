"""Environment integration self-check through the root ``env`` fixture.

This exercises the real interaction chain (reset -> offer -> bounded observe)
against the native DUT and asserts the environment's own independent checker
accounted the transaction.  It is infrastructure evidence, not a functional
scenario.
"""

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv.env import Issue0Request

pytestmark = pytest.mark.selftest


async def test_env_reset_offer_and_observe(pipe_falu_fmul_fdiv__env):
    # __aenter__ already applied and sampled a reset window.
    env = pipe_falu_fmul_fdiv__env
    assert env.last_snapshot is not None
    assert env.cycle >= 3
    assert env.last_snapshot["ex0_observe.valid"] == 0
    assert env.last_snapshot["wb.rob.valid"] == 0

    req = Issue0Request(robIdx_value=5, uopIdx=2, fuType=1, opcode=1, fpWen=1, pdest=9, latency=0)
    snapshots = await env.transact(req, idle_cycles=8)

    assert len(snapshots) == 9
    assert env.checker.offered[0].robIdx_value == 5
    assert env.checker.ex0_observed == 1
    assert env.checker.outstanding() == 0

    ex0_hits = [s for s in snapshots if s["ex0_observe.valid"]]
    assert len(ex0_hits) == 1
    assert ex0_hits[0]["ex0_observe.ctrl.robIdx_value"] == 5
    assert ex0_hits[0]["ex0_observe.ctrl.uopIdx"] == 2

    env.finish(require_complete=True)
