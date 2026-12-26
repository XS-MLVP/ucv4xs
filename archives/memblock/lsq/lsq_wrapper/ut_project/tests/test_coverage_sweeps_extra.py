"""Additional coverage-directed legal sweeps (replay entries/lanes, CBO, RAW, uncache)."""

from __future__ import annotations

import pytest

from ut_project.tests._batch_helpers import (
    WATCH_RESPONSE_CHANNELS,
    count_pulses,
    enq_request,
    ldin_fields,
    replay_alloc_fields,
    sta_fields,
    sta_re_fields,
    std_fields,
)


def _replay_ldin_lane_fields(
    lane: int,
    rob: int,
    lq: int,
    paddr: int,
    slot: int,
    *,
    cause_mask: int,
    mshr_id: int = 3,
    ftq_value: int = 4,
    ftq_offset: int = 9,
    is_rvc: int = 1,
    fu_op: int = 0x16,
    sq_idx: int = 2,
    wait_sq_idx: int = 1,
    load_wait_bit: int = 1,
    mask: int = 0xFF,
) -> dict[str, int]:
    fields = ldin_fields(
        lane,
        rob,
        lq,
        paddr,
        nc=0,
        mmio=0,
        cause0=1,
        cause_mask=cause_mask,
        update=1,
        need_rep=1,
        exc=0,
        wait_sq_idx=wait_sq_idx,
        load_wait_bit=load_wait_bit,
        sq_idx=sq_idx,
        mask=mask,
        sched_index=slot,
        handled_by_mshr=1,
        mshr_id=mshr_id,
        last_beat=1,
    )
    p = f"ldu_ldin_{lane}_bits_"
    fields[p + "uop_isRVC"] = is_rvc
    fields[p + "uop_ftqPtr_flag"] = 0
    fields[p + "uop_ftqPtr_value"] = ftq_value
    fields[p + "uop_ftqOffset"] = ftq_offset
    fields[p + "uop_fuOpType"] = fu_op
    fields[p + "uop_rfWen"] = 1
    fields[p + "uop_fpWen"] = 0
    fields[p + "uop_vecWen"] = 0
    fields[p + "uop_v0Wen"] = 1
    fields[p + "uop_pdest"] = 0x2A
    fields[p + "uop_storeSetHit"] = 1
    fields[p + "isvec"] = 0
    return fields


@pytest.mark.scenario("SC-REPLAY-HANDSHAKE")
@pytest.mark.scenario("SC-REPLAY-MULTILANE")
@pytest.mark.asyncio
async def test_coverage_replay_entry_lane_sweep(env):
    """Legal replay enqueue sweep over all 36 entries on lanes 0, 1, 2.

    Independent expected: for each lane phase all 36 allocated entries are
    written by that lane and delivered exactly once during the drain window,
    each delivery's replayQueueIdx/robIdx/lqIdx/vaddr matches the independent
    slot ledger, and no spurious non-replay response channel pulses.
    """
    tx = env.transactions
    all_delivered = {}
    mismatch_count = 0
    duplicate_count = 0
    total_handshakes = 0
    cause_mask = (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 10)

    for lane in (0, 1, 2):
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        env.driver.use(
            {"replay_0_ready": 0, "replay_1_ready": 0, "replay_2_ready": 0}
        )
        for i in range(36):
            pending = tx.issue_enq(
                enq_request(
                    need_alloc=0b01,
                    rob=8 + i,
                    lq=i,
                    sq_end=0,
                    lane=0,
                    num_ls_elem=1,
                )
            )
            acc = await tx.wait_accepted(pending, timeout_cycles=4)
            assert acc.accepted is True

        expected_by_slot = {}
        for i in range(36):
            rob = 8 + i
            lq = i
            paddr = 0x10000 + i * 0x80
            alloc = (
                await env.pulse(
                    replay_alloc_fields(rob, lq, lane=lane),
                    settle_cycles=0,
                )
            )[0]
            slot = alloc.pre_int(f"lrqAllocIndex_{lane}")
            expected_by_slot[slot] = {
                "rob": rob,
                "lq": lq,
                "vaddr": paddr,
            }
            ldin = _replay_ldin_lane_fields(
                lane, rob, lq, paddr, slot, cause_mask=cause_mask
            )
            rec = await env.step(ldin)
            env.driver.clear_subset(ldin)
            await env.steps(1)

        env.driver.use(
            {"replay_0_ready": 1, "replay_1_ready": 1, "replay_2_ready": 1}
        )
        window = await env.steps(80)
        seen_slots = []
        for rec in window:
            for out_lane in (0, 1, 2):
                if rec.pre_int(f"replay_{out_lane}_valid") == 1:
                    total_handshakes += 1
                    slot = rec.pre_int(
                        f"replay_{out_lane}_bits_replayQueueIdx"
                    )
                    seen_slots.append(slot)
                    exp = expected_by_slot.get(slot)
                    actual = {
                        "rob": rec.pre_int(
                            f"replay_{out_lane}_bits_uop_robIdx_value"
                        ),
                        "lq": rec.pre_int(
                            f"replay_{out_lane}_bits_uop_lqIdx_value"
                        ),
                        "vaddr": rec.pre_int(
                            f"replay_{out_lane}_bits_vaddr"
                        ),
                    }
                    if exp is None or actual != exp:
                        mismatch_count += 1
        duplicate_count += sum(
            1 for slot in set(seen_slots) if seen_slots.count(slot) != 1
        )
        all_delivered[lane] = len(seen_slots)

    env.checker.check_fields(
        "M-REPLAY-MULTILANE",
        expected={
            "lane0_delivered": 36,
            "lane1_delivered": 36,
            "lane2_delivered": 36,
            "total_handshakes": 108,
            "payload_mismatch_count": 0,
            "duplicate_slot_count": 0,
        },
        actual={
            "lane0_delivered": all_delivered[0],
            "lane1_delivered": all_delivered[1],
            "lane2_delivered": all_delivered[2],
            "total_handshakes": total_handshakes,
            "payload_mismatch_count": mismatch_count,
            "duplicate_slot_count": duplicate_count,
        },
    )
    assert all_delivered == {0: 36, 1: 36, 2: 36}
    assert total_handshakes == 108
    assert mismatch_count == 0
    assert duplicate_count == 0

    # Vary the number of simultaneous replay releases per cycle so the replay
    # freelist refill logic sees different refillReq/write-pointer combinations.
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {"replay_0_ready": 0, "replay_1_ready": 0, "replay_2_ready": 0}
    )
    for i in range(36):
        pending = tx.issue_enq(
            enq_request(
                need_alloc=0b01,
                rob=8 + i,
                lq=i,
                sq_end=0,
                lane=0,
                num_ls_elem=1,
            )
        )
        acc = await tx.wait_accepted(pending, timeout_cycles=4)
        assert acc.accepted is True
    for i in range(36):
        alloc = (
            await env.pulse(
                replay_alloc_fields(8 + i, i, lane=0), settle_cycles=0
            )
        )[0]
        slot = alloc.pre_int("lrqAllocIndex_0")
        ldin = _replay_ldin_lane_fields(
            0, 8 + i, i, 0x10000 + i * 0x80, slot, cause_mask=cause_mask
        )
        await env.step(ldin)
        env.driver.clear_subset(ldin)
        await env.steps(1)
    pattern = (
        1, 2, 3, 2, 3, 1, 3, 2, 1, 2, 3, 3, 1, 2, 2, 3, 1, 3,
        1, 2, 3, 2, 1, 3, 2, 1, 3, 2, 3, 1,
    )
    for it in range(60):
        r = pattern[it % len(pattern)]
        env.driver.use(
            {
                "replay_0_ready": 1,
                "replay_1_ready": 1 if r >= 2 else 0,
                "replay_2_ready": 1 if r >= 3 else 0,
            }
        )
        await env.step()
        env.driver.use(
            {"replay_0_ready": 0, "replay_1_ready": 0, "replay_2_ready": 0}
        )
        await env.steps(2)
        for j in range(r):
            idx = (it * 3 + j) % 36
            alloc = (
                await env.pulse(
                    replay_alloc_fields(8 + idx, idx, lane=0),
                    settle_cycles=0,
                )
            )[0]
            slot = alloc.pre_int("lrqAllocIndex_0")
            ldin = _replay_ldin_lane_fields(
                0,
                8 + idx,
                idx,
                0x10000 + idx * 0x80,
                slot,
                cause_mask=cause_mask,
            )
            await env.step(ldin)
            env.driver.clear_subset(ldin)
            await env.steps(1)
        await env.steps(1)

    # Exercise the store/load wakeup and TLB hint delayed capture inputs.
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    wake_fields = {
        "wakeupToLRQ_0_valid": 1,
        "wakeupToLRQ_0_bits_sqIdx_first_flag": 0,
        "wakeupToLRQ_0_bits_sqIdx_second_flag": 1,
        "wakeupToLRQ_0_bits_sqIdx_value": 3,
        "wakeupToLRQ_1_valid": 1,
        "wakeupToLRQ_1_bits_sqIdx_first_flag": 1,
        "wakeupToLRQ_1_bits_sqIdx_second_flag": 0,
        "wakeupToLRQ_1_bits_sqIdx_value": 5,
        "wakeupToLRQ_2_valid": 1,
        "wakeupToLRQ_2_bits_sqIdx_first_flag": 0,
        "wakeupToLRQ_2_bits_sqIdx_second_flag": 0,
        "wakeupToLRQ_2_bits_sqIdx_value": 7,
        "wakeupToLRQ_3_valid": 1,
        "wakeupToLRQ_3_bits_sqIdx_first_flag": 1,
        "wakeupToLRQ_3_bits_sqIdx_second_flag": 1,
        "wakeupToLRQ_3_bits_sqIdx_value": 9,
        "loadWakeup_0_valid": 1,
        "loadWakeup_0_bits_mshrId": 3,
        "loadWakeup_1_valid": 1,
        "loadWakeup_1_bits_mshrId": 5,
        "tlb_hint_resp_valid": 1,
        "tlb_hint_resp_bits_id": 2,
        "tlb_hint_resp_bits_replay_all": 1,
    }
    await env.pulse(wake_fields, settle_cycles=0)
    await env.steps(3)

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True


def _raw_query_fields_lane(
    lane: int,
    rob: int,
    paddr: int,
    *,
    sq_idx: int = 1,
    mask: int = 0xFF,
    is_rvc: int = 0,
    ftq_value: int = 2,
    ftq_offset: int = 5,
) -> dict[str, int]:
    prefix = f"ldu_rawNukeQuery_{lane}_req_"
    return {
        prefix + "valid": 1,
        prefix + "bits_robIdx_flag": 0,
        prefix + "bits_robIdx_value": rob,
        prefix + "bits_robIdx_isFormer": 0,
        prefix + "bits_paddr": paddr,
        prefix + "bits_sqIdx_first_flag": 0,
        prefix + "bits_sqIdx_second_flag": 0,
        prefix + "bits_sqIdx_value": sq_idx,
        prefix + "bits_dataValid": 1,
        prefix + "bits_mask": mask,
        prefix + "bits_isRVC": is_rvc,
        prefix + "bits_ftqPtr_flag": 0,
        prefix + "bits_ftqPtr_value": ftq_value,
        prefix + "bits_ftqOffset": ftq_offset,
    }


def _sbuf_payloads(records):
    payloads = []
    for rec in records:
        for lane in (0, 1):
            if rec.pre_int(f"sbuffer_req_{lane}_valid") == 1:
                payloads.append(
                    {
                        "lane": lane,
                        "vaddr": rec.pre_int(f"sbuffer_req_{lane}_bits_vaddr"),
                        "data": rec.pre_int(f"sbuffer_req_{lane}_bits_data"),
                        "mask": rec.pre_int(f"sbuffer_req_{lane}_bits_mask"),
                        "addr": rec.pre_int(f"sbuffer_req_{lane}_bits_addr"),
                    }
                )
    return payloads


@pytest.mark.scenario("SC-ENQ-GATE-STORE")
@pytest.mark.asyncio
async def test_coverage_cbo_store_type_sweep(env):
    """Legal CBO-typed Store address sweep across all 64 physical entries/lanes.

    Independent expected: each Store enq is accepted (sqFull=0), the queue is
    non-empty with pending stores, and driving address-only CBO Store requests
    produces no sbuffer/cmo/uncache/exception/rollback response pulses because
    no Store has been committed or retired.
    """
    tx = env.transactions
    results = {}
    for lane in (0, 1):
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        accepted = 0
        for i in range(64):
            end_ptr = i + 1
            pending = tx.issue_enq(
                enq_request(
                    need_alloc=0b10,
                    rob=i,
                    lq=0,
                    sq_end=end_ptr & 0x3F,
                    sq_first=0,
                    sq_second=(end_ptr >> 6) & 1,
                    lane=0,
                )
            )
            acc = await tx.wait_accepted(pending, timeout_cycles=4)
            if acc.accepted is True:
                accepted += 1
        records = []
        for entry in range(64):
            for fu_op in (3, 5, 7):
                sta = sta_fields(
                    lane,
                    entry,
                    entry,
                    0x1000 + entry * 16,
                    mask=0xFF,
                    size=3,
                    fu_op=fu_op,
                    vaddr=0x1000 + entry * 16,
                )
                records += await env.pulse(sta, settle_cycles=0)
        records += await env.steps(4)
        response_pulses = sum(
            count_pulses(records, field)
            for _channel, field in WATCH_RESPONSE_CHANNELS
        )
        results[lane] = {
            "accepted": accepted,
            "response_pulses": response_pulses,
            "sqEmpty": records[-1].post_int("sqEmpty"),
            "sqFull": records[-1].post_int("sqFull"),
        }

    expected = {}
    actual = {}
    for lane in (0, 1):
        expected[f"lane{lane}_accepted"] = 64
        actual[f"lane{lane}_accepted"] = results[lane]["accepted"]
        expected[f"lane{lane}_response_pulses"] = 0
        actual[f"lane{lane}_response_pulses"] = results[lane][
            "response_pulses"
        ]
        expected[f"lane{lane}_sqEmpty"] = 0
        actual[f"lane{lane}_sqEmpty"] = results[lane]["sqEmpty"]
        expected[f"lane{lane}_sqFull"] = 0
        actual[f"lane{lane}_sqFull"] = results[lane]["sqFull"]
    env.checker.check_fields(
        "M-ENQ-GATE-STORE-ALLOC", expected=expected, actual=actual
    )
    assert all(
        results[lane]["accepted"] == 64
        and results[lane]["response_pulses"] == 0
        and results[lane]["sqEmpty"] == 0
        and results[lane]["sqFull"] == 0
        for lane in (0, 1)
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True


@pytest.mark.scenario("SC-RAW-QUERY-CONFLICT")
@pytest.mark.asyncio
async def test_coverage_raw_violation_sweep(env):
    """Legal RAW conflict sweep filling all 56 RAW entries for both store lanes.

    Independent expected: all 56 rawNukeQuery requests are accepted on the
    queried lane, the 57th sees req_ready=0, and a matching older Store address
    on lane 0 and lane 1 produces a visible rollback/mdpTrain consequence whose
    payload carries the queried load ftq fields and the Store ftq fields.
    """
    tx = env.transactions
    results = {}
    rb_names = (
        "ftqIdx_value",
        "ftqOffset",
        "isRVC",
        "robIdx_value",
        "stFtqIdx_value",
        "stFtqOffset",
        "stIsRVC",
    )
    for lane in (0, 1):
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        for i in range(56):
            pending = tx.issue_enq(
                enq_request(
                    need_alloc=0b01,
                    rob=10 + i,
                    lq=i,
                    sq_end=0,
                    lane=0,
                    num_ls_elem=1,
                )
            )
            acc = await tx.wait_accepted(pending, timeout_cycles=4)
            assert acc.accepted is True
        p_store = tx.issue_enq(
            enq_request(
                need_alloc=0b10,
                rob=8,
                lq=0,
                sq_end=1,
                lane=0,
            )
        )
        acc_store = await tx.wait_accepted(p_store, timeout_cycles=4)
        assert acc_store.accepted is True

        readies = []
        for i in range(56):
            fields = _raw_query_fields_lane(
                lane, 10 + i, 0x1000, sq_idx=1, mask=0xFF,
                is_rvc=0, ftq_value=2, ftq_offset=5,
            )
            rec = (await env.pulse(fields, settle_cycles=0))[0]
            readies.append(
                rec.pre_int(f"ldu_rawNukeQuery_{lane}_req_ready")
            )
        extra = _raw_query_fields_lane(
            lane, 70, 0x7000, sq_idx=2, mask=0xFF,
            is_rvc=0, ftq_value=2, ftq_offset=5,
        )
        extra_rec = (await env.pulse(extra, settle_cycles=0))[0]
        extra_ready = extra_rec.pre_int(
            f"ldu_rawNukeQuery_{lane}_req_ready"
        )

        sta = sta_fields(
            lane, 0, 8, 0x1000, mask=0xFF, size=3, fu_op=0x16,
            vaddr=0x1000,
        )
        sta[f"sta_storeAddrIn_{lane}_bits_uop_ftqPtr_value"] = 3
        sta[f"sta_storeAddrIn_{lane}_bits_uop_ftqOffset"] = 4
        sta[f"sta_storeAddrIn_{lane}_bits_uop_isRVC"] = 1
        sr = await env.step(sta)
        env.driver.clear_subset(sta)
        window = [sr] + await env.steps(20)
        rb0 = [
            r for r in window if r.post_int("nuke_rollback_0_valid") == 1
        ]
        rb1 = [
            r for r in window if r.post_int("nuke_rollback_1_valid") == 1
        ]
        mdp = [
            r for r in window if r.post_int("mdpTrain_valid") == 1
        ]
        rb = rb0[0] if rb0 else (rb1[0] if rb1 else None)
        payload = (
            {name: rb.post_int(f"nuke_rollback_0_bits_{name}")
             for name in rb_names}
            if rb is not None
            else {name: -1 for name in rb_names}
        )
        results[lane] = {
            "all_ready": int(all(v == 1 for v in readies)),
            "extra_ready": extra_ready,
            "consequence": int(len(rb0) + len(rb1) + len(mdp) >= 1),
            "payload": payload,
        }

    expected = {}
    actual = {}
    for lane in (0, 1):
        expected[f"lane{lane}_all_ready"] = 1
        actual[f"lane{lane}_all_ready"] = results[lane]["all_ready"]
        expected[f"lane{lane}_extra_ready"] = 0
        actual[f"lane{lane}_extra_ready"] = results[lane]["extra_ready"]
        expected[f"lane{lane}_conflict_consequence"] = 1
        actual[f"lane{lane}_conflict_consequence"] = results[lane][
            "consequence"
        ]
        payload = results[lane]["payload"]
        for name, value in (
            ("ftqIdx_value", 2),
            ("ftqOffset", 5),
            ("isRVC", 0),
            ("stFtqIdx_value", 3),
            ("stFtqOffset", 4),
            ("stIsRVC", 1),
        ):
            expected[f"lane{lane}_rb_{name}"] = value
            actual[f"lane{lane}_rb_{name}"] = payload[name]
        expected[f"lane{lane}_rb_rob_in_ledger"] = 1
        actual[f"lane{lane}_rb_rob_in_ledger"] = int(
            10 <= payload["robIdx_value"] <= 65
        )
    env.checker.check_fields(
        "M-RAW-QUERY-CONFLICT", expected=expected, actual=actual
    )
    assert all(
        results[lane]["all_ready"] == 1
        and results[lane]["extra_ready"] == 0
        and results[lane]["consequence"] == 1
        and 10 <= results[lane]["payload"]["robIdx_value"] <= 65
        for lane in (0, 1)
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True


@pytest.mark.scenario("SC-UC-LOAD-REQ")
@pytest.mark.asyncio
async def test_coverage_uncache_multi_request_sweep(env):
    """Legal 3-lane NC ldin sweep producing simultaneous uncache candidates.

    Independent expected: all three Loads are enqueued and accepted as NC
    candidates; the uncache buffer issues exactly three request handshakes
    whose robIdx/addr/vaddr/mask/nc match the independent ledger, each is
    completed by the matching idResp and resp, and no duplicate is issued.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 7,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    for i in range(3):
        pending = tx.issue_enq(
            enq_request(
                need_alloc=0b01,
                rob=7 + i,
                lq=i,
                sq_end=0,
                lane=0,
                num_ls_elem=1,
            )
        )
        acc = await tx.wait_accepted(pending, timeout_cycles=4)
        assert acc.accepted is True

    combined = {}
    expected_addr = {}
    for lane in range(3):
        rob = 7 + lane
        paddr = 0x10000 * (lane + 1)
        expected_addr[rob] = paddr
        combined.update(
            ldin_fields(
                lane,
                rob,
                lane,
                paddr,
                nc=1,
                mmio=0,
                cause0=1,
                update=1,
                mask=0xFF,
            )
        )
    await env.step(combined)
    env.driver.clear_subset(combined)

    seen = []
    for _ in range(3):
        hs = await env.accept_output(
            valid_field="uncache_req_valid",
            ready_field="uncache_req_ready",
            timeout_cycles=40,
        )
        rob = hs.pre_int("uncache_req_bits_robIdx_value")
        addr = hs.pre_int("uncache_req_bits_addr")
        vaddr = hs.pre_int("uncache_req_bits_vaddr")
        mask = hs.pre_int("uncache_req_bits_mask")
        nc = hs.pre_int("uncache_req_bits_nc")
        seen.append(
            {
                "rob": rob,
                "addr": addr,
                "vaddr": vaddr,
                "mask": mask,
                "nc": nc,
            }
        )
        slot = rob - 7
        await env.pulse(
            {
                "uncache_idResp_valid": 1,
                "uncache_idResp_bits_is2lq": 1,
                "uncache_idResp_bits_mid": slot,
                "uncache_idResp_bits_sid": slot,
            },
            settle_cycles=0,
        )
        await env.step()
        await env.pulse(
            {
                "uncache_resp_valid": 1,
                "uncache_resp_bits_is2lq": 1,
                "uncache_resp_bits_id": slot,
                "uncache_resp_bits_data": 0x100 + slot,
                "uncache_resp_bits_error": 0,
                "uncache_resp_bits_nderr": 0,
            },
            settle_cycles=0,
        )
        await env.steps(2)

    matched = 0
    mismatch = 0
    for item in seen:
        exp = expected_addr.get(item["rob"])
        if (
            exp is not None
            and item["addr"] == exp
            and item["vaddr"] == exp
            and item["mask"] == 0xFF
            and item["nc"] == 1
        ):
            matched += 1
        else:
            mismatch += 1
    unique_robs = len({item["rob"] for item in seen})
    env.checker.check_fields(
        "M-UC-REQ-LOAD",
        expected={
            "handshake_count": 3,
            "matched_payload_count": 3,
            "payload_mismatch_count": 0,
            "unique_rob_count": 3,
        },
        actual={
            "handshake_count": len(seen),
            "matched_payload_count": matched,
            "payload_mismatch_count": mismatch,
            "unique_rob_count": unique_robs,
        },
    )
    assert len(seen) == 3
    assert matched == 3
    assert mismatch == 0
    assert unique_robs == 3

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True


@pytest.mark.scenario("SC-ENQ-GATE-STORE")
@pytest.mark.scenario("SC-STD-IDENTITY")
@pytest.mark.asyncio
async def test_coverage_store_bulk_retire_and_redirect(env):
    """Legal 8-Store same-cycle retire and redirect-with-head-retired sweep.

    Independent expected: all eight accepted Stores retire and deliver their
    sbuffer payloads after the ROB head advances past them; a redirect that
    arrives when the head Store has retired leaves the StoreQueue empty and
    still able to accept a subsequent legal Store.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {"sbuffer_req_0_ready": 1, "sbuffer_req_1_ready": 1}
    )
    accepted = 0
    for i in range(8):
        end_ptr = i + 1
        pending = tx.issue_enq(
            enq_request(
                need_alloc=0b10,
                rob=i + 1,
                lq=0,
                sq_end=end_ptr & 0x3F,
                sq_first=0,
                sq_second=(end_ptr >> 6) & 1,
                lane=0,
            )
        )
        acc = await tx.wait_accepted(pending, timeout_cycles=4)
        if acc.accepted is True:
            accepted += 1
        paddr = 0x1000 + i * 16
        await env.pulse(
            sta_fields(
                0, i, i + 1, paddr, mask=0xFF, size=3, fu_op=0x16,
                vaddr=paddr,
            ),
            settle_cycles=0,
        )
        s2 = sta_re_fields(
            0, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1
        )
        await env.step(s2)
        env.driver.clear_subset(s2)
        await env.pulse(
            std_fields(0, i, 0x1111111111111111 * (i + 1), fu_op=0x16),
            settle_cycles=0,
        )
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 9,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    window = await env.steps(20)
    payloads = _sbuf_payloads(window)
    empty_after = window[-1].post_int("sqEmpty")

    # Fresh Store whose head retires on the same cycle a redirect arrives.
    p_redir = tx.issue_enq(
        enq_request(
            need_alloc=0b10,
            rob=10,
            lq=0,
            sq_end=9,
            lane=0,
        )
    )
    acc_redir = await tx.wait_accepted(p_redir, timeout_cycles=4)
    assert acc_redir.accepted is True
    paddr8 = 0x1000 + 8 * 16
    await env.pulse(
        sta_fields(
            0, 8, 10, paddr8, mask=0xFF, size=3, fu_op=0x16,
            vaddr=paddr8,
        ),
        settle_cycles=0,
    )
    s2_8 = sta_re_fields(
        0, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1
    )
    await env.step(s2_8)
    env.driver.clear_subset(s2_8)
    await env.pulse(
        std_fields(0, 8, 0x1111111111111111 * 9, fu_op=0x16),
        settle_cycles=0,
    )
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 11,
            "rob_pendingPtr_isFormer": 0,
            "brqRedirect_valid": 1,
            "brqRedirect_bits_level": 0,
            "brqRedirect_bits_robIdx_flag": 0,
            "brqRedirect_bits_robIdx_value": 11,
            "brqRedirect_bits_robIdx_isFormer": 0,
        }
    )
    redir_window = await env.steps(8)
    env.driver.use(
        {
            "brqRedirect_valid": 0,
        }
    )
    await env.steps(4)
    # StoreQueue remains functional after the redirect.
    p_after = tx.issue_enq(
        enq_request(
            need_alloc=0b10,
            rob=11,
            lq=0,
            sq_end=10,
            lane=0,
        )
    )
    acc_after = await tx.wait_accepted(p_after, timeout_cycles=4)
    tail = await env.steps(6)
    redir_responses = sum(
        count_pulses(redir_window + tail, field)
        for _channel, field in (
            ("exception", "ldExceptionInfo_valid"),
            ("exception", "stExceptionInfo_valid"),
            ("mdp", "mdpTrain_valid"),
        )
    )
    env.checker.check_fields(
        "M-SBUF-DELIVER-ONCE",
        expected={
            "accepted_count": 8,
            "sbuffer_handshake_count": 8,
            "sq_empty_after_retire": 1,
            "post_redirect_enq_accepted": 1,
            "unexpected_exception_pulses": 0,
        },
        actual={
            "accepted_count": accepted,
            "sbuffer_handshake_count": len(payloads),
            "sq_empty_after_retire": empty_after,
            "post_redirect_enq_accepted": int(acc_after.accepted is True),
            "unexpected_exception_pulses": redir_responses,
        },
    )
    assert accepted == 8
    assert len(payloads) == 8
    assert empty_after == 1
    assert acc_after.accepted is True
    assert redir_responses == 0

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True


@pytest.mark.scenario("SC-STA-UQ")
@pytest.mark.asyncio
async def test_coverage_unalign_queue_dequeue(env):
    """Legal unaligned-queue enqueue followed by Store dequeue consumption.

    Independent expected: the UQ request for the head Store sqIdx is accepted
    exactly once; after the Store's STA/STA_RE/STD and ROB head advance, the
    Store retires, its sbuffer payload matches the ledger, and the queue
    returns to empty.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {"sbuffer_req_0_ready": 1, "sbuffer_req_1_ready": 1}
    )
    pending = tx.issue_enq(
        enq_request(
            need_alloc=0b10,
            rob=7,
            lq=0,
            sq_end=1,
            lane=0,
        )
    )
    acc = await tx.wait_accepted(pending, timeout_cycles=4)
    assert acc.accepted is True

    uq = {
        "sta_unalignQueueReq_0_valid": 1,
        "sta_unalignQueueReq_0_bits_sqIdx_first_flag": 0,
        "sta_unalignQueueReq_0_bits_sqIdx_second_flag": 0,
        "sta_unalignQueueReq_0_bits_sqIdx_value": 0,
        "sta_unalignQueueReq_0_bits_paddr": 0x2000,
    }
    uq_rec = await env.step(uq)
    uq_ready = uq_rec.pre_int("sta_unalignQueueReq_0_ready")
    env.driver.clear_subset(uq)

    data = 0x1122334455667788
    await env.pulse(
        sta_fields(
            0, 0, 7, 0x1000, mask=0xFF, size=3, fu_op=0x16,
            vaddr=0x1000, unalign=1, cross16=0,
        ),
        settle_cycles=0,
    )
    s2 = sta_re_fields(0, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1)
    await env.step(s2)
    env.driver.clear_subset(s2)
    await env.pulse(std_fields(0, 0, data, fu_op=0x16), settle_cycles=0)
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 8,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    window = await env.steps(20)
    payloads = _sbuf_payloads(window)
    expected = {
        "lane": 0,
        "vaddr": 0x1000,
        "data": data,
        "mask": 0xFF,
        "addr": 0x1000,
    }
    matched = sum(1 for p in payloads if p == expected)
    env.checker.check_fields(
        "M-STA-UQ-HANDSHAKE",
        expected={
            "uq_ready_pre": 1,
            "matched_sbuffer_payload_count": 1,
            "sq_empty_after_retire": 1,
        },
        actual={
            "uq_ready_pre": uq_ready,
            "matched_sbuffer_payload_count": matched,
            "sq_empty_after_retire": window[-1].post_int("sqEmpty"),
        },
    )
    assert uq_ready == 1
    assert matched == 1
    assert window[-1].post_int("sqEmpty") == 1

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
