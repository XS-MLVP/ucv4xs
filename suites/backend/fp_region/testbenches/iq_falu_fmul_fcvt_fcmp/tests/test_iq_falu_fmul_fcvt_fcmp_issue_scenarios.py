"""G-ISSUE scenario implementation: age arbitration, deq.valid truth, and the
two-level (fast-body first, staging supplement) selection.

Expected order comes from an independent age model driven by the enqueue
history; ``deq.valid`` is compared against an independent issuable-set notion
(sources all ready, not issued). Nothing is read back from a DUT output to
build expected.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.oracle import identity, sources, waiting_item


async def _wake_sources(env, fields, *, skip_shared=None) -> None:
    for lane, source in enumerate(sources(fields)):
        if skip_shared is not None and source == skip_shared:
            continue
        await env.wakeup("m2", lane, pdest=source)


@pytest.mark.scenario("S-ISSUE-OLDEST-MULTI")
async def test_issue_oldest_multi(iq_falu_fmul_fcvt_fcmp__env):
    """Three items become issuable in the same cycle; emission follows age order.

    Oracle: independent fast-body age model (oldest first) driven by the
    enqueue history plus the shared-source broadcast that readies all three in
    one cycle.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()

    shared = 200
    payloads = [
        waiting_item(
            robIdx_value=10 + index,
            psrc_0=shared,
            psrc_1=20 + 3 * index,
            psrc_2=21 + 3 * index,
            opcode=0x300 + index,
            uopIdx=index,
        )
        for index in range(3)
    ]
    transactions = []
    for payload in payloads:
        txn = await env.offer(0, **payload)
        assert txn.accepted is True
        transactions.append(txn)
    await env.cycle(1)

    for payload in payloads:
        await _wake_sources(env, payload, skip_shared=shared)
    # One broadcast readies the shared source of all three in the same cycle.
    await env.wakeup("m2", 3, pdest=shared)

    issued = []
    for index in range(3):
        txn = await env.wait_issue(after=index, timeout_cycles=32)
        issued.append(txn.identity())
    expected = [identity(payload) for payload in payloads]
    assert issued == expected, f"age order wrong: expected {expected}, got {issued}"
    await env.cycle(2)
    assert len(env.checker.issued) == 3, (
        f"unexpected extra emission: {len(env.checker.issued)} issues"
    )


@pytest.mark.scenario("S-ISSUE-FAST-OVER-STAGING")
async def test_issue_fast_over_staging(iq_falu_fmul_fcvt_fcmp__env):
    """Fast body has an issuable item while an item is retained in staging; the
    fast item is emitted first and the staging item only after the fast body has
    no issuable candidate.

    Oracle: P-ISSUE-SELECT two-level selection (fast body first, staging only
    when the fast body has no issuable item). Under legal monotonic dispatch the
    staging item is newer, so this sample distinguishes the structural
    staging-first error; the global-oldest distinction is recorded as a residual
    in the verification spec.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()

    shared = 201
    fast_payloads = []
    for index in range(18):
        if index == 0:
            payload = waiting_item(
                robIdx_value=100,
                psrc_0=shared,
                psrc_1=30,
                psrc_2=31,
                opcode=0x400,
                uopIdx=0,
            )
        else:
            payload = waiting_item(
                robIdx_value=100 + index,
                psrc_0=40 + 3 * index,
                psrc_1=41 + 3 * index,
                psrc_2=42 + 3 * index,
                opcode=0x400 + index,
                uopIdx=index % 8,
            )
        txn = await env.offer(0, gate_can_accept=False, **payload)
        assert txn.accepted is True, f"fast item {index} not accepted"
        fast_payloads.append(payload)
    await env.cycle(1)
    assert env.latest.valid_num() == 18, (
        f"expected full fast body, observed {env.latest.valid_num()}"
    )

    staging_payload = waiting_item(
        robIdx_flag=1,
        robIdx_value=90,
        psrc_0=shared,
        psrc_1=32,
        psrc_2=33,
        opcode=0x4FF,
        uopIdx=7,
    )
    staging = await env.offer(0, gate_can_accept=False, **staging_payload)
    assert staging.accepted is True
    retained = await env.cycle(1)
    assert retained.valid_num() == 19, (
        f"staging item not retained: validNum={retained.valid_num()}"
    )

    fast_issuable = fast_payloads[0]
    await _wake_sources(env, fast_issuable, skip_shared=shared)
    await _wake_sources(env, staging_payload, skip_shared=shared)
    await env.wakeup("m2", 4, pdest=shared)

    first = await env.wait_issue(after=0, timeout_cycles=32)
    assert first.identity() == identity(fast_issuable), (
        "fast-body issuable item did not win the first emission: "
        f"expected {identity(fast_issuable)}, got {first.identity()}"
    )
    second = await env.wait_issue(after=1, timeout_cycles=32)
    assert second.identity() == identity(staging_payload), (
        "staging item was not emitted after the fast body had no issuable item: "
        f"got {second.identity()}"
    )


@pytest.mark.scenario("S-ISSUE-DEQ-VALID")
async def test_issue_deq_valid(iq_falu_fmul_fcvt_fcmp__env):
    """deq.valid over four histories: none ready, single, multiple, post-cancel.

    Oracle: independent issuable-set non-empty predicate (all sources ready, not
    issued, not cancelled), never ``out_validNum > 0``.
    """
    # History 1: occupied but no source ready -> deq.valid must stay low.
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    idle_items = [
        waiting_item(
            robIdx_value=10 + index,
            psrc_0=100 + 3 * index,
            psrc_1=101 + 3 * index,
            psrc_2=102 + 3 * index,
            opcode=0x500 + index,
            uopIdx=index,
        )
        for index in range(2)
    ]
    for payload in idle_items:
        assert (await env.offer(0, **payload)).accepted is True
    assert env.latest.valid_num() >= 1
    for _ in range(3):
        snapshot = await env.cycle(1)
        assert snapshot.deq_valid() is False, (
            "false deq.valid with no ready source "
            f"(validNum={snapshot.valid_num()})"
        )

    # History 2: single issuable item -> one emission then no candidate.
    first = idle_items[0]
    await _wake_sources(env, first)
    await env.wait_issue(after=0, timeout_cycles=32)
    for _ in range(2):
        snapshot = await env.cycle(1)
        assert snapshot.deq_valid() is False, (
            "deq.valid stayed high after the only issuable item issued"
        )

    # History 3: two items ready in the same cycle -> valid for both emissions.
    await env.reset()
    shared = 210
    multi = [
        waiting_item(
            robIdx_value=20 + index,
            psrc_0=shared,
            psrc_1=220 + 2 * index,
            psrc_2=221 + 2 * index,
            opcode=0x510 + index,
            uopIdx=index,
        )
        for index in range(2)
    ]
    for payload in multi:
        assert (await env.offer(0, **payload)).accepted is True
    for payload in multi:
        await _wake_sources(env, payload, skip_shared=shared)
    await env.wakeup("m2", 5, pdest=shared)
    await env.wait_issue(after=0, timeout_cycles=32)
    await env.wait_issue(after=1, timeout_cycles=32)
    for _ in range(2):
        snapshot = await env.cycle(1)
        assert snapshot.deq_valid() is False

    # History 4: cancelled item leaves no candidate.
    await env.reset()
    victim = waiting_item(
        robIdx_value=30,
        psrc_0=150,
        psrc_1=151,
        psrc_2=152,
        opcode=0x520,
        uopIdx=2,
    )
    assert (await env.offer(0, **victim)).accepted is True
    await env.cycle(1)
    await env.flush(level=0, robIdx_flag=0, robIdx_value=29, robIdx_isFormer=0)
    env.checker.record_flush(1)
    snapshot = await env.cycle(1)
    assert snapshot.valid_num() == 0
    assert snapshot.deq_valid() is False


@pytest.mark.scenario("S-ISSUE-OLDEST-MULTI", "S-ISSUE-DEQ-VALID")
async def test_issue_non_consecutive_emissions(iq_falu_fmul_fcvt_fcmp__env):
    """Two items issue with an idle gap between them; neither repeats.

    Oracle: the independent age model over the enqueue history plus the bounded
    ``deq.valid`` emptiness predicate. The second emission is non-consecutive
    with the first, exercising the gap continuity class.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    first = waiting_item(
        robIdx_value=60,
        psrc_0=140,
        psrc_1=141,
        psrc_2=142,
        opcode=0x530,
        uopIdx=1,
    )
    second = waiting_item(
        robIdx_value=61,
        psrc_0=150,
        psrc_1=151,
        psrc_2=152,
        opcode=0x531,
        uopIdx=2,
    )
    assert (await env.offer(0, **first)).accepted is True
    assert (await env.offer(0, **second)).accepted is True
    await env.cycle(1)

    await _wake_sources(env, first)
    issued_first = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued_first.identity() == identity(first)
    for _ in range(2):
        gap = await env.cycle(1)
        assert gap.deq_valid() is False, "unexpected emission while second item waits"

    await _wake_sources(env, second)
    issued_second = await env.wait_issue(after=1, timeout_cycles=32)
    assert issued_second.identity() == identity(second)
    assert [txn.identity() for txn in env.checker.issued[:2]] == [
        identity(first),
        identity(second),
    ]
