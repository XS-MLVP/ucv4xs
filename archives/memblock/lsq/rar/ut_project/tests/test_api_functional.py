"""Real-DUT basic transaction API functional scenarios for LoadQueueRAR.

Every case drives the registered native DUT through the transaction environment,
checks same-edge acceptance and the contract-defined one-cycle response window,
relies on the independent model comparison for every sampled cycle, and settles
all response obligations with bounded idle observation.
"""

from __future__ import annotations

import pytest

from transactions import CycleInputs, LqPtr, QueryRequest, Redirect, Release, RobPtr


pytestmark = pytest.mark.api


def _probe(paddr: int, *, rob_value: int, rob_flag: int = 0, is_former: int = 0) -> QueryRequest:
    """Build a non-needEnqueue probe (lqIdx equals the held ldWbPtr at 0)."""
    return QueryRequest(
        rob=RobPtr(flag=rob_flag, value=rob_value, is_former=is_former),
        lq=LqPtr(flag=0, value=0),
        paddr=paddr,
        data_valid=0,
        nc=0,
    )


@pytest.mark.scenario("S-RESET-POOL")
async def test_reset_pool_clears_inflight_records_and_rebuilds_ledger(env):
    """Reset clears an in-flight released record; post-reset allocation is fresh."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    base = 0x123450
    old = QueryRequest(
        rob=RobPtr(0, 30, 0),
        lq=LqPtr(0, 5),
        paddr=base,
        data_valid=1,
        nc=1,
    )
    receipt = await env.issue_query(old, lane=0)
    assert receipt.emitted and receipt.req_ready == 1
    assert receipt.fired and receipt.accepted and receipt.allocated
    assert receipt.need_enqueue
    first = await env.receive_response(receipt)
    assert first.cycle == receipt.cycle + 1
    assert first.valid == 1 and first.nuke == 0

    before = await env.issue_query(_probe(base, rob_value=10), lane=1)
    assert before.fired and not before.allocated and not before.need_enqueue
    before_resp = await env.receive_response(before)
    assert before_resp.valid == 1 and before_resp.nuke == 1

    await env.reset(assert_cycles=2, warmup_cycles=4)
    assert env.outstanding_responses() == 0

    after_probe = await env.issue_query(_probe(base, rob_value=10), lane=0)
    assert after_probe.fired and not after_probe.allocated
    after_resp = await env.receive_response(after_probe)
    assert after_resp.valid == 1 and after_resp.nuke == 0

    rebuilt = QueryRequest(
        rob=RobPtr(0, 40, 0),
        lq=LqPtr(0, 6),
        paddr=base,
        data_valid=1,
        nc=1,
    )
    rebuild_receipt = await env.issue_query(rebuilt, lane=1)
    assert rebuild_receipt.fired and rebuild_receipt.allocated
    rebuild_resp = await env.receive_response(rebuild_receipt)
    assert rebuild_resp.valid == 1 and rebuild_resp.nuke == 0

    rebuilt_probe = await env.issue_query(_probe(base, rob_value=20), lane=2)
    assert rebuilt_probe.fired and not rebuilt_probe.allocated
    rebuilt_probe_resp = await env.receive_response(rebuilt_probe)
    assert rebuilt_probe_resp.valid == 1 and rebuilt_probe_resp.nuke == 1

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0


@pytest.mark.scenario("S-ALLOC-NEED")
async def test_alloc_need_enqueue_and_redirect_cancel_rules(env):
    """Distinguish fire, allocation, non-needEnqueue and redirect-cancel paths."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    base = 0x123450

    # lqIdx is not after ldWbPtr (both 0): fire=1 but allocated=0.
    no_need = await env.issue_query(
        QueryRequest(RobPtr(0, 12, 0), LqPtr(0, 0), base, 0, 0), lane=0
    )
    assert no_need.req_ready == 1 and no_need.fired
    assert not no_need.need_enqueue and not no_need.allocated
    no_need_resp = await env.receive_response(no_need)
    assert no_need_resp.valid == 1 and no_need_resp.nuke == 0

    # Same-ROB redirect cancels the allocation need but still emits a response.
    redirect_rob = RobPtr(0, 15, 0)
    cancelled = await env.issue_query(
        QueryRequest(redirect_rob, LqPtr(0, 7), base, 1, 1),
        lane=1,
        redirect=Redirect(level=1, rob=redirect_rob),
    )
    assert cancelled.req_ready == 1 and cancelled.fired
    assert not cancelled.need_enqueue and not cancelled.allocated
    cancelled_resp = await env.receive_response(cancelled)
    assert cancelled_resp.valid == 1 and cancelled_resp.nuke == 0

    # lqIdx after ldWbPtr: needEnqueue and slot allocation both occur.
    allocated = await env.issue_query(
        QueryRequest(RobPtr(0, 25, 0), LqPtr(0, 8), base, 1, 1), lane=2
    )
    assert allocated.req_ready == 1 and allocated.fired
    assert allocated.need_enqueue and allocated.allocated
    allocated_resp = await env.receive_response(allocated)
    assert allocated_resp.valid == 1 and allocated_resp.nuke == 0

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0


@pytest.mark.scenario("S-ALLOC-WRITE")
async def test_alloc_write_is_visible_to_positive_and_negative_probes(env):
    """An accepted released record matches an older same-hash probe only."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    base = 0x123450
    record = QueryRequest(
        rob=RobPtr(0, 20, 0),
        lq=LqPtr(0, 3),
        paddr=base,
        data_valid=1,
        nc=1,
    )
    receipt = await env.issue_query(record, lane=0)
    assert receipt.emitted and receipt.req_ready == 1
    assert receipt.fired and receipt.accepted and receipt.allocated
    assert receipt.snapshot.outputs.lq_full == 0
    assert env.outstanding_responses() == 1

    response = await env.receive_response(receipt)
    assert response.cycle == receipt.cycle + 1
    assert response.valid == 1 and response.nuke == 0

    positive = await env.issue_query(_probe(base, rob_value=10), lane=1)
    assert positive.fired and not positive.allocated
    positive_resp = await env.receive_response(positive)
    assert positive_resp.valid == 1 and positive_resp.nuke == 1
    assert positive_resp.snapshot.outputs.lq_full == 0

    negative = await env.issue_query(_probe(base ^ (1 << 6), rob_value=10), lane=2)
    assert negative.fired and not negative.allocated
    negative_resp = await env.receive_response(negative)
    assert negative_resp.valid == 1 and negative_resp.nuke == 0
    assert negative_resp.snapshot.outputs.lq_full == 0

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0


@pytest.mark.scenario("S-NUKE-RESP")
async def test_response_is_exact_one_cycle_pulse_without_ready_or_redirect_gate(env):
    """resp_valid follows req_valid exactly one cycle later on every lane."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    query = QueryRequest(RobPtr(0, 5, 0), LqPtr(0, 0), 0x200000, 0, 0)

    s0 = await env.step(CycleInputs(queries=(query, None, None)))
    assert s0.outputs.resp_valid == (0, 0, 0)
    assert s0.outputs.req_ready == (1, 1, 1)

    s1 = await env.step(env.idle_cycle())
    assert s1.outputs.resp_valid == (1, 0, 0)
    assert s1.outputs.resp_nuke[0] == 0

    s2 = await env.step(env.idle_cycle())
    assert s2.outputs.resp_valid == (0, 0, 0)

    redirect_rob = RobPtr(0, 12, 0)
    cancelled = QueryRequest(redirect_rob, LqPtr(0, 6), 0x300040, 1, 1)
    s3 = await env.step(
        CycleInputs(
            queries=(None, cancelled, None),
            redirect=Redirect(level=1, rob=redirect_rob),
        )
    )
    assert s3.outputs.req_ready == (1, 1, 1)
    assert s3.outputs.resp_valid == (0, 0, 0)

    s4 = await env.step(env.idle_cycle())
    assert s4.outputs.resp_valid == (0, 1, 0)
    assert s4.outputs.resp_nuke[1] == 0

    s5 = await env.step(env.idle_cycle())
    assert s5.outputs.resp_valid == (0, 0, 0)

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0


@pytest.mark.scenario("S-NUKE-MATCH")
async def test_nuke_match_requires_hash_age_and_released(env):
    """Positive match and single-condition breaks control the nuke result."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    base = 0x123450
    released_record = QueryRequest(
        rob=RobPtr(0, 20, 0),
        lq=LqPtr(0, 3),
        paddr=base,
        data_valid=1,
        nc=1,
    )
    receipt = await env.issue_query(released_record, lane=0)
    assert receipt.fired and receipt.allocated
    base_resp = await env.receive_response(receipt)
    assert base_resp.valid == 1 and base_resp.nuke == 0

    positive = await env.issue_query(_probe(base, rob_value=10), lane=0)
    assert positive.fired and not positive.allocated
    positive_resp = await env.receive_response(positive)
    assert positive_resp.valid == 1 and positive_resp.nuke == 1

    broken_hash = await env.issue_query(_probe(base ^ (1 << 6), rob_value=10), lane=1)
    assert broken_hash.fired and not broken_hash.allocated
    broken_hash_resp = await env.receive_response(broken_hash)
    assert broken_hash_resp.valid == 1 and broken_hash_resp.nuke == 0

    same_age = await env.issue_query(_probe(base, rob_value=20), lane=2)
    assert same_age.fired and not same_age.allocated
    same_age_resp = await env.receive_response(same_age)
    assert same_age_resp.valid == 1 and same_age_resp.nuke == 0

    younger = await env.issue_query(_probe(base, rob_value=30), lane=0)
    assert younger.fired and not younger.allocated
    younger_resp = await env.receive_response(younger)
    assert younger_resp.valid == 1 and younger_resp.nuke == 0

    unreleased_paddr = 0x223340
    unreleased_record = QueryRequest(
        rob=RobPtr(0, 22, 0),
        lq=LqPtr(0, 4),
        paddr=unreleased_paddr,
        data_valid=1,
        nc=0,
    )
    unreleased_receipt = await env.issue_query(unreleased_record, lane=1)
    assert unreleased_receipt.fired and unreleased_receipt.allocated
    unreleased_resp = await env.receive_response(unreleased_receipt)
    assert unreleased_resp.valid == 1 and unreleased_resp.nuke == 0

    broken_released = await env.issue_query(
        _probe(unreleased_paddr, rob_value=10), lane=2
    )
    assert broken_released.fired and not broken_released.allocated
    broken_released_resp = await env.receive_response(broken_released)
    assert broken_released_resp.valid == 1 and broken_released_resp.nuke == 0

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0


@pytest.mark.scenario("S-NUKE-DC")
async def test_invalid_response_payload_is_dont_care_between_valid_pulses(env):
    """Idle response cycles leave nuke unspecified while valid still toggles."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    for _ in range(3):
        snapshot = await env.step(env.idle_cycle())
        assert snapshot.outputs.resp_valid == (0, 0, 0)
        assert (snapshot.outputs.perf0 & 0x3C) == 0
        assert (snapshot.outputs.perf1 & 0x3C) == 0

    probe = await env.issue_query(_probe(0x123450, rob_value=5), lane=2)
    response = await env.receive_response(probe)
    assert response.valid == 1 and response.nuke == 0

    for _ in range(2):
        snapshot = await env.step(env.idle_cycle())
        assert snapshot.outputs.resp_valid == (0, 0, 0)

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0


@pytest.mark.scenario("S-HASH-ENCODE")
async def test_hash_encode_ignores_low_offset_and_folds_high_bits(env):
    """Low cacheline bits are ignored; changing folded high bits changes match."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    base = 0x123450  # independent 16-bit partial hash = 0x1b1d
    record = QueryRequest(
        rob=RobPtr(0, 20, 0),
        lq=LqPtr(0, 3),
        paddr=base,
        data_valid=1,
        nc=1,
    )
    receipt = await env.issue_query(record, lane=0)
    assert receipt.fired and receipt.allocated
    record_resp = await env.receive_response(receipt)
    assert record_resp.valid == 1 and record_resp.nuke == 0

    same_line = base ^ 0x3F  # only paddr[5:0] changes
    same_line_probe = await env.issue_query(_probe(same_line, rob_value=10), lane=0)
    same_line_resp = await env.receive_response(same_line_probe)
    assert same_line_resp.valid == 1 and same_line_resp.nuke == 1

    different_hash = base ^ (1 << 6)
    different_hash_probe = await env.issue_query(
        _probe(different_hash, rob_value=10), lane=1
    )
    different_hash_resp = await env.receive_response(different_hash_probe)
    assert different_hash_resp.valid == 1 and different_hash_resp.nuke == 0

    # Toggling bits 32 and 21 cancels in the folded hash (both hash to 0x1b1d).
    folded_equal = base ^ (1 << 32) ^ (1 << 21)
    folded_probe = await env.issue_query(_probe(folded_equal, rob_value=10), lane=2)
    folded_resp = await env.receive_response(folded_probe)
    assert folded_resp.valid == 1 and folded_resp.nuke == 1

    high_toggle = base ^ (1 << 47)
    high_toggle_probe = await env.issue_query(_probe(high_toggle, rob_value=10), lane=0)
    high_toggle_resp = await env.receive_response(high_toggle_probe)
    assert high_toggle_resp.valid == 1 and high_toggle_resp.nuke == 0

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0


@pytest.mark.scenario("S-HASH-COLLISION")
async def test_hash_collision_matches_conservatively_while_other_hash_does_not(env):
    """Same 16-bit hash on a different cacheline still matches conservatively."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    base = 0x123450
    collision = 0x8133450  # toggles paddr[16] and paddr[27]; same hash 0x1b1d
    record = QueryRequest(
        rob=RobPtr(0, 20, 0),
        lq=LqPtr(0, 3),
        paddr=base,
        data_valid=1,
        nc=1,
    )
    receipt = await env.issue_query(record, lane=0)
    assert receipt.fired and receipt.allocated
    record_resp = await env.receive_response(receipt)
    assert record_resp.valid == 1 and record_resp.nuke == 0

    collision_probe = await env.issue_query(_probe(collision, rob_value=10), lane=1)
    collision_resp = await env.receive_response(collision_probe)
    assert collision_resp.valid == 1 and collision_resp.nuke == 1

    different_probe = await env.issue_query(_probe(base ^ (1 << 6), rob_value=10), lane=2)
    different_resp = await env.receive_response(different_probe)
    assert different_resp.valid == 1 and different_resp.nuke == 0

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0


@pytest.mark.scenario("S-RELEASE-EXISTING")
async def test_release_marks_existing_record_at_second_following_cycle_and_sticks(env):
    """Release sampled at N is visible to a query at N+2 and stays sticky."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    base = 0x123450
    record = QueryRequest(
        rob=RobPtr(0, 20, 0),
        lq=LqPtr(0, 4),
        paddr=base,
        data_valid=1,
        nc=0,
    )
    receipt = await env.issue_query(record, lane=0)
    assert receipt.fired and receipt.allocated
    record_resp = await env.receive_response(receipt)
    assert record_resp.valid == 1 and record_resp.nuke == 0

    before_release = await env.issue_query(_probe(base, rob_value=10), lane=0)
    before_release_resp = await env.receive_response(before_release)
    assert before_release_resp.valid == 1 and before_release_resp.nuke == 0

    release_cycle = await env.step(CycleInputs(release=Release(paddr=base)))
    assert release_cycle.outputs.resp_valid == (0, 0, 0)

    # Query sampled at N+1 still uses the pre-release visible state (nuke=0).
    first_probe = await env.issue_query(_probe(base, rob_value=10), lane=0)
    # Query sampled at N+2 uses the updated released state (nuke=1).
    second_probe = await env.issue_query(_probe(base, rob_value=10), lane=1)
    first_resp = await env.receive_response(first_probe)
    assert first_resp.valid == 1 and first_resp.nuke == 0
    second_resp = await env.receive_response(second_probe)
    assert second_resp.valid == 1 and second_resp.nuke == 1

    sticky_probe = await env.issue_query(_probe(base, rob_value=10), lane=2)
    sticky_resp = await env.receive_response(sticky_probe)
    assert sticky_resp.valid == 1 and sticky_resp.nuke == 1

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0


@pytest.mark.scenario("S-AGE-ROB")
async def test_rob_age_requires_strictly_older_query_pointer(env):
    """Nuke requires the stored ROB entry to be strictly later than the query."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    base = 0x123450
    record = QueryRequest(
        rob=RobPtr(0, 20, 0),
        lq=LqPtr(0, 3),
        paddr=base,
        data_valid=1,
        nc=1,
    )
    receipt = await env.issue_query(record, lane=0)
    assert receipt.fired and receipt.allocated
    record_resp = await env.receive_response(receipt)
    assert record_resp.valid == 1 and record_resp.nuke == 0

    older = await env.issue_query(_probe(base, rob_value=19), lane=1)
    older_resp = await env.receive_response(older)
    assert older_resp.valid == 1 and older_resp.nuke == 1

    same = await env.issue_query(_probe(base, rob_value=20), lane=2)
    same_resp = await env.receive_response(same)
    assert same_resp.valid == 1 and same_resp.nuke == 0

    younger = await env.issue_query(_probe(base, rob_value=21), lane=0)
    younger_resp = await env.receive_response(younger)
    assert younger_resp.valid == 1 and younger_resp.nuke == 0

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0


@pytest.mark.scenario("S-IDLE-HOLD")
async def test_idle_cycles_hold_records_and_return_pipeline_outputs_to_zero(env):
    """Idle cycles preserve a stored record while response/perf drain to idle."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    base = 0x123450
    record = QueryRequest(
        rob=RobPtr(0, 20, 0),
        lq=LqPtr(0, 3),
        paddr=base,
        data_valid=1,
        nc=1,
    )
    receipt = await env.issue_query(record, lane=0)
    assert receipt.fired and receipt.allocated
    record_resp = await env.receive_response(receipt)
    assert record_resp.valid == 1 and record_resp.nuke == 0

    for _ in range(4):
        snapshot = await env.step(env.idle_cycle())
        assert snapshot.outputs.resp_valid == (0, 0, 0)
        assert snapshot.outputs.lq_full == 0
        assert (snapshot.outputs.perf0 & 0x3C) == 0
        assert (snapshot.outputs.perf1 & 0x3C) == 0
    assert snapshot.outputs.perf0 == 0
    assert snapshot.outputs.perf1 == 0

    probe = await env.issue_query(_probe(base, rob_value=10), lane=1)
    probe_resp = await env.receive_response(probe)
    assert probe_resp.valid == 1 and probe_resp.nuke == 1

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0


@pytest.mark.scenario("S-PERF-0")
async def test_perf0_reports_fire_count_two_registers_later_with_high_bits_zero(env):
    """Three non-allocating fires appear on perf0 after the two-stage pipeline."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    no_need = QueryRequest(RobPtr(0, 5, 0), LqPtr(0, 0), 0x123450, 0, 0)

    fired = await env.step(CycleInputs(queries=(no_need, no_need, no_need)))
    assert fired.outputs.req_ready == (1, 1, 1)
    assert fired.outputs.resp_valid == (0, 0, 0)
    assert fired.outputs.perf0 == 0

    resp = await env.step(env.idle_cycle())
    assert resp.outputs.resp_valid == (1, 1, 1)
    assert resp.outputs.perf0 == 0

    counted = await env.step(env.idle_cycle())
    assert counted.outputs.perf0 == 3
    assert (counted.outputs.perf0 & 0x3C) == 0

    drained = await env.step(env.idle_cycle())
    assert drained.outputs.perf0 == 0

    # No record was allocated by the non-needEnqueue fires.
    probe = await env.issue_query(_probe(0x123450, rob_value=4), lane=0)
    probe_resp = await env.receive_response(probe)
    assert probe_resp.valid == 1 and probe_resp.nuke == 0

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0


@pytest.mark.scenario("S-PERF-1")
async def test_perf1_reports_valid_nuke_count_two_registers_later_with_high_bits_zero(env):
    """One positive and one negative nuke response produce perf1 count of one."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    base = 0x123450
    record = QueryRequest(
        rob=RobPtr(0, 20, 0),
        lq=LqPtr(0, 3),
        paddr=base,
        data_valid=1,
        nc=1,
    )
    receipt = await env.issue_query(record, lane=0)
    assert receipt.fired and receipt.allocated
    record_resp = await env.receive_response(receipt)
    assert record_resp.valid == 1 and record_resp.nuke == 0

    for _ in range(4):
        await env.step(env.idle_cycle())

    positive = _probe(base, rob_value=10)
    negative = _probe(base ^ (1 << 6), rob_value=10)
    query_cycle = await env.step(CycleInputs(queries=(positive, negative, None)))
    assert query_cycle.outputs.req_ready == (1, 1, 1)
    assert query_cycle.outputs.perf1 == 0

    response_cycle = await env.step(env.idle_cycle())
    assert response_cycle.outputs.resp_valid == (1, 1, 0)
    assert response_cycle.outputs.resp_nuke[0] == 1
    assert response_cycle.outputs.resp_nuke[1] == 0
    assert response_cycle.outputs.perf1 == 0

    first_pipe = await env.step(env.idle_cycle())
    assert first_pipe.outputs.perf1 == 0

    counted = await env.step(env.idle_cycle())
    assert counted.outputs.perf1 == 1
    assert (counted.outputs.perf1 & 0x3C) == 0

    drained = await env.step(env.idle_cycle())
    assert drained.outputs.perf1 == 0

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0
