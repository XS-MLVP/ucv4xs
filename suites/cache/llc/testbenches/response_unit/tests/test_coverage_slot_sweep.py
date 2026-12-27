"""Native-coverage-directed legal sweeps across all sixteen ResponseUnit slots.

Every driven cycle is checked against the independent ``ResponseUnitModel``.
The test deliberately walks replicated slot paths so native line, branch, and
toggle coverage reflects real DUT behavior instead of relying on slot-0 hits.
"""

from __future__ import annotations

import pytest

from suites.cache.llc.testbenches.response_unit.env import CycleInputs, ReadyLevels
from suites.cache.llc.testbenches.response_unit.tests.scenario_support import (
    ScenarioHarness,
    bypass0,
    bypass1,
    drain_active_slots,
    make_task,
    rn_dat,
    rn_rsp,
    s4,
    s6,
    sn_dat,
    sn_rsp,
)


async def _checked_cycle(h: ScenarioHarness, inputs: CycleInputs | None = None):
    expected, actual = await h.cycle(inputs)
    h.env.compare_snapshot(
        "M-ALLOC-SELECT-SINGLE", expected=expected, actual=actual
    )
    return actual


@pytest.mark.scenario("S-ALLOC-SELECT")
async def test_coverage_all_slots_data_response_and_arbitration(response_unit_env):
    """Exercise replicated update and arbitration paths for every physical slot."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()

    # Phase 1: fill all slots with read-unique tasks, then apply every legal
    # per-slot data/response source and drain txdat through all 16 slots.
    transactions = [0x600 + index for index in range(16)]
    for index, txn_id in enumerate(transactions):
        task = make_task(
            txn_id,
            opcode=0x07,
            txnID=txn_id,
            snpVec_0=1,
            set=index,
            tag=0x500 + index,
            srcID=0x100 + index,
        )
        await _checked_cycle(
            h,
            CycleInputs(
                s4=s4(
                    task,
                    dat=1,
                    snp=0,
                    compack=0,
                    comp=0,
                    is_miss=index & 1,
                )
            ),
        )
        actual = await _checked_cycle(h)
        assert actual.respinfo.slot(index).reqID == txn_id

    full = await _checked_cycle(h)
    assert full.respinfo.valid_mask == 0xFFFF

    for index, txn_id in enumerate(transactions):
        data0 = (0xA0 + index) << 16 | index
        data1 = (0xB0 + index) << 16 | (0x80 + index)
        await _checked_cycle(
            h,
            CycleInputs(
                rnRxdat=rn_dat(
                    txn_id,
                    data0,
                    data_id=0,
                    opcode=0x01,
                    resp=0b100,
                    src=index + 1,
                )
            ),
        )
        await _checked_cycle(
            h,
            CycleInputs(
                rnRxdat=rn_dat(
                    txn_id,
                    data1,
                    data_id=2,
                    opcode=0x01,
                    resp=0b100,
                    src=index + 1,
                )
            ),
        )
        await _checked_cycle(
            h,
            CycleInputs(
                rnRxdat=rn_dat(
                    txn_id,
                    data0 ^ 0x55,
                    data_id=0,
                    opcode=0x01,
                    resp=0b100,
                    src=index + 1,
                ),
                rnRxrsp=rn_rsp(txn_id, opcode=0x01, src=index + 1),
            ),
        )
        await _checked_cycle(
            h, CycleInputs(rnRxrsp=rn_rsp(txn_id, opcode=0x01, src=0))
        )
        await _checked_cycle(
            h,
            CycleInputs(snRxdat=sn_dat(txn_id, data0 ^ 0x11, data_id=0)),
        )
        await _checked_cycle(
            h,
            CycleInputs(snRxdat=sn_dat(txn_id, data1 ^ 0x22, data_id=2)),
        )
        await _checked_cycle(
            h, CycleInputs(bypass0=bypass0(txn_id, data0 ^ 0x33))
        )
        await _checked_cycle(
            h,
            CycleInputs(
                bypass1=bypass1(txn_id, data0 ^ 0x44, data_id=0)
            ),
        )
        await _checked_cycle(
            h,
            CycleInputs(
                bypass1=bypass1(txn_id, data1 ^ 0x66, data_id=2)
            ),
        )
        await _checked_cycle(
            h, CycleInputs(snRxrsp=sn_rsp(txn_id, opcode=0x04))
        )

    # With every slot read-unique and ready, txdat arbitration must grant each
    # physical slot once and then go idle.
    for _ in range(16):
        actual = await _checked_cycle(
            h, CycleInputs(ready=ReadyLevels(txdat=1))
        )
        assert actual.txdat.valid == 1
    drained = await _checked_cycle(h, CycleInputs(ready=ReadyLevels(txdat=1)))
    assert drained.txdat.valid == 0

    # Complete every slot through the RN compack path and confirm bounded
    # release rather than retaining stale valid entries.
    for index, txn_id in enumerate(transactions):
        await _checked_cycle(
            h, CycleInputs(rnRxrsp=rn_rsp(txn_id, opcode=0x02))
        )
        await _checked_cycle(h)
        actual = await _checked_cycle(h)
        assert actual.respinfo.slot(index).valid == 0
    final = await _checked_cycle(h)
    assert final.respinfo.valid_mask == 0

    # Phase 2: force every physical slot through the urgent-read priority and
    # handshake path.
    await drain_active_slots(h)
    await h.reset()
    urgent_transactions = [0x700 + index for index in range(16)]
    for index, txn_id in enumerate(urgent_transactions):
        task = make_task(
            txn_id,
            opcode=0x00,
            txnID=txn_id,
            snpVec_0=0,
            set=0x100 + index,
            tag=0x700 + index,
            srcID=0x200 + index,
        )
        await _checked_cycle(
            h, CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=0))
        )
        await _checked_cycle(h)
    assert (await _checked_cycle(h)).respinfo.valid_mask == 0xFFFF

    for index, txn_id in enumerate(urgent_transactions):
        await _checked_cycle(
            h, CycleInputs(rnRxrsp=rn_rsp(txn_id, opcode=0x01, src=0))
        )
        urgent = await _checked_cycle(h)
        assert urgent.urgentRead.valid == 1
        await _checked_cycle(
            h, CycleInputs(ready=ReadyLevels(urgentRead=1))
        )
        idle = await _checked_cycle(h)
        assert idle.urgentRead.valid == 0

    # Phase 3: make every non-read slot txrsp-eligible and grant each physical
    # slot through the response arbiter.
    await drain_active_slots(h)
    await h.reset()
    response_transactions = [0x800 + index for index in range(16)]
    for index, txn_id in enumerate(response_transactions):
        task = make_task(
            txn_id,
            opcode=0x00,
            txnID=txn_id,
            snpVec_0=0,
            set=0x200 + index,
            tag=0x800 + index,
            srcID=0x300 + index,
        )
        await _checked_cycle(
            h, CycleInputs(s4=s4(task, dat=1, snp=0, compack=0, comp=0))
        )
        await _checked_cycle(h)

    for txn_id in response_transactions:
        await _checked_cycle(
            h, CycleInputs(rnRxrsp=rn_rsp(txn_id, opcode=0x01, src=0))
        )
        await _checked_cycle(
            h, CycleInputs(snRxrsp=sn_rsp(txn_id, opcode=0x04))
        )

    for _ in range(16):
        actual = await _checked_cycle(
            h, CycleInputs(ready=ReadyLevels(txrsp=1))
        )
        assert actual.txrsp.valid == 1
    final_response = await _checked_cycle(
        h, CycleInputs(ready=ReadyLevels(txrsp=1))
    )
    assert final_response.txrsp.valid == 0

    # Phase 4: allocate every physical slot through the s6 channel so its
    # replicated task and two-beat data write paths are executed as well.
    await drain_active_slots(h)
    await h.reset()
    s6_transactions = [0x900 + index for index in range(16)]
    for index, txn_id in enumerate(s6_transactions):
        task = make_task(
            txn_id,
            opcode=0x26,
            txnID=txn_id,
            snpVec_0=index & 1,
            set=0x300 + index,
            tag=0x900 + index,
            srcID=0x400 + index,
        )
        await _checked_cycle(
            h,
            CycleInputs(
                s6=s6(
                    task,
                    snp=index & 1,
                    data_0=((0xC0 + index) << 32) | index,
                    data_1=((0xD0 + index) << 32) | (0x100 + index),
                )
            ),
        )
        actual = await _checked_cycle(h)
        assert actual.respinfo.slot(index).reqID == txn_id
    s6_full = await _checked_cycle(h)
    assert s6_full.respinfo.valid_mask == 0xFFFF
    await drain_active_slots(h)
