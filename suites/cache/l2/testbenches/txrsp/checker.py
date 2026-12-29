"""Check transport obligations against explicitly supplied response expectations."""

from collections import deque
from dataclasses import dataclass, fields
from typing import Hashable

from toffee import Scoreboard

from suites.cache.l2.testbenches.txrsp.transactions import Edge, ExpectedResponse as ExpectedResponse, Offer, Response


@dataclass(frozen=True)
class Accepted:
    offer: Offer
    source: str
    edge: Edge
    expected: ExpectedResponse


@dataclass(frozen=True)
class Completion:
    uid: Hashable
    accepted: Accepted
    edge: Edge
    fields: frozenset[str]

    def coverage_delivery(self, delivery_type, snapshot_type, status_type, *,
                          offer_occupancy, consume_occupancy, compared=frozenset(),
                          write_number=0, read_number=0):
        """Build coverage.Delivery from the real, successfully compared snapshots.

        The caller supplies model occupancy and checkpoints it has separately
        checked. This field-comparison receipt alone grants no scenario credit.
        """
        offer = self.accepted.edge.coverage_snapshot(
            snapshot_type, status_type, occupancy=offer_occupancy,
        )
        edge = self.edge.coverage_snapshot(
            snapshot_type, status_type, occupancy=consume_occupancy,
        )
        return delivery_type(
            edge, offer, self.uid, frozenset(compared), self.fields, write_number, read_number,
        )


class TxrspChecker:
    """Associate only observable responses with input-side UIDs in FIFO order."""

    def __init__(self):
        self._compare = Scoreboard("txrsp-response")
        self._expected = {}
        self._offered = {}
        self._accepted = {}
        self._pending = deque()
        self._completed = {}
        self._cancelled = set()
        self._visible_head: Edge | None = None

    @property
    def pending(self):
        return tuple(item.offer.uid for item in self._pending)

    @property
    def outstanding(self):
        return tuple(uid for uid in self._expected
                     if uid not in self._accepted and uid not in self._cancelled)

    def expect(self, offer, expectation):
        """Register the response before driving the corresponding offer."""
        if not isinstance(offer, Offer) or not isinstance(expectation, ExpectedResponse):
            raise TypeError("expect requires an offer and an externally defined response")
        if offer.uid in self._expected or offer.uid in self._offered:
            raise AssertionError(f"duplicate planned UID {offer.uid!r}")
        self._expected[offer.uid] = (offer, expectation)

    def _check_offer(self, source, offer):
        previous = self._offered.setdefault(offer.uid, (source, offer))
        if previous != (source, offer):
            raise AssertionError(f"source or payload changed for UID {offer.uid!r}")
        if offer.uid in self._accepted or offer.uid in self._cancelled:
            raise AssertionError(f"duplicate offer of terminal/accepted UID {offer.uid!r}")
        planned = self._expected.get(offer.uid)
        if planned is not None and planned[0] != offer:
            raise AssertionError(f"offer differs from input plan for UID {offer.uid!r}")

    def _accept(self, source, offer, edge):
        try:
            _, expected = self._expected[offer.uid]
        except KeyError as error:
            raise AssertionError(f"accepted {source} UID {offer.uid!r} without an expectation") from error
        accepted = Accepted(offer, source, edge, expected)
        self._accepted[offer.uid] = accepted
        self._pending.append(accepted)

    def check_head(self, edge):
        """Compare the first visible valid payload, including under backpressure."""
        if not self._pending:
            if edge.out_valid:
                kind = "duplicate" if any(
                    item.edge.out_payload.wire_identity == edge.out_payload.wire_identity
                    for item in self._completed.values()
                ) else "unexpected"
                raise AssertionError(f"{kind} response {edge.out_payload.wire_identity} at cycle {edge.cycle}")
            return frozenset()
        head = self._pending[0]
        expected = head.expected.response
        if not edge.out_valid:
            raise AssertionError(f"missing valid for UID {head.offer.uid!r} at {edge.phase} cycle {edge.cycle}")
        expected_fields = head.expected.project(expected)
        actual_fields = head.expected.project(edge.out_payload)
        differences = tuple(
            field for field, value in expected_fields.items() if value != actual_fields[field]
        )
        detail = f"UID {head.offer.uid!r}, {edge.phase} cycle {edge.cycle}, basis={head.expected.basis}"
        if expected.wire_identity != edge.out_payload.wire_identity:
            appears_later = any(
                queued.expected.response.wire_identity == edge.out_payload.wire_identity
                for queued in self._pending
            )
            kind = "out-of-order" if appears_later else "wrong identity"
            detail += f": {kind}, expected {expected.wire_identity}, observed {edge.out_payload.wire_identity}"
        elif differences:
            detail += f": wrong fields {', '.join(differences)}"
        try:
            self._compare.check(expected=expected_fields, actual=actual_fields)
        except AssertionError as error:
            raise AssertionError(detail) from error
        if differences:
            raise AssertionError(detail)
        # CP-TXRSP-CONSUME: the FIFO presents one immutable word until pop.
        # Keep the first observation for temporal equality only. Its value
        # supplies no additional fields to the independent response oracle.
        first = self._visible_head
        if first is None:
            self._visible_head = edge
        elif first.out_payload != edge.out_payload:
            changed = [
                name for name, value in first.out_payload.items()
                if getattr(edge.out_payload, name) != value
            ]
            raise AssertionError(
                f"UID {head.offer.uid!r}: unstable head {', '.join(changed)} "
                f"from {first.phase} cycle {first.cycle} to {edge.phase} cycle {edge.cycle}"
            )
        return head.expected.checked_fields

    def observe(self, edge, *, pipe_admitted=False, expect_mshr=None):
        """Retire the pre-edge head before adding newly admitted work.

        Pipe has no ready pin. pipe_admitted is a plan decision from known input
        history; it creates an obligation verified by later delivery. MSHR
        acceptance comes from physical valid/ready. expect_mshr can independently
        check that handshake and detects a DUT that silently refuses work.
        """
        if not edge.normal_edge:
            raise ValueError("normal transaction accounting requires a non-reset pre-edge")
        pipe = Offer(edge.pipe_uid, edge.pipe_payload) if edge.pipe_valid else None
        mshr = Offer(edge.mshr_uid, edge.mshr_payload) if edge.mshr_valid else None
        if pipe_admitted and pipe is None:
            raise AssertionError("planned Pipe admission without a captured offer")
        if expect_mshr is not None and edge.accepts_mshr != expect_mshr:
            raise AssertionError(
                f"MSHR acceptance mismatch for UID {edge.mshr_uid!r} at cycle {edge.cycle}: "
                f"expected {expect_mshr}, observed {edge.accepts_mshr}"
            )
        for source, offer in (("pipe", pipe), ("mshr", mshr)):
            if offer is not None:
                self._check_offer(source, offer)
        compared_fields = self.check_head(edge)
        completion = None
        if edge.consumes:
            item = self._pending.popleft()
            self._visible_head = None
            completion = Completion(item.offer.uid, item, edge, compared_fields)
            self._completed[completion.uid] = completion

        if pipe_admitted:
            self._accept("pipe", pipe, edge)
        if edge.accepts_mshr:
            self._accept("mshr", mshr, edge)
        return completion

    def withdraw(self, uid, edge):
        """Check an explicit leaf withdrawal after its source valid is low."""
        if uid not in self.outstanding or uid not in self._offered or not edge.normal_edge:
            raise AssertionError(f"UID {uid!r} has no observed unaccepted offer to withdraw")
        source, _ = self._offered[uid]
        if getattr(edge, f"{source}_valid"):
            raise AssertionError(f"source {source} stays valid on withdrawal of UID {uid!r}")
        self._cancelled.add(uid)

    def cancel_at_reset(self):
        """Explicit leaf cancellation for a reset scenario, with new UIDs afterwards."""
        self._cancelled.update(self.outstanding)
        self._cancelled.update(self.pending)
        self._pending.clear()
        self._visible_head = None

    def finish(self):
        """Verify ledger closure without driving, resetting or supplying any response."""
        if self.outstanding:
            raise AssertionError(f"not accepted: UIDs {self.outstanding!r}")
        if self.pending:
            raise AssertionError(f"accepted but not completed: UIDs {self.pending!r}")


@dataclass(frozen=True)
class TransportReceipt:
    """Per-field preservation against a pre-paired control, limited to FIFO checks."""

    completion: Completion
    compared_fields: frozenset[str]
    offer_q: int
    consume_q: int
    write_number: int
    read_number: int


class PairedFifo:
    """Compare isolated first-head words with a separate single-source trace.

    Queue order comes from authored inputs and observed transfers. The paired
    words cannot establish encoding correctness and never produce Completion.
    """

    def __init__(self, pairs):
        self._pairs = tuple(pairs)
        uids = {offer.uid for offer, _ in self._pairs}
        identities = {offer.wire_identity for offer, _ in self._pairs}
        assert len(uids) == len(identities) == len(self._pairs) > 0
        for offer, word in self._pairs:
            assert word.wire_identity == offer.wire_identity
        self._queue = deque()
        self._offers = {}
        self._receipts = []
        self._head_fields = None
        self._last = None
        self.writes = []
        self.reads = []
        self.stalls = self.overlaps = self.quiet = self.peak = 0

    def _head(self, edge):
        where = f"{edge.phase} cycle={edge.cycle}"
        if not self._queue:
            assert not edge.out_valid, f"{where} unexpected valid"
            return
        offer, word = self._queue[0]
        where += f" uid={offer.uid}"
        assert edge.out_valid, f"{where} missing valid"
        actual = edge.out_payload
        assert actual.wire_identity == offer.wire_identity, f"{where} wrong identity"
        compared = set()
        for field, value in word.items():
            diff = value ^ getattr(actual, field)
            if diff:
                raise AssertionError(f"{where} {field} xor={diff:#x}")
            compared.add(field)
        assert compared == {f.name for f in fields(Response)}, f"{where} incomplete word"
        # First visibility is post-edge. Carry that comparison through all
        # held snapshots until the pre-edge transfer of this exact head.
        if self._head_fields is None:
            assert edge.phase == "post", f"{where} missing post-edge head"
            self._head_fields = frozenset(compared)
        else:
            self._head_fields &= compared

    def observe(self, cycle):
        """Only replay qualified Pipe arrivals or individually granted MSHRs."""
        pre, post = cycle.pre, cycle.post
        assert pre.normal_edge and post.phase == "post" and not post.reset
        assert (pre.epoch, pre.cycle) == (post.epoch, post.cycle)
        if self._last is not None:
            assert pre.epoch == self._last.epoch, "cross-epoch FIFO history"
            assert pre.cycle == self._last.cycle + 1, "missing FIFO edge"
        self._last = post
        self._head(pre)
        assert not (pre.pipe_valid and pre.mshr_valid)
        assert not pre.mshr_valid or pre.accepts_mshr
        incoming = None
        if pre.pipe_valid:
            incoming = Offer(pre.pipe_uid, pre.pipe_payload)
        elif pre.accepts_mshr:
            incoming = Offer(pre.mshr_uid, pre.mshr_payload)
        if incoming is not None:
            assert len(self._queue) < 16 and len(self.writes) < len(self._pairs)
            pair = self._pairs[len(self.writes)]
            assert incoming == pair[0], f"cycle={pre.cycle} unexpected input {incoming.uid}"

        occupancy = len(self._queue)
        # Retire only the pre-edge head, even on simultaneous read and write.
        if pre.consumes:
            old, _ = self._queue.popleft()
            done = cycle.completion
            assert done.uid == old.uid and done.edge == pre
            offered, offer_q, number = self._offers.pop(old.uid)
            assert done.accepted.offer == old and done.accepted.edge == offered
            assert done.accepted.source == ("pipe" if offered.pipe_valid else "mshr")
            assert done.fields == done.accepted.expected.checked_fields
            assert {"tgtID", "txnID", "opcode"} <= done.fields
            assert offered.epoch == pre.epoch and offered.cycle < pre.cycle
            self.reads.append((old.uid, pre.cycle))
            self._receipts.append(TransportReceipt(
                done, self._head_fields, offer_q, occupancy, number, len(self.reads),
            ))
            self._head_fields = None
            self.overlaps += int(incoming is not None)
        else:
            assert cycle.completion is None
            self.stalls += int(pre.out_valid)
        if incoming is not None:
            self._queue.append(pair)
            self.writes.append((incoming.uid, pre.cycle))
            self._offers[incoming.uid] = (pre, occupancy, len(self.writes))
        self._head(post)
        self.peak = max(self.peak, len(self._queue))
        quiet = pre.out_ready and not pre.out_valid and incoming is None
        self.quiet = self.quiet + 1 if quiet else 0

    def finish(self):
        assert not self._queue and not self._offers, "undrained FIFO"
        assert self.quiet >= 2, "missing quiet tail"
        assert len(self.writes) == len(self.reads) == len(self._pairs)
        for (offer, _), write, read in zip(self._pairs, self.writes, self.reads, strict=True):
            assert write[0] == read[0] == offer.uid and write[1] < read[1]
        assert len(self._receipts) == len(self._pairs)
        return tuple(self._receipts)


# Joined by TxnID from operator_inputs/txrsp-slice-snoop-full/status.log:1-71
# SHA256 54be4ab6cef030e29896969c4bc9226d8d1d43e8157c2bc2a198de1875aafe7b
# Transfer, request, TxnID, Pipe, pre-Q, blocks M/B, ready, raw slots, sink.
# Frozen independently of the stimulus. Never use this table to drive offers.
_SLICE_TRANSFERS = (
    ( 1, 1209, 0x500, 1212,  0, 0, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1237),
    ( 2, 1210, 0x501, 1213,  1, 0, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1245),
    ( 3, 1211, 0x502, 1214,  2, 0, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1246),
    ( 4, 1212, 0x503, 1215,  3, 0, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1247),
    ( 5, 1213, 0x504, 1216,  4, 0, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1248),
    ( 6, 1214, 0x505, 1217,  5, 0, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1249),
    ( 7, 1215, 0x506, 1218,  6, 0, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1250),
    ( 8, 1216, 0x507, 1219,  7, 0, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1251),
    ( 9, 1217, 0x508, 1220,  8, 0, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1252),
    (10, 1218, 0x509, 1221,  9, 0, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1253),
    (11, 1219, 0x50a, 1222, 10, 0, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1254),
    (12, 1220, 0x50b, 1223, 11, 0, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1255),
    (13, 1221, 0x50c, 1224, 12, 1, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1256),
    (14, 1222, 0x50d, 1225, 13, 1, 0, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1257),
    (15, 1223, 0x50e, 1226, 14, 1, 1, 0, "1/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1258),
    (16, 1224, 0x50f, 1227, 15, 1, 1, 0, "0/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1259),
    (17, 1238, 0x510, 1241, 15, 1, 1, 0, "0/010/000/0 1/010/000/0 0/000/000/0 0/000/000/0", 1260),
)


def check_slice_replay(requests, trace, deliveries):
    """Match the monitored events and their sampling records to the Slice run.

    Request cycles belong to the upstream ledger only. The leaf clock starts
    replay at 1212. Compare block for consistency only on logged Pipe edges.
    """
    assert len(deliveries) == len(_SLICE_TRANSFERS) == 17
    assert tuple(requests.items()) == tuple((row[1], row[2]) for row in _SLICE_TRANSFERS)
    origin = trace[1212].pre
    assert tuple(t for t, c in trace.items() if c.pre.pipe_valid) == tuple(
        row[3] for row in _SLICE_TRANSFERS)
    assert tuple(t for t, c in trace.items() if c.pre.consumes) == tuple(
        row[-1] for row in _SLICE_TRANSFERS)
    seen = set()
    for row, delivery in zip(_SLICE_TRANSFERS, deliveries, strict=True):
        number, request, txn, start, q, m, b, ready, slots, end = row
        uid = f"snoop-admission-{number - 1}"
        label = f"Slice {start} {uid}"
        offer, pop = delivery.offer, delivery.edge
        assert request < start < end and requests[request] == txn, f"{label} request"
        assert delivery.uid == offer.pipe_uid == uid and uid not in seen, f"{label} UID"
        seen.add(uid)
        assert dict(offer.pipe_payload)["txnID"] == txn, f"{label} Pipe TxnID"
        assert dict(pop.out_payload)["txnID"] == txn, f"{label} sink TxnID"
        assert delivery.transport_matched and offer.sources == "pipe", f"{label} transfer"
        assert offer.occupancy == q and offer.out_ready == ready, f"{label} pre-Q/ready"
        for when, sample in ((start, offer), (end, pop)):
            edge = trace[when].pre
            assert sample.cycle == edge.cycle == origin.cycle + when - 1212, f"{label} cycle {when}"
            assert sample.epoch == edge.epoch == origin.epoch and edge.normal_edge, f"{label} epoch"
        for i, (slot, raw) in enumerate(zip(offer.status, slots.split(), strict=True), 1):
            bits = f"{slot.valid:d}/{slot.channel:03b}/{slot.tx_channel:03b}/{slot.mshr_task:d}"
            observed = trace[start].pre.status[i - 1]
            assert bits == raw, f"{label} slot {i} expected {raw} got {bits}"
            assert (observed.valid, observed.channel, observed.tx_channel, observed.mshr_task) == (
                slot.valid, slot.channel, slot.tx_channel, slot.mshr_task), f"{label} monitor slot {i}"
        assert (offer.block_mshr, offer.block_sink_b) == (m, b), f"{label} blocks"
        pre, done = trace[start].pre, trace[end].completion
        assert (pre.block_mshr, pre.block_sink_b, pre.out_ready) == (m, b, ready), label
        assert pre.pipe_uid == uid and pre.pipe_payload.txnID == txn, f"{label} monitor"
        assert done.uid == uid and done.accepted.edge == pre, f"{label} completion"
        assert done.edge == trace[end].pre and done.edge.out_payload.txnID == txn, f"{label} sink"
        assert pop.occupancy == sum(other[3] < end <= other[-1] for other in _SLICE_TRANSFERS)
