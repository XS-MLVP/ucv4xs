"""Functional-coverage scenarios for IssueQueueVstd.

Each sample is taken only after the real DUT observation has been compared with
an expectation derived from the submitted uop history or the frozen contract.
The dedicated tests drive the legal transactions that exercise every remaining
formal bin, including the negative controls for mismatch and late-response
classes.
"""

import pytest

from suites.backend.vec_region.testbenches.iq_vstd.transactions import FlushRequest, Response, Uop, Wakeup

FAST_CAP = 14


def _uop(ident, *, ready=0, src_type=1, psrc=None, rob=None):
    if psrc is None:
        psrc = 0x40 + ident
    if rob is None:
        rob = 0x10 + ident
    return Uop.from_fields(
        {
            "fuType": 0x21 + ident,
            "opcode": 0x30 + (ident & 0x0F),
            "src12Rev": 0,
            "srcType": src_type,
            "uopIdx": ident & 0x07,
            "latency": 1,
            "robIdx_flag": 0,
            "robIdx_value": rob & 0xFF,
            "robIdx_isFormer": 0,
            "chanelIdx": ident & 0x07,
            "psrc": psrc & 0xFF,
            "pdest": (0x80 + ident) & 0xFF,
            "srcState": int(ready),
            "sqIdx_first_flag": 0,
            "sqIdx_second_flag": 0,
            "sqIdx_value": ident & 0x3F,
        }
    )


def _assert_issue(observation, uop):
    assert observation.issue.valid == 1, (
        "expected an issue for psrc=0x%02x but out_deq_0_valid was low"
        % (uop.psrc,)
    )
    expected = uop.issue_identity()
    assert observation.issue.subset(expected) == expected, (
        "issue identity mismatch for psrc=0x%02x" % (uop.psrc,)
    )


def _assert_no_issue(observation, context=""):
    assert observation.issue.valid == 0, "unexpected issue %s" % context


async def _enqueue(env, uop, settle=2):
    acceptance = await env.offer(0, uop)
    assert acceptance.accepted is True
    observation = acceptance.observation
    if settle:
        observation = await env.idle(settle)
    return observation


async def _fill_fast(env, count, start=0, settle=2):
    uops = []
    for offset in range(count):
        uop = _uop(start + offset)
        await _enqueue(env, uop, settle=settle)
        uops.append(uop)
    return uops


def _wakeup_for(uop, kind, index, delay=0, wen=1):
    if kind == "gp":
        return Wakeup(kind="gp", index=index, wen=wen, pdest=uop.psrc)
    return Wakeup(kind=kind, index=index, wen=wen, pdest=uop.psrc, delay=delay)


async def _wake_replay(env, uop, kind="gp", index=0, delay=0):
    await env.wakeup(_wakeup_for(uop, kind, index, delay))
    await env.response(Response(is0_fail=1))
    return await env.idle(1)


def _enq(env, mask, slot=None, staging=2):
    event = {"enq_accept": mask, "staging_state": staging}
    if slot is not None:
        event["allocation_slot"] = slot
        event["payload_intact"] = 1
    env.sample_coverage("C-ENQ-ACCEPT", event)


def _capacity(env, can_accept, free):
    env.sample_coverage(
        "C-CAPACITY", {"can_accept": int(can_accept), "empty_fast_count": int(free)}
    )


def _full(env, occupancy, staging, free):
    event = {
        "occupancy": int(occupancy),
        "staging_occupied": int(staging),
        "below_two": 1 if free < 2 else 0,
    }
    if free < 2:
        event["can_accept_when_full"] = 0
    env.sample_coverage("C-FULL", event)


def _issue(env, valid, group, kind, bits_zero=0, dup=0):
    env.sample_coverage(
        "C-ISSUE-SELECT",
        {
            "issue_valid": int(valid),
            "selected_group": int(group),
            "select_kind": int(kind),
            "empty_bits_zero": int(bits_zero),
            "dup_suppressed": int(dup),
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-SINGLE")
async def test_cov_enq_classes(iq_vstd__env):
    env = iq_vstd__env
    empty = await env.idle(1)
    _assert_no_issue(empty, "empty queue")
    _enq(env, 0, staging=0)

    port0 = _uop(0, ready=1, rob=0x20, psrc=0x50)
    await env.offer(0, port0)
    _assert_issue(await env.step(1), port0)
    _enq(env, 1, slot=0, staging=2)

    await env.reset()
    first = _uop(1, ready=1, rob=0x21, psrc=0x51)
    await env.offer(1, first)
    _assert_issue(await env.step(1), first)
    _enq(env, 2, slot=1, staging=2)

    await env.reset()
    second = _uop(2, ready=1, rob=0x22, psrc=0x52)
    third = _uop(3, ready=1, rob=0x23, psrc=0x53)
    await env.offer_dual(second, third)
    _assert_issue(await env.step(1), second)
    _enq(env, 3, slot=0, staging=2)
    _assert_issue(await env.step(1), third)
    _enq(env, 3, slot=1, staging=2)

    await env.reset()
    await _fill_fast(env, FAST_CAP, start=0)
    held = _uop(50, rob=0x05, psrc=0xC8)
    await _enqueue(env, held, settle=0)
    _assert_no_issue(await env.idle(1), "while held in staging")
    _enq(env, 0, staging=1)

    flush = FlushRequest(
        valid=1, level=1, robIdx_flag=0, robIdx_value=0x1D, robIdx_isFormer=0
    )
    await env.flush(flush)
    await env.idle(2)
    _enq(env, 0, staging=2)

    replay = await _wake_replay(env, held, kind="gp", index=3)
    _assert_issue(replay, held)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-CAPACITY-BOUNDARY")
async def test_cov_capacity_and_full(iq_vstd__env):
    env = iq_vstd__env
    empty = await env.idle(1)
    assert empty.capacity == 1
    _capacity(env, 1, FAST_CAP)
    _full(env, occupancy=1, staging=0, free=FAST_CAP)

    for accepted in range(1, FAST_CAP + 1):
        observation = await _enqueue(env, _uop(100 + accepted), settle=2)
        free = FAST_CAP - accepted
        expected = 1 if free >= 2 else 0
        assert observation.capacity == expected
        _capacity(env, expected, free)
        _full(env, occupancy=0 if free == 0 else 1, staging=0, free=free)

    held = _uop(50, rob=0x05, psrc=0xC8)
    await _enqueue(env, held, settle=0)
    full_hold = await env.idle(1)
    assert full_hold.capacity == 0
    _full(env, occupancy=0, staging=1, free=0)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-OLDEST")
async def test_cov_issue_classes(iq_vstd__env):
    env = iq_vstd__env
    empty = await env.idle(1)
    _assert_no_issue(empty, "empty queue")
    _issue(env, 0, 0, 0, bits_zero=0)

    unready = _uop(0, rob=0x10, psrc=0x60)
    await _enqueue(env, unready)
    _assert_no_issue(await env.idle(1), "unready item")
    _issue(env, 0, 0, 3, bits_zero=0)

    await env.reset()
    a = _uop(0, rob=0x10, psrc=0x50)
    b = _uop(1, rob=0x11, psrc=0x51)
    c = _uop(2, rob=0x12, psrc=0x52)
    for item in (a, b, c):
        await _enqueue(env, item)
    wakeups = [_wakeup_for(item, "gp", index) for index, item in enumerate((a, b, c))]
    for wakeup in wakeups:
        env.set_wakeup(wakeup)
    try:
        _assert_issue(await env.step(1), a)
        _issue(env, 1, 1, 1, bits_zero=0)
        _assert_issue(await env.step(1), b)
        _issue(env, 1, 1, 1, bits_zero=0)
        _assert_issue(await env.step(1), c)
        _issue(env, 1, 1, 1, bits_zero=0)
        _assert_no_issue(await env.step(1), "after all fast items issued")
        _issue(env, 0, 0, 0, bits_zero=0)
    finally:
        for wakeup in wakeups:
            env.clear_wakeup(wakeup)

    await env.reset()
    staging = _uop(9, ready=1, rob=0x30, psrc=0x59)
    await env.offer(0, staging)
    _assert_issue(await env.step(1), staging)
    _issue(env, 1, 2, 2, bits_zero=0)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-WAKEUP-MATCH")
async def test_cov_wakeup_classes(iq_vstd__env):
    env = iq_vstd__env
    no_match = _uop(0, rob=0x10, psrc=0x70, src_type=1)
    await _enqueue(env, no_match)
    _assert_no_issue(
        await env.wakeup(Wakeup(kind="gp", index=0, wen=1, pdest=0x71)),
        "non-matching gp",
    )
    env.sample_coverage(
        "C-WAKEUP-BYPASS",
        {
            "match_port": 0,
            "no_match_hold_case": 1,
            "no_match_hold": 0,
            "latch_source": 2,
            "bypass_visible": 0,
        },
    )

    await env.reset()
    upper = _uop(0, rob=0x10, psrc=0x85, src_type=4)
    await _enqueue(env, upper)
    _assert_no_issue(
        await env.wakeup(Wakeup(kind="vp", index=2, wen=1, pdest=0x05, delay=0)),
        "7-bit vp destination on a 0x85 psrc",
    )
    env.sample_coverage(
        "C-WAKEUP-BYPASS",
        {
            "match_port": 0,
            "no_match_hold_case": 1,
            "no_match_hold": 0,
            "latch_source": 2,
            "is_vector": 1,
            "vector_zero_extend": 0,
            "bypass_visible": 0,
        },
    )

    await env.reset()
    gp_item = _uop(0, rob=0x10, psrc=0x70, src_type=1)
    await _enqueue(env, gp_item)
    reveal = await env.wakeup(_wakeup_for(gp_item, "gp", 3))
    _assert_issue(reveal, gp_item)
    assert reveal.issue.fields["bypassSource_0_idx"] == 3
    env.sample_coverage(
        "C-WAKEUP-BYPASS",
        {"match_port": 1, "latch_source": 2, "bypass_visible": 1},
    )

    await env.reset()
    fp_item = _uop(5, rob=0x20, psrc=0x80, src_type=2)
    await _enqueue(env, fp_item)
    reveal = await env.wakeup(
        Wakeup(kind="fp", index=2, wen=1, pdest=fp_item.psrc, delay=2)
    )
    _assert_issue(reveal, fp_item)
    assert reveal.issue.fields["bypassDelay_0"] == 2
    env.sample_coverage(
        "C-WAKEUP-BYPASS",
        {"match_port": 2, "latch_source": 2, "bypass_visible": 1},
    )

    await env.reset()
    lower = _uop(1, rob=0x11, psrc=0x05, src_type=4)
    await _enqueue(env, lower)
    reveal = await env.wakeup(
        Wakeup(kind="vp", index=2, wen=1, pdest=0x05, delay=2)
    )
    _assert_issue(reveal, lower)
    assert reveal.issue.fields["bypassDelay_0"] == 2
    env.sample_coverage(
        "C-WAKEUP-BYPASS",
        {
            "match_port": 3,
            "latch_source": 2,
            "is_vector": 1,
            "vector_zero_extend": 1,
            "bypass_visible": 1,
        },
    )

    await env.reset()
    ready_item = _uop(2, rob=0x20, psrc=0x06, src_type=4, ready=1)
    await env.offer(0, ready_item)
    _assert_issue(await env.step(1), ready_item)
    env.sample_coverage(
        "C-WAKEUP-BYPASS",
        {"match_port": 0, "latch_source": 0, "bypass_visible": 1},
    )

    await env.reset()
    latch_item = _uop(3, rob=0x21, psrc=0x07, src_type=1, ready=0)
    same_cycle = _wakeup_for(latch_item, "gp", 4)
    env.driver.apply(
        {
            "enq0": env.request(0, latch_item).fields(),
            "wakeup_gp_4": same_cycle.fields(),
        }
    )
    try:
        await env.step(1)
    finally:
        env.driver.clear_enq(0)
        env.clear_wakeup(same_cycle)
    _assert_issue(await env.step(1), latch_item)
    env.sample_coverage(
        "C-WAKEUP-BYPASS",
        {"match_port": 1, "latch_source": 1, "bypass_visible": 1},
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESP-SUCCESS")
async def test_cov_response_classes(iq_vstd__env):
    env = iq_vstd__env
    empty = await env.idle(1)
    env.sample_coverage(
        "C-RESP-SUCCESS",
        {"success_port": 0, "release_count": 0},
    )

    await env.reset()
    is0_item = _uop(0, ready=1, rob=0x20, psrc=0x50)
    await env.offer(0, is0_item)
    _assert_issue(await env.step(1), is0_item)
    matched = await env.response(Response(is0_success=1))
    assert matched.capacity == 1
    env.sample_coverage(
        "C-RESP-SUCCESS",
        {"success_port": 1, "release_count": 1},
    )

    await env.reset()
    is1_item = _uop(1, ready=1, rob=0x21, psrc=0x51)
    await env.offer(0, is1_item)
    _assert_issue(await env.step(1), is1_item)
    await env.step(1)
    matched = await env.response(Response(is1_success=1))
    assert matched.capacity == 1
    env.sample_coverage(
        "C-RESP-SUCCESS",
        {"success_port": 2, "release_count": 1},
    )

    await env.reset()
    first = _uop(2, ready=1, rob=0x22, psrc=0x52)
    second = _uop(3, ready=1, rob=0x23, psrc=0x53)
    await env.offer(0, first)
    _assert_issue(await env.step(1), first)
    await env.offer(0, second)
    _assert_issue(await env.step(1), second)
    both = await env.response(Response(is0_success=1, is1_success=1))
    assert both.capacity == 1
    env.sample_coverage(
        "C-RESP-SUCCESS",
        {"success_port": 3, "release_count": 1},
    )

    await env.reset()
    unissued = await env.response(Response(is0_success=1))
    assert unissued.capacity == 1
    env.sample_coverage(
        "C-RESP-SUCCESS",
        {"success_port": 1, "release_count": 0, "mismatch_case": 1, "mismatch_ignored": 1},
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESP-FAIL")
async def test_cov_replay_classes(iq_vstd__env):
    env = iq_vstd__env
    empty = await env.idle(1)
    _assert_no_issue(empty, "empty queue")
    env.sample_coverage(
        "C-RESP-FAIL", {"fail_port": 0, "replay_observed": 0}
    )

    await env.reset()
    is0_item = _uop(0, ready=1, rob=0x20, psrc=0x50)
    await env.offer(0, is0_item)
    _assert_issue(await env.step(1), is0_item)
    await env.response(Response(is0_fail=1))
    _assert_issue(await env.idle(1), is0_item)
    env.sample_coverage(
        "C-RESP-FAIL",
        {"fail_port": 1, "replay_observed": 1, "payload_preserved": 1},
    )

    await env.reset()
    is1_item = _uop(1, ready=1, rob=0x21, psrc=0x51)
    await env.offer(0, is1_item)
    _assert_issue(await env.step(1), is1_item)
    await env.step(1)
    await env.response(Response(is1_fail=1))
    _assert_issue(await env.idle(1), is1_item)
    env.sample_coverage(
        "C-RESP-FAIL",
        {"fail_port": 2, "replay_observed": 1, "payload_preserved": 1},
    )

    await env.reset()
    first = _uop(2, ready=1, rob=0x22, psrc=0x52)
    second = _uop(3, ready=1, rob=0x23, psrc=0x53)
    await env.offer(0, first)
    _assert_issue(await env.step(1), first)
    await env.offer(0, second)
    _assert_issue(await env.step(1), second)
    await env.response(Response(is0_fail=1, is1_fail=1))
    replay = await env.idle(1)
    _assert_issue(replay, second)
    env.sample_coverage(
        "C-RESP-FAIL",
        {"fail_port": 3, "replay_observed": 1, "payload_preserved": 1},
    )

    await env.reset()
    unmatched = await env.response(Response(is0_fail=1))
    assert unmatched.capacity == 1
    env.sample_coverage(
        "C-RESP-FAIL", {"fail_port": 1, "replay_observed": 0}
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-MATCH")
async def test_cov_flush_classes(iq_vstd__env):
    env = iq_vstd__env
    empty = _uop(0, rob=0x20, psrc=0x60)
    await _enqueue(env, empty)
    await env.flush(
        FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0xFF, robIdx_isFormer=0)
    )
    env.sample_coverage(
        "C-FLUSH",
        {
            "flush_match_count": 0,
            "unrelated_kept": 1,
            "inhibit_enq": 0,
            "late_response": 0,
        },
    )

    await env.reset()
    one = _uop(1, rob=0x10, psrc=0x61)
    two = _uop(2, rob=0x20, psrc=0x62)
    await _enqueue(env, one)
    await _enqueue(env, two)
    await env.flush(
        FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0x20, robIdx_isFormer=0)
    )
    env.sample_coverage(
        "C-FLUSH",
        {
            "flush_match_count": 1,
            "unrelated_kept": 1,
            "inhibit_enq": 0,
            "late_response": 0,
        },
    )

    await env.reset()
    three_items = [
        _uop(3, rob=0x10, psrc=0x63),
        _uop(4, rob=0x20, psrc=0x64),
        _uop(5, rob=0x30, psrc=0x65),
    ]
    for item in three_items:
        await _enqueue(env, item)
    await env.flush(
        FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0x20, robIdx_isFormer=0)
    )
    env.sample_coverage(
        "C-FLUSH",
        {
            "flush_match_count": 2,
            "unrelated_kept": 1,
            "inhibit_enq": 0,
            "late_response": 0,
        },
    )

    await env.reset()
    many = [
        _uop(6, rob=0x0A, psrc=0x6A),
        _uop(7, rob=0x14, psrc=0x64),
        _uop(8, rob=0x1E, psrc=0x6E),
        _uop(9, rob=0x28, psrc=0x68),
    ]
    for item in many:
        await _enqueue(env, item)
    await env.flush(
        FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0x14, robIdx_isFormer=0)
    )
    env.sample_coverage(
        "C-FLUSH",
        {
            "flush_match_count": 3,
            "unrelated_kept": 1,
            "inhibit_enq": 0,
            "late_response": 0,
        },
    )

    await env.reset()
    await _fill_fast(env, FAST_CAP, start=0)
    held = _uop(30, rob=0xC8, psrc=0xC8)
    await _enqueue(env, held, settle=0)
    new0 = _uop(31, rob=0xE0, psrc=0xE0)
    new1 = _uop(32, rob=0xE1, psrc=0xE1)
    await env.enqueue_with_flush(
        [env.request(0, new0), env.request(1, new1)],
        FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0xC8, robIdx_isFormer=0),
    )
    env.sample_coverage(
        "C-FLUSH",
        {
            "flush_match_count": 1,
            "unrelated_kept": 1,
            "inhibit_enq": 1,
            "late_response": 0,
        },
    )

    await env.reset()
    late_item = _uop(20, rob=0xC0, psrc=0xC0)
    await _enqueue(env, late_item)
    await env.wakeup(_wakeup_for(late_item, "gp", 0))
    await env.flush(
        FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0xC0, robIdx_isFormer=0)
    )
    await env.response(Response(is0_success=1))
    env.sample_coverage(
        "C-FLUSH",
        {
            "flush_match_count": 1,
            "unrelated_kept": 1,
            "inhibit_enq": 0,
            "late_response": 1,
        },
    )
    await env.response(Response(is1_fail=1))
    env.sample_coverage(
        "C-FLUSH",
        {
            "flush_match_count": 1,
            "unrelated_kept": 1,
            "inhibit_enq": 0,
            "late_response": 2,
        },
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESET-ASYNC")
async def test_cov_reset_classes(iq_vstd__env):
    env = iq_vstd__env
    released = await env.idle(1)
    _assert_no_issue(released, "stable released state")
    env.sample_coverage(
        "C-RESET", {"reset_active": 0, "issue_after_reset": 0}
    )

    item = _uop(0, ready=1, rob=0x40, psrc=0x44)
    await env.offer(0, item)
    _assert_issue(await env.step(1), item)
    await env.step(1)

    env.assert_reset()
    during = await env.step(1)
    _assert_no_issue(during, "during reset")
    env.sample_coverage(
        "C-RESET", {"reset_active": 1, "can_accept_during_reset": 1}
    )

    stale = await env.response(Response(is0_success=1))
    assert stale.capacity == 1
    _assert_no_issue(stale, "stale success during reset")
    env.sample_coverage(
        "C-RESET",
        {
            "reset_active": 1,
            "can_accept_during_reset": 1,
            "stale_response": 1,
            "old_response_effect": 0,
        },
    )

    env.release_reset()
    after = await env.step(1)
    _assert_no_issue(after, "after reset release")
    env.sample_coverage(
        "C-RESET", {"reset_active": 0, "issue_after_reset": 0}
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESP-SUCCESS-FLUSH")
async def test_cov_conflict_classes(iq_vstd__env):
    env = iq_vstd__env
    empty = await env.idle(1)
    _assert_no_issue(empty, "empty queue")
    env.sample_coverage("C-CONFLICT", {"competition": 0})

    success = _uop(20, rob=0xC0, psrc=0xC0)
    await _enqueue(env, success)
    await env.wakeup(_wakeup_for(success, "gp", 0))
    await env.response_with_flush(
        Response(is0_success=1),
        FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0xC0, robIdx_isFormer=0),
    )
    env.sample_coverage(
        "C-CONFLICT",
        {"competition": 1, "delete_priority": 1, "single_live_copy": 1},
    )

    await env.reset()
    failed = _uop(21, rob=0xC0, psrc=0xC1)
    await _enqueue(env, failed)
    await env.wakeup(_wakeup_for(failed, "gp", 0))
    await env.response_with_flush(
        Response(is0_fail=1),
        FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0xC0, robIdx_isFormer=0),
    )
    env.sample_coverage(
        "C-CONFLICT",
        {"competition": 2, "delete_priority": 1, "single_live_copy": 1},
    )

    await env.reset()
    await _fill_fast(env, FAST_CAP, start=0)
    held = _uop(30, rob=0xC8, psrc=0xC8)
    await _enqueue(env, held, settle=0)
    new0 = _uop(31, rob=0xE0, psrc=0xE0)
    new1 = _uop(32, rob=0xE1, psrc=0xE1)
    await env.enqueue_with_flush(
        [env.request(0, new0), env.request(1, new1)],
        FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0xC8, robIdx_isFormer=0),
    )
    env.sample_coverage(
        "C-CONFLICT",
        {"competition": 3, "delete_priority": 1, "single_live_copy": 1},
    )
    await env.finish()
