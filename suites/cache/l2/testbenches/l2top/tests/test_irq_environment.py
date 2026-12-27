"""Facility checks for genuine DUT execution and intentional observation faults."""

import json
from dataclasses import replace
from unittest.mock import AsyncMock

import pytest

from suites.cache.l2.testbenches.l2top.coverage import IRQ_LANE_NAMES, IRQ_LEVEL_PHASES, IRQ_OVERLAP_PAIRS, IRQ_OVERLAP_PHASES
from suites.cache.l2.testbenches.l2top.env.driver import IrqDriver
from suites.cache.l2.testbenches.l2top.env.monitor import IrqMonitor
from suites.cache.l2.testbenches.l2top.transactions import IrqLevels


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _cross_counts(group):
    return {cross["name"]: cross["counts"] for cross in group.report()["crosses"]}


def _check_counts(group, axis, selections, phases):
    expected = {
        json.dumps([selection, phase], separators=(",", ":")): 1
        for selection in selections
        for phase in phases
    }
    assert _cross_counts(group) == {
        f"{axis}_by_observed_phase": expected,
        f"{axis}_by_compared_phase": expected,
    }


async def test_native_irq_histories(l2top_env):
    low = IrqLevels()
    for lane in IRQ_LANE_NAMES:
        async with l2top_env.irq_level(lane) as irq:
            baseline = await irq.drive("baseline", low)
            asserted = await irq.drive("asserted", IrqLevels((lane,)))
            held = await irq.hold("held_across_edge")
            cleared = await irq.drive("cleared", low)
            assert baseline.edge == asserted.edge == asserted.drive_edge
            assert held.edge == asserted.edge + 1
            assert held.drive_edge == asserted.drive_edge
            assert cleared.edge == held.edge == cleared.drive_edge

    for pair, (first, second) in IRQ_OVERLAP_PAIRS.items():
        async with l2top_env.irq_overlap(pair) as irq:
            await irq.drive("baseline", low)
            await irq.drive("first", IrqLevels((first,)))
            overlap = await irq.drive("overlap", IrqLevels((first, second)))
            held = await irq.hold("overlap_held_across_edge")
            remaining = await irq.drive("remaining", IrqLevels((second,)))
            await irq.drive("cleared", low)
            assert held.edge == overlap.edge + 1
            assert held.drive_edge == overlap.drive_edge
            assert tuple(lane for lane, bit in zip(IRQ_LANE_NAMES, remaining.outputs) if bit) == (second,)

    _check_counts(l2top_env.coverage.irq_level, "lane", IRQ_LANE_NAMES, IRQ_LEVEL_PHASES)
    _check_counts(l2top_env.coverage.irq_overlap, "pair", IRQ_OVERLAP_PAIRS, IRQ_OVERLAP_PHASES)


async def test_unexpected_core_lane_leaves_comparison_open(l2top_env, monkeypatch):
    sample = IrqMonitor.capture

    def wrong_core_lane(monitor):
        window = sample(monitor)
        if window.inputs[0]:
            # Keep the intended assertion and inject one spurious core lane.
            # A checker that only compares the selected lane will miss this.
            return replace(window, outputs=window.outputs[:-1] + (1,))
        return window

    monkeypatch.setattr(IrqMonitor, "capture", wrong_core_lane)
    with pytest.raises(AssertionError, match="clint_1"):
        async with l2top_env.irq_level("nmi_0") as irq:
            await irq.drive("baseline", IrqLevels())
            await irq.drive("asserted", IrqLevels(("nmi_0",)))

    crosses = _cross_counts(l2top_env.coverage.irq_level)
    asserted = '["nmi_0","asserted"]'
    assert crosses["lane_by_observed_phase"][asserted] == 1
    assert crosses["lane_by_compared_phase"][asserted] == 0


async def test_missing_clear_fails_finish_and_releases_driver(l2top_env):
    with pytest.raises(AssertionError, match="next IRQ phase='cleared'"):
        async with l2top_env.irq_level("nmi_1") as closed_irq:
            await closed_irq.drive("baseline", IrqLevels())
            await closed_irq.drive("asserted", IrqLevels(("nmi_1",)))
            await closed_irq.hold("held_across_edge")

    # Reclaim this same DUT without a reset. A stale session cannot drive it.
    async with l2top_env.irq_level("debug") as irq:
        with pytest.raises(RuntimeError, match="no longer owns the driver"):
            await closed_irq.drive("cleared", IrqLevels())
        await irq.drive("baseline", IrqLevels())
        await irq.drive("asserted", IrqLevels(("debug",)))
        await irq.hold("held_across_edge")
        await irq.drive("cleared", IrqLevels())


async def test_irq_api_rejects_before_driver_or_edge(l2top_env, monkeypatch):
    with pytest.raises(ValueError, match="unknown IRQ lane"):
        l2top_env.irq_level("nmi_2")
    with pytest.raises(ValueError, match="unknown IRQ pair"):
        l2top_env.irq_overlap("unregistered_pair")
    with pytest.raises(TypeError, match="pair must be a string"):
        l2top_env.irq_overlap(("nmi_0", "nmi_1"))
    with pytest.raises(TypeError, match="required.*lane"):
        l2top_env.irq_level()
    with pytest.raises(TypeError, match="unexpected.*value"):
        IrqLevels(value=1)
    with pytest.raises(TypeError, match="immutable tuple"):
        IrqLevels(["nmi_0"])
    with pytest.raises(TypeError, match="string names"):
        IrqLevels((2,))
    with pytest.raises(ValueError, match="unknown asserted IRQ lane"):
        IrqLevels(("nmi_2",))
    with pytest.raises(ValueError, match="duplicate asserted IRQ lane"):
        IrqLevels(("nmi_0", "nmi_0"))

    low = IrqLevels()
    high = IrqLevels(("nmi_0",))
    send = AsyncMock()
    hold_one_edge = AsyncMock()
    async with l2top_env.irq_level("nmi_0") as irq:
        baseline = await irq.drive("baseline", low)
        with monkeypatch.context() as patch:
            patch.setattr(IrqDriver, "send", send)
            patch.setattr(IrqMonitor, "hold_one_edge", hold_one_edge)
            with pytest.raises(TypeError, match="required.*levels"):
                await irq.drive("asserted")
            with pytest.raises(TypeError, match="unexpected.*level"):
                await irq.drive("asserted", high, level=2)
            with pytest.raises(TypeError, match="requires IrqLevels"):
                await irq.drive("asserted", {"asserted": ("nmi_0",)})
            with pytest.raises(TypeError, match="phase must be a string"):
                await irq.drive(1, high)
            with pytest.raises(ValueError, match="expected IRQ phase 'asserted'.*unknown"):
                await irq.drive("unknown", high)
            with pytest.raises(ValueError, match="expected IRQ phase 'asserted'.*cleared"):
                await irq.drive("cleared", low)
            with pytest.raises(ValueError, match="requires asserted lanes.*nmi_0"):
                await irq.drive("asserted", IrqLevels(("nmi_1",)))
            with pytest.raises(ValueError, match="requires drive"):
                await irq.hold("asserted")

        asserted = await irq.drive("asserted", high)
        with monkeypatch.context() as patch:
            patch.setattr(IrqDriver, "send", send)
            with pytest.raises(ValueError, match="requires hold"):
                await irq.drive("held_across_edge", high)

        send.assert_not_called()
        hold_one_edge.assert_not_called()
        held = await irq.hold("held_across_edge")
        cleared = await irq.drive("cleared", low)
        assert baseline.phase == "baseline" and baseline.offered == ()
        assert asserted.phase == "asserted" and asserted.offered == ("nmi_0",)
        assert baseline.accepted and asserted.accepted and held.accepted and cleared.accepted
        assert baseline.completed and asserted.completed and held.completed and cleared.completed
        assert baseline.input_widths == baseline.output_widths == (1,) * 7
        assert cleared.input_widths == cleared.output_widths == (1,) * 7
        assert baseline.outputs == cleared.outputs == (0, 0, 0, 0, 0, 0, 0)
        assert asserted.outputs == held.outputs == (1, 0, 0, 0, 0, 0, 0)
        assert asserted.edge == baseline.edge
        assert held.edge == asserted.edge + 1
        assert cleared.edge == held.edge
        irq.finish()
        assert irq.finished
        with pytest.raises(RuntimeError, match="already finished"):
            await irq.hold("cleared")


async def test_irq_baseline_comparison_is_required_at_exit(l2top_env, monkeypatch):
    capture = IrqMonitor.capture

    def wrong_baseline(monitor):
        window = capture(monitor)
        return replace(window, outputs=window.outputs[:-1] + (1,))

    low = IrqLevels()
    with pytest.raises(AssertionError, match=r"uncompared windows=\('baseline',\)"):
        async with l2top_env.irq_level("nmi_0") as irq:
            with monkeypatch.context() as patch:
                patch.setattr(IrqMonitor, "capture", wrong_baseline)
                with pytest.raises(AssertionError, match="clint_1"):
                    await irq.drive("baseline", low)
            await irq.drive("asserted", IrqLevels(("nmi_0",)))
            await irq.hold("held_across_edge")
            await irq.drive("cleared", low)
