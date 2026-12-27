"""Real-DUT FG-OUTPUT / FG-URGENT scenario tests (stage 14.1).

Covers txrsp/txdat qualification and payload, the two independent round-robin
arbiters, backpressure observation, and the urgentRead recalculation/priority/
handshake/allocate-guard paths.  Every check compares the real DUT snapshot with
the independent ``ResponseUnitModel`` through ``ut_check`` and each flow closes
the six completion bits and releases its slot(s) in a bounded window.
"""

import pytest

from suites.cache.llc.testbenches.response_unit.env import (
    CycleInputs,
    ReadyLevels,
    TxdatOut,
    TxrspOut,
    UrgentOut,
)
from suites.cache.llc.testbenches.response_unit.tests.scenario_support import (
    ScenarioHarness,
    compack_release,
    make_task,
    preload_read_slot_old_data,
    rn_dat,
    rn_rsp,
    s4,
    s6,
    sn_rsp,
)


def _txrsp_expected(task, chi_opcode: int) -> TxrspOut:
    return TxrspOut(
        valid=1,
        tgtID=task.tgtID,
        srcID=task.srcID,
        txnID=task.txnID,
        dbID=task.dbID,
        chiOpcode=chi_opcode,
        resp=task.resp,
        fwdState=task.fwdState,
        pCrdType=task.pCrdType,
    )


def _txdat_expected(task, data_0: int, data_1: int) -> TxdatOut:
    return TxdatOut(
        valid=1,
        tgtID=task.tgtID,
        srcID=task.srcID,
        txnID=task.txnID,
        homeNID=task.homeNID,
        dbID=task.dbID,
        resp=task.resp,
        fwdState=task.fwdState,
        data_0=data_0,
        data_1=data_1,
    )


def _urgent_expected(task) -> UrgentOut:
    return UrgentOut(
        valid=1,
        set=task.set,
        bank=task.bank,
        tag=task.tag,
        tgtID=task.tgtID,
        srcID=task.srcID,
        txnID=task.reqID,
        pCrdType=task.pCrdType,
    )


async def _apply(h: ScenarioHarness, inputs: CycleInputs):
    await h.cycle(inputs)
    return await h.cycle()


# ---------------------------------------------------------------------------
# S-TX-RSP
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-TX-RSP")
async def test_txrsp_qualify_map_fields_nocompack_and_handshake(response_unit_env):
    """M-TXRSP-QUALIFY/MAP/FIELDS/NOCOMPACK/HANDSHAKE on non-read slots."""
    h = ScenarioHarness(response_unit_env)
    cases = (
        (0x1B, 0, 0x05, "1b"),
        (0x17, 0, 0x05, "17"),
        (0x42, 1, 0x05, "42_miss"),
        (0x42, 0, 0x04, "other"),
        (0x00, 0, 0x04, "other"),
    )
    for index, (opcode, is_miss, mapped, outcome) in enumerate(cases):
        await h.reset()
        req_id = 0x820 + index
        task = make_task(
            req_id,
            opcode=opcode,
            txnID=0x830 + index,
            tgtID=0x125,
            srcID=0x2A5,
            dbID=0xABC,
            resp=0b101,
            fwdState=0b110,
            pCrdType=0x9,
        )
        await h.cycle(
            CycleInputs(
                s4=s4(task, dat=1, snp=1, compack=0, comp=1, is_miss=is_miss)
            )
        )
        exp, act = await h.cycle()
        h.compare("M-TXRSP-QUALIFY", exp, act)
        h.compare("M-TXRSP-MAP", exp, act, outcome=outcome)
        h.compare("M-TXRSP-FIELDS", exp, act)
        h.compare("M-TXRSP-NOCOMPACK", exp, act)
        expected = _txrsp_expected(task, mapped)
        assert act.txrsp == expected
        assert act.txdat.valid == 0
        assert act.respinfo.slot(0).w_compack == 0

        exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
        h.compare("M-TXRSP-HANDSHAKE", exp, act)
        assert act.txrsp == expected
        exp, act = await h.cycle()
        assert act.txrsp.valid == 0

        final = await compack_release(h, req_id, 0)
        assert final.respinfo.valid_mask == 0


# ---------------------------------------------------------------------------
# S-TX-DAT
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-TX-DAT")
async def test_txdat_qualify_fields_and_handshake_for_read_opcodes(response_unit_env):
    """M-TXDAT-QUALIFY/FIELDS/HANDSHAKE for read opcodes 0x07 and 0x26."""
    h = ScenarioHarness(response_unit_env)
    cases = ((0x07, "0x7"), (0x26, "0x26"))
    for index, (opcode, outcome) in enumerate(cases):
        await h.reset()
        req_id = 0x840 + index
        task = make_task(
            req_id,
            opcode=opcode,
            txnID=0x850 + index,
            tgtID=0x111,
            srcID=0x222,
            homeNID=0x333,
            dbID=0x444,
            resp=0b010,
            fwdState=0b011,
        )
        data_0 = (1 << 250) | (0xD0 + index)
        data_1 = (1 << 240) | (0xD1 + index)
        await h.cycle(
            CycleInputs(s6=s6(task, snp=1, data_0=data_0, data_1=data_1))
        )
        exp, act = await h.cycle()
        h.compare("M-TXDAT-QUALIFY", exp, act, outcome=outcome)
        h.compare("M-TXDAT-FIELDS", exp, act)
        expected = _txdat_expected(task, data_0, data_1)
        assert act.txdat == expected
        assert act.txrsp.valid == 0

        exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
        h.compare("M-TXDAT-HANDSHAKE", exp, act)
        assert act.txdat == expected
        exp, act = await h.cycle()
        assert act.txdat.valid == 0

        final = await compack_release(h, req_id, 0)
        assert final.respinfo.valid_mask == 0


@pytest.mark.scenario("S-TX-DAT")
async def test_txdat_eligibility_does_not_require_wcomp(response_unit_env):
    """M-TXDAT-QUALIFY no_wcomp: read slot with w_comp=0 still requests txdat."""
    h = ScenarioHarness(response_unit_env)
    old_0 = (1 << 200) | 0x0D0
    old_1 = (1 << 201) | 0x0D1
    await preload_read_slot_old_data(h, 0x845, old_0, old_1)
    task = make_task(0x845, opcode=0x07, txnID=0x855, snpVec_0=1, resp=0b011)
    await h.cycle(
        CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=0))
    )
    exp, act = await h.cycle()
    h.compare("M-TXDAT-QUALIFY", exp, act, outcome="no_wcomp")
    h.compare("M-TXDAT-FIELDS", exp, act)
    expected = _txdat_expected(task, old_0, old_1)
    assert act.txdat == expected
    assert act.respinfo.slot(0).w_compack == 0

    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
    h.compare("M-TXDAT-HANDSHAKE", exp, act)
    assert act.txdat == expected

    # Complete after the data handshake: w_comp via snRxrsp, then compack.
    await _apply(h, CycleInputs(snRxrsp=sn_rsp(0x845, opcode=0x04)))
    final = await compack_release(h, 0x845, 0)
    assert final.respinfo.valid_mask == 0


# ---------------------------------------------------------------------------
# S-TX-ARB
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-TX-ARB")
async def test_tx_arb_round_robin_serves_all_eligible_slots(response_unit_env):
    """M-TXARB-RR/NOSTARVE: 3 txrsp-eligible slots served lowest then RR order."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    tasks = []
    for idx in range(3):
        task = make_task(
            0x860 + idx,
            opcode=0x00,
            txnID=0x870 + idx,
            tgtID=0x100 + idx,
            srcID=0x110 + idx,
            dbID=0x120 + idx,
        )
        tasks.append(task)
        await h.cycle(CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=1)))

    exp, act = await h.cycle()
    h.compare("M-TXARB-RR", exp, act)
    assert act.respinfo.valid_mask == 0b111
    assert act.txrsp.valid == 1
    assert act.txrsp.txnID == 0x870

    # ready=0 must not advance the arbiter state.
    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=0)))
    h.compare("M-TXARB-RR", exp, act)
    assert act.txrsp.valid == 1
    assert act.txrsp.txnID == 0x870

    seen = []
    for expected_txn in (0x870, 0x871, 0x872):
        exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
        h.compare("M-TXARB-RR", exp, act)
        h.compare("M-TXARB-NOSTARVE", exp, act)
        assert act.txrsp.valid == 1
        assert act.txrsp.txnID == expected_txn
        seen.append(act.txrsp.txnID)
    assert seen == [0x870, 0x871, 0x872]

    exp, act = await h.cycle()
    h.compare("M-TXARB-NOSTARVE", exp, act)
    assert act.txrsp.valid == 0

    for idx, task in enumerate(tasks):
        final = await compack_release(h, task.reqID, idx)
        assert final.respinfo.slot(idx).valid == 0
    exp, act = await h.cycle()
    assert act.respinfo.valid_mask == 0


@pytest.mark.scenario("S-TX-ARB")
async def test_txrsp_and_txdat_arbiters_are_independent_same_cycle(response_unit_env):
    """M-TXARB-TWOCH: txrsp and txdat handshake for different slots in one cycle."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    w_task = make_task(
        0x880, opcode=0x00, txnID=0x890, tgtID=0x131, srcID=0x132, dbID=0x133
    )
    r_task = make_task(
        0x881, opcode=0x07, txnID=0x891, snpVec_0=0, tgtID=0x141, srcID=0x142
    )
    data_0 = (1 << 240) | 0x111
    data_1 = (1 << 241) | 0x222
    await h.cycle(
        CycleInputs(s4=s4(w_task, dat=1, snp=1, compack=0, comp=1))
    )
    await h.cycle(
        CycleInputs(s6=s6(r_task, snp=1, data_0=data_0, data_1=data_1))
    )

    exp, act = await h.cycle()
    h.compare("M-TXARB-TWOCH", exp, act)
    assert act.txrsp.valid == 1 and act.txrsp.txnID == 0x890
    assert act.txdat.valid == 1 and act.txdat.txnID == 0x891
    assert act.txdat == _txdat_expected(r_task, data_0, data_1)

    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1, txdat=1)))
    h.compare("M-TXARB-TWOCH", exp, act)
    assert act.txrsp.valid == 1 and act.txrsp.txnID == 0x890
    assert act.txdat.valid == 1 and act.txdat.txnID == 0x891

    exp, act = await h.cycle()
    h.compare("M-TXARB-TWOCH", exp, act)
    assert act.txrsp.valid == 0
    assert act.txdat.valid == 0
    assert act.respinfo.valid_mask == 0b11

    final0 = await compack_release(h, w_task.reqID, 0)
    assert final0.respinfo.slot(1).valid == 1
    final1 = await compack_release(h, r_task.reqID, 1)
    assert final1.respinfo.valid_mask == 0


# ---------------------------------------------------------------------------
# S-TXBP-OBSERVE
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-TXBP-OBSERVE")
async def test_txrsp_out_valid_held_and_only_handshake_advances_arbitration(response_unit_env):
    """M-TXBP-VALID: valid held while ready=0; only a handshake advances RR."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    tasks = []
    for idx in range(2):
        task = make_task(
            0x8A0 + idx,
            opcode=0x00,
            txnID=0x8B0 + idx,
            tgtID=0x150 + idx,
            srcID=0x160 + idx,
        )
        tasks.append(task)
        await h.cycle(CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=1)))

    for _ in range(3):
        exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=0)))
        h.compare("M-TXBP-VALID", exp, act, outcome="out_valid")
        assert act.txrsp.valid == 1
        assert act.txrsp.txnID == 0x8B0
        assert act.txrsp == _txrsp_expected(tasks[0], 0x04)

    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    h.compare("M-TXBP-VALID", exp, act, outcome="only_handshake_advances")
    assert act.txrsp.valid == 1 and act.txrsp.txnID == 0x8B0

    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    h.compare("M-TXBP-VALID", exp, act, outcome="only_handshake_advances")
    assert act.txrsp.valid == 1
    assert act.txrsp.txnID == 0x8B1
    assert act.txrsp == _txrsp_expected(tasks[1], 0x04)

    exp, act = await h.cycle()
    assert act.txrsp.valid == 0

    for idx, task in enumerate(tasks):
        await compack_release(h, task.reqID, idx)
    exp, act = await h.cycle()
    assert act.respinfo.valid_mask == 0


@pytest.mark.scenario("S-TXBP-OBSERVE")
async def test_txrsp_combinational_selection_changes_during_wait(response_unit_env):
    """M-TXBP-COMB: a newly eligible lower slot changes selection while ready=0."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    t0 = make_task(
        0x8C0, opcode=0x00, txnID=0x8D0, tgtID=0x150, srcID=0x151, dbID=0x152
    )
    t1 = make_task(
        0x8C1, opcode=0x00, txnID=0x8D1, tgtID=0x160, srcID=0x161, dbID=0x162
    )
    await h.cycle(CycleInputs(s4=s4(t0, dat=1, snp=1, compack=0, comp=0)))
    await h.cycle(CycleInputs(s4=s4(t1, dat=1, snp=1, compack=0, comp=1)))

    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=0)))
    h.compare("M-TXBP-VALID", exp, act, outcome="out_valid")
    assert act.txrsp.valid == 1
    assert act.txrsp == _txrsp_expected(t1, 0x04)

    # While ready stays low, slot 0 gains w_comp and becomes the lowest eligible.
    exp, act = await _apply(
        h,
        CycleInputs(
            snRxrsp=sn_rsp(0x8C0, opcode=0x04),
            ready=ReadyLevels(txrsp=0),
        ),
    )
    h.compare("M-TXBP-COMB", exp, act)
    assert act.txrsp.valid == 1
    assert act.txrsp == _txrsp_expected(t0, 0x04)

    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    h.compare("M-TXBP-COMB", exp, act)
    assert act.txrsp.valid == 1 and act.txrsp.txnID == 0x8D0
    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    h.compare("M-TXBP-COMB", exp, act)
    assert act.txrsp.valid == 1 and act.txrsp.txnID == 0x8D1

    exp, act = await h.cycle()
    assert act.txrsp.valid == 0

    await compack_release(h, 0x8C0, 0)
    final = await compack_release(h, 0x8C1, 1)
    assert final.respinfo.valid_mask == 0


# ---------------------------------------------------------------------------
# S-URGENT
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-URGENT")
async def test_urgent_recalc_priority_payload_and_handshake(response_unit_env):
    """M-URGENT-RECALC/PRIO/HANDSHAKE: recalculation, lowest-slot priority, payload."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    t0 = make_task(
        0x900,
        opcode=0x00,
        txnID=0x910,
        set=0x101,
        bank=1,
        tag=0x202,
        tgtID=0x120,
        srcID=0x121,
        pCrdType=0x5,
    )
    t1 = make_task(
        0x901,
        opcode=0x00,
        txnID=0x911,
        set=0x303,
        bank=2,
        tag=0x404,
        tgtID=0x130,
        srcID=0x131,
        pCrdType=0x6,
    )
    # s4 forces s_urgentRead=1; dat=0/snp=0 keep beatValids=00 and w_datRsp=0.
    await h.cycle(CycleInputs(s4=s4(t0, dat=0, snp=0, compack=0, comp=0)))
    await h.cycle(CycleInputs(s4=s4(t1, dat=0, snp=0, compack=0, comp=0)))
    exp, act = await h.cycle()
    assert act.respinfo.valid_mask == 0b11
    assert act.urgentRead.valid == 0

    # Recalculate slot 1 first so the later slot 0 recalculation forces a priority
    # decision rather than an always-lowest assignment.
    exp, act = await _apply(
        h, CycleInputs(rnRxrsp=rn_rsp(t1.reqID, opcode=0x01, src=0))
    )
    h.compare("M-URGENT-RECALC", exp, act)
    assert act.urgentRead == _urgent_expected(t1)

    exp, act = await _apply(
        h, CycleInputs(rnRxrsp=rn_rsp(t0.reqID, opcode=0x01, src=0))
    )
    h.compare("M-URGENT-RECALC", exp, act)
    h.compare("M-URGENT-PRIO", exp, act, outcome="priority")
    h.compare("M-URGENT-PRIO", exp, act, outcome="payload")
    assert act.urgentRead == _urgent_expected(t0)
    assert act.urgentRead.txnID == t0.reqID  # RTL maps task.reqID, not txnID
    assert act.urgentRead.txnID != t0.txnID
    assert act.respinfo.slot(0).w_snpRsp == 1
    assert act.respinfo.slot(1).w_snpRsp == 1

    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(urgentRead=1)))
    h.compare("M-URGENT-HANDSHAKE", exp, act)
    assert act.urgentRead == _urgent_expected(t0)

    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(urgentRead=1)))
    h.compare("M-URGENT-HANDSHAKE", exp, act)
    assert act.urgentRead == _urgent_expected(t1)

    exp, act = await h.cycle()
    assert act.urgentRead.valid == 0

    # Complete both slots: two RN data beats, snRxrsp w_comp, txrsp, compack.
    for task, slot in ((t0, 0), (t1, 1)):
        await _apply(
            h,
            CycleInputs(
                rnRxdat=rn_dat(
                    task.reqID,
                    0x9000 + slot,
                    data_id=0,
                    opcode=0x01,
                    resp=0,
                    src=0,
                )
            ),
        )
        await _apply(
            h,
            CycleInputs(
                rnRxdat=rn_dat(
                    task.reqID,
                    0x9100 + slot,
                    data_id=2,
                    opcode=0x01,
                    resp=0,
                    src=0,
                )
            ),
        )
        exp, act = await _apply(
            h, CycleInputs(snRxrsp=sn_rsp(task.reqID, opcode=0x04))
        )
        assert act.txrsp.valid == 1
        await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
        final = await compack_release(h, task.reqID, slot)
        assert final.respinfo.valid_mask & (1 << slot) == 0


@pytest.mark.scenario("S-URGENT")
async def test_s4_s6_alloc_does_not_request_urgent_read(response_unit_env):
    """M-URGENT-ALLOC: s4/s6 allocations force s_urgentRead=1 -> no urgentRead."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    t4 = make_task(0x920, opcode=0x00, txnID=0x930, set=0x11, tag=0x22)
    t6 = make_task(0x921, opcode=0x07, txnID=0x931, snpVec_0=1)
    await h.cycle(CycleInputs(s4=s4(t4, dat=0, snp=0, compack=0, comp=0)))
    await h.cycle(
        CycleInputs(s6=s6(t6, snp=1, data_0=0x9200, data_1=0x9201))
    )
    for _ in range(3):
        exp, act = await h.cycle()
        h.compare("M-URGENT-ALLOC", exp, act)
        assert act.urgentRead.valid == 0
        assert act.respinfo.valid_mask == 0b11

    # Slot 1 (s6 read) is txdat-eligible immediately; finish and release it.
    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
    assert act.txdat.valid == 1 and act.txdat.txnID == t6.txnID
    final6 = await compack_release(h, t6.reqID, 1)
    assert final6.respinfo.slot(1).valid == 0

    # Slot 0 (s4 write) has no data yet; drive two RN beats and w_comp to finish.
    await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(t4.reqID, 0x9200, data_id=0, opcode=0x01, resp=0, src=0)
        ),
    )
    await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(t4.reqID, 0x9201, data_id=2, opcode=0x01, resp=0, src=0)
        ),
    )
    exp, act = await _apply(
        h, CycleInputs(snRxrsp=sn_rsp(t4.reqID, opcode=0x04))
    )
    assert act.txrsp.valid == 1 and act.txrsp.txnID == t4.txnID
    await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    final4 = await compack_release(h, t4.reqID, 0)
    assert final4.respinfo.valid_mask == 0
