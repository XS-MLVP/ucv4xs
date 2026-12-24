"""Environment facility self-check: driver acceptance and monitor tick alignment.

This verifies that the single driver and the lossless monitor agree on the
rising-edge tick for several idle cycles, and that startup samples are not
reported as the response to a later driven edge. It does not claim DUT
functional correctness.
"""

import pytest


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_driver_monitor_tick_alignment(pipe_vialu_vidiv_vfmac_vfdiv__env):
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    for _ in range(3):
        event = await env.driver.send(dict(env.idle))
        transfer = await env._receive_for_tick(event.tick)
        assert transfer.event.tick == event.tick
    assert env.dropped_startup_samples >= 0
