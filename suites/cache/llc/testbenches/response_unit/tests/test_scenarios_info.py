"""Real-DUT FG-INFO respInfo view scenario tests (stage 14.1).

The 16 respInfo slots are compared field-by-field through
``env.compare_snapshot`` against the independent model.  Empty slots are
observed after reset, active slots after allocation/update, the early
``will_free`` valid suppression is observed at the handshake boundary, and the
same-cycle combinational ``w_compack`` is contrasted with the next-cycle
registered value.
"""

import pytest

from suites.cache.llc.testbenches.response_unit.coverage import sample_matrix_outcome
from suites.cache.llc.testbenches.response_unit.env import CycleInputs, ReadyLevels
from suites.cache.llc.testbenches.response_unit.tests.scenario_support import (
    ScenarioHarness,
    drain_active_slots,
    make_task,
    rn_rsp,
    s4,
)


@pytest.mark.scenario("S-INFO-VIEW")
async def test_info_view_fields_after_alloc_and_updates(response_unit_env):
    """M-INFO-FIELDS: all 16 slots expose set/tag/opcode/reqID and status bits."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    nonread = make_task(
        0x301,
        opcode=0x1B,
        txnID=0x302,
        set=0x11,
        tag=0x22,
        resp=0b101,
        snpVec_0=1,
    )
    await h.cycle(
        CycleInputs(
            s4=s4(nonread, dat=1, snp=1, compack=0, comp=1, is_miss=1)
        )
    )
    exp, act = await h.cycle()
    h.compare("M-INFO-FIELDS", exp, act)
    info0 = act.respinfo.slot(0)
    assert info0.valid == 1
    assert (info0.set, info0.tag, info0.opcode, info0.reqID) == (
        0x11,
        0x22,
        0x1B,
        0x301,
    )
    assert (
        info0.w_snpRsp,
        info0.w_compdata,
        info0.w_compack,
        info0.is_miss,
    ) == (1, 1, 0, 1)
    assert act.txrsp.valid == 1

    read_task = make_task(
        0x303,
        opcode=0x26,
        txnID=0x304,
        set=0x33,
        tag=0x44,
        resp=0b010,
        snpVec_0=1,
    )
    await h.cycle(
        CycleInputs(
            s4=s4(read_task, dat=1, snp=1, compack=0, comp=0, is_miss=0)
        )
    )
    exp, act = await h.cycle()
    h.compare("M-INFO-FIELDS", exp, act)
    info1 = act.respinfo.slot(1)
    assert info1.valid == 1
    assert (info1.set, info1.tag, info1.opcode, info1.reqID) == (
        0x33,
        0x44,
        0x26,
        0x303,
    )
    assert (
        info1.w_snpRsp,
        info1.w_compdata,
        info1.w_compack,
        info1.is_miss,
    ) == (1, 1, 0, 0)
    assert act.txdat.valid == 1
    assert act.txdat.txnID == 0x304

    # Update slot 1: txdat handshake sets s_comp, then compack sets w_compack.
    await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
    await h.cycle(CycleInputs(rnRxrsp=rn_rsp(0x303, opcode=0x02)))
    exp, act = await h.cycle()
    h.compare("M-INFO-FIELDS", exp, act)
    info1 = act.respinfo.slot(1)
    assert info1.valid == 1
    assert info1.w_compack == 1
    assert info1.w_compdata == 1
    assert act.respinfo.slot(0).reqID == 0x301
    await drain_active_slots(h)


@pytest.mark.scenario("S-INFO-VIEW")
async def test_info_view_valid_drops_on_will_free_cycle(response_unit_env):
    """M-INFO-VALID: respInfo valid is buffer_valid & ~will_free."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x311, opcode=0x00, txnID=0x312, snpVec_0=1)
    await h.cycle(
        CycleInputs(s4=s4(task, dat=1, snp=1, compack=1, comp=1))
    )
    exp, act = await h.cycle()
    h.compare("M-INFO-VALID", exp, act)
    assert act.respinfo.valid_mask == 0x1
    assert act.txrsp.valid == 1

    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    h.compare("M-INFO-VALID", exp, act)
    assert act.respinfo.valid_mask == 0x1  # handshake cycle still valid

    exp, act = await h.cycle()  # will_free cycle
    h.compare("M-INFO-VALID", exp, act)
    assert act.respinfo.valid_mask == 0

    exp, act = await h.cycle()  # register cleared
    h.compare("M-INFO-VALID", exp, act)
    assert act.respinfo.valid_mask == 0


@pytest.mark.scenario("S-INFO-VIEW")
async def test_info_view_clear_empty_and_after_release(response_unit_env):
    """M-INFO-CLEAR: reset-empty slots and a released slot expose valid=0."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    exp, act = await h.cycle()
    h.compare("M-INFO-CLEAR", exp, act)
    assert act.respinfo.valid_mask == 0
    for info in act.respinfo.slots:
        assert info.valid == 0
        assert (
            info.set,
            info.tag,
            info.opcode,
            info.reqID,
            info.w_snpRsp,
            info.w_compdata,
            info.w_compack,
            info.is_miss,
        ) == (0, 0, 0, 0, 0, 0, 0, 0)

    task = make_task(0x321, opcode=0x00, txnID=0x322, snpVec_0=1)
    await h.cycle(
        CycleInputs(s4=s4(task, dat=1, snp=1, compack=1, comp=1))
    )
    await h.cycle()
    await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    await h.cycle()  # will_free
    await h.cycle()  # cleared register
    exp, act = await h.cycle()
    h.compare("M-INFO-CLEAR", exp, act)
    assert act.respinfo.valid_mask == 0
    assert act.txrsp.valid == 0 and act.txdat.valid == 0


@pytest.mark.scenario("S-INFO-COMPACK-OBS")
async def test_info_compack_comb_visible_same_cycle_and_ignores_preconditions(response_unit_env):
    """M-INFO-COMPACK-COMB: comb w_compack shows on match without preconditions."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x331, opcode=0x00, txnID=0x332)
    await h.cycle(CycleInputs(s4=s4(task)))
    await h.cycle()
    exp, act = await h.cycle(
        CycleInputs(rnRxrsp=rn_rsp(0x331, opcode=0x02))
    )
    h.compare("M-INFO-COMPACK-COMB", exp, act, outcome="same_cycle")
    info = act.respinfo.slot(0)
    assert info.valid == 1
    assert info.w_compdata == 0
    assert info.w_compack == 1
    # The same combinational item appears although valid/w_datRsp/s_comp
    # preconditions for internal acceptance are not satisfied.
    sample_matrix_outcome(
        h.coverage, "M-INFO-COMPACK-COMB", "ignores_preconditions"
    )
    await drain_active_slots(h)


@pytest.mark.scenario("S-INFO-COMPACK-OBS")
async def test_info_compack_registered_next_cycle_only_when_accepted(response_unit_env):
    """M-INFO-COMPACK-REG: next-cycle register reflects only accepted compack."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()

    # Negative control: slot state does not satisfy the accept precondition.
    unsatisfied = make_task(0x341, opcode=0x00, txnID=0x342)
    await h.cycle(CycleInputs(s4=s4(unsatisfied)))
    await h.cycle()
    await h.cycle(CycleInputs(rnRxrsp=rn_rsp(0x341, opcode=0x02)))
    exp, act = await h.cycle()
    h.compare("M-INFO-COMPACK-REG", exp, act)
    assert act.respinfo.slot(0).valid == 1
    assert act.respinfo.slot(0).w_compack == 0
    await drain_active_slots(h)

    # Positive control: read slot with w_datRsp/s_comp/w_snpRsp/s_urgentRead
    # satisfied but w_comp=0, so compack is accepted without will_free.
    await h.reset()
    accepted = make_task(0x343, opcode=0x07, txnID=0x344, snpVec_0=1)
    await h.cycle(
        CycleInputs(s4=s4(accepted, dat=1, snp=1, compack=0, comp=0))
    )
    await h.cycle()
    await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
    await h.cycle(CycleInputs(rnRxrsp=rn_rsp(0x343, opcode=0x02)))
    exp, act = await h.cycle()
    h.compare("M-INFO-COMPACK-REG", exp, act)
    assert act.respinfo.slot(0).valid == 1
    assert act.respinfo.slot(0).w_compack == 1
    await drain_active_slots(h)
