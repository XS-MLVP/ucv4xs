"""Source-pinned register scenarios through the public bounded agent."""

from dataclasses import replace

import pytest

from ..checker import CheckFailure
from ..env.completion import require_window
from ..env.ledger import cov
from ..model import matrix_register_state, report_register_state
from ..transactions import (DPublication, Event, Frame, ImmediateFrame, MatrixFrame, RegisterAccess,
                            REPORT_VALUE_MASKS, SOURCES as REPORT_SOURCES, Slot,
                            REGISTER_BASE as BASE, REGISTER_EMPTY_OFFSETS as EMPTY_OFFSETS,
                            REGISTER_VALUE_BITS as VALUE_BITS,
                            REGISTER_UPPER_TEST_BITS as UPPER_TEST_BITS)

OUTSIDE_OFFSET = 0x40
MATRIX_PRODUCERS = (
    'accepted corrupt fetch selected by ICacheMainPipe',
    'accepted ECC load, no kill, selected D-cache report, cacheErrorEnable and report_to_beu',
    'accepted denied/corrupt store response, block aligned, cacheErrorEnable',
    'ECC-enabled qualifying directory/data error selected by L2 slice arbitration',
)
REPORT_A = int.from_bytes(bytes.fromhex('37 98 6a 15 df 42'), 'little')
REPORT_B = int.from_bytes(bytes.fromhex('fe 2d 81 09 54 17'), 'little')
MATRIX_PAYLOADS = (0x854fc672a139, REPORT_A, 0xc16b94a2e580, 0x2e58a913fc71)


def _irq(images):
    accrued = images[Slot.ACCRUED]
    return tuple(int(bool(accrued & images[slot])) for slot in (Slot.GLOBAL_MASK, Slot.LOCAL_MASK))

INITIAL_BYTES = bytes.fromhex("24 e1 53 bc 76 08")
VALUE_BYTES = bytes.fromhex("a5 46 12 8e 63 9b")
INITIAL_VALUE = int.from_bytes(INITIAL_BYTES, "little")
VALUE = int.from_bytes(VALUE_BYTES, "little")
BOUNDARY_DATA = 0xA1_B2_C3_D4_E5_F6_17_A6
NARROW_SLOTS = tuple(slot for slot in Slot if slot is not Slot.VALUE)
SLOT_MASKS = {slot: {Slot.CAUSE: 3, Slot.VALUE: (1 << 48) - 1}.get(slot, 15) for slot in Slot}


def _lane0_after(images, slot, data):
    mask = SLOT_MASKS[slot] & 0xff
    assert (images[slot] ^ data) & mask
    return {**images, slot: (images[slot] & ~mask) | (data & mask)}


@pytest.mark.scenario("S-READ-FIXED-WINDOW")
async def test_absolute_get_byte_lanes_and_undefzero(bus_error_pinned_register_path):
    async with bus_error_pinned_register_path() as bench:
        # Isolated D-cache report acquires known Cause=1 and six known Value
        # bytes under the existing input plan. Follow it with a quiet edge.
        await bench.sample_edge(Frame(event=Event("dcache", VALUE)))
        await bench.sample_edge(Frame())
        cause_before = await bench.get(Slot.CAUSE, 1, source=17)
        value_before = await bench.get(Slot.VALUE, VALUE, source=17)
        # Both absolute Get images retain base bits 28/29 and select distinct
        # data with identical protocol fields. A payload is checked at E-.
        assert cause_before.a.address ^ value_before.a.address == 8
        assert all(s.a.address & 0x30000000 == 0x30000000 for s in (cause_before, value_before))

        # Each byte Get carries its own lane mask. Only its selected lane
        # is a TL read obligation. The two bytes have different data.
        initial = dict(zip(Slot, (1, VALUE, 15, 0, 2, 0), strict=True))
        await bench.boundary_reads(initial)
        lane0 = await bench.get(Slot.VALUE, VALUE_BYTES[0], source=20, size=0, approved=True)
        checks = bench.last_checked_edge()[2]
        lane1 = await bench.get(Slot.VALUE + 1, VALUE_BYTES[1] << 8, source=20, size=0, approved=True)
        checks += bench.last_checked_edge()[2]
        assert (lane0.a.address ^ lane1.a.address, lane0.a.mask, lane1.a.mask) == (1, 1, 2)

        hole = await bench.get(0x40, 0, source=17, approved=True)
        checks += bench.last_checked_edge()[2]
        assert hole.a.address ^ cause_before.a.address == 0x40
        assert hole.d.data == 0 and hole.accept and hole.consume
        cause_after = await bench.get(Slot.CAUSE, 1, source=17)
        value_after = await bench.get(Slot.VALUE, VALUE, source=17)
        await bench.get(Slot.ENABLE, 0xf, source=19)
        assert cause_before.d.data == cause_after.d.data == 1
        assert value_before.d.data == value_after.d.data == VALUE
        assert cause_before.uid != hole.uid != cause_after.uid
        await bench.boundary_reads(initial, readback=True)
        await bench.settle()
        book = cov.Coverage()
        for target, label, mask in ((lane0, "byte0", 0xff), (lane1, "byte1", 0xff00),
                                    (hole, "empty_word", (1 << 64) - 1)):
            bench.credit_leaf(book, "C-READ", ("COV-DECODE", "fixed_window", label),
                              target, (target,), checks, data_mask=mask)

async def test_value_putfull_upper_data_pair(bus_error_pinned_register_path):
    async with bus_error_pinned_register_path() as bench:
        writes, reads = [], []
        ignored_upper = 0xffff << VALUE_BITS
        for upper_data in (0, ignored_upper):
            # Restore and independently verify the same old implemented bytes
            # before each history so that a dropped second Put cannot pass.
            await bench.put_value(INITIAL_VALUE, source=16)
            await bench.get(Slot.VALUE, INITIAL_VALUE, source=18)
            # The existing aligned manager PutFull scope accepts bus data in
            # all lanes; the Value field only stores the low six lanes.
            request = RegisterAccess(0, 3, 23, BASE + Slot.VALUE, 0xff,
                                     VALUE | upper_data, boundary_scope=True)
            writes.append(await bench.sample_edge(ImmediateFrame(request)))
            reads.append(await bench.get(Slot.VALUE, VALUE, source=27))
        left, right = writes
        assert left.a.payload[:-1] == right.a.payload[:-1]
        assert left.a.data ^ right.a.data == ignored_upper
        assert all(item.a.data & ((1 << VALUE_BITS) - 1) == VALUE for item in writes)
        for write, read in zip(writes, reads, strict=True):
            assert read.uid != write.uid and read.edge == write.edge + 1
            assert read.d.data.to_bytes(8, "little") == VALUE_BYTES + bytes(2)
        assert reads[0].uid != reads[1].uid

@pytest.mark.scenario("S-LINK-UNMAPPED", "S-READ-UNMAPPED", "S-WRITE-BOUNDARY")
@pytest.mark.parametrize("offset", EMPTY_OFFSETS, ids=("empty6", "empty7"))
@pytest.mark.parametrize("operation", ("read", "write"))
async def test_pinned_empty_word_delivery(bus_error_pinned_register_path, offset, operation):
    async with bus_error_pinned_register_path() as bench:
        await bench.sample_edge(Frame(event=Event("dcache", VALUE)))
        # LocalMask=8 is a distinguishable neighbor, but does not select the
        # old D-cache accumulated bit. GlobalMask=0 is the mapped-zero control.
        setup = RegisterAccess(0, 3, 13, BASE + Slot.LOCAL_MASK, 0xff, 8, empty_scope=True)
        await bench.sample_edge(ImmediateFrame(setup))
        images = dict(zip(Slot, (1, VALUE, 15, 0, 2, 8), strict=True))
        for slot, image in images.items():
            item = RegisterAccess(4, 3, 9, BASE + slot, 0xff, empty_scope=True)
            await bench.sample_edge(ImmediateFrame(item), read_image=image)
        old = bench.progress()
        with pytest.raises(ValueError, match="empty-word target/setup scope"):
            RegisterAccess(4, 3, 9, BASE + 0x40, 0xff, empty_scope=True)
        assert old == bench.progress()
        write = operation == "write"
        request = RegisterAccess(0 if write else 4, 3, 23, BASE + offset,
                                 0xff, 0xA1_B2_C3_D4_E5_F6_17_0F if write else 0, empty_scope=True)
        book = await bench.empty_window(request, images)
        bench.finish()
        slot_name = f"empty{offset // 8}"
        keys = (("COV-LINK", "unmapped_delivery", f"{slot_name}__{operation}"),
                ("COV-DECODE", "write_boundary" if write else "unmapped", slot_name))
        for key in keys:
            status = book.status()[key]
            assert (status.reached, status.compared, status.checked, status.completed,
                    status.failed, status.independent) == (1, 1, 1, 1, 0, 0)
            print(f"{key}: {status}")

@pytest.mark.selftest
async def test_pinned_empty_read_comparator_control(bus_error_pinned_register_path):
    # Perturb only the expected Get data on a legal real empty6 transaction;
    # this is a checker-path negative control, not bad RTL or coverage credit.
    async with bus_error_pinned_register_path() as bench:
        request = RegisterAccess(4, 3, 7, BASE + 0x30, 0xff, empty_scope=True)
        expected_uid = (0, bench.edge + 1, 1)
        with pytest.raises(CheckFailure, match=r"field_mismatch .*d\.data") as caught:
            await bench.sample_edge(ImmediateFrame(request), read_image=1)
        assert caught.value.snapshot.uid == expected_uid
        assert caught.value.snapshot.d.data == 0
        assert bench.deliveries() == ((expected_uid,), (expected_uid,))
        print(f"expected-data perturbation rejected for {expected_uid}: {caught.value}")


@pytest.mark.scenario("S-LINK-UNMAPPED", "S-READ-UNMAPPED", "S-WRITE-BOUNDARY")
@pytest.mark.parametrize("operation", ("read", "write"))
async def test_pinned_outside_word_delivery(bus_error_pinned_register_path, operation):
    async with bus_error_pinned_register_path() as bench:
        images = await bench.boundary_setup()
        write = operation == "write"
        named = RegisterAccess(0 if write else 4, 3, 23, BASE, 0xff,
                               BOUNDARY_DATA if write else 0, boundary_scope=True)
        control = await bench.boundary_window(
            named, images, _lane0_after(images, Slot.CAUSE, named.data) if write else images)
        images = await bench.boundary_setup()
        target = await bench.boundary_window(replace(named, address=BASE + 0x40), images, images)
        keys = ("COV-LINK", "unmapped_delivery", f"outside__{operation}"),
        keys += (("COV-DECODE", "write_boundary" if write else "unmapped", "outside"),)
        bench.boundary_credit(target, keys, control=control)


@pytest.mark.selftest
async def test_pinned_outside_read_comparator_control(bus_error_pinned_register_path):
    async with bus_error_pinned_register_path() as bench:
        images = await bench.boundary_setup()
        before, _ = await bench.boundary_reads(images)
        request = RegisterAccess(4, 3, 23, BASE + 0x40, 0xff, boundary_scope=True)
        uid = (0, bench.edge + 1, len(bench.planned_uids) + 1)
        with pytest.raises(CheckFailure, match=r"field_mismatch .*d\.data") as caught:
            await bench.sample_edge(ImmediateFrame(request), read_image=1)
        snap = caught.value.snapshot
        assert snap.uid == uid and snap.delivered and snap.d.data == 0
        assert bench.checker.accepted[-1:] == bench.checker.consumed[-1:] == [uid]
        after, _ = await bench.boundary_reads(images, readback=True)
        assert tuple(snap.d.data for snap in before) == tuple(snap.d.data for snap in after)
        await bench.settle()


@pytest.mark.scenario("S-WRITE-BOUNDARY", "S-VALUE-MASK")
@pytest.mark.parametrize("slot,mask", [
    pytest.param(slot, mask, id=f"{slot.name.lower()}-{label}")
    for slot in Slot for mask, label in ((2, "byte0_off"), (0x80, "high_only"))
    if slot in NARROW_SLOTS or mask == 0x80
])
async def test_pinned_nonempty_mask_noop(bus_error_pinned_register_path, slot, mask):
    async with bus_error_pinned_register_path() as bench:
        images = await bench.boundary_setup(cause=0 if slot is Slot.VALUE else 1)
        request = RegisterAccess(1, 3, 23, BASE + slot, 1, BOUNDARY_DATA, boundary_scope=True)
        control = await bench.boundary_window(request, images, _lane0_after(images, slot, request.data))
        images = await bench.boundary_setup(cause=0 if slot is Slot.VALUE else 1)
        target = await bench.boundary_window(replace(request, mask=mask), images, images)
        if slot is Slot.VALUE:
            key = ("COV-RECORD", "ineffective_value_mask", "high_only__silent")
        else:
            label = "byte0_off" if mask == 2 else "high_only"
            key = ("COV-DECODE", "write_boundary", f"{slot.name.lower()}__{label}")
        bench.boundary_credit(target, (key,), control=control)


@pytest.mark.scenario("S-WAIT-HOLD", "S-WRITE-SLOTS")
@pytest.mark.parametrize("slot,blocked", [
    pytest.param(slot, count, id=f"{slot.name.lower()}-{count}")
    for slot in Slot for count in ((1, 3) if slot is Slot.VALUE else (1,))
])
async def test_pinned_finite_held_put(bus_error_pinned_register_path, slot, blocked):
    async with bus_error_pinned_register_path() as bench:
        images = await bench.boundary_setup()
        request = RegisterAccess(1, 3, 23, BASE + slot, 1, BOUNDARY_DATA, boundary_scope=True)
        control = await bench.boundary_window(request, images, _lane0_after(images, slot, request.data))
        images = await bench.boundary_setup()
        target = await bench.boundary_window(
            request, images, _lane0_after(images, slot, request.data), blocked=blocked,
            approved=slot is Slot.VALUE and blocked == 3)
        if slot is Slot.VALUE:
            keys = tuple(("COV-WAIT", point, f"write_{blocked}")
                         for point in ("hold_window", "release"))
        else:
            keys = (("COV-DECODE", "narrow_access", f"{slot.name.lower()}__wait"),)
        bench.boundary_credit(target, keys, control=control)
        if slot is Slot.VALUE and blocked == 3:
            released, held, checks, _ = target
            rows = (*held.history, held.target, held.after, released.target,
                    released.after, *released.readbacks)
            bench.credit_leaf(cov.Coverage(), "C-WAIT", ("COV-WAIT", "reset_low_held_put", "no_commit"),
                              held.target, rows, checks)


@pytest.mark.scenario("S-WRITE-BOUNDARY", "S-WRITE-FIXED-WINDOW")
async def test_pinned_aligned_size_pair(bus_error_pinned_register_path):
    async with bus_error_pinned_register_path() as bench:
        images = await bench.boundary_setup()
        request = RegisterAccess(1, 0, 23, BASE + Slot.VALUE, 1, BOUNDARY_DATA, boundary_scope=True)
        control = await bench.boundary_window(
            request, images, _lane0_after(images, Slot.VALUE, request.data), approved=True)
        images = await bench.boundary_setup()
        target = await bench.boundary_window(
            replace(request, size=3), images, _lane0_after(images, Slot.VALUE, request.data),
            approved=True)
        bench.boundary_credit(target, (("COV-DECODE", "write_boundary", "size"),), control=control)
        book = cov.Coverage()
        for window, label in ((control, "byte_lane"), (target, "word_partial")):
            trace, _, checks, _ = window
            rows = (trace.target, trace.after, *trace.prior, *trace.readbacks)
            bench.credit_leaf(book, "C-WRITE", ("COV-DECODE", "fixed_window_put", label),
                              trace.target, rows, checks)


@pytest.mark.scenario("S-LINK-UNMAPPED", "S-READ-UNMAPPED", "S-WRITE-BOUNDARY")
@pytest.mark.parametrize("operation", ("read", "write"))
async def test_pinned_outside_initially_blocked(bus_error_pinned_register_path, operation):
    async with bus_error_pinned_register_path() as bench:
        images = await bench.boundary_setup()
        await bench.boundary_reads(images)
        write = operation == "write"
        request = RegisterAccess(0 if write else 4, 3, 23, BASE + OUTSIDE_OFFSET,
                                 0xff, BOUNDARY_DATA if write else 0, boundary_scope=True)
        request_id = await bench.held_prefix(request, images, 3)
        await bench.release_held(request, images, images, request_id)
        bench.finish()


@pytest.mark.scenario("S-WAIT-HOLD")
@pytest.mark.parametrize("count", (1, 3))
@pytest.mark.parametrize("operation", ("read", "write"))
async def test_pinned_value_terminal_wait(bus_error_pinned_register_path, operation, count):
    async with bus_error_pinned_register_path() as bench:
        images = await bench.boundary_setup()
        await bench.boundary_reads(images)
        write = operation == "write"
        request = RegisterAccess(1 if write else 4, 3, 23, BASE + Slot.VALUE,
                                 1 if write else 0xff, BOUNDARY_DATA if write else 0, boundary_scope=True)
        request_id = await bench.held_prefix(request, images, count)
        # The terminal assertion above sees a still-outstanding Offer. Cleanup
        # keeps the same Offer and supplies its first ready edge afterwards.
        after = _lane0_after(images, Slot.VALUE, request.data) if write else images
        await bench.release_held(request, images, after, request_id)
        bench.finish()


@pytest.mark.selftest
async def test_pinned_blocked_outside_comparator_control(bus_error_pinned_register_path):
    async with bus_error_pinned_register_path() as bench:
        images = await bench.boundary_setup()
        await bench.boundary_reads(images)
        request = RegisterAccess(4, 3, 23, BASE + OUTSIDE_OFFSET, 0xff, boundary_scope=True)
        accepted, consumed = tuple(bench.checker.accepted), tuple(bench.checker.consumed)
        request_id = len(bench.planned_uids) + 1
        with pytest.raises(CheckFailure, match=r"field_mismatch .*d\.data") as caught:
            await bench.sample_edge(ImmediateFrame(request, ready=False), read_image=1, irq_before=_irq(images))
        snap = caught.value.snapshot
        assert snap.phase is cov.Phase.E_MINUS and snap.request == request_id
        assert snap.waiting and snap.uid is None and snap.d.data == 0
        assert tuple(bench.checker.accepted) == accepted and tuple(bench.checker.consumed) == consumed
        offer = bench.checker.offered[request_id]
        assert offer.accepted is None and offer.consumed is None
        print(f"blocked expected-data perturbation rejected for Offer {request_id}: {caught.value}")
        changed = replace(request, source=24)
        before = bench.edge, bench.monitor.half_tick()
        with pytest.raises(ValueError, match="pending A request must stay unchanged"):
            await bench.sample_edge(ImmediateFrame(changed), read_image=0)
        assert before == (bench.edge, bench.monitor.half_tick())
        print("changed-source cleanup rejected before pin drive")
        await bench.release_held(request, images, images, request_id)
        bench.finish()


def _qualified_d(bits):
    # Upstream prerequisites from the pinned publication review. Producer
    # integration is outside this native BEU fixture.
    return DPublication(bits, pipe_valid=True, cache_error_enable=True, report_to_beu=True)


def _report_put(slot, mask, data):
    return RegisterAccess(1, 3, 23, BASE + slot, mask, data, report_scope=True)




class ReportHistory:
    """Direct a bounded scenario through the existing native path and ledgers."""

    def __init__(self, bench, *, approved=False):
        self.bench = bench
        self.approved = approved
        self.images = None
        self.checks = ()
        self.phases = []

    async def seed(self, *, cause=0, enable=15, accrued=4, masks=(2, 9)):
        bench = self.bench
        self.images = dict(zip(Slot, (cause, INITIAL_VALUE, enable, masks[0], accrued, masks[1]), strict=True))
        restore = ((Slot.ACCRUED, 0), *((slot, self.images[slot]) for slot in Slot if slot != Slot.ACCRUED),
                   (Slot.ACCRUED, accrued))
        irq = bench._boundary_irq
        for i, (slot, data) in enumerate(restore, 1):
            access = RegisterAccess(0, 3, 13, BASE + slot, 0xff, data, boundary_scope=True)
            # Initial quiet writes establish all state without reading startup Value.
            next_irq = _irq(self.images) if i == len(restore) else (0, 0)
            await bench.sample_edge(ImmediateFrame(access), irq_before=irq, irq_after=next_irq)
            irq = next_irq
        self.start = len(bench.checker.accepted)
        self.prior = await self.reads(readback=False)
        return self

    async def reads(self, *, readback=True):
        rows = []
        for slot, image in self.images.items():
            access = RegisterAccess(4, 3, 9, BASE + slot, 0xff, boundary_scope=True)
            await self.bench.sample_edge(ImmediateFrame(access), read_image=image, readback=readback,
                                         irq_before=_irq(self.images), report_observation=True,
                                         approved=self.approved)
            pre, post, checks = self.bench._last_sample
            self.phases.append((pre, post))
            self.checks += checks
            rows.append(pre)
        return tuple(rows)

    async def edge(self, access=None, *, ready=True, event=None, reject=None, log=True):
        source, bits = event if event is not None else (None, 0)
        publication = _qualified_d(bits) if source == 1 else None
        if access is None:
            frame = Frame(select=Slot.VALUE, event=Event(('icache', 'dcache')[source], bits)
                          if source is not None else None)
            slot = Slot.VALUE
        else:
            frame = ImmediateFrame(access, ready=ready, publication=publication)
            slot = Slot(access.address - BASE)
        before = self.images
        after = report_register_state(before, access, ready, source, bits)
        image = before[slot]
        post_image = after[slot] ^ int(reject == 'd.data')
        irq_after = _irq(after)
        if reject == 'irq_local':
            irq_after = (irq_after[0], irq_after[1] ^ 1)
        response = ({'read_image': image} if access is not None and access.opcode == 4 else
                    {'leaf_images': (image, post_image)})
        await self.bench.sample_edge(frame, **response, irq_before=_irq(before), irq_after=irq_after,
                                     report_observation=True, d_publication=publication if access is None else None,
                                     approved=self.approved)
        pre, post, checks = self.bench._last_sample
        self.images = after
        self.phases.append((pre, post))
        self.checks += checks
        if log:
            print(f"phase E-/E+ edge={pre.edge} half_ticks={pre.half_tick}/{post.half_tick} "
                  f"Offer={pre.request} uid={pre.uid} A={pre.a} D={pre.d}/{post.d} "
                  f"raw={pre.raw} bits={bits:#014x} IRQ={pre.irq_global}{pre.irq_local}/"
                  f"{post.irq_global}{post.irq_local}")
        return pre, post

    async def matrix_edge(self, events=(), access=None, *, select=Slot.VALUE, reject=None):
        frame = MatrixFrame(access, events, select)
        before = self.images
        after = matrix_register_state(before, access, events)
        slot = select if access is None else Slot(access.address - BASE)
        pre_image, post_image = before[slot], after[slot] ^ int(reject == 'd.data')
        irq_after = _irq(after)
        if reject == 'irq_local':
            irq_after = (irq_after[0], irq_after[1] ^ 1)
        if access is not None and access.opcode == 4:
            response = {'read_image': pre_image}
            if events:
                response['read_after'] = post_image
        else:
            response = {'leaf_images': (pre_image, post_image)}
        await self.bench.sample_edge(frame, **response, irq_before=_irq(before), irq_after=irq_after,
                                     report_observation=True)
        pre, post, checks = self.bench._last_sample
        self.images = after
        self.phases.append((pre, post))
        self.checks += checks
        reports = ','.join(f'{name}={report.bits:#x}' for name, report in zip(REPORT_SOURCES, pre.reports, strict=True)
                           if report.valid)
        print(f'matrix edge={pre.edge} ticks={pre.half_tick}/{post.half_tick} slot={pre.slot} uid={pre.uid} '
              f'A.valid/ready={pre.a.valid}{pre.a.ready} D.valid/ready={pre.d.valid}{pre.d.ready} '
              f'D.data={pre.d.data:#x}/{post.d.data:#x} raw={pre.raw:#x}/{post.raw:#x} reports=[{reports}] '
              f'masks={before[Slot.GLOBAL_MASK]:#x}/{before[Slot.LOCAL_MASK]:#x} '
              f'IRQ={pre.irq_global}{pre.irq_local}/{post.irq_global}{post.irq_local}')
        return pre, post

    async def target(self, access, *, held=False, event=None):
        start = len(self.bench.checker.accepted), len(self.bench.checker.consumed)
        pair = await self.edge(access, ready=not held, event=event)
        release = None
        if held:
            pre, post = pair
            offer = self.bench.checker.offered[pre.request]
            pending = {uid for uid, item in self.bench.checker.offered.items()
                       if item.accepted is None or item.consumed is None}
            assert pending == {pre.request}
            assert self.bench._pending == (access, pre.request)
            assert (offer.epoch, offer.payload, offer.accepted, offer.consumed) == (0, access.payload, None, None)
            for snap in pair:
                assert snap.waiting and snap.d.valid and not snap.a.ready and not snap.d.ready
                assert snap.request == pre.request and snap.a.payload == offer.payload and snap.uid is None
            assert start == (len(self.bench.checker.accepted), len(self.bench.checker.consumed))
            print(f"held endpoint {post.edge} Offer={pre.request} accept_delta=0 consume_delta=0")
            release = await self.edge(access)
            first, _ = release
            assert self.bench.checker.offered[pre.request] is offer
            assert first.edge == pre.edge + 1 and first.request == pre.request
            assert offer.accepted == offer.consumed == first.uid and first.uid is not None
        return pair, release

    async def cutoff(self, first):
        """Check the first overlap's six immediate reads before later setup."""
        rows = await self.reads()
        for offset, row in enumerate(rows, 1):
            assert row.phase is cov.Phase.READBACK and row.delivered and not row.raw
            assert (row.edge, row.half_tick) == (first.edge + offset, first.half_tick + 2 * offset)
        return rows

    async def close(self, pair, *, prefix=(), release=None, matrix=False):
        history = tuple(snap for phases in prefix for snap in phases)
        readbacks = await self.reads()
        quiet_pairs = tuple([await self.edge(log=not matrix) for _ in range(2)])
        if matrix:
            for pre, post in quiet_pairs:
                print(f'quiet tail edge={pre.edge} ticks={pre.half_tick}/{post.half_tick} '
                      f'uid={pre.uid} A.valid/ready={pre.a.valid}{pre.a.ready} '
                      f'D.valid/ready={pre.d.valid}{pre.d.ready} D.data={pre.d.data:#x}/{post.d.data:#x} '
                      f'raw={pre.raw:#x}/{post.raw:#x} '
                      f'IRQ={pre.irq_global}{pre.irq_local}/{post.irq_global}{post.irq_local}')
        tail = tuple(pre for pre, _ in quiet_pairs)
        tail_phases = tuple(snap for phases in quiet_pairs for snap in phases) if matrix else ()
        end = release or pair
        uids = require_window(cov.Trace(*end, readbacks=readbacks), tail, target_uid=end[0].uid, budget=9)
        assert tail[-1].edge - pair[0].edge + 1 <= 12
        # Count every actual delivery after the seven setup writes against
        # both ledgers, including the isolated intermediate cutoff reads.
        actual = tuple(pre.uid for pre, _ in self.phases if pre.delivered)
        assert actual[-len(uids):] == uids
        for ledger in (self.bench.checker.accepted, self.bench.checker.consumed):
            assert tuple(ledger[self.start:]) == actual
        self.bench.checker.require_settled()
        self.bench._boundary_irq = _irq(self.images)
        prior = self.prior
        trace = cov.Trace(*pair, history=history, prior=prior, readbacks=readbacks,
                          value_known=63, value_known_after=63, release=release,
                          value_known_history=tuple((s.tick, 63) for s in dict.fromkeys((*prior, *history))),
                          tail=tail_phases)
        witness = f"A=D={actual} quiet={tuple(s.edge for s in tail)} outstanding=0"
        if matrix:
            reads = ' '.join(f'{s.slot}={s.d.data:#x}' for s in readbacks)
            uids = ' '.join(f'{epoch}/{edge}/{request}' for epoch, edge, request in actual)
            print(f'readbacks {reads} A=D UIDs [{uids}] outstanding=0')
        else:
            print(f"readbacks={tuple((s.slot, hex(s.d.data), s.uid) for s in readbacks)} {witness}")
        observed = {*pair, *history, *prior, *readbacks, *(release or ()), *tail_phases}
        return trace, tuple(c for c in self.checks if c.snapshot in observed), witness


def _report_credit(bench, result, control, key):
    target, checks, witness = result
    quiet, quiet_checks, quiet_witness = control
    target = replace(target, control=quiet)
    bench.finish()
    book = cov.Coverage()
    admission = cov.Admission(cov.PINNED_REPORT, target.target.tick, quiet.target.tick)
    checkpoint = next(p.checkpoint for p in cov.POINTS if (p.group, p.name) == key[:2])
    completed = (cov.Completion(checkpoint, target.target.tick, f"target {witness} control {quiet_witness}"),)
    assert book.sample(target, admission, checks + quiet_checks, completed) == (key,)
    status = book.status()[key]
    assert (status.reached, status.compared, status.checked, status.completed,
            status.independent, status.failed) == (1, 1, 1, 1, 1, 0), (key, status)
    print(f"{key} {status}")


@pytest.mark.scenario('S-CAUSE-COMPETE', 'S-CAUSE-MASK', 'S-CAUSE-CLEAR')
@pytest.mark.parametrize('variant', ('consumed', 'held', 'invalid-byte', 'clear-edge', 'later-report'))
async def test_pinned_report_cause(bus_error_pinned_register_path, variant):
    async with bus_error_pinned_register_path() as bench:
        clear = variant in ('clear-edge', 'later-report')
        access = _report_put(Slot.CAUSE, 2 if variant == 'invalid-byte' else 1, 0 if clear else 2)

        async def run(report):
            history = await ReportHistory(bench).seed(cause=2 if clear else 0)
            first, release = await history.target(access, held=variant == 'held',
                                                  event=(1, REPORT_A) if report else None)
            if variant != 'later-report':
                return await history.close(first, release=release)
            # Read both slots after the old nonzero clear edge, with at least
            # one quiet physical edge before the separately published report.
            await history.cutoff(first[0])
            await history.edge()
            prefix = tuple(history.phases[6:])
            last = await history.edge(event=(1, REPORT_B) if report else None)
            return await history.close(last, prefix=prefix)

        quiet, target = await run(False), await run(True)
        point, name = ({'invalid-byte': ('cause_invalid_byte', 'event'),
                        'clear-edge': ('cause_clear', 'clear_edge'), 'later-report': ('cause_clear', 'later_report')}
                       .get(variant, ('cause_competition', variant)))
        _report_credit(bench, target, quiet, ('COV-RECORD', point, name))


@pytest.mark.scenario('S-VALUE-COMPETE')
@pytest.mark.parametrize('variant', ('software', 'held'))
@pytest.mark.parametrize('mask_class', tuple(REPORT_VALUE_MASKS))
async def test_pinned_report_value(bus_error_pinned_register_path, mask_class, variant):
    async with bus_error_pinned_register_path() as bench:
        access = _report_put(Slot.VALUE, REPORT_VALUE_MASKS[mask_class], VALUE)
        quiet = await ReportHistory(bench).seed()
        pair, release = await quiet.target(access, held=variant == 'held')
        control = await quiet.close(pair, release=release)
        target = await ReportHistory(bench, approved=mask_class == "partial").seed()
        pair, release = await target.target(access, held=variant == 'held', event=(1, REPORT_A))
        result = await target.close(pair, release=release)
        _report_credit(bench, result, control, ('COV-RECORD', 'value_competition', f'{mask_class}__{variant}'))
        if mask_class == "partial":
            trace, checks, _ = result
            rows = (trace.target, trace.after, *trace.prior, *trace.readbacks, *(trace.release or ()))
            label = "held" if variant == "held" else "effective"
            bench.credit_leaf(cov.Coverage(), "C-VALUE", ("COV-RECORD", "reset_low_value_race", label),
                              trace.target, rows, checks)


@pytest.mark.scenario('S-VALUE-MASK')
async def test_pinned_report_high_value_mask(bus_error_pinned_register_path):
    async with bus_error_pinned_register_path() as bench:
        access = _report_put(Slot.VALUE, 0x80, UPPER_TEST_BITS | VALUE)
        quiet = await ReportHistory(bench, approved=True).seed()
        control = await quiet.close(await quiet.edge(access))
        target = await ReportHistory(bench, approved=True).seed()
        result = await target.close(await target.edge(access, event=(1, REPORT_A)))
        _report_credit(bench, result, control, ('COV-RECORD', 'ineffective_value_mask', 'high_only__report'))
        book = cov.Coverage()
        for run, label in ((control, "high_only_silent"), (result, "high_only_report")):
            trace, checks, _ = run
            rows = (trace.target, trace.after, *trace.prior, *trace.readbacks)
            bench.credit_leaf(book, "C-VALUE", ("COV-RECORD", "reset_low_value_race", label),
                              trace.target, rows, checks)


@pytest.mark.scenario('S-CAP-HISTORY')
async def test_pinned_report_distinct_consecutive_icache(bus_error_pinned_register_path):
    async with bus_error_pinned_register_path() as bench:
        async def run(report):
            history = await ReportHistory(bench).seed()
            first = await history.edge(event=(0, REPORT_A) if report else None)
            second = await history.edge(event=(0, REPORT_B) if report else None)
            return await history.close(second, prefix=(first,))

        quiet, target = await run(False), await run(True)
        _report_credit(bench, target, quiet, ('COV-CAPTURE', 'consecutive_icache', 'distinct_payloads'))


@pytest.mark.scenario('S-ENABLE-EDGE')
@pytest.mark.parametrize('variant', ('open_old', 'close_old', 'open_new', 'close_new'))
async def test_pinned_report_enable(bus_error_pinned_register_path, variant):
    async with bus_error_pinned_register_path() as bench:
        opening = variant.startswith('open')
        access = _report_put(Slot.ENABLE, 1, 15 if opening else 13)

        async def run(report):
            history = await ReportHistory(bench).seed(enable=13 if opening else 15)
            first = await history.edge(access, event=(1, REPORT_A) if report else None)
            if variant.endswith('old'):
                return await history.close(first)
            await history.cutoff(first[0])
            # Reopen Cause and clear the raw bit in both windows. Keep the
            # observed new Enable configuration and separately exercise it.
            await history.edge(_report_put(Slot.CAUSE, 1, 0))
            setup = await history.edge(_report_put(Slot.ACCRUED, 1, 4))
            await history.cutoff(setup[0])
            await history.edge()
            prefix = tuple(history.phases[6:])
            last = await history.edge(event=(1, REPORT_B) if report else None)
            return await history.close(last, prefix=prefix)

        quiet, target = await run(False), await run(True)
        _report_credit(bench, target, quiet, ('COV-CAPTURE', 'enable_transition', variant))


@pytest.mark.scenario('S-ACC-WRITE', 'S-ACC-BOUNDARY')
@pytest.mark.parametrize('variant', ('clear', 'set', 'wait_clear', 'wait_set', 'no_low_byte'))
async def test_pinned_report_accrued(bus_error_pinned_register_path, variant):
    async with bus_error_pinned_register_path() as bench:
        held = variant.startswith('wait')
        invalid = variant == 'no_low_byte'
        access = _report_put(Slot.ACCRUED, 2 if invalid else 1, 8 if variant.endswith('set') else 0)

        async def run(report):
            history = await ReportHistory(bench).seed(enable=13, accrued=8 if invalid else 4)
            pair, release = await history.target(access, held=held, event=(1, REPORT_A) if report else None)
            return await history.close(pair, release=release)

        quiet, target = await run(False), await run(True)
        point = 'accrued_boundary' if invalid else 'accrued_overwrite'
        _report_credit(bench, target, quiet, ('COV-IRQ', point, variant))


@pytest.mark.selftest
@pytest.mark.parametrize('field', ('d.data', 'irq_local'))
async def test_pinned_report_expected_field_rejection(bus_error_pinned_register_path, field):
    async with bus_error_pinned_register_path() as bench:
        history = await ReportHistory(bench).seed()
        access = _report_put(Slot.ACCRUED, 1, 8)
        with pytest.raises(CheckFailure, match='field_mismatch') as caught:
            await history.edge(access, event=(1, REPORT_A), reject=field)
        error = caught.value
        snap = error.snapshot
        assert error.field == field and snap.phase is cov.Phase.E_PLUS and snap.raw == 2
        after = report_register_state(history.images, access, True, 1, REPORT_A)
        assert snap.actual(field) == (after[Slot.ACCRUED] if field == 'd.data' else _irq(after)[1])
        uid = bench.checker.accepted[-1]
        assert uid == bench.checker.consumed[-1] == (0, snap.edge, snap.request)
        print(f"expected-only perturbation rejected after delivery {uid} {error}")
        history.images = after
        await history.reads()
        await history.edge()
        await history.edge()
        bench.finish()


def _matrix_credit(bench, result, control, companions, keys):
    target, checks, witness = result
    quiet, quiet_checks, quiet_witness = control
    target = replace(target, control=quiet, companions=tuple(t for t, _, _ in companions))
    bench.finish()
    book = cov.Coverage()
    admission = cov.Admission(cov.PINNED_MATRIX, target.target.tick, quiet.target.tick)
    completed = tuple(cov.Completion(checkpoint, target.target.tick, ' | '.join(
        (witness, quiet_witness, *(w for _, _, w in companions))))
        for checkpoint in dict.fromkeys(p.checkpoint for p in cov.POINTS
                                        if any((p.group, p.name) == key[:2] for key in keys)))
    actual = book.sample(target, admission, checks + quiet_checks + tuple(
        c for _, comparisons, _ in companions for c in comparisons), completed)
    assert set(actual) == set(keys), (actual, keys)
    for key in keys:
        status = book.status()[key]
        assert (status.reached, status.compared, status.checked, status.completed,
                status.independent, status.failed) == (1, 1, 1, 1, 1, 0), (key, status)
        print(f'{key} {status}')


@pytest.mark.scenario('S-CAP-MULTI', 'S-ACC-BOUNDARY')
@pytest.mark.parametrize('mode', ('enabled', 'high_disabled', 'no_redelivery'))
@pytest.mark.parametrize('vector', tuple(name for name, _ in cov.SOURCE_SETS))
async def test_pinned_report_matrix(bus_error_pinned_register_path, vector, mode):
    raw = dict(cov.SOURCE_SETS)[vector]
    events = tuple((i, MATRIX_PAYLOADS[i]) for i in range(4) if raw & (1 << i))
    high, low = events[-1], events[-2]
    enabled, disabled = 15, 15 ^ (1 << high[0])
    prior = 0 if raw == 15 else (15 ^ raw) & -(15 ^ raw)
    masks = (1 << high[0], 1 << low[0])
    print(f'conditional BEU leaf vector={vector} mode={mode} old_accrued={prior:#x} masks={masks}')
    for source, _ in events:
        print(f'{REPORT_SOURCES[source]} producer assumption: {MATRIX_PRODUCERS[source]}')
    async with bus_error_pinned_register_path() as bench:
        async def capture(payloads, enable):
            history = await ReportHistory(bench).seed(enable=enable, accrued=prior, masks=masks)
            pair = await history.matrix_edge(payloads)
            return await history.close(pair, matrix=True)

        async def reopen(initial, after_clear=()):
            history = await ReportHistory(bench).seed(enable=enabled, accrued=prior, masks=masks)
            first = await history.matrix_edge(initial)
            clear = await history.matrix_edge(access=_report_put(Slot.CAUSE, 1, 0))
            quiet_edge = await history.matrix_edge()
            endpoint = await history.matrix_edge(after_clear)
            return await history.close(endpoint, prefix=(first, clear, quiet_edge), matrix=True)

        if mode == 'no_redelivery':
            quiet = await reopen(())
            single = await capture((high,), enabled)
            other_enable = await capture(events, disabled)
            # Use a new payload from an eligible source whose accrued bit is already set.
            late = ((1, REPORT_B),) if high[0] == 1 else ((high[0], high[1] ^ 0x400),)
            positive = await reopen(events, late)
            result = await reopen(events)
            companions = (single, other_enable, positive)
        else:
            enable = enabled if mode == 'enabled' else disabled
            winner = high if mode == 'enabled' else low
            quiet = await capture((), enable)
            single = await capture((winner,), enable)
            other_enable = await capture(events, disabled if mode == 'enabled' else enabled)
            result = await capture(events, enable)
            companions = (single, other_enable)
        keys = (('COV-CAPTURE', 'multi_source', f'{vector}__{mode}'),)
        if mode == 'enabled':
            keys += (('COV-IRQ', 'accrued_boundary', vector),)
        _matrix_credit(bench, result, quiet, companions, keys)


def _matrix_get(slot):
    return RegisterAccess(4, 3, 9, BASE + slot, 0xff, boundary_scope=True)


@pytest.mark.scenario('S-CAUSE-CLEAR', 'S-ACC-BOUNDARY')
@pytest.mark.parametrize('slot', (Slot.CAUSE, Slot.ACCRUED), ids=('cause', 'accrued'))
async def test_pinned_report_adjacent_d_clear(bus_error_pinned_register_path, slot):
    print(f'dcache producer assumption for each physical edge: {MATRIX_PRODUCERS[1]}')
    async with bus_error_pinned_register_path() as bench:
        async def run(*, report, clear=True, cutoff=False):
            history = await ReportHistory(bench).seed(cause=2, accrued=4 if slot == Slot.CAUSE else 6,
                                                     masks=(2, 4))
            first = await history.matrix_edge(((1, REPORT_A),) if report else (),
                                              _report_put(slot, 1, 0) if clear else None, select=slot)
            if cutoff:
                return await history.close(first, matrix=True)
            read = _matrix_get(Slot.VALUE if slot == Slot.CAUSE else Slot.ACCRUED)
            second = await history.matrix_edge(((1, REPORT_B),) if report else (), read)
            return await history.close(second, prefix=(first,), matrix=True)

        quiet = await run(report=False)
        no_clear = await run(report=True, clear=False)
        cutoff = await run(report=True, cutoff=True)
        result = await run(report=True)
        keys = (tuple(('COV-RECORD', 'cause_clear_adjacent', mode) for mode in ('adjacent', 'continuous'))
                if slot == Slot.CAUSE else (('COV-IRQ', 'accrued_boundary', 'continuous_reassert'),))
        _matrix_credit(bench, result, quiet, (no_clear, cutoff), keys)


@pytest.mark.selftest
@pytest.mark.parametrize('field', ('d.data', 'irq_local'))
async def test_pinned_matrix_expected_field_rejection(bus_error_pinned_register_path, field):
    async with bus_error_pinned_register_path() as bench:
        accrued, value = (6, REPORT_B) if field == 'irq_local' else (0, MATRIX_PAYLOADS[3])
        history = await ReportHistory(bench).seed(cause=2 if accrued else 0, accrued=accrued, masks=(4, 2))
        if accrued:
            await history.matrix_edge(((1, REPORT_A),), _report_put(Slot.ACCRUED, 1, 0))
            access, events = _matrix_get(Slot.ACCRUED), ((1, value),)
            expected = 1
            recovery = {Slot.ACCRUED: 2}
        else:
            access, events = None, ((1, REPORT_A), (3, value))
            expected = value
            recovery = {Slot.CAUSE: 3, Slot.VALUE: value, Slot.ACCRUED: 10}
        before = (len(bench.checker.accepted), len(bench.checker.consumed))
        with pytest.raises(CheckFailure, match='field_mismatch') as caught:
            await history.matrix_edge(events, access, reject=field)
        error = caught.value
        snap = error.snapshot
        assert (error.field, snap.phase, snap.actual(field)) == (field, cov.Phase.E_PLUS, expected)
        assert snap.raw == (2 if accrued else 10) and snap.uid is None
        actual = [(0, snap.edge, snap.request)] if accrued else []
        assert bench.checker.accepted[before[0]:] == bench.checker.consumed[before[1]:] == actual
        print(f'expected-only rejection {error} delivered={actual}')
        history.images.update(recovery)
        await history.reads()
        await history.edge()
        await history.edge()
        bench.finish()
