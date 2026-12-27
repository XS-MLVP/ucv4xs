"""Environment drive-window self-check for the mem_unit ToffeeUT project.

Verifies that a value driven in the falling-edge window is sampled by the DUT
at the very next rising edge, that the monitor capture equals a direct output
sample at the same stable phase, and that a single-cycle pulse is accepted
exactly once.  Marked ``selftest``/``envcheck``; never DUT functional evidence.
"""

import pytest

from suites.cache.llc.testbenches.mem_unit.env import Task


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_drive_window_single_cycle(mem_unit_env):
    task = Task(set=0x1234, tag=0x5A5A5A5, reqID=0x321, txnID=0x789, chiOpcode=0x01)
    reset_snapshot = await mem_unit_env.reset()

    snapshot = await mem_unit_env.alloc_s6(task, data_0=0x11, data_1=0x22)
    # The allocation is visible at the first rising edge after the falling
    # drive window: a one-cycle delayed write would leave the buffer empty.
    assert snapshot.cycle == reset_snapshot.cycle + 1
    assert snapshot.valid_slots() == [0]
    slot = snapshot.mem_info[0]
    assert (slot.set, slot.tag, slot.opcode, slot.reqID, slot.w_datRsp) == (
        task.set,
        task.tag,
        task.chiOpcode,
        task.reqID,
        1,
    )

    # The input pulse is deasserted after the accepted edge; a second edge must
    # not allocate another slot.
    next_snapshot = await mem_unit_env.tick()
    assert next_snapshot.cycle == snapshot.cycle + 1
    assert next_snapshot.valid_slots() == [0]

    # A direct sample at the same stable phase agrees with the monitor capture.
    direct = mem_unit_env.sample_outputs(cycle=next_snapshot.cycle)
    assert direct.mem_info_dicts() == next_snapshot.mem_info_dicts()
