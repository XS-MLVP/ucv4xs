"""G-RESET scenario implementation: non-empty and empty asynchronous reset.

Oracle: independent occupancy model and the accepted reset-clear result
(async reset clears staging + fast valid bits; after release validNum=0,
deq.valid=0, old items are not emitted, and a new transaction starts clean).
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.oracle import identity, sources, waiting_item


async def _wake_all(env, fields) -> None:
    for lane, source in enumerate(sources(fields)):
        await env.wakeup("m2", lane, pdest=source)


def _item(index, *, psrc_base=100, opcode=0x800):
    return waiting_item(
        robIdx_value=10 + index,
        psrc_0=psrc_base,
        psrc_1=psrc_base + 1,
        psrc_2=psrc_base + 2,
        opcode=opcode,
        uopIdx=index % 8,
    )


@pytest.mark.scenario("S-RESET-NONEMPTY")
async def test_reset_nonempty(iq_falu_fmul_fcvt_fcmp__env):
    """A non-empty queue reset clears every valid bit; old items never emit and a
    new transaction is accepted and settles independently."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()

    old_payloads = [_item(index, psrc_base=100 + 10 * index) for index in range(3)]
    for payload in old_payloads:
        assert (await env.offer(0, **payload)).accepted is True
    occupied = await env.cycle(1)
    assert occupied.valid_num() == 3, f"setup occupancy={occupied.valid_num()}"
    assert occupied.deq_valid() is False
    old_identities = {identity(payload) for payload in old_payloads}
    reset_mark = len(env.history)

    # Asynchronous reset asserted and released mid-stream.
    await env.reset()
    quiet = env.latest
    assert quiet.valid_num() == 0, (
        f"non-empty reset left validNum={quiet.valid_num()}"
    )
    assert quiet.deq_valid() is False

    for _ in range(3):
        notice = await env.cycle(1)
        assert notice.valid_num() == 0, "occupancy reappeared after reset"
        assert notice.deq_valid() is False

    for snapshot in env.history[reset_mark:]:
        if snapshot.deq_valid():
            assert identity(snapshot.deq) not in old_identities, (
                "old item emitted after reset"
            )

    new_payload = _item(5, psrc_base=200, opcode=0x810)
    new_txn = await env.offer(0, **new_payload)
    assert new_txn.accepted is True
    after = await env.cycle(1)
    assert after.valid_num() == 1

    await _wake_all(env, new_payload)
    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(new_payload)
    assert identity(new_payload) not in old_identities


@pytest.mark.scenario("S-RESET-EMPTY")
async def test_reset_empty(iq_falu_fmul_fcvt_fcmp__env):
    """An empty queue reset introduces no phantom item; a later legal transaction
    is accepted and settles normally."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    empty = env.latest
    assert empty.valid_num() == 0
    assert empty.deq_valid() is False

    # Re-assert reset on the empty queue, then keep the window quiet.
    await env.reset()
    for _ in range(2):
        snapshot = await env.cycle(1)
        assert snapshot.valid_num() == 0
        assert snapshot.deq_valid() is False

    payload = _item(0, psrc_base=100, opcode=0x820)
    txn = await env.offer(0, **payload)
    assert txn.accepted is True
    after = await env.cycle(1)
    assert after.valid_num() == 1

    await _wake_all(env, payload)
    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(payload)
