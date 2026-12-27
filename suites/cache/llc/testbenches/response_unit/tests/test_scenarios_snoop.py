"""Real-DUT FG-COLLECT snoop data/response scenario tests (stage 14.1).

``snRxdat`` writes the two read data beats selected by ``dataID[1]`` with the
pre-edge beat-count ``w_datRsp`` rule, and ``snRxrsp`` sets ``w_comp`` unless a
same-cycle ``rnRxdat`` error clears it.  Every snapshot comparison goes through
``ut_check`` against the independent ``ResponseUnitModel``; each flow closes the
six completion bits and releases its slot in a bounded window.
"""

import pytest

from suites.cache.llc.testbenches.response_unit.env import CycleInputs, ReadyLevels, TxdatOut, TxrspOut
from suites.cache.llc.testbenches.response_unit.tests.scenario_support import (
    ScenarioHarness,
    compack_release,
    make_task,
    rn_dat,
    rn_rsp,
    s4,
    sn_dat,
    sn_rsp,
)


async def _apply(h: ScenarioHarness, inputs: CycleInputs):
    """Drive one edge and return the snapshot showing its register effect."""
    await h.cycle(inputs)
    return await h.cycle()


# ---------------------------------------------------------------------------
# S-SNRXDAT-PAIR
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-SNRXDAT-PAIR")
async def test_snrxdat_two_beats_write_by_dataid_bit1_and_reach_txdat(response_unit_env):
    """M-SNRXDAT-BEATS/WDATRSP/DATA: two snoop beats fill a read slot for txdat."""
    h = ScenarioHarness(response_unit_env)
    cases = (
        (0x07, 0x701, 0x711, 1, 3),
        (0x26, 0x702, 0x712, 0, 2),
    )
    for opcode, req_id, txn_id, data_id0, data_id1 in cases:
        await h.reset()
        task = make_task(
            req_id, opcode=opcode, txnID=txn_id, snpVec_0=0, replSnp=0
        )
        # s4 forces s_comp=0 / s_urgentRead=1 / beatValids=00; snp=1 gives
        # w_snpRsp=1 so the slot becomes txdat-eligible once both beats exist.
        await h.cycle(
            CycleInputs(s4=s4(task, dat=0, snp=1, compack=0, comp=1))
        )
        await h.cycle()

        beat0 = (1 << 200) | (req_id << 4) | 0x0
        beat1 = (1 << 240) | (req_id << 4) | 0x1

        exp, act = await _apply(
            h,
            CycleInputs(
                snRxdat=sn_dat(
                    req_id, beat0, data_id=data_id0, opcode=0x04
                )
            ),
        )
        h.compare("M-SNRXDAT-BEATS", exp, act, outcome="beat0")
        h.compare("M-SNRXDAT-WDATRSP", exp, act, outcome="first_low")
        info = act.respinfo.slot(0)
        assert info.valid == 1
        assert info.w_snpRsp == 1
        assert info.w_compdata == 0
        assert act.txdat.valid == 0

        exp, act = await _apply(
            h,
            CycleInputs(
                snRxdat=sn_dat(
                    req_id, beat1, data_id=data_id1, opcode=0x04
                )
            ),
        )
        h.compare("M-SNRXDAT-BEATS", exp, act, outcome="beat1")
        h.compare("M-SNRXDAT-WDATRSP", exp, act, outcome="second_high")
        h.compare("M-SNRXDAT-DATA", exp, act)
        info = act.respinfo.slot(0)
        assert info.valid == 1
        assert info.w_compdata == 1
        expected = TxdatOut(
            valid=1,
            tgtID=task.tgtID,
            srcID=task.srcID,
            txnID=task.txnID,
            homeNID=task.homeNID,
            dbID=task.dbID,
            resp=task.resp,
            fwdState=task.fwdState,
            data_0=beat0,
            data_1=beat1,
        )
        assert act.txdat == expected

        exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
        h.compare("M-SNRXDAT-DATA", exp, act)
        assert act.txdat == expected
        exp, act = await h.cycle()
        assert act.txdat.valid == 0

        final = await compack_release(h, req_id, 0)
        assert final.respinfo.valid_mask == 0


# ---------------------------------------------------------------------------
# S-SNRXDAT-NOMATCH
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-SNRXDAT-NOMATCH")
async def test_snrxdat_nomatch_and_wrong_opcode_have_no_side_effects(response_unit_env):
    """M-SNRXDAT-NOMATCH: mismatched txnID or opcode!=0x04 leaves the slot intact."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x705, opcode=0x07, txnID=0x715, snpVec_0=0, replSnp=0)
    await h.cycle(CycleInputs(s4=s4(task, dat=0, snp=1, compack=0, comp=1)))
    await h.cycle()

    negatives = (
        CycleInputs(snRxdat=sn_dat(0x706, 0xBAD0, data_id=0, opcode=0x04)),
        CycleInputs(snRxdat=sn_dat(0x706, 0xBAD1, data_id=2, opcode=0x04)),
        CycleInputs(snRxdat=sn_dat(0x705, 0xBAD2, data_id=0, opcode=0x00)),
        CycleInputs(snRxdat=sn_dat(0x705, 0xBAD3, data_id=2, opcode=0x05)),
    )
    for inputs in negatives:
        exp, act = await _apply(h, inputs)
        h.compare("M-SNRXDAT-NOMATCH", exp, act)
        info = act.respinfo.slot(0)
        assert info.valid == 1
        assert (info.w_snpRsp, info.w_compdata, info.w_compack) == (1, 0, 0)
        assert act.txdat.valid == 0

    # The rejected payloads never reached the data beats: the real pair shows up.
    beat0, beat1 = 0x7050, 0x7051
    await _apply(
        h, CycleInputs(snRxdat=sn_dat(0x705, beat0, data_id=0, opcode=0x04))
    )
    exp, act = await _apply(
        h, CycleInputs(snRxdat=sn_dat(0x705, beat1, data_id=2, opcode=0x04))
    )
    assert act.txdat.valid == 1
    assert (act.txdat.data_0, act.txdat.data_1) == (beat0, beat1)

    await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
    final = await compack_release(h, 0x705, 0)
    assert final.respinfo.valid_mask == 0


# ---------------------------------------------------------------------------
# S-SNRXSP
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-SNRXSP")
async def test_snrxsp_opcode4_and_opcode5_set_wcomp_and_enable_txrsp(response_unit_env):
    """M-SNRXSP-SET/ELIG: snRxrsp opcode 0x04 and 0x05 set w_comp for txrsp."""
    h = ScenarioHarness(response_unit_env)
    cases = (
        (0x04, 0x720, 0x730, "opcode4"),
        (0x05, 0x721, 0x731, "opcode5"),
    )
    for sn_opcode, req_id, txn_id, outcome in cases:
        await h.reset()
        task = make_task(
            req_id,
            opcode=0x00,
            txnID=txn_id,
            tgtID=0x125,
            srcID=0x2A5,
            dbID=0xABC,
            resp=0b101,
            fwdState=0b110,
            pCrdType=0x9,
        )
        await h.cycle(
            CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=0))
        )
        exp, act = await h.cycle()
        assert act.txrsp.valid == 0  # w_comp=0 blocks txrsp

        exp, act = await _apply(
            h, CycleInputs(snRxrsp=sn_rsp(req_id, opcode=sn_opcode))
        )
        h.compare("M-SNRXSP-SET", exp, act, outcome=outcome)
        h.compare("M-SNRXSP-ELIG", exp, act)
        expected = TxrspOut(
            valid=1,
            tgtID=task.tgtID,
            srcID=task.srcID,
            txnID=task.txnID,
            dbID=task.dbID,
            chiOpcode=0x04,
            resp=task.resp,
            fwdState=task.fwdState,
            pCrdType=task.pCrdType,
        )
        assert act.txrsp == expected

        exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
        h.compare("M-SNRXSP-ELIG", exp, act)
        assert act.txrsp == expected
        exp, act = await h.cycle()
        assert act.txrsp.valid == 0

        final = await compack_release(h, req_id, 0)
        assert final.respinfo.valid_mask == 0


@pytest.mark.scenario("S-SNRXSP")
async def test_snrxsp_sets_wcomp_without_wsnprsp_precondition(response_unit_env):
    """M-SNRXSP-SET: w_comp is set even when w_snpRsp is still 0."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x722, opcode=0x00, txnID=0x732, snpVec_0=0)
    await h.cycle(
        CycleInputs(s4=s4(task, dat=1, snp=0, compack=0, comp=0))
    )
    await h.cycle()

    exp, act = await _apply(
        h, CycleInputs(snRxrsp=sn_rsp(0x722, opcode=0x04))
    )
    h.compare("M-SNRXSP-SET", exp, act, outcome="opcode4")
    assert act.respinfo.slot(0).w_snpRsp == 0
    assert act.txrsp.valid == 0

    # rnRxrsp opcode 0x01 clears the pending snoop (snpVec_0=0): the already-set
    # w_comp then makes txrsp eligible without any further w_comp write.
    exp, act = await _apply(
        h, CycleInputs(rnRxrsp=rn_rsp(0x722, opcode=0x01, src=0))
    )
    h.compare("M-SNRXSP-ELIG", exp, act)
    assert act.respinfo.slot(0).w_snpRsp == 1
    assert act.txrsp.valid == 1
    assert act.txrsp.txnID == 0x732

    await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    final = await compack_release(h, 0x722, 0)
    assert final.respinfo.valid_mask == 0


# ---------------------------------------------------------------------------
# S-SNRXSP-CONFLICT
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-SNRXSP-CONFLICT")
async def test_snrxsp_conflict_with_rnrxdat_error_clears_wcomp(response_unit_env):
    """M-SNRXSP-SUPPRESS: same-cycle rnRxdat error wins over snRxrsp set."""
    h = ScenarioHarness(response_unit_env)
    cases = (
        (0x08, 0x04, 0x740, 0x750),
        (0x09, 0x05, 0x741, 0x751),
    )
    for chi_opcode, sn_opcode, req_id, txn_id in cases:
        await h.reset()
        task = make_task(
            req_id, opcode=chi_opcode, txnID=txn_id, snpVec_0=0, resp=0b011
        )
        await h.cycle(
            CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=1))
        )
        exp, act = await h.cycle()
        # Baseline eligibility: w_comp=1 and all other txrsp conditions hold.
        assert act.txrsp.valid == 1
        assert act.txrsp.txnID == txn_id

        exp, act = await _apply(
            h,
            CycleInputs(
                snRxrsp=sn_rsp(req_id, opcode=sn_opcode),
                rnRxdat=rn_dat(
                    req_id,
                    0x7400,
                    data_id=0,
                    opcode=0x01,
                    resp=0b100,
                    src=0,
                ),
            ),
        )
        h.compare("M-SNRXSP-SUPPRESS", exp, act)
        info = act.respinfo.slot(0)
        assert info.valid == 1
        assert info.w_snpRsp == 1
        assert info.w_compdata == 0
        assert act.txrsp.valid == 0
        assert act.urgentRead.valid == 0

        # A clean snRxrsp re-arms w_comp and the second beat completes the data.
        exp, act = await _apply(
            h,
            CycleInputs(
                snRxrsp=sn_rsp(req_id, opcode=0x04),
                rnRxdat=rn_dat(
                    req_id,
                    0x7401,
                    data_id=2,
                    opcode=0x01,
                    resp=0,
                    src=0,
                ),
            ),
        )
        assert act.txrsp.valid == 1

        await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
        final = await compack_release(h, req_id, 0)
        assert final.respinfo.valid_mask == 0


# ---------------------------------------------------------------------------
# S-SNRXSP-NOMATCH
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-SNRXSP-NOMATCH")
async def test_snrxsp_nomatch_and_wrong_opcode_have_no_side_effects(response_unit_env):
    """M-SNRXSP-NOMATCH: mismatched txnID or opcode not 0x04/0x05 has no effect."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x760, opcode=0x00, txnID=0x770, snpVec_0=0)
    await h.cycle(
        CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=0))
    )
    await h.cycle()

    negatives = (
        CycleInputs(snRxrsp=sn_rsp(0x761, opcode=0x04)),
        CycleInputs(snRxrsp=sn_rsp(0x760, opcode=0x00)),
        CycleInputs(snRxrsp=sn_rsp(0x760, opcode=0x01)),
        CycleInputs(snRxrsp=sn_rsp(0x760, opcode=0x02)),
        CycleInputs(snRxrsp=sn_rsp(0x760, opcode=0x06)),
    )
    for inputs in negatives:
        exp, act = await _apply(h, inputs)
        h.compare("M-SNRXSP-NOMATCH", exp, act)
        info = act.respinfo.slot(0)
        assert info.valid == 1
        assert (info.w_snpRsp, info.w_compdata, info.w_compack) == (1, 1, 0)
        assert act.txrsp.valid == 0  # w_comp unchanged (still 0)

    exp, act = await _apply(
        h, CycleInputs(snRxrsp=sn_rsp(0x760, opcode=0x04))
    )
    assert act.txrsp.valid == 1

    await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    final = await compack_release(h, 0x760, 0)
    assert final.respinfo.valid_mask == 0
