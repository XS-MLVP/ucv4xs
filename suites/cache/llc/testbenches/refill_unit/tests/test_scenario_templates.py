"""Real-DUT scenario cases for refill_unit (stage 14.1, full scenario matrix).

Each node drives the real DUT only through the public ``RefillEnv``
transaction interface.  Expected values come from the independent
``RefillUnitReferenceModel`` (inferred from the staged RTL; no independent
CHI contract was supplied, so every requirement remains inferred/open).

All active scenarios in ``docs/spec/verification/refill_unit.md`` are
implemented across the template batches, covering allocation placement,
data/snoop priority and gating, issue arbitration, read selection, cancel,
same-cycle conflicts and hold behaviour.
"""

import os

import random

import pytest

from suites.cache.llc.testbenches.refill_unit.env import TASK_FIELDS


def _alloc_fields(**overrides):
    fields = dict(
        set=0x1ABC,
        bank=1,
        tag=0x5A5A5A5,
        off=0x15,
        size=4,
        bufID=0xE,
        reqID=0x456,
        replSnp=0,
        snpVec_0=0,
        tgtID=0x321,
        srcID=0x654,
        txnID=0x789,
        dbID=0xABC,
        fwdNID=0x111,
        fwdTxnID=0x222,
        chiOpcode=0x22,
        resp=1,
        fwdState=3,
        pCrdType=7,
        retToSrc=1,
        doNotGoToSD=1,
        expCompAck=1,
        allowRetry=1,
        order=2,
        memAttr_allocate=1,
        memAttr_cacheable=1,
        memAttr_device=0,
        memAttr_ewa=1,
        snpAttr=1,
        state_w_snpRsp=0,
        isWrite=0,
    )
    fields.update(overrides)
    return fields


def _random_alloc_fields(
    rng,
    req_id,
    *,
    stash,
    is_write=None,
):
    """Build one width-legal allocation for the constrained-random histories."""
    if is_write is None:
        is_write = rng.randrange(2)
    chi_opcode = 0x22 if stash else rng.choice((0x00, 0x01, 0x20, 0x21))
    return _alloc_fields(
        set=rng.randrange(1 << 13),
        bank=rng.randrange(1 << 2),
        tag=rng.randrange(1 << 27),
        off=rng.randrange(1 << 6),
        size=rng.randrange(1 << 3),
        bufID=rng.randrange(1 << 4),
        reqID=req_id,
        replSnp=0,
        snpVec_0=0,
        tgtID=rng.randrange(1 << 11),
        srcID=rng.randrange(1 << 11),
        txnID=rng.randrange(1 << 12),
        dbID=rng.randrange(1 << 12),
        fwdNID=rng.randrange(1 << 11),
        fwdTxnID=rng.randrange(1 << 12),
        chiOpcode=chi_opcode,
        resp=rng.randrange(1 << 3),
        fwdState=rng.randrange(1 << 3),
        pCrdType=rng.randrange(1 << 4),
        retToSrc=rng.randrange(2),
        doNotGoToSD=rng.randrange(2),
        expCompAck=rng.randrange(2),
        allowRetry=rng.randrange(2),
        order=rng.randrange(1 << 2),
        memAttr_allocate=rng.randrange(2),
        memAttr_cacheable=rng.randrange(2),
        memAttr_device=rng.randrange(2),
        memAttr_ewa=rng.randrange(2),
        snpAttr=rng.randrange(2),
        state_w_snpRsp=0,
        isWrite=is_write,
    )


def _refill_rows(snapshot):
    return [(item.valid, item.set, item.tag, item.reqID) for item in snapshot.refill]


def _valid_mask(snapshot):
    mask = 0
    for index, item in enumerate(snapshot.refill):
        if item.valid:
            mask |= 1 << index
    return mask


async def _reset(refill_unit_env, model):
    observation = await refill_unit_env.reset()
    model.async_reset()
    return observation


async def _drive(refill_unit_env, model, name, **kwargs):
    result = await refill_unit_env.send_cycle(**kwargs)
    expected = model.step(**kwargs)
    refill_unit_env.compare(
        expected=expected.to_dict(),
        actual=result.response.to_dict(),
        name=name,
    )
    return result.response


async def _idle(refill_unit_env, model, name, cycles=1, task_ready=0):
    snapshots = []
    for step_index in range(cycles):
        snapshots.append(
            await _drive(refill_unit_env, model, f"{name}[{step_index}]", task_ready=task_ready)
        )
    return snapshots


async def _alloc_and_fill(refill_unit_env, model, prefix, index, req_id, data0, data1, **extra):
    fields_kwargs = dict(
        reqID=req_id, set=0x0500 + index, tag=0x05000 + index
    )
    fields_kwargs.update(extra)
    fields = _alloc_fields(**fields_kwargs)
    await _drive(refill_unit_env, model, f"{prefix}.alloc[{index}]", alloc=fields)
    await _drive(
        refill_unit_env,
        model,
        f"{prefix}.beat0[{index}]",
        resp_data=dict(txnID=req_id, opcode=0, resp=1, srcID=0, dataID=1, data=data0),
    )
    beat1 = await _drive(
        refill_unit_env,
        model,
        f"{prefix}.beat1[{index}]",
        resp_data=dict(txnID=req_id, opcode=0, resp=1, srcID=0, dataID=2, data=data1),
    )
    return fields, beat1


def _task_summary(snapshot):
    task = snapshot.task
    return {
        "valid_mask": _valid_mask(snapshot),
        "rows": _refill_rows(snapshot),
        "task_valid": snapshot.task_valid,
        "task_bufID": task["bufID"],
        "task_reqID": task["reqID"],
        "data0": snapshot.data0,
        "data1": snapshot.data1,
    }


def _expected_task(fields, index, resp=None):
    task = {name: fields.get(name, 0) for name in TASK_FIELDS}
    task["refillTask"] = 1
    task["bufID"] = index
    if resp is not None:
        task["resp"] = resp
    return task


def _all_task_bits_zero(snapshot):
    return all(value == 0 for value in snapshot.task.values())


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-PLACE-FULL")
async def test_scenario_alloc_place_full(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Sixteen full slots ignore a further allocation and a full+read conflict."""
    model = refill_unit_reference_model
    await _reset(refill_unit_env, model)

    allocs = []
    expected_rows = []
    for index in range(16):
        fields = _alloc_fields(
            reqID=0x200 + index,
            set=0x0200 + index,
            tag=0x02000 + index,
        )
        allocs.append(fields)
        expected_rows.append((1, fields["set"], fields["tag"], fields["reqID"]))
        response = await _drive(refill_unit_env, model, f"full.alloc[{index}]", alloc=fields)
        assert response.refill[index].valid == 1

    beat0 = (1 << 255) | 0x00B0
    beat1 = (1 << 254) | 0x00B1
    await _drive(
        refill_unit_env,
        model,
        "full.fill0.beat0",
        resp_data=dict(txnID=0x200, opcode=0, resp=1, srcID=0, dataID=1, data=beat0),
    )
    await _drive(
        refill_unit_env,
        model,
        "full.fill0.beat1",
        resp_data=dict(txnID=0x200, opcode=0, resp=1, srcID=0, dataID=2, data=beat1),
    )

    overflow_fields = _alloc_fields(reqID=0x300, set=0x0300, tag=0x03000)
    overflow = await _drive(refill_unit_env, model, "full.overflow", alloc=overflow_fields)
    stable = await _idle(refill_unit_env, model, "full.overflow.stable", cycles=2)
    refill_unit_env.check_ut(
        "M-ALLOC-PLACE-FULL",
        expected={
            "full_valid_mask": 0xFFFF,
            "full_rows": expected_rows,
            "stable_valid_mask": 0xFFFF,
            "stable_rows": expected_rows,
        },
        actual={
            "full_valid_mask": _valid_mask(overflow),
            "full_rows": _refill_rows(overflow),
            "stable_valid_mask": _valid_mask(stable[-1]),
            "stable_rows": _refill_rows(stable[-1]),
        },
    )

    read_alloc_fields = _alloc_fields(reqID=0x301, set=0x0301, tag=0x03001)
    full_read = await _drive(
        refill_unit_env, model, "full.read_same_cycle", read=0, alloc=read_alloc_fields
    )
    stable_read = (await _idle(refill_unit_env, model, "full.read.stable", cycles=1))[0]
    slot0_after_read = (
        0,
        allocs[0]["set"],
        allocs[0]["tag"],
        allocs[0]["reqID"],
    )
    refill_unit_env.check_ut(
        "M-ALLOC-PLACE-FULL-READ",
        expected={
            "valid_mask": 0xFFFE,
            "slot0_valid": 0,
            "slot0": slot0_after_read,
            "data0": beat0,
            "data1": beat1,
            "stable_valid_mask": 0xFFFE,
            "stable_slot0_valid": 0,
        },
        actual={
            "valid_mask": _valid_mask(full_read),
            "slot0_valid": full_read.refill[0].valid,
            "slot0": _refill_rows(full_read)[0],
            "data0": full_read.data0,
            "data1": full_read.data1,
            "stable_valid_mask": _valid_mask(stable_read),
            "stable_slot0_valid": stable_read.refill[0].valid,
        },
    )

    next_fields = _alloc_fields(reqID=0x302, set=0x0302, tag=0x03002)
    next_alloc = await _drive(refill_unit_env, model, "full.alloc_after_free", alloc=next_fields)
    assert next_alloc.refill[0].valid == 1
    assert next_alloc.refill[0].reqID == 0x302
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-OVERRIDE")
async def test_scenario_alloc_override(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """bufID is the slot index, refillTask stays 1 and allocation clears s_refill."""
    model = refill_unit_reference_model
    await _reset(refill_unit_env, model)

    first_fields = _alloc_fields(reqID=0x210, set=0x0210, tag=0x02100, bufID=0xE)
    await _drive(refill_unit_env, model, "override.alloc1", alloc=first_fields)
    await _drive(
        refill_unit_env,
        model,
        "override.beat1.0",
        resp_data=dict(txnID=0x210, opcode=0, resp=1, srcID=0, dataID=1, data=0xA1),
    )
    offered1 = await _drive(
        refill_unit_env,
        model,
        "override.beat1.1",
        resp_data=dict(txnID=0x210, opcode=0, resp=2, srcID=0, dataID=2, data=0xA2),
    )
    assert offered1.task_valid == 1

    after_hs1 = await _drive(refill_unit_env, model, "override.handshake1", task_ready=1)
    assert after_hs1.task_valid == 0
    await _idle(refill_unit_env, model, "override.after_hs1.stable", cycles=1)
    await _drive(refill_unit_env, model, "override.read_free", read=0)

    second_fields = _alloc_fields(reqID=0x211, set=0x0211, tag=0x02110, bufID=0x5)
    await _drive(refill_unit_env, model, "override.alloc2", alloc=second_fields)
    await _drive(
        refill_unit_env,
        model,
        "override.beat2.0",
        resp_data=dict(txnID=0x211, opcode=0, resp=1, srcID=0, dataID=1, data=0xB1),
    )
    offered2 = await _drive(
        refill_unit_env,
        model,
        "override.beat2.1",
        resp_data=dict(txnID=0x211, opcode=0, resp=2, srcID=0, dataID=2, data=0xB2),
    )
    assert offered2.task_valid == 1
    after_hs2 = await _drive(refill_unit_env, model, "override.handshake2", task_ready=1)
    assert after_hs2.task_valid == 0

    third_fields = _alloc_fields(reqID=0x212, set=0x0212, tag=0x02120, bufID=0xF)
    await _drive(refill_unit_env, model, "override.alloc3", alloc=third_fields)
    await _drive(
        refill_unit_env,
        model,
        "override.beat3.0",
        resp_data=dict(txnID=0x212, opcode=0, resp=1, srcID=0, dataID=1, data=0xC1),
    )
    offered3 = await _drive(
        refill_unit_env,
        model,
        "override.beat3.1",
        resp_data=dict(txnID=0x212, opcode=0, resp=2, srcID=0, dataID=2, data=0xC2),
    )
    assert offered3.task_valid == 1
    await _drive(refill_unit_env, model, "override.handshake3", task_ready=1)

    refill_unit_env.check_ut(
        "M-ALLOC-OVERRIDE-BUFID",
        expected={"first_bufID": 0, "second_bufID": 0, "third_bufID": 1},
        actual={
            "first_bufID": offered1.task["bufID"],
            "second_bufID": offered2.task["bufID"],
            "third_bufID": offered3.task["bufID"],
        },
    )
    refill_unit_env.check_ut(
        "M-ALLOC-OVERRIDE-REFILLTASK",
        expected={
            "first_refillTask": 1,
            "second_refillTask": 1,
            "third_refillTask": 1,
        },
        actual={
            "first_refillTask": offered1.task["refillTask"],
            "second_refillTask": offered2.task["refillTask"],
            "third_refillTask": offered3.task["refillTask"],
        },
    )
    refill_unit_env.check_ut(
        "M-ALLOC-OVERRIDE-SREFILL",
        expected={
            "after_handshake1_task_valid": 0,
            "after_realloc_task_valid": 1,
            "after_handshake2_task_valid": 0,
        },
        actual={
            "after_handshake1_task_valid": after_hs1.task_valid,
            "after_realloc_task_valid": offered2.task_valid,
            "after_handshake2_task_valid": after_hs2.task_valid,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-CANCEL-COND")
async def test_scenario_cancel_cond(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Autonomous cancel clears only valid; counterexamples are not cancelled."""
    model = refill_unit_reference_model

    await _reset(refill_unit_env, model)
    cb0 = (1 << 255) | 0x0380
    cb1 = (1 << 254) | 0x0381
    await _drive(
        refill_unit_env,
        model,
        "cancel.alloc_data",
        alloc=_alloc_fields(
            reqID=0x380, set=0x0380, tag=0x03800, chiOpcode=0x22, isWrite=0
        ),
    )
    await _drive(
        refill_unit_env,
        model,
        "cancel.data.beat0",
        resp_data=dict(txnID=0x380, opcode=0, resp=1, srcID=0, dataID=1, data=cb0),
    )
    await _drive(
        refill_unit_env,
        model,
        "cancel.data.beat1",
        resp_data=dict(txnID=0x380, opcode=0, resp=1, srcID=0, dataID=2, data=cb1),
    )
    await _drive(refill_unit_env, model, "cancel.data.read", read=0)

    cancel_fields = _alloc_fields(
        reqID=0x381,
        set=0x0381,
        tag=0x03810,
        chiOpcode=0x21,
        isWrite=0,
        state_w_snpRsp=1,
        snpVec_0=1,
    )
    after_alloc = await _drive(refill_unit_env, model, "cancel.alloc", alloc=cancel_fields)
    after_cancel = await _drive(refill_unit_env, model, "cancel.idle", task_ready=0)
    refill_unit_env.check_ut(
        "M-CANCEL-COND-CANCEL",
        expected={"valid_after_alloc": 1, "valid_after_one_edge": 0},
        actual={
            "valid_after_alloc": after_alloc.refill[0].valid,
            "valid_after_one_edge": after_cancel.refill[0].valid,
        },
    )
    refill_unit_env.check_ut(
        "M-CANCEL-COND-FIELDS",
        expected={
            "valid": 0,
            "slot0": (
                0,
                cancel_fields["set"],
                cancel_fields["tag"],
                cancel_fields["reqID"],
            ),
            "data0": cb0,
            "data1": cb1,
        },
        actual={
            "valid": after_cancel.refill[0].valid,
            "slot0": _refill_rows(after_cancel)[0],
            "data0": after_cancel.data0,
            "data1": after_cancel.data1,
        },
    )

    await _reset(refill_unit_env, model)
    same_fields = _alloc_fields(
        reqID=0x382,
        set=0x0382,
        tag=0x03820,
        chiOpcode=0x21,
        isWrite=0,
        state_w_snpRsp=1,
        snpVec_0=1,
    )
    await _drive(refill_unit_env, model, "cancel_same.alloc", alloc=same_fields)
    sdata = (1 << 252) | 0x0382
    same = await _drive(
        refill_unit_env,
        model,
        "cancel_same.resp",
        resp_data=dict(txnID=0x382, opcode=0, resp=5, srcID=0, dataID=1, data=sdata),
    )
    same_read = await _drive(refill_unit_env, model, "cancel_same.read", read=0)

    await _reset(refill_unit_env, model)
    sn_same_fields = _alloc_fields(
        reqID=0x387,
        set=0x0387,
        tag=0x03870,
        chiOpcode=0x21,
        isWrite=0,
        state_w_snpRsp=1,
        snpVec_0=1,
    )
    await _drive(refill_unit_env, model, "cancel_same_sn.alloc", alloc=sn_same_fields)
    sn_same = await _drive(
        refill_unit_env,
        model,
        "cancel_same_sn.resp",
        sn_resp_data=dict(
            txnID=0x387,
            opcode=0,
            resp=5,
            srcID=0,
            dataID=1,
            data=0x0388,
        ),
    )
    sn_same_read = await _drive(refill_unit_env, model, "cancel_same_sn.read", read=0)

    refill_unit_env.check_ut(
        "M-CANCEL-COND-SAMECYCLE",
        expected={
            "valid_after_response": 0,
            "valid_after_read": 0,
            "read_data0": sdata,
            "sn_valid_after_response": 0,
            "sn_valid_after_read": 0,
            "sn_read_data0": 0,
            "sn_read_data1": 0,
        },
        actual={
            "valid_after_response": same.refill[0].valid,
            "valid_after_read": same_read.refill[0].valid,
            "read_data0": same_read.data0,
            "sn_valid_after_response": sn_same.refill[0].valid,
            "sn_valid_after_read": sn_same_read.refill[0].valid,
            "sn_read_data0": sn_same_read.data0,
            "sn_read_data1": sn_same_read.data1,
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "cancel_keep.stash.alloc",
        alloc=_alloc_fields(
            reqID=0x383,
            set=0x0383,
            tag=0x03830,
            chiOpcode=0x22,
            isWrite=0,
            state_w_snpRsp=1,
            snpVec_0=1,
        ),
    )
    stash_stable = await _idle(refill_unit_env, model, "cancel_keep.stash.idle", cycles=2)

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "cancel_keep.write.alloc",
        alloc=_alloc_fields(
            reqID=0x384,
            set=0x0384,
            tag=0x03840,
            chiOpcode=0x21,
            isWrite=1,
            state_w_snpRsp=1,
            snpVec_0=1,
        ),
    )
    write_stable = await _idle(refill_unit_env, model, "cancel_keep.write.idle", cycles=2)

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "cancel_keep.beat.alloc",
        alloc=_alloc_fields(
            reqID=0x385,
            set=0x0385,
            tag=0x03850,
            chiOpcode=0x21,
            isWrite=0,
            state_w_snpRsp=0,
            snpVec_0=1,
        ),
    )
    await _drive(
        refill_unit_env,
        model,
        "cancel_keep.beat.beat0",
        resp_data=dict(txnID=0x385, opcode=0, resp=1, srcID=0, dataID=1, data=0x0385),
    )
    await _drive(
        refill_unit_env,
        model,
        "cancel_keep.beat.snoop",
        resp=dict(txnID=0x385, opcode=1, srcID=0),
    )
    beat_stable = await _idle(refill_unit_env, model, "cancel_keep.beat.idle", cycles=2)

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "cancel_keep.wdat.alloc",
        alloc=_alloc_fields(
            reqID=0x386,
            set=0x0386,
            tag=0x03860,
            chiOpcode=0x21,
            isWrite=0,
            state_w_snpRsp=0,
            snpVec_0=1,
        ),
    )
    await _drive(
        refill_unit_env,
        model,
        "cancel_keep.wdat.beat0",
        resp_data=dict(txnID=0x386, opcode=0, resp=1, srcID=0, dataID=1, data=0x0386),
    )
    await _drive(
        refill_unit_env,
        model,
        "cancel_keep.wdat.beat1",
        resp_data=dict(txnID=0x386, opcode=0, resp=1, srcID=0, dataID=2, data=0x0387),
    )
    await _drive(
        refill_unit_env,
        model,
        "cancel_keep.wdat.snoop",
        resp=dict(txnID=0x386, opcode=1, srcID=0),
    )
    wdat_stable = await _idle(refill_unit_env, model, "cancel_keep.wdat.idle", cycles=2)

    refill_unit_env.check_ut(
        "M-CANCEL-COND-KEEP",
        expected={
            "stash_valid": 1,
            "iswrite_valid": 1,
            "beatvalids_valid": 1,
            "wdatrsp_valid": 1,
        },
        actual={
            "stash_valid": stash_stable[-1].refill[0].valid,
            "iswrite_valid": write_stable[-1].refill[0].valid,
            "beatvalids_valid": beat_stable[-1].refill[0].valid,
            "wdatrsp_valid": wdat_stable[-1].refill[0].valid,
        },
    )
    await _drive(refill_unit_env, model, "cancel_keep.wdat.accept", task_ready=1)
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-DATA-RN")
async def test_scenario_data_rn_opcode_nonstash_release(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Remaining S-DATA-RN cells: opcode=1, non-stash and write-success release."""
    model = refill_unit_reference_model

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "rn_opcode.alloc",
        alloc=_alloc_fields(
            reqID=0x350,
            set=0x0350,
            tag=0x03500,
            chiOpcode=0x21,
            snpVec_0=1,
            replSnp=0,
            isWrite=0,
        ),
    )
    rb0 = (1 << 255) | 0x0350
    rb1 = (1 << 254) | 0x0351
    await _drive(
        refill_unit_env,
        model,
        "rn_opcode.beat0",
        resp_data=dict(txnID=0x350, opcode=1, resp=0, srcID=0, dataID=1, data=rb0),
    )
    opcode_zero = await _drive(
        refill_unit_env,
        model,
        "rn_opcode.beat1",
        resp_data=dict(txnID=0x350, opcode=0, resp=0, srcID=0, dataID=2, data=rb1),
    )
    refill_unit_env.check_ut(
        "M-DATA-RN-OPCODE",
        expected={"task_valid": 1, "snpVec_0": 0, "data0": rb0, "data1": rb1},
        actual={
            "task_valid": opcode_zero.task_valid,
            "snpVec_0": opcode_zero.task["snpVec_0"],
            "data0": opcode_zero.data0,
            "data1": opcode_zero.data1,
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "rn_opcode_src.alloc",
        alloc=_alloc_fields(
            reqID=0x351,
            set=0x0351,
            tag=0x03510,
            chiOpcode=0x21,
            snpVec_0=1,
            replSnp=0,
            isWrite=0,
        ),
    )
    rb2 = (1 << 255) | 0x0352
    rb3 = (1 << 254) | 0x0353
    await _drive(
        refill_unit_env,
        model,
        "rn_opcode_src.beat0",
        resp_data=dict(txnID=0x351, opcode=1, resp=0, srcID=0x55, dataID=1, data=rb2),
    )
    opcode_keep = await _drive(
        refill_unit_env,
        model,
        "rn_opcode_src.beat1",
        resp_data=dict(txnID=0x351, opcode=0, resp=0, srcID=0, dataID=2, data=rb3),
    )
    refill_unit_env.check_ut(
        "M-DATA-RN-OPCODE",
        expected={"task_valid": 1, "snpVec_0": 1, "data0": rb2, "data1": rb3},
        actual={
            "task_valid": opcode_keep.task_valid,
            "snpVec_0": opcode_keep.task["snpVec_0"],
            "data0": opcode_keep.data0,
            "data1": opcode_keep.data1,
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "rn_nonstash.alloc",
        alloc=_alloc_fields(
            reqID=0x352, set=0x0352, tag=0x03520, chiOpcode=0x21, isWrite=0
        ),
    )
    nb0 = (1 << 253) | 0x0352
    nb1 = (1 << 252) | 0x0353
    await _drive(
        refill_unit_env,
        model,
        "rn_nonstash.beat0",
        resp_data=dict(txnID=0x352, opcode=0, resp=2, srcID=0, dataID=1, data=nb0),
    )
    nonstash = await _drive(
        refill_unit_env,
        model,
        "rn_nonstash.beat1",
        resp_data=dict(txnID=0x352, opcode=0, resp=4, srcID=0, dataID=2, data=nb1),
    )
    refill_unit_env.check_ut(
        "M-DATA-RN-NONSTASH",
        expected={"task_valid": 1, "valid": 1, "task_resp": 4, "data0": nb0, "data1": nb1},
        actual={
            "task_valid": nonstash.task_valid,
            "valid": nonstash.refill[0].valid,
            "task_resp": nonstash.task["resp"],
            "data0": nonstash.data0,
            "data1": nonstash.data1,
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "rn_release.alloc",
        alloc=_alloc_fields(
            reqID=0x353, set=0x0353, tag=0x03530, chiOpcode=0x21, isWrite=1
        ),
    )
    relb0 = (1 << 251) | 0x0354
    released = await _drive(
        refill_unit_env,
        model,
        "rn_release.beat0",
        resp_data=dict(txnID=0x353, opcode=0, resp=0, srcID=0, dataID=1, data=relb0),
    )
    read_back = await _drive(refill_unit_env, model, "rn_release.read", read=0)
    refill_unit_env.check_ut(
        "M-DATA-RN-RELEASE",
        expected={
            "valid_after_response": 0,
            "valid_after_read": 0,
            "read_data0": relb0,
        },
        actual={
            "valid_after_response": released.refill[0].valid,
            "valid_after_read": read_back.refill[0].valid,
            "read_data0": read_back.data0,
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "rn_dataid0.alloc",
        alloc=_alloc_fields(
            reqID=0x354, set=0x0354, tag=0x03540, chiOpcode=0x21, isWrite=0
        ),
    )
    cross0 = (1 << 250) | 0x0355
    cross1 = (1 << 249) | 0x0356
    await _drive(
        refill_unit_env,
        model,
        "rn_dataid0.beat0",
        resp_data=dict(
            txnID=0x354, opcode=0, resp=1, srcID=0, dataID=0, data=cross0
        ),
    )
    crossed = await _drive(
        refill_unit_env,
        model,
        "rn_dataid0.beat1",
        resp_data=dict(
            txnID=0x354, opcode=0, resp=1, srcID=0, dataID=3, data=cross1
        ),
    )
    refill_unit_env.check_ut(
        "M-DATA-RN-BEAT",
        expected={"data0": cross0, "data1": cross1},
        actual={"data0": crossed.data0, "data1": crossed.data1},
    )
    await _drive(refill_unit_env, model, "rn_dataid0.accept", task_ready=1)

    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-DATA-SN")
async def test_scenario_data_sn_nonstash_release(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Remaining S-DATA-SN cells: non-stash stays unchanged and write-free release."""
    model = refill_unit_reference_model

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "sn_nonstash.alloc",
        alloc=_alloc_fields(
            reqID=0x360, set=0x0360, tag=0x03600, chiOpcode=0x21, isWrite=0
        ),
    )
    await _drive(
        refill_unit_env,
        model,
        "sn_nonstash.beat0",
        sn_resp_data=dict(
            txnID=0x360, opcode=0, resp=5, srcID=0, dataID=1, data=0x0361
        ),
    )
    nonstash = await _drive(
        refill_unit_env,
        model,
        "sn_nonstash.beat1",
        sn_resp_data=dict(
            txnID=0x360, opcode=0, resp=5, srcID=0, dataID=2, data=0x0362
        ),
    )
    refill_unit_env.check_ut(
        "M-DATA-SN-NONSTASH",
        expected={"valid": 1, "task_valid": 0, "data0": 0, "data1": 0},
        actual={
            "valid": nonstash.refill[0].valid,
            "task_valid": nonstash.task_valid,
            "data0": nonstash.data0,
            "data1": nonstash.data1,
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "sn_release.alloc",
        alloc=_alloc_fields(
            reqID=0x361, set=0x0361, tag=0x03610, chiOpcode=0x22, isWrite=1
        ),
    )
    srb0 = (1 << 250) | 0x0363
    released = await _drive(
        refill_unit_env,
        model,
        "sn_release.beat0",
        sn_resp_data=dict(txnID=0x361, opcode=0, resp=0, srcID=0, dataID=1, data=srb0),
    )
    read_back = await _drive(refill_unit_env, model, "sn_release.read", read=0)
    refill_unit_env.check_ut(
        "M-DATA-SN-RELEASE",
        expected={
            "valid_after_response": 0,
            "valid_after_read": 0,
            "read_data0": srb0,
        },
        actual={
            "valid_after_response": released.refill[0].valid,
            "valid_after_read": read_back.refill[0].valid,
            "read_data0": read_back.data0,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-DATA-BYPASS")
async def test_scenario_data_bypass_channels(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Remaining S-DATA-BYPASS cells: single channels, different txns and gates."""
    model = refill_unit_reference_model

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "bypass_single0.alloc",
        alloc=_alloc_fields(
            reqID=0x370, set=0x0370, tag=0x03700, chiOpcode=0x22, isWrite=0
        ),
    )
    bs0 = (1 << 255) | 0x0370
    single0 = await _drive(
        refill_unit_env,
        model,
        "bypass_single0.hit",
        bypass={"ch0": {"txnID": 0x370, "data": bs0}},
    )
    refill_unit_env.check_ut(
        "M-DATA-BYPASS-SINGLE0",
        expected={"valid": 1, "task_valid": 0, "data0": bs0, "data1": 0},
        actual={
            "valid": single0.refill[0].valid,
            "task_valid": single0.task_valid,
            "data0": single0.data0,
            "data1": single0.data1,
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "bypass_single1.alloc",
        alloc=_alloc_fields(
            reqID=0x371, set=0x0371, tag=0x03710, chiOpcode=0x22, isWrite=0
        ),
    )
    bs1 = (1 << 254) | 0x0371
    single1 = await _drive(
        refill_unit_env,
        model,
        "bypass_single1.hit",
        bypass={"ch1": {"txnID": 0x371, "data": bs1}},
    )
    refill_unit_env.check_ut(
        "M-DATA-BYPASS-SINGLE1",
        expected={"valid": 1, "task_valid": 0, "data0": 0, "data1": bs1},
        actual={
            "valid": single1.refill[0].valid,
            "task_valid": single1.task_valid,
            "data0": single1.data0,
            "data1": single1.data1,
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "bypass_diff.alloc",
        alloc=_alloc_fields(
            reqID=0x372, set=0x0372, tag=0x03720, chiOpcode=0x22, isWrite=0
        ),
    )
    bd0 = (1 << 255) | 0x0372
    bd1 = (1 << 254) | 0x0373
    diff = await _drive(
        refill_unit_env,
        model,
        "bypass_diff.hit",
        bypass={
            "ch0": {"txnID": 0x372, "data": bd0},
            "ch1": {"txnID": 0x9FF, "data": bd1},
        },
    )
    refill_unit_env.check_ut(
        "M-DATA-BYPASS-DIFFTXN",
        expected={"valid": 1, "task_valid": 1, "data0": bd0, "data1": bd1},
        actual={
            "valid": diff.refill[0].valid,
            "task_valid": diff.task_valid,
            "data0": diff.data0,
            "data1": diff.data1,
        },
    )
    await _drive(refill_unit_env, model, "bypass_diff.accept", task_ready=1)

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "bypass_nonstash.alloc",
        alloc=_alloc_fields(
            reqID=0x373, set=0x0373, tag=0x03730, chiOpcode=0x21, isWrite=0
        ),
    )
    nonstash = await _drive(
        refill_unit_env,
        model,
        "bypass_nonstash.hit",
        bypass={
            "ch0": {"txnID": 0x373, "data": 0x0374},
            "ch1": {"txnID": 0x373, "data": 0x0375},
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "bypass_mismatch.alloc",
        alloc=_alloc_fields(
            reqID=0x374, set=0x0374, tag=0x03740, chiOpcode=0x22, isWrite=0
        ),
    )
    mismatch = await _drive(
        refill_unit_env,
        model,
        "bypass_mismatch.hit",
        bypass={
            "ch0": {"txnID": 0x8FE, "data": 0x0376},
            "ch1": {"txnID": 0x374, "data": 0x0377},
        },
    )
    refill_unit_env.check_ut(
        "M-DATA-BYPASS-NONSTASH",
        expected={
            "nonstash_valid": 1,
            "nonstash_task_valid": 0,
            "nonstash_data0": 0,
            "nonstash_data1": 0,
            "mismatch_valid": 1,
            "mismatch_task_valid": 0,
            "mismatch_data0": 0,
            "mismatch_data1": 0,
        },
        actual={
            "nonstash_valid": nonstash.refill[0].valid,
            "nonstash_task_valid": nonstash.task_valid,
            "nonstash_data0": nonstash.data0,
            "nonstash_data1": nonstash.data1,
            "mismatch_valid": mismatch.refill[0].valid,
            "mismatch_task_valid": mismatch.task_valid,
            "mismatch_data0": mismatch.data0,
            "mismatch_data1": mismatch.data1,
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "bypass_only0_nonstash.alloc",
        alloc=_alloc_fields(
            reqID=0x375, set=0x0375, tag=0x03750, chiOpcode=0x21, isWrite=0
        ),
    )
    only0_nonstash = await _drive(
        refill_unit_env,
        model,
        "bypass_only0_nonstash.hit",
        bypass={"ch0": {"txnID": 0x375, "data": 0x0378}},
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "bypass_only1_nomatch.alloc",
        alloc=_alloc_fields(
            reqID=0x376, set=0x0376, tag=0x03760, chiOpcode=0x22, isWrite=0
        ),
    )
    only1_nomatch = await _drive(
        refill_unit_env,
        model,
        "bypass_only1_nomatch.hit",
        bypass={"ch1": {"txnID": 0x8FD, "data": 0x0379}},
    )
    refill_unit_env.check_ut(
        "M-DATA-BYPASS-NONSTASH",
        expected={
            "only0_valid": 1,
            "only0_task_valid": 0,
            "only0_data0": 0,
            "only0_data1": 0,
            "only1_valid": 1,
            "only1_task_valid": 0,
            "only1_data0": 0,
            "only1_data1": 0,
        },
        actual={
            "only0_valid": only0_nonstash.refill[0].valid,
            "only0_task_valid": only0_nonstash.task_valid,
            "only0_data0": only0_nonstash.data0,
            "only0_data1": only0_nonstash.data1,
            "only1_valid": only1_nomatch.refill[0].valid,
            "only1_task_valid": only1_nomatch.task_valid,
            "only1_data0": only1_nomatch.data0,
            "only1_data1": only1_nomatch.data1,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-DATA-MISS")
async def test_scenario_data_miss(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Unmatched, non-stash and non-snoop responses leave every buffer unchanged."""
    model = refill_unit_reference_model
    await _reset(refill_unit_env, model)

    cb0 = (1 << 255) | 0x0320
    cb1 = (1 << 254) | 0x0321
    await _drive(
        refill_unit_env,
        model,
        "miss.alloc_control",
        alloc=_alloc_fields(
            reqID=0x320, set=0x0320, tag=0x03200, chiOpcode=0x22, isWrite=0
        ),
    )
    await _drive(
        refill_unit_env,
        model,
        "miss.control.beat0",
        resp_data=dict(txnID=0x320, opcode=0, resp=1, srcID=0, dataID=1, data=cb0),
    )
    await _drive(
        refill_unit_env,
        model,
        "miss.control.beat1",
        resp_data=dict(txnID=0x320, opcode=0, resp=1, srcID=0, dataID=2, data=cb1),
    )
    await _drive(
        refill_unit_env,
        model,
        "miss.alloc_nonstash",
        alloc=_alloc_fields(
            reqID=0x321, set=0x0321, tag=0x03210, chiOpcode=0x21, isWrite=0
        ),
    )

    expected_rows = [(0, 0, 0, 0)] * 16
    expected_rows[0] = (1, 0x0320, 0x03200, 0x320)
    expected_rows[1] = (1, 0x0321, 0x03210, 0x321)
    expected_unchanged = {
        "valid_mask": 0b11,
        "rows": expected_rows,
        "task_valid": 1,
        "task_bufID": 0,
        "task_reqID": 0x320,
        "data0": cb0,
        "data1": cb1,
    }

    misses = [
        (
            "unmatched_rn",
            "M-DATA-MISS-NOMATCH",
            dict(
                resp_data=dict(
                    txnID=0x3FF, opcode=0, resp=0, srcID=0, dataID=1, data=0xDEAD
                )
            ),
        ),
        (
            "unmatched_sn",
            "M-DATA-MISS-NOMATCH",
            dict(
                sn_resp_data=dict(
                    txnID=0x3FE, opcode=0, resp=0, srcID=0, dataID=1, data=0xBEEF
                )
            ),
        ),
        (
            "unmatched_bypass",
            "M-DATA-MISS-NOMATCH",
            dict(
                bypass={
                    "ch0": {"txnID": 0x3FD, "data": 0xCAFE},
                    "ch1": {"txnID": 0x3FC, "data": 0xBAD0},
                }
            ),
        ),
        (
            "sn_nonstash",
            "M-DATA-MISS-NONSTASH",
            dict(
                sn_resp_data=dict(
                    txnID=0x321, opcode=0, resp=0, srcID=0, dataID=1, data=0xF00D
                )
            ),
        ),
        (
            "bypass_nonstash",
            "M-DATA-MISS-NONSTASH",
            dict(
                bypass={
                    "ch0": {"txnID": 0x321, "data": 0xBAD1},
                    "ch1": {"txnID": 0x321, "data": 0xBAD2},
                }
            ),
        ),
        (
            "resp_opcode0",
            "M-DATA-MISS-OPCODE",
            dict(resp=dict(txnID=0x320, opcode=0, srcID=0)),
        ),
    ]

    for miss_name, matrix_id, stimulus in misses:
        response = await _drive(refill_unit_env, model, f"miss.{miss_name}", **stimulus)
        stable = await _idle(refill_unit_env, model, f"miss.{miss_name}.stable", cycles=2)
        for snapshot in (response, *stable):
            refill_unit_env.check_ut(
                matrix_id,
                expected=expected_unchanged,
                actual=_task_summary(snapshot),
            )
        refill_unit_env.check_ut(
            "M-DATA-MISS-STABLE",
            expected=expected_unchanged,
            actual=_task_summary(stable[-1]),
        )

    read_nonstash = await _drive(refill_unit_env, model, "miss.read_nonstash", read=1)
    read_control = await _drive(refill_unit_env, model, "miss.read_control", read=0)
    assert read_nonstash.data0 == 0
    assert read_nonstash.data1 == 0
    assert read_control.data0 == cb0
    assert read_control.data1 == cb1
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-DATA-PRIO")
async def test_scenario_data_prio(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """rn outranks sn outranks bypass for resp, data and beat completion."""
    model = refill_unit_reference_model

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "prio_rnsn.alloc",
        alloc=_alloc_fields(
            reqID=0x310, set=0x0310, tag=0x03100, chiOpcode=0x22, isWrite=0
        ),
    )
    p1 = (1 << 254) | 0x0310
    rn_a = (1 << 255) | 0x0311
    sn_a = (1 << 255) | 0x0312
    await _drive(
        refill_unit_env,
        model,
        "prio_rnsn.preset",
        resp_data=dict(txnID=0x310, opcode=0, resp=1, srcID=0, dataID=2, data=p1),
    )
    rnsn = await _drive(
        refill_unit_env,
        model,
        "prio_rnsn.both",
        resp_data=dict(txnID=0x310, opcode=0, resp=5, srcID=0, dataID=1, data=rn_a),
        sn_resp_data=dict(
            txnID=0x310, opcode=0, resp=6, srcID=0, dataID=1, data=sn_a
        ),
    )
    refill_unit_env.check_ut(
        "M-DATA-PRIO-RNSN",
        expected={
            "valid": 1,
            "task_valid": 1,
            "task_resp": 5,
            "data0": rn_a,
            "data1": p1,
        },
        actual={
            "valid": rnsn.refill[0].valid,
            "task_valid": rnsn.task_valid,
            "task_resp": rnsn.task["resp"],
            "data0": rnsn.data0,
            "data1": rnsn.data1,
        },
    )
    read_rnsn = await _drive(refill_unit_env, model, "prio_rnsn.read", read=0)
    assert read_rnsn.data0 == rn_a
    assert read_rnsn.data1 == p1

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "prio_rnbyp.alloc",
        alloc=_alloc_fields(
            reqID=0x311, set=0x0311, tag=0x03110, chiOpcode=0x22, isWrite=0
        ),
    )
    p2 = (1 << 254) | 0x0313
    rn_b = (1 << 255) | 0x0314
    await _drive(
        refill_unit_env,
        model,
        "prio_rnbyp.preset",
        bypass={"ch1": {"txnID": 0x311, "data": p2}},
    )
    rnbyp = await _drive(
        refill_unit_env,
        model,
        "prio_rnbyp.both",
        resp_data=dict(txnID=0x311, opcode=0, resp=5, srcID=0, dataID=1, data=rn_b),
        bypass={
            "ch0": {"txnID": 0x311, "data": 0x0315},
            "ch1": {"txnID": 0x311, "data": 0x0316},
        },
    )
    refill_unit_env.check_ut(
        "M-DATA-PRIO-RNBYP",
        expected={
            "valid": 1,
            "task_valid": 1,
            "task_resp": 5,
            "data0": rn_b,
            "data1": p2,
        },
        actual={
            "valid": rnbyp.refill[0].valid,
            "task_valid": rnbyp.task_valid,
            "task_resp": rnbyp.task["resp"],
            "data0": rnbyp.data0,
            "data1": rnbyp.data1,
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "prio_snbyp.alloc",
        alloc=_alloc_fields(
            reqID=0x312, set=0x0312, tag=0x03120, chiOpcode=0x22, isWrite=0
        ),
    )
    p3 = (1 << 254) | 0x0317
    sn_c = (1 << 255) | 0x0318
    await _drive(
        refill_unit_env,
        model,
        "prio_snbyp.preset",
        resp_data=dict(txnID=0x312, opcode=0, resp=1, srcID=0, dataID=2, data=p3),
    )
    snbyp = await _drive(
        refill_unit_env,
        model,
        "prio_snbyp.both",
        sn_resp_data=dict(
            txnID=0x312, opcode=0, resp=5, srcID=0, dataID=1, data=sn_c
        ),
        bypass={
            "ch0": {"txnID": 0x312, "data": 0x0319},
            "ch1": {"txnID": 0x312, "data": 0x031A},
        },
    )
    refill_unit_env.check_ut(
        "M-DATA-PRIO-SNBYP",
        expected={
            "valid": 1,
            "task_valid": 1,
            "task_resp": 5,
            "data0": sn_c,
            "data1": p3,
        },
        actual={
            "valid": snbyp.refill[0].valid,
            "task_valid": snbyp.task_valid,
            "task_resp": snbyp.task["resp"],
            "data0": snbyp.data0,
            "data1": snbyp.data1,
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "prio_all.alloc",
        alloc=_alloc_fields(
            reqID=0x313, set=0x0313, tag=0x03130, chiOpcode=0x22, isWrite=0
        ),
    )
    p4 = (1 << 254) | 0x031B
    rn_d = (1 << 255) | 0x031C
    await _drive(
        refill_unit_env,
        model,
        "prio_all.preset",
        resp_data=dict(txnID=0x313, opcode=0, resp=1, srcID=0, dataID=2, data=p4),
    )
    allthree = await _drive(
        refill_unit_env,
        model,
        "prio_all.both",
        resp_data=dict(txnID=0x313, opcode=0, resp=5, srcID=0, dataID=1, data=rn_d),
        sn_resp_data=dict(
            txnID=0x313, opcode=0, resp=6, srcID=0, dataID=1, data=0x031D
        ),
        bypass={
            "ch0": {"txnID": 0x313, "data": 0x031E},
            "ch1": {"txnID": 0x313, "data": 0x031F},
        },
    )
    refill_unit_env.check_ut(
        "M-DATA-PRIO-ALL",
        expected={
            "valid": 1,
            "task_valid": 1,
            "task_resp": 5,
            "data0": rn_d,
            "data1": p4,
        },
        actual={
            "valid": allthree.refill[0].valid,
            "task_valid": allthree.task_valid,
            "task_resp": allthree.task["resp"],
            "data0": allthree.data0,
            "data1": allthree.data1,
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "prio_rel_rn.alloc",
        alloc=_alloc_fields(
            reqID=0x314, set=0x0314, tag=0x03140, chiOpcode=0x22, isWrite=1
        ),
    )
    rel_rn = await _drive(
        refill_unit_env,
        model,
        "prio_rel_rn.both",
        resp_data=dict(txnID=0x314, opcode=0, resp=0, srcID=0, dataID=1, data=0x031A),
        bypass={"ch0": {"txnID": 0x314, "data": 0x031B}},
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "prio_rel_sn.alloc",
        alloc=_alloc_fields(
            reqID=0x315, set=0x0315, tag=0x03150, chiOpcode=0x22, isWrite=1
        ),
    )
    rel_sn = await _drive(
        refill_unit_env,
        model,
        "prio_rel_sn.both",
        sn_resp_data=dict(
            txnID=0x315, opcode=0, resp=0, srcID=0, dataID=1, data=0x031C
        ),
        bypass={"ch0": {"txnID": 0x315, "data": 0x031D}},
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "prio_rel_keep.alloc",
        alloc=_alloc_fields(
            reqID=0x316, set=0x0316, tag=0x03160, chiOpcode=0x22, isWrite=1
        ),
    )
    keep_resp2 = await _drive(
        refill_unit_env,
        model,
        "prio_rel_keep.both",
        resp_data=dict(txnID=0x316, opcode=0, resp=2, srcID=0, dataID=1, data=0x031E),
        bypass={"ch0": {"txnID": 0x316, "data": 0x031F}},
    )
    refill_unit_env.check_ut(
        "M-DATA-PRIO-RELEASE",
        expected={"rn_resp0_valid": 0, "sn_resp0_valid": 0, "rn_resp2_valid": 1},
        actual={
            "rn_resp0_valid": rel_rn.refill[0].valid,
            "sn_resp0_valid": rel_sn.refill[0].valid,
            "rn_resp2_valid": keep_resp2.refill[0].valid,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-DATA-WRITE-FREE")
async def test_scenario_data_write_free(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Only rn/sn with isWrite=1 and resp=0 releases; bypass never releases."""
    model = refill_unit_reference_model

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "wf_rn.alloc",
        alloc=_alloc_fields(
            reqID=0x330, set=0x0330, tag=0x03300, chiOpcode=0x21, isWrite=1
        ),
    )
    rdata = (1 << 255) | 0x0330
    rn_released = await _drive(
        refill_unit_env,
        model,
        "wf_rn.resp",
        resp_data=dict(txnID=0x330, opcode=0, resp=0, srcID=0, dataID=1, data=rdata),
    )
    rn_read = await _drive(refill_unit_env, model, "wf_rn.read", read=0)
    refill_unit_env.check_ut(
        "M-DATA-WF-RN-RELEASE",
        expected={
            "valid_after_response": 0,
            "valid_after_read": 0,
            "read_data0": rdata,
        },
        actual={
            "valid_after_response": rn_released.refill[0].valid,
            "valid_after_read": rn_read.refill[0].valid,
            "read_data0": rn_read.data0,
        },
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "wf_sn.alloc",
        alloc=_alloc_fields(
            reqID=0x331, set=0x0331, tag=0x03310, chiOpcode=0x22, isWrite=1
        ),
    )
    sdata = (1 << 254) | 0x0331
    sn_released = await _drive(
        refill_unit_env,
        model,
        "wf_sn.resp",
        sn_resp_data=dict(txnID=0x331, opcode=0, resp=0, srcID=0, dataID=1, data=sdata),
    )
    sn_read = await _drive(refill_unit_env, model, "wf_sn.read", read=0)
    refill_unit_env.check_ut(
        "M-DATA-WF-SN-RELEASE",
        expected={
            "valid_after_response": 0,
            "valid_after_read": 0,
            "read_data0": sdata,
        },
        actual={
            "valid_after_response": sn_released.refill[0].valid,
            "valid_after_read": sn_read.refill[0].valid,
            "read_data0": sn_read.data0,
        },
    )

    keep_cases = (
        ("rn_w0_r0", 0x332, 0x0332, 0x03320, 0x21, 0, 0, False),
        ("rn_w1_r3", 0x333, 0x0333, 0x03330, 0x21, 1, 3, False),
        ("sn_w0_r0", 0x334, 0x0334, 0x03340, 0x22, 0, 0, True),
        ("sn_w1_r3", 0x335, 0x0335, 0x03350, 0x22, 1, 3, True),
    )
    keep_results = {}
    for name, req_id, set_v, tag_v, opcode, is_write, resp, use_sn in keep_cases:
        await _reset(refill_unit_env, model)
        await _drive(
            refill_unit_env,
            model,
            f"wf_keep.{name}.alloc",
            alloc=_alloc_fields(
                reqID=req_id,
                set=set_v,
                tag=tag_v,
                chiOpcode=opcode,
                isWrite=is_write,
            ),
        )
        payload = dict(
            txnID=req_id, opcode=0, resp=resp, srcID=0, dataID=1, data=(1 << 250) | set_v
        )
        stimulus = {"sn_resp_data": payload} if use_sn else {"resp_data": payload}
        response = await _drive(refill_unit_env, model, f"wf_keep.{name}.resp", **stimulus)
        keep_results[name] = response.refill[0].valid
    refill_unit_env.check_ut(
        "M-DATA-WF-KEEP",
        expected={"rn_w0_r0": 1, "rn_w1_r3": 1, "sn_w0_r0": 1, "sn_w1_r3": 1},
        actual=dict(keep_results),
    )

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "wf_bypass.alloc",
        alloc=_alloc_fields(
            reqID=0x336, set=0x0336, tag=0x03360, chiOpcode=0x22, isWrite=1
        ),
    )
    wb0 = (1 << 255) | 0x0336
    wb1 = (1 << 254) | 0x0337
    bypass_hit = await _drive(
        refill_unit_env,
        model,
        "wf_bypass.resp",
        bypass={
            "ch0": {"txnID": 0x336, "data": wb0},
            "ch1": {"txnID": 0x336, "data": wb1},
        },
    )
    refill_unit_env.check_ut(
        "M-DATA-WF-BYPASS",
        expected={"valid": 1, "task_valid": 1},
        actual={
            "valid": bypass_hit.refill[0].valid,
            "task_valid": bypass_hit.task_valid,
        },
    )
    await _drive(refill_unit_env, model, "wf_bypass.accept", task_ready=1)
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-DATA-WRITE-FREE-READ")
async def test_scenario_data_write_free_read(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Read priority clears valid even when a same-cycle response would keep it."""
    model = refill_unit_reference_model

    xa = (1 << 255) | 0x0340
    xb = (1 << 254) | 0x0341
    xc = (1 << 253) | 0x0342

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "wf_read_a.alloc",
        alloc=_alloc_fields(
            reqID=0x340, set=0x0340, tag=0x03400, chiOpcode=0x21, isWrite=1
        ),
    )
    a = await _drive(
        refill_unit_env,
        model,
        "wf_read_a.both",
        read=0,
        resp_data=dict(txnID=0x340, opcode=0, resp=0, srcID=0, dataID=1, data=xa),
    )
    a_read = await _drive(refill_unit_env, model, "wf_read_a.read", read=0)

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "wf_read_b.alloc",
        alloc=_alloc_fields(
            reqID=0x341, set=0x0341, tag=0x03410, chiOpcode=0x21, isWrite=0
        ),
    )
    b = await _drive(
        refill_unit_env,
        model,
        "wf_read_b.both",
        read=0,
        resp_data=dict(txnID=0x341, opcode=0, resp=5, srcID=0, dataID=1, data=xb),
    )
    b_read = await _drive(refill_unit_env, model, "wf_read_b.read", read=0)

    await _reset(refill_unit_env, model)
    await _drive(
        refill_unit_env,
        model,
        "wf_read_c.alloc",
        alloc=_alloc_fields(
            reqID=0x342, set=0x0342, tag=0x03420, chiOpcode=0x22, isWrite=0
        ),
    )
    c = await _drive(
        refill_unit_env,
        model,
        "wf_read_c.both",
        read=0,
        sn_resp_data=dict(txnID=0x342, opcode=0, resp=5, srcID=0, dataID=1, data=xc),
    )
    c_read = await _drive(refill_unit_env, model, "wf_read_c.read", read=0)

    refill_unit_env.check_ut(
        "M-DATA-WF-READ-PRIO",
        expected={
            "rn_write_free_valid": 0,
            "rn_write_free_data0": xa,
            "rn_keep_valid": 0,
            "rn_keep_data0": xb,
            "sn_keep_valid": 0,
            "sn_keep_data0": xc,
        },
        actual={
            "rn_write_free_valid": a.refill[0].valid,
            "rn_write_free_data0": a_read.data0,
            "rn_keep_valid": b.refill[0].valid,
            "rn_keep_data0": b_read.data0,
            "sn_keep_valid": c.refill[0].valid,
            "sn_keep_data0": c_read.data0,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-SNOOP-UPD-PRIO")
async def test_scenario_snoop_upd_prio(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Same-cycle rn+resp snoop AND path and rn non-op1 blocking."""
    model = refill_unit_reference_model
    d0 = (1 << 255) | 0x0610
    d1 = (1 << 254) | 0x0611

    async def combo_case(label, req_id, rn_src, resp_src, repl_snp):
        await _reset(refill_unit_env, model)
        fields = _alloc_fields(
            reqID=req_id,
            set=req_id,
            tag=req_id << 4,
            chiOpcode=0x22,
            snpVec_0=1,
            state_w_snpRsp=0,
            replSnp=repl_snp,
            isWrite=0,
        )
        await _drive(refill_unit_env, model, f"{label}.alloc", alloc=fields)
        await _drive(
            refill_unit_env,
            model,
            f"{label}.combo",
            resp_data=dict(
                txnID=req_id,
                opcode=1,
                resp=1,
                srcID=rn_src,
                dataID=1,
                data=d0,
            ),
            resp=dict(txnID=req_id, opcode=1, srcID=resp_src),
        )
        return await _drive(
            refill_unit_env,
            model,
            f"{label}.beat1",
            resp_data=dict(
                txnID=req_id,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=2,
                data=d1,
            ),
        )

    c00_r0 = await combo_case("combo.c00.r0", 0x610, 0, 0, 0)
    c00_r1 = await combo_case("combo.c00.r1", 0x611, 0, 0, 1)
    c0n_r0 = await combo_case("combo.c0n.r0", 0x612, 0, 0x11, 0)
    c0n_r1 = await combo_case("combo.c0n.r1", 0x613, 0, 0x11, 1)
    cn0_r0 = await combo_case("combo.cn0.r0", 0x614, 0x22, 0, 0)
    cn0_r1 = await combo_case("combo.cn0.r1", 0x615, 0x22, 0, 1)
    cnn_r0 = await combo_case("combo.cnn.r0", 0x616, 0x33, 0x44, 0)
    cnn_r1 = await combo_case("combo.cnn.r1", 0x617, 0x33, 0x44, 1)

    refill_unit_env.check_ut(
        "M-SNOOP-UPD-COMBO",
        expected={
            "c00_r0_valid": 1,
            "c00_r0_task_valid": 1,
            "c00_r0_snp": 0,
            "c00_r1_valid": 1,
            "c00_r1_task_valid": 1,
            "c00_r1_snp": 0,
            "c0n_r0_task_valid": 1,
            "c0n_r0_snp": 0,
            "c0n_r1_task_valid": 1,
            "c0n_r1_snp": 0,
            "cn0_r0_task_valid": 1,
            "cn0_r0_snp": 0,
            "cn0_r1_task_valid": 1,
            "cn0_r1_snp": 0,
            "cnn_r0_task_valid": 1,
            "cnn_r0_snp": 1,
            "cnn_r1_valid": 1,
            "cnn_r1_task_valid": 0,
            "cnn_r1_all_zero": 1,
        },
        actual={
            "c00_r0_valid": c00_r0.refill[0].valid,
            "c00_r0_task_valid": c00_r0.task_valid,
            "c00_r0_snp": c00_r0.task["snpVec_0"],
            "c00_r1_valid": c00_r1.refill[0].valid,
            "c00_r1_task_valid": c00_r1.task_valid,
            "c00_r1_snp": c00_r1.task["snpVec_0"],
            "c0n_r0_task_valid": c0n_r0.task_valid,
            "c0n_r0_snp": c0n_r0.task["snpVec_0"],
            "c0n_r1_task_valid": c0n_r1.task_valid,
            "c0n_r1_snp": c0n_r1.task["snpVec_0"],
            "cn0_r0_task_valid": cn0_r0.task_valid,
            "cn0_r0_snp": cn0_r0.task["snpVec_0"],
            "cn0_r1_task_valid": cn0_r1.task_valid,
            "cn0_r1_snp": cn0_r1.task["snpVec_0"],
            "cnn_r0_task_valid": cnn_r0.task_valid,
            "cnn_r0_snp": cnn_r0.task["snpVec_0"],
            "cnn_r1_valid": cnn_r1.refill[0].valid,
            "cnn_r1_task_valid": cnn_r1.task_valid,
            "cnn_r1_all_zero": int(_all_task_bits_zero(cnn_r1)),
        },
    )

    async def block_case(label, req_id, repl_snp, rn_txn):
        await _reset(refill_unit_env, model)
        fields = _alloc_fields(
            reqID=req_id,
            set=req_id,
            tag=req_id << 4,
            chiOpcode=0x22,
            snpVec_0=1,
            state_w_snpRsp=0,
            replSnp=repl_snp,
            isWrite=0,
        )
        await _drive(refill_unit_env, model, f"{label}.alloc", alloc=fields)
        await _drive(
            refill_unit_env,
            model,
            f"{label}.compete",
            resp_data=dict(
                txnID=rn_txn,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=1,
                data=d0,
            ),
            sn_resp_data=dict(
                txnID=req_id,
                opcode=1,
                resp=1,
                srcID=0,
                dataID=1,
                data=0x0BAD,
            ),
        )
        return await _drive(
            refill_unit_env,
            model,
            f"{label}.beat1",
            resp_data=dict(
                txnID=req_id,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=2,
                data=d1,
            ),
        )

    b_r0 = await block_case("block.r0", 0x620, 0, 0x620)
    b_r1 = await block_case("block.r1", 0x621, 1, 0x621)
    u_r0 = await block_case("unblock.r0", 0x622, 0, 0x722)
    u_r1 = await block_case("unblock.r1", 0x623, 1, 0x723)

    refill_unit_env.check_ut(
        "M-SNOOP-UPD-BLOCK",
        expected={
            "blocked_r0_valid": 1,
            "blocked_r0_task_valid": 1,
            "blocked_r0_snp": 1,
            "blocked_r0_resp": 1,
            "blocked_r0_data0": d0,
            "blocked_r0_data1": d1,
            "blocked_r1_valid": 1,
            "blocked_r1_task_valid": 0,
            "blocked_r1_all_zero": 1,
            "unblocked_r0_task_valid": 1,
            "unblocked_r0_snp": 0,
            "unblocked_r0_resp": 1,
            "unblocked_r0_data0": 0x0BAD,
            "unblocked_r0_data1": d1,
            "unblocked_r1_task_valid": 1,
            "unblocked_r1_snp": 0,
        },
        actual={
            "blocked_r0_valid": b_r0.refill[0].valid,
            "blocked_r0_task_valid": b_r0.task_valid,
            "blocked_r0_snp": b_r0.task["snpVec_0"],
            "blocked_r0_resp": b_r0.task["resp"],
            "blocked_r0_data0": b_r0.data0,
            "blocked_r0_data1": b_r0.data1,
            "blocked_r1_valid": b_r1.refill[0].valid,
            "blocked_r1_task_valid": b_r1.task_valid,
            "blocked_r1_all_zero": int(_all_task_bits_zero(b_r1)),
            "unblocked_r0_task_valid": u_r0.task_valid,
            "unblocked_r0_snp": u_r0.task["snpVec_0"],
            "unblocked_r0_resp": u_r0.task["resp"],
            "unblocked_r0_data0": u_r0.data0,
            "unblocked_r0_data1": u_r0.data1,
            "unblocked_r1_task_valid": u_r1.task_valid,
            "unblocked_r1_snp": u_r1.task["snpVec_0"],
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=False)
    assert report.finished is True


@pytest.mark.api
@pytest.mark.scenario("S-SNOOP-UPD-PATHS")
async def test_scenario_snoop_upd_rn_sn(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """opcode==1 rn/sn data responses update snpVec without suppressing data."""
    model = refill_unit_reference_model
    d0 = (1 << 255) | 0x0640
    d1 = (1 << 254) | 0x0641
    e0 = (1 << 255) | 0x0650
    e1 = (1 << 254) | 0x0651

    async def rn_case(label, req_id, src_id, repl_snp):
        await _reset(refill_unit_env, model)
        fields = _alloc_fields(
            reqID=req_id,
            set=req_id,
            tag=req_id << 4,
            chiOpcode=0x22,
            snpVec_0=1,
            state_w_snpRsp=0,
            replSnp=repl_snp,
            isWrite=0,
        )
        await _drive(refill_unit_env, model, f"{label}.alloc", alloc=fields)
        await _drive(
            refill_unit_env,
            model,
            f"{label}.snoop_beat0",
            resp_data=dict(
                txnID=req_id,
                opcode=1,
                resp=1,
                srcID=src_id,
                dataID=1,
                data=d0,
            ),
        )
        return await _drive(
            refill_unit_env,
            model,
            f"{label}.beat1",
            resp_data=dict(
                txnID=req_id,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=2,
                data=d1,
            ),
        )

    rn_nz_r0 = await rn_case("rn.nz.r0", 0x640, 0x55, 0)
    rn_z_r0 = await rn_case("rn.z.r0", 0x641, 0, 0)
    rn_nz_r1 = await rn_case("rn.nz.r1", 0x642, 0x55, 1)
    rn_z_r1 = await rn_case("rn.z.r1", 0x643, 0, 1)

    refill_unit_env.check_ut(
        "M-SNOOP-UPD-RN",
        expected={
            "nonzero_r0_task_valid": 1,
            "nonzero_r0_snp": 1,
            "nonzero_r0_data0": d0,
            "nonzero_r0_data1": d1,
            "zero_r0_task_valid": 1,
            "zero_r0_snp": 0,
            "zero_r0_data0": d0,
            "zero_r0_data1": d1,
            "nonzero_r1_task_valid": 0,
            "nonzero_r1_all_zero": 1,
            "zero_r1_task_valid": 1,
            "zero_r1_snp": 0,
        },
        actual={
            "nonzero_r0_task_valid": rn_nz_r0.task_valid,
            "nonzero_r0_snp": rn_nz_r0.task["snpVec_0"],
            "nonzero_r0_data0": rn_nz_r0.data0,
            "nonzero_r0_data1": rn_nz_r0.data1,
            "zero_r0_task_valid": rn_z_r0.task_valid,
            "zero_r0_snp": rn_z_r0.task["snpVec_0"],
            "zero_r0_data0": rn_z_r0.data0,
            "zero_r0_data1": rn_z_r0.data1,
            "nonzero_r1_task_valid": rn_nz_r1.task_valid,
            "nonzero_r1_all_zero": int(_all_task_bits_zero(rn_nz_r1)),
            "zero_r1_task_valid": rn_z_r1.task_valid,
            "zero_r1_snp": rn_z_r1.task["snpVec_0"],
        },
    )

    async def sn_case(label, req_id, src_id, repl_snp):
        await _reset(refill_unit_env, model)
        fields = _alloc_fields(
            reqID=req_id,
            set=req_id,
            tag=req_id << 4,
            chiOpcode=0x22,
            snpVec_0=1,
            state_w_snpRsp=0,
            replSnp=repl_snp,
            isWrite=0,
        )
        await _drive(refill_unit_env, model, f"{label}.alloc", alloc=fields)
        await _drive(
            refill_unit_env,
            model,
            f"{label}.snoop_beat0",
            sn_resp_data=dict(
                txnID=req_id,
                opcode=1,
                resp=1,
                srcID=src_id,
                dataID=1,
                data=e0,
            ),
        )
        return await _drive(
            refill_unit_env,
            model,
            f"{label}.beat1",
            sn_resp_data=dict(
                txnID=req_id,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=2,
                data=e1,
            ),
        )

    sn_nz_r0 = await sn_case("sn.nz.r0", 0x650, 0x66, 0)
    sn_z_r0 = await sn_case("sn.z.r0", 0x651, 0, 0)
    sn_nz_r1 = await sn_case("sn.nz.r1", 0x652, 0x66, 1)
    sn_z_r1 = await sn_case("sn.z.r1", 0x653, 0, 1)

    refill_unit_env.check_ut(
        "M-SNOOP-UPD-SN",
        expected={
            "nonzero_r0_task_valid": 1,
            "nonzero_r0_snp": 1,
            "nonzero_r0_data0": e0,
            "nonzero_r0_data1": e1,
            "zero_r0_task_valid": 1,
            "zero_r0_snp": 0,
            "zero_r0_data0": e0,
            "zero_r0_data1": e1,
            "nonzero_r1_task_valid": 0,
            "nonzero_r1_all_zero": 1,
            "zero_r1_task_valid": 1,
            "zero_r1_snp": 0,
        },
        actual={
            "nonzero_r0_task_valid": sn_nz_r0.task_valid,
            "nonzero_r0_snp": sn_nz_r0.task["snpVec_0"],
            "nonzero_r0_data0": sn_nz_r0.data0,
            "nonzero_r0_data1": sn_nz_r0.data1,
            "zero_r0_task_valid": sn_z_r0.task_valid,
            "zero_r0_snp": sn_z_r0.task["snpVec_0"],
            "zero_r0_data0": sn_z_r0.data0,
            "zero_r0_data1": sn_z_r0.data1,
            "nonzero_r1_task_valid": sn_nz_r1.task_valid,
            "nonzero_r1_all_zero": int(_all_task_bits_zero(sn_nz_r1)),
            "zero_r1_task_valid": sn_z_r1.task_valid,
            "zero_r1_snp": sn_z_r1.task["snpVec_0"],
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=False)
    assert report.finished is True


@pytest.mark.api
@pytest.mark.scenario("S-SNOOP-GATE")
async def test_scenario_snoop_gate(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """w_snpRsp gating for pure/combined snoop and lowest-index selection."""
    model = refill_unit_reference_model
    d0 = (1 << 255) | 0x0620
    d1 = (1 << 254) | 0x0621

    async def fill_two(label, req_id):
        await _drive(
            refill_unit_env,
            model,
            f"{label}.beat0",
            resp_data=dict(
                txnID=req_id,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=1,
                data=d0,
            ),
        )
        return await _drive(
            refill_unit_env,
            model,
            f"{label}.beat1",
            resp_data=dict(
                txnID=req_id,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=2,
                data=d1,
            ),
        )

    async def pure_resp_case(label, req_id, initial_w_snp, resp_src):
        await _reset(refill_unit_env, model)
        fields = _alloc_fields(
            reqID=req_id,
            set=req_id,
            tag=req_id << 4,
            chiOpcode=0x22,
            snpVec_0=1,
            state_w_snpRsp=initial_w_snp,
            replSnp=1,
            isWrite=0,
        )
        await _drive(refill_unit_env, model, f"{label}.alloc", alloc=fields)
        await fill_two(label, req_id)
        return await _drive(
            refill_unit_env,
            model,
            f"{label}.resp",
            resp=dict(txnID=req_id, opcode=1, srcID=resp_src),
        )

    g_zero = await pure_resp_case("gate_resp.w1.z", 0x6E0, 1, 0)
    g_nonzero = await pure_resp_case("gate_resp.w1.nz", 0x6E1, 1, 0x55)
    g_open = await pure_resp_case("gate_resp.w0.z", 0x6E2, 0, 0)

    refill_unit_env.check_ut(
        "M-SNOOP-GATE-RESP",
        expected={
            "gated_zero_task_valid": 1,
            "gated_zero_snp": 1,
            "gated_nonzero_task_valid": 1,
            "gated_nonzero_snp": 1,
            "control_task_valid": 1,
            "control_snp": 0,
        },
        actual={
            "gated_zero_task_valid": g_zero.task_valid,
            "gated_zero_snp": g_zero.task["snpVec_0"],
            "gated_nonzero_task_valid": g_nonzero.task_valid,
            "gated_nonzero_snp": g_nonzero.task["snpVec_0"],
            "control_task_valid": g_open.task_valid,
            "control_snp": g_open.task["snpVec_0"],
        },
    )

    async def combo_gate_case(label, req_id, initial_w_snp, rn_src, resp_src):
        await _reset(refill_unit_env, model)
        fields = _alloc_fields(
            reqID=req_id,
            set=req_id,
            tag=req_id << 4,
            chiOpcode=0x22,
            snpVec_0=1,
            state_w_snpRsp=initial_w_snp,
            replSnp=1,
            isWrite=0,
        )
        await _drive(refill_unit_env, model, f"{label}.alloc", alloc=fields)
        await _drive(
            refill_unit_env,
            model,
            f"{label}.combo",
            resp_data=dict(
                txnID=req_id,
                opcode=1,
                resp=1,
                srcID=rn_src,
                dataID=1,
                data=d0,
            ),
            resp=dict(txnID=req_id, opcode=1, srcID=resp_src),
        )
        snapshot = await _drive(
            refill_unit_env,
            model,
            f"{label}.beat1",
            resp_data=dict(
                txnID=req_id,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=2,
                data=d1,
            ),
        )
        read_back = await _drive(refill_unit_env, model, f"{label}.read", read=0)
        return snapshot, read_back

    c_gated = await combo_gate_case("gate_combo.w1", 0x6E3, 1, 0x55, 0)
    c_open = await combo_gate_case("gate_combo.w0", 0x6E4, 0, 0, 0)

    refill_unit_env.check_ut(
        "M-SNOOP-GATE-COMBO",
        expected={
            "gated_task_valid": 0,
            "gated_all_zero": 1,
            "gated_data0": d0,
            "gated_data1": d1,
            "ungated_task_valid": 1,
            "ungated_bufID": 0,
            "ungated_snp": 0,
            "ungated_data0": d0,
            "ungated_data1": d1,
        },
        actual={
            "gated_task_valid": c_gated[0].task_valid,
            "gated_all_zero": int(_all_task_bits_zero(c_gated[0])),
            "gated_data0": c_gated[1].data0,
            "gated_data1": c_gated[1].data1,
            "ungated_task_valid": c_open[0].task_valid,
            "ungated_bufID": c_open[0].task["bufID"],
            "ungated_snp": c_open[0].task["snpVec_0"],
            "ungated_data0": c_open[1].data0,
            "ungated_data1": c_open[1].data1,
        },
    )

    await _reset(refill_unit_env, model)
    low_a = _alloc_fields(
        reqID=0x6C0,
        set=0x06C0,
        tag=0x06C00,
        chiOpcode=0x22,
        snpVec_0=1,
        state_w_snpRsp=0,
        replSnp=0,
        isWrite=0,
    )
    low_b = _alloc_fields(
        reqID=0x6C0,
        set=0x06C1,
        tag=0x06C10,
        chiOpcode=0x22,
        snpVec_0=1,
        state_w_snpRsp=0,
        replSnp=0,
        isWrite=0,
    )
    await _drive(refill_unit_env, model, "lowidx.alloc0", alloc=low_a)
    await _drive(refill_unit_env, model, "lowidx.alloc1", alloc=low_b)
    await fill_two("lowidx", 0x6C0)
    after_resp = await _drive(
        refill_unit_env,
        model,
        "lowidx.resp",
        resp=dict(txnID=0x6C0, opcode=1, srcID=0),
    )
    after_idle = await _drive(refill_unit_env, model, "lowidx.idle", task_ready=0)
    read0 = await _drive(refill_unit_env, model, "lowidx.read0", read=0)
    read1 = await _drive(refill_unit_env, model, "lowidx.read1", read=1)

    refill_unit_env.check_ut(
        "M-SNOOP-GATE-LOWIDX",
        expected={
            "after_resp_task_valid": 1,
            "after_resp_bufID": 1,
            "after_resp_snp": 1,
            "after_resp_valid_mask": 3,
            "after_idle_task_valid": 1,
            "after_idle_bufID": 0,
            "after_idle_snp": 0,
            "after_idle_valid_mask": 3,
            "read0_data0": d0,
            "read0_data1": d1,
            "read0_slot0_valid": 0,
            "read0_slot1_valid": 1,
            "read1_data0": d0,
            "read1_data1": d1,
            "read1_slot0_valid": 0,
            "read1_slot1_valid": 0,
            "read1_task_valid": 0,
        },
        actual={
            "after_resp_task_valid": after_resp.task_valid,
            "after_resp_bufID": after_resp.task["bufID"],
            "after_resp_snp": after_resp.task["snpVec_0"],
            "after_resp_valid_mask": _valid_mask(after_resp),
            "after_idle_task_valid": after_idle.task_valid,
            "after_idle_bufID": after_idle.task["bufID"],
            "after_idle_snp": after_idle.task["snpVec_0"],
            "after_idle_valid_mask": _valid_mask(after_idle),
            "read0_data0": read0.data0,
            "read0_data1": read0.data1,
            "read0_slot0_valid": read0.refill[0].valid,
            "read0_slot1_valid": read0.refill[1].valid,
            "read1_data0": read1.data0,
            "read1_data1": read1.data1,
            "read1_slot0_valid": read1.refill[0].valid,
            "read1_slot1_valid": read1.refill[1].valid,
            "read1_task_valid": read1.task_valid,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True


@pytest.mark.api
@pytest.mark.scenario("S-SNOOP-GATE-INCONSISTENT")
async def test_scenario_snoop_gate_inconsistent(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Data snoop paths ignore w_snpRsp gate; data responses can hit many buffers."""
    model = refill_unit_reference_model
    d0 = (1 << 255) | 0x06D0
    d1 = (1 << 254) | 0x06D1
    e0 = (1 << 255) | 0x06E0
    e1 = (1 << 254) | 0x06E1

    async def data_gate_case(label, req_id, repl_snp):
        await _reset(refill_unit_env, model)
        fields = _alloc_fields(
            reqID=req_id,
            set=req_id,
            tag=req_id << 4,
            chiOpcode=0x22,
            snpVec_0=1,
            state_w_snpRsp=1,
            replSnp=repl_snp,
            isWrite=0,
        )
        await _drive(refill_unit_env, model, f"{label}.alloc", alloc=fields)
        await _drive(
            refill_unit_env,
            model,
            f"{label}.snoop_beat0",
            resp_data=dict(
                txnID=req_id,
                opcode=1,
                resp=1,
                srcID=0x55,
                dataID=1,
                data=d0,
            ),
        )
        snapshot = await _drive(
            refill_unit_env,
            model,
            f"{label}.beat1",
            resp_data=dict(
                txnID=req_id,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=2,
                data=d1,
            ),
        )
        read_back = await _drive(refill_unit_env, model, f"{label}.read", read=0)
        return snapshot, read_back

    gate_repl = await data_gate_case("data_gate.repl", 0x6D2, 1)
    gate_norepl = await data_gate_case("data_gate.norepl", 0x6D3, 0)

    refill_unit_env.check_ut(
        "M-SNOOP-GATE-DATA",
        expected={
            "repl_task_valid": 0,
            "repl_all_zero": 1,
            "repl_read_data0": d0,
            "repl_read_data1": d1,
            "norepl_task_valid": 1,
            "norepl_bufID": 0,
            "norepl_snp": 1,
            "norepl_read_data0": d0,
            "norepl_read_data1": d1,
        },
        actual={
            "repl_task_valid": gate_repl[0].task_valid,
            "repl_all_zero": int(_all_task_bits_zero(gate_repl[0])),
            "repl_read_data0": gate_repl[1].data0,
            "repl_read_data1": gate_repl[1].data1,
            "norepl_task_valid": gate_norepl[0].task_valid,
            "norepl_bufID": gate_norepl[0].task["bufID"],
            "norepl_snp": gate_norepl[0].task["snpVec_0"],
            "norepl_read_data0": gate_norepl[1].data0,
            "norepl_read_data1": gate_norepl[1].data1,
        },
    )

    await _reset(refill_unit_env, model)
    rn_a = _alloc_fields(
        reqID=0x6D0,
        set=0x06D0,
        tag=0x06D00,
        chiOpcode=0x22,
        snpVec_0=1,
        state_w_snpRsp=0,
        replSnp=0,
        isWrite=0,
    )
    rn_b = _alloc_fields(
        reqID=0x6D0,
        set=0x06D1,
        tag=0x06D10,
        chiOpcode=0x21,
        snpVec_0=1,
        state_w_snpRsp=0,
        replSnp=0,
        isWrite=0,
    )
    await _drive(refill_unit_env, model, "multi.rn.alloc0", alloc=rn_a)
    await _drive(refill_unit_env, model, "multi.rn.alloc1", alloc=rn_b)
    await _drive(
        refill_unit_env,
        model,
        "multi.rn.beat0",
        resp_data=dict(txnID=0x6D0, opcode=0, resp=1, srcID=0, dataID=1, data=d0),
    )
    rn_done = await _drive(
        refill_unit_env,
        model,
        "multi.rn.beat1",
        resp_data=dict(txnID=0x6D0, opcode=0, resp=1, srcID=0, dataID=2, data=d1),
    )
    rn_read0 = await _drive(refill_unit_env, model, "multi.rn.read0", read=0)
    rn_read1 = await _drive(refill_unit_env, model, "multi.rn.read1", read=1)

    await _reset(refill_unit_env, model)
    sn_a = _alloc_fields(
        reqID=0x6D1,
        set=0x06D2,
        tag=0x06D20,
        chiOpcode=0x22,
        snpVec_0=1,
        state_w_snpRsp=0,
        replSnp=0,
        isWrite=0,
    )
    sn_b = _alloc_fields(
        reqID=0x6D1,
        set=0x06D3,
        tag=0x06D30,
        chiOpcode=0x21,
        snpVec_0=1,
        state_w_snpRsp=0,
        replSnp=0,
        isWrite=0,
    )
    await _drive(refill_unit_env, model, "multi.sn.alloc0", alloc=sn_a)
    await _drive(refill_unit_env, model, "multi.sn.alloc1", alloc=sn_b)
    await _drive(
        refill_unit_env,
        model,
        "multi.sn.beat0",
        sn_resp_data=dict(txnID=0x6D1, opcode=0, resp=1, srcID=0, dataID=1, data=e0),
    )
    sn_done = await _drive(
        refill_unit_env,
        model,
        "multi.sn.beat1",
        sn_resp_data=dict(txnID=0x6D1, opcode=0, resp=1, srcID=0, dataID=2, data=e1),
    )
    sn_read0 = await _drive(refill_unit_env, model, "multi.sn.read0", read=0)
    sn_read1 = await _drive(refill_unit_env, model, "multi.sn.read1", read=1)

    await _reset(refill_unit_env, model)
    for index, opcode in enumerate((0x22, 0x22, 0x21)):
        await _drive(
            refill_unit_env,
            model,
            f"multi.snoop.alloc[{index}]",
            alloc=_alloc_fields(
                reqID=0x6D4,
                set=0x06D4 + index,
                tag=0x06D40 + index,
                chiOpcode=opcode,
                snpVec_0=1,
                state_w_snpRsp=0,
                replSnp=0,
                isWrite=0,
            ),
        )
    snoop_broadcast = await _drive(
        refill_unit_env,
        model,
        "multi.snoop.sn_opcode1",
        sn_resp_data=dict(
            txnID=0x6D4,
            opcode=1,
            resp=1,
            srcID=0x55,
            dataID=1,
            data=e0,
        ),
    )
    snoop_read0 = await _drive(refill_unit_env, model, "multi.snoop.read0", read=0)
    snoop_read2 = await _drive(refill_unit_env, model, "multi.snoop.read2", read=2)

    refill_unit_env.check_ut(
        "M-SNOOP-GATE-MULTI",
        expected={
            "rn_valid_mask": 3,
            "rn_task_valid": 1,
            "rn_task_bufID": 0,
            "rn_read0_data0": d0,
            "rn_read0_data1": d1,
            "rn_read0_slot0_valid": 0,
            "rn_read0_slot1_valid": 1,
            "rn_read1_data0": d0,
            "rn_read1_data1": d1,
            "sn_valid_mask": 3,
            "sn_task_valid": 1,
            "sn_task_bufID": 0,
            "sn_read0_data0": e0,
            "sn_read0_data1": e1,
            "sn_read0_task_valid": 0,
            "sn_read0_slot0_valid": 0,
            "sn_read0_slot1_valid": 1,
            "sn_read1_data0": 0,
            "sn_read1_data1": 0,
            "sn_read1_slot1_valid": 0,
            "snoop_valid_mask": 7,
            "snoop_task_valid": 0,
            "snoop_read0_data0": e0,
            "snoop_read2_data0": 0,
            "snoop_read2_data1": 0,
        },
        actual={
            "rn_valid_mask": _valid_mask(rn_done),
            "rn_task_valid": rn_done.task_valid,
            "rn_task_bufID": rn_done.task["bufID"],
            "rn_read0_data0": rn_read0.data0,
            "rn_read0_data1": rn_read0.data1,
            "rn_read0_slot0_valid": rn_read0.refill[0].valid,
            "rn_read0_slot1_valid": rn_read0.refill[1].valid,
            "rn_read1_data0": rn_read1.data0,
            "rn_read1_data1": rn_read1.data1,
            "sn_valid_mask": _valid_mask(sn_done),
            "sn_task_valid": sn_done.task_valid,
            "sn_task_bufID": sn_done.task["bufID"],
            "sn_read0_data0": sn_read0.data0,
            "sn_read0_data1": sn_read0.data1,
            "sn_read0_task_valid": sn_read0.task_valid,
            "sn_read0_slot0_valid": sn_read0.refill[0].valid,
            "sn_read0_slot1_valid": sn_read0.refill[1].valid,
            "sn_read1_data0": sn_read1.data0,
            "sn_read1_data1": sn_read1.data1,
            "sn_read1_slot1_valid": sn_read1.refill[1].valid,
            "snoop_valid_mask": _valid_mask(snoop_broadcast),
            "snoop_task_valid": snoop_broadcast.task_valid,
            "snoop_read0_data0": snoop_read0.data0,
            "snoop_read2_data0": snoop_read2.data0,
            "snoop_read2_data1": snoop_read2.data1,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True


@pytest.mark.scenario("S-ISSUE-ELIG")
async def test_scenario_issue_elig(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Eligibility needs valid+w_datRsp, replSnp gating and no prior s_refill."""
    model = refill_unit_reference_model

    await _reset(refill_unit_env, model)
    none_reset = await _drive(refill_unit_env, model, "elig.none.reset_idle", task_ready=0)
    f0 = _alloc_fields(reqID=0x500, set=0x0500, tag=0x05000, replSnp=0)
    none_alloc = await _drive(refill_unit_env, model, "elig.none.alloc", alloc=f0)
    none_beat0 = await _drive(
        refill_unit_env,
        model,
        "elig.none.beat0",
        resp_data=dict(txnID=0x500, opcode=0, resp=1, srcID=0, dataID=1, data=0x500),
    )
    elig_beat1 = await _drive(
        refill_unit_env,
        model,
        "elig.cond.beat1",
        resp_data=dict(txnID=0x500, opcode=0, resp=1, srcID=0, dataID=2, data=0x501),
    )
    handshake = await _drive(refill_unit_env, model, "elig.cond.handshake", task_ready=1)

    refill_unit_env.check_ut(
        "M-ISSUE-ELIG-NONE",
        expected={
            "reset_task_valid": 0,
            "reset_all_bits_zero": True,
            "alloc_task_valid": 0,
            "beat0_task_valid": 0,
            "beat0_all_bits_zero": True,
        },
        actual={
            "reset_task_valid": none_reset.task_valid,
            "reset_all_bits_zero": _all_task_bits_zero(none_reset),
            "alloc_task_valid": none_alloc.task_valid,
            "beat0_task_valid": none_beat0.task_valid,
            "beat0_all_bits_zero": _all_task_bits_zero(none_beat0),
        },
    )
    refill_unit_env.check_ut(
        "M-ISSUE-ELIG-COND",
        expected={
            "task_valid": 1,
            "task": _expected_task(f0, 0),
            "data0": 0x500,
            "data1": 0x501,
        },
        actual={
            "task_valid": elig_beat1.task_valid,
            "task": dict(elig_beat1.task),
            "data0": elig_beat1.data0,
            "data1": elig_beat1.data1,
        },
    )
    refill_unit_env.check_ut(
        "M-ISSUE-ELIG-SREFILL",
        expected={
            "before_handshake_task_valid": 1,
            "after_handshake_task_valid": 0,
            "after_handshake_valid_still": 1,
        },
        actual={
            "before_handshake_task_valid": elig_beat1.task_valid,
            "after_handshake_task_valid": handshake.task_valid,
            "after_handshake_valid_still": handshake.refill[0].valid,
        },
    )
    refill_unit_env.check_ut(
        "M-ISSUE-ELIG-COMB",
        expected={
            "after_alloc": 0,
            "after_beat0": 0,
            "after_beat1": 1,
            "after_handshake": 0,
        },
        actual={
            "after_alloc": none_alloc.task_valid,
            "after_beat0": none_beat0.task_valid,
            "after_beat1": elig_beat1.task_valid,
            "after_handshake": handshake.task_valid,
        },
    )

    await _reset(refill_unit_env, model)
    rf = _alloc_fields(
        reqID=0x501,
        set=0x0501,
        tag=0x05010,
        replSnp=1,
        snpVec_0=1,
        state_w_snpRsp=0,
        chiOpcode=0x22,
    )
    await _drive(refill_unit_env, model, "elig.repl.alloc", alloc=rf)
    await _drive(
        refill_unit_env,
        model,
        "elig.repl.beat0",
        resp_data=dict(txnID=0x501, opcode=0, resp=1, srcID=0, dataID=1, data=0x510),
    )
    blocked = await _drive(
        refill_unit_env,
        model,
        "elig.repl.beat1",
        resp_data=dict(txnID=0x501, opcode=0, resp=1, srcID=0, dataID=2, data=0x511),
    )
    kept = await _drive(
        refill_unit_env,
        model,
        "elig.repl.snoop_keep",
        resp=dict(txnID=0x501, opcode=1, srcID=0x33),
    )
    released = await _drive(
        refill_unit_env,
        model,
        "elig.repl.snoop_clear",
        resp=dict(txnID=0x501, opcode=1, srcID=0),
    )

    await _reset(refill_unit_env, model)
    pf = _alloc_fields(
        reqID=0x502,
        set=0x0502,
        tag=0x05020,
        replSnp=1,
        snpVec_0=0,
        state_w_snpRsp=1,
        chiOpcode=0x22,
    )
    await _drive(refill_unit_env, model, "elig.preset.alloc", alloc=pf)
    await _drive(
        refill_unit_env,
        model,
        "elig.preset.beat0",
        resp_data=dict(txnID=0x502, opcode=0, resp=1, srcID=0, dataID=1, data=0x520),
    )
    preset = await _drive(
        refill_unit_env,
        model,
        "elig.preset.beat1",
        resp_data=dict(txnID=0x502, opcode=0, resp=1, srcID=0, dataID=2, data=0x521),
    )

    refill_unit_env.check_ut(
        "M-ISSUE-ELIG-REPLSNP",
        expected={
            "blocked_task_valid": 0,
            "kept_task_valid": 0,
            "released_task_valid": 1,
            "released_snpVec_0": 0,
            "preset_task_valid": 1,
        },
        actual={
            "blocked_task_valid": blocked.task_valid,
            "kept_task_valid": kept.task_valid,
            "released_task_valid": released.task_valid,
            "released_snpVec_0": released.task["snpVec_0"],
            "preset_task_valid": preset.task_valid,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=False)
    assert report.finished is True


@pytest.mark.scenario("S-ISSUE-ARB-SEQ")
async def test_scenario_issue_arb_seq(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Consecutive issue cycles cover pending/rr masks, arrivals and empty recovery."""
    model = refill_unit_reference_model
    await _reset(refill_unit_env, model)

    fills = []
    fill_snaps = []
    for index in range(3):
        fields = _alloc_fields(
            reqID=0x600 + index,
            set=0x0500 + index,
            tag=0x05000 + index,
        )
        fills.append(fields)
        fill_snaps.append(
            await _drive(refill_unit_env, model, f"arb.fill[{index}].alloc", alloc=fields)
        )
        fill_snaps.append(
            await _drive(
                refill_unit_env,
                model,
                f"arb.fill[{index}].beat0",
                resp_data=dict(
                    txnID=0x600 + index,
                    opcode=0,
                    resp=1,
                    srcID=0,
                    dataID=1,
                    data=(1 << (index + 1)) | (0x600 + index),
                ),
            )
        )
        fill_snaps.append(
            await _drive(
                refill_unit_env,
                model,
                f"arb.fill[{index}].beat1",
                resp_data=dict(
                    txnID=0x600 + index,
                    opcode=0,
                    resp=1,
                    srcID=0,
                    dataID=2,
                    data=(1 << (index + 64)) | (0x610 + index),
                ),
            )
        )

    alloc2, beat0_2, beat1_2 = fill_snaps[6], fill_snaps[7], fill_snaps[8]
    ready1 = await _drive(refill_unit_env, model, "arb.ready[1]", task_ready=1)
    ready2 = await _drive(refill_unit_env, model, "arb.ready[2]", task_ready=1)
    ready3 = await _drive(refill_unit_env, model, "arb.ready[3]", task_ready=1)
    empty1 = await _drive(refill_unit_env, model, "arb.empty[1]", task_ready=0)
    empty2 = await _drive(refill_unit_env, model, "arb.empty[2]", task_ready=0)

    f3 = _alloc_fields(reqID=0x603, set=0x0503, tag=0x05003)
    await _drive(refill_unit_env, model, "arb.fill[3].alloc", alloc=f3)
    await _drive(
        refill_unit_env,
        model,
        "arb.fill[3].beat0",
        resp_data=dict(txnID=0x603, opcode=0, resp=1, srcID=0, dataID=1, data=0x603),
    )
    beat1_3 = await _drive(
        refill_unit_env,
        model,
        "arb.fill[3].beat1",
        resp_data=dict(txnID=0x603, opcode=0, resp=1, srcID=0, dataID=2, data=0x613),
    )
    await _drive(refill_unit_env, model, "arb.ready[4]", task_ready=1)

    f4 = _alloc_fields(reqID=0x604, set=0x0504, tag=0x05004)
    await _drive(refill_unit_env, model, "arb.fill[4].alloc", alloc=f4)
    await _drive(
        refill_unit_env,
        model,
        "arb.fill[4].beat0",
        resp_data=dict(txnID=0x604, opcode=0, resp=1, srcID=0, dataID=1, data=0x604),
    )
    beat1_4 = await _drive(
        refill_unit_env,
        model,
        "arb.fill[4].beat1",
        resp_data=dict(txnID=0x604, opcode=0, resp=1, srcID=0, dataID=2, data=0x614),
    )
    final_ready = await _drive(refill_unit_env, model, "arb.ready[5]", task_ready=1)

    refill_unit_env.check_ut(
        "M-ISSUE-ARB-SELECT",
        expected={
            "slot1_task": _expected_task(fills[1], 1),
            "slot2_task": _expected_task(fills[2], 2),
            "slot0_task": _expected_task(fills[0], 0),
            "slot3_task": _expected_task(f3, 3),
            "slot4_task": _expected_task(f4, 4),
        },
        actual={
            "slot1_task": dict(beat1_2.task),
            "slot2_task": dict(ready1.task),
            "slot0_task": dict(ready2.task),
            "slot3_task": dict(beat1_3.task),
            "slot4_task": dict(beat1_4.task),
        },
    )
    refill_unit_env.check_ut(
        "M-ISSUE-ARB-MASK",
        expected={
            "alloc2_choice": 1,
            "beat0_2_choice": 0,
            "beat1_2_choice": 1,
            "ready1_choice": 2,
            "ready2_choice": 0,
            "ready3_task_valid": 0,
            "empty_task_valid": [0, 0],
        },
        actual={
            "alloc2_choice": alloc2.task["bufID"],
            "beat0_2_choice": beat0_2.task["bufID"],
            "beat1_2_choice": beat1_2.task["bufID"],
            "ready1_choice": ready1.task["bufID"],
            "ready2_choice": ready2.task["bufID"],
            "ready3_task_valid": ready3.task_valid,
            "empty_task_valid": [empty1.task_valid, empty2.task_valid],
        },
    )
    refill_unit_env.check_ut(
        "M-ISSUE-ARB-REFILL",
        expected={
            "empty_task_valid": 0,
            "slot3_task_valid": 1,
            "slot3_choice": 3,
            "slot3_valid": 1,
            "slot4_task_valid": 1,
            "slot4_choice": 4,
            "slot4_valid": 1,
            "final_ready_task_valid": 0,
        },
        actual={
            "empty_task_valid": empty2.task_valid,
            "slot3_task_valid": beat1_3.task_valid,
            "slot3_choice": beat1_3.task["bufID"],
            "slot3_valid": beat1_3.refill[3].valid,
            "slot4_task_valid": beat1_4.task_valid,
            "slot4_choice": beat1_4.task["bufID"],
            "slot4_valid": beat1_4.refill[4].valid,
            "final_ready_task_valid": final_ready.task_valid,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True


@pytest.mark.scenario("S-ISSUE-ARB-READY0")
async def test_scenario_issue_arb_ready0(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Arbiter masks advance under ready=0; multi-buffer selection can change."""
    model = refill_unit_reference_model

    await _reset(refill_unit_env, model)
    for index in range(3):
        fields = _alloc_fields(
            reqID=0x620 + index,
            set=0x0520 + index,
            tag=0x05020 + index,
        )
        await _drive(refill_unit_env, model, f"arb_ready0.multi.alloc[{index}]", alloc=fields)
        await _drive(
            refill_unit_env,
            model,
            f"arb_ready0.multi.beat0[{index}]",
            resp_data=dict(
                txnID=0x620 + index,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=1,
                data=(1 << (index + 1)) | (0x620 + index),
            ),
        )
        last = await _drive(
            refill_unit_env,
            model,
            f"arb_ready0.multi.beat1[{index}]",
            resp_data=dict(
                txnID=0x620 + index,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=2,
                data=(1 << (index + 64)) | (0x630 + index),
            ),
        )
    multi_snaps = [last]
    for step in range(4):
        multi_snaps.append(
            await _drive(
                refill_unit_env, model, f"arb_ready0.multi.idle[{step}]", task_ready=0
            )
        )
    ready_snaps = []
    for step in range(3):
        ready_snaps.append(
            await _drive(
                refill_unit_env, model, f"arb_ready0.multi.ready[{step}]", task_ready=1
            )
        )

    await _reset(refill_unit_env, model)
    single_fields = _alloc_fields(reqID=0x630, set=0x0530, tag=0x05030)
    await _drive(refill_unit_env, model, "arb_ready0.single.alloc", alloc=single_fields)
    await _drive(
        refill_unit_env,
        model,
        "arb_ready0.single.beat0",
        resp_data=dict(txnID=0x630, opcode=0, resp=1, srcID=0, dataID=1, data=0x630),
    )
    single_last = await _drive(
        refill_unit_env,
        model,
        "arb_ready0.single.beat1",
        resp_data=dict(txnID=0x630, opcode=0, resp=1, srcID=0, dataID=2, data=0x640),
    )
    single_snaps = [single_last]
    for step in range(4):
        single_snaps.append(
            await _drive(
                refill_unit_env, model, f"arb_ready0.single.idle[{step}]", task_ready=0
            )
        )

    refill_unit_env.check_ut(
        "M-ISSUE-ARB-READY0",
        expected={
            "multi_selection": [1, 2, 0, 1, 2],
            "multi_valid_masks": [7, 7, 7, 7, 7],
            "ready_control_selection": [0, 1],
            "ready_control_final_task_valid": 0,
            "single_selection": [0, 0, 0, 0, 0],
            "single_valid_masks": [1, 1, 1, 1, 1],
        },
        actual={
            "multi_selection": [snap.task["bufID"] for snap in multi_snaps],
            "multi_valid_masks": [_valid_mask(snap) for snap in multi_snaps],
            "ready_control_selection": [
                ready_snaps[0].task["bufID"],
                ready_snaps[1].task["bufID"],
            ],
            "ready_control_final_task_valid": ready_snaps[2].task_valid,
            "single_selection": [snap.task["bufID"] for snap in single_snaps],
            "single_valid_masks": [_valid_mask(snap) for snap in single_snaps],
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=False)
    assert report.finished is True


@pytest.mark.scenario("S-READ-SELECT-ALL")
async def test_scenario_read_select_all(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Reads select indices 0..15, clear valid, keep fields and expose residual data."""
    model = refill_unit_reference_model
    await _reset(refill_unit_env, model)

    data0 = []
    data1 = []
    expected_rows_after_all = []
    for index in range(16):
        d0 = (1 << (index + 1)) | (0x1000 + index)
        d1 = (1 << (index + 128)) | (0x2000 + index)
        data0.append(d0)
        data1.append(d1)
        fields, _ = await _alloc_and_fill(
            refill_unit_env, model, "read_all.fill", index, 0x700 + index, d0, d1
        )
        expected_rows_after_all.append(
            (0, fields["set"], fields["tag"], fields["reqID"])
        )

    read_snaps = []
    for index in range(16):
        snap = await _drive(refill_unit_env, model, f"read_all.read[{index}]", read=index)
        read_snaps.append(snap)
    after_all = await _drive(refill_unit_env, model, "read_all.after_all", task_ready=0)

    invalid_reads = []
    for index in range(16):
        invalid_reads.append(
            await _drive(refill_unit_env, model, f"read_all.invalid[{index}]", read=index)
        )
    invalid_read = invalid_reads[5]

    new_fields = _alloc_fields(reqID=0x777, set=0x0777, tag=0x07770)
    alloc_read = await _drive(
        refill_unit_env, model, "read_all.samecycle_alloc", alloc=new_fields, read=0
    )
    later = await _drive(refill_unit_env, model, "read_all.samecycle_later", read=0)

    refill_unit_env.check_ut(
        "M-READ-SELECT-ALLIDX",
        expected={
            "read_ids": list(range(16)),
            "data0": data0,
            "data1": data1,
        },
        actual={
            "read_ids": list(range(16)),
            "data0": [snap.data0 for snap in read_snaps],
            "data1": [snap.data1 for snap in read_snaps],
        },
    )
    refill_unit_env.check_ut(
        "M-READ-SELECT-VALID",
        expected={
            "target_valid": [0] * 16,
            "rows_after_all": expected_rows_after_all,
            "rows_hold_after_idle": expected_rows_after_all,
        },
        actual={
            "target_valid": [
                read_snaps[index].refill[index].valid for index in range(16)
            ],
            "rows_after_all": _refill_rows(read_snaps[15]),
            "rows_hold_after_idle": _refill_rows(after_all),
        },
    )
    refill_unit_env.check_ut(
        "M-READ-SELECT-INVALID",
        expected={
            "valid": 0,
            "data0": data0[5],
            "data1": data1[5],
            "samecycle_slot_row": (0, 0x0777, 0x07770, 0x777),
            "samecycle_later_data0": data0[0],
            "samecycle_later_data1": data1[0],
        },
        actual={
            "valid": invalid_read.refill[5].valid,
            "data0": invalid_read.data0,
            "data1": invalid_read.data1,
            "samecycle_slot_row": _refill_rows(alloc_read)[0],
            "samecycle_later_data0": later.data0,
            "samecycle_later_data1": later.data1,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True


@pytest.mark.scenario("S-READ-SELECT-SAMECYCLE")
async def test_scenario_read_select_samecycle(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Same-cycle read wins over alloc/resp; response data stays readable."""
    model = refill_unit_reference_model

    await _reset(refill_unit_env, model)
    a0 = (1 << 255) | 0x0740
    a1 = (1 << 254) | 0x0741
    pre_fields = _alloc_fields(reqID=0x740, set=0x0740, tag=0x07400, chiOpcode=0x22)
    await _drive(refill_unit_env, model, "read_same.preload.alloc", alloc=pre_fields)
    await _drive(
        refill_unit_env,
        model,
        "read_same.preload.beat0",
        resp_data=dict(txnID=0x740, opcode=0, resp=1, srcID=0, dataID=1, data=a0),
    )
    await _drive(
        refill_unit_env,
        model,
        "read_same.preload.beat1",
        resp_data=dict(txnID=0x740, opcode=0, resp=1, srcID=0, dataID=2, data=a1),
    )
    await _drive(refill_unit_env, model, "read_same.preload.read", read=0)
    new_fields = _alloc_fields(reqID=0x741, set=0x0741, tag=0x07410, chiOpcode=0x22)
    both_alloc = await _drive(
        refill_unit_env, model, "read_same.alloc_read", alloc=new_fields, read=0
    )
    later = await _drive(refill_unit_env, model, "read_same.later_read", read=0)

    await _reset(refill_unit_env, model)
    f_rn = _alloc_fields(reqID=0x743, set=0x0743, tag=0x07430, chiOpcode=0x22)
    await _drive(refill_unit_env, model, "read_same.rn.alloc", alloc=f_rn)
    rn_value = (1 << 253) | 0x0743
    both_rn = await _drive(
        refill_unit_env,
        model,
        "read_same.rn.both",
        read=0,
        resp_data=dict(
            txnID=0x743, opcode=0, resp=5, srcID=0, dataID=1, data=rn_value
        ),
    )
    rn_later = await _drive(refill_unit_env, model, "read_same.rn.later", read=0)

    await _reset(refill_unit_env, model)
    f_sn = _alloc_fields(reqID=0x744, set=0x0744, tag=0x07440, chiOpcode=0x22)
    await _drive(refill_unit_env, model, "read_same.sn.alloc", alloc=f_sn)
    p0 = (1 << 252) | 0x0744
    p1 = (1 << 251) | 0x0745
    await _drive(
        refill_unit_env,
        model,
        "read_same.sn.beat0",
        resp_data=dict(txnID=0x744, opcode=0, resp=1, srcID=0, dataID=1, data=p0),
    )
    both_sn = await _drive(
        refill_unit_env,
        model,
        "read_same.sn.both",
        read=0,
        sn_resp_data=dict(
            txnID=0x744, opcode=0, resp=5, srcID=0, dataID=2, data=p1
        ),
    )
    sn_later = await _drive(refill_unit_env, model, "read_same.sn.later", read=0)

    refill_unit_env.check_ut(
        "M-READ-SELECT-SAMECYCLE-ALLOC",
        expected={
            "valid_after": 0,
            "slot_after": (0, 0x0741, 0x07410, 0x741),
            "data0_after": a0,
            "data1_after": a1,
            "later_data0": a0,
            "later_data1": a1,
        },
        actual={
            "valid_after": both_alloc.refill[0].valid,
            "slot_after": _refill_rows(both_alloc)[0],
            "data0_after": both_alloc.data0,
            "data1_after": both_alloc.data1,
            "later_data0": later.data0,
            "later_data1": later.data1,
        },
    )
    refill_unit_env.check_ut(
        "M-READ-SELECT-SAMECYCLE-RESP",
        expected={
            "rn_valid_after": 0,
            "rn_data0_after": rn_value,
            "rn_later_data0": rn_value,
            "sn_valid_after": 0,
            "sn_later_data0": p0,
            "sn_later_data1": p1,
        },
        actual={
            "rn_valid_after": both_rn.refill[0].valid,
            "rn_data0_after": both_rn.data0,
            "rn_later_data0": rn_later.data0,
            "sn_valid_after": both_sn.refill[0].valid,
            "sn_later_data0": sn_later.data0,
            "sn_later_data1": sn_later.data1,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True


@pytest.mark.scenario("S-READ-IDLE")
async def test_scenario_read_idle(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """No-read cycles hold ridReg; output follows target responses and invalid reads."""
    model = refill_unit_reference_model

    reset_obs = await _reset(refill_unit_env, model)
    idle = await _drive(refill_unit_env, model, "read_idle.reset_idle", task_ready=0)
    f0 = _alloc_fields(reqID=0x760, set=0x0760, tag=0x07600, chiOpcode=0x22)
    a0 = (1 << 255) | 0x0760
    a1 = (1 << 254) | 0x0761
    await _drive(refill_unit_env, model, "read_idle.fill.alloc", alloc=f0)
    await _drive(
        refill_unit_env,
        model,
        "read_idle.fill.beat0",
        resp_data=dict(txnID=0x760, opcode=0, resp=1, srcID=0, dataID=1, data=a0),
    )
    await _drive(
        refill_unit_env,
        model,
        "read_idle.fill.beat1",
        resp_data=dict(txnID=0x760, opcode=0, resp=1, srcID=0, dataID=2, data=a1),
    )
    read0 = await _drive(refill_unit_env, model, "read_idle.read[0]", read=0)
    invalid0 = await _drive(refill_unit_env, model, "read_idle.read[0]_invalid", read=0)
    hold0 = await _drive(refill_unit_env, model, "read_idle.hold[0]", task_ready=0)
    hold1 = await _drive(refill_unit_env, model, "read_idle.hold[1]", task_ready=0)

    f1 = _alloc_fields(reqID=0x761, set=0x0761, tag=0x07610, chiOpcode=0x22)
    await _drive(refill_unit_env, model, "read_idle.realloc.alloc", alloc=f1)
    b0 = (1 << 253) | 0x0762
    b1 = (1 << 252) | 0x0763
    resp0 = await _drive(
        refill_unit_env,
        model,
        "read_idle.realloc.beat0",
        resp_data=dict(txnID=0x761, opcode=0, resp=1, srcID=0, dataID=1, data=b0),
    )
    resp1 = await _drive(
        refill_unit_env,
        model,
        "read_idle.realloc.beat1",
        resp_data=dict(txnID=0x761, opcode=0, resp=1, srcID=0, dataID=2, data=b1),
    )

    f2 = _alloc_fields(reqID=0x762, set=0x0762, tag=0x07620, chiOpcode=0x22)
    await _drive(refill_unit_env, model, "read_idle.other.alloc", alloc=f2)
    c0 = (1 << 251) | 0x0764
    c1 = (1 << 250) | 0x0765
    await _drive(
        refill_unit_env,
        model,
        "read_idle.other.beat0",
        resp_data=dict(txnID=0x762, opcode=0, resp=1, srcID=0, dataID=1, data=c0),
    )
    other = await _drive(
        refill_unit_env,
        model,
        "read_idle.other.beat1",
        resp_data=dict(txnID=0x762, opcode=0, resp=1, srcID=0, dataID=2, data=c1),
    )

    refill_unit_env.check_ut(
        "M-READ-IDLE-RESET",
        expected={
            "reset_data0": 0,
            "reset_data1": 0,
            "reset_task_valid": 0,
            "idle_data0": 0,
            "idle_data1": 0,
            "idle_task_valid": 0,
        },
        actual={
            "reset_data0": reset_obs.released.data0,
            "reset_data1": reset_obs.released.data1,
            "reset_task_valid": reset_obs.released.task_valid,
            "idle_data0": idle.data0,
            "idle_data1": idle.data1,
            "idle_task_valid": idle.task_valid,
        },
    )
    refill_unit_env.check_ut(
        "M-READ-IDLE-HOLD",
        expected={
            "read_data0": a0,
            "read_data1": a1,
            "hold_data0": [a0, a0],
            "hold_data1": [a1, a1],
            "other_response_keeps_data0": b0,
            "other_response_keeps_data1": b1,
        },
        actual={
            "read_data0": read0.data0,
            "read_data1": read0.data1,
            "hold_data0": [hold0.data0, hold1.data0],
            "hold_data1": [hold0.data1, hold1.data1],
            "other_response_keeps_data0": other.data0,
            "other_response_keeps_data1": other.data1,
        },
    )
    refill_unit_env.check_ut(
        "M-READ-IDLE-RESP-UPDATE",
        expected={
            "data0_after_beat0": b0,
            "data0_after_beat1": b0,
            "data1_after_beat1": b1,
            "task_valid": 1,
            "bufID": 0,
            "reqID": 0x761,
        },
        actual={
            "data0_after_beat0": resp0.data0,
            "data0_after_beat1": resp1.data0,
            "data1_after_beat1": resp1.data1,
            "task_valid": resp1.task_valid,
            "bufID": resp1.task["bufID"],
            "reqID": resp1.task["reqID"],
        },
    )
    refill_unit_env.check_ut(
        "M-READ-IDLE-INVALID",
        expected={
            "valid_after_read0": 0,
            "residual_data0": a0,
            "residual_data1": a1,
            "valid_after_invalid_read": 0,
        },
        actual={
            "valid_after_read0": read0.refill[0].valid,
            "residual_data0": invalid0.data0,
            "residual_data1": invalid0.data1,
            "valid_after_invalid_read": invalid0.refill[0].valid,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=False)
    assert report.finished is True


@pytest.mark.scenario("S-INFO-FIELDS")
async def test_scenario_info_fields(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """refillInfo mirrors valid and holds set/tag/reqID across release and reuse."""
    model = refill_unit_reference_model
    obs = await _reset(refill_unit_env, model)

    fields_a = _alloc_fields(
        reqID=0x401, set=0x0101, tag=0x10101, chiOpcode=0x22, isWrite=1
    )
    fields_b = _alloc_fields(
        reqID=0x402, set=0x0102, tag=0x10102, chiOpcode=0x22, isWrite=1
    )
    fields_c = _alloc_fields(
        reqID=0x403, set=0x0103, tag=0x10103, chiOpcode=0x22, isWrite=0
    )
    fields_e = _alloc_fields(
        reqID=0x404, set=0x0104, tag=0x10104, chiOpcode=0x22, isWrite=0
    )
    fields_d = _alloc_fields(
        reqID=0x405, set=0x0105, tag=0x10105, chiOpcode=0x22, isWrite=0
    )
    fields_f = _alloc_fields(
        reqID=0x406,
        set=0x0106,
        tag=0x10106,
        chiOpcode=0x21,
        isWrite=0,
        state_w_snpRsp=1,
        snpVec_0=1,
    )

    s_a = await _drive(refill_unit_env, model, "info.alloc_a", alloc=fields_a)
    s_b = await _drive(refill_unit_env, model, "info.alloc_b", alloc=fields_b)
    s_c = await _drive(refill_unit_env, model, "info.alloc_c", alloc=fields_c)
    s_e = await _drive(refill_unit_env, model, "info.alloc_e", alloc=fields_e)
    s_rel = await _drive(
        refill_unit_env,
        model,
        "info.release_b",
        resp_data=dict(
            txnID=fields_b["reqID"], opcode=0, resp=0, srcID=0, dataID=1, data=0x402
        ),
    )
    s_d = await _drive(refill_unit_env, model, "info.alloc_d_reuse", alloc=fields_d)
    s_read = await _drive(refill_unit_env, model, "info.read_c", read=2)
    s_f = await _drive(refill_unit_env, model, "info.alloc_f_reuse", alloc=fields_f)
    s_cancel = await _drive(refill_unit_env, model, "info.cancel_f", task_ready=0)
    s_hold = await _drive(refill_unit_env, model, "info.hold", task_ready=0)

    refill_unit_env.check_ut(
        "M-INFO-FIELDS-MIRROR",
        expected={
            "valid_masks": [0, 1, 3, 7, 15, 13, 15, 11, 15, 11, 11],
            "a_row": (1, 0x0101, 0x10101, 0x401),
            "b_row": (1, 0x0102, 0x10102, 0x402),
            "c_row": (1, 0x0103, 0x10103, 0x403),
            "e_row": (1, 0x0104, 0x10104, 0x404),
        },
        actual={
            "valid_masks": [
                _valid_mask(obs.released),
                _valid_mask(s_a),
                _valid_mask(s_b),
                _valid_mask(s_c),
                _valid_mask(s_e),
                _valid_mask(s_rel),
                _valid_mask(s_d),
                _valid_mask(s_read),
                _valid_mask(s_f),
                _valid_mask(s_cancel),
                _valid_mask(s_hold),
            ],
            "a_row": _refill_rows(s_a)[0],
            "b_row": _refill_rows(s_b)[1],
            "c_row": _refill_rows(s_c)[2],
            "e_row": _refill_rows(s_e)[3],
        },
    )
    refill_unit_env.check_ut(
        "M-INFO-FIELDS-HOLD",
        expected={
            "b_after_release": (0, 0x0102, 0x10102, 0x402),
            "c_after_read": (0, 0x0103, 0x10103, 0x403),
            "f_after_cancel": (0, 0x0106, 0x10106, 0x406),
            "f_after_hold": (0, 0x0106, 0x10106, 0x406),
            "d_row_held": (1, 0x0105, 0x10105, 0x405),
        },
        actual={
            "b_after_release": _refill_rows(s_rel)[1],
            "c_after_read": _refill_rows(s_read)[2],
            "f_after_cancel": _refill_rows(s_cancel)[2],
            "f_after_hold": _refill_rows(s_hold)[2],
            "d_row_held": _refill_rows(s_hold)[1],
        },
    )
    refill_unit_env.check_ut(
        "M-INFO-FIELDS-REUSE",
        expected={
            "slot1_before_reuse": (0, 0x0102, 0x10102, 0x402),
            "slot1_after_d": (1, 0x0105, 0x10105, 0x405),
            "slot2_before_reuse": (0, 0x0103, 0x10103, 0x403),
            "slot2_after_f": (1, 0x0106, 0x10106, 0x406),
            "other_rows_unchanged": [
                (1, 0x0101, 0x10101, 0x401),
                (1, 0x0105, 0x10105, 0x405),
                (1, 0x0104, 0x10104, 0x404),
            ],
        },
        actual={
            "slot1_before_reuse": _refill_rows(s_rel)[1],
            "slot1_after_d": _refill_rows(s_d)[1],
            "slot2_before_reuse": _refill_rows(s_read)[2],
            "slot2_after_f": _refill_rows(s_f)[2],
            "other_rows_unchanged": [
                _refill_rows(s_f)[0],
                _refill_rows(s_f)[1],
                _refill_rows(s_f)[3],
            ],
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True


@pytest.mark.scenario("S-SAME-READ")
async def test_scenario_same_read(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Read priority over same-cycle alloc/response; fields load and data survives."""
    model = refill_unit_reference_model

    await _reset(refill_unit_env, model)
    u0 = (1 << 255) | 0x0780
    u1 = (1 << 254) | 0x0781
    pre_fields = _alloc_fields(reqID=0x780, set=0x0780, tag=0x07800, chiOpcode=0x22)
    await _drive(refill_unit_env, model, "same_read.preload.alloc", alloc=pre_fields)
    await _drive(
        refill_unit_env,
        model,
        "same_read.preload.beat0",
        resp_data=dict(txnID=0x780, opcode=0, resp=1, srcID=0, dataID=1, data=u0),
    )
    await _drive(
        refill_unit_env,
        model,
        "same_read.preload.beat1",
        resp_data=dict(txnID=0x780, opcode=0, resp=1, srcID=0, dataID=2, data=u1),
    )
    await _drive(refill_unit_env, model, "same_read.preload.read", read=0)
    c_fields = _alloc_fields(reqID=0x781, set=0x0781, tag=0x07810, chiOpcode=0x22)
    both_alloc = await _drive(
        refill_unit_env, model, "same_read.alloc_read", alloc=c_fields, read=0
    )
    later = await _drive(refill_unit_env, model, "same_read.later_read", read=0)

    x_fields = _alloc_fields(reqID=0x782, set=0x0782, tag=0x07820, chiOpcode=0x22)
    await _drive(refill_unit_env, model, "same_read.valid.alloc", alloc=x_fields)
    await _drive(
        refill_unit_env,
        model,
        "same_read.valid.beat0",
        resp_data=dict(txnID=0x782, opcode=0, resp=1, srcID=0, dataID=1, data=0x782),
    )
    await _drive(
        refill_unit_env,
        model,
        "same_read.valid.beat1",
        resp_data=dict(txnID=0x782, opcode=0, resp=1, srcID=0, dataID=2, data=0x783),
    )
    y_fields = _alloc_fields(reqID=0x783, set=0x0783, tag=0x07830, chiOpcode=0x22)
    read_valid_plus_alloc = await _drive(
        refill_unit_env, model, "same_read.valid.read_alloc", alloc=y_fields, read=0
    )

    await _reset(refill_unit_env, model)
    f_rn = _alloc_fields(reqID=0x785, set=0x0785, tag=0x07850, chiOpcode=0x22)
    await _drive(refill_unit_env, model, "same_read.rn.alloc", alloc=f_rn)
    w0 = (1 << 253) | 0x0785
    both_rn = await _drive(
        refill_unit_env,
        model,
        "same_read.rn.both",
        read=0,
        resp_data=dict(
            txnID=0x785, opcode=0, resp=5, srcID=0, dataID=1, data=w0
        ),
    )
    rn_later = await _drive(refill_unit_env, model, "same_read.rn.later", read=0)

    await _reset(refill_unit_env, model)
    f_sn = _alloc_fields(reqID=0x786, set=0x0786, tag=0x07860, chiOpcode=0x22)
    await _drive(refill_unit_env, model, "same_read.sn.alloc", alloc=f_sn)
    p0 = (1 << 252) | 0x0786
    p1 = (1 << 251) | 0x0787
    await _drive(
        refill_unit_env,
        model,
        "same_read.sn.beat0",
        resp_data=dict(txnID=0x786, opcode=0, resp=1, srcID=0, dataID=1, data=p0),
    )
    both_sn = await _drive(
        refill_unit_env,
        model,
        "same_read.sn.both",
        read=0,
        sn_resp_data=dict(
            txnID=0x786, opcode=0, resp=5, srcID=0, dataID=2, data=p1
        ),
    )
    sn_later = await _drive(refill_unit_env, model, "same_read.sn.later", read=0)

    await _reset(refill_unit_env, model)
    f_bypass = _alloc_fields(
        reqID=0x788, set=0x0788, tag=0x07880, chiOpcode=0x22
    )
    await _drive(refill_unit_env, model, "same_read.bypass.alloc", alloc=f_bypass)
    bp0 = (1 << 250) | 0x0788
    both_bypass = await _drive(
        refill_unit_env,
        model,
        "same_read.bypass.both",
        read=0,
        bypass={"ch0": {"txnID": 0x788, "data": bp0}},
    )
    bypass_later = await _drive(refill_unit_env, model, "same_read.bypass.later", read=0)

    refill_unit_env.check_ut(
        "M-SAME-READ-ALLOC",
        expected={
            "same_index_valid": 0,
            "same_index_row": (0, 0x0781, 0x07810, 0x781),
            "same_index_data0": u0,
            "same_index_data1": u1,
            "later_read_data0": u0,
            "later_read_data1": u1,
            "read_valid_slot0_valid": 0,
            "read_valid_slot1_valid": 1,
            "read_valid_slot1_row": (1, 0x0783, 0x07830, 0x783),
        },
        actual={
            "same_index_valid": both_alloc.refill[0].valid,
            "same_index_row": _refill_rows(both_alloc)[0],
            "same_index_data0": both_alloc.data0,
            "same_index_data1": both_alloc.data1,
            "later_read_data0": later.data0,
            "later_read_data1": later.data1,
            "read_valid_slot0_valid": read_valid_plus_alloc.refill[0].valid,
            "read_valid_slot1_valid": read_valid_plus_alloc.refill[1].valid,
            "read_valid_slot1_row": _refill_rows(read_valid_plus_alloc)[1],
        },
    )
    refill_unit_env.check_ut(
        "M-SAME-READ-RESP",
        expected={
            "rn_valid_after": 0,
            "rn_data0_after": w0,
            "rn_later_data0": w0,
            "sn_valid_after": 0,
            "sn_later_data0": p0,
            "sn_later_data1": p1,
            "bypass_valid_after": 0,
            "bypass_data0_after": bp0,
            "bypass_later_data0": bp0,
        },
        actual={
            "rn_valid_after": both_rn.refill[0].valid,
            "rn_data0_after": both_rn.data0,
            "rn_later_data0": rn_later.data0,
            "sn_valid_after": both_sn.refill[0].valid,
            "sn_later_data0": sn_later.data0,
            "sn_later_data1": sn_later.data1,
            "bypass_valid_after": both_bypass.refill[0].valid,
            "bypass_data0_after": both_bypass.data0,
            "bypass_later_data0": bypass_later.data0,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True


@pytest.mark.api
@pytest.mark.scenario("S-SAME-RESP")
async def test_scenario_same_resp(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Same-cycle priority/beat mask, snoop blocking and cancel+response."""
    model = refill_unit_reference_model

    async def prio_case(label, req_id, rn_active, sn_active):
        await _reset(refill_unit_env, model)
        fields = _alloc_fields(
            reqID=req_id,
            set=req_id,
            tag=req_id << 4,
            chiOpcode=0x22,
            snpVec_0=1,
            state_w_snpRsp=0,
            replSnp=0,
            isWrite=0,
        )
        await _drive(refill_unit_env, model, f"{label}.alloc", alloc=fields)
        p0 = (1 << 255) | 0x0700 | (req_id & 0xFF)
        await _drive(
            refill_unit_env,
            model,
            f"{label}.preload",
            resp_data=dict(
                txnID=req_id,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=1,
                data=p0,
            ),
        )
        r1 = (1 << 254) | 0x0710 | (req_id & 0xFF)
        s1 = (1 << 254) | 0x0720 | (req_id & 0xFF)
        kwargs = dict(
            bypass={
                "ch0": {"txnID": req_id, "data": 0x0B00 | (req_id & 0xFF)},
                "ch1": {"txnID": req_id, "data": 0x0B01 | (req_id & 0xFF)},
            }
        )
        if rn_active:
            kwargs["resp_data"] = dict(
                txnID=req_id,
                opcode=0,
                resp=5,
                srcID=0,
                dataID=2,
                data=r1,
            )
        if sn_active:
            kwargs["sn_resp_data"] = dict(
                txnID=req_id,
                opcode=0,
                resp=6,
                srcID=0,
                dataID=2,
                data=s1,
            )
        concurrent = await _drive(refill_unit_env, model, f"{label}.concurrent", **kwargs)
        read_back = await _drive(refill_unit_env, model, f"{label}.read", read=0)
        return concurrent, read_back, p0, r1, s1

    all_case = await prio_case("prio.all", 0x700, True, True)
    rnbyp_case = await prio_case("prio.rnbyp", 0x701, True, False)
    snbyp_case = await prio_case("prio.snbyp", 0x702, False, True)

    refill_unit_env.check_ut(
        "M-SAME-RESP-PRIO",
        expected={
            "all_task_valid": 1,
            "all_resp": 5,
            "all_data0": all_case[2],
            "all_data1": all_case[3],
            "all_read_data0": all_case[2],
            "all_read_data1": all_case[3],
            "rnbyp_task_valid": 1,
            "rnbyp_resp": 5,
            "rnbyp_data0": rnbyp_case[2],
            "rnbyp_data1": rnbyp_case[3],
            "snbyp_task_valid": 1,
            "snbyp_resp": 6,
            "snbyp_data0": snbyp_case[2],
            "snbyp_data1": snbyp_case[4],
            "snbyp_read_data0": snbyp_case[2],
            "snbyp_read_data1": snbyp_case[4],
        },
        actual={
            "all_task_valid": all_case[0].task_valid,
            "all_resp": all_case[0].task["resp"],
            "all_data0": all_case[0].data0,
            "all_data1": all_case[0].data1,
            "all_read_data0": all_case[1].data0,
            "all_read_data1": all_case[1].data1,
            "rnbyp_task_valid": rnbyp_case[0].task_valid,
            "rnbyp_resp": rnbyp_case[0].task["resp"],
            "rnbyp_data0": rnbyp_case[0].data0,
            "rnbyp_data1": rnbyp_case[0].data1,
            "snbyp_task_valid": snbyp_case[0].task_valid,
            "snbyp_resp": snbyp_case[0].task["resp"],
            "snbyp_data0": snbyp_case[0].data0,
            "snbyp_data1": snbyp_case[0].data1,
            "snbyp_read_data0": snbyp_case[1].data0,
            "snbyp_read_data1": snbyp_case[1].data1,
        },
    )

    async def snoop_case(label, req_id, rn_txn, sn_active):
        await _reset(refill_unit_env, model)
        fields = _alloc_fields(
            reqID=req_id,
            set=req_id,
            tag=req_id << 4,
            chiOpcode=0x22,
            snpVec_0=1,
            state_w_snpRsp=0,
            replSnp=0,
            isWrite=0,
        )
        await _drive(refill_unit_env, model, f"{label}.alloc", alloc=fields)
        p0 = (1 << 255) | 0x0740 | (req_id & 0xFF)
        await _drive(
            refill_unit_env,
            model,
            f"{label}.preload",
            resp_data=dict(
                txnID=req_id,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=1,
                data=p0,
            ),
        )
        r1 = (1 << 254) | 0x0750 | (req_id & 0xFF)
        s1 = (1 << 254) | 0x0760 | (req_id & 0xFF)
        kwargs = dict(
            resp_data=dict(
                txnID=rn_txn,
                opcode=0,
                resp=5,
                srcID=0,
                dataID=2,
                data=r1,
            )
        )
        if sn_active:
            kwargs["sn_resp_data"] = dict(
                txnID=req_id,
                opcode=1,
                resp=6,
                srcID=0,
                dataID=2,
                data=s1,
            )
        concurrent = await _drive(refill_unit_env, model, f"{label}.concurrent", **kwargs)
        read_back = await _drive(refill_unit_env, model, f"{label}.read", read=0)
        return concurrent, read_back, p0, r1, s1

    blocked = await snoop_case("same_snoop.blocked", 0x710, 0x710, True)
    unblocked = await snoop_case("same_snoop.unblocked", 0x711, 0x811, True)

    refill_unit_env.check_ut(
        "M-SAME-SNOOP-BLOCK",
        expected={
            "blocked_task_valid": 1,
            "blocked_resp": 5,
            "blocked_snp": 1,
            "blocked_data0": blocked[2],
            "blocked_data1": blocked[3],
            "blocked_read_data0": blocked[2],
            "blocked_read_data1": blocked[3],
            "unblocked_task_valid": 1,
            "unblocked_resp": 6,
            "unblocked_snp": 0,
            "unblocked_data0": unblocked[2],
            "unblocked_data1": unblocked[4],
            "unblocked_read_data0": unblocked[2],
            "unblocked_read_data1": unblocked[4],
        },
        actual={
            "blocked_task_valid": blocked[0].task_valid,
            "blocked_resp": blocked[0].task["resp"],
            "blocked_snp": blocked[0].task["snpVec_0"],
            "blocked_data0": blocked[0].data0,
            "blocked_data1": blocked[0].data1,
            "blocked_read_data0": blocked[1].data0,
            "blocked_read_data1": blocked[1].data1,
            "unblocked_task_valid": unblocked[0].task_valid,
            "unblocked_resp": unblocked[0].task["resp"],
            "unblocked_snp": unblocked[0].task["snpVec_0"],
            "unblocked_data0": unblocked[0].data0,
            "unblocked_data1": unblocked[0].data1,
            "unblocked_read_data0": unblocked[1].data0,
            "unblocked_read_data1": unblocked[1].data1,
        },
    )

    await _reset(refill_unit_env, model)
    cancel_fields = _alloc_fields(
        reqID=0x720,
        set=0x0720,
        tag=0x07200,
        chiOpcode=0x21,
        snpVec_0=0,
        state_w_snpRsp=1,
        replSnp=0,
        isWrite=0,
    )
    await _drive(refill_unit_env, model, "cancel_resp.alloc", alloc=cancel_fields)
    c0 = (1 << 255) | 0x0720
    concurrent = await _drive(
        refill_unit_env,
        model,
        "cancel_resp.concurrent",
        resp_data=dict(
            txnID=0x720,
            opcode=0,
            resp=5,
            srcID=0,
            dataID=1,
            data=c0,
        ),
    )
    read_back = await _drive(refill_unit_env, model, "cancel_resp.read", read=0)

    refill_unit_env.check_ut(
        "M-SAME-CANCEL-RESP",
        expected={
            "concurrent_valid": 0,
            "concurrent_task_valid": 0,
            "read_valid": 0,
            "read_data0": c0,
            "read_data1": 0,
            "read_task_valid": 0,
        },
        actual={
            "concurrent_valid": concurrent.refill[0].valid,
            "concurrent_task_valid": concurrent.task_valid,
            "read_valid": read_back.refill[0].valid,
            "read_data0": read_back.data0,
            "read_data1": read_back.data1,
            "read_task_valid": read_back.task_valid,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True


@pytest.mark.scenario("S-HOLD-IDLE")
async def test_scenario_hold_idle(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Quiet cycles hold non-cancel buffers; an autonomous cancel clears only valid."""
    model = refill_unit_reference_model

    await _reset(refill_unit_env, model)
    p0 = (1 << 255) | 0x0790
    p1 = (1 << 254) | 0x0791
    pre = _alloc_fields(reqID=0x790, set=0x0790, tag=0x07900, chiOpcode=0x22)
    await _drive(refill_unit_env, model, "hold_idle.preload.alloc", alloc=pre)
    await _drive(
        refill_unit_env,
        model,
        "hold_idle.preload.beat0",
        resp_data=dict(txnID=0x790, opcode=0, resp=1, srcID=0, dataID=1, data=p0),
    )
    await _drive(
        refill_unit_env,
        model,
        "hold_idle.preload.beat1",
        resp_data=dict(txnID=0x790, opcode=0, resp=1, srcID=0, dataID=2, data=p1),
    )
    await _drive(refill_unit_env, model, "hold_idle.preload.read", read=0)
    f_h0 = _alloc_fields(
        reqID=0x791,
        set=0x0791,
        tag=0x07910,
        chiOpcode=0x22,
        isWrite=0,
        state_w_snpRsp=0,
        snpVec_0=0,
    )
    await _drive(refill_unit_env, model, "hold_idle.alloc_slot0", alloc=f_h0)
    f_h1 = _alloc_fields(
        reqID=0x792,
        set=0x0792,
        tag=0x07920,
        chiOpcode=0x21,
        isWrite=1,
        state_w_snpRsp=1,
        snpVec_0=1,
    )
    await _drive(refill_unit_env, model, "hold_idle.alloc_slot1", alloc=f_h1)
    f_h2 = _alloc_fields(reqID=0x793, set=0x0793, tag=0x07930, chiOpcode=0x22)
    await _drive(refill_unit_env, model, "hold_idle.alloc_slot2", alloc=f_h2)
    await _drive(
        refill_unit_env,
        model,
        "hold_idle.fill_slot2.beat0",
        resp_data=dict(txnID=0x793, opcode=0, resp=1, srcID=0, dataID=1, data=0x793),
    )
    before = await _drive(
        refill_unit_env,
        model,
        "hold_idle.fill_slot2.beat1",
        resp_data=dict(txnID=0x793, opcode=0, resp=1, srcID=0, dataID=2, data=0x7A3),
    )
    quiet1 = await _drive(refill_unit_env, model, "hold_idle.quiet[1]", task_ready=0)
    quiet2 = await _drive(refill_unit_env, model, "hold_idle.quiet[2]", task_ready=0)

    refill_unit_env.check_ut(
        "M-HOLD-IDLE",
        expected={
            "rows_after_quiet1": _refill_rows(before),
            "rows_after_quiet2": _refill_rows(before),
            "task_valid_after": before.task_valid,
            "task_after_quiet1": dict(before.task),
            "task_after_quiet2": dict(before.task),
            "data0_after": p0,
            "data1_after": p1,
        },
        actual={
            "rows_after_quiet1": _refill_rows(quiet1),
            "rows_after_quiet2": _refill_rows(quiet2),
            "task_valid_after": quiet2.task_valid,
            "task_after_quiet1": dict(quiet1.task),
            "task_after_quiet2": dict(quiet2.task),
            "data0_after": quiet2.data0,
            "data1_after": quiet2.data1,
        },
    )

    await _reset(refill_unit_env, model)
    q0 = (1 << 253) | 0x0794
    q1 = (1 << 252) | 0x0795
    pre_c = _alloc_fields(reqID=0x794, set=0x0794, tag=0x07940, chiOpcode=0x22)
    await _drive(refill_unit_env, model, "hold_cancel.preload.alloc", alloc=pre_c)
    await _drive(
        refill_unit_env,
        model,
        "hold_cancel.preload.beat0",
        resp_data=dict(txnID=0x794, opcode=0, resp=1, srcID=0, dataID=1, data=q0),
    )
    await _drive(
        refill_unit_env,
        model,
        "hold_cancel.preload.beat1",
        resp_data=dict(txnID=0x794, opcode=0, resp=1, srcID=0, dataID=2, data=q1),
    )
    await _drive(refill_unit_env, model, "hold_cancel.preload.read", read=0)
    f_cancel = _alloc_fields(
        reqID=0x795,
        set=0x0795,
        tag=0x07950,
        chiOpcode=0x21,
        isWrite=0,
        state_w_snpRsp=1,
        snpVec_0=1,
    )
    after_alloc = await _drive(
        refill_unit_env, model, "hold_cancel.alloc", alloc=f_cancel
    )
    cancel_edge = await _drive(refill_unit_env, model, "hold_cancel.edge", task_ready=0)
    hold_after = await _drive(refill_unit_env, model, "hold_cancel.hold", task_ready=0)

    refill_unit_env.check_ut(
        "M-HOLD-CANCEL",
        expected={
            "valid_after_alloc": 1,
            "valid_after_one_edge": 0,
            "valid_after_second_edge": 0,
            "slot_after": (0, 0x0795, 0x07950, 0x795),
            "data0_after": q0,
            "data1_after": q1,
            "task_valid_after": 0,
        },
        actual={
            "valid_after_alloc": after_alloc.refill[0].valid,
            "valid_after_one_edge": cancel_edge.refill[0].valid,
            "valid_after_second_edge": hold_after.refill[0].valid,
            "slot_after": _refill_rows(hold_after)[0],
            "data0_after": hold_after.data0,
            "data1_after": hold_after.data1,
            "task_valid_after": hold_after.task_valid,
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True


@pytest.mark.scenario("S-HOLD-READY0")
async def test_scenario_hold_ready0(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """ready=0 advances multi-buffer selection but a single eligible buffer holds."""
    model = refill_unit_reference_model

    await _reset(refill_unit_env, model)
    for index in range(3):
        fields = _alloc_fields(
            reqID=0x7A0 + index,
            set=0x07A0 + index,
            tag=0x07A00 + index,
        )
        await _drive(refill_unit_env, model, f"hold_ready0.multi.alloc[{index}]", alloc=fields)
        await _drive(
            refill_unit_env,
            model,
            f"hold_ready0.multi.beat0[{index}]",
            resp_data=dict(
                txnID=0x7A0 + index,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=1,
                data=(1 << (index + 1)) | (0x7A0 + index),
            ),
        )
        last = await _drive(
            refill_unit_env,
            model,
            f"hold_ready0.multi.beat1[{index}]",
            resp_data=dict(
                txnID=0x7A0 + index,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=2,
                data=(1 << (index + 64)) | (0x7B0 + index),
            ),
        )
    multi_snaps = [last]
    for step in range(4):
        multi_snaps.append(
            await _drive(
                refill_unit_env, model, f"hold_ready0.multi.idle[{step}]", task_ready=0
            )
        )

    await _reset(refill_unit_env, model)
    single_fields = _alloc_fields(reqID=0x7B0, set=0x07B0, tag=0x07B00)
    await _drive(refill_unit_env, model, "hold_ready0.single.alloc", alloc=single_fields)
    await _drive(
        refill_unit_env,
        model,
        "hold_ready0.single.beat0",
        resp_data=dict(txnID=0x7B0, opcode=0, resp=1, srcID=0, dataID=1, data=0x7B0),
    )
    single_last = await _drive(
        refill_unit_env,
        model,
        "hold_ready0.single.beat1",
        resp_data=dict(txnID=0x7B0, opcode=0, resp=1, srcID=0, dataID=2, data=0x7C0),
    )
    single_snaps = [single_last]
    for step in range(4):
        single_snaps.append(
            await _drive(
                refill_unit_env, model, f"hold_ready0.single.idle[{step}]", task_ready=0
            )
        )

    refill_unit_env.check_ut(
        "M-HOLD-READY0-MULTI",
        expected={
            "selection": [1, 2, 0, 1, 2],
            "valid_masks": [7, 7, 7, 7, 7],
            "rows_stable": True,
        },
        actual={
            "selection": [snap.task["bufID"] for snap in multi_snaps],
            "valid_masks": [_valid_mask(snap) for snap in multi_snaps],
            "rows_stable": all(
                _refill_rows(snap) == _refill_rows(multi_snaps[0])
                for snap in multi_snaps
            ),
        },
    )
    refill_unit_env.check_ut(
        "M-HOLD-READY0-SINGLE",
        expected={
            "selection": [0, 0, 0, 0, 0],
            "valid_masks": [1, 1, 1, 1, 1],
            "rows_stable": True,
            "task_stable": True,
            "task_valid": [1, 1, 1, 1, 1],
        },
        actual={
            "selection": [snap.task["bufID"] for snap in single_snaps],
            "valid_masks": [_valid_mask(snap) for snap in single_snaps],
            "rows_stable": all(
                _refill_rows(snap) == _refill_rows(single_snaps[0])
                for snap in single_snaps
            ),
            "task_stable": all(
                dict(snap.task) == dict(single_snaps[0].task)
                for snap in single_snaps
            ),
            "task_valid": [snap.task_valid for snap in single_snaps],
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=False)
    assert report.finished is True


def _random_data_response(rng, buf):
    missing_beats = []
    if not buf.beat0:
        missing_beats.append(0)
    if not buf.beat1:
        missing_beats.append(1)
    beat = rng.choice(missing_beats)
    src_id = 0 if rng.randrange(4) == 0 else rng.randrange(1, 1 << 11)
    return dict(
        txnID=buf.task["reqID"],
        opcode=rng.randrange(2),
        resp=rng.randrange(1 << 3),
        srcID=src_id,
        dataID=(beat << 1) | rng.randrange(2),
        data=rng.getrandbits(256),
    )


@pytest.mark.random
@pytest.mark.scenario("S-DATA-RN")
async def test_random_data_rn_multi_slot_histories(
    refill_unit_env, refill_unit_reference_model, request
):
    """Seed 1 explores legal rn response histories across multiple live slots."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = random.Random(seed)
    model = refill_unit_reference_model
    await _reset(refill_unit_env, model)

    next_req_id = 0x100
    for index in range(8):
        fields = _random_alloc_fields(
            rng,
            next_req_id,
            stash=bool(index & 1),
            is_write=index & 1,
        )
        next_req_id += 1
        await _drive(
            refill_unit_env,
            model,
            f"random_rn.alloc[{index}]",
            alloc=fields,
            task_ready=0,
        )

    seen_opcodes = set()
    seen_resps = set()
    seen_data_ids = set()
    seen_is_writes = set()
    seen_stashes = set()

    # Deterministic warm-up guarantees all declared RN response domains appear;
    # the following seeded phase varies their ordering, slots and interactions.
    for index in range(8):
        buf = model.buffers[index]
        payload = dict(
            txnID=next_req_id - 8 + index,
            opcode=index & 1,
            resp=index & 7,
            srcID=0 if index % 3 == 0 else 1 + index,
            dataID=index & 3,
            data=rng.getrandbits(256),
        )
        seen_opcodes.add(payload["opcode"])
        seen_resps.add(payload["resp"])
        seen_data_ids.add(payload["dataID"])
        seen_is_writes.add(buf.isWrite)
        seen_stashes.add(buf.task["chiOpcode"] == 0x22)
        await _drive(
            refill_unit_env,
            model,
            f"random_rn.warmup[{index}]",
            resp_data=payload,
            task_ready=0,
        )

    for step in range(80):
        valid_indices = [
            index for index, buf in enumerate(model.buffers) if buf.valid
        ]
        in_progress = [
            index
            for index in valid_indices
            if not model.buffers[index].state_w_datRsp
        ]
        invalid_indices = [
            index for index, buf in enumerate(model.buffers) if not buf.valid
        ]
        roll = rng.randrange(100)
        task_ready = rng.randrange(2)

        if roll < 55 and in_progress:
            index = rng.choice(in_progress)
            buf = model.buffers[index]
            payload = _random_data_response(rng, buf)
            seen_opcodes.add(payload["opcode"])
            seen_resps.add(payload["resp"])
            seen_data_ids.add(payload["dataID"])
            seen_is_writes.add(buf.isWrite)
            seen_stashes.add(buf.task["chiOpcode"] == 0x22)
            await _drive(
                refill_unit_env,
                model,
                f"random_rn.resp[{step}]",
                resp_data=payload,
                task_ready=task_ready,
            )
        elif roll < 75 and valid_indices:
            index = rng.choice(valid_indices)
            await _drive(
                refill_unit_env,
                model,
                f"random_rn.read[{step}]",
                read=index,
                task_ready=task_ready,
            )
        elif roll < 90 and invalid_indices:
            fields = _random_alloc_fields(
                rng,
                next_req_id,
                stash=bool(next_req_id & 1),
            )
            next_req_id += 1
            await _drive(
                refill_unit_env,
                model,
                f"random_rn.realloc[{step}]",
                alloc=fields,
                task_ready=task_ready,
            )
        else:
            await _drive(
                refill_unit_env,
                model,
                f"random_rn.idle[{step}]",
                task_ready=task_ready,
            )

    assert seen_opcodes == {0, 1}
    assert seen_resps == set(range(8))
    assert seen_data_ids == {0, 1, 2, 3}
    assert seen_is_writes == {0, 1}
    assert seen_stashes == {False, True}

    for index in range(16):
        await _drive(
            refill_unit_env,
            model,
            f"random_rn.clear[{index}]",
            read=index,
            task_ready=0,
        )
    await _drive(refill_unit_env, model, "random_rn.drain", task_ready=0)
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE-ARB-SEQ")
async def test_random_issue_arb_history(refill_unit_env, refill_unit_reference_model, request):
    """Seed 1 explores legal arbitration arrivals, grants and reallocations."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = random.Random(seed)
    model = refill_unit_reference_model
    await _reset(refill_unit_env, model)

    next_req_id = 0x500
    for index in range(8):
        fields = _random_alloc_fields(
            rng,
            next_req_id,
            stash=bool(index & 1),
            is_write=0,
        )
        await _drive(
            refill_unit_env,
            model,
            f"random_arb.alloc[{index}]",
            alloc=fields,
            task_ready=0,
        )
        for beat in range(2):
            payload = dict(
                txnID=next_req_id,
                opcode=0,
                resp=1,
                srcID=0,
                dataID=(beat << 1) | rng.randrange(2),
                data=rng.getrandbits(256),
            )
            await _drive(
                refill_unit_env,
                model,
                f"random_arb.fill[{index}].beat[{beat}]",
                resp_data=payload,
                task_ready=0,
            )
        next_req_id += 1

    assert model.eligible_mask().bit_count() == 8
    await _drive(refill_unit_env, model, "random_arb.multi_ready0", task_ready=0)
    assert model.eligible_mask().bit_count() == 8
    await _drive(refill_unit_env, model, "random_arb.multi_ready1", task_ready=1)

    realloc_slot = rng.choice(
        [index for index, buf in enumerate(model.buffers) if buf.valid]
    )
    await _drive(
        refill_unit_env,
        model,
        "random_arb.force_read",
        read=realloc_slot,
        task_ready=0,
    )
    fields = _random_alloc_fields(
        rng,
        next_req_id,
        stash=True,
        is_write=0,
    )
    await _drive(
        refill_unit_env,
        model,
        "random_arb.force_alloc",
        alloc=fields,
        task_ready=0,
    )
    for beat in range(2):
        payload = dict(
            txnID=next_req_id,
            opcode=0,
            resp=1,
            srcID=0,
            dataID=(beat << 1) | rng.randrange(2),
            data=rng.getrandbits(256),
        )
        await _drive(
            refill_unit_env,
            model,
            f"random_arb.force_arrival.beat[{beat}]",
            resp_data=payload,
            task_ready=0,
        )
    next_req_id += 1

    for step in range(96):
        valid_indices = [
            index for index, buf in enumerate(model.buffers) if buf.valid
        ]
        incomplete = [
            index
            for index in valid_indices
            if not model.buffers[index].state_w_datRsp
        ]
        invalid_indices = [
            index for index, buf in enumerate(model.buffers) if not buf.valid
        ]
        roll = rng.randrange(100)
        task_ready = rng.randrange(2)

        if roll < 45:
            await _drive(
                refill_unit_env,
                model,
                f"random_arb.issue[{step}]",
                task_ready=task_ready,
            )
        elif roll < 65 and incomplete:
            index = rng.choice(incomplete)
            buf = model.buffers[index]
            missing_beats = []
            if not buf.beat0:
                missing_beats.append(0)
            if not buf.beat1:
                missing_beats.append(1)
            beat = rng.choice(missing_beats)
            payload = dict(
                txnID=buf.task["reqID"],
                opcode=0,
                resp=1,
                srcID=0,
                dataID=(beat << 1) | rng.randrange(2),
                data=rng.getrandbits(256),
            )
            await _drive(
                refill_unit_env,
                model,
                f"random_arb.arrival[{step}]",
                resp_data=payload,
                task_ready=task_ready,
            )
        elif roll < 82 and invalid_indices:
            fields = _random_alloc_fields(
                rng,
                next_req_id,
                stash=bool(next_req_id & 1),
                is_write=0,
            )
            next_req_id += 1
            await _drive(
                refill_unit_env,
                model,
                f"random_arb.realloc[{step}]",
                alloc=fields,
                task_ready=task_ready,
            )
        elif roll < 95 and valid_indices:
            index = rng.choice(valid_indices)
            await _drive(
                refill_unit_env,
                model,
                f"random_arb.read[{step}]",
                read=index,
                task_ready=task_ready,
            )
        else:
            await _drive(
                refill_unit_env,
                model,
                f"random_arb.idle[{step}]",
                task_ready=task_ready,
            )

    for index in range(16):
        await _drive(
            refill_unit_env,
            model,
            f"random_arb.clear[{index}]",
            read=index,
            task_ready=0,
        )
    await _drive(refill_unit_env, model, "random_arb.drain", task_ready=0)
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-DATA-RN")
async def test_coverage_all_slot_datapaths_and_bit_patterns(refill_unit_env, refill_unit_reference_model):
    """Exercise every physical slot's data and snoop paths with both bit values."""
    model = refill_unit_reference_model
    await _reset(refill_unit_env, model)

    req_base = 0x800
    all_ones = (1 << 256) - 1
    alternating_0 = int.from_bytes(b"\xa5" * 32, "little")
    alternating_1 = int.from_bytes(b"\x5a" * 32, "little")

    # Fill every physical slot with field and data bits that differ from reset.
    for index in range(16):
        req_id = req_base + index
        fields = _alloc_fields(
            set=0x1FFF,
            bank=0x3,
            tag=0x7FFFFFF,
            off=0x3F,
            size=0x7,
            bufID=0xF,
            reqID=req_id,
            replSnp=1,
            snpVec_0=1,
            tgtID=0x7FF,
            srcID=0x7FF,
            txnID=0xFFF,
            dbID=0xFFF,
            fwdNID=0x7FF,
            fwdTxnID=0xFFF,
            chiOpcode=0x22,
            resp=0x7,
            fwdState=0x7,
            pCrdType=0xF,
            retToSrc=1,
            doNotGoToSD=1,
            expCompAck=1,
            allowRetry=1,
            order=0x3,
            memAttr_allocate=1,
            memAttr_cacheable=1,
            memAttr_device=1,
            memAttr_ewa=1,
            snpAttr=1,
            state_w_snpRsp=0,
            isWrite=0,
        )
        await _drive(
            refill_unit_env,
            model,
            f"all_slots.alloc[{index}]",
            alloc=fields,
            task_ready=0,
        )

    # Hit both rn beat selections, both snoop-data beat selections, both bypass
    # channels, and the simultaneous rn+resp snoop path on every slot.
    for index in range(16):
        req_id = req_base + index
        await _drive(
            refill_unit_env,
            model,
            f"all_slots.rn_combined[{index}]",
            resp_data=dict(
                txnID=req_id,
                opcode=1,
                resp=0x7,
                srcID=0x7FF,
                dataID=0,
                data=all_ones,
            ),
            resp=dict(txnID=req_id, opcode=1, srcID=0x7FF),
            task_ready=0,
        )
        await _drive(
            refill_unit_env,
            model,
            f"all_slots.rn_beat1[{index}]",
            resp_data=dict(
                txnID=req_id,
                opcode=0,
                resp=0x7,
                srcID=0,
                dataID=2,
                data=all_ones,
            ),
            task_ready=0,
        )
        await _drive(
            refill_unit_env,
            model,
            f"all_slots.rn_snoop_plain[{index}]",
            resp_data=dict(
                txnID=req_id,
                opcode=1,
                resp=0x7,
                srcID=0x7FF,
                dataID=0,
                data=all_ones,
            ),
            task_ready=0,
        )
        await _drive(
            refill_unit_env,
            model,
            f"all_slots.sn_beat0[{index}]",
            sn_resp_data=dict(
                txnID=req_id,
                opcode=1,
                resp=0x5,
                srcID=0x7FF,
                dataID=0,
                data=alternating_0,
            ),
            task_ready=0,
        )
        await _drive(
            refill_unit_env,
            model,
            f"all_slots.sn_beat1[{index}]",
            sn_resp_data=dict(
                txnID=req_id,
                opcode=0,
                resp=0x5,
                srcID=0,
                dataID=2,
                data=alternating_1,
            ),
            task_ready=0,
        )
        await _drive(
            refill_unit_env,
            model,
            f"all_slots.bypass_both[{index}]",
            bypass={
                "ch0": dict(txnID=req_id, data=alternating_0),
                "ch1": dict(txnID=req_id, data=alternating_1),
            },
            task_ready=0,
        )
        await _drive(
            refill_unit_env,
            model,
            f"all_slots.snoop_clear[{index}]",
            resp=dict(txnID=req_id, opcode=1, srcID=0),
            task_ready=0,
        )

    assert model.eligible_mask() == 0xFFFF

    # Grant all 16 slots so every arbiter input path and s_refill state changes.
    for index in range(16):
        await _drive(
            refill_unit_env,
            model,
            f"all_slots.issue[{index}]",
            task_ready=1,
        )
    assert all(buf.state_s_refill for buf in model.buffers)

    # Revisit rn after arbitration so the post-issue datapath also sees both
    # representative patterns before all slots are read and reset.
    for index in range(16):
        req_id = req_base + index
        await _drive(
            refill_unit_env,
            model,
            f"all_slots.rn_after_issue[{index}]",
            resp_data=dict(
                txnID=req_id,
                opcode=0,
                resp=0x7,
                srcID=0,
                dataID=0 if index % 2 == 0 else 2,
                data=alternating_0 if index % 2 == 0 else alternating_1,
            ),
            task_ready=0,
        )

    for index in range(16):
        await _drive(
            refill_unit_env,
            model,
            f"all_slots.read[{index}]",
            read=index,
            task_ready=0,
        )

    await _reset(refill_unit_env, model)
    await _drive(refill_unit_env, model, "all_slots.idle_after_reset", task_ready=0)
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()
