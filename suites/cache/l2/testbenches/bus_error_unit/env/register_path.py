"""Bounded fixed-manager agent, composed from the DUT's sole driver and monitor."""

from contextlib import ExitStack, asynccontextmanager
from dataclasses import replace

from toffee import CombStable, Execution, FallingEdge, RisingEdge, Scoreboard, XCommClockBackend

from ..checker import LinkChecker, register_expected_fields
from ..transactions import (DPublication, Event, Frame, ImmediateFrame, MatrixFrame, RegisterAccess, Slot, uint,
                            REGISTER_BASE as BASE, REGISTER_EMPTY_OFFSETS as EMPTY_OFFSETS)
from .bundle import BusErrorBundle
from .completion import require_window
from .driver import FrameDriver
from .ledger import cov
from .monitor import PortMonitor

FULL = (1 << 64) - 1
LEAF_IMAGE = "docs/spec/design/bus_error_unit.md#c-write"
INITIAL_VALUE = int.from_bytes(bytes.fromhex("24 e1 53 bc 76 08"), "little")


OUTSIDE_OFFSET = 0x40
SLOT_MASKS = {slot: {Slot.CAUSE: 3, Slot.VALUE: (1 << 48) - 1}.get(slot, 15) for slot in Slot}
REPORT_STATE = "docs/spec/design/bus_error_unit.md#pinned-report-publication"
REPORT_BYTES = REPORT_STATE


def _irq(images):
    accrued = images[Slot.ACCRUED]
    return tuple(int(bool(accrued & images[slot])) for slot in (Slot.GLOBAL_MASK, Slot.LOCAL_MASK))


class RegisterPath:
    def __init__(self, driver, monitor, checker, clock):
        self.driver = driver
        self.monitor = monitor
        self.checker = checker
        self.clock = clock
        self.edge = 0
        self.epoch = 0
        self.planned_uids = []
        self.finished = False
        self._last_sample = None
        self._closures = []
        self._pending = None
        self._blocked = 0
        self._boundary_irq = (0, 0)
        self._last_report = None


    def progress(self):
        """Return immutable timing and request facts without native handles."""
        return self.edge, self.monitor.half_tick(), tuple(self.planned_uids)

    def deliveries(self):
        return tuple(self.checker.accepted), tuple(self.checker.consumed)

    def start_reset_epoch(self):
        """Open a new ledger epoch for an admitted quiet reset."""
        self._quiet_reset_frame(Slot.CAUSE, True)
        self.epoch += 1

    def last_checked_edge(self):
        return self._last_sample

    def credit_leaf(self, book, checkpoint, selector, target, rows, checks, *, data_mask=FULL):
        """Publish a checked leaf observation with independently compared fields."""
        self.checker.require_settled()
        assert self.checker.accepted == self.checker.consumed == self.planned_uids
        masks = {"reset": 1, "a.valid": 1, "a.ready": 1, "d.valid": 1, "d.ready": 1,
                 "accept": 1, "consume": 1, "irq_global": 1, "irq_local": 1,
                 "a.opcode": 15, "a.size": 3, "a.source": 31, "a.address": (1 << 30) - 1,
                 "a.mask": 255, "a.data": FULL, "d.opcode": 15, "d.size": 3, "d.source": 31}
        if data_mask:
            masks["d.data"] = data_mask
        fields = [(row, field, mask) for row in rows for field, mask in masks.items()]
        completion = cov.Completion(checkpoint, target.tick, f"A=D={self.planned_uids}; outstanding=0")
        book.sample_leaf(checkpoint, selector, fields, checks, completion)

    @staticmethod
    def expected(frame, read_image, irq):
        fields = register_expected_fields(frame, read_image)
        fields.update(irq_global=(irq[0], 1), irq_local=(irq[1], 1))
        if isinstance(frame, (ImmediateFrame, MatrixFrame)):
            fields["a.ready"] = int(frame.ready), 1
            fields["d.ready"] = int(frame.ready), 1
        return fields

    def _quiet_reset_frame(self, slot, reset):
        if self.finished or self._pending is not None:
            raise ValueError("quiet reset requires an open path with settled transactions")
        self.checker.require_settled()
        return Frame(reset=reset, select=slot)

    def _check_quiet_reset(self, frame, phase, half_tick, image, irq, expected_override=None):
        snap = self.monitor.capture(phase, self.epoch, self.edge, None, half_tick=half_tick)
        fields = self.expected(frame, None, irq)
        fields.update({
            "reset": (int(frame.reset), 1), "a.address": (int(frame.select), (1 << 30) - 1),
            "a.opcode": (4, 15), "a.size": (3, 3), "a.source": (0, 31),
            "a.mask": (0xff, 0xff), "a.data": (0, FULL),
            "d.opcode": (1, 15), "d.size": (3, 3), "d.source": (0, 31),
            "d.data": (image, FULL),
        })
        if expected_override is not None:
            field, value = expected_override
            fields[field] = (value, fields[field][1])
        checks, error = self.checker.inspect(snap, fields, (phase, self.epoch, self.edge, None),
                                             basis=cov.Basis.INDEPENDENT, source=cov.LEAF_ACCEPTANCE)
        if error is not None:
            raise error
        assert snap.uid is None
        return snap, checks

    async def observe_quiet_reset(self, slot, image, irq, *, reset, phase, expected_override=None):
        """Drive a silent slot selection and check settlement without a clock edge."""
        if phase not in (cov.Phase.COMB, cov.Phase.NO_EDGE):
            raise ValueError("quiet reset observation must not advance the clock")
        frame = self._quiet_reset_frame(slot, reset)
        half_tick = self.monitor.half_tick()
        self.driver.drive(frame)
        await CombStable()
        return self._check_quiet_reset(frame, phase, half_tick, image, irq, expected_override)

    async def step_quiet_reset(self, slot, image, irq, *, reset):
        """Compare the quiet register image immediately before and after one edge."""
        frame = self._quiet_reset_frame(slot, reset)
        low = self.monitor.half_tick()
        self.edge += 1
        self.driver.drive(frame)
        await CombStable()
        pre, before = self._check_quiet_reset(frame, cov.Phase.E_MINUS, low, image, irq)
        await RisingEdge(self.clock)
        await CombStable()
        post, after = self._check_quiet_reset(frame, cov.Phase.E_PLUS, low + 1, image, irq)
        await FallingEdge(self.clock)
        assert self.monitor.half_tick() == low + 2
        return (pre, post), before + after

    async def sample_edge(self, frame, *, read_image=None, readback=False,
                          leaf_images=None, irq_before=(0, 0), irq_after=None,
                          report_observation=False, d_publication=None, read_after=None,
                          approved=False):
        """Drive a locally admitted frame through the shared pin driver."""
        if self.finished:
            raise ValueError("register path already finished")
        matrix = type(frame) is MatrixFrame
        access = frame.request if matrix or type(frame) is ImmediateFrame else None
        if matrix and (not report_observation or d_publication is not None or self._pending):
            raise ValueError('matrix observations require the reset-low settled report path')
        if read_after is not None:
            if not (matrix and access is not None and access.opcode == 4 and frame.events):
                raise ValueError('changed post-Get image requires a co-edge qualified report')
            uint('post-Get leaf image', read_after, 64)
        boundary = access is not None and access.boundary_scope
        report_access = access is not None and access.report_scope
        pinned = access is not None and (access.empty_scope or boundary)
        offset = access.address - BASE if access is not None else None
        raw = sum(valid << i for i, (valid, _) in enumerate(frame.reports))
        if report_access and not report_observation:
            raise ValueError("report register scope requires phase comparisons")
        if report_observation:
            if matrix:
                if raw and self._last_report is not None and (
                        raw != 2 or self._last_report[0] != 2 or self._last_report[1] == frame.events[0][1]):
                    raise ValueError('consecutive matrix publications require distinct qualified D loads')
            elif raw == 2:
                publication = frame.publication if access is not None else d_publication
                if type(publication) is not DPublication or frame.reports[1] != (1, publication.bits):
                    raise ValueError("D-cache edge needs a qualified publication")
                if self._last_report is not None:
                    raise ValueError("D-cache report requires a quiet preceding edge")
            elif raw == 1:
                if (access is not None or frame.select is not Slot.VALUE or
                        self._last_report is not None and
                        (self._last_report[0] != 1 or self._last_report[1] == frame.reports[0][1])):
                    raise ValueError("I-cache adjacency needs distinct isolated Value observations")
            elif raw or d_publication is not None:
                raise ValueError("outside pinned singleton report scope")
            if access is None and leaf_images is not None and frame.select is not Slot.VALUE:
                if not (matrix and raw == 2 and frame.select in (Slot.CAUSE, Slot.ACCRUED)):
                    raise ValueError("inactive report selection requires Value or the adjacent D no-clear scope")
        if readback and (not pinned or access.opcode != 4 or offset not in SLOT_MASKS):
            raise ValueError("readback must be an admitted absolute named-slot Get")
        if access is not None:
            if access.opcode == 4:
                uint("planned Get image", read_image, 64)
                if leaf_images is not None:
                    raise ValueError("Get uses its read image")
            elif read_image is not None:
                raise ValueError("AccessAck has no read data obligation")
        elif (type(frame) not in (Frame, MatrixFrame) or frame.request is not None or frame.reset or frame.ready):
            raise ValueError("non-transfer edges require an admitted quiet/report frame")
        if leaf_images is not None:
            if not (boundary or report_observation):
                raise ValueError("leaf images require the pinned boundary or report scope")
            for image in leaf_images:
                uint("leaf write image", image, 64)
        if access is not None and not frame.ready:
            named_put = offset in SLOT_MASKS and access.opcode == 1 and access.mask == 1
            value_get = offset == Slot.VALUE and access.opcode == 4
            outside_word = offset == OUTSIDE_OFFSET and access.opcode in (0, 4)
            quiet_hold = (boundary and access.size == 3 and self._blocked < 3 and
                          (named_put or value_get or outside_word) and
                          (access.opcode == 4 or leaf_images is not None))
            report_hold = (report_access and not self._blocked and access.opcode == 1
                           and offset != Slot.ENABLE and access.mask & (0x3f if offset == Slot.VALUE else 1)
                           and leaf_images is not None)
            if not (quiet_hold or report_hold):
                raise ValueError("outside the finite held register scope")
        if self._pending is not None:
            held_access, _ = self._pending
            if access != held_access or (access.opcode != 4 and leaf_images is None):
                raise ValueError("pending A request must stay unchanged until release")
            if frame.ready and self._blocked not in (1, 3):
                raise ValueError("release requires one or three blocked edges")

        fields = self.expected(frame, read_image, irq_before)
        evidence = {}
        if pinned:
            fields["raw"] = 0, 15
            conditional = (cov.Basis.CHARACTERIZATION, LEAF_IMAGE)
            field_sources = {"irq_global": conditional, "irq_local": conditional}
            evidence = {"source": cov.PINNED_BOUNDARY if boundary else cov.PINNED_EMPTY,
                        "basis": cov.Basis.INDEPENDENT, "field_sources": field_sources}
            if offset in EMPTY_OFFSETS and access.opcode == 0:
                fields["d.data"] = 0, FULL
            if leaf_images is not None:
                fields["d.data"] = leaf_images[0], FULL
            if "d.data" in fields and (access.opcode != 4 or offset in SLOT_MASKS):
                field_sources["d.data"] = conditional
        if report_observation:
            fields["raw"] = raw, 15
            if access is None:
                opcode, size, source, address, mask, data = frame.payload
                fields.update({"a.opcode": (opcode, 15), "a.size": (size, 3),
                               "a.source": (source, 31), "a.address": (address, (1 << 30) - 1),
                               "a.mask": (mask, 255), "a.data": (data, FULL)})
            if leaf_images is not None:
                fields["d.data"] = leaf_images[0], FULL
            evidence = {"source": cov.PINNED_MATRIX if matrix else cov.PINNED_REPORT,
                        "basis": cov.Basis.INDEPENDENT,
                        "field_sources": {"d.data": (cov.Basis.INDEPENDENT, REPORT_BYTES),
                                          "irq_global": (cov.Basis.INDEPENDENT, REPORT_STATE),
                                          "irq_local": (cov.Basis.INDEPENDENT, REPORT_STATE)}}
        if approved:
            evidence = {"source": cov.LEAF_ACCEPTANCE, "basis": cov.Basis.INDEPENDENT}
        after_fields = dict(fields)
        if irq_after is not None:
            after_fields.update(irq_global=(irq_after[0], 1), irq_local=(irq_after[1], 1))
        if leaf_images is not None:
            after_fields["d.data"] = leaf_images[1], FULL
        if read_after is not None:
            after_fields["d.data"] = read_after, FULL

        self.edge += 1
        uid = None
        fire = access is not None and frame.ready
        ledger_start = (len(self.checker.accepted), len(self.checker.consumed))
        if access is not None:
            if self._pending is None:
                uid = len(self.planned_uids) + 1
                self.checker.offer(uid, self.epoch, frame.payload)
            else:
                _, uid = self._pending
            if fire:
                self.planned_uids.append((self.epoch, self.edge, uid))
                self._pending = None
                self._blocked = 0
            else:
                self._pending = (access, uid)
                self._blocked += 1

        low = self.monitor.half_tick()
        self.driver.drive(frame)
        await CombStable()
        pre = self.monitor.capture(cov.Phase.E_MINUS, self.epoch, self.edge, uid, half_tick=low, readback=readback)
        await RisingEdge(self.clock)
        assert self.monitor.half_tick() == low + 1
        phase = (cov.Phase.READBACK, cov.Phase.E_MINUS) if readback else cov.Phase.E_MINUS
        checks, error = self.checker.inspect(pre, fields, (phase, self.epoch, self.edge, uid),
                                             fire=fire, **evidence)
        await CombStable()
        post = self.monitor.capture(cov.Phase.E_PLUS, self.epoch, self.edge, uid, half_tick=low + 1)
        extra, post_error = self.checker.inspect(post, after_fields, (cov.Phase.E_PLUS, self.epoch, self.edge, uid), **evidence)
        await FallingEdge(self.clock)
        assert self.monitor.half_tick() == low + 2
        self._last_report = (raw, next(bits for valid, bits in frame.reports if valid)) if raw else None
        if error is not None or post_error is not None:
            raise error or post_error
        self._last_sample = pre, post, checks + extra
        assert not post.accept and not post.consume and post.uid is None
        deliveries = [(self.epoch, self.edge, uid)] if fire else []
        assert self.checker.accepted[ledger_start[0]:] == self.checker.consumed[ledger_start[1]:] == deliveries
        if uid is not None and not boundary:
            print(f"E- A/D uid={pre.uid} address={pre.a.address:#010x} mask={pre.a.mask:#04x} "
                  f"A.data={pre.a.data:#018x} D.opcode/size/source={pre.d.opcode}/{pre.d.size}/{pre.d.source} "
                  f"E+ delivery={int(post.consume)}")
        return pre

    async def get(self, offset, expected, *, source, size=3, approved=False):
        mask = 0xff if size == 3 else 1 << (offset % 8)
        access = RegisterAccess(4, size, source, BASE + offset, mask)
        return await self.sample_edge(ImmediateFrame(access), read_image=expected, approved=approved)

    async def put_value(self, data, *, source):
        access = RegisterAccess(0, 3, source, BASE + Slot.VALUE, 0xff, data)
        return await self.sample_edge(ImmediateFrame(access))

    async def empty_window(self, access, images):
        if not access.empty_scope or access.address - BASE not in EMPTY_OFFSETS:
            raise ValueError("target not in reviewed empty-word scope")
        if tuple(images) != tuple(Slot):
            raise ValueError("six ordered named-slot images required")
        target_uid = (0, self.edge + 1, len(self.planned_uids) + 1)
        await self.sample_edge(ImmediateFrame(access), read_image=0 if access.opcode == 4 else None)
        pre, post, checks = self._last_sample
        reads = []
        for slot, image in images.items():
            request = RegisterAccess(4, 3, 9, BASE + slot, 0xff, empty_scope=True)
            reads.append(await self.sample_edge(ImmediateFrame(request), read_image=image, readback=True))
            checks += tuple(c for c in self._last_sample[2] if c.snapshot is reads[-1])
        tail = tuple([await self.sample_edge(Frame()) for _ in range(2)])
        trace = cov.Trace(pre, post, readbacks=tuple(reads), value_known=63, value_known_after=63)
        uids = require_window(trace, tail, target_uid=target_uid, budget=9)
        for ledger in (self.checker.accepted, self.checker.consumed):
            assert tuple(uid for uid in ledger if pre.edge <= uid[1] <= tail[-1].edge) == uids
        book = cov.Coverage()
        assert ("COV-LINK", "unmapped_delivery", f"{pre.slot}__{pre.operation}") in book.sample(
            trace, cov.Admission(cov.PINNED_EMPTY, pre.tick), checks)
        self._closures.append((book, trace, uids, tuple(s.edge for s in tail)))
        return book

    async def boundary_setup(self, *, cause=1):
        images = dict(zip(Slot, (cause, INITIAL_VALUE, 11, 0, 2, 8), strict=True))
        restore = ((Slot.ACCRUED, 0), *((slot, images[slot]) for slot in Slot if slot != Slot.ACCRUED),
                   (Slot.ACCRUED, images[Slot.ACCRUED]))
        for slot, image in restore:
            access = RegisterAccess(0, 3, 13, BASE + slot, 0xff, image, boundary_scope=True)
            before_irq = self._boundary_irq if slot == Slot.ACCRUED and image == 0 else (0, 0)
            await self.sample_edge(ImmediateFrame(access), irq_before=before_irq, irq_after=(0, 0))
        self._boundary_irq = _irq(images)
        return images

    async def boundary_reads(self, images, *, readback=False, approved=False):
        reads, checks = [], ()
        for slot, image in images.items():
            access = RegisterAccess(4, 3, 9, BASE + slot, 0xff, boundary_scope=True)
            reads.append(await self.sample_edge(ImmediateFrame(access), read_image=image,
                                                readback=readback, irq_before=_irq(images), approved=approved))
            checks += tuple(c for c in self._last_sample[2] if c.snapshot is reads[-1])
        return tuple(reads), checks

    async def held_prefix(self, access, images, count):
        """Check a stand-alone blocked window before any ready/release drive."""
        assert count in (1, 3) and self._pending is None
        offset = access.address - BASE
        old = images.get(offset, 0)
        response = {"read_image": old} if access.opcode == 4 else {"leaf_images": (old, old)}
        accepted, consumed = tuple(self.checker.accepted), tuple(self.checker.consumed)
        request_id = len(self.planned_uids) + 1
        start_edge, start_tick = self.edge + 1, self.monitor.half_tick()
        for index in range(count):
            await self.sample_edge(ImmediateFrame(access, ready=False), **response, irq_before=_irq(images))
            pre, post, _ = self._last_sample
            for phase, snap, half_tick in ((cov.Phase.E_MINUS, pre, start_tick + 2 * index),
                                          (cov.Phase.E_PLUS, post, start_tick + 2 * index + 1)):
                assert (snap.phase, snap.half_tick, snap.epoch, snap.edge, snap.request) == (
                    phase, half_tick, 0, start_edge + index, request_id)
                assert snap.a.payload == access.payload and snap.waiting and snap.d.valid and not snap.a.ready
                assert snap.uid is None and (snap.raw, snap.reset, snap.d.data) == (0, 0, old)
            assert tuple(self.checker.accepted) == accepted
            assert tuple(self.checker.consumed) == consumed
        pending = {key for key, offer in self.checker.offered.items()
                   if offer.accepted is None or offer.consumed is None}
        assert pending == {request_id}
        offer = self.checker.offered[request_id]
        assert (offer.epoch, offer.payload, offer.accepted, offer.consumed) == (0, pre.a.payload, None, None)
        assert self._pending == (access, request_id) and self._blocked == count
        print(f"blocked endpoint edge={post.edge} half_tick={post.half_tick} "
              f"edges={start_edge}..{post.edge} accept_delta=0 consume_delta=0 "
              f"outstanding Offer={request_id} payload={offer.payload} D={post.d}")
        return request_id

    async def release_held(self, access, before, after, request_id):
        """Drive readiness only after the caller has checked the blocked window."""
        assert self._pending == (access, request_id)
        count = self._blocked
        start_edge = self.edge - count + 1
        old = before.get(access.address - BASE, 0)
        new = after.get(access.address - BASE, 0)
        response = {"read_image": old} if access.opcode == 4 else {"leaf_images": (old, new)}
        uid = (0, self.edge + 1, request_id)
        await self.sample_edge(ImmediateFrame(access), **response,
                               irq_before=_irq(before), irq_after=_irq(after))
        pre, post, _ = self._last_sample
        reads, _ = await self.boundary_reads(after, readback=True)
        tail = tuple([await self.sample_edge(Frame(), irq_before=_irq(after)) for _ in range(2)])
        trace = cov.Trace(pre, post, readbacks=reads)
        uids = require_window(trace, tail, target_uid=uid, budget=9)
        assert tail[-1].edge - start_edge + 1 == count + 9 <= 12
        for ledger in (self.checker.accepted, self.checker.consumed):
            assert tuple(item for item in ledger if start_edge <= item[1] <= tail[-1].edge) == uids
        offer = self.checker.offered[request_id]
        assert offer.accepted == offer.consumed == uid
        self._boundary_irq = _irq(after)
        print(f"release uid={pre.uid} E- D={pre.d} E+ D={post.d} "
              f"readbacks={tuple((r.slot, hex(r.d.data), r.uid) for r in reads)} "
              f"quiet={tuple(s.edge for s in tail)} total={count + 9}/12 edges")

    async def boundary_window(self, access, before, after, *, blocked=0, approved=False):
        if tuple(before) != tuple(after) or tuple(before) != tuple(Slot):
            raise ValueError("boundary window requires the same six ordered slots")
        prior, checks = await self.boundary_reads(before, approved=approved)
        offset = access.address - BASE
        old, new = before.get(offset, 0), after.get(offset, 0)
        blocked_pairs = []
        for _ in range(blocked):
            await self.sample_edge(ImmediateFrame(access, ready=False), leaf_images=(old, old),
                                   irq_before=_irq(before), approved=approved)
            blocked_pairs.append(self._last_sample[:2])
            checks += self._last_sample[2]
        uid = (self.epoch, self.edge + 1, len(self.planned_uids) + 1)
        response = {"read_image": old} if access.opcode == 4 else {"leaf_images": (old, new)}
        await self.sample_edge(ImmediateFrame(access), irq_before=_irq(before), irq_after=_irq(after),
                               approved=approved, **response)
        pre, post, target_checks = self._last_sample
        reads, read_checks = await self.boundary_reads(after, readback=True, approved=approved)
        tail = tuple([await self.sample_edge(Frame(), irq_before=_irq(after)) for _ in range(2)])
        history = tuple(snap for pair in blocked_pairs for snap in pair)
        trace = cov.Trace(pre, post, history, prior, reads, value_known=63, value_known_after=63,
                          value_known_history=tuple((snap.tick, 63) for snap in history + prior))
        uids = require_window(trace, tail, target_uid=uid, budget=12)
        start = history[0] if history else pre
        for i, snap in enumerate(history):
            assert snap.half_tick == pre.half_tick - 2 * blocked + i
            assert snap.request == pre.request and snap.a.payload == pre.a.payload
            assert snap.waiting and not snap.reset and not snap.raw and snap.uid is None
        for ledger in (self.checker.accepted, self.checker.consumed):
            assert tuple(item for item in ledger if start.edge <= item[1] <= tail[-1].edge) == uids
        witness = f"blocked={blocked} request={pre.request} A=D={uids} quiet tail={tuple(s.edge for s in tail)}"
        hold = None
        if blocked:
            last_pre, last_post = blocked_pairs[-1]
            prefix = history[:-2]
            hold = cov.Trace(last_pre, last_post, prefix, prior, reads, value_known=63, value_known_after=63,
                             value_known_history=tuple((snap.tick, 63) for snap in prefix + prior),
                             release=(pre, post))
        self._boundary_irq = _irq(after)
        return (trace, hold, checks + target_checks + read_checks, witness)

    def boundary_credit(self, window, keys, *, control=None):
        target, hold, checks, witness = window
        traces = [target] if hold is None else [target, hold]
        if control is not None:
            traces = [replace(trace, control=control[0]) for trace in traces]
            checks += control[2]
            witness += f" | positive control: {control[3]}"
        self.finish()
        book = cov.Coverage()
        emitted = []
        for trace in traces:
            witnesses = (trace,) if trace.control is None else (trace, trace.control)
            observed = {snap for item in witnesses for snap in
                        (item.target, item.after, *item.history, *item.prior,
                         *item.readbacks, *(item.release or ())) if snap is not None}
            admission = cov.Admission(cov.PINNED_BOUNDARY, trace.target.tick,
                                      trace.control.target.tick if trace.control else None)
            emitted.extend(book.sample(trace, admission, tuple(c for c in checks if c.snapshot in observed)))
            book.close(trace, tuple(cov.Completion(cp, trace.target.tick, witness) for cp in
                                    ("C-LINK", "C-READ", "C-WRITE", "C-VALUE", "C-WAIT")))
        if sorted(emitted) != sorted(keys):
            raise AssertionError(f"boundary classifier emitted {emitted}, expected {keys}")
        for key in keys:
            status = book.status()[key]
            assert (status.reached, status.compared, status.checked, status.completed,
                    status.failed) == (1, 1, 1, 1, 0), (key, status)
        return book

    def finish(self):
        assert self._pending is None
        self.checker.require_settled()
        assert self.checker.accepted == self.checker.consumed == self.planned_uids
        for book, trace, uids, tail in self._closures:
            witness = f"A=D={uids}; quiet tail={tail}; outstanding=0"
            book.close(trace, tuple(cov.Completion(cp, trace.target.tick, witness) for cp in
                                    ("C-LINK", "C-READ", "C-WRITE")))
            print(witness)
        self.finished = True
        print(f"settled A={self.checker.accepted} D={self.checker.consumed} outstanding=0")

    async def settle(self):
        if not self.finished:
            for _ in range(2):
                await self.sample_edge(Frame())
            self.finish()


@asynccontextmanager
async def register_path(native_dut):
    with ExitStack() as resources:
        bundle = BusErrorBundle(native_dut)
        native_clock = native_dut.GetXClock()
        backend = XCommClockBackend(native_clock)
        resources.callback(backend.close)
        driver = FrameDriver(bundle)
        resources.callback(driver.close)
        monitor = PortMonitor(bundle, native_clock)
        resources.callback(monitor.close)
        checker = LinkChecker(Scoreboard("bus_error_unit.pinned_register_path"))
        clock = native_dut.clock
        async with Execution(backend):
            if clock.U():
                low = monitor.half_tick() + 1
                await FallingEdge(clock)
                assert (monitor.half_tick(), clock.U()) == (low, 0)
            bench = RegisterPath(driver, monitor, checker, clock)
            yield bench
            await bench.settle()
