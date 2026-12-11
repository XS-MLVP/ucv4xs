"""Compare async reset with a matched, programmed quiet history."""

import pytest

from ..checker import CheckFailure
from ..env.ledger import cov
from ..transactions import Frame, ImmediateFrame, RegisterAccess, Slot, REGISTER_BASE


# Pinned register map and reset contract C-RESET-STATE/VALUE.
PROGRAMMED = dict(zip(Slot, (2, 0x7195_D3B6_42E8, 0xb, 2, 2, 6), strict=True))
RESET_IMAGES = dict(zip(Slot, (0, PROGRAMMED[Slot.VALUE], 0xf, 0, 0, 0), strict=True))


async def _quiet_images(bench, images, irq, *, reset, phase, half_tick):
    rows, checks = [], ()
    for slot, image in images.items():
        snap, compared = await bench.observe_quiet_reset(slot, image, irq, reset=reset, phase=phase)
        assert snap.half_tick == half_tick
        rows.append(snap)
        checks += compared
    readings = [(row.slot, hex(row.d.data)) for row in rows]
    print(f"{phase.value} reset={int(reset)} half_tick={half_tick} IRQ={irq} slots={readings}")
    return tuple(rows), checks


async def _quiet_reset_case(bus_error_pinned_register_path, assert_reset, *, first_write=False):
    async with bus_error_pinned_register_path() as bench:
        start_edge, start_tick, _ = bench.progress()
        # Accrued raises both IRQs on the last setup PutFull.
        slots = (*(slot for slot in Slot if slot is not Slot.ACCRUED), Slot.ACCRUED)
        for slot in slots:
            put = RegisterAccess(0, 3, 13, REGISTER_BASE + slot, 0xff,
                                 PROGRAMMED[slot], boundary_scope=True)
            after = (1, 1) if slot is Slot.ACCRUED else (0, 0)
            await bench.sample_edge(ImmediateFrame(put), irq_after=after)
        _, low, setup_uids = bench.progress()
        assert len(setup_uids) == 6 and bench.deliveries() == (setup_uids, setup_uids)
        programmed, checks = await _quiet_images(bench, PROGRAMMED, (1, 1), reset=False,
                                                 phase=cov.Phase.COMB, half_tick=low)
        if assert_reset:
            bench.start_reset_epoch()
        images, irq = (RESET_IMAGES, (0, 0)) if assert_reset else (PROGRAMMED, (1, 1))
        asserted, compared = await _quiet_images(bench, images, irq, reset=assert_reset,
                                                 phase=cov.Phase.NO_EDGE, half_tick=low)
        checks += compared

        if assert_reset:
            # Perturb only the expected value; retain the same measured reset.
            for field, value in (("d.data", PROGRAMMED[Slot.ENABLE]), ("irq_local", 1)):
                with pytest.raises(CheckFailure) as caught:
                    await bench.observe_quiet_reset(
                        Slot.ENABLE, images[Slot.ENABLE], irq, reset=True,
                        phase=cov.Phase.NO_EDGE, expected_override=(field, value))
                error = caught.value
                assert (error.code, error.field) == ("field_mismatch", field)
                assert error.snapshot.phase is cov.Phase.NO_EDGE and error.snapshot.uid is None
                assert error.snapshot.half_tick == low and error.snapshot.actual(field) != value

        high = {}
        for slot, image in images.items():
            high[slot], compared = await bench.step_quiet_reset(slot, image, irq, reset=assert_reset)
            checks += compared
        _, low, _ = bench.progress()
        await _quiet_images(bench, images, irq, reset=assert_reset,
                            phase=cov.Phase.COMB, half_tick=low)
        released, compared = await _quiet_images(bench, images, irq, reset=False,
                                                 phase=cov.Phase.NO_EDGE, half_tick=low)
        checks += compared
        idle, compared = await bench.step_quiet_reset(Slot.CAUSE, images[Slot.CAUSE], irq, reset=False)
        checks += compared
        assert bench.deliveries() == (setup_uids, setup_uids)

        written = ()
        if first_write:
            access = RegisterAccess(1, 3, 13, REGISTER_BASE + Slot.CAUSE, 1, 3, boundary_scope=True)
            await bench.sample_edge(ImmediateFrame(access), leaf_images=(0, 3), approved=True)
            pre, post, compared = bench.last_checked_edge()
            written = (pre, post)
            checks += compared
            images = {**images, Slot.CAUSE: 3}
        reads, compared = await bench.boundary_reads(images, readback=True, approved=True)
        checks += compared
        read_uids = tuple(snap.uid for snap in reads)
        assert len(read_uids) == 6 and None not in read_uids
        for _ in range(2):
            await bench.sample_edge(Frame(), irq_before=irq)
        bench.finish()
        edge, tick, planned_uids = bench.progress()
        target = written[0] if first_write else reads[0]
        first_uid = (int(assert_reset), idle[-1].edge + 1, setup_uids[-1][2] + 1)
        assert target.uid == first_uid
        assert planned_uids == setup_uids + ((first_uid,) if first_write else ()) + read_uids
        budget = 21 + first_write
        assert (edge - start_edge, tick - start_tick) == (budget, 2 * budget)

        if assert_reset:
            book = cov.Coverage()
            if not first_write:
                for slot, before, reset, release in zip(Slot, programmed, asserted, released, strict=True):
                    rows = (before, reset, *high[slot], release)
                    if slot is Slot.VALUE:
                        checkpoint, point, label = "C-RESET-VALUE", "quiet_known_value", "retained_and_padded"
                    else:
                        checkpoint, point, label = "C-RESET-STATE", "quiet_slot", slot.name.lower()
                    bench.credit_leaf(book, checkpoint, ("COV-RESET", point, label), reset, rows, checks)
                rows = (*programmed, *asserted, *released, *(row for pair in high.values() for row in pair))
                bench.credit_leaf(book, "C-RESET-STATE", ("COV-RESET", "quiet_slot", "irq"),
                                  asserted[0], rows, checks, data_mask=0)
            rows = (*released, *idle, *written, *reads)
            label = "write" if first_write else "read"
            bench.credit_leaf(book, "C-RESET-RELEASE", ("COV-RESET", "new_uid", label), target, rows, checks)


@pytest.mark.scenario("S-RESET-DEFAULT", "S-RESET-KEEP", "S-RESET-RESUME")
@pytest.mark.parametrize("assert_reset", (False, True), ids=("no-reset", "async-reset"))
async def test_programmed_quiet_async_reset(bus_error_pinned_register_path, assert_reset):
    await _quiet_reset_case(bus_error_pinned_register_path, assert_reset)


@pytest.mark.scenario("S-RESET-RESUME")
async def test_programmed_quiet_async_reset_first_write(bus_error_pinned_register_path):
    await _quiet_reset_case(bus_error_pinned_register_path, True, first_write=True)
