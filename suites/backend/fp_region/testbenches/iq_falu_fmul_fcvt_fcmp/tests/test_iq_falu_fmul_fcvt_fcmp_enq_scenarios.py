"""G-ENQ scenario implementation: staging retention and flush suppression.

Legal stimulus is driven through the real producer ports (``in_enq_*``,
``in_flush_*``) via the environment. Expected outcomes come from the accepted
spec (P-ENQ-ACCEPT / P-ENQ-TRANSFER, 2+18 occupancy and ``canAccept`` = fast
free slots >= 2) plus the recorded input history; nothing is read back from a
DUT output to synthesise itself. ``srcState`` polarity is inferred/open and is
used only to reach a legal waiting state, never as a readiness oracle.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.oracle import identity, sources, waiting_item


def _fast_item(index: int) -> dict:
    """A waiting fast-body item with unique identity and sources."""
    return waiting_item(
        robIdx_value=index,
        psrc_0=10 + 3 * index,
        psrc_1=11 + 3 * index,
        psrc_2=12 + 3 * index,
        opcode=0x100 + index,
        uopIdx=index % 8,
    )


async def _wake_all(env, fields) -> None:
    for lane, source in enumerate(sources(fields)):
        await env.wakeup("m2", lane % 7, pdest=source)


@pytest.mark.scenario("S-ENQ-STAGING-RETAIN")
async def test_enq_staging_retain(iq_falu_fmul_fcvt_fcmp__env):
    """Fast body full: a new item is retained in staging, canAccept low, not
    overwritten/lost; after legal flush frees fast slots it transfers and emits.

    Oracle: independent 2-entry staging + 18-entry fast occupancy model and the
    input history; the retained item's identity is the offered payload.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()

    offered = []
    for index in range(18):
        txn = await env.offer(0, gate_can_accept=False, **_fast_item(index))
        assert txn.accepted is True, f"fast item {index} not accepted"
        offered.append(txn)
        await env.cycle(1)
    # The last fast item drains into the fast body on the settle edge.
    fast_full = await env.cycle(1)
    assert fast_full.valid_num() == 18, (
        f"expected 18 fast occupants, observed {fast_full.valid_num()}"
    )
    assert fast_full.can_accept() is False

    retained_fields = waiting_item(
        robIdx_flag=1,
        robIdx_value=200,
        psrc_0=150,
        psrc_1=151,
        psrc_2=152,
        opcode=0x230,
        uopIdx=7,
    )
    retained = await env.offer(0, gate_can_accept=False, **retained_fields)
    assert retained.accepted is True
    snapshot = await env.cycle(1)
    assert snapshot.valid_num() == 19, (
        f"expected 19 (18 fast + staging), observed {snapshot.valid_num()}"
    )
    assert snapshot.can_accept() is False

    # Retained while the fast body stays full; not overwritten, not lost.
    for _ in range(3):
        snapshot = await env.cycle(1)
        assert snapshot.valid_num() == 19, (
            f"staging item lost/duplicated: validNum={snapshot.valid_num()}"
        )
        assert snapshot.deq_valid() is False

    # Flush fast items with robIdx value 9..17 (flag 0); the flag-1 staging item
    # (value 200) is not hit by the wrap relation (200 <= 8 is false).
    hit_fast = [txn for txn in offered if txn.fields["robIdx_value"] > 8]
    await env.flush(level=0, robIdx_flag=0, robIdx_value=8, robIdx_isFormer=0)
    env.checker.record_flush(len(hit_fast))
    # The clear takes effect on the flush edge; read it on the following cycle.
    after_flush = await env.cycle(1)
    expected = 19 - len(hit_fast)
    assert after_flush.valid_num() == expected, (
        f"after flush expected {expected}, observed {after_flush.valid_num()}"
    )

    # The retained item now transfers into the (freed) fast body.
    await env.cycle(1)

    await _wake_all(env, retained_fields)
    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(retained_fields), (
        "retained staging item emitted with wrong identity: "
        f"expected {identity(retained_fields)}, observed {issued.identity()}"
    )

    result = await env.finish()
    assert result.accepted == 19
    assert len(env.checker.issued) >= 1


@pytest.mark.scenario("S-ENQ-FLUSH-SUPPRESS")
async def test_enq_flush_suppress(iq_falu_fmul_fcvt_fcmp__env):
    """A same-cycle flush suppresses the enqueue; the next flush-free cycle
    accepts it, and it settles with no phantom item.

    Oracle: accepted set is ``enq_valid & ~flush_valid`` from the input history
    (P-ENQ-ACCEPT) plus the recorded re-offer.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()

    payload = waiting_item(
        robIdx_value=40,
        psrc_0=60,
        psrc_1=61,
        psrc_2=62,
        opcode=0x180,
        uopIdx=2,
    )

    snapshot, transactions = await env.compose_cycle(
        enq=(0, payload),
        flush=dict(level=1, robIdx_flag=0, robIdx_value=0, robIdx_isFormer=0),
    )
    assert transactions[0].observed_valid is True
    assert transactions[0].accepted is False, (
        "flush cycle must suppress enqueue acceptance"
    )
    assert snapshot.valid_num() == 0, (
        f"flush cycle added occupancy: validNum={snapshot.valid_num()}"
    )

    reoffer = await env.offer(0, **payload)
    assert reoffer.accepted is True
    accepted_snapshot = await env.cycle(1)
    assert accepted_snapshot.valid_num() == 1, (
        f"expected one accepted item, observed {accepted_snapshot.valid_num()}"
    )

    await _wake_all(env, payload)
    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(payload)

    result = await env.finish()
    assert result.accepted == 1
    assert len(env.checker.issued) == 1

@pytest.mark.scenario("S-ENQ-SINGLE")
async def test_enq_channel1_single(iq_falu_fmul_fcvt_fcmp__env):
    """Channel 1 alone is accepted and later emitted with its own identity.

    Oracle: ``enq_valid & ~flush`` acceptance from the input history plus the
    emitted deq identity; exercises the channel-1-only encoding of the
    two-channel accept group.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    payload = waiting_item(
        robIdx_value=60,
        psrc_0=70,
        psrc_1=71,
        psrc_2=72,
        opcode=0x1A0,
        uopIdx=3,
    )
    txn = await env.offer(1, **payload)
    assert txn.accepted is True
    settled = await env.cycle(1)
    assert settled.valid_num() == 1

    await _wake_all(env, payload)
    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(payload)


@pytest.mark.scenario("S-ENQ-STAGING-RETAIN", "S-STATUS-LEVELS")
async def test_enq_two_staging_slots_reach_full(iq_falu_fmul_fcvt_fcmp__env):
    """Both staging slots can hold items while the fast body is full.

    Legal producer history: fast body filled to 18, then two items offered while
    ``canAccept`` is low but a staging slot is still free. The independent 2+18
    model expects ``out_validNum`` 19 then 20 and ``canAccept`` low; a reset
    clears the state. This is the only occupancy level (20) not reached by the
    near-full and staging-retention scenarios.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    for index in range(18):
        txn = await env.offer(0, gate_can_accept=False, **_fast_item(index))
        assert txn.accepted is True, f"fast item {index} not accepted"
        await env.cycle(1)
    fast_full = await env.cycle(1)
    assert fast_full.valid_num() == 18
    assert fast_full.can_accept() is False

    first_staged = waiting_item(
        robIdx_flag=1,
        robIdx_value=201,
        psrc_0=160,
        psrc_1=161,
        psrc_2=162,
        opcode=0x240,
        uopIdx=0,
    )
    second_staged = waiting_item(
        robIdx_flag=1,
        robIdx_value=202,
        psrc_0=170,
        psrc_1=171,
        psrc_2=172,
        opcode=0x241,
        uopIdx=1,
    )
    assert (await env.offer(0, gate_can_accept=False, **first_staged)).accepted is True
    at_19 = await env.cycle(1)
    assert at_19.valid_num() == 19

    assert (await env.offer(1, gate_can_accept=False, **second_staged)).accepted is True
    at_20 = await env.cycle(1)
    assert at_20.valid_num() == 20, (
        f"two staging channels should fill 2+18, observed {at_20.valid_num()}"
    )
    assert at_20.can_accept() is False
    await env.reset()
