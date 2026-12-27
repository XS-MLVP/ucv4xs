"""Real-DUT FG-ALLOC scenario tests (stage 14.1).

Each test drives legal allocation/update/handshake events through the public
cycle-input API, predicts every pre-edge output snapshot with the independent
``ResponseUnitModel`` and compares the real DUT snapshot through ``ut_check``
(``env.compare_snapshot``).  Functional coverage outcomes are sampled only
after the corresponding real-DUT comparison completed.  All release waits are
bounded.
"""

import pytest

from suites.cache.llc.testbenches.response_unit.env import CycleInputs, ReadyLevels
from suites.cache.llc.testbenches.response_unit.tests.scenario_support import (
    ScenarioHarness,
    drain_active_slots,
    make_task,
    preload_read_slot_old_data,
    rn_rsp,
    s4,
    s6,
    sn_rsp,
    wait_release,
)


async def _close_six_bits_via_read_path(h: ScenarioHarness, req_id: int):
    """Drive slot 0 to a will-free state without comparing a matrix here.

    Path: s4 read allocation (w_datRsp/w_snpRsp/s_urgentRead), txdat handshake
    (s_comp), snRxrsp opcode 0x04 (w_comp), rnRxrsp opcode 0x02 (w_compack).
    Returns the pre-edge snapshot of the final compack cycle (slot still valid).
    """
    task = make_task(req_id, opcode=0x07, txnID=req_id, snpVec_0=1)
    await h.cycle(CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=0)))
    await h.cycle()
    await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
    await h.cycle(CycleInputs(snRxrsp=sn_rsp(req_id, opcode=0x04)))
    _, last_valid = await h.cycle(
        CycleInputs(rnRxrsp=rn_rsp(req_id, opcode=0x02))
    )
    return last_valid


@pytest.mark.scenario("S-ALLOC-SELECT")
async def test_alloc_select_single_s4_and_s6(response_unit_env):
    """M-ALLOC-SELECT-SINGLE: single s4 and single s6 claim slot 0 after reset."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()

    task_s4 = make_task(0x101, opcode=0x00, tag=0x101)
    await h.cycle(CycleInputs(s4=s4(task_s4)))
    exp, act = await h.cycle()
    h.compare("M-ALLOC-SELECT-SINGLE", exp, act, outcome="s4")
    assert act.respinfo.valid_mask == 0x1
    assert act.respinfo.slot(0).reqID == 0x101
    await drain_active_slots(h)

    await h.reset()
    task_s6 = make_task(0x102, opcode=0x07, tag=0x202)
    await h.cycle(
        CycleInputs(s6=s6(task_s6, snp=0, data_0=0xA0, data_1=0xB0))
    )
    exp, act = await h.cycle()
    h.compare("M-ALLOC-SELECT-SINGLE", exp, act, outcome="s6")
    assert act.respinfo.valid_mask == 0x1
    assert act.respinfo.slot(0).reqID == 0x102
    await drain_active_slots(h)


@pytest.mark.scenario("S-ALLOC-SELECT")
async def test_alloc_select_dual_distinct_slots(response_unit_env):
    """M-ALLOC-SELECT-DUAL: same-cycle s4+s6 with two free slots occupy 0 and 1."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task_s4 = make_task(0x201, opcode=0x00, tag=0x301)
    task_s6 = make_task(0x202, opcode=0x07, tag=0x302)
    await h.cycle(
        CycleInputs(
            s4=s4(task_s4, dat=1, snp=1, compack=1, comp=1),
            s6=s6(task_s6, snp=1, data_0=1, data_1=2),
        )
    )
    exp, act = await h.cycle()
    h.compare("M-ALLOC-SELECT-DUAL", exp, act)
    assert act.respinfo.valid_mask == 0x3
    assert act.respinfo.slot(0).reqID == 0x202
    assert act.respinfo.slot(1).reqID == 0x201
    assert act.respinfo.slot(0).valid == 1
    assert act.respinfo.slot(1).valid == 1
    await drain_active_slots(h)


@pytest.mark.scenario("S-ALLOC-SELECT")
async def test_alloc_select_s6_priority_after_slot0_occupied(response_unit_env):
    """M-ALLOC-SELECT-S6PRIO: with slot 0 occupied, s6 takes 1 and s4 takes 2."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    await h.cycle(CycleInputs(s4=s4(make_task(0x301, opcode=0x00))))
    await h.cycle()  # slot 0 occupied

    task_s6 = make_task(0x302, opcode=0x07)
    task_s4 = make_task(0x303, opcode=0x00)
    await h.cycle(
        CycleInputs(
            s4=s4(task_s4, dat=1, snp=1, compack=1, comp=1),
            s6=s6(task_s6, snp=1, data_0=0xD0, data_1=0xD1),
        )
    )
    exp, act = await h.cycle()
    h.compare("M-ALLOC-SELECT-S6PRIO", exp, act)
    assert act.respinfo.valid_mask == 0x7
    assert act.respinfo.slot(0).reqID == 0x301
    assert act.respinfo.slot(1).reqID == 0x302  # s6 gets the lowest free slot
    assert act.respinfo.slot(2).reqID == 0x303  # s4 gets the next free slot
    await drain_active_slots(h)


@pytest.mark.scenario("S-ALLOC-SELECT")
async def test_alloc_select_full_drops_without_overwriting(response_unit_env):
    """M-ALLOC-SELECT-FULL: full and one-free-slot shortage drop extras silently."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    for index in range(16):
        await h.cycle(
            CycleInputs(s4=s4(make_task(0x400 + index, opcode=0x00)))
        )
        await h.cycle()
    exp, act = await h.cycle()
    assert act.respinfo.valid_mask == 0xFFFF

    # Full table: both allocation channels must be dropped, all slots held.
    overflow_s4 = make_task(0x4F0, opcode=0x00)
    overflow_s6 = make_task(0x4F1, opcode=0x07)
    await h.cycle(
        CycleInputs(
            s4=s4(overflow_s4),
            s6=s6(overflow_s6, snp=1, data_0=0xE0, data_1=0xE1),
        )
    )
    exp, act = await h.cycle()
    h.compare("M-ALLOC-SELECT-FULL", exp, act)
    assert act.respinfo.valid_mask == 0xFFFF
    assert [slot.reqID for slot in act.respinfo.slots] == [
        0x400 + index for index in range(16)
    ]
    await drain_active_slots(h)

    # 15 occupied: only s6 gets the remaining slot; the extra s4 is dropped.
    await h.reset()
    for index in range(15):
        await h.cycle(
            CycleInputs(s4=s4(make_task(0x500 + index, opcode=0x00)))
        )
        await h.cycle()
    shortage_s6 = make_task(0x5F6, opcode=0x07)
    shortage_s4 = make_task(0x5F4, opcode=0x00)
    await h.cycle(
        CycleInputs(
            s4=s4(shortage_s4),
            s6=s6(shortage_s6, snp=1, data_0=0xF0, data_1=0xF1),
        )
    )
    exp, act = await h.cycle()
    h.compare("M-ALLOC-SELECT-FULL", exp, act)
    assert act.respinfo.valid_mask == 0xFFFF
    assert act.respinfo.slot(15).reqID == 0x5F6
    assert all(slot.reqID != 0x5F4 for slot in act.respinfo.slots)
    await drain_active_slots(h)


@pytest.mark.scenario("S-ALLOC-WILLFREE")
async def test_alloc_willfree_slot_not_reused_on_release_cycle(response_unit_env):
    """M-ALLOC-WILLFREE-NOREUSE: new s4 goes to slot 1 while slot 0 is will_free."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x181, opcode=0x00, txnID=0x182)
    await h.cycle(
        CycleInputs(s4=s4(task, dat=1, snp=1, compack=1, comp=1))
    )
    await h.cycle()
    await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    # Next cycle snapshot is the will_free cycle for slot 0.  Drive a new s4
    # allocation on this very cycle; it must not reuse slot 0.
    await h.cycle(CycleInputs(s4=s4(make_task(0x183, opcode=0x00))))
    exp, act = await h.cycle()
    h.compare("M-ALLOC-WILLFREE-NOREUSE", exp, act)
    assert act.respinfo.valid_mask == 0x2
    assert act.respinfo.slot(0).valid == 0
    assert act.respinfo.slot(1).reqID == 0x183
    await drain_active_slots(h)


@pytest.mark.scenario("S-ALLOC-S4")
async def test_alloc_s4_loads_task_and_input_state(response_unit_env):
    """M-ALLOC-S4-LOAD: s4 loads task fields, snpVec, is_miss and input state bits."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(
        0x111,
        opcode=0x1B,
        txnID=0x222,
        set=0x5,
        tag=0x2A,
        resp=0b101,
        snpVec_0=1,
    )
    await h.cycle(
        CycleInputs(s4=s4(task, dat=1, snp=1, compack=1, comp=0, is_miss=1))
    )
    exp, act = await h.cycle()
    h.compare("M-ALLOC-S4-LOAD", exp, act)
    info = act.respinfo.slot(0)
    assert info.valid == 1
    assert (info.set, info.tag, info.opcode, info.reqID) == (
        0x5,
        0x2A,
        0x1B,
        0x111,
    )
    assert (info.w_snpRsp, info.w_compdata, info.w_compack, info.is_miss) == (
        1,
        1,
        1,
        1,
    )
    # w_comp input is 0, so txrsp is not yet eligible even though all other
    # qualification bits are observable.
    assert act.txrsp.valid == 0
    await drain_active_slots(h)


@pytest.mark.scenario("S-ALLOC-S4")
async def test_alloc_s4_forced_state_bits_observable(response_unit_env):
    """M-ALLOC-S4-FORCED: forced s_comp=0/s_urgentRead=1 on write and read slots."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    write_task = make_task(0x121, opcode=0x00, txnID=0x122, snpVec_0=1)
    await h.cycle(
        CycleInputs(
            s4=s4(write_task, dat=1, snp=1, compack=1, comp=1, is_miss=0)
        )
    )
    exp, act = await h.cycle()
    h.compare("M-ALLOC-S4-FORCED", exp, act)
    # txrsp eligibility proves s_comp=0 and w_comp/w_datRsp/w_snpRsp/s_urgentRead;
    # urgentRead.valid=0 proves the forced s_urgentRead=1.
    assert act.txrsp.valid == 1
    assert act.txrsp.txnID == 0x122
    assert act.urgentRead.valid == 0
    await drain_active_slots(h)

    await h.reset()
    read_task = make_task(0x123, opcode=0x07, txnID=0x124, snpVec_0=1)
    await h.cycle(
        CycleInputs(
            s4=s4(read_task, dat=1, snp=1, compack=1, comp=0, is_miss=0)
        )
    )
    exp, act = await h.cycle()
    h.compare("M-ALLOC-S4-FORCED", exp, act)
    assert act.txdat.valid == 1
    assert act.txdat.txnID == 0x124
    assert act.txrsp.valid == 0
    assert act.urgentRead.valid == 0
    await drain_active_slots(h)


@pytest.mark.scenario("S-ALLOC-S4")
async def test_alloc_s4_retains_stale_data_beats(response_unit_env):
    """M-ALLOC-S4-DATAHOLD: s4 writes no data; old beats appear on txdat."""
    h = ScenarioHarness(response_unit_env)
    old_0 = (1 << 200) | 0xA5A5
    old_1 = (1 << 240) | 0x5A5A
    await preload_read_slot_old_data(h, 0x131, old_0, old_1)

    task = make_task(0x133, opcode=0x07, txnID=0x134, snpVec_0=1)
    await h.cycle(
        CycleInputs(s4=s4(task, dat=1, snp=1, compack=1, comp=1))
    )
    exp, act = await h.cycle()
    h.compare("M-ALLOC-S4-DATAHOLD", exp, act)
    assert act.respinfo.slot(0).valid == 1
    assert act.respinfo.slot(0).reqID == 0x133
    assert act.txdat.valid == 1
    assert (act.txdat.data_0, act.txdat.data_1) == (old_0, old_1)

    # Close the six completion bits and confirm bounded release.
    await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
    await h.cycle(CycleInputs(rnRxrsp=rn_rsp(0x133, opcode=0x02)))
    final = await wait_release(h, 0, timeout_cycles=4)
    assert final.respinfo.valid_mask == 0


@pytest.mark.scenario("S-ALLOC-S6")
async def test_alloc_s6_forces_status_over_stale_slot_bits(response_unit_env):
    """M-ALLOC-S6-FORCED: s6 overwrites old state bits with forced values."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    # First use slot 0 as an s4 write and release it, leaving stale s_comp,
    # w_compack, w_snpRsp and w_comp bits behind in the slot registers.
    await h.cycle(
        CycleInputs(
            s4=s4(
                make_task(0x1A1, opcode=0x00, txnID=0x1A1),
                dat=1,
                snp=1,
                compack=1,
                comp=1,
            )
        )
    )
    await h.cycle()
    await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    await wait_release(h, 0, timeout_cycles=4)

    s6_task = make_task(
        0x1A2, opcode=0x00, txnID=0x1A3, snpVec_0=1, tag=0x7B
    )
    await h.cycle(
        CycleInputs(
            s6=s6(s6_task, snp=1, data_0=0x1111, data_1=0x2222)
        )
    )
    exp, act = await h.cycle()
    h.compare("M-ALLOC-S6-FORCED", exp, act)
    info = act.respinfo.slot(0)
    assert info.valid == 1
    assert (info.w_compdata, info.w_compack, info.w_snpRsp, info.is_miss) == (
        1,
        0,
        1,
        0,
    )
    # txrsp eligibility proves w_datRsp=1, w_comp=1, s_urgentRead=1 and the
    # forced s_comp=0 that cleared the stale value.
    assert act.txrsp.valid == 1
    assert act.urgentRead.valid == 0

    await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))
    await h.cycle(CycleInputs(rnRxrsp=rn_rsp(0x1A2, opcode=0x02)))
    final = await wait_release(h, 0, timeout_cycles=4)
    assert final.respinfo.valid_mask == 0


@pytest.mark.scenario("S-ALLOC-S6")
async def test_alloc_s6_loads_both_data_beats_and_txdat(response_unit_env):
    """M-ALLOC-S6-DATA: s6 loads both beats; txdat presents them next cycle."""
    h = ScenarioHarness(response_unit_env)
    data_0 = (1 << 210) | 0x1234
    data_1 = (1 << 250) | 0x5678
    await h.reset()
    task = make_task(0x211, opcode=0x07, txnID=0x212, snpVec_0=1)
    await h.cycle(
        CycleInputs(s6=s6(task, snp=1, data_0=data_0, data_1=data_1))
    )
    exp, act = await h.cycle()
    h.compare("M-ALLOC-S6-DATA", exp, act)
    assert act.txdat.valid == 1
    assert (act.txdat.data_0, act.txdat.data_1) == (data_0, data_1)
    assert act.txrsp.valid == 0

    exp, act = await h.cycle(CycleInputs(ready=ReadyLevels(txdat=1)))
    h.compare("M-ALLOC-S6-DATA", exp, act)
    assert act.txdat.valid == 1
    await h.cycle(CycleInputs(rnRxrsp=rn_rsp(0x211, opcode=0x02)))
    final = await wait_release(h, 0, timeout_cycles=4)
    assert final.respinfo.valid_mask == 0


@pytest.mark.scenario("S-ALLOC-FREE")
async def test_alloc_free_comb_suppresses_valid_on_will_free_cycle(response_unit_env):
    """M-ALLOC-FREE-COMB: respInfo valid drops combinationally on will_free."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    last_valid = await _close_six_bits_via_read_path(h, 0x1F0)
    assert last_valid.respinfo.slot(0).valid == 1
    exp, act = await h.cycle()  # will_free cycle
    h.compare("M-ALLOC-FREE-COMB", exp, act)
    assert act.respinfo.valid_mask == 0
    assert act.txdat.valid == 0 and act.txrsp.valid == 0

    exp, act = await h.cycle()  # cleared register after will_free
    h.compare("M-ALLOC-FREE-CLEAR", exp, act)
    assert act.respinfo.valid_mask == 0


@pytest.mark.scenario("S-ALLOC-FREE")
async def test_alloc_free_clear_on_next_cycle(response_unit_env):
    """M-ALLOC-FREE-CLEAR: slot register clears one edge after will_free."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    await _close_six_bits_via_read_path(h, 0x1F1)
    await h.cycle()  # will_free snapshot; edge releases
    exp, act = await h.cycle()  # cleared register snapshot
    h.compare("M-ALLOC-FREE-CLEAR", exp, act)
    assert act.respinfo.valid_mask == 0
    assert act.txdat.valid == 0 and act.txrsp.valid == 0


@pytest.mark.scenario("S-ALLOC-FREE")
async def test_alloc_free_missing_bit_does_not_release(response_unit_env):
    """M-ALLOC-FREE-NEG: missing w_compack keeps the slot valid until completed."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    task = make_task(0x1E0, opcode=0x00, txnID=0x1E1)
    await h.cycle(
        CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=1))
    )
    await h.cycle()
    await h.cycle(CycleInputs(ready=ReadyLevels(txrsp=1)))  # sets s_comp

    exp, act = await h.cycle()
    h.compare("M-ALLOC-FREE-NEG", exp, act)
    assert act.respinfo.valid_mask == 0x1
    assert act.respinfo.slot(0).valid == 1
    assert act.respinfo.slot(0).w_compack == 0

    exp, act = await h.cycle()
    h.compare("M-ALLOC-FREE-NEG", exp, act)
    assert act.respinfo.valid_mask == 0x1

    # Complete the last missing bit: the slot must now release.
    await h.cycle(CycleInputs(rnRxrsp=rn_rsp(0x1E0, opcode=0x02)))
    final = await wait_release(h, 0, timeout_cycles=4)
    assert final.respinfo.valid_mask == 0


@pytest.mark.scenario("S-ALLOC-FREE")
async def test_alloc_free_release_cycle_not_reusable(response_unit_env):
    """M-ALLOC-FREE-NOREUSE: an allocation in the will_free cycle skips that slot."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    await _close_six_bits_via_read_path(h, 0x1D0)
    # Current next cycle is the will_free cycle; allocate on it.
    await h.cycle(CycleInputs(s4=s4(make_task(0x1D1, opcode=0x00))))
    exp, act = await h.cycle()
    h.compare("M-ALLOC-FREE-NOREUSE", exp, act)
    assert act.respinfo.valid_mask == 0x2
    assert act.respinfo.slot(0).valid == 0
    assert act.respinfo.slot(1).reqID == 0x1D1
    await drain_active_slots(h)


@pytest.mark.scenario("S-ALLOC-FREE")
async def test_alloc_free_released_slot_is_reused(response_unit_env):
    """M-ALLOC-FREE-REUSE: after release the same lowest slot can be allocated."""
    h = ScenarioHarness(response_unit_env)
    await h.reset()
    await _close_six_bits_via_read_path(h, 0x1C0)
    await h.cycle()  # will_free
    await h.cycle()  # cleared
    await h.cycle(CycleInputs(s4=s4(make_task(0x1C1, opcode=0x00))))
    exp, act = await h.cycle()
    h.compare("M-ALLOC-FREE-REUSE", exp, act)
    assert act.respinfo.valid_mask == 0x1
    assert act.respinfo.slot(0).valid == 1
    assert act.respinfo.slot(0).reqID == 0x1C1
    await drain_active_slots(h)
