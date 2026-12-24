"""Real-DUT basic transaction API functional scenarios for IssueQueueVstd.

Each scenario drives only legal producer input from the frozen specification,
samples the first contract response (the combinational issue output observed
after the accepting rising edge), and compares it against the caller's own
producer history. Expected identities are taken from the submitted uop, never
from the captured DUT output.

Scenario links in ``docs/spec/verification/IssueQueueVstd.md``:
S-ISSUE-EMPTY-NOREADY, S-ENQ-SINGLE, S-ENQ-DUAL, S-RESP-FAIL.
"""

import pytest

from suites.backend.vec_region.testbenches.iq_vstd.transactions import Response, Uop


def _uop(**overrides):
    """Build one fully specified, non-zero-identity legal uop."""

    fields = {
        "fuType": 0x21,
        "opcode": 0x33,
        "src12Rev": 1,
        "srcType": 2,
        "uopIdx": 1,
        "latency": 2,
        "robIdx_flag": 0,
        "robIdx_value": 0x11,
        "robIdx_isFormer": 0,
        "chanelIdx": 3,
        "psrc": 0x42,
        "pdest": 0x77,
        "srcState": 1,
        "sqIdx_first_flag": 0,
        "sqIdx_second_flag": 0,
        "sqIdx_value": 0x0A,
    }
    fields.update(overrides)
    return Uop.from_fields(fields)


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-EMPTY-NOREADY")
async def test_empty_queue_first_response(iq_vstd__env):
    """After reset the empty queue must report no issue and full capacity."""

    env = iq_vstd__env
    observation = await env.idle(1)
    assert observation.issue.valid == 0
    env.check_empty_queue(observation)

    for _ in range(2):
        follow = await env.step(1)
        assert follow.issue.valid == 0
        env.check_empty_queue(follow)

    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-SINGLE")
async def test_single_enqueue_first_issue(iq_vstd__env):
    """One legal enqueue must surface exactly its own uop on issue and settle."""

    env = iq_vstd__env
    uop = _uop(robIdx_value=0x21, psrc=0x55, pdest=0x66)
    acceptance = await env.offer(0, uop)
    assert acceptance.accepted is True

    first = await env.wait_issue(timeout_cycles=6)
    assert first.issue.valid == 1
    env.check_issued(uop, first)

    for _ in range(3):
        settled = await env.step(1)
        assert settled.issue.valid == 0

    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-DUAL")
async def test_dual_enqueue_issues_port0_then_port1(iq_vstd__env):
    """Two same-edge enqueues must issue port0 first, then port1, exactly once."""

    env = iq_vstd__env
    uop0 = _uop(robIdx_value=0x31, psrc=0x60, pdest=0x70)
    uop1 = _uop(robIdx_value=0x32, psrc=0x61, pdest=0x71, uopIdx=2)

    accept0, accept1 = await env.offer_dual(uop0, uop1)
    assert accept0.accepted is True
    assert accept1.accepted is True

    first = await env.wait_issue(timeout_cycles=6)
    assert first.issue.valid == 1
    env.check_issued(uop0, first)

    second = await env.step(1)
    assert second.issue.valid == 1
    env.check_issued(uop1, second)

    for _ in range(3):
        settled = await env.step(1)
        assert settled.issue.valid == 0

    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESP-FAIL")
async def test_fail_response_replays_same_uop(iq_vstd__env):
    """A timer-0 fail must clear issue state and replay the same payload once."""

    env = iq_vstd__env
    uop = _uop(robIdx_value=0x41, psrc=0x62, pdest=0x72, uopIdx=3)
    acceptance = await env.offer(0, uop)
    first = await env.wait_issue(timeout_cycles=6)
    assert first.issue.valid == 1
    env.check_issued(uop, first)

    observations = await env.response_window(Response(is0_fail=1), cycles=2)
    assert observations[0].issue.valid == 0
    replay = observations[1]
    assert replay.issue.valid == 1
    env.check_issued(uop, replay)

    for _ in range(3):
        settled = await env.step(1)
        assert settled.issue.valid == 0

    await env.finish()
