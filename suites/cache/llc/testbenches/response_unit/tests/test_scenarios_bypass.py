"""Real-DUT FG-COLLECT bypass scenario tests (stage 14.1).

Bypass writes are driven on a read slot whose two data beats were preloaded
with distinguishable old values, so priority and unwritten-beat preservation
are observable in the real ``txdat`` payload.  Every comparison uses the
independent ``ResponseUnitModel`` snapshot through ``ut_check``.
"""

import pytest

from suites.cache.llc.testbenches.response_unit.env import CycleInputs
from suites.cache.llc.testbenches.response_unit.tests.scenario_support import (
    ScenarioHarness,
    bypass0,
    bypass1,
    drain_active_slots,
    make_task,
    preload_read_slot_old_data,
    rn_dat,
    s4,
    sn_dat,
)


async def _prepare_read_slot_for_update(
    h: ScenarioHarness, req_id: int, old_0: int, old_1: int
):
    """Preload old beats into slot 0 then reallocate it as an s4 read slot."""
    await preload_read_slot_old_data(h, req_id, old_0, old_1)
    task = make_task(req_id, opcode=0x07, txnID=req_id, snpVec_0=1)
    await h.cycle(
        CycleInputs(s4=s4(task, dat=0, snp=1, compack=1, comp=1))
    )
    # Next snapshot shows the loaded slot with w_datRsp=0 (no txdat yet).
    await h.cycle()
    return task


@pytest.mark.scenario("S-BYPASS-0")
async def test_bypass0_writes_data0_and_sets_wdatrsp(response_unit_env):
    """M-BYPASS-0-DATA: bypassData_0 writes beat 0 and sets w_datRsp=1."""
    h = ScenarioHarness(response_unit_env)
    old_0 = (1 << 180) | 0x0A0A
    old_1 = (1 << 190) | 0x0B0B
    new_0 = (1 << 255) | 0xC0DE
    await _prepare_read_slot_for_update(h, 0x401, old_0, old_1)
    await h.cycle(
        CycleInputs(
            bypass0=bypass0(0x401, new_0, opcode=0x04)
        )
    )
    exp, act = await h.cycle()
    h.compare("M-BYPASS-0-DATA", exp, act)
    assert act.respinfo.slot(0).valid == 1
    assert act.respinfo.slot(0).w_compdata == 1
    assert act.txdat.valid == 1
    assert act.txdat.data_0 == new_0
    await drain_active_slots(h)


@pytest.mark.scenario("S-BYPASS-0")
async def test_bypass0_leaves_data1_at_old_value(response_unit_env):
    """M-BYPASS-0-OTHER: bypassData_0 does not write data_1."""
    h = ScenarioHarness(response_unit_env)
    old_0 = 0x1111
    old_1 = (1 << 200) | 0x2222
    new_0 = 0x3333
    await _prepare_read_slot_for_update(h, 0x402, old_0, old_1)
    await h.cycle(
        CycleInputs(bypass0=bypass0(0x402, new_0, opcode=0x04))
    )
    exp, act = await h.cycle()
    h.compare("M-BYPASS-0-OTHER", exp, act)
    assert act.txdat.valid == 1
    assert (act.txdat.data_0, act.txdat.data_1) == (new_0, old_1)
    await drain_active_slots(h)


@pytest.mark.scenario("S-BYPASS-1")
async def test_bypass1_writes_beat_selected_by_dataid_bit1(response_unit_env):
    """M-BYPASS-1-DATA: bypassData_1 writes beat 0 or beat 1 by dataID[1]."""
    h = ScenarioHarness(response_unit_env)
    old_0 = 0x0A00
    old_1 = (1 << 210) | 0x0B00

    # dataID[1]=0 selects beat 0; beat 1 keeps its old value.
    await _prepare_read_slot_for_update(h, 0x411, old_0, old_1)
    new_0 = (1 << 230) | 0xCAFE
    await h.cycle(
        CycleInputs(
            bypass1=bypass1(0x411, new_0, data_id=0, opcode=0x04)
        )
    )
    exp, act = await h.cycle()
    h.compare("M-BYPASS-1-DATA", exp, act)
    assert act.txdat.valid == 1
    assert (act.txdat.data_0, act.txdat.data_1) == (new_0, old_1)
    await drain_active_slots(h)

    # dataID[1]=1 selects beat 1; beat 0 keeps its old value.
    await _prepare_read_slot_for_update(h, 0x412, old_0, old_1)
    new_1 = (1 << 240) | 0xBEEF
    await h.cycle(
        CycleInputs(
            bypass1=bypass1(0x412, new_1, data_id=2, opcode=0x04)
        )
    )
    exp, act = await h.cycle()
    h.compare("M-BYPASS-1-DATA", exp, act)
    assert act.txdat.valid == 1
    assert (act.txdat.data_0, act.txdat.data_1) == (old_0, new_1)
    await drain_active_slots(h)


@pytest.mark.scenario("S-BYPASS-PRIO")
async def test_bypass_priority_bypass1_over_bypass0(response_unit_env):
    """M-BYPASS-PRIO: bypassData_1 wins over bypassData_0 on the same beat."""
    h = ScenarioHarness(response_unit_env)
    old_0, old_1 = 0x1001, 0x1002
    await _prepare_read_slot_for_update(h, 0x421, old_0, old_1)
    from_bypass0 = 0xB0B0
    from_bypass1 = 0xB1B1
    await h.cycle(
        CycleInputs(
            bypass0=bypass0(0x421, from_bypass0, opcode=0x04),
            bypass1=bypass1(0x421, from_bypass1, data_id=0, opcode=0x04),
        )
    )
    exp, act = await h.cycle()
    h.compare(
        "M-BYPASS-PRIO", exp, act, outcome="bypass1_over_bypass0"
    )
    assert act.txdat.valid == 1
    assert act.txdat.data_0 == from_bypass1
    assert act.txdat.data_1 == old_1
    await drain_active_slots(h)


@pytest.mark.scenario("S-BYPASS-PRIO")
async def test_bypass_priority_bypass0_over_rn(response_unit_env):
    """M-BYPASS-PRIO: bypassData_0 wins over rnRxdat on beat 0."""
    h = ScenarioHarness(response_unit_env)
    old_0, old_1 = 0x2001, 0x2002
    await _prepare_read_slot_for_update(h, 0x422, old_0, old_1)
    from_bypass0 = 0xA0A0
    from_rn = 0xC0C0
    await h.cycle(
        CycleInputs(
            bypass0=bypass0(0x422, from_bypass0, opcode=0x04),
            rnRxdat=rn_dat(
                0x422, from_rn, data_id=0, opcode=0x01, resp=0, src=0
            ),
        )
    )
    exp, act = await h.cycle()
    h.compare("M-BYPASS-PRIO", exp, act, outcome="bypass0_over_rn")
    assert act.txdat.valid == 1
    assert act.txdat.data_0 == from_bypass0
    assert act.txdat.data_1 == old_1
    await drain_active_slots(h)


@pytest.mark.scenario("S-BYPASS-PRIO")
async def test_bypass_priority_rn_over_sn(response_unit_env):
    """M-BYPASS-PRIO: rnRxdat wins over snRxdat for the same beat."""
    h = ScenarioHarness(response_unit_env)
    old_0, old_1 = 0x3001, 0x3002
    await _prepare_read_slot_for_update(h, 0x423, old_0, old_1)
    from_rn = 0xD0D0
    from_sn = 0x5050
    await h.cycle(
        CycleInputs(
            rnRxdat=rn_dat(
                0x423, from_rn, data_id=0, opcode=0x01, resp=0, src=0
            ),
            snRxdat=sn_dat(0x423, from_sn, data_id=0, opcode=0x04),
        )
    )
    # rnRxdat alone leaves w_datRsp=0 until the second beat arrives.
    second_beat = 0x5151
    await h.cycle(
        CycleInputs(snRxdat=sn_dat(0x423, second_beat, data_id=2, opcode=0x04))
    )
    exp, act = await h.cycle()
    h.compare("M-BYPASS-PRIO", exp, act, outcome="rn_over_sn")
    assert act.txdat.valid == 1
    assert act.txdat.data_0 == from_rn
    assert act.txdat.data_1 == second_beat
    await drain_active_slots(h)


@pytest.mark.scenario("S-BYPASS-PRIO")
async def test_bypass_old_unwritten_beat_is_preserved(response_unit_env):
    """M-BYPASS-OLD: the beat not written by a single bypass keeps its old value."""
    h = ScenarioHarness(response_unit_env)
    old_0 = 0x7001
    old_1 = (1 << 220) | 0x7002
    new_0 = 0x7003
    await _prepare_read_slot_for_update(h, 0x424, old_0, old_1)
    await h.cycle(
        CycleInputs(bypass0=bypass0(0x424, new_0, opcode=0x04))
    )
    exp, act = await h.cycle()
    h.compare("M-BYPASS-OLD", exp, act)
    assert act.txdat.valid == 1
    assert (act.txdat.data_0, act.txdat.data_1) == (new_0, old_1)
    await drain_active_slots(h)
