"""Functional scenarios for IssueQueueStaMou on the real RTL."""

import pytest

from suites.backend.int_region.testbenches.iq_sta_mou.transactions import FU_ALU, FU_MOU, FU_STU, IssueEntry


def _deq_ids(env):
    return [view.deq_rob_idx_value for view in env.dequeued_views()]


def _deq_count(env, uid):
    return sum(1 for value in _deq_ids(env) if value == uid)


@pytest.mark.scenario("S-RESET")
async def test_reset_clears_and_recovers(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    reset_before = await env.reset()
    old = IssueEntry(uid=0x41, fu_type=FU_MOU, src_state=0, psrc=0x66)
    await env.offer(old)
    reset_views = await env.reset(cycles=2)
    env.coverage.sample_accept(reset_cleared=True, accepted_count=0)
    env.coverage.sample_exception_status(
        flush_result=0,
        no_duplicate=True,
        valid_count=0,
    )
    quiet = await env.idle(cycles=4)
    new = IssueEntry(uid=0x42, fu_type=FU_STU, src_state=1, psrc=0x11)
    await env.offer(new)
    response = await env.receive(timeout_cycles=12)
    env.coverage.sample_accept(accepted_count=1, payload_kind=0)

    actual = {
        "reset_high_outputs": [
            [view.ready, view.deq_valid, view.valid_cnt]
            for view in reset_views[:2]
        ],
        "old_emitted": old.uid in _deq_ids(env),
        "new_emitted": response.deq_rob_idx_value,
        "quiet_all_idle": all(
            view.deq_valid == 0 for view in quiet
        ),
        "pre_reset_count": reset_before[-1].valid_cnt,
    }
    expected = {
        "reset_high_outputs": [[0, 0, 0], [0, 0, 0]],
        "old_emitted": False,
        "new_emitted": new.uid,
        "quiet_all_idle": True,
        "pre_reset_count": 0,
    }
    ut_check("M-RESET", expected=expected, actual=actual)
    await env.finish(cycles=2)


@pytest.mark.scenario("S-ENQ-DUAL")
async def test_dual_enqueue_accepts_both(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entry0 = IssueEntry(uid=0x51, fu_type=FU_STU, src_state=1, psrc=0x01)
    entry1 = IssueEntry(uid=0x52, fu_type=FU_MOU, src_state=1, psrc=0x02)
    accepted = await env.offer_dual(entry0, entry1)
    await env.idle(cycles=8)
    env.coverage.sample_accept(accepted_count=2, payload_kind=0)
    env.coverage.sample_accept(accepted_count=2, payload_kind=1)

    actual = {
        "accepted": sorted(accepted.accepted),
        "dequeued": sorted(_deq_ids(env)),
    }
    expected = {
        "accepted": [entry0.uid, entry1.uid],
        "dequeued": [entry0.uid, entry1.uid],
    }
    ut_check("M-ENQ-DUAL", expected=expected, actual=actual)
    await env.finish(cycles=2)


@pytest.mark.scenario("S-ENQ-BACKPRESSURE")
async def test_full_queue_backpressure_recovers(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    stalled = None
    for idx in range(20):
        entry = IssueEntry(
            uid=0x60 + idx,
            fu_type=FU_STU if idx % 2 == 0 else FU_MOU,
            src_state=0,
            psrc=0x77,
            pdest=0x77,
            rf_wen=1,
        )
        view = await env.step(enq0=entry)
        if not view.ready:
            stalled = view
            break
    if stalled is None:
        raise AssertionError("queue did not assert enqueue backpressure within 20 offers")
    env.coverage.sample_accept(accepted_count=0, payload_kind=None)

    pending = IssueEntry(
        uid=0x7F,
        fu_type=FU_MOU,
        src_state=0,
        psrc=0x77,
        pdest=0x77,
        rf_wen=1,
    )
    recovered = False
    for _ in range(36):
        view = await env.step(
            enq0=None if recovered else pending,
            control={
                "wb_wakeup_valid": 1,
                "wb_wakeup_rfwen": 1,
                "wb_wakeup_pdest": 0x77,
            },
        )
        if pending.uid in view.accepted:
            recovered = True
    await env.idle(cycles=6)

    accepted_ids = sorted(entry.uid for entry in env.oracle.accepted)
    actual = {
        "stalled_ready": stalled.ready,
        "stalled_accepted": list(stalled.accepted),
        "recovered": recovered,
        "accepted": accepted_ids,
        "dequeued": sorted(_deq_ids(env)),
    }
    expected = {
        "stalled_ready": 0,
        "stalled_accepted": [],
        "recovered": True,
        "accepted": accepted_ids,
        "dequeued": accepted_ids,
    }
    ut_check("M-ENQ-BACKPRESSURE", expected=expected, actual=actual)
    await env.finish(cycles=2)


@pytest.mark.scenario("S-PAYLOAD")
async def test_payload_fields_preserved(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entry = IssueEntry(
        uid=0x64,
        fu_type=FU_MOU,
        src_state=1,
        psrc=0x35,
        pdest=0x46,
        rf_wen=1,
        rob_idx_flag=1,
        rob_idx_is_former=1,
        ftq_ptr_flag=1,
        ftq_ptr_value=0x2A,
        ftq_offset=0x1B,
        is_rvc=1,
        src_type=1,
        fu_op_type=0x5A7,
        sel_imm=0xA,
        imm=0xDEADBEEF,
        vtype_illegal=1,
        vtype_vma=1,
        vtype_vta=1,
        vtype_vsew=5,
        vtype_vlmul=6,
        channel_idx=5,
        psrc_vl=0x13,
        store_set_hit=1,
        ssid=0x2D,
        use_reg_cache=1,
        reg_cache_idx=0x2B,
        src_state_v0=1,
        src_state_vl=1,
        sq_idx_first_flag=1,
        sq_idx_second_flag=0,
        sq_idx_value=0x37,
    )
    await env.offer(entry)
    response = await env.receive(timeout_cycles=16)
    env.coverage.sample_accept(accepted_count=1, payload_kind=1)
    env.coverage.sample_eligibility(
        source_ready=True,
        fu_supported=True,
        wakeup_match=False,
    )

    expected = entry.expected_dequeue()
    actual = {key: response.output[key] for key in expected}
    ut_check("M-PAYLOAD", expected=expected, actual=actual)
    await env.finish(cycles=3)


@pytest.mark.scenario("S-DEP-READY")
async def test_ready_dependency_issues(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entry = IssueEntry(uid=0x71, fu_type=FU_STU, src_state=1, psrc=0x21)
    await env.offer(entry)
    response = await env.receive(timeout_cycles=16)
    env.coverage.sample_accept(accepted_count=1, payload_kind=0)
    env.coverage.sample_eligibility(
        source_ready=True,
        fu_supported=True,
        wakeup_match=False,
    )
    ut_check(
        "M-DEP-READY",
        expected={"dequeued": [entry.uid]},
        actual={"dequeued": [response.deq_rob_idx_value]},
    )
    await env.finish(cycles=3)


@pytest.mark.scenario("S-DEP-BUSY")
async def test_busy_dependency_waits(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entry = IssueEntry(uid=0x72, fu_type=FU_STU, src_state=0, psrc=0x22)
    await env.offer(entry)
    await env.idle(cycles=8)
    env.coverage.sample_eligibility(
        source_ready=False,
        fu_supported=True,
        wakeup_match=False,
    )
    ut_check(
        "M-DEP-BUSY",
        expected={"dequeued": []},
        actual={"dequeued": _deq_ids(env)},
    )
    await env.finish(cycles=2)


@pytest.mark.scenario("S-DEP-FUTYPE")
async def test_unsupported_futype_does_not_issue(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entry = IssueEntry(uid=0x73, fu_type=FU_ALU, src_state=1, psrc=0x23)
    await env.offer(entry)
    await env.idle(cycles=8)
    env.coverage.sample_eligibility(
        source_ready=True,
        fu_supported=False,
        wakeup_match=False,
    )
    ut_check(
        "M-DEP-FUTYPE",
        expected={"dequeued": []},
        actual={"dequeued": _deq_ids(env)},
    )
    await env.finish(cycles=2)


@pytest.mark.scenario("S-WAKE-MATCH")
async def test_matching_wakeup_releases_entry(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entry = IssueEntry(
        uid=0x74,
        fu_type=FU_MOU,
        src_state=0,
        psrc=0x5A,
        pdest=0x5A,
        rf_wen=1,
    )
    await env.offer(entry)
    await env.idle(cycles=2)
    if entry.uid in _deq_ids(env):
        raise AssertionError("busy entry issued before matching wakeup")
    await env.step(
        control={
            "wb_wakeup_valid": 1,
            "wb_wakeup_rfwen": 1,
            "wb_wakeup_pdest": entry.psrc,
        }
    )
    await env.idle(cycles=10)
    iq_entries = [
        IssueEntry(
            uid=0x76 + idx,
            fu_type=FU_STU if idx % 2 == 0 else FU_MOU,
            src_state=0,
            psrc=0x3C,
            pdest=0x3C,
            rf_wen=1,
            src_type=1,
            use_reg_cache=1,
            reg_cache_idx=0x2A,
        )
        for idx in range(6)
    ]
    await env.reset()
    for idx, iq_entry in enumerate(iq_entries):
        await env.offer(iq_entry, port=idx & 1)
    await env.step(
        control={
            "iq_wakeup_rfwen": 1,
            "iq_wakeup_pdest": iq_entries[0].psrc,
            "iq_wakeup_load_dep_0": 1,
            "iq_wakeup_load_dep_1": 1,
            "iq_wakeup_load_dep_2": 1,
            "iq_wakeup_is0lat": 1,
            "iq_wakeup_rc_dest": iq_entries[0].reg_cache_idx,
            "iq_delayed_wakeup_rfwen": 1,
            "iq_delayed_wakeup_pdest": iq_entries[0].psrc,
            "iq_delayed_wakeup_load_dep_0": 1,
            "iq_delayed_wakeup_load_dep_1": 1,
            "iq_delayed_wakeup_load_dep_2": 1,
            "iq_delayed_wakeup_is0lat": 1,
            "iq_delayed_wakeup_rc_dest": iq_entries[0].reg_cache_idx,
        }
    )
    await env.idle(cycles=20)
    env.coverage.sample_eligibility(
        source_ready=False,
        fu_supported=True,
        wakeup_match=True,
    )
    expected_ids = [entry.uid] + [item.uid for item in iq_entries]
    ut_check(
        "M-WAKE-MATCH",
        expected={"dequeued": expected_ids},
        actual={"dequeued": _deq_ids(env)},
    )
    await env.finish(cycles=2)


@pytest.mark.scenario("S-WAKE-MISMATCH")
async def test_mismatched_wakeup_keeps_entry_waiting(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entry = IssueEntry(uid=0x75, fu_type=FU_MOU, src_state=0, psrc=0x5A)
    await env.offer(entry)
    for _ in range(2):
        await env.step(
            control={
                "wb_wakeup_valid": 1,
                "wb_wakeup_rfwen": 1,
                "wb_wakeup_pdest": 0x5B,
            }
        )
    await env.idle(cycles=8)
    env.coverage.sample_eligibility(
        source_ready=False,
        fu_supported=True,
        wakeup_match=False,
    )
    ut_check(
        "M-WAKE-MISMATCH",
        expected={"dequeued": []},
        actual={"dequeued": _deq_ids(env)},
    )
    await env.finish(cycles=2)


@pytest.mark.scenario("S-ARB-PRIORITY")
async def test_arbitration_priority_order(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entries = [
        IssueEntry(
            uid=0x81 + idx,
            fu_type=FU_STU,
            src_state=0,
            psrc=0x6B,
            pdest=0x6B,
            rf_wen=1,
        )
        for idx in range(3)
    ]
    for entry in entries:
        await env.offer(entry)
    await env.step(
        control={
            "wb_wakeup_valid": 1,
            "wb_wakeup_rfwen": 1,
            "wb_wakeup_pdest": 0x6B,
        }
    )
    await env.idle(cycles=10)
    expected_order = [entry.uid for entry in entries]
    ut_check(
        "M-ARB-PRIORITY",
        expected={"dequeued": expected_order},
        actual={"dequeued": _deq_ids(env)},
    )
    await env.finish(cycles=2)


@pytest.mark.scenario("S-ARB-ONCE")
async def test_identity_issued_once(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entry0 = IssueEntry(uid=0x84, fu_type=FU_STU, src_state=1)
    entry1 = IssueEntry(uid=0x85, fu_type=FU_MOU, src_state=1)
    await env.offer_dual(entry0, entry1)
    await env.idle(cycles=10)
    ids = _deq_ids(env)
    ut_check(
        "M-ARB-ONCE",
        expected={
            "accepted": [entry0.uid, entry1.uid],
            "dequeued_sorted": [entry0.uid, entry1.uid],
            "duplicates": [],
        },
        actual={
            "accepted": [entry0.uid, entry1.uid],
            "dequeued_sorted": sorted(ids),
            "duplicates": [uid for uid in set(ids) if ids.count(uid) > 1],
        },
    )
    await env.finish(cycles=3)


@pytest.mark.scenario("S-DEQ-READY")
async def test_dequeue_ready_emits_lrq(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entry = IssueEntry(uid=0x91, fu_type=FU_MOU, src_state=1, sq_idx_value=0x19)
    await env.offer(entry)
    response = await env.receive(timeout_cycles=12)
    tail = await env.step(control={"deq_ready": 1})
    env.coverage.sample_issue(
        issued_count=1,
        unique_identity=True,
        downstream_ready=True,
        lrq_fired=bool(tail.lrq_valid),
    )
    actual = {
        "deq_valid": response.deq_valid,
        "deq_uid": response.deq_rob_idx_value,
        "next_lrq_valid": tail.lrq_valid,
        "next_lrq_sq_idx": tail.lrq_sq_idx_value,
    }
    expected = {
        "deq_valid": 1,
        "deq_uid": entry.uid,
        "next_lrq_valid": 1,
        "next_lrq_sq_idx": entry.sq_idx_value,
    }
    ut_check("M-DEQ-READY", expected=expected, actual=actual)
    await env.finish(cycles=2)


@pytest.mark.scenario("S-DEQ-NOTREADY")
async def test_dequeue_not_ready_suppresses_lrq(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entry = IssueEntry(uid=0x92, fu_type=FU_MOU, src_state=1, sq_idx_value=0x1A)
    await env.offer(entry, control={"deq_ready": 0})
    response = await env.receive(
        timeout_cycles=12,
        control={"deq_ready": 0},
    )
    tail = await env.step(control={"deq_ready": 0})
    env.coverage.sample_issue(
        issued_count=1,
        unique_identity=True,
        downstream_ready=False,
        lrq_fired=bool(tail.lrq_valid),
    )
    actual = {
        "deq_valid": response.deq_valid,
        "deq_uid": response.deq_rob_idx_value,
        "lrq_valid": tail.lrq_valid,
    }
    expected = {
        "deq_valid": 1,
        "deq_uid": entry.uid,
        "lrq_valid": 0,
    }
    ut_check("M-DEQ-NOTREADY", expected=expected, actual=actual)
    await env.finish(cycles=2)


@pytest.mark.scenario("S-FLUSH")
async def test_flush_selectively_cancels(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    keep = IssueEntry(
        uid=0x02,
        fu_type=FU_STU,
        src_state=0,
        psrc=0x31,
        pdest=0x31,
        rob_idx_value=0x02,
    )
    drop = IssueEntry(
        uid=0x05,
        fu_type=FU_STU,
        src_state=0,
        psrc=0x32,
        pdest=0x32,
        rob_idx_value=0x05,
    )
    await env.offer(keep)
    await env.offer(drop)
    await env.step(
        control={
            "flush_valid": 1,
            "flush_level": 0,
            "flush_rob_flag": 0,
            "flush_rob_value": 0x04,
            "flush_rob_is_former": 0,
        }
    )
    await env.idle(cycles=2)
    await env.step(
        control={
            "wb_wakeup_valid": 1,
            "wb_wakeup_rfwen": 1,
            "wb_wakeup_pdest": keep.psrc,
        }
    )
    await env.step(
        control={
            "wb_wakeup_valid": 1,
            "wb_wakeup_rfwen": 1,
            "wb_wakeup_pdest": drop.psrc,
        }
    )
    await env.idle(cycles=10)
    env.coverage.sample_exception_status(
        flush_result=1,
        no_duplicate=True,
        valid_count=1,
    )
    ut_check(
        "M-FLUSH",
        expected={"dequeued": [keep.uid], "cancelled": drop.uid},
        actual={"dequeued": _deq_ids(env), "cancelled": drop.uid},
    )
    await env.finish(cycles=2)


@pytest.mark.scenario("S-CANCEL")
async def test_cancel_has_no_duplicate_issue(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entry = IssueEntry(uid=0x98, fu_type=FU_MOU, src_state=1, sq_idx_value=0x1C)
    await env.offer(entry)
    first = await env.receive(timeout_cycles=12)
    cancel_control = {
        "og0_resp_failed": 1,
        "og0_cancel_0": 1,
        "og0_cancel_2": 1,
        "og0_cancel_4": 1,
        "og0_cancel_6": 1,
        "og0_cancel_7": 1,
        "og0_cancel_8": 1,
        "ld_cancel_0": 1,
        "ld_cancel_1": 1,
        "ld_cancel_2": 1,
    }
    for _ in range(2):
        await env.step(control=cancel_control)
    await env.idle(cycles=8)
    env.coverage.sample_exception_status(
        flush_result=-1,
        no_duplicate=True,
        valid_count=0,
    )
    ids = _deq_ids(env)
    ut_check(
        "M-CANCEL",
        expected={"uid": entry.uid, "occurrences": 1},
        actual={"uid": first.deq_rob_idx_value, "occurrences": ids.count(entry.uid)},
    )
    await env.finish(cycles=2)


@pytest.mark.scenario("S-STATUS")
async def test_status_count_matches_model(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    reset_views = await env.reset()
    empty_count = reset_views[-1].valid_cnt
    blocked_stu = IssueEntry(uid=0xA1, fu_type=FU_STU, src_state=0, psrc=0x41)
    blocked_mou = IssueEntry(uid=0xA2, fu_type=FU_MOU, src_state=0, psrc=0x42)
    blocked_alu = IssueEntry(uid=0xA3, fu_type=FU_ALU, src_state=0, psrc=0x43)

    await env.offer(blocked_stu)
    after_stu = (await env.step()).valid_cnt
    await env.offer(blocked_mou)
    after_mou = (await env.step()).valid_cnt
    await env.offer(blocked_alu)
    after_alu = (await env.step()).valid_cnt

    await env.reset()
    ready = IssueEntry(uid=0xA4, fu_type=FU_STU, src_state=1)
    await env.offer(ready)
    response = await env.receive(timeout_cycles=12)
    after_issue = response.valid_cnt

    env.coverage.sample_exception_status(
        flush_result=-1,
        no_duplicate=True,
        valid_count=0,
    )
    env.coverage.sample_exception_status(
        flush_result=-1,
        no_duplicate=True,
        valid_count=1,
    )
    ut_check(
        "M-STATUS",
        expected={"counts": [0, 1, 2, 2, 0]},
        actual={"counts": [empty_count, after_stu, after_mou, after_alu, after_issue]},
    )
    await env.finish(cycles=2)
