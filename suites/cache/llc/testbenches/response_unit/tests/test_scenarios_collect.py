"""Real-DUT FG-COLLECT data/response scenario tests (stage 14.1).

Every scenario allocates legal transaction slots, drives the real DUT inputs
and compares the resulting snapshot field-by-field against the independent
``ResponseUnitModel`` through ``ut_check``.  Functional coverage is sampled only
after the real comparison.  Every flow ends with the six-bit completion
obligation closed and the slot released in a bounded window.
"""

import pytest

from suites.cache.llc.testbenches.response_unit.env import CycleInputs, ReadyLevels
from suites.cache.llc.testbenches.response_unit.tests.scenario_support import (
    ScenarioHarness,
    bypass0,
    bypass1,
    compack_release,
    drain_active_slots,
    make_task,
    rn_dat,
    rn_rsp,
    s4,
    sn_dat,
    sn_rsp,
    wait_release,
)


async def _apply(h: ScenarioHarness, inputs: CycleInputs):
    """Drive one edge and return the snapshot showing its register effect."""
    await h.cycle(inputs)
    return await h.cycle()


# ---------------------------------------------------------------------------
# S-RNRXDAT-CLEAN
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RNRXDAT-CLEAN")
async def test_rnrxdat_clean_beat_selection_snp_and_txdat(response_unit_env):
    """M-RNRXDAT-DATA/SNP/TXDAT: two clean RN data beats reach txdat."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x520, opcode=0x07, txnID=0x521, snpVec_0=1, replSnp=0, resp=0b011
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=1)))
    await h.cycle()  # slot 0 loaded: w_snpRsp=0, w_datRsp=0, s_urgentRead=1

    beat0 = (1 << 200) | 0x5200
    beat1 = (1 << 240) | 0x5201

    # Beat 0 with srcID=0 clears snpVec_0 and raises w_snpRsp; w_datRsp stays 0.
    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x520, beat0, data_id=0, opcode=0x01, resp=0, src=0
            )
        ),
    )
    h.compare("M-RNRXDAT-DATA", exp, act)
    h.compare("M-RNRXDAT-SNP", exp, act)
    info = act.respinfo.slot(0)
    assert (info.valid, info.w_snpRsp, info.w_compdata) == (1, 1, 0)
    assert act.txdat.valid == 0

    # Beat 1 with a nonzero srcID keeps snpVec_0 at 0 and completes w_datRsp.
    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x520, beat1, data_id=2, opcode=0x01, resp=0, src=0x5A
            )
        ),
    )
    h.compare("M-RNRXDAT-DATA", exp, act)
    h.compare("M-RNRXDAT-SNP", exp, act)
    h.compare("M-RNRXDAT-TXDAT", exp, act)
    assert act.respinfo.slot(0).w_snpRsp == 1
    assert act.respinfo.slot(0).w_compdata == 1
    assert act.txdat.valid == 1
    assert act.txdat.txnID == 0x521
    assert (act.txdat.data_0, act.txdat.data_1) == (beat0, beat1)

    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
    h.compare("M-RNRXDAT-TXDAT", exp, act)
    assert act.txdat.valid == 1
    final = await compack_release(h, 0x520, 0)
    assert final.respinfo.valid_mask == 0

    # Control: task_snpVec_0=0 stays 0 for a nonzero srcID.
    await h.reset()
    task0 = make_task(
        0x522, opcode=0x26, txnID=0x523, snpVec_0=0, replSnp=0
    )
    await h.cycle(CycleInputs(s4=s4(task0, dat=0, snp=0, compack=0, comp=1)))
    await h.cycle()
    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x522, 0x5220, data_id=0, opcode=0x01, resp=0, src=0x77
            )
        ),
    )
    h.compare("M-RNRXDAT-SNP", exp, act)
    info = act.respinfo.slot(0)
    assert (info.w_snpRsp, info.w_compdata) == (1, 0)
    await drain_active_slots(h)


# ---------------------------------------------------------------------------
# S-RNRXDAT-ERR
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RNRXDAT-ERR")
async def test_rnrxdat_err_0x7_sets_resp_bit2(response_unit_env):
    """M-RNRXDAT-ERR-0x7: resp[2]=1 sets task_resp bit2 for chiOpcode 0x07."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x530, opcode=0x07, txnID=0x531, snpVec_0=0, resp=0b011
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=1)))
    await h.cycle()
    beat0, beat1 = 0x5300, 0x5301

    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x530, beat0, data_id=0, opcode=0x01, resp=0b100, src=0
            )
        ),
    )
    h.compare("M-RNRXDAT-ERR-0x7", exp, act)
    assert act.respinfo.slot(0).w_compdata == 0
    assert act.txdat.valid == 0

    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x530, beat1, data_id=2, opcode=0x01, resp=0, src=0
            )
        ),
    )
    h.compare("M-RNRXDAT-ERR-0x7", exp, act)
    assert act.txdat.valid == 1
    assert act.txdat.resp == 0b111
    assert (act.txdat.data_0, act.txdat.data_1) == (beat0, beat1)

    await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
    final = await compack_release(h, 0x530, 0)
    assert final.respinfo.valid_mask == 0

    # Control: resp[2]=0 leaves the task response unchanged.
    await h.reset()
    clean = make_task(
        0x532, opcode=0x07, txnID=0x533, snpVec_0=0, resp=0b011
    )
    await h.cycle(CycleInputs(s4=s4(clean, dat=1, snp=1, compack=0, comp=1)))
    await h.cycle()
    await h.cycle(
        CycleInputs(
            rnRxdat=rn_dat(
                0x532, beat0, data_id=0, opcode=0x01, resp=0b011, src=0
            )
        )
    )
    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x532, beat1, data_id=2, opcode=0x01, resp=0, src=0
            )
        ),
    )
    h.compare("M-RNRXDAT-ERR-0x7", exp, act)
    assert act.txdat.valid == 1
    assert act.txdat.resp == 0b011
    await drain_active_slots(h)


@pytest.mark.scenario("S-RNRXDAT-ERR")
async def test_rnrxdat_err_0x8_0x9_clears_w_comp(response_unit_env):
    """M-RNRXDAT-ERR-0x8: resp[2]=1 clears state_w_comp for opcodes 0x8/0x9."""
    for opcode in (0x08, 0x09):
        h = ScenarioHarness(response_unit_env)
        await h.reset()
        task = make_task(
            0x540 + opcode,
            opcode=opcode,
            txnID=0x541,
            snpVec_0=0,
            resp=0b011,
        )
        await h.cycle(
            CycleInputs(s4=s4(task, dat=1, snp=1, compack=1, comp=1))
        )
        exp, act = await h.cycle()
        assert act.txrsp.valid == 1

        exp, act = await _apply(
            h,
            CycleInputs(
                rnRxdat=rn_dat(
                    task.reqID,
                    0xE000 + opcode,
                    data_id=0,
                    opcode=0x01,
                    resp=0b100,
                    src=0,
                )
            ),
        )
        h.compare("M-RNRXDAT-ERR-0x8", exp, act)
        assert act.txrsp.valid == 0
        assert act.respinfo.slot(0).w_compdata == 0

        exp, act = await _apply(
            h,
            CycleInputs(
                rnRxdat=rn_dat(
                    task.reqID,
                    0xE100 + opcode,
                    data_id=2,
                    opcode=0x01,
                    resp=0,
                    src=0,
                )
            ),
        )
        h.compare("M-RNRXDAT-ERR-0x8", exp, act)
        assert act.respinfo.slot(0).w_compdata == 1
        assert act.txrsp.valid == 0
        await drain_active_slots(h)

    # Control: resp[2]=0 keeps w_comp set, so txrsp qualifies after the beats.
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    ok = make_task(0x548, opcode=0x08, txnID=0x549, snpVec_0=0, resp=0b011)
    await h.cycle(CycleInputs(s4=s4(ok, dat=1, snp=1, compack=1, comp=1)))
    await h.cycle()
    await h.cycle(
        CycleInputs(
            rnRxdat=rn_dat(
                0x548, 0xE2, data_id=0, opcode=0x01, resp=0, src=0
            )
        )
    )
    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x548, 0xE3, data_id=2, opcode=0x01, resp=0, src=0
            )
        ),
    )
    h.compare("M-RNRXDAT-ERR-0x8", exp, act)
    assert act.txrsp.valid == 1
    await drain_active_slots(h)


@pytest.mark.scenario("S-RNRXDAT-ERR")
async def test_rnrxdat_err_0x26_has_no_error_handling(response_unit_env):
    """M-RNRXDAT-ERR-0x26: chiOpcode 0x26 does not apply the RN error rule."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x550, opcode=0x26, txnID=0x551, snpVec_0=0, resp=0b011
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=1)))
    await h.cycle()

    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x550, 0xD0, data_id=0, opcode=0x01, resp=0b100, src=0
            )
        ),
    )
    h.compare("M-RNRXDAT-ERR-0x26", exp, act)
    assert act.respinfo.slot(0).w_compdata == 0

    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x550, 0xD1, data_id=2, opcode=0x01, resp=0, src=0
            )
        ),
    )
    h.compare("M-RNRXDAT-ERR-0x26", exp, act)
    assert act.txdat.valid == 1
    assert act.txdat.resp == 0b011
    await drain_active_slots(h)


# ---------------------------------------------------------------------------
# S-RNRXDAT-REPL
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RNRXDAT-REPL")
async def test_rnrxdat_replsnp_filtered_no_side_effect(response_unit_env):
    """M-RNRXDAT-REPLSNP: task_replSnp=1 filters rnRxdat updates."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x560,
        opcode=0x07,
        txnID=0x561,
        replSnp=1,
        snpVec_0=0,
        resp=0b011,
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=0)))
    await h.cycle()

    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x560, 0xB0, data_id=0, opcode=0x01, resp=0, src=0
            )
        ),
    )
    h.compare("M-RNRXDAT-REPLSNP", exp, act)
    info = act.respinfo.slot(0)
    assert (info.w_snpRsp, info.w_compdata) == (0, 0)

    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x560, 0xB1, data_id=2, opcode=0x01, resp=0, src=0
            )
        ),
    )
    h.compare("M-RNRXDAT-REPLSNP", exp, act)
    info = act.respinfo.slot(0)
    assert (info.w_snpRsp, info.w_compdata) == (0, 0)

    # rnRxrsp opcode 0x01 has no replSnp precondition: it raises w_snpRsp but
    # the filtered rnRxdat beats must not have made w_datRsp.
    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x560, opcode=0x01, src=0)),
    )
    h.compare("M-RNRXDAT-REPLSNP", exp, act)
    info = act.respinfo.slot(0)
    assert (info.w_snpRsp, info.w_compdata) == (1, 0)
    assert act.txdat.valid == 0
    await drain_active_slots(h)


# ---------------------------------------------------------------------------
# S-RNRXSP-SNP / S-RNRXSP-SNP-DONE
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RNRXSP-SNP")
async def test_rnrxsp_snp_updates_and_recalcs_urgent_to_zero(response_unit_env):
    """M-RNRXSP-SNP-UPDATE/URGENT-RECALC zero: snpVec clear => urgentRead."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x570, opcode=0x00, txnID=0x571, snpVec_0=0, set=0x21, tag=0x31
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=0)))
    await h.cycle()
    assert h.model.outputs().urgentRead.valid == 0

    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x570, opcode=0x01, src=0x5)),
    )
    h.compare("M-RNRXSP-SNP-UPDATE", exp, act)
    h.compare("M-RNRXSP-URGENT-RECALC", exp, act, outcome="zero")
    info = act.respinfo.slot(0)
    assert info.valid == 1 and info.w_snpRsp == 1
    assert act.urgentRead.valid == 1
    assert (act.urgentRead.set, act.urgentRead.tag) == (0x21, 0x31)
    await drain_active_slots(h)


@pytest.mark.scenario("S-RNRXSP-SNP")
async def test_rnrxsp_snp_updates_and_recalcs_urgent_to_one(response_unit_env):
    """M-RNRXSP-URGENT-RECALC one: snpVec/beatValid/w_datRsp keep urgent=1."""
    # Case 1: snpVec_0=1 & srcID!=0 stays 1, so w_snpRsp stays 0 and urgent=1.
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x572, opcode=0x00, txnID=0x573, snpVec_0=1)
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=0)))
    await h.cycle()
    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x572, opcode=0x01, src=0x6)),
    )
    h.compare("M-RNRXSP-SNP-UPDATE", exp, act)
    h.compare("M-RNRXSP-URGENT-RECALC", exp, act, outcome="one")
    info = act.respinfo.slot(0)
    assert info.w_snpRsp == 0
    assert act.urgentRead.valid == 0
    await drain_active_slots(h)

    # Case 2: srcID=0 clears snpVec_0 and raises w_snpRsp; urgent becomes 0.
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x574, opcode=0x00, txnID=0x575, snpVec_0=1)
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=0)))
    await h.cycle()
    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x574, opcode=0x01, src=0)),
    )
    h.compare("M-RNRXSP-SNP-UPDATE", exp, act)
    h.compare("M-RNRXSP-URGENT-RECALC", exp, act, outcome="zero")
    info = act.respinfo.slot(0)
    assert info.w_snpRsp == 1
    assert act.urgentRead.valid == 1
    await drain_active_slots(h)

    # Case 3: pre-edge w_datRsp=1 keeps urgent=1 even though snpVec clears.
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x576, opcode=0x00, txnID=0x577, snpVec_0=0)
    await h.cycle(CycleInputs(s4=s4(task, dat=1, snp=0, compack=1, comp=1)))
    await h.cycle()
    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x576, opcode=0x01, src=0x7)),
    )
    h.compare("M-RNRXSP-SNP-UPDATE", exp, act)
    h.compare("M-RNRXSP-URGENT-RECALC", exp, act, outcome="one")
    info = act.respinfo.slot(0)
    assert info.w_snpRsp == 1
    assert act.urgentRead.valid == 0
    await drain_active_slots(h)

    # Case 4: pre-edge beatValid=1 keeps urgent=1 after snpVec clears.
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x578, opcode=0x07, txnID=0x579, snpVec_0=1)
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=0)))
    await h.cycle()
    await h.cycle(
        CycleInputs(
            rnRxdat=rn_dat(
                0x578, 0xE4, data_id=0, opcode=0x01, resp=0, src=0x8
            )
        )
    )
    await h.cycle()
    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x578, opcode=0x01, src=0)),
    )
    h.compare("M-RNRXSP-SNP-UPDATE", exp, act)
    h.compare("M-RNRXSP-URGENT-RECALC", exp, act, outcome="one")
    info = act.respinfo.slot(0)
    assert info.w_snpRsp == 1
    assert act.urgentRead.valid == 0
    await drain_active_slots(h)


@pytest.mark.scenario("S-RNRXSP-SNP-DONE")
async def test_rnrxsp_snp_done_does_not_update(response_unit_env):
    """M-RNRXSP-SNP-DONE: opcode 0x01 requires state_w_snpRsp==0."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x57A, opcode=0x00, txnID=0x57B, snpVec_0=0, set=0x12, tag=0x34
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=1, compack=0, comp=0)))
    await h.cycle()
    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x57A, opcode=0x01, src=0)),
    )
    h.compare("M-RNRXSP-SNP-DONE", exp, act)
    info = act.respinfo.slot(0)
    assert info.valid == 1 and info.w_snpRsp == 1
    assert act.urgentRead.valid == 0
    await drain_active_slots(h)


# ---------------------------------------------------------------------------
# S-RNRXSP-COMPACK / S-RNRXSP-COMPACK-NEG
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RNRXSP-COMPACK")
async def test_compack_accepted_sets_w_compack(response_unit_env):
    """M-COMPACK-SET: accepted compack registers w_compack=1."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x5B0, opcode=0x07, txnID=0x5B1, snpVec_0=1, resp=0b011
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=0)))
    await h.cycle()  # txdat eligible
    await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))  # sets s_comp=1
    await h.cycle()

    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x5B0, opcode=0x02)),
    )
    h.compare("M-COMPACK-SET", exp, act)
    info = act.respinfo.slot(0)
    assert info.valid == 1
    assert info.w_compack == 1
    assert info.w_compdata == 1
    assert act.txdat.valid == 0

    # Closing the last missing bit (w_comp) releases the slot.
    await h.cycle(CycleInputs(snRxrsp=sn_rsp(0x5B0, opcode=0x04)))
    final = await wait_release(h, 0, timeout_cycles=4)
    assert final.respinfo.valid_mask == 0


@pytest.mark.scenario("S-RNRXSP-COMPACK")
async def test_compack_accepted_completes_and_releases(response_unit_env):
    """M-COMPACK-RELEASE: compack closes the six bits and releases the slot."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x5B2, opcode=0x00, txnID=0x5B3)
    await h.cycle(CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=1)))
    await h.cycle()  # txrsp eligible
    await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))  # sets s_comp=1
    await h.cycle()

    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x5B2, opcode=0x02)),
    )
    h.compare("M-COMPACK-RELEASE", exp, act)
    assert act.respinfo.valid_mask == 0
    assert act.respinfo.slot(0).valid == 0

    exp2, act2 = await h.cycle()
    h.compare("M-COMPACK-RELEASE", exp2, act2)
    assert act2.respinfo.valid_mask == 0
    assert act2.txrsp.valid == 0 and act2.txdat.valid == 0


@pytest.mark.scenario("S-RNRXSP-COMPACK-NEG")
async def test_compack_precondition_negatives(response_unit_env):
    """M-COMPACK-NEG: s_comp=0, w_datRsp=0 and duplicate compack are rejected."""
    # s_comp_zero: w_datRsp=1 but s_comp=0.
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x5C0, opcode=0x00, txnID=0x5C1)
    await h.cycle(CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=1)))
    await h.cycle()
    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x5C0, opcode=0x02)),
    )
    h.compare("M-COMPACK-NEG", exp, act, outcome="scomp_zero")
    info = act.respinfo.slot(0)
    assert info.valid == 1 and info.w_compack == 0
    await drain_active_slots(h)

    # wdatrsp_zero: reach s_comp=1 via txdat handshake, then recompute
    # w_datRsp to 0 with a single snRxdat beat and attempt compack.
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x5C2, opcode=0x07, txnID=0x5C3, snpVec_0=1, resp=0b011
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=0)))
    await h.cycle()
    await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))  # s_comp=1
    await h.cycle()
    await h.cycle(
        CycleInputs(snRxdat=sn_dat(0x5C2, 0xF0, data_id=0, opcode=0x04))
    )
    exp, act = await h.cycle()
    assert act.respinfo.slot(0).w_compdata == 0
    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x5C2, opcode=0x02)),
    )
    h.compare("M-COMPACK-NEG", exp, act, outcome="wdatrsp_zero")
    info = act.respinfo.slot(0)
    assert info.valid == 1 and info.w_compack == 0
    await drain_active_slots(h)

    # already_compack: accept once (w_comp=0 so no will_free), then repeat.
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x5C4, opcode=0x07, txnID=0x5C5, snpVec_0=1, resp=0b011
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=0)))
    await h.cycle()
    await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))  # s_comp=1
    await h.cycle()
    await h.cycle(CycleInputs(rnRxrsp=rn_rsp(0x5C4, opcode=0x02)))
    exp, act = await h.cycle()
    assert act.respinfo.slot(0).w_compack == 1
    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x5C4, opcode=0x02)),
    )
    h.compare("M-COMPACK-NEG", exp, act, outcome="already_compack")
    info = act.respinfo.slot(0)
    assert info.valid == 1
    assert (info.w_compack, info.w_compdata) == (1, 1)
    await drain_active_slots(h)


# ---------------------------------------------------------------------------
# S-RN-COMBINED
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RN-COMBINED")
async def test_rn_combined_merges_snpvec_and_recalcs_urgent_from_rnrxrsp(response_unit_env):
    """M-RN-COMBINED-SNP/URGENT/DATA: combined rnRxdat+rnRxrsp handling."""
    # Flow 1: rnRxdat srcID=0, rnRxrsp srcID!=0.  Merged snpVec clears
    # (w_snpRsp=1), while urgent recalculation uses rnRxrsp only (urgent=1).
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x580, opcode=0x07, txnID=0x581, snpVec_0=1, resp=0b011
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=1)))
    await h.cycle()
    beat0 = (1 << 200) | 0x5800
    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x580, beat0, data_id=0, opcode=0x01, resp=0, src=0
            ),
            rnRxrsp=rn_rsp(0x580, opcode=0x01, src=0x3),
        ),
    )
    h.compare("M-RN-COMBINED-SNP", exp, act)
    h.compare("M-RN-COMBINED-URGENT", exp, act)
    info = act.respinfo.slot(0)
    assert (info.w_snpRsp, info.w_compdata) == (1, 0)
    assert act.urgentRead.valid == 0

    # Flow 2: rnRxdat srcID!=0, rnRxrsp srcID=0.  Merged snpVec still clears
    # and urgent recalculation (rnRxrsp only) yields 0 -> urgentRead appears.
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x582, opcode=0x07, txnID=0x583, snpVec_0=1, resp=0b011
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=1)))
    await h.cycle()
    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x582, beat0, data_id=0, opcode=0x01, resp=0b100, src=0x2
            ),
            rnRxrsp=rn_rsp(0x582, opcode=0x01, src=0),
        ),
    )
    h.compare("M-RN-COMBINED-SNP", exp, act)
    h.compare("M-RN-COMBINED-URGENT", exp, act)
    info = act.respinfo.slot(0)
    assert (info.w_snpRsp, info.w_compdata) == (1, 0)
    assert act.urgentRead.valid == 1

    # Serve urgentRead (sets s_urgentRead), then complete the second beat:
    # the same-cycle error rule must have set task_resp bit2 and both beats
    # must appear on txdat.
    await h.cycle(CycleInputs(ready=ReadyLevels(urgentRead=1)))
    await h.cycle()
    beat1 = (1 << 240) | 0x5801
    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x582, beat1, data_id=2, opcode=0x01, resp=0, src=0x2
            )
        ),
    )
    h.compare("M-RN-COMBINED-DATA", exp, act)
    assert act.txdat.valid == 1
    assert act.txdat.resp == 0b111
    assert (act.txdat.data_0, act.txdat.data_1) == (beat0, beat1)

    await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
    final = await compack_release(h, 0x582, 0)
    assert final.respinfo.valid_mask == 0

    # Control: single-channel rnRxrsp with srcID!=0 keeps snpVec=1 and
    # w_snpRsp=0, contrasting with the combined merge result above.
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x584, opcode=0x07, txnID=0x585, snpVec_0=1, resp=0b011
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=1)))
    await h.cycle()
    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x584, opcode=0x01, src=0x4)),
    )
    h.compare("M-RN-COMBINED-SNP", exp, act)
    h.compare("M-RN-COMBINED-URGENT", exp, act)
    info = act.respinfo.slot(0)
    assert (info.w_snpRsp, info.w_compdata) == (0, 0)
    assert act.urgentRead.valid == 0
    await drain_active_slots(h)


# ---------------------------------------------------------------------------
# S-MATCH-UNIQUE
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-MATCH-UNIQUE")
async def test_match_key_uses_task_reqid_and_updates_only_matched_slot(response_unit_env):
    """M-MATCH-KEY match: valid & task_reqID==txnID, not task_txnID."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task0 = make_task(
        0x600, opcode=0x07, txnID=0x601, snpVec_0=0, resp=0b011
    )
    task1 = make_task(
        0x610, opcode=0x07, txnID=0x611, snpVec_0=0, resp=0b011
    )
    await h.cycle(CycleInputs(s4=s4(task0, dat=0, snp=0, compack=0, comp=1)))
    await h.cycle(CycleInputs(s4=s4(task1, dat=0, snp=0, compack=0, comp=1)))
    await h.cycle()

    # txnID equal to slot0's task_txnID (0x601) must not match reqID 0x600.
    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x601, 0xAA, data_id=0, opcode=0x01, resp=0, src=0
            )
        ),
    )
    h.compare("M-MATCH-NOMATCH", exp, act)
    assert act.respinfo.slot(0).w_snpRsp == 0
    assert act.respinfo.slot(1).w_snpRsp == 0

    # Two snRxdat beats addressed to reqID 0x610 hit only slot 1.
    await h.cycle(
        CycleInputs(snRxdat=sn_dat(0x610, 0x6100, data_id=0, opcode=0x04))
    )
    exp, act = await _apply(
        h,
        CycleInputs(snRxdat=sn_dat(0x610, 0x6101, data_id=2, opcode=0x04)),
    )
    h.compare("M-MATCH-KEY", exp, act, outcome="match")
    assert act.respinfo.slot(0).w_snpRsp == 0
    assert act.respinfo.slot(0).w_compdata == 0
    assert act.respinfo.slot(1).w_compdata == 1
    assert act.respinfo.slot(1).w_snpRsp == 0

    # rnRxrsp opcode 0x01 raises w_snpRsp on slot 1 only; txdat now presents
    # slot 1's data and identity.
    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x610, opcode=0x01, src=0)),
    )
    h.compare("M-MATCH-KEY", exp, act, outcome="match")
    assert act.respinfo.slot(0).w_snpRsp == 0
    assert act.respinfo.slot(0).w_compdata == 0
    assert act.respinfo.slot(1).w_snpRsp == 1
    assert act.txdat.valid == 1
    assert act.txdat.txnID == task1.txnID
    assert (act.txdat.data_0, act.txdat.data_1) == (0x6100, 0x6101)
    await drain_active_slots(h)


@pytest.mark.scenario("S-MATCH-UNIQUE")
async def test_match_snrxdat_has_no_w_snpRsp_precondition(response_unit_env):
    """M-MATCH-KEY snrxdat_no_snp_precondition: snRxdat ignores w_snpRsp."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x630, opcode=0x07, txnID=0x631, snpVec_0=0, resp=0b011
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=0, compack=1, comp=1)))
    await h.cycle()

    exp, act = await _apply(
        h,
        CycleInputs(snRxdat=sn_dat(0x630, 0x6300, data_id=0, opcode=0x04)),
    )
    h.compare("M-MATCH-KEY", exp, act, outcome="snrxdat_no_snp_precondition")
    assert act.respinfo.slot(0).w_snpRsp == 0

    exp, act = await _apply(
        h,
        CycleInputs(snRxdat=sn_dat(0x630, 0x6301, data_id=2, opcode=0x04)),
    )
    h.compare("M-MATCH-KEY", exp, act, outcome="snrxdat_no_snp_precondition")
    assert act.respinfo.slot(0).w_compdata == 1
    assert act.txdat.valid == 0  # w_snpRsp still 0

    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x630, opcode=0x01, src=0)),
    )
    h.compare("M-MATCH-KEY", exp, act, outcome="snrxdat_no_snp_precondition")
    assert act.respinfo.slot(0).w_snpRsp == 1
    assert act.txdat.valid == 1
    assert (act.txdat.data_0, act.txdat.data_1) == (0x6300, 0x6301)

    await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
    final = await wait_release(h, 0, timeout_cycles=4)
    assert final.respinfo.valid_mask == 0


@pytest.mark.scenario("S-MATCH-UNIQUE")
async def test_match_rnrxdat_replsnp_filter(response_unit_env):
    """M-MATCH-KEY rnrxdat_replsnp_filtered: replSnp=1 blocks rnRxdat."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x640,
        opcode=0x07,
        txnID=0x641,
        replSnp=1,
        snpVec_0=0,
        resp=0b011,
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=0, compack=1, comp=1)))
    await h.cycle()

    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x640, 0x6400, data_id=0, opcode=0x01, resp=0, src=0
            )
        ),
    )
    h.compare("M-MATCH-KEY", exp, act, outcome="rnrxdat_replsnp_filter")
    assert act.respinfo.slot(0).w_snpRsp == 0

    exp, act = await _apply(
        h,
        CycleInputs(
            rnRxdat=rn_dat(
                0x640, 0x6401, data_id=2, opcode=0x01, resp=0, src=0
            )
        ),
    )
    h.compare("M-MATCH-KEY", exp, act, outcome="rnrxdat_replsnp_filter")
    assert act.respinfo.slot(0).w_compdata == 0
    assert act.txdat.valid == 0

    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x640, opcode=0x01, src=0)),
    )
    h.compare("M-MATCH-KEY", exp, act, outcome="rnrxdat_replsnp_filter")
    assert act.respinfo.slot(0).w_compdata == 0
    assert act.txdat.valid == 0
    await drain_active_slots(h)


@pytest.mark.scenario("S-MATCH-UNIQUE")
async def test_match_rnrxsp_snp_pending_filter(response_unit_env):
    """M-MATCH-KEY rnrxsp_snp_pending_filtered: opcode 0x01 needs w_snpRsp=0."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x650, opcode=0x00, txnID=0x651, snpVec_0=0, set=0x41, tag=0x42
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=1, compack=0, comp=0)))
    await h.cycle()
    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x650, opcode=0x01, src=0)),
    )
    h.compare("M-MATCH-KEY", exp, act, outcome="rnrxsp_snp_pending")
    info = act.respinfo.slot(0)
    assert info.w_snpRsp == 1
    assert act.urgentRead.valid == 0
    await drain_active_slots(h)


@pytest.mark.scenario("S-MATCH-UNIQUE")
async def test_match_compack_precondition_filter(response_unit_env):
    """M-MATCH-KEY compack_precondition_filtered: opcode 0x02 needs s_comp=1."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x654, opcode=0x08, txnID=0x655)
    await h.cycle(CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=1)))
    await h.cycle()
    exp, act = await _apply(
        h,
        CycleInputs(rnRxrsp=rn_rsp(0x654, opcode=0x02)),
    )
    h.compare("M-MATCH-KEY", exp, act, outcome="compack_precondition")
    info = act.respinfo.slot(0)
    assert info.valid == 1 and info.w_compack == 0
    assert act.txrsp.valid == 1
    await drain_active_slots(h)


@pytest.mark.scenario("S-MATCH-UNIQUE")
async def test_match_nomatch_and_wrong_opcode_have_no_side_effects(response_unit_env):
    """M-MATCH-NOMATCH: mismatches and wrong opcodes leave every slot intact."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x660,
        opcode=0x07,
        txnID=0x661,
        snpVec_0=1,
        replSnp=0,
        resp=0b011,
    )
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=1)))
    await h.cycle()

    negatives = [
        CycleInputs(
            snRxdat=sn_dat(0x661, 0xAA, data_id=0, opcode=0x04)
        ),
        CycleInputs(
            snRxdat=sn_dat(0x660, 0xAB, data_id=0, opcode=0x00)
        ),
        CycleInputs(snRxrsp=sn_rsp(0x661, opcode=0x04)),
        CycleInputs(snRxrsp=sn_rsp(0x660, opcode=0x06)),
        CycleInputs(bypass0=bypass0(0x661, 0xAC, opcode=0x04)),
        CycleInputs(bypass0=bypass0(0x660, 0xAD, opcode=0x05)),
        CycleInputs(
            bypass1=bypass1(0x661, 0xAE, data_id=0, opcode=0x04)
        ),
        CycleInputs(
            bypass1=bypass1(0x660, 0xAF, data_id=2, opcode=0x00)
        ),
        CycleInputs(
            rnRxdat=rn_dat(
                0x661, 0xB0, data_id=0, opcode=0x01, resp=0, src=0
            )
        ),
        CycleInputs(
            rnRxdat=rn_dat(
                0x660, 0xB1, data_id=2, opcode=0x02, resp=0, src=0
            )
        ),
        CycleInputs(rnRxrsp=rn_rsp(0x661, opcode=0x01, src=0)),
        CycleInputs(rnRxrsp=rn_rsp(0x661, opcode=0x02)),
    ]
    for inputs in negatives:
        exp, act = await _apply(h, inputs)
        h.compare("M-MATCH-NOMATCH", exp, act)
        info = act.respinfo.slot(0)
        assert info.valid == 1
        assert (info.w_snpRsp, info.w_compdata) == (0, 0)
        assert act.txrsp.valid == 0 and act.txdat.valid == 0
        assert act.urgentRead.valid == 0
    await drain_active_slots(h)
