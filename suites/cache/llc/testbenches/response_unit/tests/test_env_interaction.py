"""Environment interaction self-checks for the ResponseUnit fixture.

These tests exercise the shared request/sampling/comparison chain of
``ResponseUnitEnv`` on the real DUT.  They are environment self-checks
(``@pytest.mark.selftest`` / ``@pytest.mark.envcheck``), not DUT functional
scenarios and not coverage credit.
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.llc.testbenches.response_unit.env import (
    AllocS4,
    Bypass0,
    CycleInputs,
    OutputSnapshot,
    OutstandingObligationError,
    ReadyLevels,
    RespInfoOut,
    RespInfoSnapshot,
    Task,
    TxdatOut,
    TxrspOut,
    UrgentOut,
)


def _read_task() -> Task:
    return Task(
        set=0x123,
        bank=1,
        tag=0x456,
        off=0x12,
        size=3,
        bufID=0xA,
        reqID=0x33,
        tgtID=0x111,
        srcID=0x222,
        txnID=0x33,
        homeNID=0x333,
        dbID=0x444,
        fwdNID=0x555,
        fwdTxnID=0x666,
        chiOpcode=0x07,
    )


def _expected_after_bypass() -> OutputSnapshot:
    """Independent expectation derived from the spec for one alloc+bypass flow."""
    loaded = RespInfoOut(
        valid=1,
        set=0x123,
        tag=0x456,
        opcode=0x07,
        reqID=0x33,
        w_snpRsp=1,
        w_compdata=1,
        w_compack=0,
        is_miss=0,
    )
    slots = (loaded,) + tuple(RespInfoOut() for _ in range(15))
    return OutputSnapshot(
        cycle=0,
        txrsp=TxrspOut(),
        txdat=TxdatOut(
            valid=1,
            tgtID=0x111,
            srcID=0x222,
            txnID=0x33,
            homeNID=0x333,
            dbID=0x444,
            resp=0,
            fwdState=0,
            data_0=0xD00D,
            data_1=0,
        ),
        urgentRead=UrgentOut(),
        respinfo=RespInfoSnapshot(slots=slots, slot_widths=tuple({} for _ in range(16))),
        widths={},
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_fixture_wires_driver_monitor_and_comparison(response_unit_env):
    """One env owns the single Execution and records requests and responses."""
    assert response_unit_env.execution is not None
    assert response_unit_env.driver.started
    assert response_unit_env.monitor.sampling is not None
    assert response_unit_env.binder.width_mismatches() == []

    await response_unit_env.reset()
    task = _read_task()
    alloc = await response_unit_env.step(CycleInputs(s4=AllocS4(task=task, state_w_snpRsp=1)))
    assert alloc.outputs.respinfo.valid_mask == 0
    assert alloc.fires() == {}

    # The request identity is offered in the alloc cycle; the next snapshot
    # carries the loaded slot so the request can be associated with its slot.
    loaded = await response_unit_env.step(
        CycleInputs(bypass0=Bypass0(txnID=0x33, opcode=0x4, data=0xD00D))
    )
    assert loaded.outputs.respinfo.slot(0).reqID == 0x33
    assert loaded.outputs.respinfo.valid_mask == 0x1

    response_edge = await response_unit_env.step(CycleInputs(ready=ReadyLevels(txdat=1)))
    assert response_edge.txdat_fire is not None
    assert response_edge.txdat_fire.txnID == 0x33
    assert response_edge.txdat_fire.data_0 == 0xD00D

    # handshake log is keyed by edge and channel for later matching
    txdat_fires = response_unit_env.fires("txdat")
    assert len(txdat_fires) == 1
    cycle, channel, payload = txdat_fires[0]
    assert (channel, payload.txnID) == ("txdat", 0x33)
    assert cycle == response_edge.cycle

    # obligations are tracked by identity and settled explicitly
    response_unit_env.add_obligation("txdat:0x33", "read data response for txn 0x33")
    assert set(response_unit_env.outstanding) == {"txdat:0x33"}
    response_unit_env.satisfy("txdat:0x33")
    assert response_unit_env.outstanding == {}
    assert [key for key, _ in response_unit_env.completed_obligations] == ["txdat:0x33"]

    before = len(response_unit_env.history)
    final = await response_unit_env.finish(timeout_cycles=4, observe_cycles=1, ready=ReadyLevels())
    assert isinstance(final, OutputSnapshot)
    assert len(response_unit_env.history) == before + 1  # only the requested observe cycle


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_finish_reports_unsettled_obligations_without_clearing_them(response_unit_env):
    """Bounded finish raises for a missing response and never fabricates one."""
    await response_unit_env.reset()
    response_unit_env.add_obligation("txrsp:0x99", "missing response must stay outstanding")
    history_before = len(response_unit_env.history)
    with pytest.raises(OutstandingObligationError, match="txrsp:0x99"):
        await response_unit_env.finish(timeout_cycles=2, observe_cycles=0, ready=ReadyLevels())
    # the bounded window advanced exactly the two idle cycles it was allowed
    assert len(response_unit_env.history) == history_before + 2
    assert set(response_unit_env.outstanding) == {"txrsp:0x99"}


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_reset_refuses_to_silently_drop_obligations(response_unit_env):
    """Reset cannot be used to hide unsettled requests; cancellation is explicit."""
    await response_unit_env.reset()
    response_unit_env.add_obligation("txdat:0x44", "in-flight before reset")
    with pytest.raises(OutstandingObligationError, match="txdat:0x44"):
        await response_unit_env.reset()
    dropped = response_unit_env.cancel_obligations("documented in-flight reset")
    assert set(dropped) == {"txdat:0x44"}
    assert [entry[0] for entry in response_unit_env.cancelled_obligations] == ["txdat:0x44"]
    snap = await response_unit_env.reset()
    assert snap.respinfo.valid_mask == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_compare_snapshot_accepts_good_sample_and_rejects_single_error(response_unit_env, response_unit_ut_check):
    """A spec-derived expected snapshot passes; one mutated field fails at the same check."""
    await response_unit_env.reset()
    task = _read_task()
    await response_unit_env.step(CycleInputs(s4=AllocS4(task=task, state_w_snpRsp=1)))
    await response_unit_env.step(CycleInputs(bypass0=Bypass0(txnID=0x33, opcode=0x4, data=0xD00D)))
    after = await response_unit_env.step(CycleInputs())
    actual = after.outputs

    expected = _expected_after_bypass()
    # comparison starts before any coverage classification and sees full values
    response_unit_env.compare_snapshot("M-TXDAT-FIELDS", expected=expected, actual=actual)

    bad = replace(actual, txdat=replace(actual.txdat, txnID=0x34))
    with pytest.raises(ScoreboardMismatch, match="M-TXDAT-FIELDS"):
        response_unit_env.compare_snapshot("M-TXDAT-FIELDS", expected=expected, actual=bad)
