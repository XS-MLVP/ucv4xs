"""Basic transaction-API functional tests against the real native DUT.

Each test drives only validated transaction objects through the ``env`` API
(never raw pins) and compares the *first contract-level response* -- post-accept
status or issue identity -- against an independent expectation derived from the
accepted reset/status/issue contract (``transactions.expected_valid_num`` and
the fixed reset status).  Expectations never come from the observed DUT output.

The scenarios end with a bounded idle observation that neither sends a matching
success response nor resets the queue, so any still-outstanding item is reported
honestly instead of being "settled" by the environment.
"""

import pytest

import suites.backend.fp_region.testbenches.iq_falu_fmul.transactions as tx
from suites.backend.fp_region.testbenches.iq_falu_fmul.checker import StatusExpectation


def _outputs(snapshot):
    return snapshot.outputs_plain()


@pytest.mark.api
@pytest.mark.scenario("SC-RESET")
async def test_async_reset_restores_empty_status(iq_falu_fmul__env):
    """R-RESET: asynchronous reset clears real occupancy and restores empty status."""

    env = iq_falu_fmul__env
    await env.reset()
    held = tx.EnqRequest.minimal(robIdx_value=0x11, srcState=(0, 0, 0))
    await env.offer_enq(held)
    await env.observe(2)

    await env.reset()
    snapshots = await env.observe(2)
    last = snapshots[-1]

    env.checker.check_status(
        last,
        StatusExpectation(valid_num=0, can_accept=1, busytable_valid=0),
        context="post-reset-status",
    )
    env.checker.check_deq(last, 0, context="post-reset-deq")


@pytest.mark.api
@pytest.mark.scenario("SC-STATUS")
async def test_single_enqueue_visible_in_status(iq_falu_fmul__env):
    """R-ENQ-ACCEPT + R-STATUS: one accepted item is counted and held, not lost."""

    env = iq_falu_fmul__env
    await env.reset()
    request = tx.EnqRequest.minimal(robIdx_value=0x42, srcState=(0, 0, 0))
    result = await env.offer_enq(request)
    assert [accept.index for accept in result.offer.accepted] == [0]
    assert not result.offer.suppressed

    expected = tx.expected_valid_num(accepted=1, completed=0, flushed=0)
    after = (await env.observe(1))[-1]
    env.checker.check_status(
        after,
        StatusExpectation(valid_num=expected, can_accept=1, busytable_valid=0),
        context="single-enq-status",
    )
    # A srcState=0 item with no wakeup must not be issued on this edge.
    env.checker.check_deq(after, 0, context="single-enq-not-ready")

    # Bounded idle window: the item stays occupied, no loss or duplicate.
    for snapshot in await env.observe(3):
        env.checker.check_status(
            snapshot,
            StatusExpectation(valid_num=1, can_accept=1, busytable_valid=0),
            context="single-enq-held",
        )


@pytest.mark.api
@pytest.mark.scenario("SC-ENQ-PAIR")
async def test_two_enqueues_accepted_and_held(iq_falu_fmul__env):
    """R-ENQ-ACCEPT: both ports are accepted independently and counted once each."""

    env = iq_falu_fmul__env
    await env.reset()
    first = tx.EnqRequest.minimal(robIdx_value=0x31, pdest=1, srcState=(0, 0, 0))
    second = tx.EnqRequest.minimal(robIdx_value=0x77, pdest=2, srcState=(0, 0, 0))
    result = await env.offer_enq(first, second)
    assert [accept.index for accept in result.offer.accepted] == [0, 1]
    assert not result.offer.suppressed

    expected = tx.expected_valid_num(accepted=2, completed=0, flushed=0)
    after = (await env.observe(1))[-1]
    env.checker.check_status(
        after,
        StatusExpectation(valid_num=expected, can_accept=1, busytable_valid=0),
        context="enq-pair-status",
    )

    for snapshot in await env.observe(2):
        env.checker.check_status(
            snapshot,
            StatusExpectation(valid_num=2, can_accept=1, busytable_valid=0),
            context="enq-pair-held",
        )


@pytest.mark.api
@pytest.mark.scenario("SC-ENQ-FLUSH-SUPPRESS")
async def test_flush_suppresses_same_edge_enqueue(iq_falu_fmul__env):
    """R-ENQ-ACCEPT: a same-edge flush suppresses the offer, so occupancy stays zero.

    The flush is chosen not to match the offered identity, so a leaked enqueue
    would remain visible in ``validNum`` rather than being masked by the flush.
    """

    env = iq_falu_fmul__env
    await env.reset()
    request = tx.EnqRequest.minimal(
        robIdx_flag=0, robIdx_value=0x5A, robIdx_isFormer=0
    )
    flush = tx.FlushRequest(
        level=0, robIdx_flag=0, robIdx_value=0xFF, robIdx_isFormer=0
    )
    result = await env.offer_enq(request, flush=flush)
    assert result.offer.accepted == ()
    assert result.offer.suppressed

    for snapshot in await env.observe(3):
        env.checker.check_status(
            snapshot,
            StatusExpectation(valid_num=0, can_accept=1, busytable_valid=0),
            context="flush-suppress-empty",
        )
        env.checker.check_deq(snapshot, 0, context="flush-suppress-no-deq")


@pytest.mark.api
@pytest.mark.scenario("SC-ISSUE-SINGLE")
async def test_ready_item_issues_single_identity_with_announce(iq_falu_fmul__env):
    """R-ISSUE-PRIORITY + R-STATUS: a ready item issues once with its identity.

    ``fuType[14]=0`` and ``latency=2`` make the write-back busy-table announce a
    second independent output on the same edge: valid=1 and bits=latency+3=5.
    No success response is sent, so the item is not pretending to be completed.
    """

    env = iq_falu_fmul__env
    await env.reset()
    request = tx.EnqRequest.minimal(
        fuType=0x1234,
        opcode=0x12,
        robIdx_value=0x21,
        uopIdx=3,
        pdest=7,
        latency=2,
        srcState=(1, 1, 1),
    )
    result = await env.offer_enq(request)
    assert [accept.index for accept in result.offer.accepted] == [0]

    candidates = [result.snapshot, *await env.observe(6)]
    valid_edges = [_outputs(snapshot)["deq"]["valid"] for snapshot in candidates]
    issued = [snapshot for snapshot in candidates
              if _outputs(snapshot)["deq"]["valid"]]

    assert issued, f"ready item never issued; deq.valid per edge={valid_edges}"
    assert len(issued) == 1, f"single item issued {len(issued)} times: {valid_edges}"

    issue = _outputs(issued[0])
    deq = issue["deq"]
    assert deq["robIdx_value"] == 0x21
    assert deq["fuType"] == 0x1234
    assert deq["opcode"] == 0x12
    assert deq["uopIdx"] == 3
    assert deq["pdest"] == 7
    assert deq["latency"] == 2
    # fuType[14]=0 -> announce valid with bits = latency + 3.
    assert issue["busyTable"]["valid"] == 1
    assert issue["busyTable"]["bits"] == 5

    # Bounded idle tail: no extra issue and no environment-fabricated completion.
    tail = (await env.observe(2))[-1]
    env.checker.check_deq(tail, 0, context="post-issue-idle")

