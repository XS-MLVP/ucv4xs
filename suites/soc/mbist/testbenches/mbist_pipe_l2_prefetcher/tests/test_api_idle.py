"""Check the DefaultConfig idle boundary on the registered native DUT."""

from asyncio import timeout
from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.checker import MbistChecker
from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.transactions import Command


async def observe_idle_window(mbist_pipe_l2_prefetcher_env):
    # CoupledL2.sv:6353-6375 ties all nine producer fields to zero.
    driven = await mbist_pipe_l2_prefetcher_env.drive(Command.idle())
    print(f"idle_drive edge={driven.edge_index} command={driven.after.command!r}")
    for edge in range(1, 4):
        sample = await mbist_pipe_l2_prefetcher_env.tick(check_idle=True)
        assert sample.edge_index == edge
        re = "".join(str(lane.read_enable) for lane in sample.after.lanes)
        we = "".join(str(lane.write_enable) for lane in sample.after.lanes)
        print(f"edge={edge} phase={sample.phase.value} "
              f"clock={sample.before.clock}->{sample.after.clock} reset={sample.after.reset} "
              f"re[lane 0..16]={re} we[lane 0..16]={we} compared=34")

    completion = mbist_pipe_l2_prefetcher_env.finish(observations=4, edges=3)
    assert completion.observations == 4 and completion.rising_edges == 3
    assert (completion.accepted, completion.responded, completion.completed,
            completion.cancelled, completion.outstanding) == (None,) * 5
    assert len(completion.open_checkpoints) == 6
    print(f"idle_window=settled {completion!r}")
    return sample


@pytest.mark.api
@pytest.mark.scenario("CAPTURE-NOOP", "EGRESS-SINGLE")
async def test_production_idle_re_we(mbist_pipe_l2_prefetcher_env):
    """Check only the all-zero post-bootstrap command boundary for three edges."""
    async with timeout(10):
        await mbist_pipe_l2_prefetcher_env.run(lambda: observe_idle_window(mbist_pipe_l2_prefetcher_env))


@pytest.mark.selftest
async def test_idle_checker_rejects_frozen_lane16_we(mbist_pipe_l2_prefetcher_env):
    """Flip a single bit in the frozen observation, outside native execution."""
    async with timeout(10):
        sample = await mbist_pipe_l2_prefetcher_env.run(lambda: observe_idle_window(mbist_pipe_l2_prefetcher_env))

    lanes = sample.after.lanes
    changed = (*lanes[:-1], replace(lanes[-1], write_enable=lanes[-1].write_enable ^ 1))
    corrupted = replace(sample, after=replace(sample.after, lanes=changed))
    checker = MbistChecker()
    checker.check_idle_edge(sample)
    with pytest.raises(
        AssertionError, match=r"^idle\.edge\[3\]\.lane\[16\]\.we: expected=0, actual=1$"
    ) as rejected:
        checker.check_idle_edge(corrupted)
    print(f"frozen_snapshot_control=rejected {rejected.value}")
