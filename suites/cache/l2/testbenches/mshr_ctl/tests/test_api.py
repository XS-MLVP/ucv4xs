"""Check the public MSHRCtl transaction API on real empty-history Q runs."""

import pytest

from suites.cache.l2.testbenches.mshr_ctl.model import QuietEdge, QuietWindow
from suites.cache.l2.testbenches.mshr_ctl.transactions import (
    ALL_READY, ConsumerReady, CycleObservation, InvalidAllocation, LineAddress,
    ObservedCycle, QuietCycle,
)


pytestmark = pytest.mark.api


def _check_window(actual: CycleObservation, expected: QuietWindow, *, phase: str):
    where = f"edge {expected.cycle} {phase}"
    assert actual.cycle == expected.cycle, where
    assert actual.reset == expected.reset, where
    assert actual.active_slots == expected.active_slots, where
    # SendObservation includes channel identity, valid, ready and the valid
    # payload. Invalid payloads are masked by the public API.
    assert actual.sends == expected.sends, where

    effects = expected.effects
    if effects is not None:
        assert actual.credit_queries == effects.credit_queries, where
        assert actual.refill_latency == effects.refill_latency, where
        assert actual.nested_index == effects.nested_index, where
        assert actual.miss == effects.miss, where
        assert actual.perf == effects.perf, where


def _check_edge(actual: ObservedCycle, expected: QuietEdge):
    _check_window(actual.pre, expected.pre, phase="pre")
    _check_window(actual.post, expected.post, phase="post")
    # At this point the agent has checked the complete driven vector against
    # both actual samples. All producers are disabled, so Q has no input
    # identity to accept. Consumer deliveries use only the pre-edge sample.
    channels = tuple(send.channel for send in actual.accepted_sends)
    assert channels == expected.accepted_sends, f"edge {expected.pre.cycle} delivery"


@pytest.mark.scenario("CASE-RESET-QUIET")
async def test_reset_quiet(mshr_ctl_env, mshr_ctl_quiet_model):
    """Observe settled assertion, both reset edges and four release edges."""
    quiet = QuietCycle(ready=ALL_READY)
    reset_plan = (mshr_ctl_quiet_model.advance(quiet, reset=True), mshr_ctl_quiet_model.advance(quiet, reset=True))

    # reset() separately checks the assertion window before the first rising
    # edge. Its first pre sample comes from that same stable low phase.
    first, second = await mshr_ctl_env.reset()
    _check_edge(first, reset_plan[0])
    _check_edge(second, reset_plan[1])

    for _ in range(4):
        expected = mshr_ctl_quiet_model.advance(quiet)
        _check_edge(await mshr_ctl_env.cycle(quiet), expected)

    # The API checks one further Q edge and reconciles every launched sample.
    await mshr_ctl_env.finish(observe_cycles=1, quiet=quiet)


@pytest.mark.scenario("CASE-WAIT-EMPTY")
async def test_wait_empty(mshr_ctl_env, mshr_ctl_quiet_model):
    """Change consumer permission without creating a candidate or delivery."""
    # The fixture provides settled Q after reset. The API default is 0000.
    expected = mshr_ctl_quiet_model.advance(QuietCycle())
    _check_edge(await mshr_ctl_env.cycle(), expected)

    for ready in (
        ALL_READY,
        ConsumerReady(tx_req=True),
        ConsumerReady(tx_rsp=True),
        ConsumerReady(pipe_task=True),
        ConsumerReady(probe=True),
        ALL_READY,
        ALL_READY,
    ):
        quiet = QuietCycle(ready=ready)
        expected = mshr_ctl_quiet_model.advance(quiet)
        _check_edge(await mshr_ctl_env.cycle(quiet), expected)

    # Keep allocation and grant valids low while their producers' address
    # fields change. Each grant slot receives different complementary values.
    grants = tuple(
        LineAddress(set_index=slot * 37, tag=slot * 0x13579B) for slot in range(16)
    )
    inverse_grants = tuple(
        LineAddress(set_index=address.set_index ^ 0x3FF, tag=address.tag ^ 0x3FFFFFFF)
        for address in grants
    )
    high = LineAddress(set_index=0x3FF, tag=0x3FFFFFFF)
    for quiet in (
        QuietCycle(ready=ALL_READY, grant_addresses=grants,
                   allocation=InvalidAllocation(directory=high)),
        QuietCycle(ready=ALL_READY, grant_addresses=inverse_grants,
                   allocation=InvalidAllocation(task=high)),
        QuietCycle(ready=ALL_READY),
        QuietCycle(ready=ALL_READY, allocation=InvalidAllocation(directory_payload_high=True)),
        QuietCycle(ready=ALL_READY, allocation=InvalidAllocation(pending_payload_high=True)),
        QuietCycle(ready=ALL_READY, allocation=InvalidAllocation(task_payload_high=True)),
        QuietCycle(ready=ALL_READY, allocation=InvalidAllocation(
            directory_payload_high=True, pending_payload_high=True, task_payload_high=True,
        )),
        QuietCycle(ready=ALL_READY),
    ):
        _check_edge(await mshr_ctl_env.cycle(quiet), mshr_ctl_quiet_model.advance(quiet))

    await mshr_ctl_env.finish()
