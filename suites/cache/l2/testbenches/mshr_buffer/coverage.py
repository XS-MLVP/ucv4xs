"""Functional coverage for the five MSHRBuffer leaf characterization families.

The design and verification contracts are in docs/spec/{design,verification}/mshr_buffer.md.
The four deferred checkpoints remain gaps with no formal completion bins.
"""

from dataclasses import dataclass
from enum import Enum

from toffee import Bin, CoverGroupDef, CoverPointDef, Iff


OPEN_REQUIREMENTS = {
    "C-MSHR-OPEN-DOMAIN": ("OPEN-DOMAIN-01", "S-OPEN-DOMAIN"),
    "C-MSHR-OPEN-OWNER": ("OPEN-OWNER-01", "S-OPEN-OWNER"),
    "C-MSHR-OPEN-RESET": ("OPEN-RESET-01", "S-OPEN-RESET"),
    "C-MSHR-OPEN-EXEC": ("OPEN-EXEC-01", "S-OPEN-EXEC"),
}

_MASK_BINS = {f"mask_{mask:02b}": Bin.values(mask) for mask in range(4)}
_BOUNDARY_AND_PRESSURE_IDS = (0x00, 0x0F, 0x10, 0x20, 0x40, 0x80, 0xFF)
_READ_IDS = (*_BOUNDARY_AND_PRESSURE_IDS, 0x01, 0x0E)

_HALF_LINE = (1 << 256) - 1
_FULL_LINE = (1 << 512) - 1
_HISTORY = {0: "none", _HALF_LINE: "low", _HALF_LINE << 256: "high", _FULL_LINE: "both"}


def _collision_key(relation: str, mask: int) -> str:
    return f"{relation}_{mask:02b}"


def _write_address_key(port: int, raw_id: int) -> str:
    return f"w{port}_{raw_id:02x}"


def _cover_point(name: str, bins, **kwargs):
    """Gate sparse manual-sample fields by their explicit mapping presence."""
    return CoverPointDef(
        name,
        bins,
        iff=Iff.equals(f"has_{name}", True),
        **kwargs,
    )


class _ConditionalSampler:
    """Preserve the group report API while accepting sparse field mappings."""

    def __init__(self, group, point_names):
        self._group = group
        self._point_names = point_names

    def sample(self, values=None, **fields):
        if values is not None:
            if fields or not isinstance(values, dict):
                raise TypeError("sample accepts one mapping or keyword fields")
            fields = values
        sample = {f"has_{name}": name in fields for name in self._point_names}
        sample.update(fields)
        self._group.sample(sample)

    def __getattr__(self, name):
        return getattr(self._group, name)


WRITE = CoverGroupDef("write", (
    _cover_point(
        "single_w0_mask", _MASK_BINS,
        # S-W-MASK: write-edge mask after target/control readbacks and response hold settle.
        description="C-MSHR-WRITE",
    ),
    _cover_point(
        "write_activity",
        {kind: Bin.values(kind) for kind in (
            "w0_single", "w1_single", "both_invalid", "off_edge_w0",
            "off_edge_w1", "consecutive_w0",
        )},
        description="C-MSHR-WRITE / S-W-MASK, S-W-INVALID, S-W-STREAM: "
        "both valid controls, suppressed writes, and two independently read back write edges.",
    ),
))

COLLISION = CoverGroupDef("collision", (
    _cover_point(
        "mask_by_slot_relation",
        {key: Bin.values(key) for key in (
            _collision_key(relation, mask)
            for relation in ("same", "distinct") for mask in range(4)
        )},
        # S-C-SAME, S-C-DISTINCT: settle target, control and no-replay readbacks.
        description="C-MSHR-COLLISION",
    ),
))

ADDRESS = CoverGroupDef("address", (
    _cover_point(
        "write_port_by_raw_id",
        {key: Bin.values(key) for key in (
            _write_address_key(port, raw_id)
            for port in (0, 1) for raw_id in _BOUNDARY_AND_PRESSURE_IDS
        )},
        # S-A-HIT, S-A-MISS: check all-slot readbacks. Upper ID bits are port pressure.
        description="C-MSHR-ADDRESS",
    ),
    _cover_point(
        "dual_write_address",
        {kind: Bin.values(kind) for kind in ("w0_hit_w1_miss", "w0_miss_w1_hit", "both_miss")},
        description="C-MSHR-ADDRESS / S-A-MISS: mixed roles and dual miss; "
        "all-slot readback and idle rechecks of the low aliases.",
    ),
    _cover_point(
        "read_raw_id",
        {f"id_{raw_id:02x}": Bin.values(raw_id)
         for raw_id in _READ_IDS},
        description="C-MSHR-ADDRESS / S-A-ALIAS: original read IDs and discriminating neighboring "
        "reads; compare each response and settle anchor-pair and no-write readback obligations.",
    ),
))

READ = CoverGroupDef("read", (
    _cover_point(
        "capture_history",
        {history: Bin.values(history) for history in ("none", "low", "high", "both")},
        # S-R-KNOWN: earlier writes establish pre-edge history. The none bin is sample-only.
        description="C-MSHR-READ",
    ),
    _cover_point(
        "known_response",
        {history: Bin.values(history) for history in ("low", "high", "both")},
        description="C-MSHR-READ / S-R-KNOWN: stable response checked for each nonempty pre-edge "
        "known-half mask; the check applies only to known bits.",
    ),
    _cover_point(
        "read_window",
        {kind: Bin.values(kind) for kind in (
            "old_w0_half", "old_w1_full", "old_dual_same", "old_w1_distinct",
            "old_w0_zero", "old_no_write", "consecutive", "invalid_gap",
            "hold_w1", "hold_w0", "hold_idle", "off_edge_hold",
        )},
        description="C-MSHR-READ / S-R-OLD, S-R-STREAM, S-R-HOLD: pre-edge slot data, "
        "per-edge stream comparison, response hold and subsequent target/control reads.",
    ),
    _cover_point(
        "first_write_capture_history",
        {history: Bin.values(history) for history in ("same_edge_none", "next_edge_low")},
        description="C-MSHR-READ / S-R-KNOWN: first same-edge low-half write yields a history-only "
        "capture, then a repeat capture compares the newly known low half.",
    ),
))

RESET = CoverGroupDef("reset", (
    _cover_point(
        "response_window",
        {window: Bin.values(window) for window in (
            "assert", "high", "release", "idle", "recover", "recover_overlap",
        )},
        # S-Z-RESPONSE, S-Z-STORAGE: async assertion/release, reset-high suppression,
        # idle no-replay, and a fresh recovery capture.
        description="C-MSHR-RESET",
    ),
    _cover_point(
        "high_write_activity",
        {kind: Bin.values(kind) for kind in (
            "no_write", "w1_full", "w0_low", "same_zero", "distinct_high", "w0_miss_w1_hit",
        )},
        description="C-MSHR-RESET / S-Z-STORAGE: reset-high write fields and zero response; "
        "after release, compare retained/updated target and control slots and idle replay controls.",
    ),
))

GROUP_DEFINITIONS = (WRITE, COLLISION, ADDRESS, READ, RESET)


class Phase(Enum):
    EDGE_SETTLED = "edge_settled"
    BETWEEN_EDGES = "between_edges"


class ResponseBasis(Enum):
    PRE_EDGE_SLOT = "pre_edge_slot"
    HELD_RESPONSE = "held_response"
    RESET_ZERO = "reset_zero"


@dataclass(frozen=True)
class WriteSnapshot:
    valid: bool
    raw_id: int
    data: int


@dataclass(frozen=True)
class MonitorSnapshot:
    """One Monitor observation of all request pins and the response.

    At EDGE_SETTLED the requests are the latched pre-edge input snapshot and
    response is sampled after propagation, before another edge. BETWEEN_EDGES
    samples settled pins and response without advancing the edge counter.
    edge counts rising edges and timestamp is strictly ordered within one DUT.
    """

    edge: int
    timestamp: int
    phase: Phase
    reset: bool
    read_valid: bool
    read_id: int
    w0: WriteSnapshot
    w1: WriteSnapshot
    w0_mask: int
    response: int

    @property
    def writes(self) -> tuple[int, ...]:
        return tuple(port for port, request in enumerate((self.w0, self.w1)) if request.valid)

    @property
    def read_slot(self) -> int:
        return self.read_id & 0xF

    @property
    def captures(self) -> bool:
        return self.phase is Phase.EDGE_SETTLED and self.read_valid and not self.reset

    @property
    def in_range(self) -> bool:
        return (
            min(self.edge, self.timestamp) >= 0
            and isinstance(self.phase, Phase)
            and all(flag in (0, 1) for flag in (
                self.reset, self.read_valid, self.w0.valid, self.w1.valid,
            ))
            and all(0 <= raw_id <= 0xFF for raw_id in (
                self.read_id, self.w0.raw_id, self.w1.raw_id,
            ))
            and 0 <= self.w0_mask <= 3
            and all(0 <= data <= _FULL_LINE for data in (
                self.w0.data, self.w1.data, self.response,
            ))
        )


@dataclass(frozen=True)
class ResponseObservation:
    """Pair the Monitor snapshot with the Checker's result for the same window.

    The checker supplies expected from input history, its pre-edge known-bit
    mask (or the retained-response mask), the number of bits it compared and
    the comparison result. A zero-mask capture uses expected=None,
    compared_bits=0 and comparison_passed=None.
    """

    snapshot: MonitorSnapshot
    basis: ResponseBasis
    known_mask: int
    expected: int | None
    compared_bits: int
    comparison_passed: bool | None

    @property
    def accepted(self) -> bool:
        sample = self.snapshot
        if (
            not sample.in_range or self.known_mask not in _HISTORY
            or not isinstance(self.basis, ResponseBasis)
        ):
            return False
        if self.basis is ResponseBasis.PRE_EDGE_SLOT and not sample.captures:
            return False
        if self.basis is ResponseBasis.HELD_RESPONSE and (sample.captures or sample.reset):
            return False
        if self.basis is ResponseBasis.RESET_ZERO and (
            self.known_mask != _FULL_LINE or self.expected != 0 or sample.captures
        ):
            return False
        if not self.known_mask:
            return (
                sample.captures and self.expected is None and self.compared_bits == 0
                and self.comparison_passed is None
            )
        return (
            self.comparison_passed is True
            and self.expected is not None
            and 0 <= self.expected <= _FULL_LINE
            and self.compared_bits == self.known_mask.bit_count()
            and ((sample.response ^ self.expected) & self.known_mask) == 0
        )

    @property
    def full(self) -> bool:
        return self.known_mask == _FULL_LINE


@dataclass(frozen=True)
class CompletedWindow:
    """The Checker's closed obligation window for an originating Monitor sample.

    Required and settled are checker ledger keys for input/phase, numerical
    comparisons, control/target readbacks, and applicable side-effect bounds.
    Observations are ordered by time. Use the originating pin snapshot even
    when its effect was only observable in later readbacks. One window can
    provide evidence to multiple behavior families.
    """

    origin: ResponseObservation
    observations: tuple[ResponseObservation, ...]
    required: frozenset[str]
    settled: frozenset[str]

    @property
    def closed(self) -> bool:
        return (
            bool(self.required)
            and self.required == self.settled
            and self.origin in self.observations
            and all(item.accepted for item in self.observations)
            and all(
                older.snapshot.timestamp < newer.snapshot.timestamp
                and older.snapshot.edge <= newer.snapshot.edge
                for older, newer in zip(self.observations, self.observations[1:])
            )
        )

    @property
    def before(self) -> tuple[ResponseObservation, ...]:
        return tuple(obs for obs in self.observations
                     if obs.snapshot.timestamp < self.origin.snapshot.timestamp)

    @property
    def after(self) -> tuple[ResponseObservation, ...]:
        return tuple(obs for obs in self.observations
                     if obs.snapshot.timestamp > self.origin.snapshot.timestamp)


def _readbacks(observations: tuple[ResponseObservation, ...]) -> tuple[MonitorSnapshot, ...]:
    """Full-line readbacks on fresh, write-idle edges."""
    return tuple(obs.snapshot for obs in observations
                 if obs.snapshot.captures and obs.full and not obs.snapshot.writes)


def _slot_set(readbacks: tuple[MonitorSnapshot, ...]) -> set[int]:
    return {sample.read_slot for sample in readbacks}


def _single_port(sample: MonitorSnapshot) -> tuple[int, WriteSnapshot]:
    return (0, sample.w0) if sample.w0.valid else (1, sample.w1)


def from_checked(observation) -> ResponseObservation:
    """Adapt a checked transaction without deriving any expected data here."""
    from suites.cache.l2.testbenches.mshr_buffer.env.transactions import ResponseObservation as CheckedResponse

    if not isinstance(observation, CheckedResponse) or not observation.response_sampled:
        raise TypeError("Expected a sampled transaction result")
    snapshot = observation.snapshot
    request = snapshot.inputs
    result = ResponseObservation(
        MonitorSnapshot(
            snapshot.edge, snapshot.timestamp, Phase(snapshot.phase.value), request.reset,
            request.read.valid, request.read.raw_id,
            WriteSnapshot(request.w0.valid, request.w0.raw_id, request.w0.data),
            WriteSnapshot(request.w1.valid, request.w1.raw_id, request.w1.data),
            request.w0.beat_mask, snapshot.response,
        ),
        ResponseBasis(observation.basis.value), observation.known_mask, observation.expected,
        observation.compared_bits, observation.comparison_passed,
    )
    if not result.accepted:
        raise AssertionError(f"Unsettled response at timestamp {snapshot.timestamp}")
    return result


class MSHRBufferCoverage:
    """Instantiate once per managed DUT environment.

    Call the family methods from the consumer of actual Monitor snapshots
    after the Checker's applicable obligations close. No scenario labels,
    stimulus plans or synthetic self-checks belong on this sampling path.
    Construct with capture=False for isolated local API checks.
    """

    def __init__(self, instance: str = "mshr_buffer", *, capture: bool = True):
        groups = [
            definition.instantiate(f"{instance}.{definition.name}", capture=capture)
            for definition in GROUP_DEFINITIONS
        ]
        self.write, self.collision, self.address, self.read, self.reset = (
            _ConditionalSampler(groups[0], ("single_w0_mask", "write_activity")),
            _ConditionalSampler(groups[1], ("mask_by_slot_relation",)),
            _ConditionalSampler(
                groups[2], ("write_port_by_raw_id", "dual_write_address", "read_raw_id")
            ),
            _ConditionalSampler(
                groups[3],
                (
                    "capture_history", "known_response", "read_window",
                    "first_write_capture_history",
                ),
            ),
            _ConditionalSampler(groups[4], ("response_window", "high_write_activity")),
        )

    def sample_write(self, window: CompletedWindow) -> None:
        """S-W-MASK/INVALID/STREAM. Credit the original write, pulse or idle edge."""
        origin = window.origin
        sample = origin.snapshot
        if not window.closed or sample.reset:
            return
        readbacks = _readbacks(window.after)
        slots = _slot_set(readbacks)
        if len(slots) < 3:
            return

        prior = window.before[-1] if window.before else None
        if (
            sample.phase is Phase.EDGE_SETTLED and sample.captures and origin.full
            and sample.writes == (0,) and sample.w0_mask == 2
            and prior is not None and prior.snapshot.phase is Phase.EDGE_SETTLED
            and not prior.snapshot.reset and prior.snapshot.edge + 1 == sample.edge
            and prior.snapshot.writes == (0,) and prior.snapshot.w0_mask == 1
            and prior.snapshot.w0.raw_id == sample.w0.raw_id == sample.read_id < 16
            and prior.snapshot.w0.data != sample.w0.data
            and any(r.edge == sample.edge + 1 and r.read_slot == sample.read_id
                    for r in readbacks)
        ):
            self.write.sample(write_activity="consecutive_w0")
            return

        if origin.basis is not ResponseBasis.HELD_RESPONSE or not origin.full:
            return
        if sample.phase is Phase.EDGE_SETTLED and not sample.writes:
            if {sample.w0.raw_id, sample.w1.raw_id} <= slots:
                self.write.sample(write_activity="both_invalid")
        elif len(sample.writes) == 1:
            port, request = _single_port(sample)
            if request.raw_id not in slots:
                return
            if sample.phase is Phase.BETWEEN_EDGES:
                if any(
                    obs.snapshot.phase is Phase.EDGE_SETTLED
                    and obs.snapshot.edge == sample.edge + 1
                    and not obs.snapshot.writes and not obs.snapshot.read_valid
                    and obs.basis is ResponseBasis.HELD_RESPONSE and obs.full
                    for obs in window.after
                ):
                    self.write.sample(write_activity=f"off_edge_w{port}")
            elif port == 0:
                self.write.sample({"write_activity": "w0_single", "single_w0_mask": sample.w0_mask})
            else:
                self.write.sample(write_activity="w1_single")

    def sample_collision(self, window: CompletedWindow) -> None:
        """S-C-SAME/DISTINCT. Cross w0 mask with the actual two-target relation."""
        sample = window.origin.snapshot
        if (
            not window.closed or sample.reset or sample.phase is not Phase.EDGE_SETTLED
            or sample.writes != (0, 1) or max(sample.w0.raw_id, sample.w1.raw_id) >= 16
            or sample.w0.data == sample.w1.data
        ):
            return
        readbacks = _readbacks(window.after)
        slots = _slot_set(readbacks)
        targets = {sample.w0.raw_id, sample.w1.raw_id}
        if not targets <= slots or len(slots) < 3:
            return
        target_reads = [r for r in readbacks if r.read_slot == sample.w0.raw_id]
        if len(target_reads) < 2:
            return
        relation = "same" if len(targets) == 1 else "distinct"
        self.collision.sample(mask_by_slot_relation=_collision_key(relation, sample.w0_mask))

    def sample_write_address(self, window: CompletedWindow) -> None:
        """S-A-HIT/MISS. Credit each port using the entire observed 8-bit ID."""
        sample = window.origin.snapshot
        if (
            not window.closed or sample.reset or sample.phase is not Phase.EDGE_SETTLED
            or not sample.writes or (sample.w0.valid and sample.w0_mask != 3)
        ):
            return
        readbacks = _readbacks(window.after)
        if _slot_set(readbacks) != set(range(16)):
            return
        last_first_read = max(next(r.edge for r in readbacks if r.read_slot == slot)
                              for slot in range(16))
        last_slots = {r.read_slot for r in readbacks if r.edge > last_first_read}
        if len(sample.writes) == 1:
            port, write = _single_port(sample)
            if write.raw_id in _BOUNDARY_AND_PRESSURE_IDS and (
                write.raw_id < 16 or {0, 15} <= last_slots
            ):
                self.address.sample(write_port_by_raw_id=_write_address_key(port, write.raw_id))
            return
        if {0, 15} <= last_slots:
            hit_ports = (sample.w0.raw_id < 16, sample.w1.raw_id < 16)
            dual = {
                (True, False): "w0_hit_w1_miss",
                (False, True): "w0_miss_w1_hit",
                (False, False): "both_miss",
            }.get(hit_ports)
            if dual is not None:
                self.address.sample(dual_write_address=dual)

    def sample_read_alias(self, window: CompletedWindow) -> None:
        """S-A-ALIAS. Credit actual raw IDs in the closed anchor/neighbor sequence."""
        if not window.closed:
            return
        readbacks = _readbacks(window.observations)
        for anchor, neighbor in ((0x00, 0x01), (0x0F, 0x0E)):
            anchors = [sample for sample in readbacks if sample.read_id == anchor]
            if not anchors:
                continue
            for previous, alias in zip(readbacks, readbacks[1:]):
                if (
                    alias.read_id in _READ_IDS and alias.read_id >= 16
                    and alias.read_slot == anchor and previous.read_id == neighbor
                    and previous.edge + 1 == alias.edge
                    and anchors[0].edge < previous.edge
                    and previous.response != alias.response == anchors[0].response
                    and any(check.edge > alias.edge and check.response == alias.response
                            for check in anchors)
                ):
                    self.address.sample(read_raw_id=alias.read_id)
                    self.address.sample(read_raw_id=anchor)
                    self.address.sample(read_raw_id=neighbor)

    def sample_read_history(self, window: CompletedWindow) -> None:
        """S-R-KNOWN. Zero-bit captures earn only sample/history credit."""
        origin = window.origin
        sample = origin.snapshot
        if not window.closed or not sample.captures:
            return
        history = _HISTORY[origin.known_mask]
        fields = {"capture_history": history}
        if origin.compared_bits:
            fields["known_response"] = history
        if (
            history == "none" and sample.writes == (0,)
            and sample.w0.raw_id == sample.read_slot and sample.w0_mask == 1
        ):
            followup = next((obs for obs in window.after
                             if obs.snapshot.edge == sample.edge + 1
                             and obs.snapshot.captures and obs.snapshot.read_id == sample.read_id
                             and not obs.snapshot.writes and obs.known_mask == _HALF_LINE), None)
            if followup is not None:
                self.read.sample(first_write_capture_history="same_edge_none")
                self.read.sample(first_write_capture_history="next_edge_low",
                                 capture_history="low", known_response="low")
        self.read.sample(**fields)

    def sample_read_old(self, window: CompletedWindow) -> None:
        """S-R-OLD. Pair a known old response with later target/control readbacks."""
        origin = window.origin
        sample = origin.snapshot
        if not window.closed or not sample.captures or not origin.full:
            return
        if not window.before or not window.before[-1].full:
            return
        if window.before[-1].snapshot.response == sample.response:
            return
        readbacks = _readbacks(window.after)
        slots = _slot_set(readbacks)
        if sample.read_slot not in slots or len(slots) < 3:
            return
        w0_same = sample.w0.raw_id == sample.read_slot
        w1_same = sample.w1.raw_id == sample.read_slot
        profile = {
            ((), False, False): "old_no_write",
            ((1,), False, True): "old_w1_full",
            ((1,), False, False): "old_w1_distinct",
            ((0, 1), True, True): "old_dual_same",
        }.get((sample.writes, sample.w0.valid and w0_same, sample.w1.valid and w1_same))
        if sample.writes == (0,) and w0_same:
            profile = {0: "old_w0_zero", 1: "old_w0_half", 2: "old_w0_half"}.get(sample.w0_mask)
        if profile == "old_w1_distinct" and sample.w1.raw_id not in slots:
            return
        if profile == "old_dual_same" and sample.w0_mask != 2:
            return
        if profile is not None:
            self.read.sample(read_window=profile)

    def sample_read_stream_or_hold(self, window: CompletedWindow) -> None:
        """S-R-STREAM/HOLD. Use settled adjacent edges or observed held windows."""
        origin = window.origin
        sample = origin.snapshot
        if not window.closed or not origin.full or sample.reset:
            return
        if origin.basis is ResponseBasis.HELD_RESPONSE:
            readbacks = _readbacks(window.after)
            if sample.phase is Phase.BETWEEN_EDGES and sample.read_valid:
                if len(_slot_set(readbacks)) >= 3:
                    self.read.sample(read_window="off_edge_hold")
            elif sample.phase is Phase.EDGE_SETTLED and not sample.writes and not sample.read_valid:
                if len(_slot_set(readbacks)) >= 3:
                    self.read.sample(read_window="hold_idle")
            elif sample.phase is Phase.EDGE_SETTLED and len(sample.writes) == 1:
                port, request = _single_port(sample)
                slots = _slot_set(readbacks)
                if len(slots) >= 3 and request.raw_id in slots:
                    self.read.sample(read_window=f"hold_w{port}")

        if (
            not window.before or not window.after
            or sample.phase is not Phase.EDGE_SETTLED or sample.writes
        ):
            return
        older, newer = window.before[-1], window.after[0]
        first, third = older.snapshot, newer.snapshot
        if (
            not older.full or not newer.full or not first.captures or not third.captures
            or first.writes or third.writes or first.edge + 1 != sample.edge
            or sample.edge + 1 != third.edge or first.read_id != third.read_id
            or first.read_slot == sample.read_slot
            or len(_slot_set(_readbacks(window.after))) < 3
        ):
            return
        if sample.captures and first.response != sample.response:
            self.read.sample(read_window="consecutive")
        elif origin.basis is ResponseBasis.HELD_RESPONSE and first.response == sample.response:
            self.read.sample(read_window="invalid_gap")

    def sample_reset(self, window: CompletedWindow) -> None:
        """S-Z-RESPONSE/STORAGE. Detect the reset sequence from the real windows."""
        if not window.closed:
            return
        sequence = window.observations
        for start in range(len(sequence) - 5):
            reset_windows = sequence[start:start + 6]
            before, assertion, high, release, idle, recover = reset_windows
            prev, a, h, r, i, recovery = (obs.snapshot for obs in reset_windows)
            if (
                not prev.captures or not before.full or prev.response == 0
                or any(obs.basis is not ResponseBasis.RESET_ZERO for obs in (assertion, high))
                or not release.full or r.response != 0 or not idle.full or i.response != 0
                or a.phase is not Phase.BETWEEN_EDGES or not a.reset or a.edge != prev.edge
                or h.phase is not Phase.EDGE_SETTLED or not h.reset or not h.read_valid
                or h.edge <= a.edge
                or r.phase is not Phase.BETWEEN_EDGES or r.reset or r.edge != h.edge
                or i.phase is not Phase.EDGE_SETTLED or i.reset or i.read_valid or i.writes
                or i.edge != r.edge + 1
                or not recovery.captures or recovery.edge != i.edge + 1
                or not recover.full or recovery.response == 0
            ):
                continue
            readbacks = _readbacks(sequence[start + 5:])
            slots = _slot_set(readbacks)
            if len(slots) < 3:
                continue
            for phase in ("assert", "high", "idle"):
                self.reset.sample(response_window=phase)
            if r.read_valid and r.read_id == h.read_id:
                self.reset.sample(response_window="release")
            if not recovery.writes:
                self.reset.sample(response_window="recover")
            elif (
                recovery.writes == (1,) and recovery.w1.raw_id == recovery.read_slot
                and recovery.response != recovery.w1.data
                and any(rb.read_slot == recovery.read_slot and rb.edge > recovery.edge
                        and rb.response == recovery.w1.data for rb in readbacks)
            ):
                self.reset.sample(response_window="recover_overlap")
            storage = _reset_write_profile(h, slots)
            if storage is not None:
                if storage == "same_zero" and sum(rb.read_slot == h.w0.raw_id
                                                 for rb in readbacks) < 2:
                    continue
                self.reset.sample(high_write_activity=storage)


def _reset_write_profile(high: MonitorSnapshot, slots: set[int]) -> str | None:
    if not high.writes:
        return "no_write"
    if high.writes == (1,) and high.w1.raw_id in slots:
        return "w1_full"
    if high.writes == (0,) and high.w0.raw_id in slots and high.w0_mask == 1:
        return "w0_low"
    if high.writes == (0, 1) and high.w1.raw_id in slots:
        if high.w0.raw_id == high.w1.raw_id and high.w0_mask == 0:
            return "same_zero"
        if high.w0.raw_id in slots and high.w0.raw_id != high.w1.raw_id and high.w0_mask == 2:
            return "distinct_high"
        if high.w0.raw_id >= 16 and high.w0_mask == 3:
            return "w0_miss_w1_hit"
    return None
