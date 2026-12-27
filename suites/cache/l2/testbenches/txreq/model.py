"""Input-side TXREQ reference assertions for public-9b0eeb0a5 / DefaultConfig.

Applicability is the fixed 16-entry leaf profile in the current design and
verification specifications. Those sources label the inventory, selection,
pressure, field, address, and reset rules as inferred characterizations,
not as a confirmed product oracle: producer permission, CHI/SAM legality,
remote completion, and cross-layer reset behavior remain OPEN.

This module consumes only caller-owned input requests, driven control levels,
and its own ledger. It never reads DUT actual outputs or internal state.
Identity is Uid(generation, source, sequence), separate from the 12-bit
txnID. Queue length is measured in FIFO items, not slots or credits. Address
arithmetic operates on 48-bit coordinate values; the candidate projection
preserves the low six positions, drops the top two, and inserts sliceId,
while production byte granularity, alignment, and SAM meaning stay OPEN.

State is updated once per rising edge in event order: compare the old head,
retire an output handshake, then admit at most one ingress candidate. Reset
cancels only locally outstanding obligations and advances the input UID
generation. Completion requires every offered UID to be delivered, locally
cancelled, or explicitly unqualified, with no outstanding or waiting item.
"""

from collections import deque
from collections.abc import Mapping
from dataclasses import replace
from typing import Literal

from suites.cache.l2.testbenches.txreq.coverage import Slot, Source
from suites.cache.l2.testbenches.txreq.transactions import Cancellation, Cycle, Expected, Request, RequestStatus, Uid

_CAPACITY = 16  # Requests, in the registered DefaultConfig leaf.
_LEAF_FIELDS_BASIS = (
    "inferred: public-9b0eeb0a5 / DefaultConfig; TXREQ-CK-FIELDS and "
    "TXREQ-CK-ADDRESS; verification spec field and frozen-address tables; "
    "OPEN-PROTOCOL-01, OPEN-SLICE-01, OPEN-ORACLE-01"
)
_SHARED_FIELDS = (
    "txnID", "opcode", "likelyshared", "allowRetry", "pCrdType",
    "memAttr_allocate", "memAttr_cacheable", "memAttr_device", "memAttr_ewa",
    "expCompAck",
)
# Fixed leaf characterization for valid presentations (TXREQ-CK-FIELDS).
# The stage 10 table separates each projection from opcode-specific RES0.
# No CHI producer permission or generic default for missing inputs follows.
_ZERO_FIELDS = (
    "returnNID", "stashNIDValid", "returnTxnID", "ns", "lpIDWithPadding",
    "snoopMe", "tagOp", "traceTag", "mpam_perfMonGroup", "mpam_partID",
    "mpam_mpamNS", "rsvdc",
)


def leaf_request(uid: Uid, bits: Mapping[str, int]) -> Request:
    """Build the inferred 26-field answer from the validated original input."""
    raw = Request(uid, bits, None)

    def payload(slice_id: int) -> Mapping[str, int]:
        if type(slice_id) is not int or not 0 <= slice_id < 4:
            raise ValueError("TXREQ slice_id must fit two bits")
        # Treat the input as 48-bit address coordinates. The candidate keeps
        # the low six positions, drops the top two, and inserts sliceId at
        # positions [7:6]. Production byte units, alignment, and SAM meaning
        # remain OPEN-PROTOCOL-01 / OPEN-SLICE-01.
        group, offset = divmod(raw.bits["addr"] % (1 << 46), 64)
        address = group * 256 + slice_id * 64 + offset
        fields = {name: raw.bits[name] for name in _SHARED_FIELDS}
        fields.update(dict.fromkeys(_ZERO_FIELDS, 0))
        if raw.uid.source is Source.PIPE:
            fields.update(qos=14, order=0, snpAttr=1)
        else:
            fields.update((name, raw.bits[name]) for name in ("qos", "order", "snpAttr"))
        fields["addr"] = address
        return fields

    return replace(raw, expected=Expected(_LEAF_FIELDS_BASIS, payload))


def _mshr_channel(slot: Slot) -> bool:
    # The verification-spec resource classes distinguish odd and even codes.
    # The producer meaning of these leaf input classes remains OPEN.
    return slot.valid and slot.mshr_task and slot.channel % 2 == 1


class TxreqModel:
    """Track eligible local requests in input order, without physical slots.

    Use a fresh instance after silent native initialization, or apply a
    silent reset window explicitly. DefaultConfig probe plans may use plan()
    to classify admission from this history and the driven levels. Explicit
    Cycle predictions and caller-owned Expected values remain supported.
    """

    def __init__(self):
        self._head: deque[Request] = deque()
        self._waiting_mshr: Request | None = None
        self._generation = 0
        self._reset = False
        self.offered: dict[Uid, int] = {}
        self.accepted: dict[Uid, int] = {}
        self.pipe_candidates: dict[Uid, int] = {}
        self.delivered: dict[Uid, int] = {}
        self.cancelled: dict[Uid, tuple[Literal["local", "unaccepted"], int]] = {}
        self.unqualified: dict[Uid, int] = {}

    @property
    def head_uid(self) -> Uid | None:
        return self._head[0].uid if self._head else None

    @property
    def outstanding(self) -> tuple[Uid, ...]:
        return tuple(request.uid for request in self._head)

    @property
    def pending_mshr(self) -> Uid | None:
        return None if self._waiting_mshr is None else self._waiting_mshr.uid

    def status(self, uid: Uid) -> RequestStatus:
        if not isinstance(uid, Uid):
            raise TypeError("TXREQ status requires a Uid")
        cancelled = self.cancelled.get(uid)
        return RequestStatus(
            offered_edge=self.offered.get(uid),
            pipe_candidate_edge=self.pipe_candidates.get(uid),
            accepted_edge=self.accepted.get(uid),
            delivered_edge=self.delivered.get(uid),
            cancellation=Cancellation(*cancelled) if cancelled is not None else None,
            unqualified_edge=self.unqualified.get(uid),
        )

    def plan(self, frame: Cycle) -> Cycle:
        """Classify one driven window by the inferred resource table.

        Credit here is a count of local request slots. The current edge
        cannot spend a slot freed by its own delivery. The first status slot
        reserves one slot when invalid, zero when valid and nonmatching,
        and two when matching. Each other matching slot claims one.
        """
        self.check_plan(frame)
        free = _CAPACITY if frame.reset else _CAPACITY - len(self._head)
        first, *other = frame.slots
        reserved = 1
        if first.valid:
            reserved = 2 if _mshr_channel(first) else 0
        required = reserved + sum(_mshr_channel(slot) for slot in other)
        block = required >= free
        mshr_ready = not block and frame.pipe is None
        return replace(
            frame,
            pipe_enqueue=not frame.reset and free > 0 and frame.pipe is not None,
            mshr_accept=not frame.reset and mshr_ready and frame.mshr is not None,
            expected_block=block,
            expected_mshr_ready=mshr_ready,
        )

    def check_plan(self, frame: Cycle) -> None:
        if not frame.reset and self._waiting_mshr is not None and frame.mshr != self._waiting_mshr:
            raise ValueError(f"TXREQ must hold pending MSHR {self.pending_mshr}")
        for req in (frame.pipe, frame.mshr):
            if req is None:
                continue
            if req.uid.generation != self._generation:
                raise ValueError(f"TXREQ stale or future UID: {req.uid}")
            if req.uid in self.offered and req is not frame.mshr:
                raise ValueError(f"TXREQ repeated pipe UID: {req.uid}")
            if req.uid in self.offered and req != self._waiting_mshr:
                raise ValueError(f"TXREQ repeated MSHR UID: {req.uid}")
        active_ids = {req.bits["txnID"] for req in self._head}
        new_ids = [req.bits["txnID"] for req in (frame.pipe, frame.mshr) if req is not None]
        if active_ids.intersection(new_ids) or len(set(new_ids)) != len(new_ids):
            raise ValueError("TXREQ ambiguous concurrent visible txnID")

    def head_expected(self, slice_id):
        return self._head[0].expected.at_slice(slice_id) if self._head else None

    def freeze_head(self, frame: Cycle):
        """Freeze the old-head answer before any input drive."""
        return None if frame.reset else self.head_expected(frame.slice_id)

    def freeze_next_head(self, frame: Cycle, current_expected):
        """Freeze the first presentation after the planned edge."""
        if frame.reset:
            return None
        candidate = frame.pipe if frame.pipe_enqueue else None
        if frame.mshr_accept:
            candidate = frame.mshr
        # Validate every scheduled oracle even if an older request leads it.
        incoming = candidate.expected.at_slice(frame.slice_id) if candidate else None

        if not self._head:
            return incoming
        if not frame.ready:
            return current_expected
        if len(self._head) > 1:
            return self._head[1].expected.at_slice(frame.slice_id)
        return incoming

    def delivery_due(self, frame: Cycle) -> Uid | None:
        return self.head_uid if frame.ready and not frame.reset else None

    def advance(self, frame: Cycle, edge: int) -> Uid | None:
        """Commit planned events in order after comparisons in the live path."""
        self.check_plan(frame)
        if frame.reset:
            return None
        if (frame.pipe_enqueue or frame.mshr_accept) and len(self._head) >= _CAPACITY:
            raise ValueError("TXREQ cannot use a same-edge release to admit into a full queue")

        uid = self.delivery_due(frame)
        if uid is not None:
            self._head.popleft()
            self.delivered[uid] = edge

        if frame.pipe is not None:
            pipe_uid = frame.pipe.uid
            self.offered[pipe_uid] = edge
            if frame.pipe_enqueue:
                self.pipe_candidates[pipe_uid] = edge
                self._head.append(frame.pipe)
            else:
                self.unqualified[pipe_uid] = edge
        if frame.mshr is not None:
            mshr_uid = frame.mshr.uid
            self.offered.setdefault(mshr_uid, edge)
            if frame.mshr_accept:
                self.accepted[mshr_uid] = edge
                self._head.append(frame.mshr)
                self._waiting_mshr = None
            else:
                self._waiting_mshr = frame.mshr
        self.check_conservation()
        return uid

    def apply_window(self, frame: Cycle, before_edge: int) -> None:
        """Cancel only local obligations at a new silent reset assertion."""
        if frame.reset and not self._reset:
            self.cancelled.update((req.uid, ("local", before_edge)) for req in self._head)
            if self._waiting_mshr is not None:
                self.cancelled[self._waiting_mshr.uid] = ("unaccepted", before_edge)
            self._head.clear()
            self._waiting_mshr = None
            self._generation += 1
            self.check_conservation()
        self._reset = frame.reset

    def check_conservation(self) -> None:
        """Reconcile the FIFO against ingress timestamps, including during stalls.

        A waiting offer has no slot. Pipe candidates and MSHR handshakes
        acquire one slot each. Local cancellation retires an admitted UID,
        whereas withdrawal of a waiting offer never creates a queue entry.
        """
        waiting = () if self.pending_mshr is None else (self.pending_mshr,)
        live = self.outstanding
        states = (*live, *waiting, *self.delivered, *self.cancelled, *self.unqualified)
        if len(states) != len(self.offered) or set(states) != self.offered.keys():
            raise AssertionError(f"TXREQ UID partition mismatch: {states!r}")

        admitted = self.pipe_candidates | self.accepted
        local = {uid for uid, (kind, _) in self.cancelled.items() if kind == "local"}
        if any(uid.source is not Source.PIPE or self.offered.get(uid) != edge
               for uid, edge in self.pipe_candidates.items()):
            raise AssertionError("TXREQ pipe candidate must coincide with its offer")
        if any(uid.source is not Source.MSHR or uid not in self.offered or self.offered[uid] > edge
               for uid, edge in self.accepted.items()):
            raise AssertionError("TXREQ MSHR acceptance requires a prior or simultaneous offer")
        if admitted.keys() != (set(live) | self.delivered.keys() | local):
            raise AssertionError(f"TXREQ admission history mismatch: {admitted!r}")
        if len(live) > _CAPACITY or len(set(admitted.values())) != len(admitted):
            raise AssertionError("TXREQ capacity or single-admission violation")

        # A waiting MSHR can be older than a winning pipe offer. Order by
        # entry edge, never first offer, transaction number or physical slot.
        order = sorted(admitted.keys() - local, key=admitted.__getitem__)
        retired = sorted(self.delivered, key=self.delivered.__getitem__)
        if order != retired + list(live):
            raise AssertionError(f"TXREQ FIFO order mismatch: {order!r} vs {retired!r}, {live!r}")
        if len(set(self.delivered.values())) != len(self.delivered):
            raise AssertionError("TXREQ multiple deliveries on one edge")
        for uid, edge in self.delivered.items():
            if edge <= admitted[uid]:
                raise AssertionError(f"TXREQ early delivery of {uid} at edge {edge}")

    def require_finished(self) -> None:
        self.check_conservation()
        if self.outstanding or self.pending_mshr is not None:
            raise AssertionError(
                f"TXREQ unfinished: outstanding={self.outstanding}, pending_mshr={self.pending_mshr}"
            )
        terminal = (*self.delivered, *self.cancelled, *self.unqualified)
        if len(terminal) != len(self.offered) or set(terminal) != self.offered.keys():
            raise AssertionError("TXREQ offered UIDs do not match the terminal ledger")
