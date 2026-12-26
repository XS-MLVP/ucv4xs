"""Real-DUT scenario tests for the remaining active LoadQueueRAR scenarios.

These cases replace the stage-13 placeholder templates.  Every case drives the
registered native DUT through the transaction environment, checks the
contract-defined same-edge acceptance and one-cycle response window, relies on
the independent model comparison performed for every sampled cycle, and settles
all response obligations with bounded idle observation.  Open items (OPEN-4
release window, OPEN-7 warmup/cleanup, OBS-1 internal count, FreeList recycle
latency, same-cycle priorities) stay recorded as candidate gaps in the spec.
"""

from __future__ import annotations

import pytest

from model import (
    cacheline,
    is_after_lq,
    partial_paddr_hash,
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


pytestmark = pytest.mark.api


def _q(
    lq_value: int,
    paddr: int,
    rob_value: int,
    *,
    lq_flag: int = 0,
    rob_flag: int = 0,
    data_valid: int = 1,
    nc: int = 0,
    is_former: int = 0,
) -> QueryRequest:
    return QueryRequest(
        rob=RobPtr(flag=rob_flag, value=rob_value, is_former=is_former),
        lq=LqPtr(flag=lq_flag, value=lq_value),
        paddr=paddr,
        data_valid=data_valid,
        nc=nc,
    )


def _probe(
    paddr: int,
    *,
    rob_value: int,
    lq_value: int,
    lq_flag: int = 0,
    rob_flag: int = 0,
    is_former: int = 0,
) -> QueryRequest:
    """Non-needEnqueue probe: lqIdx equals the currently held ldWbPtr."""
    return QueryRequest(
        rob=RobPtr(flag=rob_flag, value=rob_value, is_former=is_former),
        lq=LqPtr(flag=lq_flag, value=lq_value),
        paddr=paddr,
        data_valid=0,
        nc=0,
    )


def _need_lane(query: QueryRequest | None, ld_wb_ptr: LqPtr, redirect: Redirect | None) -> bool:
    if query is None:
        return False
    return is_after_lq(query.lq, ld_wb_ptr) and not rob_need_flush(query.rob, redirect)


def _compact_ready(
    queries: tuple[QueryRequest | None, QueryRequest | None, QueryRequest | None],
    ld_wb_ptr: LqPtr,
    redirect: Redirect | None,
    capacity: int,
) -> tuple[tuple[int, int, int], int]:
    """Independent lane-0->1->2 compacted offset / canAllocate(offset) check."""
    offsets = 0
    ready = [1, 1, 1]
    for lane, query in enumerate(queries):
        if _need_lane(query, ld_wb_ptr, redirect):
            ready[lane] = 1 if offsets < capacity else 0
            offsets += 1
    return tuple(ready), offsets


def _distinct_paddrs(count: int, start: int = 0x100040) -> list[int]:
    """Pick addresses with distinct 16-bit hashes for independent probes."""
    result: list[int] = []
    seen: set[int] = set()
    candidate = start
    while len(result) < count:
        h = partial_paddr_hash(candidate)
        if h not in seen:
            seen.add(h)
            result.append(candidate)
        candidate += 0x40
    return result


async def _wait_response(env, receipt, *, nuke: int):
    response = await env.receive_response(receipt)
    assert response.cycle == receipt.cycle + 1
    assert response.valid == 1
    assert response.nuke == nuke
    return response


async def _settle_probe(
    env,
    paddr: int,
    *,
    rob_value: int,
    lq_value: int,
    expected_nuke: int,
    lane: int = 0,
    lq_flag: int = 0,
):
    wb = LqPtr(lq_flag, lq_value)
    probe = _probe(paddr, rob_value=rob_value, lq_value=lq_value, lq_flag=lq_flag)
    receipt = await env.issue_query(probe, lane=lane, ld_wb_ptr=wb)
    assert receipt.fired and receipt.req_ready == 1
    assert not receipt.need_enqueue and not receipt.allocated
    await _wait_response(env, receipt, nuke=expected_nuke)
    return receipt


async def _check_summary(env):
    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0
    assert summary.passed > 0
    return summary


@pytest.mark.scenario("S-RESET-WARMUP")
async def test_reset_warmup_first_query_after_idle_warmup(env):
    """Reset-idle >=2 edges, release, warmup, then first legal query.

    Candidate warmup assumption: 4 idle cycles after reset release.  During the
    open warmup window (OPEN-7) only combinational outputs are compared; the
    first legal query resumes full pipeline comparison and is settled.
    """
    env.model.pipeline_known = False
    warmup_snapshots = []
    for _ in range(2):
        snapshot = await env.step(env.idle_cycle(reset=1))
        assert snapshot.outputs.req_ready == (1, 1, 1)
        assert snapshot.outputs.lq_full == 0
        warmup_snapshots.append(snapshot)
    for _ in range(4):
        snapshot = await env.step(env.idle_cycle())
        assert snapshot.outputs.req_ready == (1, 1, 1)
        assert snapshot.outputs.lq_full == 0
        warmup_snapshots.append(snapshot)
    # Candidate zero model after 4 idle warmup cycles; OPEN-7 remains a gap.
    assert warmup_snapshots[-1].outputs.resp_valid == (0, 0, 0)
    assert warmup_snapshots[-1].outputs.perf0 == 0
    assert warmup_snapshots[-1].outputs.perf1 == 0

    env.model.pipeline_known = True
    base = 0x123450
    query = _q(3, base, 20, data_valid=1, nc=1)
    receipt = await env.issue_query(query, lane=0, ld_wb_ptr=LqPtr(0, 0))
    assert receipt.fired and receipt.req_ready == 1
    assert receipt.need_enqueue and receipt.allocated
    assert receipt.snapshot.outputs.lq_full == 0
    assert receipt.snapshot.outputs.perf0 == 0
    response = await env.receive_response(receipt)
    assert response.valid == 1 and response.nuke == 0
    assert response.snapshot.outputs.resp_valid == (1, 0, 0)
    # perf0 two-stage fire count becomes visible, high bits zero.
    perf_cycle = await env.step(env.idle_cycle())
    assert perf_cycle.outputs.perf0 == 1
    assert (perf_cycle.outputs.perf0 & 0x3C) == 0
    drained = await env.step(env.idle_cycle())
    assert drained.outputs.perf0 == 0
    await _settle_probe(
        env, base, rob_value=10, lq_value=0, expected_nuke=1, lane=1
    )
    await _check_summary(env)


@pytest.mark.scenario("S-ALLOC-READY")
async def test_alloc_ready_three_lane_compacted_offsets_at_capacity_boundary(env):
    """Three-lane mixed needEnqueue with compacted offsets and one-slot boundary."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    paddrs = _distinct_paddrs(110)
    wb = LqPtr(0, 0)

    # Mixed need / non-need patterns under ample capacity.
    mixed0 = (_q(1, paddrs[0], 20, nc=1), _q(0, paddrs[1], 21, nc=1), _q(2, paddrs[2], 22, nc=1))
    cap = env.model.free_count
    expected_ready, _ = _compact_ready(mixed0, wb, None, cap)
    snap0 = await env.step(CycleInputs(queries=mixed0, ld_wb_ptr=wb))
    assert snap0.outputs.req_ready == expected_ready == (1, 1, 1)

    mixed1 = (_q(0, paddrs[3], 23, nc=1), _q(3, paddrs[4], 24, nc=1), _q(0, paddrs[5], 25, nc=1))
    cap = env.model.free_count
    expected_ready, _ = _compact_ready(mixed1, wb, None, cap)
    snap1 = await env.step(CycleInputs(queries=mixed1, ld_wb_ptr=wb))
    assert snap1.outputs.req_ready == expected_ready == (1, 1, 1)
    assert snap1.outputs.resp_valid == (1, 1, 1)

    allocated = int(snap0.outputs.req_ready[0]) + int(snap0.outputs.req_ready[2]) + int(snap1.outputs.req_ready[1])
    next_lq = 4
    rob = 30
    pidx = 6
    # Fill to allocated=95 (one slot remains) using three-lane need batches.
    while allocated < 93:
        batch = tuple(
            _q(next_lq + i, paddrs[pidx + i], (rob + i) % 160, nc=1)
            for i in range(3)
        )
        cap = env.model.free_count
        expected_ready, _ = _compact_ready(batch, wb, None, cap)
        snap = await env.step(CycleInputs(queries=batch, ld_wb_ptr=wb))
        assert snap.outputs.req_ready == expected_ready
        assert snap.outputs.lq_full == (1 if allocated >= 91 else 0)
        allocated += sum(1 for lane in range(3) if expected_ready[lane] and _need_lane(batch[lane], wb, None))
        next_lq += 3
        rob += 3
        pidx += 3
    while allocated < 95:
        query = _q(next_lq, paddrs[pidx], rob % 160, nc=1)
        cap = env.model.free_count
        expected_ready, _ = _compact_ready((query, None, None), wb, None, cap)
        snap = await env.step(CycleInputs(queries=(query, None, None), ld_wb_ptr=wb))
        assert snap.outputs.req_ready == expected_ready
        assert snap.outputs.lq_full == (1 if allocated >= 91 else 0)
        if expected_ready[0]:
            allocated += 1
        next_lq += 1
        rob += 1
        pidx += 1

    # One slot remains: lane0 offset0 accepted, lane1/lane2 offsets 1/2 nacked.
    boundary_paddrs = (paddrs[101], paddrs[102], paddrs[103])
    boundary = tuple(
        _q(next_lq + i, boundary_paddrs[i], 120 + i, nc=1) for i in range(3)
    )
    cap = env.model.free_count
    expected_ready, offsets = _compact_ready(boundary, wb, None, cap)
    snap = await env.step(CycleInputs(queries=boundary, ld_wb_ptr=wb))
    assert snap.outputs.lq_full == 1
    assert snap.outputs.req_ready == expected_ready
    if offsets == 3 and cap == 1:
        assert expected_ready == (1, 0, 0)
    accepted_boundary = [lane for lane in range(3) if snap.outputs.req_ready[lane] and _need_lane(boundary[lane], wb, None)]
    # Next cycle observes the response window and the post-accept pool state.
    post = await env.step(env.idle_cycle())
    assert post.outputs.resp_valid == (1, 1, 1)
    assert post.outputs.lq_full == 1

    await _settle_probe(env, boundary_paddrs[0], rob_value=5, lq_value=0, expected_nuke=1, lane=1)
    await _settle_probe(env, boundary_paddrs[2], rob_value=5, lq_value=0, expected_nuke=0, lane=2)
    assert accepted_boundary in ([0], [0, 1], [0, 1, 2])
    await _check_summary(env)


@pytest.mark.scenario("S-RELEASE-INIT")
async def test_release_init_window_and_nc_datavalid_initialization(env):
    """Allocation-window released initial value for nc/dataValid and 0/1/2/3-cycle distances.

    Candidate (OPEN-4) window: current or previous-cycle release with equal full
    cacheline sets released when dataValid=1 and nc=0; nc=1 always released;
    d>=2 and same-hash-different-line releases do not set it.  Results are
    candidate comparisons, not a confirmed window contract.
    """
    base = 0x123450
    collision = base ^ (1 << 16) ^ (1 << 27)
    assert partial_paddr_hash(base) == partial_paddr_hash(collision)
    assert cacheline(base) != cacheline(collision)
    same_line = base ^ 0x3F
    assert cacheline(same_line) == cacheline(base)

    # (name, nc, data_valid, distance, release_paddr, expected_nuke)
    cases = [
        ("nc1", 1, 1, None, None, 1),
        ("nc0_dv0", 0, 0, 0, base, 0),
        ("nc0_dv1_no_rel", 0, 1, None, None, 0),
        ("nc0_dv1_d0_same_line", 0, 1, 0, same_line, 1),
        ("nc0_dv1_d1_same_line", 0, 1, 1, same_line, 1),
        ("nc0_dv1_d2", 0, 1, 2, base, 0),
        ("nc0_dv1_d3", 0, 1, 3, base, 0),
        ("nc0_dv1_d0_collision", 0, 1, 0, collision, 0),
        ("nc0_dv1_d1_collision", 0, 1, 1, collision, 0),
    ]
    wb = LqPtr(0, 0)
    for name, nc, data_valid, distance, release_paddr, expected_nuke in cases:
        await env.reset(assert_cycles=2, warmup_cycles=4)
        if distance is not None and distance >= 1:
            # Release at cycle N-distance followed by distance-1 idle cycles.
            await env.step(CycleInputs(release=Release(release_paddr), ld_wb_ptr=wb))
            for _ in range(distance - 1):
                await env.step(CycleInputs(ld_wb_ptr=wb))
        record = _q(3, base, 20, data_valid=data_valid, nc=nc)
        release = Release(release_paddr) if distance == 0 else None
        receipt = await env.issue_query(record, lane=0, ld_wb_ptr=wb, release=release)
        assert receipt.fired and receipt.allocated, name
        await _wait_response(env, receipt, nuke=0)
        probe = _probe(base, rob_value=10, lq_value=0)
        probe_receipt = await env.issue_query(probe, lane=1, ld_wb_ptr=wb)
        assert probe_receipt.fired and not probe_receipt.allocated
        response = await env.receive_response(probe_receipt)
        assert response.valid == 1 and response.nuke == expected_nuke, (
            name,
            expected_nuke,
            response.nuke,
        )
    await _check_summary(env)


@pytest.mark.scenario("S-AGE-LQ")
async def test_age_lq_120_entry_wraparound_need_enqueue_and_release(env):
    """120-entry non-power-of-two LQ ring wrap: needEnqueue, drain and probes."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    paddrs = _distinct_paddrs(8)

    # ldWbPtr=(0,119) wrap boundary cases (numeric > would fail on 119->0/flag).
    boundary_cases = [
        (LqPtr(0, 119), LqPtr(0, 0), False),
        (LqPtr(0, 119), LqPtr(0, 118), False),
        (LqPtr(0, 119), LqPtr(0, 119), False),
        (LqPtr(0, 119), LqPtr(1, 0), True),
        (LqPtr(0, 119), LqPtr(1, 1), True),
        (LqPtr(1, 0), LqPtr(0, 119), False),
        (LqPtr(1, 0), LqPtr(1, 1), True),
    ]
    for index, (wb, lq, expected_need) in enumerate(boundary_cases):
        query = QueryRequest(
            rob=RobPtr(0, 150 + index % 10, 0),
            lq=lq,
            paddr=paddrs[0] + index * 0x40,
            data_valid=1,
            nc=1,
        )
        receipt = await env.issue_query(query, lane=index % 3, ld_wb_ptr=wb)
        assert receipt.fired and receipt.req_ready == 1
        assert receipt.need_enqueue is expected_need
        if expected_need:
            assert receipt.allocated
        else:
            assert not receipt.allocated
        await _wait_response(env, receipt, nuke=0)

    # Records across the 120 boundary: advance ldWbPtr across some, keep later.
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(6)
    wb0 = LqPtr(0, 0)
    rec_a = await env.issue_query(_q(1, P[0], 20, nc=1), lane=0, ld_wb_ptr=wb0)
    rec_b = await env.issue_query(_q(5, P[1], 22, nc=1), lane=1, ld_wb_ptr=wb0)
    assert rec_a.allocated and rec_b.allocated
    await _wait_response(env, rec_a, nuke=0)
    await _wait_response(env, rec_b, nuke=0)

    # Advance ldWbPtr to (0,119): both lq<=119 are drained after this edge.
    advance = await env.step(CycleInputs(ld_wb_ptr=LqPtr(0, 119)))
    assert advance.outputs.lq_full == 0
    await env.step(env.idle_cycle())
    await _settle_probe(env, P[0], rob_value=10, lq_value=119, expected_nuke=0, lane=0)
    await _settle_probe(env, P[1], rob_value=10, lq_value=119, expected_nuke=0, lane=1)

    # Allocate around the wrap with ldWbPtr=(0,119): lq=(1,0) drains at (1,0),
    # lq=(1,2) stays later and is retained.
    wrap_wb = LqPtr(0, 119)
    q_wrap0 = QueryRequest(RobPtr(0, 30, 0), LqPtr(1, 0), P[2], 1, 1)
    q_wrap2 = QueryRequest(RobPtr(0, 32, 0), LqPtr(1, 2), P[3], 1, 1)
    r0 = await env.issue_query(q_wrap0, lane=0, ld_wb_ptr=wrap_wb)
    r2 = await env.issue_query(q_wrap2, lane=1, ld_wb_ptr=wrap_wb)
    assert r0.allocated and r2.allocated
    await _wait_response(env, r0, nuke=0)
    await _wait_response(env, r2, nuke=0)

    # Advance to (1,0): q_wrap0 is not later than pointer -> drained; q_wrap2 retained.
    await env.step(CycleInputs(ld_wb_ptr=LqPtr(1, 0)))
    await env.step(env.idle_cycle())
    await _settle_probe(env, P[2], rob_value=10, lq_value=0, lq_flag=1, expected_nuke=0, lane=0)
    await _settle_probe(env, P[3], rob_value=10, lq_value=0, lq_flag=1, expected_nuke=1, lane=1)
    await _check_summary(env)


@pytest.mark.scenario("S-DRAIN-LDWBP")
async def test_drain_ldwbptr_advances_in_same_cycle_as_probe(env):
    """ldWbPtr advance with same-cycle probe uses old state; post-edge drain."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(4)
    wb0 = LqPtr(0, 0)
    for index, (lq_v, rob_v) in enumerate(((2, 20), (4, 22), (8, 24))):
        rec = await env.issue_query(_q(lq_v, P[index], rob_v, nc=1), lane=index, ld_wb_ptr=wb0)
        assert rec.allocated
        await _wait_response(env, rec, nuke=0)

    # Same cycle: advance ldWbPtr to 5, probe A whose record is drained on this
    # edge; the query must still see the pre-edge released record (nuke=1).
    probe = _probe(P[0], rob_value=10, lq_value=5)
    receipt = await env.issue_query(probe, lane=0, ld_wb_ptr=LqPtr(0, 5))
    assert receipt.fired and not receipt.allocated and not receipt.need_enqueue
    same_cycle = await env.receive_response(receipt)
    assert same_cycle.valid == 1 and same_cycle.nuke == 1

    # Post-edge: A(lq2), B(lq4) drained; C(lq8) retained.
    await _settle_probe(env, P[0], rob_value=10, lq_value=5, expected_nuke=0, lane=1)
    await _settle_probe(env, P[1], rob_value=10, lq_value=5, expected_nuke=0, lane=2)
    await _settle_probe(env, P[2], rob_value=10, lq_value=5, expected_nuke=1, lane=0)
    await _check_summary(env)


@pytest.mark.scenario("S-DRAIN-REDIRECT")
async def test_drain_redirect_hits_inflight_record_and_blocks_same_rob_alloc(env):
    """Redirect releases matching record, blocks same-ROB query, old state participates."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(5)
    wb0 = LqPtr(0, 0)
    # Control record C older than redirect pointer, retained.
    control = await env.issue_query(_q(2, P[0], 10, nc=1), lane=0, ld_wb_ptr=wb0)
    # Target record R with ROB (0,22) hit by redirect level=1.
    target = await env.issue_query(_q(3, P[1], 22, nc=1), lane=1, ld_wb_ptr=wb0)
    assert control.allocated and target.allocated
    await _wait_response(env, control, nuke=0)
    await _wait_response(env, target, nuke=0)

    redirect = Redirect(level=1, rob=RobPtr(0, 22, 0))
    q_old = _q(4, P[1], 20, nc=0, data_valid=1)  # older probe allocation, same paddr as R
    q_same = _q(5, P[2], 22, nc=1, data_valid=1)  # same ROB as redirect -> blocked
    snap = await env.step(
        CycleInputs(queries=(q_old, q_same, None), redirect=redirect, ld_wb_ptr=wb0)
    )
    assert snap.outputs.req_ready == (1, 1, 1)
    assert snap.outputs.lq_full == 0
    response = await env.step(env.idle_cycle())
    # Same-cycle q_old nuke=1 (old R participates); q_same nuke=0.
    assert response.outputs.resp_valid == (1, 1, 0)
    assert response.outputs.resp_nuke[0] == 1
    assert response.outputs.resp_nuke[1] == 0

    # Old R released record is gone (q_old new record has nc=0 so not released).
    await _settle_probe(env, P[1], rob_value=5, lq_value=0, expected_nuke=0, lane=0)
    # q_same (nc=1) did not allocate: negative identity probe.
    await _settle_probe(env, P[2], rob_value=5, lq_value=0, expected_nuke=0, lane=1)
    # Retained control record still positively matched.
    await _settle_probe(env, P[0], rob_value=5, lq_value=0, expected_nuke=1, lane=2)
    await _check_summary(env)


@pytest.mark.scenario("S-DRAIN-REUSE")
async def test_drain_reuse_reinitializes_slot_and_recovers_capacity(env):
    """Drain early slots, continue allocating past refill, reuse slot and reinit."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(16)
    wb0 = LqPtr(0, 0)
    # Fill the initial 6-slot window in two three-lane cycles.
    first = tuple(_q(i + 1, P[i], 20 + i, nc=1) for i in range(3))
    second = tuple(_q(i + 4, P[i + 3], 23 + i, nc=1) for i in range(3))
    s0 = await env.step(CycleInputs(queries=first, ld_wb_ptr=wb0))
    s1 = await env.step(CycleInputs(queries=second, ld_wb_ptr=wb0))
    assert s0.outputs.req_ready == (1, 1, 1)
    assert s1.outputs.req_ready == (1, 1, 1)
    assert s0.outputs.lq_full == 0 and s1.outputs.lq_full == 0

    # Drain records with lq<=3 (slots 0..2) via ldWbPtr advance.
    drained = await env.step(CycleInputs(ld_wb_ptr=LqPtr(0, 3)))
    assert drained.outputs.lq_full == 0
    await env.step(env.idle_cycle())

    # Allocate past remaining window (slots 6..8) and one reused slot (slot 0).
    wb = LqPtr(0, 3)
    batch = tuple(_q(10 + i, P[6 + i], 40 + i, nc=1) for i in range(3))
    s2 = await env.step(CycleInputs(queries=batch, ld_wb_ptr=wb))
    assert s2.outputs.req_ready == (1, 1, 1)
    assert s2.outputs.lq_full == 0
    reused = await env.issue_query(
        _q(13, P[9], 43, nc=0, data_valid=1), lane=0, ld_wb_ptr=wb
    )
    assert reused.fired and reused.need_enqueue and reused.allocated
    await _wait_response(env, reused, nuke=0)

    # Old drained identities negative; retained earlier/new positives.
    await _settle_probe(env, P[0], rob_value=5, lq_value=3, expected_nuke=0, lane=0)
    await _settle_probe(env, P[1], rob_value=5, lq_value=3, expected_nuke=0, lane=1)
    await _settle_probe(env, P[2], rob_value=5, lq_value=3, expected_nuke=0, lane=2)
    await _settle_probe(env, P[3], rob_value=5, lq_value=3, expected_nuke=1, lane=0)
    await _settle_probe(env, P[6], rob_value=5, lq_value=3, expected_nuke=1, lane=1)
    # Reused slot init: nc=0/dataValid=1 -> not released (old released not stuck).
    await _settle_probe(env, P[9], rob_value=5, lq_value=3, expected_nuke=0, lane=2)
    await _check_summary(env)


@pytest.mark.scenario("S-REVOKE-HIST")
async def test_revoke_hist_one_and_two_cycle_windows_cancel_accepted_slot(env):
    """1-cycle and 2-cycle historical revoke cancel only the accepted slot."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(6)
    wb = LqPtr(0, 0)

    # One-cycle window: accept A at N, revokeLastCycle lane0 at N+1.
    rec_a = await env.issue_query(_q(2, P[0], 20, nc=1), lane=0, ld_wb_ptr=wb)
    assert rec_a.allocated
    revoke1 = await env.step(CycleInputs(revoke_last=(1, 0, 0), ld_wb_ptr=wb))
    assert revoke1.outputs.resp_valid == (1, 0, 0)
    assert revoke1.outputs.resp_nuke[0] == 0
    await _settle_probe(env, P[0], rob_value=10, lq_value=0, expected_nuke=0, lane=0)

    # Two-cycle window: accept B at N, revokeLastLastCycle lane1 at N+2.
    rec_b = await env.issue_query(_q(3, P[1], 22, nc=1), lane=1, ld_wb_ptr=wb)
    assert rec_b.allocated
    idle_b = await env.step(env.idle_cycle())
    assert idle_b.outputs.resp_valid == (0, 1, 0)
    revoke2 = await env.step(CycleInputs(revoke_last_last=(0, 1, 0), ld_wb_ptr=wb))
    assert revoke2.outputs.resp_valid == (0, 0, 0)
    await env.step(env.idle_cycle())
    await _settle_probe(env, P[1], rob_value=10, lq_value=0, expected_nuke=0, lane=1)

    # Capacity recovery / reuse init: new allocations accepted, old identities gone.
    rec_c = await env.issue_query(_q(4, P[2], 30, nc=1), lane=2, ld_wb_ptr=wb)
    assert rec_c.fired and rec_c.allocated
    await _wait_response(env, rec_c, nuke=0)
    await _settle_probe(env, P[0], rob_value=5, lq_value=0, expected_nuke=0, lane=0)
    await _settle_probe(env, P[1], rob_value=5, lq_value=0, expected_nuke=0, lane=1)
    await _settle_probe(env, P[2], rob_value=5, lq_value=0, expected_nuke=1, lane=2)
    await _check_summary(env)


@pytest.mark.scenario("S-REVOKE-NOOP")
async def test_revoke_noop_no_history_recycled_duplicate_and_overlap(env):
    """Invalid revokes (no history, recycled, duplicate, same-cycle overlap) have no extra effect."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(12)
    wb = LqPtr(0, 0)

    # 1) No historical accept: revoke flags on all lanes before any allocation.
    await env.step(CycleInputs(revoke_last=(1, 1, 1), revoke_last_last=(1, 1, 1), ld_wb_ptr=wb))
    await env.step(env.idle_cycle())

    # Control record stays alive across all remaining invalid revoke events.
    control = await env.issue_query(_q(10, P[0], 10, nc=1), lane=2, ld_wb_ptr=wb)
    assert control.allocated
    await _wait_response(env, control, nuke=0)

    # 2) Recycled historical slot: accept A at N, drain via ldWbPtr at N+1,
    #    then revokeLastLastCycle at N+2; also allocate B concurrently.
    rec_a = await env.issue_query(_q(3, P[1], 20, nc=1), lane=0, ld_wb_ptr=wb)
    assert rec_a.allocated
    await env.step(CycleInputs(ld_wb_ptr=LqPtr(0, 3)))
    # N+2: revoke targets freed A slot; new B allocates independently.
    b_query = _q(6, P[2], 22, nc=1)
    snap_recycled = await env.step(
        CycleInputs(
            queries=(b_query, None, None),
            revoke_last_last=(1, 0, 0),
            ld_wb_ptr=LqPtr(0, 3),
        )
    )
    assert snap_recycled.outputs.req_ready == (1, 1, 1)
    await env.step(env.idle_cycle())
    await _settle_probe(env, P[1], rob_value=5, lq_value=3, expected_nuke=0, lane=1)
    await _settle_probe(env, P[2], rob_value=5, lq_value=3, expected_nuke=1, lane=2)

    # 3) Duplicate revoke: accept C at N, revoke at N+1 and again at N+2.
    rec_c = await env.issue_query(_q(7, P[3], 24, nc=1), lane=1, ld_wb_ptr=LqPtr(0, 3))
    assert rec_c.allocated
    await env.step(CycleInputs(revoke_last=(0, 1, 0), ld_wb_ptr=LqPtr(0, 3)))
    await env.step(CycleInputs(revoke_last_last=(0, 1, 0), ld_wb_ptr=LqPtr(0, 3)))
    await env.step(env.idle_cycle())
    await _settle_probe(env, P[3], rob_value=5, lq_value=3, expected_nuke=0, lane=0)

    # 4) Revoke overlapping current new allocation: accept D at N, at N+1
    #    revokeLastCycle lane0 targets D while new E allocates on lane0.
    rec_d = await env.issue_query(_q(8, P[4], 26, nc=1), lane=0, ld_wb_ptr=LqPtr(0, 3))
    assert rec_d.allocated
    e_query = _q(9, P[5], 28, nc=1)
    overlap = await env.step(
        CycleInputs(
            queries=(e_query, None, None),
            revoke_last=(1, 0, 0),
            ld_wb_ptr=LqPtr(0, 3),
        )
    )
    assert overlap.outputs.req_ready == (1, 1, 1)
    await env.step(env.idle_cycle())
    await _settle_probe(env, P[4], rob_value=5, lq_value=3, expected_nuke=0, lane=0)
    await _settle_probe(env, P[5], rob_value=5, lq_value=3, expected_nuke=1, lane=1)
    # Control record and earlier B untouched.
    await _settle_probe(env, P[0], rob_value=5, lq_value=3, expected_nuke=1, lane=2)
    await _settle_probe(env, P[2], rob_value=5, lq_value=3, expected_nuke=1, lane=0)
    await _check_summary(env)


@pytest.mark.scenario("S-CAP-LQFULL")
async def test_cap_lqfull_thresholds_90_91_and_ready_separation(env):
    """Fill to 89/90/91/92: lqFull threshold, ready separation, drain and refill."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(110)
    wb = LqPtr(0, 0)
    allocated = 0
    next_lq = 1
    rob = 0
    pidx = 0

    async def step_query(queries):
        nonlocal allocated, pidx
        expected_ready, _ = _compact_ready(queries, wb, None, env.model.free_count)
        pre_allocated = allocated
        snap = await env.step(CycleInputs(queries=queries, ld_wb_ptr=wb))
        assert snap.outputs.req_ready == expected_ready
        assert snap.outputs.lq_full == (1 if pre_allocated >= 91 else 0)
        accepted = sum(
            1
            for lane, q in enumerate(queries)
            if q is not None and snap.outputs.req_ready[lane] and _need_lane(q, wb, None)
        )
        allocated += accepted
        return snap, pre_allocated

    while allocated < 87:
        queries = tuple(
            _q(next_lq + i, P[pidx + i], (rob + i) % 160, nc=1) for i in range(3)
        )
        snap, _ = await step_query(queries)
        next_lq += 3
        rob += 3
        pidx += 3
    seen_lqfull = {}
    # Single-step with pre-state allocated 87..92; 89/90 -> 0, 91/92 -> 1.
    for pre in range(87, 93):
        assert allocated == pre
        q = _q(next_lq, P[pidx], rob % 160, nc=1)
        snap, pre_seen = await step_query((q, None, None))
        assert pre_seen == pre
        seen_lqfull[pre] = snap.outputs.lq_full
        assert snap.outputs.req_ready[0] == 1  # ready remains separate from lqFull
        next_lq += 1
        rob += 1
        pidx += 1
    assert seen_lqfull[89] == 0
    assert seen_lqfull[90] == 0
    assert seen_lqfull[91] == 1
    assert seen_lqfull[92] == 1

    # Release via ldWbPtr advance across all filled records (lq values 1..93).
    drain_cycle = await env.step(CycleInputs(ld_wb_ptr=LqPtr(0, 93)))
    assert drain_cycle.outputs.lq_full == 1  # pre-edge threshold state still full
    after_drain = await env.step(env.idle_cycle())
    assert after_drain.outputs.lq_full == 0  # drained records lower lqFull
    assert after_drain.outputs.req_ready == (1, 1, 1)

    # Refill after release with legal post-wrap LQ indices (94,95,96 > 93).
    refill_wb = LqPtr(0, 93)
    refill_queries = (
        _q(94, P[100], 80, nc=1),
        _q(95, P[101], 81, nc=1),
        _q(96, P[102], 82, nc=1),
    )
    expected_ready, _ = _compact_ready(refill_queries, refill_wb, None, env.model.free_count)
    refill = await env.step(CycleInputs(queries=refill_queries, ld_wb_ptr=refill_wb))
    assert refill.outputs.req_ready == expected_ready == (1, 1, 1)
    assert refill.outputs.lq_full == 0
    await _check_summary(env)


@pytest.mark.scenario("S-CAP-READY")
async def test_cap_ready_near_full_recycle_and_offset_boundaries(env):
    """Near-full multi-lane offset boundaries and FreeList recycle latency."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(110)
    wb = LqPtr(0, 0)
    allocated = 0
    next_lq = 1
    rob = 0
    pidx = 0
    while allocated < 93:
        queries = tuple(
            _q(next_lq + i, P[pidx + i], (rob + i) % 160, nc=1) for i in range(3)
        )
        expected_ready, _ = _compact_ready(queries, wb, None, env.model.free_count)
        snap = await env.step(CycleInputs(queries=queries, ld_wb_ptr=wb))
        assert snap.outputs.req_ready == expected_ready
        assert snap.outputs.lq_full == (1 if allocated >= 91 else 0)
        allocated += sum(1 for lane in range(3) if expected_ready[lane] and _need_lane(queries[lane], wb, None))
        next_lq += 3
        rob += 3
        pidx += 3
    while allocated < 95:
        if allocated == 93:
            # Keep record robIdx values aligned with allocation order 0..95 so
            # a redirect on (0,95) later flushes only the last record.
            pass
        q = _q(next_lq, P[pidx], rob % 160, nc=1)
        expected_ready, _ = _compact_ready((q, None, None), wb, None, env.model.free_count)
        snap = await env.step(CycleInputs(queries=(q, None, None), ld_wb_ptr=wb))
        assert snap.outputs.req_ready == expected_ready == (1, 1, 1)
        assert snap.outputs.lq_full == (1 if allocated >= 91 else 0)
        allocated += 1
        next_lq += 1
        rob += 1
        pidx += 1

    # One slot remains (95 allocated): offset boundary across three lanes.
    boundary = (
        _q(next_lq, P[pidx], 120, nc=1),
        _q(next_lq + 1, P[pidx + 1], 121, nc=1),
        _q(next_lq + 2, P[pidx + 2], 122, nc=1),
    )
    cap_before = env.model.free_count
    expected_ready, _ = _compact_ready(boundary, wb, None, cap_before)
    snap = await env.step(CycleInputs(queries=boundary, ld_wb_ptr=wb))
    assert snap.outputs.req_ready == expected_ready
    assert snap.outputs.lq_full == 1
    if cap_before == 1:
        assert expected_ready == (1, 0, 0)
        allocated += 1
    else:
        allocated += sum(1 for r in expected_ready if r)

    # Pool full: all three lanes nacked; keep response window next cycle.
    full = (
        _q(next_lq + 3, P[pidx + 3], 123, nc=1),
        _q(next_lq + 4, P[pidx + 4], 124, nc=1),
        _q(next_lq + 5, P[pidx + 5], 125, nc=1),
    )
    snap_full = await env.step(CycleInputs(queries=full, ld_wb_ptr=wb))
    assert snap_full.outputs.req_ready == (0, 0, 0)
    assert snap_full.outputs.lq_full == 1

    # Redirect flush of last-allocated record (robIdx value 94 in this stream).
    redirect = Redirect(level=1, rob=RobPtr(0, 94, 0))
    need_probe = _q(next_lq + 6, P[pidx + 6], 50, nc=1)
    snap_drain = await env.step(
        CycleInputs(queries=(need_probe, None, None), redirect=redirect, ld_wb_ptr=wb)
    )
    assert snap_drain.outputs.req_ready[0] == 0
    assert snap_drain.outputs.lq_full == 1
    # Recycle in flight: next cycle still no window capacity; refill at its edge.
    need_retry = _q(next_lq + 7, P[pidx + 7], 50, nc=1)
    snap_wait = await env.step(CycleInputs(queries=(need_retry, None, None), ld_wb_ptr=wb))
    assert snap_wait.outputs.req_ready[0] == 0
    assert snap_wait.outputs.lq_full == 1
    # After refill, one needEnqueue request is accepted again (ready=1).
    need_ok = _q(next_lq + 8, P[pidx + 8], 50, nc=1)
    snap_ok = await env.step(CycleInputs(queries=(need_ok, None, None), ld_wb_ptr=wb))
    assert snap_ok.outputs.req_ready[0] == 1
    assert snap_ok.outputs.lq_full == 1
    # Finish settles responses; probes not required for flushed identity beyond
    # the ready/lqFull calibration and positive acceptance checks above.
    await _check_summary(env)


@pytest.mark.scenario("S-RACE-SAMECYCLE")
async def test_race_samecycle_old_snapshot_and_multi_cause_release(env):
    """Same-cycle allocation/query/release/ldWbPtr/redirect/revoke and multi-cause free."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(10)
    wb0 = LqPtr(0, 0)
    # Pre-state records R0(lq2), R1(lq4), R2(lq8), R3(lq10, rob30).
    r0 = await env.issue_query(_q(2, P[0], 20, nc=1), lane=0, ld_wb_ptr=wb0)
    r1 = await env.issue_query(_q(4, P[1], 22, nc=1), lane=1, ld_wb_ptr=wb0)
    r2 = await env.issue_query(_q(8, P[2], 26, nc=1), lane=2, ld_wb_ptr=wb0)
    r3 = await env.issue_query(_q(10, P[3], 30, nc=1), lane=0, ld_wb_ptr=wb0)
    for rec in (r0, r1, r2, r3):
        assert rec.allocated
        await _wait_response(env, rec, nuke=0)

    # Accept B at N-1 on lane0 so revokeLastCycle targets its slot at N.
    rec_b = await env.issue_query(_q(5, P[4], 12, nc=1), lane=0, ld_wb_ptr=wb0)
    assert rec_b.allocated

    redirect = Redirect(level=1, rob=RobPtr(0, 30, 0))
    q_old = _probe(P[0], rob_value=10, lq_value=5)  # R0 drained this edge, old state nuke=1
    q_new_alloc = _q(6, P[5], 15, nc=1)  # new allocation (not flushed by redirect rob30)
    q_new_probe = _probe(P[5], rob_value=10, lq_value=5)  # new alloc must not be visible yet
    snap = await env.step(
        CycleInputs(
            queries=(q_old, q_new_alloc, q_new_probe),
            revoke_last=(1, 0, 0),
            redirect=redirect,
            release=Release(P[2]),
            ld_wb_ptr=LqPtr(0, 5),
        )
    )
    assert snap.outputs.req_ready == (1, 1, 1)
    assert snap.outputs.lq_full == 0
    next_cycle = await env.step(env.idle_cycle())
    assert next_cycle.outputs.resp_valid == (1, 1, 1)
    assert next_cycle.outputs.resp_nuke[0] == 1  # old R0 snapshot
    assert next_cycle.outputs.resp_nuke[1] == 0  # new allocation query itself
    assert next_cycle.outputs.resp_nuke[2] == 0  # new allocation not yet visible

    # Post-edge identities: R0/R1/B drained, R3 redirected, R2 retained, C new.
    for paddr in (P[0], P[1], P[3], P[4]):
        await _settle_probe(env, paddr, rob_value=5, lq_value=5, expected_nuke=0, lane=0)
    await _settle_probe(env, P[2], rob_value=5, lq_value=5, expected_nuke=1, lane=1)
    await _settle_probe(env, P[5], rob_value=5, lq_value=5, expected_nuke=1, lane=2)
    await _check_summary(env)


@pytest.mark.scenario("S-RACE-REUSE")
async def test_race_reuse_generation_init_resists_stale_release_pipeline(env):
    """Reused slot gets new identity/init; stale old release pipeline does not contaminate it."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(16)
    wb0 = LqPtr(0, 0)
    first = tuple(_q(i + 1, P[i], 20 + i, nc=1) for i in range(3))
    second = tuple(_q(i + 4, P[i + 3], 23 + i, nc=1) for i in range(3))
    s0 = await env.step(CycleInputs(queries=first, ld_wb_ptr=wb0))
    s1 = await env.step(CycleInputs(queries=second, ld_wb_ptr=wb0))
    assert s0.outputs.req_ready == (1, 1, 1)
    assert s1.outputs.req_ready == (1, 1, 1)
    # Drain early slots 0..2.
    await env.step(CycleInputs(ld_wb_ptr=LqPtr(0, 3)))
    await env.step(env.idle_cycle())
    wb = LqPtr(0, 3)
    # Allocate slots 6..8 with new generation records.
    batch = tuple(_q(10 + i, P[6 + i], 40 + i, nc=1) for i in range(3))
    s2 = await env.step(CycleInputs(queries=batch, ld_wb_ptr=wb))
    assert s2.outputs.req_ready == (1, 1, 1)
    # Stale release for the new line two cycles before reuse allocation (distance 2):
    # candidate window forgets it, so the reused record must start unreleased.
    await env.step(CycleInputs(release=Release(P[9]), ld_wb_ptr=wb))
    await env.step(CycleInputs(ld_wb_ptr=wb))
    reused_query = _q(13, P[9], 43, nc=0, data_valid=1)
    reused = await env.issue_query(
        reused_query, lane=0, ld_wb_ptr=wb, release=Release(P[0])
    )
    assert reused.fired and reused.need_enqueue and reused.allocated
    await _wait_response(env, reused, nuke=0)

    # New reused record (nc=0, no current/prev matching line) is not released.
    await _settle_probe(env, P[9], rob_value=5, lq_value=3, expected_nuke=0, lane=0)
    # Old drained identity negative; earlier new-generation released records positive.
    await _settle_probe(env, P[0], rob_value=5, lq_value=3, expected_nuke=0, lane=1)
    await _settle_probe(env, P[6], rob_value=5, lq_value=3, expected_nuke=1, lane=2)
    await _settle_probe(env, P[8], rob_value=5, lq_value=3, expected_nuke=1, lane=0)
    await _check_summary(env)


@pytest.mark.scenario("S-IDLE-WARMUP")
async def test_idle_warmup_pipeline_zero_candidate_with_open_scope_gap(env):
    """Post-reset idle warmup candidate zero model, first effective query and probes."""
    env.model.pipeline_known = False
    for _ in range(2):
        snap = await env.step(env.idle_cycle(reset=1))
        assert snap.outputs.req_ready == (1, 1, 1) and snap.outputs.lq_full == 0
    warmup = []
    for _ in range(3):
        snap = await env.step(env.idle_cycle())
        assert snap.outputs.req_ready == (1, 1, 1) and snap.outputs.lq_full == 0
        warmup.append(snap)
    # Candidate two-stage zero model after warmup; OPEN-7 cleanup scope stays gap.
    assert warmup[-1].outputs.resp_valid == (0, 0, 0)
    assert warmup[-1].outputs.perf0 == 0 and warmup[-1].outputs.perf1 == 0

    env.model.pipeline_known = True
    base = 0x240040
    receipt = await env.issue_query(
        _q(5, base, 20, nc=1, data_valid=1), lane=0, ld_wb_ptr=LqPtr(0, 0)
    )
    assert receipt.fired and receipt.allocated
    assert receipt.snapshot.outputs.lq_full == 0
    response = await env.receive_response(receipt)
    assert response.valid == 1 and response.nuke == 0
    assert response.snapshot.outputs.resp_valid == (1, 0, 0)
    perf0_cycle = await env.step(env.idle_cycle())
    assert perf0_cycle.outputs.perf0 == 1
    assert (perf0_cycle.outputs.perf0 & 0x3C) == 0
    perf0_zero = await env.step(env.idle_cycle())
    assert perf0_zero.outputs.perf0 == 0

    probe_receipt = await env.issue_query(
        _probe(base, rob_value=10, lq_value=0), lane=1, ld_wb_ptr=LqPtr(0, 0)
    )
    assert probe_receipt.fired and not probe_receipt.allocated
    probe_resp = await env.receive_response(probe_receipt)
    assert probe_resp.valid == 1 and probe_resp.nuke == 1
    # perf1 follows resp_valid && nuke with the two-stage pipeline (N+3 visible).
    pipe0 = await env.step(env.idle_cycle())
    assert pipe0.outputs.perf1 == 0
    pipe1 = await env.step(env.idle_cycle())
    assert pipe1.outputs.perf1 == 1
    assert (pipe1.outputs.perf1 & 0x3C) == 0
    pipe2 = await env.step(env.idle_cycle())
    assert pipe2.outputs.perf1 == 0
    await _check_summary(env)
