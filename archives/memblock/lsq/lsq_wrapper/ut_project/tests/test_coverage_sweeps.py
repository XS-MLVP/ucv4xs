"""Coverage-directed legal sweeps for native line/branch/toggle closure.

Each test drives a legal sequence of real DUT transactions across lanes and
queue entries that the directed scenario tests do not reach, and compares the
observable outcome against an independent specification ledger.  No expected
value is read from DUT internal state; every comparison uses public outputs.
"""

from __future__ import annotations

import pytest

from ut_project.tests._batch_helpers import (
    WATCH_RESPONSE_CHANNELS,
    count_pulses,
    enq_request,
    forward_s0_fields,
    ldin_fields,
    rar_query_fields,
    sta_fields,
    sta_re_fields,
    std_fields,
)


def _raw_query_fields(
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


@pytest.mark.scenario("SC-ENQ-GATE-LOAD")
@pytest.mark.scenario("SC-ALLOC-STATUS-PTR")
@pytest.mark.asyncio
async def test_coverage_enq_load_entry_sweep(env):
    """Legal Load-only enq sweep across all 120 LoadQueue slots.

    Independent expected (design spec FC-ENQ-GATE / FC-ALLOC-STATUS): every
    valid Load-only request is accepted exactly once, StoreQueue status stays
    empty, the dequeue pointer advances by one per completed load and wraps at
    the 120-entry capacity, and no uncache/sbuffer/exception/rollback channel
    pulses.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)

    accepted = 0
    status_bad = 0
    deq_ptr_bad = 0
    deq_pulses = 0
    response_pulses = 0

    for i in range(120):
        rob = (0x80 + i) & 0xFF
        pending = tx.issue_enq(
            enq_request(
                need_alloc=0b01,
                rob=rob,
                lq=i,
                sq_end=0,
                lane=0,
                num_ls_elem=1,
            )
        )
        acc = await tx.wait_accepted(pending, timeout_cycles=4)
        if acc.accepted is True:
            accepted += 1
        rec = acc.cycle
        if (
            rec.post_int("sqEmpty") != 1
            or rec.post_int("sqFull") != 0
            or rec.post_int("lqDeqPtr_value") != (i % 120)
        ):
            status_bad += 1

        ldin = ldin_fields(
            0,
            rob,
            i,
            0x1000 + i * 16,
            nc=0,
            mmio=0,
            cause0=0,
            update=1,
            need_rep=0,
            sched_index=0,
        )
        lrec = await env.step(ldin)
        env.driver.clear_subset(ldin)
        window = [lrec] + await env.steps(6)
        deq_pulses += count_pulses(window, "toLsqEnqCtrl_lqDeq_valid")
        response_pulses += sum(
            count_pulses(window, field)
            for _channel, field in WATCH_RESPONSE_CHANNELS
        )
        expected_ptr = (i + 1) % 120
        if window[-1].post_int("lqDeqPtr_value") != expected_ptr:
            deq_ptr_bad += 1

    env.checker.check_fields(
        "M-ENQ-GATE-LOAD-ALLOC",
        expected={
            "accepted_count": 120,
            "status_bad_count": 0,
            "lqDeq_valid_pulse_count": 120,
            "lqDeqPtr_mismatch_count": 0,
            "response_pulse_count": 0,
        },
        actual={
            "accepted_count": accepted,
            "status_bad_count": status_bad,
            "lqDeq_valid_pulse_count": deq_pulses,
            "lqDeqPtr_mismatch_count": deq_ptr_bad,
            "response_pulse_count": response_pulses,
        },
    )
    assert accepted == 120
    assert status_bad == 0
    assert deq_pulses == 120
    assert deq_ptr_bad == 0
    assert response_pulses == 0

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.accepted_count == 120


def _sbuf_payloads(records):
    payloads = []
    for rec in records:
        for lane in (0, 1):
            if rec.pre_int(f"sbuffer_req_{lane}_valid") == 1:
                payloads.append(
                    {
                        "vaddr": rec.pre_int(f"sbuffer_req_{lane}_bits_vaddr"),
                        "data": rec.pre_int(f"sbuffer_req_{lane}_bits_data"),
                        "mask": rec.pre_int(f"sbuffer_req_{lane}_bits_mask"),
                        "addr": rec.pre_int(f"sbuffer_req_{lane}_bits_addr"),
                        "wline": rec.pre_int(f"sbuffer_req_{lane}_bits_wline"),
                    }
                )
    return payloads


@pytest.mark.scenario("SC-ENQ-GATE-STORE")
@pytest.mark.scenario("SC-STD-IDENTITY")
@pytest.mark.scenario("SC-SBUF-HANDSHAKE")
@pytest.mark.asyncio
async def test_coverage_store_entry_sweep(env):
    """Legal Store enq/STA/STD/sbuffer sweep across all 128 virtual SQ entries.

    Two passes alternate lane 0 and lane 1 with complementary aligned
    address/data values so every StoreQueue entry is allocated, written,
    retired, and toggled. Independent expected: each accepted Store produces
    exactly one sbuffer handshake whose addr/data/mask/vaddr match the
    independent ledger, and the queue returns to empty after each pass.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use({"sbuffer_req_0_ready": 1, "sbuffer_req_1_ready": 1})

    observed = []
    status_bad = 0
    accepted = 0

    for pass_index in range(2):
        lane = pass_index
        if pass_index == 0:
            base_paddr = (1 << 48) - 16
            base_vaddr = (1 << 50) - 16
            data = (1 << 128) - 1
            size = 3
            fu_op = 0x16
            ishyper = 1
        else:
            base_paddr = 0
            base_vaddr = 0
            data = 0
            size = 0
            fu_op = 0x16
            ishyper = 0

        for i in range(128):
            end_ptr = (pass_index * 128 + i + 1) & 0xFF
            sq_value = end_ptr & 0x3F
            sq_second = (end_ptr >> 6) & 1
            sq_first = (end_ptr >> 7) & 1
            rob = pass_index * 128 + i
            pending = tx.issue_enq(
                enq_request(
                    need_alloc=0b10,
                    rob=rob,
                    lq=0,
                    sq_end=sq_value,
                    sq_first=sq_first,
                    sq_second=sq_second,
                    lane=0,
                )
            )
            acc = await tx.wait_accepted(pending, timeout_cycles=4)
            if acc.accepted is True:
                accepted += 1
            if acc.cycle.post_int("sqFull") != 0:
                status_bad += 1

            entry = i & 0x3F
            generation = (i >> 6) & 1
            sta = sta_fields(
                lane,
                entry,
                rob,
                base_paddr,
                mask=0xFF,
                size=size,
                fu_op=fu_op,
                vaddr=base_vaddr,
                ishyper=ishyper,
            )
            records = await env.pulse(sta, settle_cycles=0)
            sta_re = sta_re_fields(
                lane,
                nc=0,
                mmio=0,
                mem_back=1,
                has_exc=0,
                is_last=1,
            )
            r2 = await env.step(sta_re)
            env.driver.clear_subset(sta_re)
            records.append(r2)
            std = std_fields(
                lane,
                entry,
                data,
                fu_op=fu_op,
                sq_first=pass_index,
                sq_second=generation,
            )
            records += await env.pulse(std, settle_cycles=0)
            if rob == 255:
                pending_flag = 1
                pending_value = 0
            else:
                pending_flag = 0
                pending_value = rob + 1
            env.driver.use(
                {
                    "rob_pendingPtr_flag": pending_flag,
                    "rob_pendingPtr_value": pending_value,
                    "rob_pendingPtr_isFormer": 0,
                }
            )
            records += await env.steps(6)
            observed.extend(_sbuf_payloads(records))

        tail = await env.steps(12)
        observed.extend(_sbuf_payloads(tail))
        if tail[-1].post_int("sqEmpty") != 1:
            status_bad += 1

    env.checker.check_fields(
        "M-STD-IDENTITY-FLAGS",
        expected={
            "accepted_count": 256,
            "status_bad_count": 0,
            "sbuffer_handshake_count": 256,
        },
        actual={
            "accepted_count": accepted,
            "status_bad_count": status_bad,
            "sbuffer_handshake_count": len(observed),
        },
    )
    assert accepted == 256
    assert status_bad == 0
    assert len(observed) == 256

    # Verify every sbuffer payload against the independent two-pass ledger.
    expected_payloads = []
    for pass_index in range(2):
        if pass_index == 0:
            exp = {
                "vaddr": (1 << 50) - 16,
                "data": (1 << 128) - 1,
                "mask": 0xFF,
                "addr": (1 << 48) - 16,
                "wline": 0,
            }
        else:
            exp = {
                "vaddr": 0,
                "data": 0,
                "mask": 0x01,
                "addr": 0,
                "wline": 0,
            }
        for _i in range(128):
            expected_payloads.append(dict(exp))
    remaining = [dict(p) for p in observed]
    matched = 0
    for exp in expected_payloads:
        try:
            idx = remaining.index(exp)
        except ValueError:
            continue
        else:
            remaining.pop(idx)
            matched += 1
    env.checker.check_fields(
        "M-SBUF-PAYLOAD-MATCH",
        expected={
            "matched_payload_count": 256,
            "unexpected_payload_count": 0,
        },
        actual={
            "matched_payload_count": matched,
            "unexpected_payload_count": len(remaining),
        },
    )
    assert matched == 256
    assert not remaining

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.accepted_count == 256


def _forward_mask_fields(expected_mask: int, *, lane: int = 0) -> dict[str, int]:
    return {
        f"forward_{lane}_s2Resp_bits_forwardMask_{i}": (expected_mask >> i) & 1
        for i in range(16)
    }


def _forward_data_fields(expected_data: int, *, lane: int = 0) -> dict[str, int]:
    return {
        f"forward_{lane}_s2Resp_bits_forwardData_{i}": (
            expected_data >> (8 * i)
        ) & 0xFF
        for i in range(16)
    }


@pytest.mark.scenario("SC-FORWARD-MISS")
@pytest.mark.asyncio
async def test_coverage_forward_lane_sweep(env):
    """Legal forward query sweep on lanes 1 and 2 with no matching Store.

    Independent expected: each query produces exactly one s2Resp in its own
    lane with forwardMask and forwardData all zero and no other lane response.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)

    lane_results = {}
    for lane in (1, 2):
        for size in (3, 1):
            s0 = forward_s0_fields(lane, 1, 0x2000, size=size)
            r0 = (await env.pulse(s0, settle_cycles=0))[0]
            s1 = {
                f"forward_{lane}_s1Req_paddr": 0x2000,
                f"forward_{lane}_s1Kill": 0,
            }
            r1 = await env.step(s1)
            env.driver.clear_subset(s1)
            window = [r0, r1] + await env.steps(5)
            hits = [
                rec
                for rec in window
                if rec.post_int(f"forward_{lane}_s2Resp_valid") == 1
            ]
            lane_results[(lane, size)] = (len(hits), hits[0] if hits else None)

    expected = {}
    actual = {}
    for lane in (1, 2):
        for size in (3, 1):
            count, rec = lane_results[(lane, size)]
            expected[f"lane{lane}_size{size}_s2Resp_count"] = 1
            actual[f"lane{lane}_size{size}_s2Resp_count"] = count
            mask = (
                sum(
                    rec.post_int(f"forward_{lane}_s2Resp_bits_forwardMask_{i}")
                    << i
                    for i in range(16)
                )
                if rec is not None
                else -1
            )
            data = (
                sum(
                    rec.post_int(f"forward_{lane}_s2Resp_bits_forwardData_{i}")
                    << (8 * i)
                    for i in range(16)
                )
                if rec is not None
                else -1
            )
            expected[f"lane{lane}_size{size}_mask"] = 0
            actual[f"lane{lane}_size{size}_mask"] = mask
            expected[f"lane{lane}_size{size}_data"] = 0
            actual[f"lane{lane}_size{size}_data"] = data

    env.checker.check_fields(
        "M-FORWARD-MISS-NO-DATA", expected=expected, actual=actual
    )
    assert all(v == 1 for k, v in actual.items() if "count" in k)
    assert all(
        v == 0 for k, v in actual.items() if k.endswith("_mask") or k.endswith("_data")
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-RAR-QUERY-NUKE")
@pytest.mark.scenario("SC-RAR-QUERY-REVOKE")
@pytest.mark.asyncio
async def test_coverage_rar_query_lane_sweep(env):
    """Legal RAR query sweep filling all 96 RAR entries on lanes 1 and 2.

    Independent expected: every query before the 96-entry capacity is accepted
    (req_ready=1), each accepted query returns exactly one resp_valid with
    nuke=0 for distinct cache lines, and the 97th query sees req_ready=0.
    """
    tx = env.transactions
    results = {}
    for lane in (1, 2):
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        readies = []
        resp_pulses = 0
        nuke_ones = 0
        for i in range(96):
            fields = rar_query_fields(
                lane, 7 + (i % 8), 1, 0x100000 + i * 0x80
            )
            rec = (await env.pulse(fields, settle_cycles=0))[0]
            readies.append(rec.pre_int(f"ldu_rarNukeQuery_{lane}_req_ready"))
            if rec.post_int(f"ldu_rarNukeQuery_{lane}_resp_valid") == 1:
                resp_pulses += 1
                nuke_ones += rec.post_int(
                    f"ldu_rarNukeQuery_{lane}_resp_bits_nuke"
                )
        tail = await env.steps(4)
        resp_pulses += count_pulses(
            tail, f"ldu_rarNukeQuery_{lane}_resp_valid"
        )
        nuke_ones += sum(
            rec.post_int(f"ldu_rarNukeQuery_{lane}_resp_bits_nuke")
            for rec in tail
            if rec.post_int(f"ldu_rarNukeQuery_{lane}_resp_valid") == 1
        )
        extra = rar_query_fields(lane, 6, 2, 0x5000)
        extra_rec = (await env.pulse(extra, settle_cycles=0))[0]
        extra_ready = extra_rec.pre_int(
            f"ldu_rarNukeQuery_{lane}_req_ready"
        )
        results[lane] = {
            "all_ready": int(all(v == 1 for v in readies)),
            "resp_pulses": resp_pulses,
            "nuke_ones": nuke_ones,
            "extra_ready": extra_ready,
        }

    expected = {}
    actual = {}
    for lane in (1, 2):
        expected[f"lane{lane}_all_ready"] = 1
        actual[f"lane{lane}_all_ready"] = results[lane]["all_ready"]
        expected[f"lane{lane}_resp_valid_pulses"] = 96
        actual[f"lane{lane}_resp_valid_pulses"] = results[lane]["resp_pulses"]
        expected[f"lane{lane}_nuke_ones"] = 0
        actual[f"lane{lane}_nuke_ones"] = results[lane]["nuke_ones"]
        expected[f"lane{lane}_extra_ready"] = 0
        actual[f"lane{lane}_extra_ready"] = results[lane]["extra_ready"]

    env.checker.check_fields(
        "M-RAR-QUERY-BACKPRESSURE", expected=expected, actual=actual
    )
    assert results[1]["all_ready"] == 1 and results[2]["all_ready"] == 1
    assert results[1]["resp_pulses"] == 96
    assert results[2]["resp_pulses"] == 96
    assert results[1]["extra_ready"] == 0 and results[2]["extra_ready"] == 0

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-RAW-QUERY-NOCONFLICT")
@pytest.mark.scenario("SC-RAW-QUERY-REVOKE")
@pytest.mark.asyncio
async def test_coverage_raw_query_lane_sweep(env):
    """Legal RAW query sweep filling all 56 RAW entries on lanes 1 and 2.

    Independent expected: every query before the 56-entry capacity is accepted
    (req_ready=1), no mdpTrain or rollback pulse appears without a conflicting
    Store, and the 57th query sees req_ready=0.
    """
    tx = env.transactions
    results = {}
    for lane in (1, 2):
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        readies = []
        for i in range(56):
            fields = _raw_query_fields(
                lane, 7 + (i % 8), 0x100000 + i * 0x100, sq_idx=1
            )
            rec = (await env.pulse(fields, settle_cycles=0))[0]
            readies.append(
                rec.pre_int(f"ldu_rawNukeQuery_{lane}_req_ready")
            )
        tail = await env.steps(4)
        mdp = count_pulses(tail, "mdpTrain_valid")
        rollback = count_pulses(tail, "nuke_rollback_0_valid")
        extra = _raw_query_fields(lane, 9, 0x6000, sq_idx=2)
        extra_rec = (await env.pulse(extra, settle_cycles=0))[0]
        extra_ready = extra_rec.pre_int(
            f"ldu_rawNukeQuery_{lane}_req_ready"
        )
        results[lane] = {
            "all_ready": int(all(v == 1 for v in readies)),
            "mdp": mdp,
            "rollback": rollback,
            "extra_ready": extra_ready,
        }

    expected = {}
    actual = {}
    for lane in (1, 2):
        expected[f"lane{lane}_all_ready"] = 1
        actual[f"lane{lane}_all_ready"] = results[lane]["all_ready"]
        expected[f"lane{lane}_mdp_pulses"] = 0
        actual[f"lane{lane}_mdp_pulses"] = results[lane]["mdp"]
        expected[f"lane{lane}_rollback_pulses"] = 0
        actual[f"lane{lane}_rollback_pulses"] = results[lane]["rollback"]
        expected[f"lane{lane}_extra_ready"] = 0
        actual[f"lane{lane}_extra_ready"] = results[lane]["extra_ready"]

    env.checker.check_fields(
        "M-RAW-QUERY-BACKPRESSURE", expected=expected, actual=actual
    )
    assert results[1]["all_ready"] == 1 and results[2]["all_ready"] == 1
    assert results[1]["mdp"] == 0 and results[2]["mdp"] == 0
    assert results[1]["extra_ready"] == 0 and results[2]["extra_ready"] == 0

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0
