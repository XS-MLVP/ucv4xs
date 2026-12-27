"""Leaf obligations with expected values from the input plan (O1/O2/O3)."""

from dataclasses import dataclass, field

from suites.cache.l2.testbenches.sink_c.model import QUIET_RESET

from .coverage_snapshot import TASK_FIELDS
from .model import predict_edge
from .transactions import Refill, TransactionProgress


@dataclass
class _Record:
    offered: list[int] = field(default_factory=list)
    beats: list = field(default_factory=list)
    accepted: list[int] = field(default_factory=list)
    last: bool = False
    handoff: int | None = None
    probes: list[int] = field(default_factory=list)
    release: int | None = None
    refill: int | None = None
    read_due: int | None = None
    read_observed: int | None = None
    completed: bool = False
    cancelled: bool = False


class SinkCChecker:
    """The DUT's selected slot and output tags cannot create or identify a UID."""

    def __init__(self, scoreboard):
        self._scoreboard = scoreboard
        self.generation = 0
        self.records = {}
        self._held = None
        self._partial = None
        self._reads = {}
        self._quiet_streak = 0

    def _check(self, label, cycle, uid, expected, actual):
        context = (label, cycle, uid)
        self._scoreboard.check(expected={context: expected}, actual={context: actual})

    def check_drive_stable(self, pins, driven, cycle, uid, label):
        self._check(label, cycle, uid, driven, {name: pins[name] for name in driven})

    def validate_offer(self, offer):
        if self._held is not None and (offer is None or
                (offer.uid, offer.beat, offer.last) != (self._held.uid, self._held.beat, self._held.last)):
            raise ValueError(f"blocked offer {self._held.uid} must hold the entire beat")
        if offer is None:
            return
        uid = (self.generation, offer.uid)
        prior = self.records.get(uid)
        beat = offer.beat
        if prior is not None and prior.last:
            raise ValueError(f"duplicate completed C offer {uid}")
        has_first = prior is not None and bool(prior.beats)
        if self._partial is not None and self._partial != uid:
            raise ValueError(f"interleaved C transaction {uid} while {self._partial} is partial")
        paired = bool(beat.opcode & 1)
        if (paired and beat.size != 6) or beat.size == 7 or offer.last != (not paired or has_first):
            raise ValueError(f"{uid}: invalid first/last for candidate opcode/size")
        if has_first and prior.beats[0].control() != beat.control():
            raise ValueError(f"{uid}: controls changed within a two-beat transaction")

    def _pending_task(self, selected, cycle):
        if selected is None:
            return None
        uid = (self.generation, selected.uid)
        item = self.records.get(uid)
        if (item is None or not item.last or item.handoff is not None or item.completed or item.cancelled
                or item.beats[-1] != selected.last_beat):
            raise ValueError(f"edge {cycle}: task selection has no matching pending input UID {uid}")
        return item

    def prepare(self, cycle, *, offer, selected, task_ready, mshr, refill):
        """Freeze all newly derived expectations before any drive or pin sampling."""
        self.validate_offer(offer)
        task = self._pending_task(selected, cycle)
        ingress = None if offer is None else self.records.get((self.generation, offer.uid))
        expected = predict_edge(cycle=cycle, generation=self.generation, offer=offer,
                                task_ready=task_ready, selected=selected, mshr=mshr,
                                offer_history=tuple(ingress.beats) if ingress else (),
                                task_history=tuple(task.beats) if task else ())
        qualifying = None if expected.refill_lane is None else Refill(selected.uid, expected.refill_lane)
        if refill != qualifying:
            raise ValueError(f"refill plan must match the accepting UID and qualified MSHR: {qualifying!r}")
        return expected

    def observe(self, edge, *, offer, selected, expected):
        pre, post, cycle = edge.pre, edge.post, edge.cycle
        uid = None if offer is None else (self.generation, offer.uid)
        which = None if selected is None else (self.generation, selected.uid)
        self._check("T.valid", cycle, which, expected.task_payload is not None, bool(pre["io_task_valid"]))
        if expected.task_payload is not None:
            self._check("T.payload", cycle, which, dict(expected.task_payload),
                        {name: pre.task(name) for name in TASK_FIELDS})
        self._check("T.accept", cycle, which, expected.task_accept, pre.accepts_task)
        self._check("C.accept", cycle, uid, expected.c_accept, pre.accepts_c)

        self._check("probe.valid", cycle, uid, expected.probe is not None, bool(pre["io_resp_valid"]))
        self._check("release.valid", cycle, uid, expected.release_word is not None,
                    bool(pre["io_releaseBufWrite_valid"]))
        if expected.probe is not None:
            self._check("probe.payload", cycle, uid, dict(expected.probe),
                        {key: pre[f"io_resp_{key}"] for key in expected.probe})
        if expected.release_word is not None:
            self._check("release.data", cycle, uid, expected.release_word,
                        pre["io_releaseBufWrite_bits_data_data"])

        has_refill = expected.refill_lane is not None
        self._check("refill.valid", cycle, which, has_refill, bool(post["io_refillBufWrite_valid"]))
        if has_refill:
            self._check("refill.id", cycle, which, expected.refill_lane, post["io_refillBufWrite_bits_id"])
            self._check("refill.data", cycle, which, expected.refill_word, post["io_refillBufWrite_bits_data_data"])
        if edge.post_mshr_change is not None:
            image = edge.post_mshr_change
            self._check("refill.resample.valid", cycle, which, has_refill, bool(image["io_refillBufWrite_valid"]))
            if has_refill:
                self._check("refill.resample.id", cycle, which, expected.refill_lane, image["io_refillBufWrite_bits_id"])

        due = self._reads.get(cycle)
        if due is not None:
            self._check("read.E+1", cycle, due.uid, due.halves, post.read_halves)

        # Only credit progress after *all* channels match on this edge. Store
        # the planned beat values, never payload/slots reconstructed from DUT.
        if due is not None:
            del self._reads[cycle]
            old = self.records[due.uid]
            old.read_observed = cycle
            old.completed = True
        if pre.accepts_task:
            item = self.records[which]
            item.handoff = cycle
            if has_refill:
                item.refill = cycle
            if expected.next_read is not None:
                item.read_due = expected.next_read.cycle
                self._reads[item.read_due] = expected.next_read
            else:
                item.completed = True
        self._held = None if offer is None or pre.accepts_c else offer
        if offer is not None:
            record = self.records.setdefault(uid, _Record())
            record.offered.append(cycle)
            if expected.probe is not None:
                record.probes.append(cycle)
            if expected.release_word is not None:
                record.release = cycle
            if pre.accepts_c:
                record.beats.append(offer.beat)
                record.accepted.append(cycle)
                record.last = offer.last
                self._partial = None if offer.last else uid
                if expected.probe is not None and offer.last:
                    record.completed = True

        # The read-due edge is still a response edge, even with all valids low.
        quiet = offer is None and selected is None and due is None
        self._quiet_streak = self._quiet_streak + 1 if quiet else 0

    def progress(self, uid, generation):
        record = self.records[(generation, uid)]
        return TransactionProgress(
            generation=generation, uid=uid, offered=tuple(record.offered), accepted=tuple(record.accepted),
            task_accepted=record.handoff, probe_notices=tuple(record.probes), release_notice=record.release,
            refill_notice=record.refill, read_observed=record.read_observed, completed=record.completed,
            cancelled=record.cancelled,
        )

    def reset(self, image, cycle):
        self.check_drive_stable(image, dict(QUIET_RESET), cycle, None, "reset.quiet")

    def cancel(self):
        for record in self.records.values():
            if not record.completed:
                record.cancelled = True
        self._held = self._partial = None
        self._reads.clear()
        self._quiet_streak = 0
        self.generation += 1

    def finish(self, *, observe_cycles):
        pending = {uid: {"offered": len(record.offered), "accepted": len(record.beats),
                         "handoff": record.handoff, "read_due": record.read_due}
                   for uid, record in self.records.items() if not (record.completed or record.cancelled)}
        if pending or self._held or self._reads:
            reads = {cycle: due.uid for cycle, due in self._reads.items()}
            raise AssertionError(f"outstanding SinkC obligations: {pending}, reads={reads}")
        if self._quiet_streak < observe_cycles:
            raise AssertionError(f"SinkC quiet tail: expected {observe_cycles} checked edges, "
                                 f"observed {self._quiet_streak}")
