"""Sampling-phase and handshake timing self-check for the ResponseUnit env.

Verifies the driver/monitor/snapshot chain on the real DUT: inputs driven
``AsRiseWrite`` take effect on the rising edge, the monitor snapshot at that
edge is the state the DUT presented during the cycle that ended there, and
handshakes pair that snapshot with the ready level driven for the edge.
These are environment self-checks, not DUT functional scenarios.
"""

import pytest

from suites.cache.llc.testbenches.response_unit.env import AllocS4, Bypass0, CycleInputs, ReadyLevels, Task


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_reset_clears_every_output(response_unit_env):
    snap = await response_unit_env.reset()
    assert snap.respinfo.valid_mask == 0
    assert snap.txrsp.valid == 0
    assert snap.txdat.valid == 0
    assert snap.urgentRead.valid == 0
    assert len(response_unit_env.monitor.history) >= 2
    assert response_unit_env.monitor.latest is snap


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_inputs_become_visible_on_the_next_edge_snapshot(response_unit_env):
    await response_unit_env.reset()
    task = Task(set=0x123, tag=0x456, reqID=0x11, txnID=0x11, chiOpcode=0x07)

    alloc = await response_unit_env.step(CycleInputs(s4=AllocS4(task=task, state_w_snpRsp=1)))
    assert alloc.outputs.respinfo.valid_mask == 0

    bypass = await response_unit_env.step(
        CycleInputs(bypass0=Bypass0(txnID=0x11, opcode=0x4, data=0xA5))
    )
    assert bypass.outputs.respinfo.valid_mask == 0x1
    slot = bypass.outputs.respinfo.slot(0)
    assert (slot.set, slot.tag, slot.reqID, slot.opcode) == (0x123, 0x456, 0x11, 0x07)
    assert slot.w_compdata == 0

    after = await response_unit_env.step(CycleInputs())
    assert after.outputs.respinfo.slot(0).w_compdata == 1
    assert after.outputs.txdat.valid == 1
    assert after.outputs.txdat.txnID == 0x11
    assert after.outputs.txdat.data_0 == 0xA5


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_ready_handshake_pairs_current_snapshot_with_edge_inputs(response_unit_env):
    await response_unit_env.reset()
    task = Task(set=0x7, tag=0x22, reqID=0x33, txnID=0x33, chiOpcode=0x07)
    await response_unit_env.step(CycleInputs(s4=AllocS4(task=task, state_w_snpRsp=1)))
    await response_unit_env.step(CycleInputs(bypass0=Bypass0(txnID=0x33, opcode=0x4, data=0x5A)))

    handshake = await response_unit_env.step(CycleInputs(ready=ReadyLevels(txdat=1)))
    assert handshake.outputs.txdat.valid == 1
    assert handshake.txdat_fire is not None
    assert handshake.txdat_fire.data_0 == 0x5A
    assert handshake.txrsp_fire is None

    settled = await response_unit_env.step(CycleInputs(ready=ReadyLevels(txdat=1)))
    assert settled.outputs.txdat.valid == 0
    assert settled.txdat_fire is None
