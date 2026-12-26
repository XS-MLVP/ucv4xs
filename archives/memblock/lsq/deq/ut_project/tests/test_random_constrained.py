"""Constrained-random scenario tests for DeqModule (stage 17).

Every test drives the real native DeqModule DUT through the transaction
environment, derives independent expected values from the candidate formulas
in ut_project/docs/spec/verification/DeqModule.md and scenario_helpers,
compares the observed top-level port snapshots, and settles obligations with
env.finish().  Stimulus comes from a private random.Random stream seeded with
the task seed (request.config --toffee-ut-seed) so a targeted run is
reproducible for a given seed.  No helper reads DUT internals or RTL branches.
All requirements remain inferred/open (document_mode=derive, documents={}).
"""

import random

import pytest

from scenario_helpers import (
    DATA_PATTERN,
    MASK48,
    MASK64,
    RDATA_IDLE,
    assert_fields,
    assert_no_requests,
    lane0_payload,
    lane1_payload,
    rdata_lane0,
    rdata_lane1,
    split_payload,
    sqptr_parts,
    uncache_payload,
)
from transactions import (
    LEGAL_MEMORY_TYPES,
    UNCACHE_LEGAL_MEMORY_TYPES,
    CacheableStoreTxn,
    CboRequestTxn,
    DeqLane,
    DeqTransaction,
    UncacheRequestTxn,
)


def _seed(request):
    """Requested native seed shared with the conftest native_dut fixture."""
    return int(request.config.getoption("--toffee-ut-seed"))


def _rng(request, tag):
    return random.Random((_seed(request) * 0x9E3779B1 + tag) & 0xFFFFFFFF)


def _wb_expected(memory_type, rob_flag, rob_value, rob_former, exc19=0, exc7=0):
    """Independent writeBack payload decode (R-WB/R-EXC candidate formulas)."""
    return {
        "valid": 1,
        "rob_idx_flag": rob_flag,
        "rob_idx_value": rob_value,
        "rob_idx_is_former": rob_former,
        "exc_19": exc19,
        "exc_7": exc7,
        "debug_is_mmio": int(bool(memory_type & 2)),
        "debug_is_ncio": int(bool(memory_type & 1) and not bool(memory_type & 2)),
    }


def _exc_expected(
    memory_type, rob_flag, rob_value, rob_former, vaddr, is_hyper, exc19=0, exc7=0
):
    """Independent exceptionInfo payload decode (R-EXC candidate formula)."""
    return {
        "valid": 1,
        "rob_idx_flag": rob_flag,
        "rob_idx_value": rob_value,
        "rob_idx_is_former": rob_former,
        "exc_19": exc19,
        "exc_7": exc7,
        "vaddr": vaddr & MASK64,
        "is_hyper": is_hyper & 1,
    }


def _dcache_expected(vaddr, paddr_high, cbo_type):
    """Independent CBO DCache request formula (R-CBO candidate formula)."""
    return {
        "req_opcode": cbo_type & 0x3,
        "req_address": (
            ((paddr_high & 0xFFFFFFFFF) << 12) | (vaddr & 0xFFF)
        ) & MASK64,
    }


def _random_store_item(rng):
    """Random legal lane0 store payload fields (data/address/mask space)."""
    return {
        "vaddr": rng.getrandbits(50),
        "paddr_high": rng.getrandbits(36),
        "byte_mask": rng.randrange(1, 1 << 16),
        "data": rng.getrandbits(128),
    }


def _uq_choice(rng, ptr_byte):
    """Choose UQ match/flags/value/valid class; return (idx_byte, valid, match)."""
    mode = rng.randrange(4)
    if mode == 0:
        valid = rng.randint(0, 1)
        return ptr_byte, valid, valid == 1
    if mode == 1:
        flip = 0x80 if rng.randint(0, 1) else 0x40
        return ptr_byte ^ flip, 1, False
    if mode == 2:
        other = (ptr_byte ^ 0x3F) & 0xFF
        if other == ptr_byte:
            other ^= 0x01
        return other, 1, False
    return ptr_byte, 0, False


def _sqptr_fields(prefix, byte):
    first, second, value = sqptr_parts(byte)
    return {
        f"{prefix}_first_flag": first,
        f"{prefix}_second_flag": second,
        f"{prefix}_value": value,
    }


@pytest.mark.random
@pytest.mark.scenario("S-CACHE-LANE0-ALIGN", "S-WLINE-STORE")
async def test_random_cacheable_lane0_payload_alignment(env, request):
    """Random lane0 store offsets/masks/data/addresses/cboType payload check."""
    rng = _rng(request, 0x1001)
    for i in range(12):
        await env.reset()
        env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
        base = _random_store_item(rng)
        fields = rdata_lane0(
            vaddr=base["vaddr"],
            paddr_high=base["paddr_high"],
            byte_mask=base["byte_mask"],
            data=base["data"],
            cbo_type=rng.randrange(4),
            is_hyper=rng.randint(0, 1),
        )
        await env.drive_and_step(env.inputs.updated(**fields), 1)
        offer_snap = env.last_snapshot
        assert offer_snap.outputs["sbuffer_req0"]["valid"] == 0, (
            f"lane0 random sample {i}: no same-cycle flow-through"
        )
        assert offer_snap.outputs["sbuffer_req1"]["valid"] == 0
        assert offer_snap.outputs["counts"]["rdata_move_cnt"] == 1
        await env.update_inputs(1, **RDATA_IDLE)
        fire = env.last_snapshot
        req0 = fire.outputs["sbuffer_req0"]
        assert req0["valid"] == 1, f"lane0 random sample {i}: req0 valid"
        assert_fields(
            req0,
            lane0_payload(
                base["vaddr"], base["paddr_high"], base["byte_mask"], base["data"]
            ),
            f"lane0 random req0 sample {i}",
        )
        assert req0["wline"] == 0, f"lane0 random sample {i}: ordinary store wline"
        assert fire.outputs["sbuffer_req1"]["valid"] == 0
        assert fire.outputs["counts"]["rdata_move_cnt"] == 0
        await env.step(1)
        after = env.last_snapshot
        assert after.outputs["sbuffer_req0"]["valid"] == 0
        assert after.outputs["sbuffer_req1"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-LANE1-NORMAL-PAIR", "S-LANE1-UQ-ADDR-REPLACE")
async def test_random_dual_lane_normal_and_uq_replace(env, request):
    """Random dual-lane payloads and complete-8-bit UQ match/mismatch classes."""
    rng = _rng(request, 0x2002)
    for i in range(10):
        await env.reset()
        env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
        l0 = _random_store_item(rng)
        l1 = _random_store_item(rng)
        ptr0_byte = rng.randrange(256)
        uq_byte, uq_valid, match = _uq_choice(rng, ptr0_byte)
        uq_paddr = rng.getrandbits(48)
        controls = _sqptr_fields("rdata_ptr0", ptr0_byte)
        controls.update(_sqptr_fields("uq_sq_idx", uq_byte))
        controls.update(uq_valid=uq_valid, uq_paddr=uq_paddr)
        env.set_controls(**controls)
        fields = rdata_lane0(
            vaddr=l0["vaddr"],
            paddr_high=l0["paddr_high"],
            byte_mask=l0["byte_mask"],
            data=l0["data"],
        )
        fields.update(
            rdata_lane1(
                vaddr=l1["vaddr"],
                paddr_high=l1["paddr_high"],
                byte_mask=l1["byte_mask"],
                data=l1["data"],
                committed=1,
            )
        )
        await env.drive_and_step(env.inputs.updated(**fields), 1)
        enq = env.last_snapshot
        assert enq.outputs["sbuffer_req0"]["valid"] == 0, f"dual random {i}: no flow-through"
        assert enq.outputs["sbuffer_req1"]["valid"] == 0
        assert enq.outputs["counts"]["rdata_move_cnt"] == 2
        await env.update_inputs(1, **RDATA_IDLE)
        fire = env.last_snapshot
        req0 = fire.outputs["sbuffer_req0"]
        req1 = fire.outputs["sbuffer_req1"]
        assert req0["valid"] == 1 and req1["valid"] == 1, f"dual random {i}: both valid"
        assert_fields(req0, lane0_payload(**l0), f"dual random req0 sample {i}")
        exp1 = lane1_payload(**l1)
        if match:
            exp1 = dict(exp1, addr=uq_paddr & MASK48)
        assert_fields(req1, exp1, f"dual random req1 sample {i} match={match}")
        assert req1["wline"] == 0
        assert fire.outputs["counts"]["rdata_move_cnt"] == 0
        await env.step(1)
        after = env.last_snapshot
        assert after.outputs["sbuffer_req0"]["valid"] == 0
        assert after.outputs["sbuffer_req1"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-SPLIT-SAME-PAGE", "S-SPLIT-UQ-CROSS-PAGE")
async def test_random_split_cross16_segments(env, request):
    """Random cross16 split offsets/payloads with UQ match/mismatch classes."""
    rng = _rng(request, 0x3003)
    deq_txn = DeqTransaction(lane0=DeqLane(committed=1, memory_type=0))
    for i in range(10):
        await env.reset()
        env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
        base = _random_store_item(rng)
        base["vaddr"] = (base["vaddr"] & ~0xF) | rng.randrange(1, 16)
        ptr0_byte = rng.randrange(256)
        uq_byte, uq_valid, match = _uq_choice(rng, ptr0_byte)
        uq_paddr = rng.getrandbits(48)
        addr0_plus = (
            (((base["paddr_high"] & 0xFFFFFFFFF) << 12) | (base["vaddr"] & 0xFF0))
            + 0x10
        ) & MASK48
        if uq_paddr == addr0_plus:
            uq_paddr ^= 0x1000
        controls = _sqptr_fields("rdata_ptr0", ptr0_byte)
        controls.update(_sqptr_fields("uq_sq_idx", uq_byte))
        controls.update(uq_valid=uq_valid, uq_paddr=uq_paddr)
        env.set_controls(**controls)
        fields = rdata_lane0(
            vaddr=base["vaddr"],
            paddr_high=base["paddr_high"],
            byte_mask=base["byte_mask"],
            data=base["data"],
            cross16_byte=1,
        )
        await env.drive_and_step(env.inputs.updated(**fields), 1)
        enq = env.last_snapshot
        assert enq.outputs["sbuffer_req0"]["valid"] == 0, f"split random {i}: no flow-through"
        assert enq.outputs["sbuffer_req1"]["valid"] == 0
        assert enq.outputs["counts"]["rdata_move_cnt"] == 1
        await env.update_inputs(1, **RDATA_IDLE)
        fire = env.last_snapshot
        seg0, seg1 = split_payload(
            base["vaddr"],
            base["paddr_high"],
            base["byte_mask"],
            base["data"],
            uq_paddr=uq_paddr,
            uq_match=match,
        )
        assert fire.outputs["sbuffer_req0"]["valid"] == 1, f"split random {i}: req0 valid"
        assert fire.outputs["sbuffer_req1"]["valid"] == 1, f"split random {i}: req1 valid"
        assert_fields(fire.outputs["sbuffer_req0"], seg0, f"split random req0 sample {i}")
        assert_fields(fire.outputs["sbuffer_req1"], seg1, f"split random req1 sample {i}")
        assert fire.outputs["counts"]["rdata_move_cnt"] == 0
        env.set_controls(
            deq_ptr0_first_flag=0,
            deq_ptr0_second_flag=0,
            deq_ptr0_value=0x10,
            deq_ptr1_first_flag=0,
            deq_ptr1_second_flag=0,
            deq_ptr1_value=0x20,
        )
        snap1 = await env.apply_deq(deq_txn)
        assert snap1.outputs["counts"]["sq_deq_cnt"] == 1, (
            f"split random sample {i}: credit replenished by 1 only"
        )
        snap0 = await env.apply_deq(deq_txn)
        assert snap0.outputs["counts"]["sq_deq_cnt"] == 0
        await env.step(1)
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-BP-FILL-DRAIN")
async def test_random_backpressure_fill_drain_interleave(env, request):
    """Random 1..3 items, symmetric ready holds and fill/drain interleavings."""
    rng = _rng(request, 0x4004)
    await env.reset()
    env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=0)
    items = [_random_store_item(rng) for _ in range(rng.randint(1, 3))]
    handles = []
    queue = []

    def _check_outputs(expected_queue, context, expect_move=0):
        snap = env.last_snapshot
        assert snap is not None
        req0 = snap.outputs["sbuffer_req0"]
        req1 = snap.outputs["sbuffer_req1"]
        assert req0["valid"] == (1 if len(expected_queue) >= 1 else 0), (
            f"{context}: req0 valid"
        )
        assert req1["valid"] == (1 if len(expected_queue) >= 2 else 0), (
            f"{context}: req1 valid"
        )
        if expected_queue:
            assert_fields(
                req0, lane0_payload(**expected_queue[0]), f"{context}: req0 payload"
            )
        if len(expected_queue) >= 2:
            assert_fields(
                req1, lane0_payload(**expected_queue[1]), f"{context}: req1 payload"
            )
        assert snap.outputs["counts"]["rdata_move_cnt"] == expect_move, (
            f"{context}: rdata move cnt"
        )

    async def _drain_once(context):
        nonlocal queue
        env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
        await env.step(1)
        _check_outputs(queue, context)
        queue = queue[2:]
        env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=0)

    for item in items:
        if len(queue) >= 2:
            await _drain_once("forced-drain")
        for _ in range(rng.randint(0, 2)):
            await env.step(1)
            _check_outputs(queue, "hold")
        handle = await env.offer(CacheableStoreTxn(**item))
        handles.append(handle)
        _check_outputs(queue, "offer-edge", expect_move=1)
        queue.append(item)
        if rng.random() < 0.35 and queue:
            await _drain_once("optional-drain")
    while queue:
        await _drain_once("final-drain")
    await env.step(1)
    _check_outputs([], "empty-after-drain")
    assert all(h.completed for h in handles), "all offered stores drained"
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario(
    "S-CBO-ZERO-FLOW",
    "S-WLINE-CBO-ZERO",
    "S-CBO-WAIT-BOUNDARY",
    "S-WB-CBO-PAYLOAD",
)
async def test_random_cbo_zero_flow_payload_and_waits(env, request):
    """Random CBO.zero payload/rob/isHyper with random state waits/backpressure."""
    rng = _rng(request, 0x5005)
    for i in range(6):
        await env.reset()
        rob_flag = rng.randint(0, 1)
        rob_value = rng.randrange(256)
        rob_former = rng.randint(0, 1)
        env.set_controls(
            sbuffer_req0_ready=1,
            sbuffer_req1_ready=1,
            sbuffer_resp_empty=0,
            writeback_ready=0,
            head_rob_flag=rob_flag,
            head_rob_value=rob_value,
            head_rob_is_former=rob_former,
        )
        base = _random_store_item(rng)
        is_hyper = rng.randint(0, 1)
        txn = CboRequestTxn(
            vaddr=base["vaddr"],
            paddr_high=base["paddr_high"],
            byte_mask=base["byte_mask"],
            data=base["data"],
            cbo_type=0b11,
            memory_type=0,
            is_hyper=is_hyper,
        )
        handle = await env.offer(txn)
        assert handle.kind == "cbo"
        assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0
        await env.step(1)
        enq = env.last_snapshot
        assert enq.outputs["sbuffer_req0"]["valid"] == 0, f"cbo-zero sample {i}: enqueue"
        assert enq.outputs["counts"]["rdata_move_cnt"] == 0
        await env.step(1)
        req_snap = env.last_snapshot
        req0 = req_snap.outputs["sbuffer_req0"]
        assert req0["valid"] == 1, f"cbo-zero sample {i}: req0 valid"
        assert_fields(
            req0,
            lane0_payload(
                base["vaddr"],
                base["paddr_high"],
                base["byte_mask"],
                base["data"],
                wline=1,
            ),
            f"cbo-zero req0 sample {i}",
        )
        assert req0["wline"] == 1
        assert req_snap.outputs["sbuffer_req1"]["valid"] == 0
        assert req_snap.outputs["sbuffer_ctrl"]["flush"] == 1
        assert req_snap.outputs["counts"]["rdata_move_cnt"] == 0
        for _ in range(rng.randint(0, 2)):
            await env.step(1)
            hold = env.last_snapshot
            assert hold.outputs["sbuffer_ctrl"]["flush"] == 1
            assert hold.outputs["sbuffer_req0"]["valid"] == 0
            assert hold.outputs["counts"]["rdata_move_cnt"] == 0
        env.set_controls(sbuffer_resp_empty=1)
        await env.step(1)
        drain = env.last_snapshot
        assert drain.outputs["sbuffer_ctrl"]["flush"] == 1
        assert drain.outputs["sbuffer_req0"]["valid"] == 0
        exp_wb = _wb_expected(0, rob_flag, rob_value, rob_former)
        exp_exc = _exc_expected(
            0, rob_flag, rob_value, rob_former, base["vaddr"], is_hyper
        )
        await env.step(1)
        wb = env.last_snapshot
        assert wb.outputs["writeback"]["valid"] == 1, f"cbo-zero sample {i}: wb valid"
        assert wb.outputs["exception_info"]["valid"] == 1
        assert_fields(wb.outputs["writeback"], exp_wb, f"cbo-zero wb hold sample {i}")
        assert_fields(
            wb.outputs["exception_info"], exp_exc, f"cbo-zero exc hold sample {i}"
        )
        assert wb.outputs["counts"]["rdata_move_cnt"] == 0
        for _ in range(rng.randint(0, 2)):
            await env.step(1)
            hold = env.last_snapshot
            assert hold.outputs["writeback"]["valid"] == 1
            assert_fields(hold.outputs["writeback"], exp_wb, f"cbo-zero wb hold2 sample {i}")
            assert_fields(
                hold.outputs["exception_info"], exp_exc, f"cbo-zero exc hold2 sample {i}"
            )
            assert hold.outputs["counts"]["rdata_move_cnt"] == 0
        env.set_controls(writeback_ready=1)
        completion = await handle.wait_completed(timeout_cycles=4)
        assert completion.action == "complete"
        assert completion.identity["path"] == "cbo_writeback"
        assert handle.completed
        fire = env.last_snapshot
        assert fire.outputs["writeback"]["valid"] == 1
        assert_fields(fire.outputs["writeback"], exp_wb, f"cbo-zero wb fire sample {i}")
        assert_fields(
            fire.outputs["exception_info"], exp_exc, f"cbo-zero exc fire sample {i}"
        )
        assert fire.outputs["counts"]["rdata_move_cnt"] == 1
        await env.step(1)
        after = env.last_snapshot
        assert after.outputs["writeback"]["valid"] == 0
        assert after.outputs["sbuffer_ctrl"]["flush"] == 0
        assert after.outputs["sbuffer_req0"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario(
    "S-CBO-NONZERO-FLOW",
    "S-WLINE-CBO-NONZERO",
    "S-CBO-WAIT-BOUNDARY",
    "S-WB-CBO-PAYLOAD",
    "S-EXC-CAPTURE-MAP",
)
async def test_random_cbo_nonzero_flow_exception_and_waits(env, request):
    """Random CBO non-zero type/payload/rob/isHyper/corrupt-denied and waits."""
    rng = _rng(request, 0x6006)
    for i in range(8):
        await env.reset()
        rob_flag = rng.randint(0, 1)
        rob_value = rng.randrange(256)
        rob_former = rng.randint(0, 1)
        cbo_type = rng.choice((0, 1, 2))
        corrupt = rng.randint(0, 1)
        denied = rng.randint(0, 1)
        env.set_controls(
            sbuffer_resp_empty=0,
            dcache_req_ready=0,
            writeback_ready=1,
            head_rob_flag=rob_flag,
            head_rob_value=rob_value,
            head_rob_is_former=rob_former,
        )
        base = _random_store_item(rng)
        is_hyper = rng.randint(0, 1)
        txn = CboRequestTxn(
            vaddr=base["vaddr"],
            paddr_high=base["paddr_high"],
            byte_mask=base["byte_mask"],
            data=base["data"],
            cbo_type=cbo_type,
            memory_type=0,
            is_hyper=is_hyper,
        )
        handle = await env.offer(txn)
        assert env.last_snapshot.outputs["sbuffer_ctrl"]["flush"] == 0
        assert env.last_snapshot.outputs["dcache"]["req_valid"] == 0
        await env.step(1)
        flush_snap = env.last_snapshot
        assert flush_snap.outputs["sbuffer_ctrl"]["flush"] == 1, f"cbo-nonzero sample {i}: flush"
        assert flush_snap.outputs["dcache"]["req_valid"] == 0
        assert flush_snap.outputs["sbuffer_req0"]["valid"] == 0
        assert flush_snap.outputs["sbuffer_req1"]["valid"] == 0
        for _ in range(rng.randint(0, 2)):
            await env.step(1)
            hold = env.last_snapshot
            assert hold.outputs["sbuffer_ctrl"]["flush"] == 1
            assert hold.outputs["dcache"]["req_valid"] == 0
            assert hold.outputs["counts"]["rdata_move_cnt"] == 0
        env.set_controls(sbuffer_resp_empty=1)
        await env.step(1)
        assert env.last_snapshot.outputs["sbuffer_ctrl"]["flush"] == 1
        assert env.last_snapshot.outputs["dcache"]["req_valid"] == 0
        await env.step(1)
        exp_dc = _dcache_expected(base["vaddr"], base["paddr_high"], cbo_type)
        held_req = env.last_snapshot
        assert held_req.outputs["dcache"]["req_valid"] == 1, f"cbo-nonzero sample {i}: req valid"
        assert held_req.outputs["dcache"]["resp_ready"] == 0
        assert_fields(held_req.outputs["dcache"], exp_dc, f"cbo-nonzero req hold sample {i}")
        assert held_req.outputs["counts"]["rdata_move_cnt"] == 0
        for _ in range(rng.randint(0, 2)):
            await env.step(1)
            hold = env.last_snapshot
            assert hold.outputs["dcache"]["req_valid"] == 1
            assert_fields(hold.outputs["dcache"], exp_dc, f"cbo-nonzero req hold2 sample {i}")
            assert hold.outputs["counts"]["rdata_move_cnt"] == 0
        env.set_controls(dcache_req_ready=1)
        acceptance = await handle.wait_accepted(timeout_cycles=4)
        assert acceptance.action == "accept"
        assert acceptance.identity["opcode"] == cbo_type & 3
        acc = env.last_snapshot
        assert acc.outputs["dcache"]["req_valid"] == 1
        assert_fields(acc.outputs["dcache"], exp_dc, f"cbo-nonzero req accept sample {i}")
        for _ in range(rng.randint(0, 2)):
            await env.step(1)
            wait_resp = env.last_snapshot
            assert wait_resp.outputs["dcache"]["req_valid"] == 0
            assert wait_resp.outputs["dcache"]["resp_ready"] == 1
            assert wait_resp.outputs["writeback"]["valid"] == 0
            assert wait_resp.outputs["counts"]["rdata_move_cnt"] == 0
        env.set_controls(
            dcache_resp_valid=1,
            dcache_resp_corrupt=corrupt,
            dcache_resp_denied=denied,
        )
        response = await handle.wait_response(timeout_cycles=4)
        assert response.action == "response"
        assert response.identity["corrupt"] == corrupt
        assert response.identity["denied"] == denied
        resp_snap = env.last_snapshot
        assert resp_snap.outputs["dcache"]["resp_ready"] == 1
        assert resp_snap.outputs["writeback"]["valid"] == 0
        assert resp_snap.outputs["counts"]["rdata_move_cnt"] == 0
        env.set_controls(dcache_resp_valid=0)
        exp_wb = _wb_expected(
            0, rob_flag, rob_value, rob_former, exc19=corrupt, exc7=denied
        )
        exp_exc = _exc_expected(
            0,
            rob_flag,
            rob_value,
            rob_former,
            base["vaddr"],
            is_hyper,
            exc19=corrupt,
            exc7=denied,
        )
        completion = await handle.wait_completed(timeout_cycles=4)
        assert completion.action == "complete"
        assert completion.identity["path"] == "cbo_writeback"
        assert handle.completed
        fire = env.last_snapshot
        assert fire.outputs["writeback"]["valid"] == 1
        assert_fields(fire.outputs["writeback"], exp_wb, f"cbo-nonzero wb fire sample {i}")
        assert_fields(
            fire.outputs["exception_info"], exp_exc, f"cbo-nonzero exc fire sample {i}"
        )
        assert fire.outputs["counts"]["rdata_move_cnt"] == 1
        await env.step(1)
        after = env.last_snapshot
        assert after.outputs["writeback"]["valid"] == 0
        assert after.outputs["sbuffer_ctrl"]["flush"] == 0
        assert after.outputs["dcache"]["req_valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario(
    "S-UNCACHE-REQ-FIELDS",
    "S-UNCACHE-BACKPRESSURE-HOLD",
    "S-MMIO-RESP-WB",
    "S-WB-MMIO-PAYLOAD",
    "S-NC-IDRESP-COMPLETE",
    "S-DOMAIN-CONFORMANCE",
)
async def test_random_uncache_request_and_mmio_backpressure(env, request):
    """Random legal memoryType/payload/pointer/rob and bounded wait lengths.

    Field sources/encodings recorded per sample: PSQ/VSQ lane0 rdata fields
    (vaddr/paddrHigh/byteMask/data/memoryType/isHyper), VSQ headRobIdx,
    rdataPtrExt_0 complete 8-bit pointer (flags dropped from 7-bit id),
    UncacheBuffer req_ready/idResp/resp and writeBack_ready consumers.
    Hold windows: request payload held while req_ready=0; state2/state3 waits
    vary 0..2 cycles; writeBack payload held while writeBack_ready=0.
    """
    rng = _rng(request, 0x7007)
    for i in range(10):
        await env.reset()
        memory_type = rng.choice(sorted(UNCACHE_LEGAL_MEMORY_TYPES))
        rob_flag = rng.randint(0, 1)
        rob_value = rng.randrange(256)
        rob_former = rng.randint(0, 1)
        ptr_byte = rng.randrange(256)
        ptr_value = ptr_byte & 0x3F
        is_hyper = rng.randint(0, 1)
        env.set_controls(
            uncache_req_ready=0,
            writeback_ready=0,
            head_rob_flag=rob_flag,
            head_rob_value=rob_value,
            head_rob_is_former=rob_former,
            **_sqptr_fields("rdata_ptr0", ptr_byte),
        )
        base = _random_store_item(rng)
        txn = UncacheRequestTxn(
            vaddr=base["vaddr"],
            paddr_high=base["paddr_high"],
            byte_mask=base["byte_mask"],
            data=base["data"],
            memory_type=memory_type,
            is_hyper=is_hyper,
        )
        handle = await env.offer(txn)
        assert handle.kind == "uncache"
        expected_req = uncache_payload(
            base["vaddr"],
            base["paddr_high"],
            base["byte_mask"],
            base["data"],
            memory_type,
            rob_flag=rob_flag,
            rob_value=rob_value,
            rob_former=rob_former,
            id_value=ptr_value,
        )
        await env.step(1)
        held = env.last_snapshot
        assert held.outputs["uncache_req"]["valid"] == 1, f"uncache random {i}: req valid"
        assert held.outputs["mmio_busy"]["mmio_busy"] == 1
        assert_fields(held.outputs["uncache_req"], expected_req, f"uncache random req hold {i}")
        assert held.outputs["counts"]["rdata_move_cnt"] == 0
        for _ in range(rng.randint(0, 2)):
            await env.step(1)
            hold = env.last_snapshot
            assert hold.outputs["uncache_req"]["valid"] == 1
            assert_fields(
                hold.outputs["uncache_req"], expected_req, f"uncache random req hold2 {i}"
            )
            assert hold.outputs["counts"]["rdata_move_cnt"] == 0
        env.set_controls(uncache_req_ready=1)
        acceptance = await handle.wait_accepted(timeout_cycles=4)
        assert acceptance.action == "accept"
        assert acceptance.identity["id"] == ptr_value
        assert acceptance.identity["nc"] == expected_req["nc"]
        acc = env.last_snapshot
        assert acc.outputs["uncache_req"]["valid"] == 1
        assert_fields(acc.outputs["uncache_req"], expected_req, f"uncache random req accept {i}")
        assert acc.outputs["counts"]["rdata_move_cnt"] == 0
        if expected_req["nc"]:
            for _ in range(rng.randint(0, 2)):
                await env.step(1)
                wait_snap = env.last_snapshot
                assert not handle.completed
                assert wait_snap.outputs["uncache_req"]["valid"] == 0
                assert wait_snap.outputs["mmio_busy"]["mmio_busy"] == 1
                assert wait_snap.outputs["writeback"]["valid"] == 0
                assert wait_snap.outputs["exception_info"]["valid"] == 0
                assert wait_snap.outputs["counts"]["rdata_move_cnt"] == 0
            h_2lq = rng.randint(0, 2)
            if h_2lq:
                env.set_controls(
                    uncache_id_resp_valid=1, uncache_id_resp_is2lq=1
                )
                for _ in range(h_2lq):
                    await env.step(1)
                    wait_snap = env.last_snapshot
                    assert not handle.completed
                    assert wait_snap.outputs["uncache_req"]["valid"] == 0
                    assert wait_snap.outputs["mmio_busy"]["mmio_busy"] == 1
                    assert wait_snap.outputs["writeback"]["valid"] == 0
                    assert wait_snap.outputs["counts"]["rdata_move_cnt"] == 0
                env.set_controls(uncache_id_resp_is2lq=0)
            else:
                env.set_controls(
                    uncache_id_resp_valid=1, uncache_id_resp_is2lq=0
                )
            response = await handle.wait_response(timeout_cycles=4)
            assert response.action == "complete"
            assert response.identity["path"] == "nc_idresp"
            assert handle.completed
            done = env.last_snapshot
            assert done.outputs["counts"]["rdata_move_cnt"] == 1
            assert done.outputs["uncache_req"]["valid"] == 0
            assert done.outputs["writeback"]["valid"] == 0
            assert done.outputs["exception_info"]["valid"] == 0
            env.set_controls(uncache_id_resp_valid=0)
            await env.step(1)
            after = env.last_snapshot
            assert after.outputs["mmio_busy"]["mmio_busy"] == 0
            assert after.outputs["uncache_req"]["valid"] == 0
            assert after.outputs["writeback"]["valid"] == 0
            assert after.outputs["counts"]["rdata_move_cnt"] == 0
        else:
            for _ in range(rng.randint(0, 2)):
                await env.step(1)
                wait_snap = env.last_snapshot
                assert not handle.completed
                assert wait_snap.outputs["uncache_req"]["valid"] == 0
                assert wait_snap.outputs["mmio_busy"]["mmio_busy"] == 1
                assert wait_snap.outputs["writeback"]["valid"] == 0
                assert wait_snap.outputs["counts"]["rdata_move_cnt"] == 0
            env.set_controls(uncache_resp_valid=1)
            await env.step(1)
            state3 = env.last_snapshot
            assert state3.outputs["uncache_req"]["valid"] == 0
            assert state3.outputs["writeback"]["valid"] == 0
            assert state3.outputs["mmio_busy"]["mmio_busy"] == 1
            assert state3.outputs["counts"]["rdata_move_cnt"] == 0
            env.set_controls(uncache_resp_valid=0)
            await env.step(1)
            exp_wb = _wb_expected(
                memory_type, rob_flag, rob_value, rob_former
            )
            exp_exc = _exc_expected(
                memory_type,
                rob_flag,
                rob_value,
                rob_former,
                base["vaddr"],
                is_hyper,
            )
            wb = env.last_snapshot
            assert wb.outputs["writeback"]["valid"] == 1, f"uncache random {i}: mmio wb valid"
            assert wb.outputs["exception_info"]["valid"] == 1
            assert_fields(wb.outputs["writeback"], exp_wb, f"uncache random wb hold {i}")
            assert_fields(wb.outputs["exception_info"], exp_exc, f"uncache random exc hold {i}")
            assert wb.outputs["counts"]["rdata_move_cnt"] == 0
            for _ in range(rng.randint(0, 2)):
                await env.step(1)
                hold = env.last_snapshot
                assert hold.outputs["writeback"]["valid"] == 1
                assert_fields(hold.outputs["writeback"], exp_wb, f"uncache random wb hold2 {i}")
                assert_fields(
                    hold.outputs["exception_info"], exp_exc, f"uncache random exc hold2 {i}"
                )
                assert hold.outputs["counts"]["rdata_move_cnt"] == 0
            env.set_controls(writeback_ready=1)
            completion = await handle.wait_completed(timeout_cycles=4)
            assert completion.action == "complete"
            assert completion.identity["path"] == "mmio_writeback"
            assert handle.completed
            fire = env.last_snapshot
            assert fire.outputs["writeback"]["valid"] == 1
            assert_fields(fire.outputs["writeback"], exp_wb, f"uncache random wb fire {i}")
            assert_fields(fire.outputs["exception_info"], exp_exc, f"uncache random exc fire {i}")
            assert fire.outputs["counts"]["rdata_move_cnt"] == 1
            await env.step(1)
            after = env.last_snapshot
            assert after.outputs["writeback"]["valid"] == 0
            assert after.outputs["exception_info"]["valid"] == 0
            assert after.outputs["mmio_busy"]["mmio_busy"] == 0
            assert after.outputs["counts"]["rdata_move_cnt"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0


def _uses_credit(lane):
    return (
        ((lane.memory_type & 3) == 0)
        and not bool(lane.is_cbo)
        and not bool(lane.vec_inactive)
    )


def _expected_deq_mask(lane0, lane1, credit):
    uses0 = _uses_credit(lane0)
    uses1 = _uses_credit(lane1)
    cond0 = (credit != 0) if uses0 else bool(lane0.handle_finish or lane0.vec_inactive)
    mask0 = bool(lane0.committed) and cond0
    if uses1:
        cond1 = (credit >= 2) if uses0 else (credit != 0)
    else:
        cond1 = bool(lane1.handle_finish or lane1.vec_inactive)
    mask1 = mask0 and bool(lane1.committed) and cond1
    return int(mask0), int(mask1), int(mask0) + int(mask1)


def _next_ptr_fields(prefix, byte, count):
    nxt = (byte + count) & 0xFF
    first, second, value = sqptr_parts(nxt)
    return {
        f"{prefix}_first_flag": first,
        f"{prefix}_second_flag": second,
        f"{prefix}_value": value,
    }


@pytest.mark.random
@pytest.mark.scenario(
    "S-CREDIT-DEQ-BOUNDARY",
    "S-UQREADY-MATCH-MISMATCH",
    "S-VECINACTIVE-PREFIX",
)
async def test_random_deq_credit_ledger(env, request):
    """Random credit 0..3, deq control combinations, 8-bit pointers and UQ match."""
    rng = _rng(request, 0x8008)
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    credit = 0
    n_stores = rng.randint(0, 3)
    for _ in range(n_stores):
        item = _random_store_item(rng)
        handle = await env.offer(CacheableStoreTxn(**item))
        acceptance = await handle.wait_accepted(timeout_cycles=4)
        assert acceptance.action == "complete"
        assert handle.completed
        credit = (credit + 1) & 0x7F
    legal_types = sorted(LEGAL_MEMORY_TYPES)
    for step in range(8):
        l0 = DeqLane(
            vec_inactive=rng.randint(0, 1),
            committed=rng.randint(0, 1),
            handle_finish=rng.randint(0, 1),
            is_cbo=rng.randint(0, 1),
            memory_type=rng.choice(legal_types),
        )
        l1 = DeqLane(
            vec_inactive=rng.randint(0, 1),
            committed=rng.randint(0, 1),
            handle_finish=rng.randint(0, 1),
            is_cbo=rng.randint(0, 1),
            memory_type=rng.choice(legal_types),
        )
        ptr0_byte = rng.randrange(256)
        ptr1_byte = rng.randrange(256)
        uq_byte, uq_valid, _match = _uq_choice(rng, ptr0_byte)
        controls = _sqptr_fields("deq_ptr0", ptr0_byte)
        controls.update(_sqptr_fields("deq_ptr1", ptr1_byte))
        controls.update(_sqptr_fields("uq_sq_idx", uq_byte))
        controls.update(uq_valid=uq_valid)
        env.set_controls(**controls)
        mask0, mask1, count = _expected_deq_mask(l0, l1, credit)
        snap = await env.apply_deq(DeqTransaction(lane0=l0, lane1=l1))
        assert snap.outputs["counts"]["sq_deq_cnt"] == count, (
            f"deq random step {step}: sq_deq_cnt credit={credit}"
        )
        assert snap.outputs["counts"]["rdata_move_cnt"] == 0
        pe = snap.outputs["ptr_ext"]
        exp_next0 = _next_ptr_fields("deq_next0", ptr0_byte, count)
        exp_next1 = _next_ptr_fields("deq_next1", ptr1_byte, count)
        for key, value in exp_next0.items():
            assert pe[key] == value, f"deq random step {step}: {key}"
        for key, value in exp_next1.items():
            assert pe[key] == value, f"deq random step {step}: {key}"
        expected_ready = int((ptr0_byte == uq_byte) and count != 0)
        assert snap.outputs["unalign_queue"]["ready"] == expected_ready, (
            f"deq random step {step}: uq ready ptr={ptr0_byte:#04x} idx={uq_byte:#04x}"
        )
        credit = (
            credit
            - int(mask0 and _uses_credit(l0))
            - int(mask1 and _uses_credit(l1))
        ) & 0x7F
    counts = await env.finish(
        timeout_cycles=4,
        observe_cycles=1,
        require_offer=n_stores > 0,
        require_accept=n_stores > 0,
    )
    assert counts["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-FORCEWRITE-HYSTERESIS", "S-FORCEWRITE-RESET-RANGE")
async def test_random_forcewrite_valid_cnt_hysteresis(env, request):
    """Random validCnt history with threshold-biased draws and reset pulses."""
    rng = _rng(request, 0x9009)
    await env.reset()
    fw = 0
    for step in range(24):
        if rng.random() < 0.5:
            value = rng.choice([0, 1, 53, 54, 55, 59, 60, 61, 128, 255])
        else:
            value = rng.randrange(256)
        reset_flag = 1 if rng.random() < 0.12 else 0
        await env.update_inputs(1, reset=reset_flag, valid_cnt=value)
        snap = env.last_snapshot
        observed = snap.outputs["sbuffer_ctrl"]["force_write"]
        if reset_flag:
            assert observed == 0, f"forcewrite random step {step}: reset clears forceWrite"
            fw = 0
        else:
            assert observed == fw, (
                f"forcewrite random step {step}: validCnt={value} expected={fw}"
            )
            fw = int(value > 59 or (value > 54 and fw))
    await env.update_inputs(1, reset=0)
    counts = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert counts["outstanding"] == 0
