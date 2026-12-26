"""Constrained random scenario tests for LoadQueueRAR.

Every case is seeded from the RunToffee-requested seed, drives the registered
real native DUT through the transaction environment, relies on the per-cycle
independent model comparison performed by `env.step`, and settles every
one-cycle response obligation with `finish`.  Randomization stays inside the
declared legal input domain (120-entry LQ ring, 160-entry ROB ring, 48-bit
paddr, monotonic ldWbPtr) and keeps scenario tags for the behavior families
that random stimulus actually extends.
"""

from __future__ import annotations

import random

import pytest

from model import (
    cacheline,
    is_after_lq,
    partial_paddr_hash,
    rob_is_after_slot,
    rob_need_flush,
)
from transactions import (
    CycleInputs,
    LqPtr,
    QueryRequest,
    Redirect,
    Release,
    RobPtr,
)


pytestmark = pytest.mark.random


def _advance_lq(ptr: LqPtr, steps: int) -> LqPtr:
    value = ptr.value + steps
    flag = ptr.flag
    while value >= 120:
        value -= 120
        flag ^= 1
    while value < 0:
        value += 120
        flag ^= 1
    return LqPtr(flag, value)


def _lq_offset(ptr: LqPtr, delta: int) -> LqPtr:
    return _advance_lq(ptr, delta)


def _advance_rob(ptr: RobPtr, steps: int) -> RobPtr:
    value = ptr.value + steps
    flag = ptr.flag
    while value >= 160:
        value -= 160
        flag ^= 1
    while value < 0:
        value += 160
        flag ^= 1
    return RobPtr(flag, value, ptr.is_former)


def _rob_offset(ptr: RobPtr, delta: int, is_former: int | None = None) -> RobPtr:
    value = ptr.value + delta
    flag = ptr.flag
    while value >= 160:
        value -= 160
        flag ^= 1
    while value < 0:
        value += 160
        flag ^= 1
    former = ptr.is_former if is_former is None else is_former
    return RobPtr(flag, value, former)


def _query(
    lq: LqPtr,
    paddr: int,
    rob: RobPtr,
    *,
    data_valid: int = 1,
    nc: int = 0,
) -> QueryRequest:
    return QueryRequest(
        rob=rob, lq=lq, paddr=paddr, data_valid=data_valid, nc=nc
    )


def _probe(lq: LqPtr, paddr: int, rob: RobPtr) -> QueryRequest:
    return QueryRequest(rob=rob, lq=lq, paddr=paddr, data_valid=0, nc=0)


def _need_lane(query, wb: LqPtr, redirect) -> bool:
    if query is None:
        return False
    return is_after_lq(query.lq, wb) and not rob_need_flush(query.rob, redirect)


def _compact_ready(queries, wb: LqPtr, redirect, capacity: int):
    offsets = 0
    ready = [1, 1, 1]
    for lane, query in enumerate(queries):
        if _need_lane(query, wb, redirect):
            ready[lane] = 1 if offsets < capacity else 0
            offsets += 1
    return tuple(ready)


def _collision_paddr(base: int, rng: random.Random) -> int:
    """Toggle two high paddr bits with equal folded hash contribution.

    Bits at positions 6 + h + 11*g share folded high bit h; both selected
    positions are >= 17 so they do not touch the low-5 hash bits.  Toggling
    two such bits therefore preserves the 16-bit hash while changing the
    cacheline.
    """
    h = rng.randrange(11)
    groups = rng.choice(((1, 2), (1, 3), (2, 3)))
    if groups[1] == 3 and h > 8:
        groups = (1, 2)
    s1 = 6 + h + 11 * groups[0]
    s2 = 6 + h + 11 * groups[1]
    return base ^ (1 << s1) ^ (1 << s2)


def _random_paddr(rng: random.Random) -> int:
    return rng.getrandbits(48)


def _fresh_paddr(rng: random.Random, seen_hashes: set[int]) -> int:
    """Return a random legal paddr whose 16-bit hash is not already in use."""
    while True:
        paddr = _random_paddr(rng)
        digest = partial_paddr_hash(paddr)
        if digest not in seen_hashes:
            seen_hashes.add(digest)
            return paddr


async def _wait_response(env, receipt, *, nuke: int | None = None):
    response = await env.receive_response(receipt)
    assert response.valid == 1
    if nuke is not None:
        assert response.nuke == nuke
    return response


async def _settle_pending(env):
    waited = 0
    while env.outstanding_responses() > 0:
        await env.step(env.idle_cycle())
        waited += 1
        assert waited <= 6


async def _finish(env):
    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0
    assert summary.passed > 0
    return summary


@pytest.mark.scenario("S-RESET-POOL", "S-IDLE-HOLD")
async def test_random_pool_reset_and_idle_hold(env, requested_seed):
    """Random pool state, reset clearing, idle bursts and fresh re-allocation."""
    rng = random.Random(requested_seed)
    await env.reset(assert_cycles=2, warmup_cycles=4)
    wb = LqPtr(0, 0)
    issued = []
    saw_idle_zero = False
    for _ in range(8):
        queries = [None, None, None]
        for lane in range(3):
            if rng.random() < 0.75:
                lq = _lq_offset(wb, rng.randint(1, 14))
                rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
                queries[lane] = _query(
                    lq,
                    _random_paddr(rng),
                    rob,
                    data_valid=rng.randint(0, 1),
                    nc=rng.randint(0, 1),
                )
        queries = tuple(queries)
        capacity = env.model.free_count
        expected_ready = _compact_ready(queries, wb, None, capacity)
        snapshot = await env.step(CycleInputs(queries=queries, ld_wb_ptr=wb))
        assert snapshot.outputs.req_ready == expected_ready
        for lane, query in enumerate(queries):
            if (
                query is not None
                and expected_ready[lane]
                and _need_lane(query, wb, None)
            ):
                issued.append(query)
        for _ in range(rng.randint(0, 3)):
            idle = await env.step(env.idle_cycle())
            if idle.outputs.resp_valid == (0, 0, 0):
                saw_idle_zero = True
    assert issued, "random stimulus must accept at least one record"
    await _settle_pending(env)

    await env.reset(assert_cycles=2, warmup_cycles=4)
    assert env.outstanding_responses() == 0
    saw_cleared = False
    for query in rng.sample(issued, min(3, len(issued))):
        probe_rob = _rob_offset(query.rob, -rng.randint(1, 20))
        receipt = await env.issue_query(
            _probe(wb, query.paddr, probe_rob),
            lane=rng.randrange(3),
            ld_wb_ptr=wb,
        )
        assert receipt.fired and not receipt.allocated
        response = await env.receive_response(receipt)
        assert response.valid == 1 and response.nuke == 0
        saw_cleared = True
    assert saw_cleared

    fresh_paddr = _random_paddr(rng)
    fresh_rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
    fresh_lq = _lq_offset(wb, rng.randint(1, 10))
    fresh = await env.issue_query(
        _query(fresh_lq, fresh_paddr, fresh_rob, data_valid=1, nc=1),
        lane=rng.randrange(3),
        ld_wb_ptr=wb,
    )
    assert fresh.fired and fresh.allocated
    await _wait_response(env, fresh, nuke=0)
    positive = await env.issue_query(
        _probe(wb, fresh_paddr, _rob_offset(fresh_rob, -rng.randint(1, 20))),
        lane=rng.randrange(3),
        ld_wb_ptr=wb,
    )
    assert positive.fired and not positive.allocated
    await _wait_response(env, positive, nuke=1)

    for _ in range(rng.randint(2, 5)):
        snap = await env.step(env.idle_cycle())
        assert snap.outputs.resp_valid == (0, 0, 0)
        assert snap.outputs.lq_full == 0
        saw_idle_zero = True
    assert saw_idle_zero
    await _finish(env)


@pytest.mark.scenario(
    "S-ALLOC-NEED",
    "S-ALLOC-READY",
    "S-ALLOC-WRITE",
    "S-AGE-LQ",
    "S-AGE-ROB",
)
async def test_random_multi_lane_alloc_and_pointer_wrap(env, requested_seed):
    """Random three-lane allocation with LQ/ROB ring wrap, redirect and hash variants."""
    rng = random.Random(requested_seed)
    await env.reset(assert_cycles=2, warmup_cycles=4)
    wb = LqPtr(0, 106)
    base_rob = RobPtr(0, 136, 0)
    records = []
    saw_wrap = False
    saw_need = False
    saw_non_need = False
    for _ in range(28):
        new_wb = _advance_lq(wb, rng.choice((0, 1, 1, 2, 3)))
        if new_wb.flag != wb.flag or new_wb.value < wb.value:
            saw_wrap = True
        base_rob = _advance_rob(base_rob, rng.randint(0, 2))
        redirect = None
        if rng.random() < 0.15:
            target = _rob_offset(base_rob, rng.randint(-4, 4), rng.randint(0, 1))
            redirect = Redirect(level=rng.randint(0, 1), rob=target)
        queries = []
        for _lane in range(3):
            if rng.random() >= 0.7:
                queries.append(None)
                continue
            if rng.random() < 0.6:
                lq = _lq_offset(new_wb, rng.randint(1, 10))
            else:
                lq = _lq_offset(new_wb, -rng.randint(0, 4))
            rob = _rob_offset(base_rob, rng.randint(-8, 10), rng.randint(0, 1))
            paddr = _random_paddr(rng)
            if records and rng.random() < 0.35:
                rec = rng.choice(records)
                variant = rng.randrange(4)
                if variant == 0:
                    paddr = rec["paddr"]
                elif variant == 1:
                    paddr = rec["paddr"] ^ rng.randrange(0, 64)
                elif variant == 2:
                    paddr = _collision_paddr(rec["paddr"], rng)
                else:
                    paddr = rec["paddr"] ^ (1 << rng.randrange(6, 48))
            queries.append(
                _query(
                    lq,
                    paddr,
                    rob,
                    data_valid=rng.randint(0, 1),
                    nc=rng.randint(0, 1),
                )
            )
        queries = tuple(queries)
        capacity = env.model.free_count
        expected_ready = _compact_ready(queries, new_wb, redirect, capacity)
        snapshot = await env.step(
            CycleInputs(queries=queries, redirect=redirect, ld_wb_ptr=new_wb)
        )
        assert snapshot.outputs.req_ready == expected_ready
        for lane, query in enumerate(queries):
            if query is None:
                continue
            need = _need_lane(query, new_wb, redirect)
            if need:
                saw_need = True
            else:
                saw_non_need = True
            if need and expected_ready[lane]:
                records.append(
                    {"rob": query.rob, "paddr": query.paddr, "lq": query.lq}
                )
        if len(records) > 24:
            records = records[-24:]
        wb = new_wb
    assert saw_wrap and saw_need and saw_non_need and records

    for _ in range(4):
        rec = rng.choice(records)
        probe_rob = _rob_offset(rec["rob"], -rng.randint(1, 20))
        probe_paddr = rec["paddr"] if rng.random() < 0.6 else _random_paddr(rng)
        receipt = await env.issue_query(
            _probe(wb, probe_paddr, probe_rob),
            lane=rng.randrange(3),
            ld_wb_ptr=wb,
        )
        assert receipt.fired and not receipt.allocated
        response = await env.receive_response(receipt)
        assert response.valid == 1
    await _finish(env)


@pytest.mark.scenario("S-HASH-ENCODE", "S-HASH-COLLISION", "S-NUKE-MATCH")
async def test_random_hash_collision_and_nuke_match(env, requested_seed):
    """Random address/age/released probes with explicit independent nuke expectation."""
    rng = random.Random(requested_seed)
    saw_positive = False
    saw_negative = False
    for trial in range(8):
        await env.reset(assert_cycles=2, warmup_cycles=4)
        wb = LqPtr(0, 0)
        base = _random_paddr(rng)
        record_rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
        record_lq = _lq_offset(wb, rng.randint(1, 12))
        record = await env.issue_query(
            _query(
                record_lq,
                base,
                record_rob,
                data_valid=rng.randint(0, 1),
                nc=1,
            ),
            lane=rng.randrange(3),
            ld_wb_ptr=wb,
        )
        assert record.fired and record.allocated
        await _wait_response(env, record, nuke=0)

        variants = []
        variants.append(("same_line", base ^ rng.randrange(0, 64), record_rob))
        collision = _collision_paddr(base, rng)
        assert partial_paddr_hash(collision) == partial_paddr_hash(base)
        assert cacheline(collision) != cacheline(base)
        variants.append(("collision", collision, record_rob))
        variants.append(("high_flip", base ^ (1 << rng.randrange(6, 48)), record_rob))
        variants.append(("different_hash", _random_paddr(rng), record_rob))
        variants.append(("same_age", base, record_rob))
        variants.append(("younger", base, _rob_offset(record_rob, rng.randint(1, 12))))
        variants.append(("older", base, _rob_offset(record_rob, -rng.randint(1, 25))))
        rng.shuffle(variants)
        for name, paddr, probe_rob in variants:
            expected = int(
                partial_paddr_hash(paddr) == partial_paddr_hash(base)
                and rob_is_after_slot(record_rob, probe_rob)
            )
            receipt = await env.issue_query(
                _probe(wb, paddr, probe_rob),
                lane=rng.randrange(3),
                ld_wb_ptr=wb,
            )
            assert receipt.fired and not receipt.allocated, name
            response = await env.receive_response(receipt)
            assert response.valid == 1
            assert response.nuke == expected, (trial, name, expected, response.nuke)
            if expected:
                saw_positive = True
            else:
                saw_negative = True
            idle = await env.step(env.idle_cycle())
            assert idle.outputs.resp_valid == (0, 0, 0)
    assert saw_positive and saw_negative
    await _finish(env)


@pytest.mark.scenario("S-RELEASE-EXISTING")
async def test_random_release_existing_and_probe_timing(env, requested_seed):
    """Random release addresses and N/N+1/N+2 probe timing with sticky re-probe."""
    rng = random.Random(requested_seed)
    saw_mark = False
    saw_no_mark = False
    for trial in range(8):
        await env.reset(assert_cycles=2, warmup_cycles=4)
        wb = LqPtr(0, 0)
        base = _random_paddr(rng)
        record_rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
        record_lq = _lq_offset(wb, rng.randint(1, 12))
        record = await env.issue_query(
            _query(record_lq, base, record_rob, data_valid=1, nc=0),
            lane=rng.randrange(3),
            ld_wb_ptr=wb,
        )
        assert record.fired and record.allocated
        await _wait_response(env, record, nuke=0)
        probe_rob = _rob_offset(record_rob, -rng.randint(1, 20))
        before = await env.issue_query(
            _probe(wb, base, probe_rob),
            lane=rng.randrange(3),
            ld_wb_ptr=wb,
        )
        await _wait_response(env, before, nuke=0)

        pick = rng.randrange(4)
        if pick == 0:
            release_paddr = base
        elif pick == 1:
            release_paddr = base ^ rng.randrange(0, 64)
        elif pick == 2:
            release_paddr = _collision_paddr(base, rng)
        else:
            release_paddr = _random_paddr(rng)
        match_hash = int(
            partial_paddr_hash(release_paddr) == partial_paddr_hash(base)
        )
        await env.step(CycleInputs(release=Release(release_paddr), ld_wb_ptr=wb))
        probe_n1 = await env.issue_query(
            _probe(wb, base, probe_rob),
            lane=rng.randrange(3),
            ld_wb_ptr=wb,
        )
        probe_n2 = await env.issue_query(
            _probe(wb, base, probe_rob),
            lane=rng.randrange(3),
            ld_wb_ptr=wb,
        )
        resp_n1 = await env.receive_response(probe_n1)
        resp_n2 = await env.receive_response(probe_n2)
        assert resp_n1.valid == 1 and resp_n1.nuke == 0, trial
        assert resp_n2.valid == 1 and resp_n2.nuke == match_hash, (
            trial,
            match_hash,
            resp_n2.nuke,
        )
        later = await env.issue_query(
            _probe(wb, base, probe_rob),
            lane=rng.randrange(3),
            ld_wb_ptr=wb,
        )
        resp_later = await env.receive_response(later)
        assert resp_later.valid == 1 and resp_later.nuke == match_hash
        if match_hash:
            saw_mark = True
        else:
            saw_no_mark = True
    assert saw_mark and saw_no_mark
    await _finish(env)


@pytest.mark.scenario(
    "S-DRAIN-LDWBP",
    "S-DRAIN-REDIRECT",
    "S-DRAIN-REUSE",
    "S-REVOKE-HIST",
    "S-REVOKE-NOOP",
)
async def test_random_drain_redirect_reuse_revoke(env, requested_seed):
    """Random drain/redirect/reuse/revoke combinations with independent probe expectations."""
    rng = random.Random(requested_seed)

    # Block 1: random ldWbPtr advance with same-cycle probe and post-edge probes.
    await env.reset(assert_cycles=2, warmup_cycles=4)
    wb = LqPtr(0, 0)
    records = []
    seen_hashes: set[int] = set()
    for lane in range(3):
        lq = _lq_offset(wb, rng.randint(1, 8))
        rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
        paddr = _fresh_paddr(rng, seen_hashes)
        receipt = await env.issue_query(
            _query(lq, paddr, rob, data_valid=1, nc=1),
            lane=lane,
            ld_wb_ptr=wb,
        )
        assert receipt.fired and receipt.allocated
        await _wait_response(env, receipt, nuke=0)
        records.append({"rob": rob, "paddr": paddr, "lq": lq})
    new_wb = _advance_lq(wb, rng.choice([rec["lq"].value for rec in records]))
    same_cycle_probe = _probe(
        new_wb,
        records[0]["paddr"],
        _rob_offset(records[0]["rob"], -rng.randint(1, 15)),
    )
    snap = await env.step(
        CycleInputs(queries=(same_cycle_probe, None, None), ld_wb_ptr=new_wb)
    )
    assert snap.outputs.req_ready == (1, 1, 1)
    resp = await env.step(env.idle_cycle())
    assert resp.outputs.resp_valid[0] == 1 and resp.outputs.resp_nuke[0] == 1
    wb = new_wb
    saw_drained = False
    for rec in records:
        expected_live = is_after_lq(rec["lq"], wb)
        if not expected_live:
            saw_drained = True
        probe = _probe(
            wb, rec["paddr"], _rob_offset(rec["rob"], -rng.randint(1, 15))
        )
        receipt = await env.issue_query(probe, lane=rng.randrange(3), ld_wb_ptr=wb)
        response = await env.receive_response(receipt)
        assert response.valid == 1
        assert response.nuke == (1 if expected_live else 0), (rec, wb, expected_live)
    assert saw_drained

    # Block 2: random redirect target with blocked same-ROB query and post-edge probes.
    await env.reset(assert_cycles=2, warmup_cycles=4)
    wb = LqPtr(0, 0)
    records = []
    seen_hashes = set()
    base_rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), 0)
    for lane in range(4):
        lq = _lq_offset(wb, rng.randint(1, 10))
        rob = _rob_offset(base_rob, lane * 3, rng.randint(0, 1))
        paddr = _fresh_paddr(rng, seen_hashes)
        receipt = await env.issue_query(
            _query(lq, paddr, rob, data_valid=1, nc=1),
            lane=lane % 3,
            ld_wb_ptr=wb,
        )
        assert receipt.fired and receipt.allocated
        await _wait_response(env, receipt, nuke=0)
        records.append({"rob": rob, "paddr": paddr, "lq": lq})
    target_rec = rng.choice(records)
    redirect = Redirect(level=1, rob=target_rec["rob"])
    blocked_lq = _lq_offset(wb, rng.randint(1, 10))
    blocked_query = _query(
        blocked_lq,
        target_rec["paddr"],
        target_rec["rob"],
        data_valid=1,
        nc=1,
    )
    snap = await env.step(
        CycleInputs(
            queries=(blocked_query, None, None),
            redirect=redirect,
            ld_wb_ptr=wb,
        )
    )
    assert snap.outputs.req_ready == (1, 1, 1)
    resp = await env.step(env.idle_cycle())
    assert resp.outputs.resp_valid == (1, 0, 0)
    assert resp.outputs.resp_nuke[0] == 0
    for rec in records:
        flushed = rob_need_flush(rec["rob"], redirect)
        probe = _probe(
            wb, rec["paddr"], _rob_offset(rec["rob"], -rng.randint(1, 15))
        )
        receipt = await env.issue_query(probe, lane=rng.randrange(3), ld_wb_ptr=wb)
        response = await env.receive_response(receipt)
        assert response.valid == 1
        assert response.nuke == (0 if flushed else 1), (rec, redirect, flushed)
    blocked_probe = await env.issue_query(
        _probe(
            wb,
            blocked_query.paddr,
            _rob_offset(target_rec["rob"], -rng.randint(1, 15)),
        ),
        lane=rng.randrange(3),
        ld_wb_ptr=wb,
    )
    blocked_resp = await env.receive_response(blocked_probe)
    assert blocked_resp.valid == 1 and blocked_resp.nuke == 0

    # Block 3: drain prefix, allocate past the initial window, reuse slots.
    await env.reset(assert_cycles=2, warmup_cycles=4)
    wb = LqPtr(0, 0)
    first_batch = []
    seen_hashes = set()
    for cycle in range(2):
        queries = []
        for lane in range(3):
            lq = _lq_offset(wb, cycle * 3 + lane + 1)
            rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
            paddr = _fresh_paddr(rng, seen_hashes)
            queries.append(_query(lq, paddr, rob, data_valid=1, nc=1))
        snap = await env.step(CycleInputs(queries=tuple(queries), ld_wb_ptr=wb))
        assert snap.outputs.req_ready == (1, 1, 1)
        first_batch.extend(queries)
    await _settle_pending(env)
    drained_count = rng.randint(1, 3)
    wb = _advance_lq(wb, drained_count)
    await env.step(CycleInputs(ld_wb_ptr=wb))
    new_records = []
    for index in range(4):
        lq = LqPtr(0, drained_count + 1 + index)
        rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
        paddr = _fresh_paddr(rng, seen_hashes)
        nc = 1 if index < 3 else 0
        data_valid = 1
        receipt = await env.issue_query(
            _query(lq, paddr, rob, data_valid=data_valid, nc=nc),
            lane=rng.randrange(3),
            ld_wb_ptr=wb,
        )
        assert receipt.fired and receipt.allocated, index
        await _wait_response(env, receipt, nuke=0)
        new_records.append(
            {"rob": rob, "paddr": paddr, "lq": lq, "nc": nc, "data_valid": data_valid}
        )
    for rec in first_batch:
        expected_live = is_after_lq(rec.lq, wb)
        probe = _probe(
            wb, rec.paddr, _rob_offset(rec.rob, -rng.randint(1, 15))
        )
        receipt = await env.issue_query(probe, lane=rng.randrange(3), ld_wb_ptr=wb)
        response = await env.receive_response(receipt)
        assert response.valid == 1
        assert response.nuke == (1 if expected_live else 0)
    for rec in new_records:
        expected_nuke = 1 if rec["nc"] else 0
        probe = _probe(
            wb, rec["paddr"], _rob_offset(rec["rob"], -rng.randint(1, 15))
        )
        receipt = await env.issue_query(probe, lane=rng.randrange(3), ld_wb_ptr=wb)
        response = await env.receive_response(receipt)
        assert response.valid == 1
        assert response.nuke == expected_nuke

    # Block 4: random 1/2-cycle revoke plus invalid/duplicate revoke no-ops.
    await env.reset(assert_cycles=2, warmup_cycles=4)
    wb = LqPtr(0, 0)
    control_rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
    seen_hashes = set()
    control_paddr = _fresh_paddr(rng, seen_hashes)
    control = await env.issue_query(
        _query(
            _lq_offset(wb, rng.randint(1, 8)),
            control_paddr,
            control_rob,
            data_valid=1,
            nc=1,
        ),
        lane=rng.randrange(3),
        ld_wb_ptr=wb,
    )
    assert control.fired and control.allocated
    await _wait_response(env, control, nuke=0)
    for trial in range(4):
        lane = rng.randrange(3)
        lq = _lq_offset(wb, rng.randint(1, 10))
        rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
        paddr = _fresh_paddr(rng, seen_hashes)
        receipt = await env.issue_query(
            _query(lq, paddr, rob, data_valid=1, nc=1),
            lane=lane,
            ld_wb_ptr=wb,
        )
        assert receipt.fired and receipt.allocated
        if rng.random() < 0.5:
            flags = [0, 0, 0]
            flags[lane] = 1
            if rng.random() < 0.4:
                flags[(lane + 1) % 3] = 1
            revoke_snap = await env.step(
                CycleInputs(revoke_last=tuple(flags), ld_wb_ptr=wb)
            )
            assert revoke_snap.outputs.resp_valid[lane] == 1
            dup_flags = [0, 0, 0]
            dup_flags[lane] = 1
            await env.step(
                CycleInputs(revoke_last_last=tuple(dup_flags), ld_wb_ptr=wb)
            )
        else:
            idle_snap = await env.step(env.idle_cycle())
            assert idle_snap.outputs.resp_valid[lane] == 1
            flags = [0, 0, 0]
            flags[lane] = 1
            await env.step(
                CycleInputs(revoke_last_last=tuple(flags), ld_wb_ptr=wb)
            )
        await env.step(env.idle_cycle())
        probe = await env.issue_query(
            _probe(wb, paddr, _rob_offset(rob, -rng.randint(1, 15))),
            lane=rng.randrange(3),
            ld_wb_ptr=wb,
        )
        response = await env.receive_response(probe)
        assert response.valid == 1 and response.nuke == 0, trial
    control_probe = await env.issue_query(
        _probe(
            wb,
            control_paddr,
            _rob_offset(control_rob, -rng.randint(1, 15)),
        ),
        lane=rng.randrange(3),
        ld_wb_ptr=wb,
    )
    control_resp = await env.receive_response(control_probe)
    assert control_resp.valid == 1 and control_resp.nuke == 1
    await _finish(env)


@pytest.mark.scenario("S-CAP-LQFULL", "S-CAP-READY")
async def test_random_capacity_boundary_and_recycle(env, requested_seed):
    """Random multi-lane fill to lqFull threshold, nack at full and recycle recovery."""
    rng = random.Random(requested_seed)
    await env.reset(assert_cycles=2, warmup_cycles=4)
    wb = LqPtr(0, 0)
    allocated = 0
    next_lq_value = 1
    saw_full_zero = False
    saw_full_one = False
    saw_ready_zero = False
    saw_separation = False
    cycles = 0
    while allocated < 96 and cycles < 60:
        queries = []
        for lane in range(3):
            if rng.random() < 0.85 or allocated < 90:
                value = 1 + ((next_lq_value - 1) % 119)
                next_lq_value += 1
                lq = LqPtr(0, value)
                rob = RobPtr(
                    rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1)
                )
                paddr = _random_paddr(rng)
                queries.append(
                    _query(
                        lq,
                        paddr,
                        rob,
                        data_valid=rng.randint(0, 1),
                        nc=rng.randint(0, 1),
                    )
                )
            else:
                queries.append(None)
        queries = tuple(queries)
        capacity = env.model.free_count
        expected_ready = _compact_ready(queries, wb, None, capacity)
        snapshot = await env.step(CycleInputs(queries=queries, ld_wb_ptr=wb))
        assert snapshot.outputs.req_ready == expected_ready
        assert snapshot.outputs.lq_full == (1 if allocated >= 91 else 0)
        if snapshot.outputs.lq_full:
            saw_full_one = True
            if any(ready == 1 for ready in snapshot.outputs.req_ready):
                saw_separation = True
        else:
            saw_full_zero = True
        if any(ready == 0 for ready in snapshot.outputs.req_ready):
            saw_ready_zero = True
        allocated += sum(
            1
            for lane, query in enumerate(queries)
            if query is not None
            and expected_ready[lane]
            and _need_lane(query, wb, None)
        )
        cycles += 1
    assert allocated == 96

    full_queries = tuple(
        _query(
            _lq_offset(wb, 1 + rng.randint(0, 20)),
            _random_paddr(rng),
            RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1)),
            data_valid=1,
            nc=1,
        )
        for _ in range(3)
    )
    capacity = env.model.free_count
    expected_ready = _compact_ready(full_queries, wb, None, capacity)
    full_snap = await env.step(
        CycleInputs(queries=full_queries, ld_wb_ptr=wb)
    )
    assert full_snap.outputs.req_ready == expected_ready
    assert full_snap.outputs.lq_full == 1
    if capacity == 0:
        assert expected_ready == (0, 0, 0)
        saw_ready_zero = True

    # Drain a random prefix and run random multi-lane queries through recycle.
    new_wb = _advance_lq(wb, rng.randint(1, 30))
    await env.step(CycleInputs(ld_wb_ptr=new_wb))
    wb = new_wb
    saw_recycle_ready = False
    saw_full_zero_after_drain = False
    for _ in range(10):
        queries = []
        for lane in range(3):
            if rng.random() < 0.7:
                lq = _lq_offset(wb, rng.randint(1, 20))
                rob = RobPtr(
                    rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1)
                )
                paddr = _random_paddr(rng)
                queries.append(
                    _query(
                        lq,
                        paddr,
                        rob,
                        data_valid=rng.randint(0, 1),
                        nc=rng.randint(0, 1),
                    )
                )
            else:
                queries.append(None)
        queries = tuple(queries)
        redirect = None
        if rng.random() < 0.25 and any(q is not None for q in queries):
            chosen = rng.choice([q for q in queries if q is not None])
            redirect = Redirect(level=1, rob=chosen.rob)
        capacity = env.model.free_count
        expected_ready = _compact_ready(queries, wb, redirect, capacity)
        snapshot = await env.step(
            CycleInputs(
                queries=queries,
                redirect=redirect,
                ld_wb_ptr=wb,
            )
        )
        assert snapshot.outputs.req_ready == expected_ready
        if any(ready == 1 for ready in snapshot.outputs.req_ready):
            saw_recycle_ready = True
        if snapshot.outputs.lq_full == 0:
            saw_full_zero_after_drain = True
    assert saw_full_zero and saw_full_one and saw_ready_zero
    assert saw_separation and saw_recycle_ready and saw_full_zero_after_drain
    await _finish(env)


@pytest.mark.scenario("S-RACE-SAMECYCLE", "S-RACE-REUSE")
async def test_random_same_cycle_race_and_reuse_generation(env, requested_seed):
    """Random same-cycle allocation/query/release/drain/redirect/revoke and reuse init."""
    rng = random.Random(requested_seed)
    await env.reset(assert_cycles=2, warmup_cycles=4)
    wb = LqPtr(0, 0)
    records = []
    for index in range(6):
        lq = _lq_offset(wb, 1 + index)
        rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
        paddr = _random_paddr(rng)
        receipt = await env.issue_query(
            _query(lq, paddr, rob, data_valid=1, nc=1),
            lane=index % 3,
            ld_wb_ptr=wb,
        )
        assert receipt.fired and receipt.allocated
        await _wait_response(env, receipt, nuke=0)
        records.append({"rob": rob, "paddr": paddr, "lq": lq})
    saw_race = False
    for cycle in range(8):
        new_wb = _advance_lq(wb, rng.randint(0, 4))
        redirect = None
        if cycle == 0 or rng.random() < 0.6:
            target = rng.choice(records)["rob"]
            redirect = Redirect(level=rng.randint(0, 1), rob=target)
        release = None
        if cycle == 0 or rng.random() < 0.6:
            source = rng.choice(records)["paddr"]
            choice = rng.randrange(3)
            if choice == 0:
                release_paddr = source
            elif choice == 1:
                release_paddr = source ^ rng.randrange(0, 64)
            else:
                release_paddr = _collision_paddr(source, rng)
            release = Release(release_paddr)
        if cycle == 0:
            revoke_last = (1, 0, 0)
            revoke_last_last = (0, 0, 0)
        else:
            revoke_last = tuple(
                rng.randint(0, 1) if rng.random() < 0.3 else 0 for _ in range(3)
            )
            revoke_last_last = tuple(
                rng.randint(0, 1) if rng.random() < 0.2 else 0 for _ in range(3)
            )
        queries = []
        for _lane in range(3):
            if cycle == 0 or rng.random() < 0.7:
                if rng.random() < 0.5 and records:
                    rec = rng.choice(records)
                    rob = _rob_offset(rec["rob"], -rng.randint(1, 15))
                    paddr = rec["paddr"]
                    lq = new_wb
                else:
                    lq = _lq_offset(new_wb, rng.randint(1, 12))
                    rob = RobPtr(
                        rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1)
                    )
                    paddr = _random_paddr(rng)
                queries.append(
                    _query(
                        lq,
                        paddr,
                        rob,
                        data_valid=rng.randint(0, 1),
                        nc=rng.randint(0, 1),
                    )
                )
            else:
                queries.append(None)
        queries = tuple(queries)
        capacity = env.model.free_count
        expected_ready = _compact_ready(queries, new_wb, redirect, capacity)
        snapshot = await env.step(
            CycleInputs(
                queries=queries,
                revoke_last=revoke_last,
                revoke_last_last=revoke_last_last,
                redirect=redirect,
                release=release,
                ld_wb_ptr=new_wb,
            )
        )
        assert snapshot.outputs.req_ready == expected_ready
        expected_valid = tuple(1 if query is not None else 0 for query in queries)
        response = await env.step(env.idle_cycle())
        assert response.outputs.resp_valid == expected_valid
        if (
            redirect is not None
            and release is not None
            and any(revoke_last)
            and any(query is not None for query in queries)
        ):
            saw_race = True
        wb = new_wb
        if rng.random() < 0.4:
            lq = _lq_offset(wb, rng.randint(1, 12))
            rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
            paddr = _random_paddr(rng)
            receipt = await env.issue_query(
                _query(lq, paddr, rob, data_valid=1, nc=1),
                lane=rng.randrange(3),
                ld_wb_ptr=wb,
            )
            if receipt.allocated:
                records.append({"rob": rob, "paddr": paddr, "lq": lq})
            await env.receive_response(receipt)
    assert saw_race

    # Reuse generation: stale release pipeline must not contaminate the reused slot.
    await env.reset(assert_cycles=2, warmup_cycles=4)
    wb = LqPtr(0, 0)
    first = []
    seen_hashes = set()
    for index in range(6):
        lq = _lq_offset(wb, 1 + index)
        rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
        paddr = _fresh_paddr(rng, seen_hashes)
        receipt = await env.issue_query(
            _query(lq, paddr, rob, data_valid=1, nc=1),
            lane=index % 3,
            ld_wb_ptr=wb,
        )
        assert receipt.fired and receipt.allocated
        await _wait_response(env, receipt, nuke=0)
        first.append({"rob": rob, "paddr": paddr, "lq": lq})
    drained_count = rng.randint(1, 3)
    wb = _advance_lq(wb, drained_count)
    await env.step(CycleInputs(ld_wb_ptr=wb))
    await env.step(env.idle_cycle())
    stale_paddr = _fresh_paddr(rng, seen_hashes)
    await env.step(CycleInputs(release=Release(stale_paddr), ld_wb_ptr=wb))
    await env.step(CycleInputs(ld_wb_ptr=wb))
    reuse_lq = _lq_offset(wb, rng.randint(1, 8))
    reuse_rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
    current_release = _random_paddr(rng)
    if partial_paddr_hash(current_release) == partial_paddr_hash(stale_paddr):
        current_release ^= 1 << 6
    reuse = await env.issue_query(
        _query(reuse_lq, stale_paddr, reuse_rob, data_valid=1, nc=0),
        lane=rng.randrange(3),
        ld_wb_ptr=wb,
        release=Release(current_release),
    )
    assert reuse.fired and reuse.allocated
    await _wait_response(env, reuse, nuke=0)
    probe = await env.issue_query(
        _probe(wb, stale_paddr, _rob_offset(reuse_rob, -rng.randint(1, 15))),
        lane=rng.randrange(3),
        ld_wb_ptr=wb,
    )
    resp = await env.receive_response(probe)
    assert resp.valid == 1 and resp.nuke == 0
    old_rec = first[0]
    old_probe = await env.issue_query(
        _probe(wb, old_rec["paddr"], _rob_offset(old_rec["rob"], -rng.randint(1, 15))),
        lane=rng.randrange(3),
        ld_wb_ptr=wb,
    )
    old_resp = await env.receive_response(old_probe)
    assert old_resp.valid == 1 and old_resp.nuke == 0
    retained = first[-1]
    retained_probe = await env.issue_query(
        _probe(
            wb,
            retained["paddr"],
            _rob_offset(retained["rob"], -rng.randint(1, 15)),
        ),
        lane=rng.randrange(3),
        ld_wb_ptr=wb,
    )
    retained_resp = await env.receive_response(retained_probe)
    assert retained_resp.valid == 1 and retained_resp.nuke == 1
    await _finish(env)


@pytest.mark.scenario("S-PERF-0", "S-PERF-1", "S-NUKE-RESP")
async def test_random_perf_events_and_response_delay(env, requested_seed):
    """Random 0..3 lane traffic with perf0/perf1 high-bit checks and response delay."""
    rng = random.Random(requested_seed)
    await env.reset(assert_cycles=2, warmup_cycles=4)
    wb = LqPtr(0, 0)
    records = []
    for index in range(4):
        lq = _lq_offset(wb, 1 + index)
        rob = RobPtr(rng.randint(0, 1), rng.randint(0, 159), rng.randint(0, 1))
        paddr = _random_paddr(rng)
        receipt = await env.issue_query(
            _query(lq, paddr, rob, data_valid=1, nc=1),
            lane=index % 3,
            ld_wb_ptr=wb,
        )
        assert receipt.fired and receipt.allocated
        await _wait_response(env, receipt, nuke=0)
        records.append({"rob": rob, "paddr": paddr, "lq": lq})
    prev_valid = (0, 0, 0)
    perf0_values = set()
    perf1_values = set()
    for cycle in range(24):
        redirect = None
        queries = [None, None, None]
        if cycle == 0:
            for lane in range(3):
                rec = records[lane % len(records)]
                queries[lane] = _probe(
                    wb,
                    rec["paddr"],
                    _rob_offset(rec["rob"], -rng.randint(1, 15)),
                )
        elif cycle == 5:
            pass
        else:
            for lane in range(3):
                if rng.random() < 0.65:
                    mode = rng.randrange(3)
                    if mode == 0:
                        rec = rng.choice(records)
                        rob = _rob_offset(rec["rob"], -rng.randint(1, 15))
                        paddr = rec["paddr"]
                        lq = wb
                    elif mode == 1:
                        rob = RobPtr(
                            rng.randint(0, 1),
                            rng.randint(0, 159),
                            rng.randint(0, 1),
                        )
                        paddr = _random_paddr(rng)
                        lq = wb
                    else:
                        lq = _lq_offset(wb, rng.randint(1, 12))
                        rob = RobPtr(
                            rng.randint(0, 1),
                            rng.randint(0, 159),
                            rng.randint(0, 1),
                        )
                        paddr = _random_paddr(rng)
                    queries[lane] = _query(
                        lq,
                        paddr,
                        rob,
                        data_valid=rng.randint(0, 1),
                        nc=rng.randint(0, 1),
                    )
            if rng.random() < 0.25:
                active = [q for q in queries if q is not None]
                if active:
                    redirect = Redirect(level=1, rob=rng.choice(active).rob)
        queries = tuple(queries)
        snapshot = await env.step(
            CycleInputs(queries=queries, redirect=redirect, ld_wb_ptr=wb)
        )
        assert snapshot.outputs.resp_valid == prev_valid
        assert (snapshot.outputs.perf0 & 0x3C) == 0
        assert (snapshot.outputs.perf1 & 0x3C) == 0
        perf0_values.add(snapshot.outputs.perf0)
        perf1_values.add(snapshot.outputs.perf1)
        prev_valid = tuple(1 if query is not None else 0 for query in queries)
    assert 0 in perf0_values and any(v > 0 for v in perf0_values)
    assert 0 in perf1_values and any(v > 0 for v in perf1_values)
    await _finish(env)
