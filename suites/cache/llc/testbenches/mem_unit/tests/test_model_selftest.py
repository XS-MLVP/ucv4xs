"""Independent reference-model self-checks for ``mem_unit``.

The expectations in this file are hand-derived from
``ut_project/docs/spec/design/mem_unit.md`` (basis ``inferred`` from the staged
RTL) and never read DUT outputs.  They are marked ``selftest``/``modelcheck``
and are not DUT functional evidence.  Each known answer is paired with a
single-rule deviation or a wrong-algorithm control so a model that collapses
two distinct rules cannot pass.
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.llc.testbenches.mem_unit.env import (
    OUTPUT_SCHEMAS,
    S6_TASK_FIELDS,
    MemInfoSlot,
    OutputSnapshot,
)
from suites.cache.llc.testbenches.mem_unit.model import (
    MemUnitModel,
    ModelChecker,
    ModelScope,
    ModelSlot,
    RoundRobinArbiter,
    alloc_s4_input,
    alloc_s6_input,
    compare_outputs,
    complete_inputs,
    idle_inputs,
    make_s4_task,
    make_task,
    merge_inputs,
    ready_inputs,
    resp_info_entry,
    resp_info_input,
    rn_rxdat_input,
    rn_rxrsp_input,
    snapshot_output_dict,
    sn_rxrsp_input,
    urgent_read_input,
)

TXREQ_FIELDS = tuple(name for name in OUTPUT_SCHEMAS["txreq"] if name != "valid")
TXDAT_FIELDS = tuple(name for name in OUTPUT_SCHEMAS["txdat"] if name != "valid")

ZERO_MEMINFO_SLOT = {
    "valid": 0,
    "set": 0,
    "tag": 0,
    "opcode": 0,
    "reqID": 0,
    "w_datRsp": 0,
}

TASK_A = make_task(
    set=0x1234,
    bank=0x2,
    tag=0x5A5A5A5,
    off=0x15,
    size=0x5,
    refillTask=1,
    bufID=0xA,
    reqID=0x321,
    replSnp=1,
    snpVec_0=1,
    tgtID=0x123,
    srcID=0x456,
    txnID=0x789,
    homeNID=0x321,
    dbID=0xABC,
    fwdNID=0x111,
    fwdTxnID=0x222,
    chiOpcode=0x1D,
    resp=0x4,
    fwdState=0x2,
    pCrdType=0x9,
    retToSrc=1,
    doNotGoToSD=1,
    expCompAck=1,
    allowRetry=0,
    order=0x2,
    memAttr_allocate=1,
    memAttr_cacheable=1,
    memAttr_device=0,
    memAttr_ewa=1,
    snpAttr=1,
)

DATA_A0 = 0x0123456789ABCDEF0123456789ABCDEF0123456789ABCDEF0123456789ABCDEF
DATA_A1 = 0xFEDCBA9876543210FEDCBA9876543210FEDCBA9876543210FEDCBA9876543210

TASK_S4 = make_s4_task(
    set=0x0AAA,
    bank=0x1,
    tag=0x1234567,
    off=0x2A,
    refillTask=1,
    bufID=0x5,
    reqID=0xABC,
    replSnp=0,
    snpVec_0=1,
    tgtID=0x055,
    srcID=0x0AA,
    txnID=0x0F0,
    homeNID=0x033,
    dbID=0x123,
    fwdNID=0x044,
    fwdTxnID=0x055,
    chiOpcode=0x11,
    resp=0x3,
    fwdState=0x1,
    pCrdType=0x3,
    retToSrc=1,
    doNotGoToSD=1,
)


def task_with(**overrides: int) -> dict[str, int]:
    merged = dict(TASK_A)
    merged.update(overrides)
    return make_task(**merged)


def s4_with(**overrides: int) -> dict[str, int]:
    merged = dict(TASK_S4)
    merged.update(overrides)
    return make_s4_task(**merged)


def empty_mem_info() -> list[dict[str, int]]:
    return [dict(ZERO_MEMINFO_SLOT) for _ in range(16)]


def expected_s4_task(task: dict[str, int]) -> dict[str, int]:
    expected = {name: 0 for name in S6_TASK_FIELDS}
    expected.update(task)
    expected.update(
        {
            "size": 0x6,
            "order": 0x0,
            "expCompAck": 0x0,
            "allowRetry": 0x1,
            "memAttr_allocate": 0x0,
            "memAttr_cacheable": 0x0,
            "memAttr_device": 0x0,
            "memAttr_ewa": 0x0,
            "snpAttr": 0x0,
        }
    )
    return expected


def snapshot_from_outputs(
    cycle: int, outputs: dict, inputs: dict
) -> OutputSnapshot:
    slots = tuple(
        MemInfoSlot(
            valid=slot["valid"],
            set=slot["set"],
            tag=slot["tag"],
            opcode=slot["opcode"],
            reqID=slot["reqID"],
            w_datRsp=slot["w_datRsp"],
        )
        for slot in outputs["mem_info"]
    )
    return OutputSnapshot(
        cycle=cycle,
        mem_info=slots,
        txreq=dict(outputs["txreq"]),
        txdat=dict(outputs["txdat"]),
        bypass_data_0=dict(outputs["bypass_data_0"]),
        bypass_data_1=dict(outputs["bypass_data_1"]),
        urgent_read_ready=int(outputs["urgent_read_ready"]),
        inputs=dict(inputs),
    )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_idle_inputs_validation_and_reset_view():
    mem_unit_model = MemUnitModel()
    idle = mem_unit_model.outputs()
    assert idle["mem_info"] == empty_mem_info()
    assert idle["txreq"] == {"valid": 0, **{name: 0 for name in TXREQ_FIELDS}}
    assert idle["txdat"] == {"valid": 0, **{name: 0 for name in TXDAT_FIELDS}}
    assert idle["bypass_data_0"] == {
        "valid": 0,
        "txnID": 0,
        "opcode": 0,
        "data": 0,
    }
    assert idle["bypass_data_1"] == {
        "valid": 0,
        "txnID": 0,
        "opcode": 0,
        "dataID": 0,
        "data": 0,
    }
    assert idle["urgent_read_ready"] == 0

    ready = mem_unit_model.outputs(ready_inputs(txreq=1, txdat=1))
    assert ready["urgent_read_ready"] == 1
    assert ready["txreq"]["valid"] == 0
    assert ready["txdat"]["valid"] == 0

    with pytest.raises(ValueError, match="unknown channels"):
        complete_inputs({"bogus": {}})
    with pytest.raises(ValueError, match="expected int"):
        complete_inputs({"txreq_ready": {"ready": True}})
    with pytest.raises(ValueError, match="out of range"):
        make_task(size=0x8)
    with pytest.raises(ValueError, match="out of range"):
        alloc_s6_input(TASK_A, data_0=1 << 256)
    with pytest.raises(ValueError, match="out of range"):
        alloc_s4_input(TASK_S4, w_comp=2)
    with pytest.raises(ValueError, match="out of range"):
        urgent_read_input(set=0x2000, tag=0)
    with pytest.raises(ValueError, match="out of range"):
        resp_info_input(16, resp_info_entry(valid=1))

    partial = complete_inputs({"txreq_ready": {"ready": 1}})
    assert partial["txreq_ready"]["ready"] == 1
    assert partial["alloc_s6"]["valid"] == 0
    assert partial["resp_info"]["m15"]["valid"] == 0
    merged = merge_inputs(
        ready_inputs(txreq=1),
        alloc_s6_input(TASK_A, data_0=1, data_1=2),
    )
    assert set(merged) == {"txreq_ready", "txdat_ready", "alloc_s6"}

    mem_unit_model.step(alloc_s6_input(TASK_A, data_0=1, data_1=2))
    mem_unit_model.reset()
    assert mem_unit_model.cycle == 0
    assert all(slot.view() == ModelSlot().view() for slot in mem_unit_model.slots)
    assert mem_unit_model.txreq_arb.pending == ()
    assert mem_unit_model.txreq_arb.last_chosen is None


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_s6_allocation_known_answer_and_txreq_candidate():
    mem_unit_model = MemUnitModel()
    allocation = alloc_s6_input(TASK_A, data_0=DATA_A0, data_1=DATA_A1)

    before = mem_unit_model.outputs(allocation)
    assert before["mem_info"] == empty_mem_info()
    assert before["txreq"]["valid"] == 0

    after = mem_unit_model.step(allocation)
    expected = empty_mem_info()
    expected[0] = {
        "valid": 1,
        "set": TASK_A["set"],
        "tag": TASK_A["tag"],
        "opcode": TASK_A["chiOpcode"],
        "reqID": TASK_A["reqID"],
        "w_datRsp": 1,
    }
    assert after["mem_info"] == expected
    assert after["txreq"] == {
        "valid": 1,
        **{name: TASK_A[name] for name in TXREQ_FIELDS},
    }
    assert after["txdat"]["valid"] == 0
    assert after["bypass_data_0"]["valid"] == 0
    assert after["bypass_data_1"]["valid"] == 0

    slot = mem_unit_model.slots[0]
    assert slot.valid == 1
    assert slot.task == TASK_A
    assert (
        slot.s_issue_req,
        slot.s_issue_dat,
        slot.w_dat_rsp,
        slot.w_dbid,
        slot.w_comp,
        slot.beat_valids,
    ) == (0, 0, 1, 0, 0, 0b11)
    assert (slot.data_0, slot.data_1) == (DATA_A0, DATA_A1)
    assert all(not item.valid for item in mem_unit_model.slots[1:])

    after_handshake = mem_unit_model.step(ready_inputs(txreq=1, txdat=1))
    assert mem_unit_model.slots[0].s_issue_req == 1
    assert after_handshake["mem_info"][0]["valid"] == 1
    assert after_handshake["mem_info"][0]["w_datRsp"] == 1
    assert after_handshake["txreq"]["valid"] == 0
    assert after_handshake["txdat"]["valid"] == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_s4_allocation_forced_fields_and_state_known_answer():
    mem_unit_model = MemUnitModel()
    allocation = alloc_s4_input(
        TASK_S4,
        s_issueDat=1,
        w_datRsp=1,
        w_dbid=0,
        w_comp=1,
    )

    before = mem_unit_model.outputs(allocation)
    assert before["mem_info"] == empty_mem_info()
    assert before["txreq"]["valid"] == 0

    after = mem_unit_model.step(allocation)
    expected = empty_mem_info()
    expected[0] = {
        "valid": 1,
        "set": TASK_S4["set"],
        "tag": TASK_S4["tag"],
        "opcode": TASK_S4["chiOpcode"],
        "reqID": TASK_S4["reqID"],
        "w_datRsp": 1,
    }
    assert after["mem_info"] == expected

    slot = mem_unit_model.slots[0]
    assert slot.valid == 1
    assert slot.task == expected_s4_task(TASK_S4)
    assert (
        slot.s_issue_req,
        slot.s_issue_dat,
        slot.w_dat_rsp,
        slot.w_dbid,
        slot.w_comp,
        slot.beat_valids,
    ) == (0, 1, 1, 0, 1, 0)
    assert (slot.data_0, slot.data_1) == (0, 0)
    assert after["txreq"] == {
        "valid": 1,
        "set": TASK_S4["set"],
        "bank": TASK_S4["bank"],
        "tag": TASK_S4["tag"],
        "size": 0x6,
        "tgtID": TASK_S4["tgtID"],
        "srcID": TASK_S4["srcID"],
        "txnID": TASK_S4["txnID"],
        "chiOpcode": TASK_S4["chiOpcode"],
        "pCrdType": TASK_S4["pCrdType"],
        "expCompAck": 0,
        "allowRetry": 1,
        "order": 0,
        "memAttr_allocate": 0,
        "memAttr_cacheable": 0,
        "memAttr_device": 0,
        "memAttr_ewa": 0,
        "snpAttr": 0,
    }
    assert after["txdat"]["valid"] == 0

    zero_state = alloc_s4_input(
        s4_with(chiOpcode=0x1D, reqID=0x456, txnID=0x654),
        s_issueDat=0,
        w_datRsp=0,
        w_dbid=0,
        w_comp=0,
    )
    second = MemUnitModel()
    zero_after = second.step(zero_state)
    assert zero_after["mem_info"][0]["valid"] == 1
    assert zero_after["mem_info"][0]["w_datRsp"] == 0
    assert zero_after["txreq"]["valid"] == 0
    assert zero_after["txdat"]["valid"] == 0
    assert second.slots[0].valid == 1
    assert second.slots[0].s_issue_req == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_simultaneous_allocation_holes_full_buffer_and_release_order():
    mem_unit_model = MemUnitModel()
    task_s6 = task_with(set=0x101, tag=0x201, reqID=0x11, txnID=0x21, chiOpcode=0x1D)
    task_s4 = s4_with(set=0x202, tag=0x302, reqID=0x12, txnID=0x22, chiOpcode=0x11)
    mem_unit_model.step(
        merge_inputs(
            alloc_s6_input(task_s6, data_0=0xA0, data_1=0xA1),
            alloc_s4_input(
                task_s4, s_issueDat=1, w_datRsp=0, w_dbid=1, w_comp=0
            ),
        )
    )
    assert [i for i, slot in enumerate(mem_unit_model.slots) if slot.valid] == [0, 1]
    assert mem_unit_model.slots[0].task == task_s6
    assert mem_unit_model.slots[0].w_dat_rsp == 1
    assert (mem_unit_model.slots[0].data_0, mem_unit_model.slots[0].data_1) == (0xA0, 0xA1)
    assert mem_unit_model.slots[1].task == expected_s4_task(task_s4)
    assert (
        mem_unit_model.slots[1].s_issue_req,
        mem_unit_model.slots[1].s_issue_dat,
        mem_unit_model.slots[1].w_dat_rsp,
        mem_unit_model.slots[1].w_dbid,
        mem_unit_model.slots[1].w_comp,
        mem_unit_model.slots[1].beat_valids,
    ) == (0, 1, 0, 1, 0, 0)
    assert (mem_unit_model.slots[1].data_0, mem_unit_model.slots[1].data_1) == (0, 0)

    hole_model = MemUnitModel()
    head = task_with(reqID=0x31, txnID=0x41, chiOpcode=0x01)
    middle = task_with(reqID=0x32, txnID=0x42, chiOpcode=0x01)
    tail = task_with(reqID=0x33, txnID=0x43, chiOpcode=0x01)
    hole_model.step(alloc_s6_input(head, data_0=1, data_1=2))
    hole_model.step(alloc_s6_input(middle, data_0=3, data_1=4))
    hole_model.step(alloc_s6_input(tail, data_0=5, data_1=6))
    released = hole_model.step(ready_inputs(txreq=1))
    assert [i for i, slot in enumerate(hole_model.slots) if slot.valid] == [0, 2]
    assert released["mem_info"][1]["valid"] == 0
    assert released["txreq"]["valid"] == 1
    assert released["txreq"]["txnID"] == 0x43

    new_s6 = task_with(reqID=0x34, txnID=0x44, chiOpcode=0x1D)
    new_s4 = s4_with(reqID=0x35, txnID=0x45, chiOpcode=0x11)
    refilled = hole_model.step(
        merge_inputs(
            alloc_s6_input(new_s6, data_0=7, data_1=8),
            alloc_s4_input(new_s4),
        )
    )
    assert [i for i, slot in enumerate(hole_model.slots) if slot.valid] == [0, 1, 2, 3]
    assert hole_model.slots[1].task == new_s6
    assert hole_model.slots[3].task == expected_s4_task(new_s4)
    assert refilled["txreq"]["txnID"] == 0x41

    full_model = MemUnitModel()
    fill_tasks = [
        task_with(
            set=0x100 + index,
            tag=0x1000 + index,
            reqID=0x100 + index,
            txnID=0x200 + index,
            chiOpcode=0x01,
        )
        for index in range(16)
    ]
    for index, task in enumerate(fill_tasks):
        full_model.step(alloc_s6_input(task, data_0=0x1000 + index, data_1=0x2000 + index))
    assert [i for i, slot in enumerate(full_model.slots) if slot.valid] == list(range(16))
    mem_before = full_model.outputs()["mem_info"]

    extra = task_with(set=0x777, tag=0x7777, reqID=0x777, txnID=0x777, chiOpcode=0x01)
    full_model.step(alloc_s6_input(extra, data_0=0xDEAD, data_1=0xBEEF))
    assert [i for i, slot in enumerate(full_model.slots) if slot.valid] == list(range(16))
    assert full_model.outputs()["mem_info"] == mem_before
    assert all(slot.task != extra for slot in full_model.slots)

    pre_valid = [slot.valid for slot in full_model.slots]
    full_model.step(
        merge_inputs(
            alloc_s6_input(extra, data_0=0xDEAD, data_1=0xBEEF),
            ready_inputs(txreq=1),
        )
    )
    released_slots = [
        index
        for index in range(16)
        if pre_valid[index] and not full_model.slots[index].valid
    ]
    assert len(released_slots) == 1
    assert len([slot for slot in full_model.slots if slot.valid]) == 15
    assert all(slot.task != extra for slot in full_model.slots)

    freed = released_slots[0]
    full_model.step(alloc_s6_input(extra, data_0=0xDEAD, data_1=0xBEEF))
    assert full_model.slots[freed].valid == 1
    assert full_model.slots[freed].task == extra
    assert (full_model.slots[freed].data_0, full_model.slots[freed].data_1) == (
        0xDEAD,
        0xBEEF,
    )
    assert len([slot for slot in full_model.slots if slot.valid]) == 16

    only_one = MemUnitModel()
    for index, task in enumerate(fill_tasks[:15]):
        only_one.step(alloc_s6_input(task, data_0=index, data_1=index + 1))
    only_s6 = task_with(set=0x555, tag=0x5555, reqID=0x555, txnID=0x555, chiOpcode=0x01)
    only_s4 = s4_with(set=0x666, tag=0x6666, reqID=0x666, txnID=0x666, chiOpcode=0x11)
    only_one.step(
        merge_inputs(
            alloc_s6_input(only_s6, data_0=9, data_1=10),
            alloc_s4_input(only_s4),
        )
    )
    assert only_one.slots[15].valid == 1
    assert only_one.slots[15].task == only_s6
    assert len([slot for slot in only_one.slots if slot.valid]) == 16
    assert all(slot.task["reqID"] != 0x666 for slot in only_one.slots)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_round_robin_arbiter_known_samples_and_stale_pending():
    arbiter = RoundRobinArbiter()
    valids = [1, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    order: list[int | None] = []
    for _ in range(4):
        chosen = arbiter.select(valids)
        order.append(chosen)
        arbiter.advance(valids, chosen)
    assert order == [0, 2, 5, 0]
    assert arbiter.pending == (2, 5)
    assert arbiter.last_chosen == 0

    stale = [1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    assert arbiter.select(stale) == 0
    arbiter.reset()
    assert arbiter.pending == ()
    assert arbiter.last_chosen is None
    assert arbiter.select([0] * 16) is None
    arbiter.advance([0] * 16, None)
    assert arbiter.last_chosen is None


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_txreq_round_robin_rotation_and_blocking_controls():
    mem_unit_model = MemUnitModel()
    t0 = task_with(set=0x10, tag=0x100, reqID=0x10, txnID=0xA0, chiOpcode=0x01)
    t1 = task_with(set=0x11, tag=0x101, reqID=0x11, txnID=0xB1, chiOpcode=0x01)
    t2 = task_with(set=0x12, tag=0x102, reqID=0x12, txnID=0xC2, chiOpcode=0x01)
    for task in (t0, t1, t2):
        mem_unit_model.step(alloc_s6_input(task, data_0=1, data_1=2))

    rotation: list[int] = []
    for _ in range(4):
        rotation.append(mem_unit_model.outputs()["txreq"]["txnID"])
        mem_unit_model.step()
    assert rotation == [0xB1, 0xC2, 0xA0, 0xB1]

    blocked_model = MemUnitModel()
    slot0 = task_with(
        set=0x10, tag=0x100, reqID=0x111, txnID=0xA1, chiOpcode=0x1D
    )
    slot1 = task_with(
        set=0x20, tag=0x200, reqID=0x222, txnID=0xB2, chiOpcode=0x1D
    )
    blocked_model.step(alloc_s6_input(slot0, data_0=0x1111, data_1=0x2222))
    blocked_model.step(alloc_s6_input(slot1, data_0=0x3333, data_1=0x4444))
    base = blocked_model.outputs()
    assert base["txreq"]["valid"] == 1
    assert base["txreq"]["txnID"] == 0xA1

    blocking = merge_inputs(
        resp_info_input(
            3,
            resp_info_entry(
                valid=1,
                opcode=0x07,
                reqID=0x111,
                w_snpRsp=1,
                w_compdata=0,
            ),
        ),
        ready_inputs(txreq=0),
    )
    blocked = blocked_model.outputs(blocking)
    assert blocked["txreq"]["valid"] == 0
    assert blocked["txreq"]["txnID"] == 0xA1

    non_matching_entries = [
        resp_info_entry(valid=0, opcode=0x07, reqID=0x111, w_snpRsp=1, w_compdata=0),
        resp_info_entry(valid=1, opcode=0x07, reqID=0x111, w_snpRsp=1, w_compdata=1),
        resp_info_entry(valid=1, opcode=0x07, reqID=0x111, w_snpRsp=0, w_compdata=0),
        resp_info_entry(valid=1, opcode=0x08, reqID=0x111, w_snpRsp=1, w_compdata=0),
        resp_info_entry(valid=1, opcode=0x07, reqID=0x999, w_snpRsp=1, w_compdata=0),
        resp_info_entry(valid=1, opcode=0x07, reqID=0x222, w_snpRsp=1, w_compdata=0),
    ]
    for entry in non_matching_entries:
        out = blocked_model.outputs(
            merge_inputs(
                resp_info_input(5, entry),
                ready_inputs(txreq=0),
            )
        )
        assert out["txreq"]["valid"] == 1

    block_0x26 = blocked_model.outputs(
        merge_inputs(
            resp_info_input(
                0,
                resp_info_entry(
                    valid=1,
                    opcode=0x26,
                    reqID=0x111,
                    w_snpRsp=1,
                    w_compdata=0,
                ),
            )
        )
    )
    assert block_0x26["txreq"]["valid"] == 0

    after_block = blocked_model.step(blocking)
    assert blocked_model.slots[0].s_issue_req == 0
    assert after_block["txreq"]["valid"] == 1
    assert after_block["txreq"]["txnID"] == 0xB2

    non_1d_model = MemUnitModel()
    non_1d = task_with(reqID=0x111, txnID=0xA1, chiOpcode=0x01)
    non_1d_model.step(alloc_s6_input(non_1d, data_0=1, data_1=2))
    unblocked = non_1d_model.outputs(
        merge_inputs(
            resp_info_input(
                0,
                resp_info_entry(
                    valid=1,
                    opcode=0x07,
                    reqID=0x111,
                    w_snpRsp=1,
                    w_compdata=0,
                ),
            ),
            ready_inputs(txreq=1),
        )
    )
    assert unblocked["txreq"]["valid"] == 1
    assert unblocked["txreq"]["chiOpcode"] == 0x01

    urgent = urgent_read_input(
        set=0x555,
        bank=0x1,
        tag=0x5555,
        tgtID=0x11,
        srcID=0x22,
        txnID=0x333,
        pCrdType=0x7,
    )
    expected_urgent = {
        "valid": 1,
        "set": 0x555,
        "bank": 0x1,
        "tag": 0x5555,
        "size": 0x6,
        "tgtID": 0x11,
        "srcID": 0x22,
        "txnID": 0x333,
        "chiOpcode": 0x04,
        "pCrdType": 0x7,
        "expCompAck": 0,
        "allowRetry": 1,
        "order": 0,
        "memAttr_allocate": 0,
        "memAttr_cacheable": 0,
        "memAttr_device": 0,
        "memAttr_ewa": 0,
        "snpAttr": 0,
    }
    urgent_blocked = blocked_model.outputs(
        merge_inputs(blocking, urgent, ready_inputs(txreq=0))
    )
    assert urgent_blocked["urgent_read_ready"] == 0
    assert urgent_blocked["txreq"] == expected_urgent
    urgent_ready = blocked_model.outputs(
        merge_inputs(blocking, urgent, ready_inputs(txreq=1))
    )
    assert urgent_ready["urgent_read_ready"] == 1
    assert urgent_ready["txreq"] == expected_urgent
    blocked_model.step(merge_inputs(blocking, urgent, ready_inputs(txreq=1)))
    assert blocked_model.slots[0].s_issue_req == 0
    assert blocked_model.slots[0].valid == 1
    assert blocked_model.slots[1].s_issue_req == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_sn_rxrsp_opcode_mapping_and_completion_known_answers():
    task = task_with(
        set=0x10, tag=0x100, reqID=0x321, txnID=0x111, dbID=0x222, chiOpcode=0x1D
    )
    mem_unit_model = MemUnitModel()
    mem_unit_model.step(alloc_s6_input(task, data_0=0xAAA, data_1=0xBBB))

    mem_unit_model.step(sn_rxrsp_input(txnID=0x321, dbID=0x333, opcode=0x05))
    assert mem_unit_model.slots[0].valid == 1
    assert mem_unit_model.slots[0].s_issue_req == 0
    assert mem_unit_model.slots[0].w_dbid == 0
    assert mem_unit_model.slots[0].w_comp == 0
    assert mem_unit_model.slots[0].task["txnID"] == 0x111

    mem_unit_model.step(ready_inputs(txreq=1))
    assert mem_unit_model.slots[0].s_issue_req == 1

    mem_unit_model.step(sn_rxrsp_input(txnID=0x999, dbID=0x333, opcode=0x06))
    assert mem_unit_model.slots[0].w_dbid == 0
    assert mem_unit_model.slots[0].w_comp == 0
    assert mem_unit_model.slots[0].task["txnID"] == 0x111

    mem_unit_model.step(sn_rxrsp_input(txnID=0x321, dbID=0x333, opcode=0x04))
    assert mem_unit_model.slots[0].w_dbid == 0
    assert mem_unit_model.slots[0].w_comp == 1
    assert mem_unit_model.slots[0].task["txnID"] == 0x111
    assert mem_unit_model.slots[0].valid == 1
    assert mem_unit_model.outputs()["txdat"]["valid"] == 0

    after_06 = mem_unit_model.step(sn_rxrsp_input(txnID=0x321, dbID=0x444, opcode=0x06))
    assert mem_unit_model.slots[0].w_dbid == 1
    assert mem_unit_model.slots[0].w_comp == 1
    assert mem_unit_model.slots[0].task["txnID"] == 0x444
    assert mem_unit_model.slots[0].valid == 1
    assert after_06["txdat"] == {
        "valid": 1,
        "tgtID": task["tgtID"],
        "srcID": task["srcID"],
        "txnID": 0x444,
        "homeNID": task["homeNID"],
        "dbID": 0x222,
        "resp": task["resp"],
        "fwdState": task["fwdState"],
        "data_0": 0xAAA,
        "data_1": 0xBBB,
    }
    assert after_06["txreq"]["valid"] == 0

    after_txdat = mem_unit_model.step(ready_inputs(txdat=1))
    assert mem_unit_model.slots[0].s_issue_dat == 1
    assert mem_unit_model.slots[0].valid == 1
    assert after_txdat["txdat"]["valid"] == 0

    released = mem_unit_model.step()
    assert mem_unit_model.slots[0].valid == 0
    assert released["mem_info"][0] == {
        "valid": 0,
        "set": task["set"],
        "tag": task["tag"],
        "opcode": 0x1D,
        "reqID": 0x321,
        "w_datRsp": 1,
    }

    no_comp = MemUnitModel()
    no_comp.step(alloc_s6_input(task, data_0=1, data_1=2))
    no_comp.step(ready_inputs(txreq=1))
    no_comp.step(sn_rxrsp_input(txnID=0x321, dbID=0x555, opcode=0x06))
    assert no_comp.slots[0].w_dbid == 1
    assert no_comp.slots[0].w_comp == 0
    assert no_comp.slots[0].task["txnID"] == 0x555
    no_comp.step(ready_inputs(txdat=1))
    no_comp.step()
    no_comp.step()
    assert no_comp.slots[0].valid == 1
    assert no_comp.slots[0].s_issue_dat == 1
    no_comp.step(sn_rxrsp_input(txnID=0x321, dbID=0x777, opcode=0x04))
    assert no_comp.slots[0].w_comp == 1
    assert no_comp.slots[0].task["txnID"] == 0x555
    assert no_comp.slots[0].valid == 1
    no_comp.step()
    assert no_comp.slots[0].valid == 0

    both = MemUnitModel()
    both.step(alloc_s6_input(task, data_0=1, data_1=2))
    both.step(ready_inputs(txreq=1))
    after_05 = both.step(sn_rxrsp_input(txnID=0x321, dbID=0x555, opcode=0x05))
    assert both.slots[0].w_dbid == 1
    assert both.slots[0].w_comp == 1
    assert both.slots[0].task["txnID"] == 0x555
    assert after_05["txdat"]["valid"] == 1
    both.step(ready_inputs(txdat=1))
    assert both.slots[0].valid == 1
    both.step()
    assert both.slots[0].valid == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_rn_rxdat_beat_mapping_error_release_and_rn_rxrsp():
    task = s4_with(
        set=0x155, tag=0x654321, reqID=0x456, txnID=0x654, chiOpcode=0x1D
    )
    mem_unit_model = MemUnitModel()
    mem_unit_model.step(alloc_s4_input(task, w_datRsp=0))
    slot = mem_unit_model.slots[0]
    assert slot.valid == 1
    assert slot.w_dat_rsp == 0
    assert (slot.data_0, slot.data_1, slot.beat_valids) == (0, 0, 0)

    mem_unit_model.step(rn_rxdat_input(txnID=0x999, resp=0x4, dataID=0, data=0x111))
    slot = mem_unit_model.slots[0]
    assert (slot.data_0, slot.data_1, slot.beat_valids, slot.w_dat_rsp) == (0, 0, 0, 0)
    assert slot.valid == 1

    after_beat1 = mem_unit_model.step(
        rn_rxdat_input(txnID=0x456, resp=0x4, dataID=2, data=0xB1)
    )
    slot = mem_unit_model.slots[0]
    assert (slot.data_0, slot.data_1, slot.beat_valids, slot.w_dat_rsp) == (
        0,
        0xB1,
        0b10,
        0,
    )
    assert after_beat1["mem_info"][0]["w_datRsp"] == 0
    assert after_beat1["txreq"]["valid"] == 0

    after_duplicate = mem_unit_model.step(
        rn_rxdat_input(txnID=0x456, resp=0x4, dataID=3, data=0xB2)
    )
    slot = mem_unit_model.slots[0]
    assert (slot.data_0, slot.data_1, slot.beat_valids, slot.w_dat_rsp) == (
        0,
        0xB2,
        0b10,
        0,
    )
    assert after_duplicate["txreq"]["valid"] == 0

    after_beat0 = mem_unit_model.step(
        rn_rxdat_input(txnID=0x456, resp=0x4, dataID=1, data=0xA1)
    )
    slot = mem_unit_model.slots[0]
    assert (slot.data_0, slot.data_1, slot.beat_valids, slot.w_dat_rsp) == (
        0xA1,
        0xB2,
        0b11,
        1,
    )
    assert slot.valid == 1
    assert after_beat0["mem_info"][0]["w_datRsp"] == 1
    assert after_beat0["txreq"]["valid"] == 1
    assert after_beat0["txreq"]["txnID"] == 0x654

    retained = MemUnitModel()
    old = task_with(set=0x31, tag=0x301, reqID=0x500, txnID=0x600, chiOpcode=0x01)
    fresh = s4_with(set=0x32, tag=0x302, reqID=0x501, txnID=0x601, chiOpcode=0x1D)
    retained.step(alloc_s6_input(old, data_0=0xA0A0, data_1=0xB0B0))
    retained.step(ready_inputs(txreq=1))
    assert retained.slots[0].valid == 0
    assert (retained.slots[0].data_0, retained.slots[0].data_1) == (0xA0A0, 0xB0B0)
    retained.step(alloc_s4_input(fresh, w_datRsp=0))
    assert retained.slots[0].valid == 1
    assert (
        retained.slots[0].data_0,
        retained.slots[0].data_1,
        retained.slots[0].beat_valids,
        retained.slots[0].w_dat_rsp,
    ) == (0xA0A0, 0xB0B0, 0, 0)

    after_error = retained.step(
        rn_rxdat_input(txnID=0x501, resp=0x0, dataID=0, data=0xDEAD)
    )
    assert retained.slots[0].valid == 0
    assert (
        retained.slots[0].data_0,
        retained.slots[0].data_1,
        retained.slots[0].beat_valids,
        retained.slots[0].w_dat_rsp,
    ) == (0xA0A0, 0xB0B0, 0, 0)
    assert after_error["mem_info"][0]["valid"] == 0

    rxrsp_model = MemUnitModel()
    rxrsp_task = s4_with(reqID=0x456, txnID=0x654, chiOpcode=0x1D)
    rxrsp_model.step(alloc_s4_input(rxrsp_task, w_datRsp=0))
    rxrsp_model.step(rn_rxrsp_input(txnID=0x999))
    assert rxrsp_model.slots[0].valid == 1
    released = rxrsp_model.step(rn_rxrsp_input(txnID=0x456))
    assert rxrsp_model.slots[0].valid == 0
    assert released["mem_info"][0]["valid"] == 0

    wdat_model = MemUnitModel()
    wdat_model.step(
        alloc_s6_input(
            task_with(reqID=0x456, txnID=0x654, chiOpcode=0x1D),
            data_0=1,
            data_1=2,
        )
    )
    wdat_model.step(rn_rxrsp_input(txnID=0x456))
    assert wdat_model.slots[0].valid == 1

    other_model = MemUnitModel()
    other_task = s4_with(reqID=0x777, txnID=0x888, chiOpcode=0x11)
    other_model.step(alloc_s4_input(other_task, w_datRsp=0))
    other_model.step(rn_rxdat_input(txnID=0x777, resp=0x4, dataID=0, data=0x1234))
    other_model.step(rn_rxrsp_input(txnID=0x777))
    assert other_model.slots[0].valid == 1
    assert (
        other_model.slots[0].data_0,
        other_model.slots[0].beat_valids,
        other_model.slots[0].w_dat_rsp,
    ) == (0, 0, 0)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_bypass_lowest_conflict_sources_priority_and_controls():
    key1 = {"set": 0x11, "tag": 0x101}
    key2 = {"set": 0x22, "tag": 0x202}
    slot0 = task_with(**key1, reqID=0x11, txnID=0x21, chiOpcode=0x1D)
    slot1 = task_with(**key1, reqID=0x12, txnID=0x22, chiOpcode=0x1D)
    slot2 = task_with(**key2, reqID=0x13, txnID=0x23, chiOpcode=0x1D)
    mem_unit_model = MemUnitModel()
    mem_unit_model.step(alloc_s6_input(slot0, data_0=0xA0, data_1=0xA1))
    mem_unit_model.step(alloc_s6_input(slot1, data_0=0xB0, data_1=0xB1))
    mem_unit_model.step(alloc_s6_input(slot2, data_0=0xC0, data_1=0xC1))

    urgent = urgent_read_input(
        set=0x11,
        bank=0x3,
        tag=0x101,
        tgtID=0x33,
        srcID=0x44,
        txnID=0x777,
        pCrdType=0x5,
    )
    pre = mem_unit_model.outputs(merge_inputs(urgent, ready_inputs(txreq=0)))
    assert pre["bypass_data_0"]["valid"] == 0
    assert pre["bypass_data_1"]["valid"] == 0
    assert pre["urgent_read_ready"] == 1
    assert pre["txreq"]["valid"] == 1
    assert pre["txreq"]["txnID"] == 0x22

    after = mem_unit_model.step(merge_inputs(urgent, ready_inputs(txreq=0)))
    assert after["bypass_data_0"] == {
        "valid": 1,
        "txnID": 0x777,
        "opcode": 0x04,
        "data": 0xA0,
    }
    assert after["bypass_data_1"] == {
        "valid": 1,
        "txnID": 0x777,
        "opcode": 0x04,
        "dataID": 2,
        "data": 0xA1,
    }
    assert after["urgent_read_ready"] == 1
    assert [i for i, item in enumerate(mem_unit_model.slots) if item.valid] == [0, 1, 2]
    assert all(item.s_issue_req == 0 for item in mem_unit_model.slots)

    cleared = mem_unit_model.step()
    assert cleared["bypass_data_0"]["valid"] == 0
    assert cleared["bypass_data_1"]["valid"] == 0
    assert cleared["bypass_data_0"]["data"] == 0xA0
    assert cleared["bypass_data_1"]["data"] == 0xA1
    assert cleared["bypass_data_0"]["txnID"] == 0x777

    urgent_other = urgent_read_input(
        set=0x33,
        bank=0x1,
        tag=0x303,
        tgtID=0x55,
        srcID=0x66,
        txnID=0x888,
        pCrdType=0x6,
    )
    expected_urgent = {
        "valid": 1,
        "set": 0x33,
        "bank": 0x1,
        "tag": 0x303,
        "size": 0x6,
        "tgtID": 0x55,
        "srcID": 0x66,
        "txnID": 0x888,
        "chiOpcode": 0x04,
        "pCrdType": 0x6,
        "expCompAck": 0,
        "allowRetry": 1,
        "order": 0,
        "memAttr_allocate": 0,
        "memAttr_cacheable": 0,
        "memAttr_device": 0,
        "memAttr_ewa": 0,
        "snpAttr": 0,
    }
    no_conflict_0 = mem_unit_model.outputs(merge_inputs(urgent_other, ready_inputs(txreq=0)))
    assert no_conflict_0["urgent_read_ready"] == 0
    assert no_conflict_0["bypass_data_0"]["valid"] == 0
    assert no_conflict_0["txreq"] == expected_urgent
    no_conflict_1 = mem_unit_model.outputs(merge_inputs(urgent_other, ready_inputs(txreq=1)))
    assert no_conflict_1["urgent_read_ready"] == 1
    assert no_conflict_1["txreq"] == expected_urgent

    non_1d = MemUnitModel()
    non_1d_slot = task_with(**key1, reqID=0x11, txnID=0x21, chiOpcode=0x01)
    non_1d.step(alloc_s6_input(non_1d_slot, data_0=0xD0, data_1=0xD1))
    same_key_non_1d = non_1d.outputs(urgent)
    assert same_key_non_1d["bypass_data_0"]["valid"] == 0
    assert same_key_non_1d["txreq"]["chiOpcode"] == 0x04

    for key in ({"set": 0x11, "tag": 0x100}, {"set": 0x12, "tag": 0x101}):
        no_match = mem_unit_model.outputs(
            urgent_read_input(**key, txnID=0x999, valid=1)
        )
        assert no_match["bypass_data_0"]["valid"] == 0
        assert no_match["txreq"]["chiOpcode"] == 0x04

    full_model = MemUnitModel()
    fill_tasks = [
        task_with(
            set=0x200 + index,
            tag=0x2000 + index,
            reqID=0x200 + index,
            txnID=0x300 + index,
            chiOpcode=0x01,
        )
        for index in range(16)
    ]
    for index, task in enumerate(fill_tasks):
        full_model.step(alloc_s6_input(task, data_0=0x100 + index, data_1=0x200 + index))
    s6_new = task_with(**key1, reqID=0x333, txnID=0x444, chiOpcode=0x1D)
    post_full = full_model.step(
        merge_inputs(
            alloc_s6_input(s6_new, data_0=0xD0, data_1=0xD1),
            urgent,
            ready_inputs(txreq=0),
        )
    )
    assert post_full["bypass_data_0"] == {
        "valid": 1,
        "txnID": 0x777,
        "opcode": 0x04,
        "data": 0xD0,
    }
    assert post_full["bypass_data_1"] == {
        "valid": 1,
        "txnID": 0x777,
        "opcode": 0x04,
        "dataID": 2,
        "data": 0xD1,
    }
    assert post_full["urgent_read_ready"] == 1
    assert len([item for item in full_model.slots if item.valid]) == 16
    assert all(item.task["reqID"] != 0x333 for item in full_model.slots)

    s4_s6_model = MemUnitModel()
    s4_conflict = s4_with(
        **key1, reqID=0x12, txnID=0x22, chiOpcode=0x04
    )
    post_s4_s6 = s4_s6_model.step(
        merge_inputs(
            alloc_s6_input(s6_new, data_0=0xC0, data_1=0xC1),
            alloc_s4_input(s4_conflict),
        )
    )
    assert post_s4_s6["bypass_data_0"] == {
        "valid": 1,
        "txnID": 0x22,
        "opcode": 0x04,
        "data": 0xC0,
    }
    assert post_s4_s6["bypass_data_1"] == {
        "valid": 1,
        "txnID": 0x22,
        "opcode": 0x04,
        "dataID": 2,
        "data": 0xC1,
    }
    assert [i for i, item in enumerate(s4_s6_model.slots) if item.valid] == [0]
    assert s4_s6_model.slots[0].task == s6_new

    s4_buf_model = MemUnitModel()
    s4_buffered = s4_with(
        **key1, reqID=0x12, txnID=0x99, chiOpcode=0x04
    )
    s4_buf_model.step(alloc_s6_input(s6_new, data_0=0xA0, data_1=0xA1))
    post_s4_buf = s4_buf_model.step(
        alloc_s4_input(
            s4_buffered,
            s_issueDat=1,
            w_datRsp=1,
            w_dbid=1,
            w_comp=1,
        )
    )
    assert post_s4_buf["bypass_data_0"] == {
        "valid": 1,
        "txnID": 0x99,
        "opcode": 0x04,
        "data": 0xA0,
    }
    assert post_s4_buf["bypass_data_1"] == {
        "valid": 1,
        "txnID": 0x99,
        "opcode": 0x04,
        "dataID": 2,
        "data": 0xA1,
    }
    assert [i for i, item in enumerate(s4_buf_model.slots) if item.valid] == [0]
    assert s4_buf_model.slots[0].task == s6_new

    s4_other_op = MemUnitModel()
    s4_not_bypass = s4_with(
        **key1, reqID=0x12, txnID=0x23, chiOpcode=0x11
    )
    post_no_bypass = s4_other_op.step(
        merge_inputs(
            alloc_s6_input(s6_new, data_0=0xA0, data_1=0xA1),
            alloc_s4_input(s4_not_bypass),
        )
    )
    assert post_no_bypass["bypass_data_0"]["valid"] == 0
    assert post_no_bypass["bypass_data_1"]["valid"] == 0
    assert [i for i, item in enumerate(s4_other_op.slots) if item.valid] == [0, 1]
    assert s4_other_op.slots[1].task["chiOpcode"] == 0x11

    priority = MemUnitModel()
    priority_a = task_with(**key1, reqID=0x11, txnID=0x21, chiOpcode=0x1D)
    priority_b = task_with(**key2, reqID=0x12, txnID=0x22, chiOpcode=0x1D)
    priority.step(alloc_s6_input(priority_a, data_0=0xA0, data_1=0xA1))
    priority.step(alloc_s6_input(priority_b, data_0=0xB0, data_1=0xB1))
    s4_key2 = s4_with(**key2, reqID=0x12, txnID=0x888, chiOpcode=0x04)
    both = merge_inputs(
        urgent,
        alloc_s4_input(s4_key2),
        ready_inputs(txreq=0),
    )
    assert priority.outputs(both)["urgent_read_ready"] == 0
    post_both = priority.step(both)
    assert post_both["bypass_data_0"] == {
        "valid": 1,
        "txnID": 0x888,
        "opcode": 0x04,
        "data": 0xB0,
    }
    assert post_both["bypass_data_1"] == {
        "valid": 1,
        "txnID": 0x888,
        "opcode": 0x04,
        "dataID": 2,
        "data": 0xB1,
    }
    assert post_both["urgent_read_ready"] == 0
    assert [i for i, item in enumerate(priority.slots) if item.valid] == [0, 1]


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reset_clears_slots_bypass_and_arbiters():
    mem_unit_model = MemUnitModel()
    task0 = task_with(set=0x11, tag=0x101, reqID=0x11, txnID=0x21, chiOpcode=0x1D)
    task1 = task_with(set=0x22, tag=0x202, reqID=0x12, txnID=0x22, chiOpcode=0x01)
    mem_unit_model.step(alloc_s6_input(task0, data_0=0xA0, data_1=0xA1))
    mem_unit_model.step(alloc_s6_input(task1, data_0=0xB0, data_1=0xB1))
    mem_unit_model.step(ready_inputs(txreq=1))
    assert mem_unit_model.slots[0].s_issue_req == 1
    urgent = urgent_read_input(set=0x11, tag=0x101, txnID=0x777)
    mem_unit_model.step(urgent)
    assert mem_unit_model.bypass.valid == 1
    assert mem_unit_model.txreq_arb.last_chosen is not None

    reset_out = mem_unit_model.step(idle_inputs(), reset=True)
    assert reset_out["mem_info"] == empty_mem_info()
    assert reset_out["txreq"] == {"valid": 0, **{name: 0 for name in TXREQ_FIELDS}}
    assert reset_out["txdat"] == {"valid": 0, **{name: 0 for name in TXDAT_FIELDS}}
    assert reset_out["bypass_data_0"] == {
        "valid": 0,
        "txnID": 0,
        "opcode": 0,
        "data": 0,
    }
    assert reset_out["bypass_data_1"] == {
        "valid": 0,
        "txnID": 0,
        "opcode": 0,
        "dataID": 0,
        "data": 0,
    }
    assert reset_out["urgent_read_ready"] == 0
    assert mem_unit_model.cycle == 1
    assert mem_unit_model.txreq_arb.pending == ()
    assert mem_unit_model.txreq_arb.last_chosen is None
    assert mem_unit_model.txdat_arb.pending == ()
    assert mem_unit_model.txdat_arb.last_chosen is None
    assert all(slot.view() == ModelSlot().view() for slot in mem_unit_model.slots)

    mem_unit_model.step(alloc_s6_input(task1, data_0=1, data_1=2))
    mem_unit_model.step(alloc_s6_input(task0, data_0=3, data_1=4))
    assert mem_unit_model.outputs()["txreq"]["txnID"] == task1["txnID"]


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_checker_and_diff_controls():
    mem_unit_model = MemUnitModel()
    inputs = alloc_s6_input(TASK_A, data_0=0x123, data_1=0x456)
    expected = mem_unit_model.step(inputs)
    snapshot = snapshot_from_outputs(1, expected, inputs)
    assert snapshot_output_dict(snapshot) == expected

    calls: list[tuple[str, dict, dict]] = []

    def fake_check(matrix_id: str, *, expected: dict, actual: dict) -> None:
        calls.append((matrix_id, expected, actual))

    checker = ModelChecker(check=fake_check)
    checker.check_snapshot(snapshot, "M-MODEL-POS", advance=True)
    assert len(calls) == 1
    assert calls[0][0] == "M-MODEL-POS"
    assert calls[0][1] == expected
    assert calls[0][2] == expected
    assert checker.model.slots[0].valid == 1

    pre_model = MemUnitModel()
    pre_model.step(alloc_s6_input(TASK_A, data_0=0x123, data_1=0x456))
    pre_inputs = ready_inputs(txreq=0)
    pre_expected = pre_model.outputs(pre_inputs)
    pre_snapshot = snapshot_from_outputs(2, pre_expected, pre_inputs)
    pre_checker = ModelChecker(check=fake_check)
    pre_checker.step(alloc_s6_input(TASK_A, data_0=0x123, data_1=0x456))
    state_before = pre_checker.model.state_view()
    pre_checker.check_snapshot(pre_snapshot, "M-MODEL-PRE", advance=False)
    assert pre_checker.model.state_view() == state_before

    bad_slots = list(snapshot.mem_info)
    bad_slots[0] = replace(bad_slots[0], w_datRsp=0)
    bad_snapshot = replace(snapshot, mem_info=tuple(bad_slots))
    assert compare_outputs(expected, bad_snapshot, actual_is_snapshot=True) == [
        "mem_info[0].w_datRsp: expected 1, actual 0"
    ]

    bad_txreq_snapshot = replace(snapshot, txreq={**snapshot.txreq, "size": 6})
    assert compare_outputs(expected, bad_txreq_snapshot, actual_is_snapshot=True) == [
        "txreq.size: expected 5, actual 6"
    ]
    bad_bypass_snapshot = replace(
        snapshot, bypass_data_0={**snapshot.bypass_data_0, "valid": 1}
    )
    assert compare_outputs(
        expected, bad_bypass_snapshot, actual_is_snapshot=True
    ) == ["bypass_data_0.valid: expected 0, actual 1"]
    assert compare_outputs(
        expected, replace(snapshot, urgent_read_ready=1), actual_is_snapshot=True
    ) == ["urgent_read_ready: expected 0, actual 1"]
    assert (
        compare_outputs(
            expected,
            bad_snapshot,
            channels=["txreq"],
            actual_is_snapshot=True,
        )
        == []
    )

    with pytest.raises(AssertionError) as excinfo:
        ModelChecker().check_snapshot(bad_snapshot, "M-MODEL-NEG", advance=True)
    assert "M-MODEL-NEG" in str(excinfo.value)
    assert "mem_info[0].w_datRsp" in str(excinfo.value)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_checker_uses_framework_ut_check(mem_unit_ut_check):
    mem_unit_model = MemUnitModel()
    inputs = alloc_s6_input(TASK_A, data_0=0x123, data_1=0x456)
    expected = mem_unit_model.step(inputs)
    snapshot = snapshot_from_outputs(1, expected, inputs)
    checker = ModelChecker(check=mem_unit_ut_check)
    checker.check_snapshot(snapshot, "M-MODEL-UTCHECK", advance=True)

    bad_slots = list(snapshot.mem_info)
    bad_slots[0] = replace(bad_slots[0], w_datRsp=0)
    bad_snapshot = replace(snapshot, mem_info=tuple(bad_slots))
    with pytest.raises(ScoreboardMismatch, match="M-MODEL-UTCHECK"):
        ModelChecker(check=mem_unit_ut_check).check_snapshot(
            bad_snapshot, "M-MODEL-UTCHECK", advance=True
        )


_MODEL_FIXTURE_MODELS: list[MemUnitModel] = []


@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.parametrize("fixture_round", [0, 1])
def test_model_fixture_isolates_state_between_cases(mem_unit_model, fixture_round):
    """Each case gets a fresh model and the previous case's model was reset."""
    for earlier in _MODEL_FIXTURE_MODELS:
        assert earlier.cycle == 0
        assert all(slot.view() == ModelSlot().view() for slot in earlier.slots)
        assert earlier.bypass.valid == 0
        assert earlier.txreq_arb.pending == ()
        assert earlier.txdat_arb.pending == ()
    assert all(existing is not mem_unit_model for existing in _MODEL_FIXTURE_MODELS)
    _MODEL_FIXTURE_MODELS.append(mem_unit_model)

    assert mem_unit_model.cycle == 0
    assert all(slot.view() == ModelSlot().view() for slot in mem_unit_model.slots)
    assert mem_unit_model.txreq_arb.pending == ()
    assert mem_unit_model.txdat_arb.pending == ()
    assert mem_unit_model.bypass.valid == 0

    mem_unit_model.step(
        alloc_s6_input(
            TASK_A,
            data_0=0x10 + fixture_round,
            data_1=0x20 + fixture_round,
        )
    )
    mem_unit_model.step(urgent_read_input(set=TASK_A["set"], tag=TASK_A["tag"], txnID=0x777))
    assert mem_unit_model.cycle == 2
    assert mem_unit_model.slots[0].valid == 1
    assert mem_unit_model.bypass.valid == 1


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_scope_cleanup_normal_and_error_exit():
    """ModelScope resets every state field on normal and exceptional exit."""
    scope = ModelScope()
    with scope as mem_unit_model:
        mem_unit_model.step(alloc_s6_input(TASK_A, data_0=0xAA, data_1=0xBB))
        mem_unit_model.step(urgent_read_input(set=TASK_A["set"], tag=TASK_A["tag"], txnID=0x777))
        assert mem_unit_model.cycle == 2
        assert mem_unit_model.slots[0].valid == 1
        assert mem_unit_model.bypass.valid == 1

    assert scope.closed
    assert mem_unit_model.cycle == 0
    assert all(slot.view() == ModelSlot().view() for slot in mem_unit_model.slots)
    assert mem_unit_model.txreq_arb.pending == ()
    assert mem_unit_model.txdat_arb.pending == ()
    assert mem_unit_model.bypass.valid == 0

    error_scope = ModelScope()
    with pytest.raises(RuntimeError, match="body failure"):
        with error_scope as error_model:
            error_model.step(alloc_s6_input(TASK_A, data_0=0xCC, data_1=0xDD))
            raise RuntimeError("body failure")
    assert error_scope.closed
    assert error_model.cycle == 0
    assert all(slot.view() == ModelSlot().view() for slot in error_model.slots)
    assert error_model.bypass.valid == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_checker_fixture_known_answer_and_single_error(mem_unit_model, mem_unit_model_checker):
    """The root answer entry compares known-good and rejects a one-field error."""
    assert mem_unit_model_checker.model is mem_unit_model
    inputs = alloc_s6_input(TASK_A, data_0=0x123, data_1=0x456)
    independent = MemUnitModel()
    expected = independent.step(inputs)
    snapshot = snapshot_from_outputs(1, expected, inputs)

    mem_unit_model_checker.check_snapshot(snapshot, "M-MODEL-FIXTURE-POS", advance=True)
    assert mem_unit_model.cycle == 1
    assert mem_unit_model.slots[0].valid == 1

    bad_slots = list(snapshot.mem_info)
    bad_slots[0] = replace(bad_slots[0], w_datRsp=0)
    bad_snapshot = replace(snapshot, mem_info=tuple(bad_slots))
    with pytest.raises(ScoreboardMismatch, match="M-MODEL-FIXTURE-NEG"):
        mem_unit_model_checker.check_snapshot(
            bad_snapshot, "M-MODEL-FIXTURE-NEG", advance=False
        )
