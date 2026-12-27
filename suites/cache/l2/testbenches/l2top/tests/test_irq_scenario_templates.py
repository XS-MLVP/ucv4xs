"""Native CK-SIDE-SAMPLE histories from verification/l2top.md, lines 559–576.

Use the registered native env after ordinary non-scan reset has released
and the DUT is stable. In each drive's first settled window of the same
half-cycle, compare all seven Tile inputs and all seven core-side outputs
against the frozen IrqLevels command via expected_irq_levels. In business
order (NMI 0/1, PLIC 0/1, debug, CLINT 0/1), named lanes are high and
every other lane is low. The hold window uses the previous frozen command
at the next rising edge without a new drive.
"""

import pytest

from suites.cache.l2.testbenches.l2top.transactions import IrqLevels


def _report_checked_windows(**windows):
    """Retain the compared native vectors and edge counts in pytest capture."""
    for phase, window in windows.items():
        print(
            f"{phase}: Tile={window.inputs} core={window.outputs} "
            f"epoch={window.epoch} edge={window.edge} drive_edge={window.drive_edge}"
        )


@pytest.mark.scenario("SIDE-IRQ-LEVEL")
@pytest.mark.parametrize(
    "lane", ("nmi_1", "plic_0", "plic_1", "debug", "clint_0", "clint_1")
)
async def test_irq_level_remaining_lane(l2top_env, lane):
    """Use env.irq_level(lane) for the selected Tile lane.

    Drive baseline all-low, assert only lane, and hold that same one-hot
    vector across the next rising edge. Then clear all seven lanes in the
    first settled window of the same half-cycle as the clear command.
    Settle the history on normal exit after comparing baseline, asserted,
    held_across_edge, and cleared, including all non-selected lanes.
    """
    low = IrqLevels()
    async with l2top_env.irq_level(lane) as irq:
        baseline = await irq.drive("baseline", low)
        asserted = await irq.drive("asserted", IrqLevels((lane,)))
        held = await irq.hold("held_across_edge")
        cleared = await irq.drive("cleared", low)

        assert baseline.edge == asserted.edge == asserted.drive_edge
        assert held.edge == asserted.edge + 1
        assert held.drive_edge == asserted.drive_edge
        assert cleared.edge == held.edge == cleared.drive_edge

    _report_checked_windows(
        baseline=baseline, asserted=asserted, held_across_edge=held, cleared=cleared
    )


@pytest.mark.scenario("SIDE-IRQ-OVERLAP")
@pytest.mark.parametrize(
    'pair,first,second',
    (
        pytest.param("same_family", "nmi_0", "nmi_1", id="same_family"),
        pytest.param("cross_family", "plic_0", "clint_1", id="cross_family"),
    ),
)
async def test_irq_ordered_overlap(l2top_env, pair, first, second):
    """Use env.irq_overlap(pair) for the ordered Tile lane pair.

    Drive baseline all-low, then first alone, then first and second high
    together. Hold both high at the next rising edge
    (overlap_held_across_edge). Release first so only second remains high
    (remaining), then clear second for an all-low final window (cleared).
    Compare both seven-lane vectors in each window and settle all six
    comparisons on normal exit.
    """
    low = IrqLevels()
    async with l2top_env.irq_overlap(pair) as irq:
        baseline = await irq.drive("baseline", low)
        first_window = await irq.drive("first", IrqLevels((first,)))
        overlap = await irq.drive("overlap", IrqLevels((first, second)))
        held = await irq.hold("overlap_held_across_edge")
        remaining = await irq.drive("remaining", IrqLevels((second,)))
        cleared = await irq.drive("cleared", low)

        assert baseline.edge == first_window.edge == overlap.edge == overlap.drive_edge
        assert held.edge == overlap.edge + 1
        assert held.drive_edge == overlap.drive_edge
        assert held.edge == remaining.edge == cleared.edge == cleared.drive_edge

    _report_checked_windows(
        baseline=baseline,
        first=first_window,
        overlap=overlap,
        overlap_held_across_edge=held,
        remaining=remaining,
        cleared=cleared,
    )
