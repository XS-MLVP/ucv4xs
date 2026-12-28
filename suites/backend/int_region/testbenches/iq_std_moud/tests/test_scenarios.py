"""Functional scenarios for the fixed IssueQueueStdMoud DUT."""

import pytest

from suites.backend.int_region.testbenches.iq_std_moud.checker import expected_payload, project
from suites.backend.int_region.testbenches.iq_std_moud.coverage import (
    sample_cancel_control,
    sample_flush,
    sample_response_exit,
)
from suites.backend.int_region.testbenches.iq_std_moud.env import record_issue_coverage
from suites.backend.int_region.testbenches.iq_std_moud.transactions import IssueRequest, FU_MOU, FU_STU


def _request(rob_value, *, port=0, src_state=1, psrc=0, **overrides):
    values = dict(
        uid=rob_value,
        port=port,
        fu_type=FU_STU,
        fu_op_type=0x100 + rob_value,
        rob_value=rob_value,
        rob_flag=0,
        rob_former=0,
        channel=rob_value & 0x7,
        psrc=psrc,
        src_type=1,
        src_state=src_state,
        is_rvc=rob_value & 1,
        reg_cache_idx=(rob_value + 3) & 0x3F,
        sq_first=rob_value & 1,
        sq_second=(rob_value >> 1) & 1,
        sq_value=rob_value & 0x3F,
    )
    values.update(overrides)
    return IssueRequest(**values)


def _identity(fields_or_request):
    if isinstance(fields_or_request, IssueRequest):
        return fields_or_request.identity
    return (
        fields_or_request["rob_flag"],
        fields_or_request["rob_value"],
        fields_or_request["rob_former"],
    )


async def _single_issue(env, request, timeout_cycles=20):
    cursor = env.mark()
    accepted = await env.offer(request)
    assert accepted.accepted_mask == (1 << request.port)
    traces = await env.wait_deq_since(cursor, expected=1, timeout_cycles=timeout_cycles)
    assert len(traces) == 1
    return env.deq_fields(traces[0].post)


@pytest.mark.scenario("S-IDENTITY")
async def test_identity(iq_std_moud_env, iq_std_moud_check):
    """The fixture must expose the registered compiled DUT, not a substitute."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    actual = {
        **env.native_identity(),
        "ready_bits": env.sample()["ready"].width,
        "deq_robidx_bits": env.sample()["deq"]["rob_value"].width,
    }
    expected = {
        "class": "DUTIssueQueueStdMoud",
        "simulator": "verilator",
        "ready_bits": 1,
        "deq_robidx_bits": 8,
    }
    ut_check("M-IDENTITY", expected=expected, actual=actual)


@pytest.mark.scenario("S-ENQ-READY")
async def test_enq_ready(iq_std_moud_env, iq_std_moud_check):
    """Shared ready accepts enq1, fills under blocking, then rejects overflow."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    first = _request(
        0x20,
        port=1,
        src_state=0,
        psrc=0x20,
        use_reg_cache=1,
        load_dep_0=3,
        load_dep_1=1,
        load_dep_2=2,
    )
    first_trace = await env.attempt_enqueue(first)
    ut_check(
        "M-ENQ-READY-SHARED",
        expected={"ready_pre": 1, "accepted_mask": 0b10},
        actual={
            "ready_pre": first_trace.pre["ready"].as_int(),
            "accepted_mask": first_trace.accepted_mask,
        },
    )

    accepted_requests = [first] if first_trace.accepted_mask else []
    for rob_value in range(0x21, 0x50):
        if len(accepted_requests) >= 16:
            break
        candidate = _request(
            rob_value,
            src_state=0,
            psrc=0x80 + rob_value,
            fu_type=FU_MOU if rob_value & 1 else FU_STU,
            use_reg_cache=rob_value & 1,
            load_dep_0=rob_value & 0x3,
            load_dep_1=(rob_value >> 2) & 0x3,
            load_dep_2=(rob_value >> 4) & 0x3,
        )
        trace = await env.attempt_enqueue(candidate)
        if trace.accepted_mask:
            accepted_requests.append(candidate)

    overflow = _request(0x7E, src_state=0, psrc=0x7E)
    overflow_trace = await env.attempt_enqueue(overflow)
    ut_check(
        "M-ENQ-READY-FULL",
        expected={"ready_pre": 0, "accepted_mask": 0, "observed_accepts_bounded": True},
        actual={
            "ready_pre": overflow_trace.pre["ready"].as_int(),
            "accepted_mask": overflow_trace.accepted_mask,
            "observed_accepts_bounded": 1 <= len(accepted_requests) < 32,
        },
    )

    wake_cursor = env.mark()
    observed_fields = []
    for index, item in enumerate(accepted_requests):
        await env.wakeup(item.psrc, cycles=1)
        traces = await env.wait_deq_since(
            wake_cursor,
            expected=index + 1,
            timeout_cycles=30,
        )
        assert len(traces) == index + 1, (
            f"accepted={len(accepted_requests)} index={index} "
            f"identity={item.identity} psrc={item.psrc} observed={len(traces)} "
            f"observed_ids={[_identity(env.deq_fields(t.post)) for t in traces]} "
            f"expected_ids={[r.identity for r in accepted_requests[:index + 1]]}"
        )
        observed_fields = [env.deq_fields(trace.post) for trace in traces]
    observed_ids = [_identity(fields) for fields in observed_fields]
    ut_check(
        "M-ENQ-READY-FULL",
        expected=[item.identity for item in accepted_requests],
        actual=observed_ids,
    )
    stable_keys = (
        "rob_flag",
        "rob_value",
        "rob_former",
        "channel",
        "fu_type",
        "fu_op_type",
        "is_rvc",
        "psrc",
        "sq_first",
        "sq_second",
        "sq_value",
        "lrq_valid",
        "lrq_sq_first",
        "lrq_sq_second",
        "lrq_sq_value",
    )
    ut_check(
        "M-ENQ-READY-FULL",
        expected=[
            {key: expected_payload(item)[key] for key in stable_keys}
            for item in accepted_requests
        ],
        actual=[
            {key: fields[key] for key in stable_keys}
            for fields in observed_fields
        ],
    )


@pytest.mark.scenario("S-ENQ1-ACCEPT")
async def test_enq1_accept(iq_std_moud_env, iq_std_moud_check):
    """A legal enq1 transaction is preserved and emitted once."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    request = _request(0x41, port=1, psrc=0x11, reg_cache_idx=0x09)
    actual = await _single_issue(env, request)
    expected = expected_payload(request)
    ut_check("M-ENQ1", expected=expected, actual=project(actual, expected))
    record_issue_coverage(actual, source_origin=0, order_decision=0)


@pytest.mark.scenario("S-ENQ-DUAL")
async def test_dual_enqueue(iq_std_moud_env, iq_std_moud_check):
    """Two same-cycle accepts produce exactly two distinct, correctly paired deqs."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    first = _request(0x10, port=0, psrc=0x0A)
    second = _request(0x11, port=1, psrc=0x0B)
    cursor = env.mark()
    trace = await env.offer_pair(first, second)
    assert trace.accepted_mask == 0b11
    traces = await env.wait_deq_since(cursor, expected=2, timeout_cycles=20)
    assert len(traces) == 2
    actual_fields = [env.deq_fields(trace.post) for trace in traces]
    actual = {
        _identity(fields): project(fields, expected_payload(first))
        for fields in actual_fields
    }
    expected = {
        first.identity: expected_payload(first),
        second.identity: expected_payload(second),
    }
    ut_check("M-ENQ-DUAL", expected=expected, actual=actual)
    for fields in actual_fields:
        record_issue_coverage(fields, source_origin=0, order_decision=0)
    quiet = await env.idle_cycles(2)
    ut_check("M-ENQ-DUAL", expected=[], actual=env.depth(quiet))


@pytest.mark.scenario("S-ISSUE-ELIGIBLE")
async def test_issue_eligible(iq_std_moud_env, iq_std_moud_check):
    """Both legal store-data classes issue; an unready source remains blocked."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    stu = _request(0x22, psrc=0x03, fu_type=FU_STU)
    stu_fields = await _single_issue(env, stu)

    await env.reset()
    mou = _request(0x23, psrc=0x04, fu_type=FU_MOU)
    mou_fields = await _single_issue(env, mou)
    ut_check(
        "M-ISSUE-ACCEPT",
        expected=[FU_STU, FU_MOU],
        actual=[stu_fields["fu_type"], mou_fields["fu_type"]],
    )
    record_issue_coverage(stu_fields, source_origin=0, order_decision=0)
    record_issue_coverage(mou_fields, source_origin=0, order_decision=0)

    await env.reset()
    blocked = _request(0x24, src_state=0, psrc=0x24)
    cursor = env.mark()
    await env.offer(blocked)
    await env.idle_cycles(5)
    observed = env.deq_traces[cursor:]
    ut_check("M-ISSUE-REJECT", expected=0, actual=len(observed))


@pytest.mark.scenario("S-ORDER")
async def test_oldest_eligible_order(iq_std_moud_env, iq_std_moud_check):
    """Oldest ready entry wins and a blocked middle entry is skipped."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    first = _request(0x30, psrc=0x31)
    blocked = _request(0x31, src_state=0, psrc=0x42)
    third = _request(0x32, psrc=0x33)

    cursor = env.mark()
    await env.offer(first)
    await env.offer(blocked)
    await env.offer(third)
    first_two = await env.wait_deq_since(cursor, expected=2, timeout_cycles=20)
    first_two_fields = [env.deq_fields(trace.post) for trace in first_two]
    first_two_ids = [_identity(fields) for fields in first_two_fields]
    ut_check(
        "M-ORDER-READY",
        expected=[first.identity, third.identity],
        actual=first_two_ids,
    )
    record_issue_coverage(first_two_fields[0], source_origin=0, order_decision=0)
    record_issue_coverage(first_two_fields[1], source_origin=0, order_decision=1)

    wake_cursor = env.mark()
    await env.wakeup(blocked.psrc)
    third_trace = await env.wait_deq_since(wake_cursor, expected=1, timeout_cycles=20)
    assert len(third_trace) == 1
    third_fields = env.deq_fields(third_trace[0].post)
    all_ids = [
        _identity(env.deq_fields(trace.post))
        for trace in env.deq_traces[cursor:]
    ]
    ut_check(
        "M-ORDER-BLOCKED",
        expected=[first.identity, third.identity, blocked.identity],
        actual=all_ids,
    )
    record_issue_coverage(third_fields, source_origin=1, order_decision=0)


@pytest.mark.scenario("S-PAYLOAD")
async def test_payload_preservation(iq_std_moud_env, iq_std_moud_check):
    """All exported identity, opcode, source-derived, and LRQ fields are preserved."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    request = _request(
        0x5A,
        fu_type=FU_MOU,
        fu_op_type=0xABC,
        rob_flag=1,
        rob_former=1,
        channel=6,
        psrc=0x27,
        src_type=1,
        is_rvc=1,
        reg_cache_idx=0x35,
        sq_first=1,
        sq_second=1,
        sq_value=0x31,
        load_dep_0=1,
        load_dep_1=0,
        load_dep_2=1,
    )
    actual = await _single_issue(env, request)
    expected = expected_payload(request)
    ut_check(
        "M-PAYLOAD-FIELDS",
        expected=expected,
        actual=project(actual, expected),
    )
    record_issue_coverage(actual, source_origin=0, order_decision=0)

    source_keys = (
        "data_source",
        "rf_bank_0",
        "rf_bank_1",
        "rf_bank_2",
        "rf_bank_3",
        "fp_read",
        "load_dep",
    )

    def compare_source(fields, source_expected):
        source_actual = {key: fields[key] for key in source_keys}
        expected_view = {key: source_expected[key] for key in source_keys}
        ut_check("M-PAYLOAD-SOURCE", expected=expected_view, actual=source_actual)
        record_issue_coverage(fields, source_origin=0, order_decision=0)

    compare_source(actual, expected)
    for variant in (
        _request(0x5B, psrc=0, src_type=1),
        _request(0x5C, psrc=0x22, src_type=0),
    ):
        await env.reset()
        variant_fields = await _single_issue(env, variant)
        compare_source(variant_fields, expected_payload(variant))


@pytest.mark.scenario("S-FLUSH")
async def test_flush_identity(iq_std_moud_env, iq_std_moud_check):
    """An exact ROB flush cancels one entry while another and a later entry survive."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    canceled = _request(0x60, port=0, src_state=0, psrc=0x61)
    survivor = _request(0x5F, port=1, src_state=0, psrc=0x62)
    accepted = await env.offer_pair(canceled, survivor)
    assert accepted.accepted_mask == 0b11

    cursor = env.mark()
    await env.flush(*canceled.identity, level=1)
    await env.wakeup(canceled.psrc)
    await env.wakeup(survivor.psrc)
    first = await env.wait_deq_since(cursor, expected=1, timeout_cycles=20)
    assert len(first) == 1
    survivor_fields = env.deq_fields(first[0].post)
    await env.idle_cycles(2)

    later = _request(0x62, psrc=0x63)
    later_cursor = env.mark()
    await env.offer(later)
    later_trace = await env.wait_deq_since(later_cursor, expected=1, timeout_cycles=20)
    assert len(later_trace) == 1
    later_fields = env.deq_fields(later_trace[0].post)

    observed_ids = [
        _identity(env.deq_fields(trace.post))
        for trace in env.deq_traces[cursor:]
    ]
    ut_check(
        "M-FLUSH-CANCELED",
        expected=[],
        actual=[identity for identity in observed_ids if identity == canceled.identity],
    )
    ut_check(
        "M-FLUSH-UNRELATED",
        expected=[survivor.identity, later.identity],
        actual=observed_ids,
    )
    sample_flush(True)
    sample_flush(False)
    record_issue_coverage(survivor_fields, source_origin=1, order_decision=0)
    record_issue_coverage(later_fields, source_origin=0, order_decision=0)


@pytest.mark.scenario("S-CANCEL-CONTROL")
async def test_unrelated_cancel_control(iq_std_moud_env, iq_std_moud_check):
    """An unrelated cancel input must not suppress a ready transaction."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    request = _request(0x70, psrc=0x70)
    cursor = env.mark()
    await env.offer(request)
    for _ in range(4):
        await env.cancel(og0_6=1)
        if env.deq_traces[cursor:]:
            break
    observed_traces = env.deq_traces[cursor:]
    observed_fields = [env.deq_fields(trace.post) for trace in observed_traces]
    observed = [_identity(fields) for fields in observed_fields]
    ut_check(
        "M-CANCEL-CONTROL",
        expected=[request.identity],
        actual=observed,
    )
    if observed_fields:
        record_issue_coverage(observed_fields[0], source_origin=0, order_decision=0)
    sample_cancel_control(True)


@pytest.mark.scenario("S-RESET")
async def test_reset(iq_std_moud_env, iq_std_moud_check):
    """Reset clears a queued entry and restores ready without stale output."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    reset_window = env.history[-4:]
    reset_outputs = [
        (
            trace.post["ready"].as_int(),
            trace.post["deq"]["valid"].as_int(),
            trace.post["lrq"]["valid"].as_int(),
        )
        for trace in reset_window
    ]
    assert reset_outputs[0][1:] == (0, 0)
    assert reset_outputs[1][1:] == (0, 0)

    stored = _request(0x25, src_state=0, psrc=0x25)
    await env.offer(stored)
    await env.reset()
    history_cursor = len(env.history)
    cursor = env.mark()
    await env.wakeup(stored.psrc, cycles=2)
    await env.idle_cycles(3)
    ut_check(
        "M-RESET",
        expected={"ready": 1, "stale_deq": 0, "stale_lrq": 0},
        actual={
            "ready": env.ready,
            "stale_deq": len(env.deq_traces[cursor:]),
            "stale_lrq": sum(
                trace.post["lrq"]["valid"].as_int()
                for trace in env.history[history_cursor:]
            ),
        },
    )


@pytest.mark.scenario("S-SOURCE-WAKEUP")
async def test_source_wakeup(iq_std_moud_env, iq_std_moud_check):
    """Wrong wakeup leaves the source blocked; matching wakeup enables issue."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    request = _request(0x80, src_state=0, psrc=0x2A, src_type=1)
    cursor = env.mark()
    await env.offer(request)
    await env.wakeup(request.psrc ^ 1, rf=True, cycles=3)
    await env.idle_cycles(2)
    ut_check(
        "M-SOURCE-MISMATCH",
        expected=0,
        actual=len(env.deq_traces[cursor:]),
    )

    await env.wakeup(request.psrc, rf=True, cycles=1)
    traces = await env.wait_deq_since(cursor, expected=1, timeout_cycles=20)
    assert len(traces) == 1
    fields = env.deq_fields(traces[0].post)
    ut_check(
        "M-SOURCE-MATCH",
        expected={"identity": request.identity, "fu_type": FU_STU},
        actual={"identity": _identity(fields), "fu_type": fields["fu_type"]},
    )
    record_issue_coverage(fields, source_origin=1, order_decision=0)

    await env.reset()
    delayed = _request(0x82, src_state=0, psrc=0x2C, reg_cache_idx=0x13)
    cursor = env.mark()
    accepted = await env.offer(delayed)
    assert accepted.accepted_mask == 1
    await env.wakeup_delayed(delayed.psrc, rf=True, cycles=1)
    delayed_traces = await env.wait_deq_since(cursor, expected=1, timeout_cycles=20)
    assert len(delayed_traces) == 1
    delayed_fields = env.deq_fields(delayed_traces[0].post)
    ut_check(
        "M-SOURCE-MATCH",
        expected={
            "identity": delayed.identity,
            "fu_type": delayed.fu_type,
        },
        actual={
            "identity": _identity(delayed_fields),
            "fu_type": delayed_fields["fu_type"],
        },
    )

    for source_index in range(1, 9):
        await env.reset()
        sourced = _request(
            0x83 + source_index,
            src_state=0,
            psrc=0x30 + source_index,
        )
        source_cursor = env.mark()
        await env.offer(sourced)
        await env.idle_cycles(2)
        await env.wakeup(
            sourced.psrc,
            rf=True,
            source_index=source_index,
            cycles=1,
        )
        sourced_traces = await env.wait_deq_since(
            source_cursor,
            expected=1,
            timeout_cycles=20,
        )
        assert len(sourced_traces) == 1
        sourced_fields = env.deq_fields(sourced_traces[0].post)
        ut_check(
            "M-SOURCE-MATCH",
            expected={
                "identity": sourced.identity,
                "fu_type": sourced.fu_type,
                "exu_source": source_index + 1,
            },
            actual={
                "identity": _identity(sourced_fields),
                "fu_type": sourced_fields["fu_type"],
                "exu_source": sourced_fields["exu_source"],
            },
        )


@pytest.mark.scenario("S-WAKEUP-LRQ")
async def test_wakeup_lrq(iq_std_moud_env, iq_std_moud_check):
    """A store-data issue carries one matching LRQ wakeup and quiet cycles do not."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    request = _request(0x90, psrc=0x09, sq_first=1, sq_second=1, sq_value=0x2D)
    cursor = env.mark()
    await env.offer(request)
    traces = await env.wait_deq_since(cursor, expected=1, timeout_cycles=20)
    assert len(traces) == 1
    fields = env.deq_fields(traces[0].post)
    ut_check(
        "M-LRQ-MATCH",
        expected={
            "identity": request.identity,
            "lrq_valid": 1,
            "sq_first": request.sq_first,
            "sq_second": request.sq_second,
            "sq_value": request.sq_value,
        },
        actual={
            "identity": _identity(fields),
            "lrq_valid": fields["lrq_valid"],
            "sq_first": fields["lrq_sq_first"],
            "sq_second": fields["lrq_sq_second"],
            "sq_value": fields["lrq_sq_value"],
        },
    )

    quiet = await env.idle_cycles(3)
    ut_check(
        "M-LRQ-QUIET",
        expected=[0, 0, 0],
        actual=[trace.post["lrq"]["valid"].as_int() for trace in quiet],
    )
    record_issue_coverage(fields, source_origin=0, order_decision=0)


@pytest.mark.scenario("S-RESPONSE")
async def test_response_lifecycle(iq_std_moud_env, iq_std_moud_check):
    """Terminal responses prevent duplicate issue; failure retries and success retires."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    request = _request(0xA0, psrc=0x0A)
    cursor = env.mark()
    await env.offer(request)
    first = await env.wait_deq_since(cursor, expected=1, timeout_cycles=20)
    assert len(first) == 1
    first_id = _identity(env.deq_fields(first[0].post))

    quiet = await env.idle_cycles(5)
    ut_check(
        "M-RESPONSE-NO-DUP",
        expected=0,
        actual=len(env.depth(quiet)),
    )
    sample_response_exit(0)

    retry_cursor = env.mark()
    await env.response(failed=True)
    retried = await env.wait_deq_since(retry_cursor, expected=1, timeout_cycles=20)
    assert len(retried) == 1
    retried_fields = env.deq_fields(retried[0].post)
    retried_id = _identity(retried_fields)
    ut_check(
        "M-RESPONSE-RETRY",
        expected=[first_id, first_id],
        actual=[first_id, retried_id],
    )
    sample_response_exit(1)
    record_issue_coverage(retried_fields, source_origin=0, order_decision=0)

    await env.idle_cycles(5)
    final_cursor = env.mark()
    await env.response(final_success=True)
    await env.idle_cycles(5)
    old_retries = len(env.deq_traces[final_cursor:])

    new_request = _request(0xA1, psrc=0x0B)
    new_fields = await _single_issue(env, new_request)
    ut_check(
        "M-RESPONSE-UNTIL-SUCCESS",
        expected={"old_retries": 0, "new_issue": new_request.identity},
        actual={
            "old_retries": old_retries,
            "new_issue": _identity(new_fields),
        },
    )
    sample_response_exit(2)
    record_issue_coverage(new_fields, source_origin=0, order_decision=0)

    await env.reset()
    for rob_value in range(0xA2, 0xAE):
        await env.offer(_request(rob_value, src_state=0, psrc=0x40 + rob_value))
    fallback = _request(0xB0, psrc=0x33)
    fallback_cursor = env.mark()
    await env.offer(fallback)
    fallback_issues = await env.wait_deq_since(
        fallback_cursor,
        expected=1,
        timeout_cycles=20,
    )
    assert len(fallback_issues) == 1
    fallback_fields = env.deq_fields(fallback_issues[0].post)
    ut_check(
        "M-RESPONSE-RETRY",
        expected=fallback.identity,
        actual=_identity(fallback_fields),
    )
    held = await env.idle_cycles(6)
    ut_check("M-RESPONSE-NO-DUP", expected=0, actual=len(env.depth(held)))
    completion_cursor = env.mark()
    await env.response(final_success=True)
    await env.idle_cycles(3)
    ut_check(
        "M-RESPONSE-UNTIL-SUCCESS",
        expected=0,
        actual=len(env.deq_traces[completion_cursor:]),
    )

    await env.reset()
    for rob_value in range(0xC0, 0xCE):
        await env.offer(
            _request(
                rob_value,
                src_state=0,
                psrc=0x60 + (rob_value - 0xC0),
            )
        )
    enq_retained = _request(0xD0, psrc=0x34)
    enq_cursor = env.mark()
    await env.offer(enq_retained)
    enq_issues = await env.wait_deq_since(enq_cursor, expected=1, timeout_cycles=20)
    assert len(enq_issues) == 1
    enq_fields = env.deq_fields(enq_issues[0].post)
    ut_check(
        "M-RESPONSE-RETRY",
        expected=enq_retained.identity,
        actual=_identity(enq_fields),
    )
    enq_held = await env.idle_cycles(6)
    ut_check("M-RESPONSE-NO-DUP", expected=0, actual=len(env.depth(enq_held)))
    enq_completion_cursor = env.mark()
    await env.response(final_success=True)
    await env.idle_cycles(3)
    ut_check(
        "M-RESPONSE-UNTIL-SUCCESS",
        expected=0,
        actual=len(env.deq_traces[enq_completion_cursor:]),
    )
    await env.reset()
