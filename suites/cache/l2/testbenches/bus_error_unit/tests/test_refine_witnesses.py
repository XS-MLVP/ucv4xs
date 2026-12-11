"""Stage 32: real paired histories and bounded closure, not product admission."""

from dataclasses import replace

import pytest

from ..checker import CheckFailure
from .test_native_put import FixedHistory
from ..transactions import Event, Frame, Request, Slot

OLD = 0x1020_3040_5060
REPORT = 0xA1B2_C3D4_E5F6
CONFIG = (Slot.ENABLE, Slot.GLOBAL_MASK, Slot.LOCAL_MASK)


def vector(*, cause=0, value=OLD, enable=15, global_mask=0, accrued=0, local_mask=0):
    return dict(zip(Slot, (cause, value, enable, global_mask, accrued, local_mask), strict=True))


async def setup(h, config, setting, *, previous_value=None):
    if previous_value is None:
        await h.start()
    else:
        bench = h.bench
        old = h.progress
        await bench.reset_level(True, select=Slot.VALUE)
        await bench.cycle(Frame(reset=True, select=Slot.VALUE))
        await bench.reset_level(False, select=Slot.VALUE)
        await bench.cycle(Frame(select=Slot.VALUE))
        h.progress = replace(old, epoch=old.epoch + 1, edge=old.edge + 2, half_tick=old.half_tick + 4)
        assert bench.progress() == h.progress
    await h.write(Slot.VALUE, 0xff, OLD, previous_value or 0, OLD,
                  known=0 if previous_value is None else 63, known_after=63)
    before = vector()
    # Execute the same setup transaction even for the baseline branch.
    await h.write(config, 0xff, setting, before[config], setting)
    before[config] = setting
    for slot, expected in before.items():
        await h.edge(slot, expected, get=True)
    return before


async def window(h, trace, uid, state, checkpoint, irq=(0, 0)):
    tail = tuple([await h.edge(Slot.CAUSE, state[Slot.CAUSE], irq=irq) for _ in range(2)])
    h.bench.close_window(trace, tail, target_uid=uid, readbacks=tuple(state),
                         checkpoints=(checkpoint,), budget=9)
    return tail


def check_pair(left, right, config, lo, hi):
    assert right.control is left
    assert (left.target.a.payload, left.target.reports, left.target.input_window) == (
        right.target.a.payload, right.target.reports, right.target.input_window)
    before = [{r.slot: r.d.data for r in t.prior} for t in (left, right)]
    name = config.name.lower()
    assert len(before[0]) == len(before[1]) == 6
    assert (before[0][name], before[1][name]) == (lo, hi)
    assert {k for k in before[0] if before[0][k] != before[1][k]} == {name}


def check_accounting(bench, keys, *, finished):
    for key in keys:
        item = bench.coverage_status()[key]
        assert (item.reached, item.compared, item.checked, item.failed, item.independent,
                item.completed) == (1, 1, 1, 0, 0, int(finished)), (key, item)
        if finished:
            print(f"actual accounting {key}: {item}")


@pytest.mark.scenario("S-CAUSE-SW")
@pytest.mark.parametrize("config", CONFIG, ids=("enable", "global_mask", "local_mask"))
async def test_cause_single_configuration_pair(bus_error_env, config):
    async def scenario(bench):
        h = FixedHistory(bench)
        lo, hi = (15, 0) if config is Slot.ENABLE else (0, 2)
        control = None
        for setting in (lo, hi):
            state = await setup(h, config, setting, previous_value=None if control is None else OLD)
            uid = (h.progress.epoch, h.progress.edge + 1, len(h.progress.offered) + 1)
            state[Slot.CAUSE] = 2
            trace = await h.edge(Slot.CAUSE, 0, after=2, put=(0x01, 2), readbacks=state, control=control)
            await window(h, trace, uid, state, "C-CAUSE")
            if control is not None:
                check_pair(control, trace, config, lo, hi)
            control = trace
        keys = (("COV-RECORD", "cause_config", config.name.lower()),)
        check_accounting(bench, keys, finished=False)
        assert bench.finish().outstanding == ()
        check_accounting(bench, keys, finished=True)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-IRQ-LEVEL")
@pytest.mark.parametrize("line,config", (("global", Slot.GLOBAL_MASK), ("local", Slot.LOCAL_MASK)),
                         ids=("global", "local"))
async def test_capture_single_mask_pair(bus_error_env, line, config):
    async def scenario(bench):
        h = FixedHistory(bench)
        control = None
        for setting in (0, 2):
            state = await setup(h, config, setting, previous_value=None if control is None else REPORT)
            state.update({Slot.CAUSE: 1, Slot.VALUE: REPORT, Slot.ACCRUED: 2})
            irq = (int(bool(setting) and line == "global"), int(bool(setting) and line == "local"))
            trace = await h.edge(Slot.VALUE, OLD, after=REPORT, event=("dcache", REPORT),
                                 irq_after=irq, readbacks=state, control=control)
            await window(h, trace, None, state, "C-IRQ", irq)
            if control is not None:
                check_pair(control, trace, config, 0, 2)
            control = trace
        keys = tuple(("COV-IRQ", "mask_capture_control", f"{line}__{tag}") for tag in ("masked", "unmasked"))
        check_accounting(bench, keys, finished=False)
        assert bench.finish().outstanding == ()
        check_accounting(bench, keys, finished=True)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-READ-SLOTS")
@pytest.mark.selftest
async def test_completion_identity_window_and_settlement_controls(bus_error_env):
    async def scenario(bench):
        target = await bench.cycle(Frame(Request(Slot.ENABLE), ready=True), readbacks=(Slot.ENABLE,))
        tails = (await bench.cycle(), await bench.cycle())
        uid = (0, 1, 1)
        obligation = dict(readbacks=(Slot.ENABLE,), checkpoints=("C-READ",), budget=4)
        with pytest.raises(CheckFailure, match="completion_uid"):
            bench.close_window(target, tails, target_uid=(0, 1, 2), **obligation)
        with pytest.raises(CheckFailure, match="completion_window"):
            bench.close_window(target, tails[::-1], target_uid=uid, **obligation)
        with pytest.raises(ValueError, match="readback selection"):
            bench.close_window(target, tails, target_uid=uid, **(obligation | {"readbacks": ()}))
        with pytest.raises(ValueError, match="checked trace"):
            bench.close_window(replace(target), tails, target_uid=uid, **obligation)
        bench.close_window(target, tails, target_uid=uid, **obligation)
        key = ("COV-DECODE", "read_slot", "enable")
        assert bench.coverage_status()[key].completed == 0
        held = Request(Slot.ENABLE, 7)
        await bench.cycle(Frame(held))
        with pytest.raises(CheckFailure, match="unaccepted_offer"):
            bench.finish()
        assert bench.coverage_status()[key].completed == 0
        await bench.cycle(Frame(held, ready=True))
        assert bench.finish().outstanding == ()
        assert bench.coverage_status()[key].completed == 1

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-READ-SLOTS")
@pytest.mark.parametrize("barrier", ("reset", "report", "put", "history_gap"))
@pytest.mark.selftest
async def test_checked_prior_stops_at_barrier(bus_error_env, barrier):
    async def scenario(bench):
        h = FixedHistory(bench)
        await setup(h, Slot.ENABLE, 15)
        clean = await bench.cycle()
        assert len(clean.prior) == 6
        await bench.cycle(Frame(Request(Slot.ENABLE), ready=True))
        if barrier == "reset":
            await bench.reset_level(True)
            await bench.reset_level(False)
        elif barrier == "report":
            await bench.cycle(Frame(event=Event("dcache", REPORT)))
        elif barrier == "put":
            await bench.cycle(Frame(Request(Slot.GLOBAL_MASK, write_data=1, put_mask=255), ready=True))
        else:
            # Facility negative control only: drop an actual checked observation.
            # Keep the older checked Gets, physical clock and all data unchanged.
            await bench.cycle()
            bench._history.pop()
        next_read = await bench.cycle(Frame(Request(Slot.CAUSE), ready=True))
        assert next_read.prior == ()
        resumed = await bench.cycle()
        assert len(resumed.prior) == 1 and resumed.prior[0] is next_read.target
        assert bench.finish().outstanding == ()

    await bus_error_env.run(scenario)
