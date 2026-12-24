"""Real-DUT scenarios for R-FAIL (entry-failure family).

The entry failure is the documented boolean ``entry_valid AND is0RdFail AND
is0LdCancel``.  Each case drives one full legal ``issue.request`` and holds an
``issue.status`` payload across the sampling posedge, then compares the observed
``resp.is0.fail`` with the independent AND of the two status bits.  When both
bits are high the request is suppressed at the entry/second-stage boundary; the
env is told (through ``send(..., status=...)``) that this UID is not owed at
``ex0``, and a bounded idle window confirms it never appears.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd.tests.scenario_support import assert_ex0_matches, legal_request
from suites.backend.vec_region.testbenches.pipe_vstd.transactions import IssueStatus


@pytest.mark.scenario("S-FAIL-COMBOS")
async def test_entry_failure_all_combinations(pipe_vstd__env):
    """R-FAIL: entry failure is valid AND is0RdFail AND is0LdCancel.

    Legal stimulus: one full legal ``issue.request`` per combination while
    sweeping ``is0RdFail`` x ``is0LdCancel`` in {0,1}^2 with ``is0WtFail=0``
    (OPEN-UNUSED-01, out-of-domain).  ``resp.is0.fail`` is sampled at posedge.
    Independent expected: the boolean AND of the two status bits, from the
    request/status history, never from the DUT output.
    """
    env = pipe_vstd__env
    observed = []
    for uid, (rd_fail, ld_cancel) in enumerate(
        [(0, 0), (0, 1), (1, 0), (1, 1)], start=1
    ):
        request = legal_request(
            uid,
            robIdx_value=0x40 + uid,
            robIdx_isFormer=ld_cancel,
            vpRen=1,
        )
        status = IssueStatus.create(is0RdFail=rd_fail, is0LdCancel=ld_cancel)
        acceptance = await env.send(request, status=status)
        assert acceptance.accepted is True
        await env.suppress_edge(status)
        assert int(env.monitor.channel("resp_is0")["fail"]) == (rd_fail & ld_cancel)
        assert int(env.monitor.channel("resp_is0")["success"]) == 0
        assert int(env.monitor.channel("resp_is1")["fail"]) == 0
        observed.append((rd_fail, ld_cancel))

        await env.finish(timeout_cycles=20, observe_cycles=1)

    assert sorted(observed) == [(0, 0), (0, 1), (1, 0), (1, 1)]


@pytest.mark.scenario("S-FAIL-SUPPRESS")
async def test_entry_failure_suppresses_second_stage_advance(pipe_vstd__env):
    """R-FAIL: a failing entry transaction must not advance to the second stage.

    Legal stimulus: a legal request with ``is0RdFail=1`` and ``is0LdCancel=1``
    (held for one extra edge so it sits in the entry stage), then a paired
    control request with both failure bits 0.
    Independent expected: the failing UID never appears at ``ex0.uop`` and the
    control UID does, from the request history and P-ISSUE-ACCEPT.
    """
    env = pipe_vstd__env
    status = IssueStatus.create(is0RdFail=1, is0LdCancel=1)
    failing = legal_request(101, robIdx_value=0x22, vpRen=1)
    acceptance = await env.send(failing, status=status)
    assert acceptance.accepted is True
    await env.suppress_edge(status)

    for _ in range(4):
        await env.idle(1)
        assert int(env.monitor.channel("ex0_uop")["valid"]) == 0
        assert failing.uid not in env.checker.summary()["delivered_uids"]

    control = legal_request(102, robIdx_value=0x28, vpRen=1)
    acceptance = await env.send(control)
    assert acceptance.accepted is True
    snapshot = await env.receive_ex0(timeout_cycles=6)
    assert_ex0_matches(control, snapshot["ex0_uop"], env.raw_vp_data)

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["delivered_uids"] == (control.uid,)
    assert failing.uid not in summary["delivered_uids"]
    assert summary["outstanding"] == 0
