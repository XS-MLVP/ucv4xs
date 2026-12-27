"""Run the contract's minimum single-lane IRQ history on native L2Top."""

import pytest

from suites.cache.l2.testbenches.l2top.transactions import IrqLevels


@pytest.mark.api
@pytest.mark.scenario("S-TOPPASS")
async def test_nmi_0_level_transaction(l2top_env):
    """Check the first stable windows, one held rising edge and a settled clear."""
    low = IrqLevels()
    asserted_nmi = IrqLevels(("nmi_0",))

    async with l2top_env.irq_level("nmi_0") as irq:
        baseline = await irq.drive("baseline", low)
        asserted = await irq.drive("asserted", asserted_nmi)
        assert baseline.phase == "baseline" and baseline.offered == ()
        assert asserted.phase == "asserted" and asserted.offered == ("nmi_0",)
        assert asserted.edge == baseline.edge
        assert asserted.accepted and asserted.completed

        held = await irq.hold("held_across_edge")
        assert held.edge == asserted.edge + 1
        assert held.drive_edge == asserted.drive_edge
        assert held.accepted and held.completed

        cleared = await irq.drive("cleared", low)
        assert cleared.edge == held.edge
        assert cleared.accepted and cleared.completed
        assert baseline.input_widths == baseline.output_widths == (1,) * 7
        assert asserted.input_widths == asserted.output_widths == (1,) * 7
        assert held.input_widths == held.output_widths == (1,) * 7
        assert cleared.input_widths == cleared.output_widths == (1,) * 7
        irq.finish()
        assert irq.finished
