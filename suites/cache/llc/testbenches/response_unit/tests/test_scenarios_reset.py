"""Real-DUT FG-RESET scenario tests (stage 14.1).

These tests drive the active-high asynchronous ``reset`` pin on the real DUT
while transaction slots and output arbiters hold state, and while concurrent
allocations / data updates / ready levels are driven.  They verify the
structurally confirmable clear-and-recover contract (FC-RESET); in-flight
cancellation / replay semantics remain open and are not claimed here.
"""

import pytest

from suites.cache.llc.testbenches.response_unit.coverage import sample_matrix_outcome
from suites.cache.llc.testbenches.response_unit.env import (
    CycleInputs,
    ReadyLevels,
    RespInfoOut,
    ResponseUnitModel,
    TxdatOut,
    TxrspOut,
    UrgentOut,
)
from suites.cache.llc.testbenches.response_unit.tests.scenario_support import (
    ScenarioHarness,
    bypass0,
    drain_active_slots,
    make_task,
    rn_rsp,
    s4,
    s6,
    sn_dat,
    wait_release,
)


def _assert_reset_outputs(snapshot) -> None:
    """FC-RESET: slot registers clear; txrsp.chiOpcode keeps its 7'h04 constant."""
    assert snapshot.txrsp == TxrspOut(chiOpcode=0x04)
    assert snapshot.txdat == TxdatOut()
    assert snapshot.urgentRead == UrgentOut()
    assert snapshot.respinfo.valid_mask == 0
    assert all(slot == RespInfoOut() for slot in snapshot.respinfo.slots)


@pytest.mark.scenario("S-RESET-CLEAR")
async def test_reset_assert_clears_slots_and_arbiter(response_unit_env):
    """M-RESET-ASSERT: high reset clears every slot and both arbiters."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task0 = make_task(0x900, opcode=0x00, txnID=0x901, set=0x11, tag=0x22)
    task1 = make_task(0x910, opcode=0x00, txnID=0x911, set=0x33, tag=0x44)
    await h.cycle(CycleInputs(s4=s4(task0, dat=1, snp=1, comp=1)))
    await h.cycle(CycleInputs(s4=s4(task1, dat=1, snp=1, comp=1)))
    await h.cycle()
    # Advance the txrsp arbiter so pendingMask/rrGrantMask are non-zero too.
    await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    await h.cycle()

    during, after = await h.async_reset(
        concurrent_inputs=CycleInputs(
            ready=ReadyLevels(txrsp=1, txdat=1, urgentRead=1)
        ),
        cycles=2,
    )
    zero = ResponseUnitModel().outputs()
    response_unit_env.compare_snapshot("M-RESET-ASSERT", expected=zero, actual=during)
    sample_matrix_outcome(response_unit_env.coverage, "M-RESET-ASSERT")
    _assert_reset_outputs(during)
    _assert_reset_outputs(after)


@pytest.mark.scenario("S-RESET-CLEAR")
async def test_reset_release_is_quiet_and_new_alloc_works(response_unit_env):
    """M-RESET-RELEASE: after release outputs stay zero and new allocation works."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x920, opcode=0x07, txnID=0x921, snpVec_0=1)
    await h.cycle(CycleInputs(s4=s4(task, dat=1, snp=1, comp=1)))
    await h.cycle()
    await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))

    during, after = await h.async_reset(cycles=2)
    zero = ResponseUnitModel().outputs()
    response_unit_env.compare_snapshot("M-RESET-RELEASE", expected=zero, actual=after)
    sample_matrix_outcome(response_unit_env.coverage, "M-RESET-RELEASE")
    _assert_reset_outputs(after)

    # A fresh allocation after release uses slot 0 and produces a normal txrsp.
    fresh = make_task(
        0x930, opcode=0x00, txnID=0x931, set=0x55, tag=0x66
    )
    await h.cycle(CycleInputs(s4=s4(fresh, dat=1, snp=1, compack=1, comp=1)))
    exp, act = await h.cycle()
    h.compare("M-RESET-RELEASE", exp, act)
    assert act.respinfo.valid_mask == 0x1
    assert act.respinfo.slot(0).valid == 1
    assert act.respinfo.slot(0).reqID == 0x930
    assert act.txrsp.valid == 1
    assert act.txrsp.txnID == 0x931

    await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    final = await wait_release(h, 0, timeout_cycles=4)
    assert final.respinfo.valid_mask == 0


@pytest.mark.scenario("S-RESET-CLEAR")
async def test_reset_priority_over_concurrent_inputs(response_unit_env):
    """M-RESET-CONCURRENT: reset wins over same-edge inputs and ready."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    pre = make_task(0x940, opcode=0x00, txnID=0x941, set=0x77, tag=0x88)
    await h.cycle(CycleInputs(s4=s4(pre, dat=1, snp=1, comp=1)))
    await h.cycle()

    concurrent = CycleInputs(
        s4=s4(
            make_task(0x950, opcode=0x00, txnID=0x951),
            dat=1,
            snp=1,
            compack=1,
            comp=1,
        ),
        s6=s6(
            make_task(0x952, opcode=0x07, txnID=0x953),
            snp=1,
            data_0=0x9500,
            data_1=0x9501,
        ),
        snRxdat=sn_dat(0x940, 0x9400, data_id=0, opcode=0x04),
        bypass0=bypass0(0x940, 0x9401, opcode=0x04),
        rnRxrsp=rn_rsp(0x940, opcode=0x02),
        ready=ReadyLevels(txrsp=1, txdat=1, urgentRead=1),
    )
    during, after = await h.async_reset(
        concurrent_inputs=concurrent, cycles=2
    )
    zero = ResponseUnitModel().outputs()
    response_unit_env.compare_snapshot("M-RESET-CONCURRENT", expected=zero, actual=during)
    response_unit_env.compare_snapshot("M-RESET-CONCURRENT", expected=zero, actual=after)
    sample_matrix_outcome(response_unit_env.coverage, "M-RESET-CONCURRENT")
    _assert_reset_outputs(during)
    _assert_reset_outputs(after)

    # No ghost slot may remain after the concurrent allocations are dropped.
    exp, act = await h.cycle()
    h.compare("M-RESET-CONCURRENT", exp, act)
    _assert_reset_outputs(act)

    # A normal allocation after the concurrent reset cycle still works.
    recovered = make_task(0x960, opcode=0x00, txnID=0x961)
    await h.cycle(CycleInputs(s4=s4(recovered, dat=1, snp=1, comp=1)))
    exp, act = await h.cycle()
    h.compare("M-RESET-CONCURRENT", exp, act)
    assert act.respinfo.valid_mask == 0x1
    assert act.respinfo.slot(0).reqID == 0x960
    assert act.txrsp.valid == 1
    await drain_active_slots(h)
