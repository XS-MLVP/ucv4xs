"""Independent reference-model self-checks (``@pytest.mark.modelcheck``).

These tests exercise the pure-Python model in ``ut_project/model.py``
only; no DUT is instantiated and no runtime output is read.  They are model
and checker self-checks (``@pytest.mark.selftest``), not DUT functional
scenario coverage.

Each sample states a specification-derived expected result explicitly and,
for the key rules, also shows that an alternative (wrong) rule produces a
distinguishable snapshot through ``snapshot_differences``.  Because the
project is in ``derive`` mode against the ``public-9b0eeb0a5`` DefaultConfig
RTL snapshot, all model rules remain *inferred* and OPEN items are called out
in the design specification.  These checks establish model/checker consistency
only; they are not real-DUT scenario evidence or hardware acceptance.
"""

from __future__ import annotations

import ast
from dataclasses import replace
from pathlib import Path

import pytest

import suites.cache.llc.testbenches.response_unit.model as model_module
from suites.cache.llc.testbenches.response_unit.tests.fixtures import reference_model_lifecycle
from suites.cache.llc.testbenches.response_unit.env.api import (
    expected_respinfo_after_alloc,
    expected_txdat,
    expected_txrsp,
    minimal_read_requests,
    minimal_response_request,
    txrsp_chi_opcode,
)
from suites.cache.llc.testbenches.response_unit.model import (
    ArbiterState,
    ResponseUnitModel,
    SlotState,
    snapshot_differences,
)
from suites.cache.llc.testbenches.response_unit.env.transactions import (
    AllocS4,
    AllocS6,
    Bypass0,
    Bypass1,
    CycleInputs,
    ReadyLevels,
    RnRxdat,
    RnRxrsp,
    SnRxdat,
    SnRxrsp,
    Task,
)

pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]


# ---------------------------------------------------------------------------
# Helpers (pure construction, no DUT access)
# ---------------------------------------------------------------------------


def make_task(**changes: int) -> Task:
    base = dict(
        set=0x123,
        bank=1,
        tag=0x456,
        off=0x12,
        size=3,
        refillTask=1,
        bufID=0xA,
        reqID=0x100,
        replSnp=0,
        snpVec_0=1,
        tgtID=0x111,
        srcID=0x222,
        txnID=0x100,
        homeNID=0x333,
        dbID=0x444,
        fwdNID=0x555,
        fwdTxnID=0x666,
        chiOpcode=0x00,
        resp=0b011,
        fwdState=0b101,
        pCrdType=0xA,
        retToSrc=0,
        doNotGoToSD=0,
        expCompAck=1,
        allowRetry=0,
        order=2,
        memAttr_allocate=1,
        memAttr_cacheable=1,
        memAttr_device=0,
        memAttr_ewa=0,
        snpAttr=0,
    )
    base.update(changes)
    return Task(**base)


def s4(
    task: Task,
    *,
    dat: int = 0,
    snp: int = 0,
    compack: int = 0,
    comp: int = 0,
    is_miss: int = 0,
) -> CycleInputs:
    return CycleInputs(
        s4=AllocS4(
            task=task,
            state_w_datRsp=dat,
            state_w_snpRsp=snp,
            state_w_compack=compack,
            state_w_comp=comp,
            is_miss=is_miss,
        )
    )


def s6(
    task: Task,
    *,
    snp: int = 0,
    data_0: int = 0,
    data_1: int = 0,
) -> CycleInputs:
    return CycleInputs(
        s6=AllocS6(
            task=task,
            state_w_snpRsp=snp,
            data_0=data_0,
            data_1=data_1,
        )
    )


def write_slot(task: Task, **changes: int) -> SlotState:
    """Direct slot state used only for property samples (no stimulus hops)."""
    state = SlotState(
        valid=1,
        task=task,
        snpVec_0=task.snpVec_0,
        resp=task.resp,
        state_w_datRsp=1,
        state_w_snpRsp=1,
        state_w_compack=1,
        state_w_comp=1,
        state_s_comp=1,
        state_s_urgentRead=1,
        beatValids_0=1,
        beatValids_1=1,
        data_0=1,
        data_1=2,
        is_miss=0,
    )
    return replace(state, **changes)


def with_respinfo(snapshot, index: int, **changes: int):
    slots = list(snapshot.respinfo.slots)
    slots[index] = replace(slots[index], **changes)
    return replace(snapshot, respinfo=replace(snapshot.respinfo, slots=tuple(slots)))


def _imported_modules(path: Path) -> set[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports: set[tuple[int, str]] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update((0, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.add((node.level, node.module or ""))
    return imports


def test_reference_model_dependency_closure_is_pure_python():
    """The model closure must not import native DUT, pins, waveforms or runtime."""
    model_path = Path(model_module.__file__).resolve()
    project_dir = model_path.parent
    env_dir = project_dir / 'env'
    assert _imported_modules(model_path) == {
        (0, "__future__"),
        (0, "dataclasses"),
        (0, "typing"),
        (1, "env.api"),
        (1, "env.transactions"),
    }
    assert _imported_modules(env_dir / "api.py") == {
        (0, "__future__"),
        (0, "dataclasses"),
        (0, "types"),
        (0, "typing"),
        (1, "transactions"),
    }
    assert _imported_modules(env_dir / "transactions.py") == {
        (0, "__future__"),
        (0, "dataclasses"),
        (0, "typing"),
    }
    assert _imported_modules(env_dir / "model.py") == {
        (0, "__future__"),
        (0, "suites.cache.llc.testbenches.response_unit.model"),
    }

    import suites.cache.llc.testbenches.response_unit.env.model as legacy_model

    assert legacy_model.ResponseUnitModel is model_module.ResponseUnitModel
    assert legacy_model.SlotState is model_module.SlotState


# ---------------------------------------------------------------------------
# Reset and quiet outputs
# ---------------------------------------------------------------------------


def test_reset_and_idle_outputs_are_quiet(response_unit_reference_model):
    model = response_unit_reference_model
    snapshot = model.outputs(CycleInputs())
    assert snapshot.txrsp.valid == 0
    assert snapshot.txdat.valid == 0
    assert snapshot.urgentRead.valid == 0
    assert snapshot.respinfo.valid_mask == 0
    assert all(slot.valid == 0 for slot in model.slots)

    for _ in range(3):
        snapshot = model.step(CycleInputs())
        assert snapshot.txrsp.valid == 0
        assert snapshot.txdat.valid == 0
        assert snapshot.urgentRead.valid == 0
        assert snapshot.respinfo.valid_mask == 0
    assert model.cycle == 3

    model.reset()
    assert model.cycle == 0
    assert all(
        slot.valid == 0
        and slot.task.reqID == 0
        and slot.data_0 == 0
        and slot.data_1 == 0
        and slot.beatValids_0 == 0
        and slot.beatValids_1 == 0
        for slot in model.slots
    )


def test_reference_model_fixture_lifecycle_resets_on_normal_and_error_exit():
    lifecycle = reference_model_lifecycle()
    model = next(lifecycle)
    model.step(s4(make_task(reqID=0xCA, txnID=0xCA)))
    assert model.cycle == 1
    assert model.slots[0].valid == 1
    with pytest.raises(StopIteration):
        next(lifecycle)
    assert model.cycle == 0
    assert all(slot.valid == 0 for slot in model.slots)

    lifecycle = reference_model_lifecycle()
    model = next(lifecycle)
    model.step(s4(make_task(reqID=0xCB, txnID=0xCB)))
    assert model.cycle == 1
    assert model.slots[0].valid == 1
    with pytest.raises(RuntimeError, match="fixture body failed"):
        lifecycle.throw(RuntimeError("fixture body failed"))
    assert model.cycle == 0
    assert all(slot.valid == 0 for slot in model.slots)


# ---------------------------------------------------------------------------
# Allocation, response eligibility, handshake and will_free
# ---------------------------------------------------------------------------


def test_s4_write_txrsp_handshake_and_will_free_release():
    model = ResponseUnitModel()
    task = make_task(
        reqID=0x111,
        txnID=0x222,
        chiOpcode=0x00,
        tgtID=0x101,
        srcID=0x202,
        dbID=0x303,
        resp=0b101,
        fwdState=0b011,
        pCrdType=0x9,
    )
    quiet = model.step(s4(task, dat=1, snp=1, compack=1, comp=1, is_miss=1))
    assert quiet.txrsp.valid == 0 and quiet.txdat.valid == 0

    slot = model.slots[0]
    assert (slot.valid, slot.state_w_datRsp, slot.state_w_snpRsp) == (1, 1, 1)
    assert (slot.state_w_compack, slot.state_w_comp, slot.state_s_urgentRead) == (1, 1, 1)
    assert (slot.state_s_comp, slot.beatValids_0, slot.beatValids_1) == (0, 0, 0)
    assert slot.is_miss == 1
    assert slot.snpVec_0 == 1 and slot.resp == 0b101
    assert model.will_free_mask() == 0

    snapshot = model.outputs(CycleInputs())
    assert snapshot.txrsp.valid == 1
    assert snapshot.txrsp.tgtID == 0x101
    assert snapshot.txrsp.srcID == 0x202
    assert snapshot.txrsp.txnID == 0x222
    assert snapshot.txrsp.dbID == 0x303
    assert snapshot.txrsp.chiOpcode == 0x04
    assert snapshot.txrsp.resp == 0b101
    assert snapshot.txrsp.fwdState == 0b011
    assert snapshot.txrsp.pCrdType == 0x9
    assert snapshot.txdat.valid == 0
    assert snapshot.urgentRead.valid == 0
    assert snapshot.respinfo.valid_mask == 0x1
    info = snapshot.respinfo.slot(0)
    assert info.valid == 1
    assert (info.set, info.tag, info.opcode, info.reqID) == (0x123, 0x456, 0x00, 0x111)
    assert (info.w_snpRsp, info.w_compdata, info.w_compack, info.is_miss) == (1, 1, 1, 1)

    # Handshake pairs the pre-edge valid with the ready supplied for this edge.
    handshake = model.step(CycleInputs(ready=ReadyLevels(txrsp=1)))
    assert snapshot_differences(snapshot, handshake) == []
    assert model.will_free_mask() == 0x1
    assert model.slots[0].state_s_comp == 1
    assert model.slots[0].valid == 1  # register clears on this edge, after snapshot

    # will_free suppresses respInfo one cycle before the register clears (P-11).
    released_view = model.outputs(CycleInputs())
    assert released_view.respinfo.slot(0).valid == 0
    assert released_view.txrsp.valid == 0

    model.step(CycleInputs())
    assert model.slots[0].valid == 0
    assert model.slots[0].state_w_datRsp == 0
    after = model.outputs(CycleInputs())
    assert after.respinfo.slot(0).valid == 0
    assert after.txrsp.valid == 0


def test_s6_allocation_forces_state_and_loads_both_data_beats():
    model = ResponseUnitModel()
    task = make_task(
        reqID=0x201,
        txnID=0x202,
        chiOpcode=0x07,
        tgtID=0x11,
        srcID=0x22,
        homeNID=0x33,
        dbID=0x44,
        resp=0b110,
        fwdState=0b001,
    )
    data_0 = 0xD00D
    data_1 = 0xBEEF
    model.step(s6(task, snp=1, data_0=data_0, data_1=data_1))

    slot = model.slots[0]
    assert slot.valid == 1
    assert (slot.state_w_datRsp, slot.state_w_snpRsp, slot.state_w_comp) == (1, 1, 1)
    assert (slot.state_w_compack, slot.is_miss) == (0, 0)
    assert (slot.beatValids_0, slot.beatValids_1) == (1, 1)
    assert (slot.state_s_urgentRead, slot.state_s_comp) == (1, 0)
    assert (slot.data_0, slot.data_1) == (data_0, data_1)
    assert (slot.snpVec_0, slot.resp) == (1, 0b110)

    snapshot = model.outputs(CycleInputs())
    assert snapshot.txdat.valid == 1
    assert snapshot.txrsp.valid == 0  # read opcode selects txdat
    assert snapshot.txdat.tgtID == 0x11
    assert snapshot.txdat.srcID == 0x22
    assert snapshot.txdat.txnID == 0x202
    assert snapshot.txdat.homeNID == 0x33
    assert snapshot.txdat.dbID == 0x44
    assert snapshot.txdat.resp == 0b110
    assert snapshot.txdat.fwdState == 0b001
    assert (snapshot.txdat.data_0, snapshot.txdat.data_1) == (data_0, data_1)
    info = snapshot.respinfo.slot(0)
    assert info.valid == 1
    assert (info.opcode, info.w_snpRsp, info.w_compdata) == (0x07, 1, 1)
    assert (info.w_compack, info.is_miss) == (0, 0)

    # txdat handshake sets s_comp but does NOT free without w_compack.
    model.step(CycleInputs(ready=ReadyLevels(txdat=1)))
    assert model.slots[0].state_s_comp == 1
    assert model.will_free_mask() == 0
    after_txdat = model.outputs(CycleInputs())
    assert after_txdat.txdat.valid == 0
    assert after_txdat.respinfo.slot(0).valid == 1

    # rnRxrsp opcode 0x02 completes the last missing state bit.
    compack_cycle = model.step(
        CycleInputs(rnRxrsp=RnRxrsp(txnID=0x201, opcode=0x02, srcID=0))
    )
    assert compack_cycle.respinfo.slot(0).valid == 1
    assert compack_cycle.respinfo.slot(0).w_compack == 1  # same-cycle comb item
    assert model.slots[0].state_w_compack == 1
    assert model.will_free_mask() == 0x1
    assert model.outputs(CycleInputs()).respinfo.slot(0).valid == 0
    model.step(CycleInputs())
    assert model.slots[0].valid == 0


def test_will_free_requires_all_six_state_bits():
    base_task = make_task()
    base = write_slot(base_task)
    six_bits = (
        "state_w_datRsp",
        "state_w_snpRsp",
        "state_w_compack",
        "state_w_comp",
        "state_s_comp",
        "state_s_urgentRead",
    )

    model = ResponseUnitModel()
    model.slots[0] = replace(base)
    assert model.will_free_mask() == 0x1
    assert model.outputs(CycleInputs()).respinfo.slot(0).valid == 0

    for missing in six_bits:
        model.slots[0] = replace(base, **{missing: 0})
        assert model.will_free_mask() == 0, missing
        snapshot = model.outputs(CycleInputs())
        assert snapshot.respinfo.slot(0).valid == 1, missing
        # An "any bit frees" wrong rule would hide the valid slot.
        wrong = with_respinfo(snapshot, 0, valid=0)
        assert any(
            "respinfo[0].valid" in entry
            for entry in snapshot_differences(snapshot, wrong)
        )


# ---------------------------------------------------------------------------
# Identity, matching and lowest-slot selection
# ---------------------------------------------------------------------------


def test_identity_uses_reqid_not_txnid_and_lowest_slot_wins():
    model = ResponseUnitModel()
    task0 = make_task(reqID=0x111, txnID=0x999, chiOpcode=0x01)
    task1 = make_task(reqID=0x111, txnID=0x888, chiOpcode=0x01)
    model.step(s4(task0))
    model.step(s4(task1))
    assert model.slots[0].valid == 1 and model.slots[1].valid == 1

    # task.txnID is not the slot identity: 0x999 matches nothing.
    model.step(CycleInputs(snRxrsp=SnRxrsp(txnID=0x999, opcode=0x05)))
    assert model.slots[0].state_w_comp == 0
    assert model.slots[1].state_w_comp == 0

    # reqID 0x111 matches both slots; only the lowest slot is updated.
    model.step(CycleInputs(snRxrsp=SnRxrsp(txnID=0x111, opcode=0x05)))
    assert model.slots[0].state_w_comp == 1
    assert model.slots[1].state_w_comp == 0

    # snRxdat likewise updates only slot 0; slot 1 keeps its reset data.
    model.step(
        CycleInputs(snRxdat=SnRxdat(txnID=0x111, opcode=0x04, dataID=0, data=0xAA))
    )
    assert model.slots[0].data_0 == 0xAA
    assert model.slots[0].beatValids_0 == 1
    assert model.slots[0].state_w_datRsp == 0  # pre-beat sum 0 != 1
    assert model.slots[1].data_0 == 0
    assert model.slots[1].beatValids_0 == 0

    # Unknown identity has no side effect.
    model.step(
        CycleInputs(snRxdat=SnRxdat(txnID=0x222, opcode=0x04, dataID=0, data=0xBB))
    )
    assert model.slots[0].data_0 == 0xAA
    assert model.slots[1].data_0 == 0


# ---------------------------------------------------------------------------
# snRxdat beats and w_datRsp recomputation
# ---------------------------------------------------------------------------


def test_snrxdat_beats_and_wdatrsp_pre_sum_rule():
    model = ResponseUnitModel()
    task = make_task(reqID=0x55, txnID=0x77, chiOpcode=0x07, snpVec_0=0)
    model.step(s4(task, dat=0, snp=1, compack=1, comp=1))
    assert model.slots[0].state_w_snpRsp == 1

    model.step(
        CycleInputs(snRxdat=SnRxdat(txnID=0x55, opcode=0x04, dataID=2, data=0xD1))
    )
    slot = model.slots[0]
    assert (slot.beatValids_0, slot.beatValids_1) == (0, 1)
    assert (slot.data_0, slot.data_1) == (0, 0xD1)
    assert slot.state_w_datRsp == 0  # pre-edge sum 0 is not 1
    assert model.outputs(CycleInputs()).txdat.valid == 0

    model.step(
        CycleInputs(snRxdat=SnRxdat(txnID=0x55, opcode=0x04, dataID=0, data=0xD0))
    )
    slot = model.slots[0]
    assert (slot.beatValids_0, slot.beatValids_1) == (1, 1)
    assert (slot.data_0, slot.data_1) == (0xD0, 0xD1)
    assert slot.state_w_datRsp == 1  # exactly one beat was valid before the edge

    snapshot = model.outputs(CycleInputs())
    assert snapshot.txdat.valid == 1
    assert (snapshot.txdat.data_0, snapshot.txdat.data_1) == (0xD0, 0xD1)
    assert snapshot.respinfo.slot(0).w_compdata == 1


def test_duplicate_beat_premature_wdatrsp_and_s4_stale_data():
    model = ResponseUnitModel()
    # Pre-existing data proves s4 allocation retains stale beat contents.
    model.slots[0].data_0 = 0xAAAA
    model.slots[0].data_1 = 0xBBBB
    task = make_task(reqID=0x66, txnID=0x66, chiOpcode=0x07, snpVec_0=0)
    model.step(s4(task, dat=0, snp=1, compack=1, comp=1))
    assert (model.slots[0].data_0, model.slots[0].data_1) == (0xAAAA, 0xBBBB)
    assert (model.slots[0].beatValids_0, model.slots[0].beatValids_1) == (0, 0)

    model.step(
        CycleInputs(snRxdat=SnRxdat(txnID=0x66, opcode=0x04, dataID=2, data=0xCCCC))
    )
    assert model.slots[0].state_w_datRsp == 0

    # Duplicate beat 1: pre-edge beat count is 1, so w_datRsp is set even
    # though beat 0 was never written (R-DATA-SN-PREMATURE / R-WDAT-CLEAR).
    model.step(
        CycleInputs(snRxdat=SnRxdat(txnID=0x66, opcode=0x04, dataID=2, data=0xDDDD))
    )
    slot = model.slots[0]
    assert (slot.beatValids_0, slot.beatValids_1) == (0, 1)
    assert slot.state_w_datRsp == 1
    assert (slot.data_0, slot.data_1) == (0xAAAA, 0xDDDD)
    snapshot = model.outputs(CycleInputs())
    assert snapshot.txdat.valid == 1
    assert (snapshot.txdat.data_0, snapshot.txdat.data_1) == (0xAAAA, 0xDDDD)


def test_wdatrsp_recomputes_instead_of_sticky_or():
    model = ResponseUnitModel()
    task = make_task(reqID=0x67, txnID=0x67, chiOpcode=0x07, snpVec_0=0)
    model.step(s4(task, dat=1, snp=1, compack=1, comp=1))
    assert model.slots[0].state_w_datRsp == 1

    # One single-beat snRxdat sees pre-edge beat sum 0 and therefore clears
    # the previously set w_datRsp; a sticky-OR rule would keep it at 1.
    model.step(
        CycleInputs(snRxdat=SnRxdat(txnID=0x67, opcode=0x04, dataID=2, data=0x1234))
    )
    assert model.slots[0].state_w_datRsp == 0
    snapshot = model.outputs(CycleInputs())
    assert snapshot.txdat.valid == 0
    assert snapshot.respinfo.slot(0).w_compdata == 0
    wrong = with_respinfo(snapshot, 0, w_compdata=1)
    assert any(
        "respinfo[0].w_compdata" in entry
        for entry in snapshot_differences(snapshot, wrong)
    )


# ---------------------------------------------------------------------------
# bypass data priority and read txdat
# ---------------------------------------------------------------------------


def test_bypass_beats_feed_read_txdat():
    model = ResponseUnitModel()
    task = make_task(reqID=0x70, txnID=0x70, chiOpcode=0x07, snpVec_0=0)
    model.step(s4(task, dat=0, snp=1, compack=1, comp=1))

    model.step(CycleInputs(bypass0=Bypass0(txnID=0x70, opcode=0x04, data=0x1111)))
    slot = model.slots[0]
    assert (slot.data_0, slot.beatValids_0, slot.beatValids_1) == (0x1111, 1, 0)
    assert slot.state_w_datRsp == 1
    snapshot = model.outputs(CycleInputs())
    assert snapshot.txdat.valid == 1
    assert (snapshot.txdat.data_0, snapshot.txdat.data_1) == (0x1111, 0)

    model.step(
        CycleInputs(
            bypass1=Bypass1(txnID=0x70, opcode=0x04, dataID=2, data=0x2222)
        )
    )
    slot = model.slots[0]
    assert (slot.data_0, slot.data_1) == (0x1111, 0x2222)
    assert (slot.beatValids_0, slot.beatValids_1) == (1, 1)
    snapshot = model.outputs(CycleInputs())
    assert snapshot.txdat.valid == 1
    assert (snapshot.txdat.data_0, snapshot.txdat.data_1) == (0x1111, 0x2222)


def test_bypass_priority_and_same_cycle_channel_priority():
    # bypassData_1 > bypassData_0 > rnRxdat for the selected beat.
    model = ResponseUnitModel()
    task = make_task(reqID=0x71, txnID=0x71, chiOpcode=0x07, snpVec_0=0)
    model.step(s4(task, dat=0, snp=1, compack=1, comp=1))
    model.step(
        CycleInputs(
            bypass0=Bypass0(txnID=0x71, opcode=0x04, data=0xA0),
            bypass1=Bypass1(txnID=0x71, opcode=0x04, dataID=0, data=0xB0),
            rnRxdat=RnRxdat(
                txnID=0x71, opcode=0x01, resp=0, srcID=0, dataID=0, data=0xC0
            ),
        )
    )
    slot = model.slots[0]
    assert slot.data_0 == 0xB0
    assert slot.beatValids_0 == 1
    assert slot.state_w_datRsp == 1
    assert slot.state_w_snpRsp == 1  # rnRxdat srcID == 0 cleared snoopVec

    # bypassData_0 wins data_0 while rnRxdat writes data_1 in the same cycle.
    model2 = ResponseUnitModel()
    task2 = make_task(reqID=0x72, txnID=0x72, chiOpcode=0x07, snpVec_0=0)
    model2.step(s4(task2, dat=0, snp=1, compack=1, comp=1))
    model2.step(
        CycleInputs(
            bypass0=Bypass0(txnID=0x72, opcode=0x04, data=0xA1),
            rnRxdat=RnRxdat(
                txnID=0x72, opcode=0x01, resp=0, srcID=0, dataID=2, data=0xC1
            ),
        )
    )
    slot2 = model2.slots[0]
    assert (slot2.data_0, slot2.data_1) == (0xA1, 0xC1)
    assert (slot2.beatValids_0, slot2.beatValids_1) == (1, 1)
    assert slot2.state_w_datRsp == 1


# ---------------------------------------------------------------------------
# rnRxdat / rnRxrsp / completion acknowledgement
# ---------------------------------------------------------------------------


def test_rnrxdat_beat_completion_and_error_rules():
    # Read-unique opcode 0x07: error response sets resp bit 0x04, w_comp kept.
    model = ResponseUnitModel()
    task = make_task(reqID=0x80, txnID=0x80, chiOpcode=0x07, snpVec_0=1, resp=0b011)
    model.step(s4(task, dat=0, snp=0, compack=1, comp=1))
    model.step(
        CycleInputs(
            rnRxdat=RnRxdat(
                txnID=0x80, opcode=0x01, resp=0b100, srcID=0, dataID=0, data=0x111
            )
        )
    )
    slot = model.slots[0]
    assert slot.resp == 0b111
    assert slot.state_w_comp == 1
    assert slot.state_w_datRsp == 0
    assert (slot.beatValids_0, slot.beatValids_1) == (1, 0)
    assert slot.snpVec_0 == 0 and slot.state_w_snpRsp == 1
    model.step(
        CycleInputs(
            rnRxdat=RnRxdat(
                txnID=0x80, opcode=0x01, resp=0, srcID=0, dataID=2, data=0x222
            )
        )
    )
    slot = model.slots[0]
    assert slot.state_w_datRsp == 1
    assert (slot.beatValids_0, slot.beatValids_1) == (1, 1)
    assert slot.resp == 0b111
    snapshot = model.outputs(CycleInputs())
    assert snapshot.txdat.valid == 1
    assert snapshot.txdat.resp == 0b111
    assert (snapshot.txdat.data_0, snapshot.txdat.data_1) == (0x111, 0x222)

    # Opcode 0x09: error response suppresses w_comp and keeps resp.
    model_b = ResponseUnitModel()
    task_b = make_task(reqID=0x85, txnID=0x85, chiOpcode=0x09, snpVec_0=1, resp=0b011)
    model_b.step(s4(task_b, dat=1, snp=1, compack=1, comp=1))
    model_b.step(
        CycleInputs(
            rnRxdat=RnRxdat(
                txnID=0x85, opcode=0x01, resp=0b100, srcID=0, dataID=0, data=0x111
            )
        )
    )
    slot_b = model_b.slots[0]
    assert slot_b.state_w_comp == 0
    assert slot_b.resp == 0b011
    assert slot_b.state_w_datRsp == 0
    assert slot_b.beatValids_0 == 1
    assert slot_b.snpVec_0 == 0 and slot_b.state_w_snpRsp == 1

    # Other opcode 0x00: error response neither modifies resp nor w_comp.
    model_c = ResponseUnitModel()
    task_c = make_task(reqID=0x86, txnID=0x86, chiOpcode=0x00, snpVec_0=1, resp=0b011)
    model_c.step(s4(task_c, dat=1, snp=1, compack=1, comp=1))
    model_c.step(
        CycleInputs(
            rnRxdat=RnRxdat(
                txnID=0x86, opcode=0x01, resp=0b100, srcID=0, dataID=0, data=0x111
            )
        )
    )
    slot_c = model_c.slots[0]
    assert slot_c.state_w_comp == 1
    assert slot_c.resp == 0b011
    assert slot_c.state_w_datRsp == 0
    assert slot_c.beatValids_0 == 1


def test_rnrxdat_requires_replsnps_zero():
    model = ResponseUnitModel()
    task = make_task(reqID=0x88, txnID=0x88, replSnp=1, chiOpcode=0x07, snpVec_0=1)
    model.step(s4(task, dat=0, snp=0, compack=1, comp=1))
    model.step(
        CycleInputs(
            rnRxdat=RnRxdat(
                txnID=0x88, opcode=0x01, resp=0b100, srcID=5, dataID=0, data=0x333
            )
        )
    )
    slot = model.slots[0]
    assert slot.data_0 == 0
    assert slot.beatValids_0 == 0
    assert slot.state_w_datRsp == 0
    assert slot.snpVec_0 == 1
    assert slot.state_w_snpRsp == 0
    assert slot.resp == 0b011
    assert slot.state_w_comp == 1


def test_rnrxrsp_snoop_filter_compack_and_respinfo_combination():
    # Snoop acknowledgement updates the lowest slot with w_snpRsp == 0 and
    # recomputes s_urgentRead from pre-edge beats/w_datRsp and new snoop bit.
    model = ResponseUnitModel()
    task = make_task(
        reqID=0x90, txnID=0x666, chiOpcode=0x07, snpVec_0=1, resp=0b011
    )
    model.step(s4(task, dat=0, snp=0, compack=1, comp=1))
    pre = model.outputs(CycleInputs())
    assert pre.urgentRead.valid == 0
    model.step(CycleInputs(rnRxrsp=RnRxrsp(txnID=0x90, opcode=0x01, srcID=0)))
    slot = model.slots[0]
    assert slot.snpVec_0 == 0 and slot.state_w_snpRsp == 1
    assert slot.state_s_urgentRead == 0
    urgent = model.outputs(CycleInputs())
    assert urgent.urgentRead.valid == 1
    assert urgent.urgentRead.set == 0x123
    assert urgent.urgentRead.bank == 1
    assert urgent.urgentRead.tag == 0x456
    assert urgent.urgentRead.tgtID == 0x111
    assert urgent.urgentRead.srcID == 0x222
    assert urgent.urgentRead.txnID == 0x90  # urgent payload carries task.reqID
    assert urgent.urgentRead.pCrdType == 0xA
    assert urgent.txdat.valid == 0

    model.step(CycleInputs(ready=ReadyLevels(urgentRead=1)))
    assert model.slots[0].state_s_urgentRead == 1
    assert model.outputs(CycleInputs()).urgentRead.valid == 0

    # Two slots share reqID; only the one with w_snpRsp == 0 is updated.
    model2 = ResponseUnitModel()
    model2.step(
        s4(make_task(reqID=0xA0, txnID=0xA0, chiOpcode=0x07, snpVec_0=1),
           snp=1, compack=0, comp=0)
    )
    model2.step(
        s4(make_task(reqID=0xA0, txnID=0xA0, chiOpcode=0x07, snpVec_0=1),
           snp=0, compack=0, comp=0)
    )
    assert (model2.slots[0].state_w_snpRsp, model2.slots[1].state_w_snpRsp) == (1, 0)
    model2.step(CycleInputs(rnRxrsp=RnRxrsp(txnID=0xA0, opcode=0x01, srcID=0)))
    assert model2.slots[0].snpVec_0 == 1
    assert model2.slots[0].state_w_snpRsp == 1
    assert model2.slots[0].state_s_urgentRead == 1
    assert model2.slots[1].snpVec_0 == 0
    assert model2.slots[1].state_w_snpRsp == 1
    assert model2.slots[1].state_s_urgentRead == 0
    ur = model2.outputs(CycleInputs())
    assert ur.urgentRead.valid == 1
    assert ur.urgentRead.txnID == 0xA0

    # Compack: precondition w_datRsp & s_comp & ~w_compack; same-cycle comb
    # w_compack is exposed in respInfo even before the register update.
    model3 = ResponseUnitModel()
    task_b = make_task(reqID=0xB0, txnID=0xB0, chiOpcode=0x00, snpVec_0=0)
    model3.step(s4(task_b, dat=1, snp=1, compack=0, comp=1))
    pre_txrsp = model3.outputs(CycleInputs())
    assert pre_txrsp.txrsp.valid == 1
    assert pre_txrsp.respinfo.slot(0).w_compack == 0
    model3.step(CycleInputs(ready=ReadyLevels(txrsp=1)))
    assert model3.slots[0].state_s_comp == 1
    assert model3.will_free_mask() == 0

    compack_cycle = model3.step(
        CycleInputs(rnRxrsp=RnRxrsp(txnID=0xB0, opcode=0x02, srcID=0))
    )
    assert compack_cycle.txrsp.valid == 0
    assert compack_cycle.respinfo.slot(0).valid == 1  # will_free uses stored 0
    assert compack_cycle.respinfo.slot(0).w_compack == 1
    assert model3.slots[0].state_w_compack == 1
    assert model3.will_free_mask() == 1
    assert model3.outputs(CycleInputs()).respinfo.slot(0).valid == 0
    model3.step(CycleInputs())
    assert model3.slots[0].valid == 0
    assert model3.slots[0].task.reqID == 0xB0

    # S-INFO-COMPACK-OBS: the combinational item ignores slot validity.
    stale = model3.outputs(
        CycleInputs(rnRxrsp=RnRxrsp(txnID=0xB0, opcode=0x02, srcID=0))
    )
    assert stale.respinfo.slot(0).valid == 0
    assert stale.respinfo.slot(0).w_compack == 1


# ---------------------------------------------------------------------------
# Combined rnRxdat + rnRxrsp snoop update
# ---------------------------------------------------------------------------


def test_combined_rnrxdat_rnrxrsp_snoop_update():
    def read_slot(req_id: int) -> CycleInputs:
        task = make_task(reqID=req_id, txnID=req_id, chiOpcode=0x07, snpVec_0=1)
        return s4(task, dat=0, snp=0, compack=1, comp=1)

    # Both srcIDs non-zero: snoop vector survives (1 & 1 & 1), w_snpRsp == 0.
    model = ResponseUnitModel()
    model.step(read_slot(0xC0))
    model.step(
        CycleInputs(
            rnRxdat=RnRxdat(
                txnID=0xC0, opcode=0x01, resp=0, srcID=5, dataID=0, data=0xA0
            ),
            rnRxrsp=RnRxrsp(txnID=0xC0, opcode=0x01, srcID=6),
        )
    )
    slot = model.slots[0]
    assert slot.snpVec_0 == 1 and slot.state_w_snpRsp == 0
    assert slot.state_s_urgentRead == 1
    assert slot.beatValids_0 == 1 and slot.data_0 == 0xA0
    assert slot.state_w_datRsp == 0

    # rnRxdat srcID=5, rnRxrsp srcID=0: combined clears snoop vector and
    # s_urgentRead.  A wrong rnRxdat-only rule would keep snpVec=1 and
    # s_urgentRead=1.
    model2 = ResponseUnitModel()
    model2.step(read_slot(0xC1))
    model2.step(
        CycleInputs(
            rnRxdat=RnRxdat(
                txnID=0xC1, opcode=0x01, resp=0, srcID=5, dataID=0, data=0xA1
            ),
            rnRxrsp=RnRxrsp(txnID=0xC1, opcode=0x01, srcID=0),
        )
    )
    slot2 = model2.slots[0]
    assert slot2.snpVec_0 == 0 and slot2.state_w_snpRsp == 1
    assert slot2.state_s_urgentRead == 0
    assert slot2.beatValids_0 == 1 and slot2.data_0 == 0xA1
    assert slot2.state_w_datRsp == 0
    assert (slot2.snpVec_0, slot2.state_s_urgentRead) != (1, 1)

    # rnRxdat srcID=0, rnRxrsp srcID=5: combined clears snoop vector but the
    # urgent recomputation uses rnRxrsp.srcID only, so s_urgentRead stays 1.
    # A wrong rnRxrsp-only rule would keep snpVec=1 (w_snpRsp=0).
    model3 = ResponseUnitModel()
    model3.step(read_slot(0xC2))
    model3.step(
        CycleInputs(
            rnRxdat=RnRxdat(
                txnID=0xC2, opcode=0x01, resp=0, srcID=0, dataID=0, data=0xA2
            ),
            rnRxrsp=RnRxrsp(txnID=0xC2, opcode=0x01, srcID=5),
        )
    )
    slot3 = model3.slots[0]
    assert slot3.snpVec_0 == 0 and slot3.state_w_snpRsp == 1
    assert slot3.state_s_urgentRead == 1
    assert slot3.beatValids_0 == 1 and slot3.data_0 == 0xA2
    assert slot3.state_w_snpRsp != 0

    # Different transaction IDs: no combined update, rnRxdat alone applies.
    model4 = ResponseUnitModel()
    model4.step(read_slot(0xC3))
    model4.step(
        CycleInputs(
            rnRxdat=RnRxdat(
                txnID=0xC3, opcode=0x01, resp=0, srcID=5, dataID=0, data=0xA3
            ),
            rnRxrsp=RnRxrsp(txnID=0xC4, opcode=0x01, srcID=0),
        )
    )
    slot4 = model4.slots[0]
    assert slot4.snpVec_0 == 1 and slot4.state_w_snpRsp == 0
    assert slot4.state_s_urgentRead == 1
    assert slot4.data_0 == 0xA3


def test_combined_snoop_ignores_replsnps_but_data_and_error_are_gated():
    model = ResponseUnitModel()
    task = make_task(
        reqID=0xD0,
        txnID=0xD0,
        chiOpcode=0x07,
        replSnp=1,
        snpVec_0=1,
        resp=0b011,
    )
    model.step(s4(task, dat=0, snp=0, compack=1, comp=1))
    assert model.slots[0].state_w_snpRsp == 0
    assert model.slots[0].state_w_datRsp == 0

    # Both rn inputs qualify for the combined snoop reduction, but replSnp=1
    # blocks rnRxdat's data, beat-valid, and error-response paths.  A wrong
    # implementation that also gates the combined snoop branch would retain
    # snpVec=1 and leave w_snpRsp=0.
    model.step(
        CycleInputs(
            rnRxdat=RnRxdat(
                txnID=0xD0,
                opcode=0x01,
                resp=0b100,
                srcID=0,
                dataID=0,
                data=0xA5A5,
            ),
            rnRxrsp=RnRxrsp(txnID=0xD0, opcode=0x01, srcID=5),
        )
    )
    slot = model.slots[0]
    assert slot.snpVec_0 == 0 and slot.state_w_snpRsp == 1
    assert slot.state_s_urgentRead == 1  # urgent uses the rnRxrsp-only vector
    assert slot.data_0 == 0 and slot.beatValids_0 == 0
    assert slot.state_w_datRsp == 0
    assert slot.resp == 0b011
    assert slot.state_w_comp == 1

    snapshot = model.outputs(CycleInputs())
    assert snapshot.respinfo.slot(0).valid == 1
    assert snapshot.respinfo.slot(0).w_snpRsp == 1
    assert snapshot.respinfo.slot(0).w_compdata == 0
    assert snapshot.urgentRead.valid == 0
    wrong_gated_snoop = with_respinfo(snapshot, 0, w_snpRsp=0)
    assert any(
        "respinfo[0].w_snpRsp" in entry
        for entry in snapshot_differences(snapshot, wrong_gated_snoop)
    )


# ---------------------------------------------------------------------------
# Allocation selection, full slots, round-robin and urgentRead
# ---------------------------------------------------------------------------


def test_allocation_selection_and_full_slot_drop():
    # Full 16 slots: both allocation channels are silently dropped.
    model = ResponseUnitModel()
    for index in range(16):
        model.step(s4(make_task(reqID=0x10 + index, txnID=0x10 + index)))
    assert [slot.task.reqID for slot in model.slots] == [0x10 + i for i in range(16)]
    assert all(slot.valid == 1 for slot in model.slots)

    model.step(s4(make_task(reqID=0x99, txnID=0x99)))
    assert [slot.task.reqID for slot in model.slots] == [0x10 + i for i in range(16)]
    model.step(
        s6(make_task(reqID=0xAA, txnID=0xAA, chiOpcode=0x07), snp=1, data_0=1, data_1=2)
    )
    assert [slot.task.reqID for slot in model.slots] == [0x10 + i for i in range(16)]
    assert all(slot.data_0 == 0 for slot in model.slots)

    # 14 occupied: alloc_s6 claims the lowest free slot (14), alloc_s4 the next (15).
    model2 = ResponseUnitModel()
    for index in range(14):
        model2.step(s4(make_task(reqID=0x20 + index, txnID=0x20 + index)))
    s6_task = make_task(
        reqID=0xF6, txnID=0xF6, chiOpcode=0x07, snpVec_0=1, resp=0b110
    )
    s4_task = make_task(reqID=0xF4, txnID=0xF4, chiOpcode=0x00, snpVec_0=0)
    model2.step(
        CycleInputs(
            s4=AllocS4(
                task=s4_task,
                state_w_datRsp=0,
                state_w_snpRsp=0,
                state_w_compack=0,
                state_w_comp=0,
                is_miss=0,
            ),
            s6=AllocS6(
                task=s6_task,
                state_w_snpRsp=1,
                data_0=0xD0,
                data_1=0xD1,
            ),
        )
    )
    slot14 = model2.slots[14]
    slot15 = model2.slots[15]
    assert slot14.task.reqID == 0xF6
    assert (slot14.valid, slot14.state_w_datRsp, slot14.state_w_snpRsp) == (1, 1, 1)
    assert (slot14.state_w_comp, slot14.state_w_compack, slot14.is_miss) == (1, 0, 0)
    assert (slot14.beatValids_0, slot14.beatValids_1) == (1, 1)
    assert (slot14.data_0, slot14.data_1) == (0xD0, 0xD1)
    assert (slot14.state_s_urgentRead, slot14.state_s_comp) == (1, 0)
    assert slot15.task.reqID == 0xF4
    assert (slot15.valid, slot15.state_w_datRsp, slot15.state_w_snpRsp) == (1, 0, 0)
    assert (slot15.state_w_comp, slot15.state_w_compack, slot15.is_miss) == (0, 0, 0)
    assert (slot15.beatValids_0, slot15.beatValids_1) == (0, 0)
    assert (slot15.data_0, slot15.data_1) == (0, 0)

    # 15 occupied: only alloc_s6 gets the last slot; alloc_s4 is dropped.
    model3 = ResponseUnitModel()
    for index in range(15):
        model3.step(s4(make_task(reqID=0x30 + index, txnID=0x30 + index)))
    model3.step(
        CycleInputs(
            s4=AllocS4(
                task=make_task(reqID=0xF5, txnID=0xF5),
                state_w_datRsp=0,
                state_w_snpRsp=0,
                state_w_compack=0,
                state_w_comp=0,
                is_miss=0,
            ),
            s6=AllocS6(
                task=make_task(reqID=0xF7, txnID=0xF7, chiOpcode=0x07),
                state_w_snpRsp=1,
                data_0=0x77,
                data_1=0x78,
            ),
        )
    )
    assert model3.slots[15].task.reqID == 0xF7
    assert model3.slots[15].data_0 == 0x77
    assert all(slot.task.reqID != 0xF5 for slot in model3.slots)


def test_txrsp_round_robin_pointer_and_metadata_are_independent():
    model = ResponseUnitModel()
    for index in range(4):
        req = 0xE0 + index
        model.step(
            s4(
                make_task(reqID=req, txnID=req, chiOpcode=0x00),
                dat=1,
                snp=1,
                compack=1,
                comp=1,
            )
        )
    first = model.outputs(CycleInputs())
    assert first.txrsp.valid == 1 and first.txrsp.txnID == 0xE0

    model.step(CycleInputs(ready=ReadyLevels(txrsp=1)))
    assert model.slots[0].valid == 1
    assert model.will_free_mask() == 0x1
    assert model.txrsp_arbiter == ArbiterState(pending_mask=0b1110, rr_grant_mask=0xFFFE)

    # will_free is visible in respInfo during the cycle before the register clears.
    released = model.step(CycleInputs())
    assert released.respinfo.slots[0].valid == 0
    assert model.slots[0].valid == 0
    assert model.txrsp_arbiter == ArbiterState(pending_mask=0b1110, rr_grant_mask=0xFFFE)

    # Reallocate slot 0 while pending slots 1..3 exist: the new slot must wait.
    model.step(
        s4(
            make_task(reqID=0xE4, txnID=0xE4, chiOpcode=0x00),
            dat=1,
            snp=1,
            compack=1,
            comp=1,
        )
    )
    expected = model.outputs(CycleInputs())
    assert expected.txrsp.valid == 1 and expected.txrsp.txnID == 0xE1

    model.step(CycleInputs(ready=ReadyLevels(txrsp=1)))
    assert model.txrsp_arbiter == ArbiterState(pending_mask=0b1101, rr_grant_mask=0xFFFC)
    assert model.outputs(CycleInputs()).txrsp.txnID == 0xE2

    model.step(CycleInputs(ready=ReadyLevels(txrsp=1)))
    assert model.txrsp_arbiter == ArbiterState(pending_mask=0b1001, rr_grant_mask=0xFFF8)
    assert model.outputs(CycleInputs()).txrsp.txnID == 0xE3

    model.step(CycleInputs(ready=ReadyLevels(txrsp=1)))
    assert model.txrsp_arbiter == ArbiterState(pending_mask=0b0001, rr_grant_mask=0xFFF0)
    assert model.outputs(CycleInputs()).txrsp.txnID == 0xE4

    # ready == 0 leaves the arbiter state and selection untouched.
    backpressured = model.step(CycleInputs(ready=ReadyLevels()))
    assert backpressured.txrsp.txnID == 0xE4
    assert model.txrsp_arbiter == ArbiterState(pending_mask=0b0001, rr_grant_mask=0xFFF0)
    assert model.outputs(CycleInputs()).txrsp.txnID == 0xE4

    model.step(CycleInputs(ready=ReadyLevels(txrsp=1)))
    assert model.outputs(CycleInputs()).txrsp.valid == 0

    # txdat has its own arbiter state: a txdat handshake does not advance txrsp.
    model2 = ResponseUnitModel()
    model2.step(
        s4(
            make_task(reqID=0xF0, txnID=0xF0, chiOpcode=0x00),
            dat=1,
            snp=1,
            compack=1,
            comp=1,
        )
    )
    model2.step(
        s4(
            make_task(reqID=0xF1, txnID=0xF1, chiOpcode=0x07),
            dat=1,
            snp=1,
            compack=1,
            comp=1,
        )
    )
    both = model2.outputs(CycleInputs())
    assert both.txrsp.valid == 1 and both.txrsp.txnID == 0xF0
    assert both.txdat.valid == 1 and both.txdat.txnID == 0xF1
    model2.step(CycleInputs(ready=ReadyLevels(txdat=1)))
    assert model2.slots[1].valid == 1
    assert model2.will_free_mask() == 0x2
    assert model2.txrsp_arbiter == ArbiterState()
    assert model2.outputs(CycleInputs()).txrsp.txnID == 0xF0
    model2.step(CycleInputs())
    assert model2.slots[1].valid == 0
    assert model2.txrsp_arbiter == ArbiterState()
    assert model2.outputs(CycleInputs()).txrsp.txnID == 0xF0
    model2.step(CycleInputs(ready=ReadyLevels(txrsp=1)))
    assert model2.outputs(CycleInputs()).txrsp.valid == 0


def test_urgent_read_lowest_eligible_slot_and_handshake():
    model = ResponseUnitModel()
    # Allocate slot 0 (s_urgentRead forced to 1), then clear it via rnRxrsp.
    model.step(
        s4(make_task(reqID=0x1A, txnID=0x1A, chiOpcode=0x07, snpVec_0=0),
           dat=0, snp=0, compack=0, comp=0)
    )
    assert model.slots[0].state_s_urgentRead == 1
    model.step(CycleInputs(rnRxrsp=RnRxrsp(txnID=0x1A, opcode=0x01, srcID=0)))
    assert model.slots[0].state_s_urgentRead == 0

    # Allocate slot 1 with the same state, then give it a different reqID.
    model.step(
        s4(make_task(reqID=0x1B, txnID=0x1B, chiOpcode=0x07, snpVec_0=0),
           dat=0, snp=0, compack=0, comp=0)
    )
    model.step(CycleInputs(rnRxrsp=RnRxrsp(txnID=0x1B, opcode=0x01, srcID=0)))
    assert (model.slots[0].state_s_urgentRead, model.slots[1].state_s_urgentRead) == (0, 0)

    urgent = model.outputs(CycleInputs())
    assert urgent.urgentRead.valid == 1
    assert urgent.urgentRead.txnID == 0x1A  # lowest eligible slot

    model.step(CycleInputs(ready=ReadyLevels(urgentRead=1)))
    assert model.slots[0].state_s_urgentRead == 1
    urgent = model.outputs(CycleInputs())
    assert urgent.urgentRead.valid == 1
    assert urgent.urgentRead.txnID == 0x1B

    model.step(CycleInputs(ready=ReadyLevels(urgentRead=1)))
    assert model.outputs(CycleInputs()).urgentRead.valid == 0


# ---------------------------------------------------------------------------
# Cross-check with the pre-existing API expectations (no DUT)
# ---------------------------------------------------------------------------


def test_model_agrees_with_api_expectations(response_unit_reference_model):
    req = minimal_response_request()
    expected_info = expected_respinfo_after_alloc(req)
    model = response_unit_reference_model
    model.step(req.to_cycle_inputs())
    snapshot = model.outputs(CycleInputs())
    actual_info = {
        name: getattr(snapshot.respinfo.slot(0), name)
        for name in expected_info.as_dict()
    }
    assert actual_info == expected_info.as_dict()

    expected_rsp = expected_txrsp(req.fields["task"], is_miss=0)
    actual_rsp = {
        name: getattr(snapshot.txrsp, name) for name in expected_rsp.fields
    }
    assert actual_rsp == dict(expected_rsp.fields)

    alloc_req, data_req = minimal_read_requests()
    model2 = ResponseUnitModel()
    model2.step(alloc_req.to_cycle_inputs())
    after_alloc = model2.outputs(CycleInputs())
    expected_read_info = expected_respinfo_after_alloc(alloc_req)
    actual_read_info = {
        name: getattr(after_alloc.respinfo.slot(0), name)
        for name in expected_read_info.as_dict()
    }
    assert actual_read_info == expected_read_info.as_dict()

    model2.step(data_req.to_cycle_inputs())
    read_snapshot = model2.outputs(CycleInputs())
    expected_data = expected_txdat(
        alloc_req.fields["task"], data_0=0xD00D, data_1=0
    )
    actual_data = {
        name: getattr(read_snapshot.txdat, name) for name in expected_data.fields
    }
    assert actual_data == dict(expected_data.fields)

    for original in (0x00, 0x1B, 0x17, 0x42):
        for is_miss in (0, 1):
            m = ResponseUnitModel()
            task = make_task(
                reqID=0x77, txnID=0x77, chiOpcode=original, resp=0b011
            )
            m.step(
                s4(task, dat=1, snp=1, compack=1, comp=1, is_miss=is_miss)
            )
            out = m.outputs(CycleInputs())
            assert out.txrsp.valid == 1
            assert out.txrsp.chiOpcode == txrsp_chi_opcode(original, is_miss)

    for read_opcode in (0x07, 0x26):
        m = ResponseUnitModel()
        task = make_task(reqID=0x78, txnID=0x78, chiOpcode=read_opcode)
        m.step(s4(task, dat=1, snp=1, compack=1, comp=1))
        out = m.outputs(CycleInputs())
        assert out.txdat.valid == 1
        assert out.txrsp.valid == 0


# ---------------------------------------------------------------------------
# Discriminating negative samples (wrong rules must be rejected)
# ---------------------------------------------------------------------------


def test_snapshot_differences_rejects_wrong_rule_predictions(response_unit_reference_model):
    model = response_unit_reference_model
    task = make_task(
        reqID=0x123, txnID=0x456, chiOpcode=0x00, resp=0b011, tgtID=0x11, srcID=0x22
    )
    model.step(s4(task, dat=1, snp=1, compack=1, comp=1))
    snapshot = model.outputs(CycleInputs())
    assert snapshot.txrsp.valid == 1
    assert snapshot_differences(snapshot, snapshot) == []

    wrong_opcode = replace(snapshot, txrsp=replace(snapshot.txrsp, chiOpcode=0x05))
    assert any(
        "txrsp.chiOpcode" in entry
        for entry in snapshot_differences(snapshot, wrong_opcode)
    )

    wrong_txn = replace(snapshot, txrsp=replace(snapshot.txrsp, txnID=0x457))
    assert any(
        "txrsp.txnID" in entry
        for entry in snapshot_differences(snapshot, wrong_txn)
    )

    wrong_valid = replace(snapshot, txdat=replace(snapshot.txdat, valid=1))
    assert any(
        "txdat.valid" in entry
        for entry in snapshot_differences(snapshot, wrong_valid)
    )

    wrong_slot = with_respinfo(snapshot, 0, valid=0)
    assert any(
        "respinfo[0].valid" in entry
        for entry in snapshot_differences(snapshot, wrong_slot)
    )

    # Invalid channels/slots are masked unless explicitly requested.
    quiet = ResponseUnitModel().outputs(CycleInputs())
    quiet_mutated = replace(
        quiet,
        txdat=replace(quiet.txdat, data_0=1, data_1=2),
        urgentRead=replace(quiet.urgentRead, tag=7),
    )
    assert snapshot_differences(quiet, quiet_mutated) == []
    assert snapshot_differences(
        quiet, quiet_mutated, include_invalid_payload=True
    )

    # Wrong will_free rule: freeing on one bit instead of all six.
    model2 = ResponseUnitModel()
    model2.slots[0] = replace(
        write_slot(make_task()),
        state_w_snpRsp=0,
        state_w_compack=0,
        state_w_comp=0,
        state_s_comp=0,
        state_s_urgentRead=0,
    )
    assert model2.will_free_mask() == 0
    free_view = model2.outputs(CycleInputs())
    assert free_view.respinfo.slot(0).valid == 1
    wrong_free = with_respinfo(free_view, 0, valid=0)
    assert any(
        "respinfo[0].valid" in entry
        for entry in snapshot_differences(free_view, wrong_free)
    )

    # Wrong data source priority: bypassData_0 instead of bypassData_1 on data_0.
    model3 = ResponseUnitModel()
    task3 = make_task(reqID=0x71, txnID=0x71, chiOpcode=0x07, snpVec_0=0)
    model3.step(s4(task3, dat=0, snp=1, compack=1, comp=1))
    model3.step(
        CycleInputs(
            bypass0=Bypass0(txnID=0x71, opcode=0x04, data=0xA0),
            bypass1=Bypass1(txnID=0x71, opcode=0x04, dataID=0, data=0xB0),
        )
    )
    good = model3.outputs(CycleInputs())
    assert good.txdat.valid == 1 and good.txdat.data_0 == 0xB0
    wrong_priority = replace(good, txdat=replace(good.txdat, data_0=0xA0))
    assert any(
        "txdat.data_0" in entry
        for entry in snapshot_differences(good, wrong_priority)
    )

    # Wrong allocation order: s4 taking slot 14 before s6.
    model4 = ResponseUnitModel()
    for index in range(14):
        model4.step(s4(make_task(reqID=0x20 + index, txnID=0x20 + index)))
    model4.step(
        CycleInputs(
            s4=AllocS4(
                task=make_task(reqID=0xF4, txnID=0xF4),
                state_w_datRsp=0,
                state_w_snpRsp=0,
                state_w_compack=0,
                state_w_comp=0,
                is_miss=0,
            ),
            s6=AllocS6(
                task=make_task(reqID=0xF6, txnID=0xF6, chiOpcode=0x07),
                state_w_snpRsp=1,
                data_0=0,
                data_1=0,
            ),
        )
    )
    correct_alloc = model4.outputs(CycleInputs())
    assert correct_alloc.respinfo.slot(14).reqID == 0xF6
    wrong_alloc = with_respinfo(correct_alloc, 14, reqID=0xF4)
    assert any(
        "respinfo[14].reqID" in entry
        for entry in snapshot_differences(correct_alloc, wrong_alloc)
    )

    # Wrong arbiter: fixed priority would keep selecting slot 0 after it won.
    model5 = ResponseUnitModel()
    for index in range(2):
        req = 0xE0 + index
        model5.step(
            s4(make_task(reqID=req, txnID=req, chiOpcode=0x00),
               dat=1, snp=1, compack=1, comp=1)
        )
    model5.step(CycleInputs(ready=ReadyLevels(txrsp=1)))
    correct_rr = model5.outputs(CycleInputs())
    assert correct_rr.txrsp.valid == 1 and correct_rr.txrsp.txnID == 0xE1
    wrong_rr = replace(correct_rr, txrsp=replace(correct_rr.txrsp, txnID=0xE0))
    assert any(
        "txrsp.txnID" in entry
        for entry in snapshot_differences(correct_rr, wrong_rr)
    )
