"""Environment wiring smoke checks for IssuePipeVstd.

These verify the env fixture owns one Execution/backend, one input driver and the
coverage groups, and that a single transaction is driven through the real DUT,
compared against the independent model, and settled by ``finish``.  No DUT
functional conclusion is claimed here; positive/negative facility controls live
in the env self-check stage.
"""

import pytest
from toffee import XCommClockBackend

from suites.backend.vec_region.testbenches.pipe_vstd.transactions import IssueRequest


@pytest.mark.selftest
async def test_env_fixture_wires_execution(pipe_vstd__env):
    env = pipe_vstd__env
    summary = env.ports.summary()
    assert summary["leaves"] == 140
    assert summary["inputs"] == 97
    assert summary["outputs"] == 43
    assert isinstance(env.backend, XCommClockBackend)
    assert env.execution is not None
    assert len(env.coverage_groups) == 10
    assert env.driver._owned is True
    await env.idle(1)
    assert env.monitor.samples >= 1
    assert env.monitor.latest is not None


@pytest.mark.selftest
async def test_env_single_request_round_trip(pipe_vstd__env):
    env = pipe_vstd__env
    raw = 0x123456789ABCDEF0
    env.set_raw_vp_data(raw)
    request = IssueRequest.minimal(
        uid=1,
        opcode=0x123,
        robIdx_value=0x5A,
        chanelIdx=2,
        uopIdx=3,
        psrc=0xA5,
        pdest=0x55,
    )
    await env.send(request)
    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["checked_ex0"] >= 1
    assert summary["outstanding"] == 0
    assert summary["delivered_uids"] == (1,)
