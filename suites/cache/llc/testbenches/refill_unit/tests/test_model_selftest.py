"""Reference-model self-checks for refill_unit (no DUT execution).

These nodes exercise the independent model in ``model.py`` only.  They do not
claim DUT functional credit.  Each known-answer case is derived by hand from
the design spec's behavioural rules; each discriminating case runs the same
legal sample through the canonical model and one frozen wrong-rule variant in
``model_variants.py`` and requires the exact governed field to differ.
"""

from __future__ import annotations

import pytest

from suites.cache.llc.testbenches.refill_unit.model import (
    ALLOC_TASK_FIELDS,
    TASK_FIELDS,
    ExpectedOutputs,
    RefillInfo,
    RefillUnitReferenceModel,
    arbiter_choose,
    arbiter_next_masks,
    diff_outputs,
)
from suites.cache.llc.testbenches.refill_unit.model.variants import (
    AllocBufIdModel,
    AllocClearsDataModel,
    BypassReleasesModel,
    CancelAnyNonStashModel,
    HighestFreeIndexModel,
    IgnoreDataIdMsbModel,
    IgnoreReplSnpModel,
    IssueIgnoresReadyModel,
    NoReadPriorityModel,
    ReadKeepsValidModel,
    SnOverRnModel,
    SnoopAnyOpcodeModel,
    StrictRoundRobinModel,
    SynchronousResetModel,
)

BEAT0 = (1 << 255) | 0x00A1
BEAT1 = (1 << 254) | 0x005B


def alloc_payload(**overrides) -> dict:
    payload = {name: 0 for name in ALLOC_TASK_FIELDS}
    payload.update({"set": 0x0123, "tag": 0x0456789, "reqID": 0x0456})
    payload.update(overrides)
    payload.setdefault("valid", 1)
    payload.setdefault("state_w_snpRsp", 0)
    payload.setdefault("isWrite", 0)
    return payload


def resp_data_payload(**overrides) -> dict:
    payload = {
        "valid": 1,
        "txnID": 0,
        "opcode": 0,
        "resp": 0,
        "srcID": 0,
        "dataID": 0,
        "data": 0,
    }
    payload.update(overrides)
    return payload


def resp_payload(**overrides) -> dict:
    payload = {"valid": 1, "txnID": 0, "opcode": 0, "srcID": 0}
    payload.update(overrides)
    return payload


def expected_task_from_alloc(alloc: dict, *, buf_index: int, resp_value: int) -> dict:
    task = {name: 0 for name in TASK_FIELDS}
    for name in ALLOC_TASK_FIELDS:
        task[name] = alloc.get(name, 0)
    task["refillTask"] = 1
    task["bufID"] = buf_index
    task["resp"] = resp_value
    return task


def empty_refill() -> list[dict]:
    return [{"valid": 0, "set": 0, "tag": 0, "reqID": 0} for _ in range(16)]


def assert_differs(expected: ExpectedOutputs, wrong: ExpectedOutputs, *paths: str) -> None:
    diffs = diff_outputs(expected, wrong)
    seen = {path for path, _, _ in diffs}
    for path in paths:
        assert path in seen, f"expected discriminating diff at {path}, got {diffs}"


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_known_reset_and_alloc_answer(refill_unit_reference_model):
    """Reset is all-zero; the first allocation lands at index 0 with fixed fields."""
    model = refill_unit_reference_model
    reset = model.observe()
    assert reset.to_dict() == {
        "task_valid": 0,
        "task": {name: 0 for name in TASK_FIELDS},
        "data0": 0,
        "data1": 0,
        "refill": empty_refill(),
    }

    alloc = alloc_payload(
        set=0x1234,
        bank=2,
        tag=0x5A5A5A,
        off=0x2A,
        size=5,
        bufID=0xF,
        reqID=0x345,
        tgtID=0x321,
        srcID=0x654,
        txnID=0x789,
        dbID=0xABC,
        fwdNID=0x111,
        fwdTxnID=0x222,
        chiOpcode=0x22,
        resp=5,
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
    )
    after_alloc = model.step(alloc=alloc)
    assert after_alloc.task_valid == 0
    assert after_alloc.task == {name: 0 for name in TASK_FIELDS}
    assert after_alloc.refill[0] == RefillInfo(
        valid=1, set=0x1234, tag=0x5A5A5A, reqID=0x345
    )
    assert all(after_alloc.refill[index].valid == 0 for index in range(1, 16))


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_known_two_beat_issue_and_task_fields(refill_unit_reference_model):
    """Two beats complete at index 0 and issue the fixed alloc/response fields."""
    model = refill_unit_reference_model
    alloc = alloc_payload(
        set=0x1234,
        bank=2,
        tag=0x5A5A5A,
        off=0x2A,
        size=5,
        bufID=0xF,
        reqID=0x345,
        tgtID=0x321,
        srcID=0x654,
        txnID=0x789,
        dbID=0xABC,
        fwdNID=0x111,
        fwdTxnID=0x222,
        chiOpcode=0x22,
        resp=5,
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
    )
    model.step(alloc=alloc)

    first = model.step(
        resp_data=resp_data_payload(
            txnID=0x345, opcode=0x22, resp=0, dataID=1, data=BEAT0
        )
    )
    assert first.task_valid == 0
    assert first.data0 == BEAT0
    assert first.data1 == 0

    second = model.step(
        resp_data=resp_data_payload(
            txnID=0x345, opcode=0x22, resp=0, dataID=2, data=BEAT1
        )
    )
    assert second.task_valid == 1
    assert second.task == expected_task_from_alloc(
        alloc, buf_index=0, resp_value=0
    )
    assert second.data0 == BEAT0
    assert second.data1 == BEAT1


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_known_write_free_error_and_read_hold(refill_unit_reference_model_factory):
    """Write-success releases on the first hit; error keeps valid; read keeps data."""
    # isWrite=1 and resp==0 releases on the matching hit.
    write_ok = refill_unit_reference_model_factory()
    write_ok.step(alloc=alloc_payload(reqID=0x77, chiOpcode=0x22, isWrite=1))
    after_ok = write_ok.step(
        resp_data=resp_data_payload(txnID=0x77, opcode=0x22, resp=0, dataID=1, data=BEAT0)
    )
    assert after_ok.refill[0].valid == 0
    assert after_ok.data0 == BEAT0
    assert after_ok.refill[0].set == 0x0123
    assert after_ok.refill[0].tag == 0x0456789
    assert after_ok.refill[0].reqID == 0x77
    # A second beat no longer matches because the buffer was released.
    after_late = write_ok.step(
        resp_data=resp_data_payload(txnID=0x77, opcode=0x22, resp=0, dataID=2, data=BEAT1)
    )
    assert after_late.refill[0].valid == 0
    assert after_late.data0 == BEAT0
    assert after_late.data1 == 0

    # isWrite=1 with resp!=0 keeps valid and becomes eligible after two beats.
    write_err = refill_unit_reference_model_factory()
    write_err.step(alloc=alloc_payload(reqID=0x88, chiOpcode=0x22, isWrite=1))
    write_err.step(
        resp_data=resp_data_payload(txnID=0x88, opcode=0x22, resp=1, dataID=1, data=BEAT0)
    )
    after_err = write_err.step(
        resp_data=resp_data_payload(txnID=0x88, opcode=0x22, resp=1, dataID=2, data=BEAT1)
    )
    assert after_err.refill[0].valid == 1
    assert after_err.task_valid == 1
    assert after_err.task["resp"] == 1
    assert after_err.data0 == BEAT0
    assert after_err.data1 == BEAT1

    # Read clears valid but keeps data and fields; re-allocation keeps old data.
    reuse = refill_unit_reference_model_factory()
    reuse.step(alloc=alloc_payload(reqID=0x99, chiOpcode=0x22, isWrite=0))
    reuse.step(resp_data=resp_data_payload(txnID=0x99, dataID=1, data=BEAT0))
    reuse.step(resp_data=resp_data_payload(txnID=0x99, dataID=2, data=BEAT1))
    read = reuse.step(read={"valid": 1, "id": 0})
    assert read.refill[0].valid == 0
    assert read.data0 == BEAT0
    assert read.data1 == BEAT1
    reuse.step(alloc=alloc_payload(set=0x0AAA, tag=0x0BBB, reqID=0x9A, chiOpcode=0x22))
    reread = reuse.step(read={"valid": 1, "id": 0})
    assert reread.refill[0].valid == 0
    assert reread.refill[0].set == 0x0AAA
    assert reread.data0 == BEAT0
    assert reread.data1 == BEAT1


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_known_cancel_condition_and_counterexamples(refill_unit_reference_model_factory):
    """Only the full non-stash cancel condition clears valid, and only valid."""
    cancel = refill_unit_reference_model_factory()
    cancel.step(
        alloc=alloc_payload(reqID=0x55, chiOpcode=0x00, isWrite=0, state_w_snpRsp=1)
    )
    cancelled = cancel.step()
    assert cancelled.refill[0].valid == 0
    assert cancelled.refill[0].set == 0x0123
    assert cancelled.refill[0].reqID == 0x55

    stash = refill_unit_reference_model_factory()
    stash.step(alloc=alloc_payload(reqID=0x56, chiOpcode=0x22, state_w_snpRsp=1))
    assert stash.step().refill[0].valid == 1

    writing = refill_unit_reference_model_factory()
    writing.step(alloc=alloc_payload(reqID=0x57, chiOpcode=0x00, isWrite=1, state_w_snpRsp=1))
    assert writing.step().refill[0].valid == 1

    no_snp = refill_unit_reference_model_factory()
    no_snp.step(alloc=alloc_payload(reqID=0x58, chiOpcode=0x00, state_w_snpRsp=0))
    assert no_snp.step().refill[0].valid == 1

    with_beat = refill_unit_reference_model_factory()
    with_beat.step(
        alloc=alloc_payload(
            reqID=0x59, chiOpcode=0x00, isWrite=0, state_w_snpRsp=0
        )
    )
    with_beat.step(
        resp_data=resp_data_payload(
            txnID=0x59, opcode=1, srcID=0x10, dataID=1, data=BEAT0
        )
    )
    assert with_beat.step().refill[0].valid == 1


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_known_snoop_gate_and_replsnp_eligibility(refill_unit_reference_model_factory):
    """opcode==1 snoop updates snpVec and w_snpRsp, which gates replSnp issue."""
    model = refill_unit_reference_model_factory()
    model.step(
        alloc=alloc_payload(
            reqID=0x99,
            chiOpcode=0x22,
            replSnp=1,
            snpVec_0=0,
            state_w_snpRsp=0,
        )
    )
    model.step(resp_data=resp_data_payload(txnID=0x99, dataID=1, data=BEAT0))
    not_ready = model.step(resp_data=resp_data_payload(txnID=0x99, dataID=2, data=BEAT1))
    assert not_ready.task_valid == 0

    updated = model.step(resp=resp_payload(txnID=0x99, opcode=1, srcID=0x10))
    assert updated.task_valid == 1
    assert updated.task["snpVec_0"] == 0

    src_zero = refill_unit_reference_model_factory()
    src_zero.step(
        alloc=alloc_payload(
            reqID=0x9A,
            chiOpcode=0x22,
            replSnp=1,
            snpVec_0=1,
            state_w_snpRsp=0,
        )
    )
    src_zero.step(resp_data=resp_data_payload(txnID=0x9A, dataID=1, data=BEAT0))
    src_zero.step(resp_data=resp_data_payload(txnID=0x9A, dataID=2, data=BEAT1))
    zero_update = src_zero.step(resp=resp_payload(txnID=0x9A, opcode=1, srcID=0))
    assert zero_update.task_valid == 1
    assert zero_update.task["snpVec_0"] == 0

    no_snoop = refill_unit_reference_model_factory()
    no_snoop.step(
        alloc=alloc_payload(
            reqID=0x9B,
            chiOpcode=0x22,
            replSnp=1,
            snpVec_0=1,
            state_w_snpRsp=0,
        )
    )
    no_snoop.step(resp_data=resp_data_payload(txnID=0x9B, dataID=1, data=BEAT0))
    no_snoop.step(resp_data=resp_data_payload(txnID=0x9B, dataID=2, data=BEAT1))
    unchanged = no_snoop.step(resp=resp_payload(txnID=0x9B, opcode=0, srcID=0x10))
    assert unchanged.task_valid == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_known_arbiter_vectors_and_sequence(refill_unit_reference_model, refill_unit_reference_model_factory):
    """The FastArbiter mask rule has fixed vectors and a fixed selection sequence."""
    assert arbiter_choose(0, 0, 0) == 0
    assert arbiter_choose(0b1101, 0, 0) == 0b0001
    # The lowest rrGrant&pending bit wins when it is currently valid.
    assert arbiter_choose(0b1101, 0b1100, 0xFFFE) == 0b0100
    assert arbiter_choose(0b1101, 0b1100, 0xFFF8) == 0b1000
    # If the lowest rrGrant&pending bit is no longer valid, the whole rrSelOH
    # misses valids and the arbiter falls back to the lowest valid bit.
    assert arbiter_choose(0b1101, 0b1010, 0xFFFE) == 0b0001
    assert arbiter_next_masks(0b1101, 0b0001) == (0b1100, 0xFFFE)
    assert arbiter_next_masks(0b1101, 0b0100) == (0b1001, 0xFFF8)

    # White-box state injection isolates the arbiter rule from stimulus timing.
    model = refill_unit_reference_model
    for index in (0, 2, 3):
        model.buffers[index].valid = 1
        model.buffers[index].state_w_datRsp = 1
        model.buffers[index].task["bufID"] = index
        model.buffers[index].task["reqID"] = 0x100 + index
    assert model.observe().task["bufID"] == 0

    sequence = []
    for _ in range(6):
        output = model.step()
        sequence.append(output.task["bufID"])
    assert sequence == [2, 3, 0, 2, 3, 0]

    # With ready=1 each selected buffer is retired after its handshake.
    handshake = refill_unit_reference_model_factory()
    for index in (0, 2, 3):
        handshake.buffers[index].valid = 1
        handshake.buffers[index].state_w_datRsp = 1
        handshake.buffers[index].task["bufID"] = index
        handshake.buffers[index].task["reqID"] = 0x200 + index
    first = handshake.step(task_ready=1)
    assert first.task_valid == 1
    assert first.task["bufID"] == 2
    second = handshake.step(task_ready=1)
    assert second.task_valid == 1
    assert second.task["bufID"] == 3
    third = handshake.step(task_ready=1)
    assert third.task_valid == 0
    assert third.task == {name: 0 for name in TASK_FIELDS}


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_known_same_cycle_priority_and_read_priority(refill_unit_reference_model_factory):
    """rn > sn > bypass, and a same-cycle read clears valid while data is captured."""
    model = refill_unit_reference_model_factory()
    model.step(alloc=alloc_payload(reqID=0x60, chiOpcode=0x22, isWrite=0))
    model.step(resp_data=resp_data_payload(txnID=0x60, dataID=2, data=BEAT1, resp=0))
    merged = model.step(
        resp_data=resp_data_payload(txnID=0x60, dataID=1, data=BEAT0, resp=1),
        sn_resp_data=resp_data_payload(txnID=0x60, dataID=1, data=0xDEAD, resp=2),
        bypass={
            "ch0": {"valid": 1, "txnID": 0x60, "data": 0xBEEF},
            "ch1": {"valid": 1, "txnID": 0x60, "data": 0xCAFE},
        },
    )
    assert merged.task_valid == 1
    assert merged.task["resp"] == 1
    assert merged.data0 == BEAT0
    assert merged.data1 == BEAT1

    read_prio = refill_unit_reference_model_factory()
    read_prio.step(alloc=alloc_payload(reqID=0x61, chiOpcode=0x22, isWrite=0))
    read_prio.step(resp_data=resp_data_payload(txnID=0x61, dataID=2, data=BEAT1))
    simultaneous = read_prio.step(
        read={"valid": 1, "id": 0},
        resp_data=resp_data_payload(txnID=0x61, dataID=1, data=BEAT0, resp=1),
    )
    assert simultaneous.refill[0].valid == 0
    assert simultaneous.task_valid == 0
    assert simultaneous.data0 == BEAT0
    assert simultaneous.data1 == BEAT1

    # Alloc + read to the same invalid index loads fields but keeps valid=0/data.
    swallow = refill_unit_reference_model_factory()
    swallow.step(alloc=alloc_payload(reqID=0x62, chiOpcode=0x22, isWrite=0))
    swallow.step(resp_data=resp_data_payload(txnID=0x62, dataID=1, data=BEAT0))
    swallow.step(resp_data=resp_data_payload(txnID=0x62, dataID=2, data=BEAT1))
    swallow.step(read={"valid": 1, "id": 0})
    both = swallow.step(
        alloc=alloc_payload(set=0x0CCC, tag=0x0DDD, reqID=0x63, chiOpcode=0x22),
        read={"valid": 1, "id": 0},
    )
    assert both.refill[0].valid == 0
    assert both.refill[0].set == 0x0CCC
    assert both.data0 == BEAT0
    assert both.data1 == BEAT1


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_discriminates_rule_variants(refill_unit_reference_model_factory):
    """Each frozen wrong rule differs from the canonical model on its sample."""
    factory = refill_unit_reference_model_factory
    canonical = factory()
    wrong_place = factory(HighestFreeIndexModel)
    canonical.step(alloc=alloc_payload(reqID=0x10))
    wrong_place.step(alloc=alloc_payload(reqID=0x10))
    assert_differs(
        canonical.observe(), wrong_place.observe(), "refill[0].valid", "refill[15].valid"
    )

    canonical = factory()
    wrong_bufid = factory(AllocBufIdModel)
    alloc = alloc_payload(reqID=0x11, bufID=0xE, chiOpcode=0x22)
    for model in (canonical, wrong_bufid):
        model.step(alloc=alloc)
        model.step(resp_data=resp_data_payload(txnID=0x11, dataID=1, data=BEAT0))
        model.step(resp_data=resp_data_payload(txnID=0x11, dataID=2, data=BEAT1))
    assert_differs(canonical.observe(), wrong_bufid.observe(), "task.bufID")

    canonical = factory()
    wrong_clears = factory(AllocClearsDataModel)
    for model in (canonical, wrong_clears):
        model.step(alloc=alloc_payload(reqID=0x12, chiOpcode=0x22, isWrite=0))
        model.step(resp_data=resp_data_payload(txnID=0x12, dataID=1, data=BEAT0))
        model.step(resp_data=resp_data_payload(txnID=0x12, dataID=2, data=BEAT1))
        model.step(read={"valid": 1, "id": 0})
        model.step(alloc=alloc_payload(reqID=0x13, chiOpcode=0x22, isWrite=0))
        model.step(read={"valid": 1, "id": 0})
    assert_differs(canonical.observe(), wrong_clears.observe(), "data0", "data1")

    canonical = factory()
    wrong_beat = factory(IgnoreDataIdMsbModel)
    for model in (canonical, wrong_beat):
        model.step(alloc=alloc_payload(reqID=0x14, chiOpcode=0x22, isWrite=0))
        model.step(resp_data=resp_data_payload(txnID=0x14, dataID=2, data=BEAT1))
    assert_differs(canonical.observe(), wrong_beat.observe(), "data0", "data1")

    canonical = factory()
    wrong_prio = factory(SnOverRnModel)
    for model in (canonical, wrong_prio):
        model.step(alloc=alloc_payload(reqID=0x15, chiOpcode=0x22, isWrite=0))
        model.step(resp_data=resp_data_payload(txnID=0x15, dataID=2, data=BEAT1))
        model.step(
            resp_data=resp_data_payload(txnID=0x15, dataID=1, data=BEAT0, resp=1),
            sn_resp_data=resp_data_payload(txnID=0x15, dataID=1, data=0xDEAD, resp=2),
        )
    assert_differs(
        canonical.observe(), wrong_prio.observe(), "task.resp", "data0"
    )

    canonical = factory()
    wrong_bypass = factory(BypassReleasesModel)
    for model in (canonical, wrong_bypass):
        model.step(alloc=alloc_payload(reqID=0x16, chiOpcode=0x22, isWrite=1))
        model.step(
            bypass={
                "ch0": {"valid": 1, "txnID": 0x16, "data": BEAT0},
                "ch1": {"valid": 1, "txnID": 0x16, "data": BEAT1},
            }
        )
    assert_differs(
        canonical.observe(), wrong_bypass.observe(), "task_valid", "refill[0].valid"
    )

    canonical = factory()
    wrong_snoop = factory(SnoopAnyOpcodeModel)
    for model in (canonical, wrong_snoop):
        model.step(
            alloc=alloc_payload(
                reqID=0x17,
                chiOpcode=0x22,
                replSnp=1,
                snpVec_0=0,
                state_w_snpRsp=0,
            )
        )
        model.step(resp_data=resp_data_payload(txnID=0x17, dataID=1, data=BEAT0))
        model.step(resp_data=resp_data_payload(txnID=0x17, dataID=2, data=BEAT1))
        model.step(resp=resp_payload(txnID=0x17, opcode=0, srcID=0x10))
    assert_differs(canonical.observe(), wrong_snoop.observe(), "task_valid")

    canonical = factory()
    wrong_cancel = factory(CancelAnyNonStashModel)
    for model in (canonical, wrong_cancel):
        model.step(
            alloc=alloc_payload(
                reqID=0x18, chiOpcode=0x00, isWrite=1, state_w_snpRsp=1
            )
        )
        model.step()
    assert_differs(canonical.observe(), wrong_cancel.observe(), "refill[0].valid")

    canonical = factory()
    wrong_repl = factory(IgnoreReplSnpModel)
    for model in (canonical, wrong_repl):
        model.step(
            alloc=alloc_payload(
                reqID=0x19,
                chiOpcode=0x22,
                replSnp=1,
                snpVec_0=0,
                state_w_snpRsp=0,
            )
        )
        model.step(resp_data=resp_data_payload(txnID=0x19, dataID=1, data=BEAT0))
        model.step(resp_data=resp_data_payload(txnID=0x19, dataID=2, data=BEAT1))
    assert_differs(canonical.observe(), wrong_repl.observe(), "task_valid")

    canonical = factory()
    wrong_read = factory(ReadKeepsValidModel)
    for model in (canonical, wrong_read):
        model.step(alloc=alloc_payload(reqID=0x1A, chiOpcode=0x22, isWrite=0))
        model.step(read={"valid": 1, "id": 0})
    assert_differs(canonical.observe(), wrong_read.observe(), "refill[0].valid")

    canonical = factory()
    wrong_priority = factory(NoReadPriorityModel)
    for model in (canonical, wrong_priority):
        model.step(alloc=alloc_payload(reqID=0x1B, chiOpcode=0x22, isWrite=0))
        model.step(resp_data=resp_data_payload(txnID=0x1B, dataID=2, data=BEAT1))
        model.step(
            read={"valid": 1, "id": 0},
            resp_data=resp_data_payload(txnID=0x1B, dataID=1, data=BEAT0, resp=0),
        )
    assert_differs(
        canonical.observe(), wrong_priority.observe(), "refill[0].valid", "task_valid"
    )

    canonical = factory()
    wrong_ready = factory(IssueIgnoresReadyModel)
    for model in (canonical, wrong_ready):
        model.step(alloc=alloc_payload(reqID=0x1C, chiOpcode=0x22, isWrite=0))
        model.step(resp_data=resp_data_payload(txnID=0x1C, dataID=1, data=BEAT0))
        model.step(resp_data=resp_data_payload(txnID=0x1C, dataID=2, data=BEAT1))
        model.step(task_ready=0)
    assert_differs(canonical.observe(), wrong_ready.observe(), "task_valid")

    canonical = factory()
    wrong_async = factory(SynchronousResetModel)
    for model in (canonical, wrong_async):
        model.step(alloc=alloc_payload(reqID=0x1D, chiOpcode=0x22, isWrite=0))
        model.step(resp_data=resp_data_payload(txnID=0x1D, dataID=1, data=BEAT0))
        model.step(resp_data=resp_data_payload(txnID=0x1D, dataID=2, data=BEAT1))
        model.async_reset()
    assert_differs(canonical.observe(), wrong_async.observe(), "task_valid")

    # The arbiter sample is chosen so the pending/rr-grant rule differs from
    # strict next-index round-robin after a grant at index 2.
    valid_mask = 0b1110
    pending_mask = 0b0010
    rr_grant_mask = 0xFFF8
    canonical_choice = arbiter_choose(valid_mask, pending_mask, rr_grant_mask)
    wrong_arbiter = factory(StrictRoundRobinModel)
    wrong_arbiter._last_grant = 2
    wrong_choice = wrong_arbiter._arbiter_choose(
        valid_mask, pending_mask, rr_grant_mask
    )
    assert canonical_choice == 0b0010
    assert wrong_choice == 0b1000
    assert canonical_choice != wrong_choice


class _ResetTrackingModel(RefillUnitReferenceModel):
    """Counts the ``async_reset`` calls the fixture lifecycle relies on."""

    def __init__(self):
        super().__init__()
        self.reset_count = 0

    def async_reset(self):
        self.reset_count += 1
        super().async_reset()


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_fixture_isolation_and_cleanup(refill_unit_reference_model, refill_unit_reference_model_factory):
    """The root fixture hands out clean isolated models and resets on cleanup."""
    clean = {
        "task_valid": 0,
        "task": {name: 0 for name in TASK_FIELDS},
        "data0": 0,
        "data1": 0,
        "refill": empty_refill(),
    }
    # Fixture setup resets the canonical instance before handing it to a case.
    assert refill_unit_reference_model.observe().to_dict() == clean
    refill_unit_reference_model.step(alloc=alloc_payload(reqID=0x30))
    assert refill_unit_reference_model.observe().refill[0].valid == 1

    # Factory instances carry independent state from the fixture and each other.
    isolated = refill_unit_reference_model_factory()
    assert isolated is not refill_unit_reference_model
    assert isolated.observe().to_dict() == clean

    # Teardown cleanup relies on async_reset; confirm it clears a dirty buffer.
    tracked = refill_unit_reference_model_factory(_ResetTrackingModel)
    assert tracked.reset_count == 1  # factory resets before handing it out
    tracked.step(alloc=alloc_payload(reqID=0x31))
    assert tracked.observe().refill[0].valid == 1
    tracked.async_reset()
    assert tracked.reset_count == 2
    assert tracked.observe().to_dict() == clean
