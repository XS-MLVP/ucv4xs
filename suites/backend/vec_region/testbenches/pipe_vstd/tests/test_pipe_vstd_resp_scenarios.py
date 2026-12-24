"""Real-DUT scenarios for R-RESP (issue-control response family).

``resp.is0.fail = entry_valid AND entry_failure`` and ``resp.is1.success =
second->third advance valid``.  The constant ``resp.is0.success``/``resp.is1.fail``
are observed but never used as dynamic criteria (OPEN-CONST-01).
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd.tests.scenario_support import assert_ex0_matches, legal_request, younger_than
from suites.backend.vec_region.testbenches.pipe_vstd.transactions import FlushRequest, IssueStatus


@pytest.mark.scenario("S-RESP-FAIL")
async def test_response_entry_failure_sets_is0_fail(pipe_vstd__env):
    """R-RESP: resp.is0.fail reflects the entry-failure condition."""
    env = pipe_vstd__env
    status = IssueStatus.create(is0RdFail=1, is0LdCancel=1)
    failing = legal_request(131, robIdx_value=0x41, vpRen=1)
    acceptance = await env.send(failing, status=status)
    assert acceptance.accepted is True
    await env.suppress_edge(status)
    assert int(env.monitor.channel("resp_is0")["fail"]) == 1
    assert int(env.monitor.channel("resp_is0")["success"]) == 0

    control = legal_request(132, robIdx_value=0x42, vpRen=1)
    acceptance = await env.send(
        control, status=IssueStatus.create(is0RdFail=1, is0LdCancel=0)
    )
    assert acceptance.accepted is True
    await env.suppress_edge(IssueStatus.create(is0RdFail=1, is0LdCancel=0))
    assert int(env.monitor.channel("resp_is0")["fail"]) == 0
    snapshot = await env.receive_ex0(timeout_cycles=6)
    assert_ex0_matches(control, snapshot["ex0_uop"], env.raw_vp_data)

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["delivered_uids"] == (control.uid,)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-RESP-SUCCESS")
async def test_response_second_stage_success_bit(pipe_vstd__env):
    """R-RESP: resp.is1.success marks second-to-third-stage advance, 0 when flush
    suppresses the advance."""
    env = pipe_vstd__env
    request = legal_request(121, robIdx_value=0x21, vpRen=1)
    await env.send(request)
    await env.idle(2)
    assert int(env.monitor.channel("resp_is1")["success"]) == 1
    snapshot = await env.receive_ex0(timeout_cycles=6)
    assert_ex0_matches(request, snapshot["ex0_uop"], env.raw_vp_data)

    suppressed = legal_request(122, robIdx_value=0x31, vpRen=1)
    await env.send(suppressed)
    await env.idle(1)
    flush = FlushRequest.create(
        level=0,
        robIdx_flag=suppressed.robIdx_flag,
        robIdx_value=0x28,
        robIdx_isFormer=suppressed.robIdx_isFormer,
    )
    await env.flush_edge(flush)
    assert int(env.monitor.channel("resp_is1")["success"]) == 0

    hits = tuple(
        r.uid
        for r in (suppressed,)
        if younger_than(flush.robIdx_flag, flush.robIdx_value)(
            r.uid, r.independent_expected(0)
        )
    )
    assert hits == (suppressed.uid,)
    env.cancel_pending(lambda uid, expected: uid in hits)

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["delivered_uids"] == (request.uid,)
    assert suppressed.uid not in summary["delivered_uids"]
    assert summary["outstanding"] == 0
