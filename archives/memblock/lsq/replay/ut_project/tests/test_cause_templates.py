"""Implemented scenarios: dependency cause classes (LRQ-CAUSE-*)."""

from __future__ import annotations

import pytest

from env.transactions import (
    CAUSE_DM,
    CAUSE_FF,
    CAUSE_MA,
    CAUSE_RAR,
    CAUSE_RAW,
    CAUSE_SMF,
    CAUSE_TM,
    CAUSE_UNCACHE,
    LqPtr,
    RobPtr,
    SqPtr,
)
from _lqr_support import (
    assert_slots_never_selected,
    build_enq,
    complete_all,
    drive_with_raw,
    enter_special_mode,
    expect_slot_fire,
    fill_slots,
    owner_alloc_values,
    pulse,
    pulse_redirect,
    step_cycle,
)


async def reset_env(env):
    """Reset DUT and zero all persistent raw inputs used by cause scenarios."""
    ports = {
        "io_robHeadPtr_flag": 0,
        "io_robHeadPtr_value": 0,
        "io_robHeadPtr_isFormer": 0,
        "io_robHeadIsLoad": 0,
        "io_ldWbPtr_flag": 0,
        "io_ldWbPtr_value": 0,
        "io_rarFull": 0,
        "io_rawFull": 0,
        "io_sqEmpty": 0,
        "io_sqDeqPtr_first_flag": 0,
        "io_sqDeqPtr_second_flag": 0,
        "io_sqDeqPtr_value": 0,
        "io_physicalUpperSqIdx_first_flag": 0,
        "io_physicalUpperSqIdx_second_flag": 0,
        "io_physicalUpperSqIdx_value": 0,
        "io_stAddrReadySqPtr_first_flag": 0,
        "io_stAddrReadySqPtr_second_flag": 0,
        "io_stAddrReadySqPtr_value": 0,
        "io_stDataReadySqPtr_first_flag": 0,
        "io_stDataReadySqPtr_second_flag": 0,
        "io_stDataReadySqPtr_value": 0,
        "io_redirect_valid": 0,
        "io_redirect_bits_level": 0,
        "io_redirect_bits_robIdx_flag": 0,
        "io_redirect_bits_robIdx_value": 0,
        "io_redirect_bits_robIdx_isFormer": 0,
        "io_mmioWakeup_valid": 0,
        "io_mmioWakeup_bits_flag": 0,
        "io_mmioWakeup_bits_value": 0,
        "io_ncWakeup_valid": 0,
        "io_ncWakeup_bits_flag": 0,
        "io_ncWakeup_bits_value": 0,
        "io_tlb_hint_resp_valid": 0,
        "io_tlb_hint_resp_bits_id": 0,
        "io_tlb_hint_resp_bits_replay_all": 0,
        "io_fast_tlb_hint_valid": 0,
        "io_fast_tlb_hint_bits_id": 0,
    }
    for lane in range(2):
        ports[f"io_loadWakeup_{lane}_valid"] = 0
        ports[f"io_loadWakeup_{lane}_bits_mshrId"] = 0
        ports[f"io_storeAddrWakeup_{lane}_valid"] = 0
        ports[f"io_storeAddrWakeup_{lane}_bits_sqIdx_first_flag"] = 0
        ports[f"io_storeAddrWakeup_{lane}_bits_sqIdx_second_flag"] = 0
        ports[f"io_storeAddrWakeup_{lane}_bits_sqIdx_value"] = 0
        ports[f"io_storeDataWakeup_{lane}_valid"] = 0
        ports[f"io_storeDataWakeup_{lane}_bits_sqIdx_first_flag"] = 0
        ports[f"io_storeDataWakeup_{lane}_bits_sqIdx_second_flag"] = 0
        ports[f"io_storeDataWakeup_{lane}_bits_sqIdx_value"] = 0
        ports[f"io_storeDataWrite_{lane}_valid"] = 0
        ports[f"io_storeDataWrite_{lane}_bits_first_flag"] = 0
        ports[f"io_storeDataWrite_{lane}_bits_second_flag"] = 0
        ports[f"io_storeDataWrite_{lane}_bits_value"] = 0
        ports[f"io_l2_hint_{lane}_valid"] = 0
        ports[f"io_l2_hint_{lane}_bits_sourceId"] = 0
        ports[f"io_l2_hint_{lane}_bits_isKeyword"] = 0
    for idx in range(64):
        ports[f"io_stAddrReadyVec_{idx}"] = 0
        ports[f"io_stDataReadyVec_{idx}"] = 0
    env.set_inputs(**ports)
    await env.reset()


async def _single_slot(env, seq=1, *, lq_value=None, lq_flag=0, rob_value=None):
    if lq_value is None and rob_value is None:
        return (await fill_slots(env, 1, uid_start=seq, ready=(0, 0, 0)))[0]
    req = owner_alloc_values(
        0,
        (seq if rob_value is None else rob_value),
        (0x20 if lq_value is None else lq_value),
        lq_flag=lq_flag,
    )
    out = await env.alloc(req)
    return out.slot(0), req


async def _blocked_then_fire(env, slot, *, blocked_cycles=2, timeout=8, ready=(1, 1, 1)):
    await assert_slots_never_selected(env, [slot], blocked_cycles, ready=ready)
    return await expect_slot_fire(env, slot, timeout_cycles=timeout, ready=ready)


@pytest.mark.scenario("SC-CAUSE-MA-STORE-READY")
async def test_sc_cause_ma_store_ready(env):
    # 1. Positive: stAddrReadySqPtr passes blockSqIdx.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 1)
    block = SqPtr(0, 0, 5)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_MA, addr_inv_sq_idx=block)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2, ready=(1, 1, 1))
    env.set_inputs(
        io_stAddrReadySqPtr_first_flag=0,
        io_stAddrReadySqPtr_second_flag=0,
        io_stAddrReadySqPtr_value=10,
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # 2. Positive: non-strict readyVec[block] + physicalUpper covers block.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 2)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_MA, addr_inv_sq_idx=block)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    env.set_inputs(
        io_physicalUpperSqIdx_first_flag=0,
        io_physicalUpperSqIdx_second_flag=0,
        io_physicalUpperSqIdx_value=10,
        io_stAddrReadyVec_5=1,
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # 3. Positive: sqEmpty=1.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 3)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_MA, addr_inv_sq_idx=block)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    env.set_inputs(io_sqEmpty=1)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # 4. Negative: strict=1 blocks the readyVec path.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 4)
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_MA,
        addr_inv_sq_idx=block,
        uop_overrides={"load_wait_strict": 1},
    )
    assert (await env.offer(req)).accepted(0)
    env.set_inputs(
        io_physicalUpperSqIdx_first_flag=0,
        io_physicalUpperSqIdx_second_flag=0,
        io_physicalUpperSqIdx_value=10,
        io_stAddrReadyVec_5=1,
    )
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_sqEmpty=1)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # 5. Negative: ready vector wrong position.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 5)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_MA, addr_inv_sq_idx=block)
    assert (await env.offer(req)).accepted(0)
    env.set_inputs(
        io_physicalUpperSqIdx_first_flag=0,
        io_physicalUpperSqIdx_second_flag=0,
        io_physicalUpperSqIdx_value=10,
        io_stAddrReadyVec_6=1,
    )
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_stAddrReadyVec_6=0, io_stAddrReadyVec_5=1)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # 6. Negative: physicalUpper does not cover blockSqIdx.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 6)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_MA, addr_inv_sq_idx=block)
    assert (await env.offer(req)).accepted(0)
    env.set_inputs(
        io_physicalUpperSqIdx_first_flag=0,
        io_physicalUpperSqIdx_second_flag=0,
        io_physicalUpperSqIdx_value=3,
        io_stAddrReadyVec_5=1,
    )
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_physicalUpperSqIdx_value=10)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # 7. Negative: wrong flag on ready pointer.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 7)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_MA, addr_inv_sq_idx=block)
    assert (await env.offer(req)).accepted(0)
    env.set_inputs(
        io_stAddrReadySqPtr_first_flag=1,
        io_stAddrReadySqPtr_second_flag=0,
        io_stAddrReadySqPtr_value=10,
    )
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_stAddrReadySqPtr_first_flag=0)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-CAUSE-MA-WAKEUP")
async def test_sc_cause_ma_wakeup(env):
    block = SqPtr(0, 0, 5)
    wake = {
        "io_storeAddrWakeup_0_valid": 1,
        "io_storeAddrWakeup_0_bits_sqIdx_first_flag": 0,
        "io_storeAddrWakeup_0_bits_sqIdx_second_flag": 0,
        "io_storeAddrWakeup_0_bits_sqIdx_value": 5,
    }
    # Positive: matching delayed addr wakeup inside physical window (lane 0).
    await reset_env(env)
    env.set_inputs(
        io_sqDeqPtr_first_flag=0, io_sqDeqPtr_second_flag=0, io_sqDeqPtr_value=0
    )
    slot, alloc = await _single_slot(env, 1)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_MA, addr_inv_sq_idx=block)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    pulse_out = await pulse(env, **wake)
    response = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert response.cycle > pulse_out.sample.cycle
    await env.complete(slot)

    # Positive: matching wakeup on lane 1.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 2)
    block7 = SqPtr(0, 0, 7)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_MA, addr_inv_sq_idx=block7)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    await pulse(
        env,
        io_storeAddrWakeup_1_valid=1,
        io_storeAddrWakeup_1_bits_sqIdx_first_flag=0,
        io_storeAddrWakeup_1_bits_sqIdx_second_flag=0,
        io_storeAddrWakeup_1_bits_sqIdx_value=7,
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: matching sqIdx but outside sqDeqPtr physical window.
    await reset_env(env)
    env.set_inputs(
        io_sqDeqPtr_first_flag=0, io_sqDeqPtr_second_flag=0, io_sqDeqPtr_value=10
    )
    slot, alloc = await _single_slot(env, 3)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_MA, addr_inv_sq_idx=block)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    await pulse(env, **wake)
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_stAddrReadySqPtr_value=20)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: wrong flag and wrong value.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 4)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_MA, addr_inv_sq_idx=block)
    assert (await env.offer(req)).accepted(0)
    await pulse(
        env,
        io_storeAddrWakeup_0_valid=1,
        io_storeAddrWakeup_0_bits_sqIdx_first_flag=1,
        io_storeAddrWakeup_0_bits_sqIdx_second_flag=0,
        io_storeAddrWakeup_0_bits_sqIdx_value=5,
    )
    await pulse(
        env,
        io_storeAddrWakeup_0_valid=1,
        io_storeAddrWakeup_0_bits_sqIdx_first_flag=0,
        io_storeAddrWakeup_0_bits_sqIdx_second_flag=0,
        io_storeAddrWakeup_0_bits_sqIdx_value=6,
    )
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_stAddrReadySqPtr_value=10)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: invalid lane (valid=0 with matching payload).
    await reset_env(env)
    slot, alloc = await _single_slot(env, 5)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_MA, addr_inv_sq_idx=block)
    assert (await env.offer(req)).accepted(0)
    await pulse(
        env,
        io_storeAddrWakeup_0_valid=0,
        io_storeAddrWakeup_0_bits_sqIdx_first_flag=0,
        io_storeAddrWakeup_0_bits_sqIdx_second_flag=0,
        io_storeAddrWakeup_0_bits_sqIdx_value=5,
    )
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_stAddrReadySqPtr_value=10)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-CAUSE-FF-ENQ-FAST")
async def test_sc_cause_ff_enq_fast(env):
    block = SqPtr(0, 0, 5)
    # Positive A: same-cycle storeDataWrite fast path.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 1)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_FF, data_inv_sq_idx=block)
    out = await drive_with_raw(
        env,
        enqs=[req],
        ready=(0, 0, 0),
        raw={
            "io_storeDataWrite_0_valid": 1,
            "io_storeDataWrite_0_bits_first_flag": 0,
            "io_storeDataWrite_0_bits_second_flag": 0,
            "io_storeDataWrite_0_bits_value": 5,
        },
    )
    assert out.enq_events[0].accepted
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Positive B: delayed storeDataWakeup fast path at the enqueue edge.
    # Drive the wakeup one cycle before the enqueue so the registered wakeup
    # matches data_inv_sq_idx on the enqueue edge; no later wakeup is supplied,
    # so the slot must fire only if the enqueue-edge fast path accepted it.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 2)
    block6 = SqPtr(0, 0, 6)
    wake = await pulse(
        env,
        io_storeDataWakeup_0_valid=1,
        io_storeDataWakeup_0_bits_sqIdx_first_flag=0,
        io_storeDataWakeup_0_bits_sqIdx_second_flag=0,
        io_storeDataWakeup_0_bits_sqIdx_value=6,
    )
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_FF, data_inv_sq_idx=block6)
    out = await env.offer(req)
    assert out.accepted(0)
    assert out.cycle == wake.sample.cycle + 1
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: wrong SQ value on storeDataWrite.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 3)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_FF, data_inv_sq_idx=block)
    out = await drive_with_raw(
        env,
        enqs=[req],
        ready=(1, 1, 1),
        raw={
            "io_storeDataWrite_0_valid": 1,
            "io_storeDataWrite_0_bits_first_flag": 0,
            "io_storeDataWrite_0_bits_second_flag": 0,
            "io_storeDataWrite_0_bits_value": 6,
        },
    )
    assert out.enq_events[0].accepted
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_stDataReadyVec_5=1)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: wrong flag on storeDataWrite.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 4)
    blockf = SqPtr(1, 0, 5)
    # Keep the resident ready pointer behind the flagged blockSqIdx so only
    # the fast-path flag mismatch is under test.
    env.set_inputs(
        io_stDataReadySqPtr_first_flag=0,
        io_stDataReadySqPtr_second_flag=0,
        io_stDataReadySqPtr_value=6,
    )
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_FF, data_inv_sq_idx=blockf)
    out = await drive_with_raw(
        env,
        enqs=[req],
        ready=(1, 1, 1),
        raw={
            "io_storeDataWrite_0_valid": 1,
            "io_storeDataWrite_0_bits_first_flag": 0,
            "io_storeDataWrite_0_bits_second_flag": 0,
            "io_storeDataWrite_0_bits_value": 5,
        },
    )
    assert out.enq_events[0].accepted
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_stDataReadyVec_5=1)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: disabled payload (valid=0), then legal delayed wakeup cleanup.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 5)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_FF, data_inv_sq_idx=block)
    out = await drive_with_raw(
        env,
        enqs=[req],
        ready=(1, 1, 1),
        raw={
            "io_storeDataWrite_0_valid": 0,
            "io_storeDataWrite_0_bits_first_flag": 0,
            "io_storeDataWrite_0_bits_second_flag": 0,
            "io_storeDataWrite_0_bits_value": 5,
        },
    )
    assert out.enq_events[0].accepted
    await assert_slots_never_selected(env, [slot], 4)
    await pulse(
        env,
        io_storeDataWakeup_0_valid=1,
        io_storeDataWakeup_0_bits_sqIdx_first_flag=0,
        io_storeDataWakeup_0_bits_sqIdx_second_flag=0,
        io_storeDataWakeup_0_bits_sqIdx_value=5,
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-CAUSE-FF-RESIDENT")
async def test_sc_cause_ff_resident(env):
    block = SqPtr(0, 0, 5)

    async def fresh_blocked(seq):
        await reset_env(env)
        slot, alloc = await _single_slot(env, seq)
        req = build_enq(
            slot, alloc.rob_idx, alloc.lq_idx, CAUSE_FF, data_inv_sq_idx=block
        )
        assert (await env.offer(req)).accepted(0)
        await assert_slots_never_selected(env, [slot], 2)
        return slot

    # Positive 1: stDataReadySqPtr passes blockSqIdx.
    slot = await fresh_blocked(1)
    env.set_inputs(
        io_stDataReadySqPtr_first_flag=0,
        io_stDataReadySqPtr_second_flag=0,
        io_stDataReadySqPtr_value=10,
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Positive 2: stDataReadyVec[blockSqIdx.value]=1.
    slot = await fresh_blocked(2)
    env.set_inputs(io_stDataReadyVec_5=1)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Positive 3: sqEmpty=1.
    slot = await fresh_blocked(3)
    env.set_inputs(io_sqEmpty=1)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Positive 4: delayed storeDataWakeup matching blockSqIdx.
    slot = await fresh_blocked(4)
    pulse_out = await pulse(
        env,
        io_storeDataWakeup_0_valid=1,
        io_storeDataWakeup_0_bits_sqIdx_first_flag=0,
        io_storeDataWakeup_0_bits_sqIdx_second_flag=0,
        io_storeDataWakeup_0_bits_sqIdx_value=5,
    )
    response = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert response.cycle > pulse_out.sample.cycle
    await env.complete(slot)

    # Negative: wrong ready vector bit.
    slot = await fresh_blocked(5)
    env.set_inputs(io_stDataReadyVec_6=1)
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_stDataReadyVec_6=0, io_stDataReadyVec_5=1)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: unmatched wakeup identity.
    slot = await fresh_blocked(6)
    await pulse(
        env,
        io_storeDataWakeup_0_valid=1,
        io_storeDataWakeup_0_bits_sqIdx_first_flag=0,
        io_storeDataWakeup_0_bits_sqIdx_second_flag=0,
        io_storeDataWakeup_0_bits_sqIdx_value=6,
    )
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_sqEmpty=1)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: wrong flag on ready pointer.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 7)
    blockf = SqPtr(1, 0, 5)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_FF, data_inv_sq_idx=blockf)
    assert (await env.offer(req)).accepted(0)
    env.set_inputs(
        io_stDataReadySqPtr_first_flag=0,
        io_stDataReadySqPtr_second_flag=0,
        io_stDataReadySqPtr_value=6,
    )
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_sqEmpty=1)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-CAUSE-TM-HINT-SLOW")
async def test_sc_cause_tm_hint_slow(env):
    # Positive: tlb_full=1 is non-blocking at enqueue.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 1)
    req = build_enq(
        slot, alloc.rob_idx, alloc.lq_idx, CAUSE_TM, tlb_id=2, tlb_full=1
    )
    assert (await env.offer(req)).accepted(0)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Positive: matching slow hint via one-stage local delay.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 2)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_TM, tlb_id=3)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    pulse_out = await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=3,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    response = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert response.cycle > pulse_out.sample.cycle
    await env.complete(slot)

    # Positive: replay_all=1 with a different id.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 3)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_TM, tlb_id=4)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=7,
        io_tlb_hint_resp_bits_replay_all=1,
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Positive: rep_from_unalign_head consumes two-prior historical hint.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 4)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=5,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    await env.drive_cycle(ready=(0, 0, 0))
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_TM,
        tlb_id=5,
        rep_from_unalign_head=1,
    )
    assert (await env.offer(req)).accepted(0)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: wrong id does not unblock; legal hint cleans up.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 5)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_TM, tlb_id=3)
    assert (await env.offer(req)).accepted(0)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=4,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    await assert_slots_never_selected(env, [slot], 5)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=3,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: ordinary load does not consume two-prior historical hint.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 6)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=5,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    await env.drive_cycle(ready=(0, 0, 0))
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_TM,
        tlb_id=5,
        rep_from_unalign_head=0,
    )
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 5)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=5,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: expired historical hint.
    await reset_env(env)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=5,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    for _ in range(4):
        await env.drive_cycle(ready=(0, 0, 0))
    slot, alloc = await _single_slot(env, 7)
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_TM,
        tlb_id=5,
        rep_from_unalign_head=1,
    )
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 4)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=5,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-CAUSE-TM-FAST-AND-SPECIALREQ")
async def test_sc_cause_tm_fast_and_specialreq(env):
    # Positive: fast_tlb_hint wakes a blocked C_TM on the selection cycle.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 1)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_TM, tlb_id=6)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    pulse_out = await pulse(env, io_fast_tlb_hint_valid=1, io_fast_tlb_hint_bits_id=6)
    response = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert response.cycle > pulse_out.sample.cycle
    await env.complete(slot)

    # Negative: fast_tlb_hint wrong id has no effect.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 2)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_TM, tlb_id=6)
    assert (await env.offer(req)).accepted(0)
    await pulse(env, io_fast_tlb_hint_valid=1, io_fast_tlb_hint_bits_id=7)
    await assert_slots_never_selected(env, [slot], 4)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=6,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Positive: specialModeRequest=1 C_TM does not wait for TLB.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 3)
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_TM,
        tlb_id=8,
        special_mode_request=1,
    )
    assert (await env.offer(req)).accepted(0)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: ordinary C_TM (specialModeRequest=0) waits for a hint.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 4)
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_TM,
        tlb_id=8,
        special_mode_request=0,
    )
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 4)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=8,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # In specialMode with lqIdx==ldWbPtr: marked C_TM fires, ordinary waits.
    await reset_env(env)
    head = RobPtr(flag=0, value=0x44, is_former=0)
    await enter_special_mode(env, head, cycles=2055)
    assert env.latest_sample.output("io_specialMode") == 1
    env.set_inputs(io_ldWbPtr_flag=0, io_ldWbPtr_value=0x2A)
    items = await fill_slots(
        env,
        2,
        uid_start=60,
        ready=(0, 0, 0),
        alloc_factory=lambda seq_i, lane: owner_alloc_values(
            lane, rob_value=0x60 + seq_i, lq_value=0x2A
        ),
    )
    s_mark, a_mark = items[0]
    s_norm, a_norm = items[1]
    marked = build_enq(
        s_mark,
        a_mark.rob_idx,
        a_mark.lq_idx,
        CAUSE_TM,
        tlb_id=9,
        special_mode_request=1,
    )
    assert (await env.offer(marked)).accepted(0)
    await expect_slot_fire(env, s_mark, timeout_cycles=8)
    await env.complete(s_mark)
    normal = build_enq(
        s_norm,
        a_norm.rob_idx,
        a_norm.lq_idx,
        CAUSE_TM,
        tlb_id=10,
        special_mode_request=0,
    )
    assert (await env.offer(normal)).accepted(0)
    await assert_slots_never_selected(env, [s_norm], 4)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=10,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    await expect_slot_fire(env, s_norm, timeout_cycles=8)
    await env.complete(s_norm)
    env.set_inputs(
        io_robHeadPtr_flag=0, io_robHeadPtr_value=0, io_robHeadPtr_isFormer=0,
        io_robHeadIsLoad=0,
    )
    await env.step(3)
    assert env.latest_sample.output("io_specialMode") == 0
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-CAUSE-DM-REFILL")
async def test_sc_cause_dm_refill(env):
    # Positive: current-cycle delayed loadWakeup match.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 1)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=5)
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DM,
        handled_by_mshr=1,
        mshr_id=5,
    )
    assert (await env.offer(req)).accepted(0)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Positive: previous-cycle delayed loadWakeup match.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 2)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=5)
    await env.drive_cycle(ready=(0, 0, 0))
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DM,
        handled_by_mshr=1,
        mshr_id=5,
    )
    assert (await env.offer(req)).accepted(0)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Positive: two-prior match with rep_from_unalign_head=1 (lane 1).
    await reset_env(env)
    slot, alloc = await _single_slot(env, 3)
    await pulse(env, io_loadWakeup_1_valid=1, io_loadWakeup_1_bits_mshrId=6)
    await env.drive_cycle(ready=(0, 0, 0))
    await env.drive_cycle(ready=(0, 0, 0))
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DM,
        handled_by_mshr=1,
        mshr_id=6,
        rep_from_unalign_head=1,
    )
    assert (await env.offer(req)).accepted(0)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: wrong mshrId.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 4)
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DM,
        handled_by_mshr=1,
        mshr_id=5,
    )
    assert (await env.offer(req)).accepted(0)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=6)
    await assert_slots_never_selected(env, [slot], 4)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=5)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: too-old isolated refill outside history window.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 5)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=5)
    for _ in range(4):
        await env.drive_cycle(ready=(0, 0, 0))
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DM,
        handled_by_mshr=1,
        mshr_id=5,
    )
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 4)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=5)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: ordinary load does not consume two-prior refill.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 6)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=5)
    await env.drive_cycle(ready=(0, 0, 0))
    await env.drive_cycle(ready=(0, 0, 0))
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DM,
        handled_by_mshr=1,
        mshr_id=5,
        rep_from_unalign_head=0,
    )
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 4)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=5)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: no refill at all.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 7)
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DM,
        handled_by_mshr=1,
        mshr_id=5,
    )
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 4)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=5)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-CAUSE-DM-L2HINT")
async def test_sc_cause_dm_l2hint(env):
    deltas = {}
    for channel in (0, 1):
        for last_beat in (0, 1):
            for is_keyword in (0, 1):
                await reset_env(env)
                slot, alloc = await _single_slot(env, 1)
                req = build_enq(
                    slot,
                    alloc.rob_idx,
                    alloc.lq_idx,
                    CAUSE_DM,
                    handled_by_mshr=1,
                    mshr_id=5,
                    last_beat=last_beat,
                )
                assert (await env.offer(req)).accepted(0)
                await assert_slots_never_selected(env, [slot], 2)
                hint = await pulse(
                    env,
                    **{
                        f"io_l2_hint_{channel}_valid": 1,
                        f"io_l2_hint_{channel}_bits_sourceId": 5,
                        f"io_l2_hint_{channel}_bits_isKeyword": is_keyword,
                    },
                )
                response = await expect_slot_fire(env, slot, timeout_cycles=8)
                delta = response.cycle - hint.sample.cycle
                deltas[(channel, last_beat, is_keyword)] = delta
                assert delta in (2, 3), f"unexpected L2 hint latency {delta}"
                await env.complete(slot)
    for channel in (0, 1):
        for last_beat in (0, 1):
            this_delta = deltas[(channel, last_beat, last_beat)]
            other_delta = deltas[(channel, last_beat, 1 - last_beat)]
            assert this_delta < other_delta, (
                f"other-beat hint did not incur one-cycle delay: "
                f"this={this_delta}, other={other_delta}"
            )

    # Negative: wrong sourceId does not unblock.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 2)
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DM,
        handled_by_mshr=1,
        mshr_id=5,
        last_beat=0,
    )
    assert (await env.offer(req)).accepted(0)
    await pulse(
        env,
        io_l2_hint_0_valid=1,
        io_l2_hint_0_bits_sourceId=6,
        io_l2_hint_0_bits_isKeyword=0,
    )
    await assert_slots_never_selected(env, [slot], 4)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=5)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: hint arriving before the slot is enqueued is stale.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 3)
    await pulse(
        env,
        io_l2_hint_0_valid=1,
        io_l2_hint_0_bits_sourceId=5,
        io_l2_hint_0_bits_isKeyword=0,
    )
    await env.drive_cycle(ready=(0, 0, 0))
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DM,
        handled_by_mshr=1,
        mshr_id=5,
        last_beat=0,
    )
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 4)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=5)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-CAUSE-DM-NONMSHR")
async def test_sc_cause_dm_nonmshr(env):
    await reset_env(env)
    slot, alloc = await _single_slot(env, 1)
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DM,
        handled_by_mshr=0,
        mshr_id=5,
    )
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 3)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=5)
    await pulse(
        env,
        io_l2_hint_0_valid=1,
        io_l2_hint_0_bits_sourceId=5,
        io_l2_hint_0_bits_isKeyword=0,
    )
    await pulse(
        env,
        io_l2_hint_1_valid=1,
        io_l2_hint_1_bits_sourceId=5,
        io_l2_hint_1_bits_isKeyword=0,
    )
    await assert_slots_never_selected(env, [slot], 8)
    await pulse_redirect(env, alloc.rob_idx, level=1, ready=(1, 1, 1))
    assert env.ledger.outstanding_slots() == ()
    await assert_slots_never_selected(env, [slot], 4, ready=(1, 1, 1))
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-CAUSE-RAR-RAW")
async def test_sc_cause_rar_raw(env):
    # C_RAR positive: !rarFull.
    await reset_env(env)
    env.set_inputs(io_rarFull=1, io_ldWbPtr_flag=0, io_ldWbPtr_value=10)
    slot, alloc = await _single_slot(env, 1, rob_value=0x30, lq_value=20)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_RAR)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    env.set_inputs(io_rarFull=0)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # C_RAR positive: own lqIdx not later than ldWbPtr.
    await reset_env(env)
    env.set_inputs(io_rarFull=1, io_ldWbPtr_flag=0, io_ldWbPtr_value=10)
    slot, alloc = await _single_slot(env, 2, rob_value=0x31, lq_value=20)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_RAR)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    env.set_inputs(io_ldWbPtr_value=25)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # C_RAR negative: pointer only partially advances, still behind lqIdx.
    await reset_env(env)
    env.set_inputs(io_rarFull=1, io_ldWbPtr_flag=0, io_ldWbPtr_value=10)
    slot, alloc = await _single_slot(env, 3, rob_value=0x32, lq_value=20)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_RAR)
    assert (await env.offer(req)).accepted(0)
    env.set_inputs(io_ldWbPtr_value=15)
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_ldWbPtr_value=25)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # C_RAR 120-entry ring wrap: lqIdx lap1 pos2 is after ldWbPtr lap0 pos110.
    await reset_env(env)
    env.set_inputs(io_rarFull=1, io_ldWbPtr_flag=0, io_ldWbPtr_value=110)
    slot, alloc = await _single_slot(
        env, 4, rob_value=0x33, lq_value=2, lq_flag=1
    )
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_RAR)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 3)
    env.set_inputs(io_ldWbPtr_flag=1, io_ldWbPtr_value=2)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # C_RAW positive: !rawFull.
    await reset_env(env)
    env.set_inputs(
        io_rawFull=1,
        io_stAddrReadySqPtr_first_flag=0,
        io_stAddrReadySqPtr_second_flag=0,
        io_stAddrReadySqPtr_value=5,
    )
    slot, alloc = await _single_slot(env, 5)
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_RAW,
        uop_overrides={"sq_idx": SqPtr(0, 0, 10)},
    )
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    env.set_inputs(io_rawFull=0)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # C_RAW positive: blockSqIdx not later than stAddrReadySqPtr.
    await reset_env(env)
    env.set_inputs(
        io_rawFull=1,
        io_stAddrReadySqPtr_first_flag=0,
        io_stAddrReadySqPtr_second_flag=0,
        io_stAddrReadySqPtr_value=5,
    )
    slot, alloc = await _single_slot(env, 6)
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_RAW,
        uop_overrides={"sq_idx": SqPtr(0, 0, 10)},
    )
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    env.set_inputs(io_stAddrReadySqPtr_value=15)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # C_RAW negative: ready pointer still behind blockSqIdx.
    await reset_env(env)
    env.set_inputs(
        io_rawFull=1,
        io_stAddrReadySqPtr_first_flag=0,
        io_stAddrReadySqPtr_second_flag=0,
        io_stAddrReadySqPtr_value=5,
    )
    slot, alloc = await _single_slot(env, 7)
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_RAW,
        uop_overrides={"sq_idx": SqPtr(0, 0, 10)},
    )
    assert (await env.offer(req)).accepted(0)
    env.set_inputs(io_stAddrReadySqPtr_value=8)
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_stAddrReadySqPtr_value=12)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-CAUSE-SMF")
async def test_sc_cause_smf(env):
    block = SqPtr(0, 0, 10)
    # Positive: sqDeqPtr reaches blockSqIdx.
    await reset_env(env)
    env.set_inputs(
        io_sqDeqPtr_first_flag=0, io_sqDeqPtr_second_flag=0, io_sqDeqPtr_value=5
    )
    slot, alloc = await _single_slot(env, 1)
    req = build_enq(
        slot, alloc.rob_idx, alloc.lq_idx, CAUSE_SMF,
        uop_overrides={"sq_idx": block},
    )
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    env.set_inputs(io_sqDeqPtr_value=10)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Positive: sqDeqPtr passes beyond blockSqIdx.
    await reset_env(env)
    env.set_inputs(
        io_sqDeqPtr_first_flag=0, io_sqDeqPtr_second_flag=0, io_sqDeqPtr_value=5
    )
    slot, alloc = await _single_slot(env, 2)
    req = build_enq(
        slot, alloc.rob_idx, alloc.lq_idx, CAUSE_SMF,
        uop_overrides={"sq_idx": block},
    )
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    env.set_inputs(io_sqDeqPtr_value=15)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Positive: 64-entry SQ ring wrap (second_flag toggles at 64).
    await reset_env(env)
    env.set_inputs(
        io_sqDeqPtr_first_flag=0, io_sqDeqPtr_second_flag=0, io_sqDeqPtr_value=5
    )
    slot, alloc = await _single_slot(env, 3)
    req = build_enq(
        slot, alloc.rob_idx, alloc.lq_idx, CAUSE_SMF,
        uop_overrides={"sq_idx": SqPtr(0, 0, 60)},
    )
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    env.set_inputs(
        io_sqDeqPtr_first_flag=0, io_sqDeqPtr_second_flag=1, io_sqDeqPtr_value=5
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: sqDeqPtr behind and unrelated pointer changes do not unblock.
    await reset_env(env)
    env.set_inputs(
        io_sqDeqPtr_first_flag=0, io_sqDeqPtr_second_flag=0, io_sqDeqPtr_value=5
    )
    slot, alloc = await _single_slot(env, 4)
    req = build_enq(
        slot, alloc.rob_idx, alloc.lq_idx, CAUSE_SMF,
        uop_overrides={"sq_idx": block},
    )
    assert (await env.offer(req)).accepted(0)
    env.set_inputs(io_ldWbPtr_value=50, io_stAddrReadySqPtr_value=40)
    await assert_slots_never_selected(env, [slot], 4)
    env.set_inputs(io_sqDeqPtr_value=12)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-CAUSE-UNCACHE")
async def test_sc_cause_uncache(env):
    # Positive: mmio wakeup with matching full LqPtr (nc=0).
    await reset_env(env)
    slot, alloc = await _single_slot(env, 1, rob_value=0x40, lq_value=0x25)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_UNCACHE, nc=0)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    pulse_out = await pulse(
        env,
        io_mmioWakeup_valid=1,
        io_mmioWakeup_bits_flag=0,
        io_mmioWakeup_bits_value=0x25,
    )
    response = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert response.cycle > pulse_out.sample.cycle
    assert response.field("uncacheReplay") == 1
    assert response.field("entrance") == 0x02
    assert response.field("ncReplay") == 0
    await env.complete(slot)

    # Positive: nc wakeup with matching LqPtr (nc=1).
    await reset_env(env)
    slot, alloc = await _single_slot(env, 2, rob_value=0x41, lq_value=0x26)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_UNCACHE, nc=1)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    await pulse(
        env,
        io_ncWakeup_valid=1,
        io_ncWakeup_bits_flag=0,
        io_ncWakeup_bits_value=0x26,
    )
    response = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert response.field("uncacheReplay") == 1
    assert response.field("ncReplay") == 1
    assert response.field("entrance") == 0x02
    await env.complete(slot)

    # Positive: nc attribute does not gate wakeup type (nc=0 via ncWakeup).
    await reset_env(env)
    slot, alloc = await _single_slot(env, 3, rob_value=0x42, lq_value=0x27)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_UNCACHE, nc=0)
    assert (await env.offer(req)).accepted(0)
    await assert_slots_never_selected(env, [slot], 2)
    await pulse(
        env,
        io_ncWakeup_valid=1,
        io_ncWakeup_bits_flag=0,
        io_ncWakeup_bits_value=0x27,
    )
    response = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert response.field("uncacheReplay") == 1
    assert response.field("ncReplay") == 0
    await env.complete(slot)

    # Negative: wrong flag and wrong value.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 4, rob_value=0x43, lq_value=0x25)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_UNCACHE, nc=1)
    assert (await env.offer(req)).accepted(0)
    await pulse(
        env,
        io_mmioWakeup_valid=1,
        io_mmioWakeup_bits_flag=1,
        io_mmioWakeup_bits_value=0x25,
    )
    await pulse(
        env,
        io_mmioWakeup_valid=1,
        io_mmioWakeup_bits_flag=0,
        io_mmioWakeup_bits_value=0x24,
    )
    await assert_slots_never_selected(env, [slot], 4)
    await pulse(
        env,
        io_mmioWakeup_valid=1,
        io_mmioWakeup_bits_flag=0,
        io_mmioWakeup_bits_value=0x25,
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)

    # Negative: stale wakeup before enqueue and invalid valid=0 payload.
    await reset_env(env)
    slot, alloc = await _single_slot(env, 5, rob_value=0x44, lq_value=0x25)
    await pulse(
        env,
        io_ncWakeup_valid=1,
        io_ncWakeup_bits_flag=0,
        io_ncWakeup_bits_value=0x25,
    )
    await env.drive_cycle(ready=(0, 0, 0))
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_UNCACHE, nc=0)
    assert (await env.offer(req)).accepted(0)
    await pulse(
        env,
        io_ncWakeup_valid=0,
        io_ncWakeup_bits_flag=0,
        io_ncWakeup_bits_value=0x25,
    )
    await assert_slots_never_selected(env, [slot], 4)
    await pulse(
        env,
        io_mmioWakeup_valid=1,
        io_mmioWakeup_bits_flag=0,
        io_mmioWakeup_bits_value=0x25,
    )
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0
