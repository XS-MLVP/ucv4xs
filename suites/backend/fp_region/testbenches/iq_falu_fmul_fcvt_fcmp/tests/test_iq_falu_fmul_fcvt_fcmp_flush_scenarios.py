"""G-FLUSH scenario implementation: robIdx predicate clear and same-cycle races.

Expected hit sets come from an independent robIdx predicate model
(``env.oracle.flush_hits``) built from the accepted P-FLUSH contract, not from
the DUT. Same-cycle flush+enqueue and wakeup+flush are driven together through
the real ports so the competition is a legal single-cycle event.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.oracle import (
    flush_hit_items,
    flush_hits,
    identity,
    sources,
    waiting_item,
)


async def _wake_all(env, fields) -> None:
    for lane, source in enumerate(sources(fields)):
        await env.wakeup("m2", lane, pdest=source)


def _item(value, *, flag=0, is_former=0, psrc_base=100, opcode=0x200):
    return waiting_item(
        robIdx_flag=flag,
        robIdx_value=value,
        robIdx_isFormer=is_former,
        psrc_0=psrc_base,
        psrc_1=psrc_base + 1,
        psrc_2=psrc_base + 2,
        opcode=opcode,
        uopIdx=value % 8,
    )


@pytest.mark.scenario("S-FLUSH-HIT")
async def test_flush_hit(iq_falu_fmul_fcvt_fcmp__env):
    """A robIdx clear point clears a proper subset; survivors emit, hit does not.

    Oracle: independent robIdx predicate (same flag: value > clear point) plus
    the enqueue history.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()

    fields = [
        _item(10, psrc_base=100, opcode=0x201),
        _item(20, psrc_base=110, opcode=0x202),
        _item(30, psrc_base=120, opcode=0x203),
    ]
    transactions = []
    for payload in fields:
        txn = await env.offer(0, **payload)
        assert txn.accepted is True
        transactions.append(txn)
    settled = await env.cycle(1)
    assert settled.valid_num() == 3, f"expected 3, observed {settled.valid_num()}"

    flush_kwargs = dict(level=0, robIdx_flag=0, robIdx_value=20, robIdx_isFormer=0)
    hits = flush_hit_items(fields, **flush_kwargs)
    assert [item["robIdx_value"] for item in hits] == [30]
    survivors = [item for item in fields if item not in hits]

    await env.flush(**flush_kwargs)
    env.checker.record_flush(len(hits))
    after = await env.cycle(1)
    assert after.valid_num() == len(survivors), (
        f"expected {len(survivors)} survivors, observed {after.valid_num()}"
    )

    for payload in survivors:
        await _wake_all(env, payload)

    emitted = []
    for index in range(len(survivors)):
        txn = await env.wait_issue(after=index, timeout_cycles=32)
        emitted.append(txn.identity())
    assert emitted == [identity(payload) for payload in survivors], (
        f"survivor emission order wrong: {emitted}"
    )
    hit_identity = identity(fields[2])
    assert hit_identity not in [txn.identity() for txn in env.checker.issued], (
        "cleared item was emitted"
    )


@pytest.mark.scenario("S-FLUSH-MISS")
async def test_flush_miss(iq_falu_fmul_fcvt_fcmp__env):
    """A missing flush clears nothing and still suppresses the same-cycle enqueue.

    Oracle: independent predicate over the existing items (empty hit set) plus
    ``enq_valid & ~flush`` suppression.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()

    a = _item(10, psrc_base=100, opcode=0x211)
    b = _item(20, psrc_base=110, opcode=0x212)
    await env.offer(0, **a)
    await env.offer(0, **b)
    settled = await env.cycle(1)
    assert settled.valid_num() == 2

    new_item = _item(50, psrc_base=130, opcode=0x213)
    flush_kwargs = dict(level=0, robIdx_flag=0, robIdx_value=200, robIdx_isFormer=0)
    assert flush_hit_items([a, b], **flush_kwargs) == []

    snapshot, transactions = await env.compose_cycle(
        enq=(0, new_item), flush=flush_kwargs
    )
    assert transactions[0].accepted is False, (
        "flush cycle must suppress the same-cycle enqueue"
    )
    assert snapshot.valid_num() == 2, (
        f"missing flush changed occupancy: validNum={snapshot.valid_num()}"
    )
    after = await env.cycle(1)
    assert after.valid_num() == 2, (
        f"missing flush cleared items: validNum={after.valid_num()}"
    )

    accepted = await env.offer(0, **new_item)
    assert accepted.accepted is True
    final = await env.cycle(1)
    assert final.valid_num() == 3


@pytest.mark.scenario("S-FLUSH-LEVEL-FLAG")
async def test_flush_level_flag(iq_falu_fmul_fcvt_fcmp__env):
    """Equal-value, adjacency and flag-wrap boundaries under level/isFormer.

    Oracle: the independent robIdx predicate model; each combo's expected hit is
    stated explicitly from the contract and cross-checked against the model.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    cases = [
        # (item flag/value/isFormer, flush level/flag/value/isFormer, expected)
        ((0, 40, 0), (0, 0, 30, 0), True),    # same flag, value greater -> hit
        ((0, 20, 0), (0, 0, 30, 0), False),   # same flag, value smaller -> miss
        ((1, 30, 0), (0, 0, 40, 0), True),    # wrap: value not greater -> hit
        ((1, 50, 0), (0, 0, 40, 0), False),   # wrap: value greater -> miss
        ((0, 30, 0), (1, 0, 30, 0), True),    # equal + level + same isFormer
        ((0, 30, 0), (0, 0, 30, 0), False),   # equal, level 0, not former -> miss
        ((0, 30, 0), (0, 0, 30, 1), True),    # equal, cp former, item not -> hit
        ((0, 30, 1), (0, 0, 30, 0), False),   # equal, item former, cp not -> miss
    ]

    for index, (item_spec, flush_spec, expected_hit) in enumerate(cases):
        item_flag, item_value, item_former = item_spec
        level, flush_flag, flush_value, flush_former = flush_spec
        payload = _item(
            item_value,
            flag=item_flag,
            is_former=item_former,
            psrc_base=100 + index,
            opcode=0x220 + index,
        )
        model_hit = flush_hits(
            payload,
            level=level,
            robIdx_flag=flush_flag,
            robIdx_value=flush_value,
            robIdx_isFormer=flush_former,
        )
        assert model_hit == expected_hit, (
            f"case {index}: independent model disagrees with stated rule"
        )

        await env.reset()
        accepted = await env.offer(0, **payload)
        assert accepted.accepted is True
        settled = await env.cycle(1)
        assert settled.valid_num() == 1

        await env.flush(
            level=level,
            robIdx_flag=flush_flag,
            robIdx_value=flush_value,
            robIdx_isFormer=flush_former,
        )
        if expected_hit:
            env.checker.record_flush(1)
        after = await env.cycle(1)
        want = 0 if expected_hit else 1
        assert after.valid_num() == want, (
            f"case {index} ({flush_spec}, item {item_spec}): "
            f"expected validNum={want}, observed {after.valid_num()}"
        )


@pytest.mark.scenario("S-FLUSH-ISSUE-RACE")
async def test_flush_issue_race(iq_falu_fmul_fcvt_fcmp__env):
    """Wakeup+flush in one cycle: the item is issued from the pre-clear state,
    cleared from the next cycle, and the same-cycle enqueue is suppressed.

    Oracle: P-FLUSH same-cycle race (selection uses pre-clear state) plus the
    accepted-set suppression rule.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()

    payload = _item(10, psrc_base=100, opcode=0x230)
    new_item = _item(11, psrc_base=140, opcode=0x231)
    txn = await env.offer(0, **payload)
    assert txn.accepted is True
    await env.cycle(1)

    source = sources(payload)
    await env.wakeup("m2", 0, pdest=source[0])
    await env.wakeup("m2", 1, pdest=source[1])

    flush_kwargs = dict(level=0, robIdx_flag=0, robIdx_value=5, robIdx_isFormer=0)
    assert flush_hits(payload, **flush_kwargs) is True

    # Last missing source and the flush are driven in the same edge.
    snapshot, transactions = await env.compose_cycle(
        enq=(0, new_item),
        wakeups=[("m2", 2, source[2], {})],
        flush=flush_kwargs,
    )
    assert transactions[0].accepted is False, (
        "same-cycle enqueue must be suppressed by flush"
    )
    assert txn in env.checker.issued, (
        "issuable item was not emitted from the pre-clear state in the flush cycle"
    )
    if snapshot.deq_valid():
        assert identity(snapshot.deq) == identity(payload)

    env.checker.record_flush(1)
    after = await env.cycle(1)
    assert after.valid_num() == 0, (
        f"cleared item still occupies: validNum={after.valid_num()}"
    )
    assert after.deq_valid() is False
    await env.cycle(2)
    assert identity(payload) not in [
        entry.identity() for entry in env.checker.issued[1:]
    ], "cleared item was emitted again"
