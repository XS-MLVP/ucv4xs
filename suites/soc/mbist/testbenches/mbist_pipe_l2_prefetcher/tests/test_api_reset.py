"""Check the bounded ordinary-mode reset no-transaction safety property."""

from asyncio import timeout
from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.checker import MbistChecker
from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.transactions import Phase


async def observe_internal_reset_window(mbist_pipe_l2_prefetcher_env):
    # The leaf reset input is already the parent ResetGen's internal reset.
    # Assert away from an edge, hold across its first three rising edges,
    # release away from an edge, then sample the first deasserted fourth edge.
    asserted = await mbist_pipe_l2_prefetcher_env.set_reset(1, check_reset_quiet=True)
    held_1 = await mbist_pipe_l2_prefetcher_env.tick(check_reset_quiet=True)
    held_2 = await mbist_pipe_l2_prefetcher_env.tick(check_reset_quiet=True)
    held_3 = await mbist_pipe_l2_prefetcher_env.tick(check_reset_quiet=True)
    released = await mbist_pipe_l2_prefetcher_env.set_reset(0, check_reset_quiet=True)
    first = await mbist_pipe_l2_prefetcher_env.tick(check_reset_quiet=True)
    events = (asserted, held_1, held_2, held_3, released, first)

    assert [event.phase for event in events] == [
        Phase.RESET_ASSERT,
        Phase.RESET_HOLD,
        Phase.RESET_HOLD,
        Phase.RESET_HOLD,
        Phase.RESET_RELEASE,
        Phase.FIRST_EDGE,
    ]
    assert [event.edge_index for event in events] == [0, 1, 2, 3, 3, 4]
    assert [(event.before.reset, event.after.reset) for event in events] == [
        (0, 1), (1, 1), (1, 1), (1, 1), (1, 0), (0, 0),
    ]

    completion = mbist_pipe_l2_prefetcher_env.finish(observations=6, edges=4)
    assert completion.observations == 6 and completion.rising_edges == 4
    assert (completion.accepted, completion.responded, completion.completed,
            completion.cancelled, completion.outstanding) == (None,) * 5
    assert len(completion.open_checkpoints) == 6
    print("reset_quiet_window=settled observations=6 edges=4 "
          "enable_fields_compared=408 open_checkpoints=6")
    return events


@pytest.mark.api
@pytest.mark.scenario("RESET-PHASES")
async def test_ordinary_reset_quiet_enable_boundary(mbist_pipe_l2_prefetcher_env):
    """Check only the bounded idle re/we safety property across reset phases."""
    async with timeout(10):
        await mbist_pipe_l2_prefetcher_env.run(lambda: observe_internal_reset_window(mbist_pipe_l2_prefetcher_env))


@pytest.mark.selftest
async def test_reset_quiet_checker_rejects_frozen_lane16_we(mbist_pipe_l2_prefetcher_env):
    """Flip one frozen first-edge write enable; the real idle inputs stay legal."""
    async with timeout(10):
        events = await mbist_pipe_l2_prefetcher_env.run(lambda: observe_internal_reset_window(mbist_pipe_l2_prefetcher_env))

    first = events[-1]
    lanes = first.after.lanes
    changed = (
        *lanes[:-1],
        replace(lanes[-1], write_enable=lanes[-1].write_enable ^ 1),
    )
    corrupted = replace(first, after=replace(first.after, lanes=changed))
    checker = MbistChecker()
    checker.check_reset_quiet(first)
    with pytest.raises(
        AssertionError,
        match=r"^reset\.phase\[first-edge-after-release\]\.after\.lane\[16\]\.we: "
              r"expected=0, actual=1$",
    ) as rejected:
        checker.check_reset_quiet(corrupted)
    print(f"frozen_reset_snapshot_control=rejected {rejected.value}")
