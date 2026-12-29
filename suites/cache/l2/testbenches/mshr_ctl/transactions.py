"""Logical inputs and observations for the verified empty-history domain."""

from dataclasses import dataclass
from typing import ClassVar, NamedTuple


class ConsumerReady(NamedTuple):
    tx_req: bool = False
    tx_rsp: bool = False
    pipe_task: bool = False
    probe: bool = False


ALL_READY = ConsumerReady(True, True, True, True)


def _unsigned(record, widths):
    for name, width in widths:
        value = getattr(record, name)
        if not isinstance(value, int) or not 0 <= value < 1 << width:
            raise ValueError(f"{type(record).__name__}.{name}: expected unsigned {width} bits")


@dataclass(frozen=True, slots=True)
class InvalidRXRSP:
    mshr_id: int = 0
    opcode: int = 0
    dbid: int = 0
    source_id: int = 0
    credit_type: int = 0
    response: int = 0
    response_error: int = 0
    trace_tag: bool = False

    def __post_init__(self):
        _unsigned(self, (("mshr_id", 8), ("opcode", 7), ("dbid", 12),
                         ("source_id", 11), ("credit_type", 4), ("response", 3),
                         ("response_error", 2), ("trace_tag", 1)))


@dataclass(frozen=True, slots=True)
class InvalidRXDAT:
    mshr_id: int = 0
    opcode: int = 0
    dbid: int = 0
    last: bool = False
    home_node: int = 0
    response: int = 0
    response_error: int = 0
    corrupt: bool = False
    trace_tag: bool = False

    def __post_init__(self):
        _unsigned(self, (("mshr_id", 8), ("opcode", 7), ("dbid", 12), ("last", 1),
                         ("home_node", 11), ("response", 3), ("response_error", 2),
                         ("corrupt", 1), ("trace_tag", 1)))


@dataclass(frozen=True, slots=True)
class LineAddress:
    set_index: int = 0
    tag: int = 0

    def __post_init__(self):
        _unsigned(self, (("set_index", 10), ("tag", 30)))


@dataclass(frozen=True, slots=True)
class InvalidSinkC:
    line: LineAddress = LineAddress()
    last: bool = False
    opcode: int = 0
    param: int = 0
    denied: bool = False
    corrupt: bool = False

    def __post_init__(self):
        if type(self.line) is not LineAddress:
            raise TypeError("InvalidSinkC.line requires a LineAddress")
        _unsigned(self, (("last", 1), ("opcode", 3), ("param", 3), ("denied", 1),
                         ("corrupt", 1)))


@dataclass(frozen=True, slots=True)
class InvalidReplacement:
    retry: bool = False
    mshr_id: int = 0
    tag: int = 0
    way: int = 0
    dirty: bool = False
    state: int = 0
    clients: bool = False
    alias: int = 0
    prefetch: bool = False
    prefetch_source: int = 0
    accessed: bool = False
    tag_error: bool = False
    data_error: bool = False
    prefetch_depth: int = 0

    def __post_init__(self):
        _unsigned(self, (("retry", 1), ("mshr_id", 8), ("tag", 30), ("way", 3),
                         ("dirty", 1), ("state", 2), ("clients", 1), ("alias", 2),
                         ("prefetch", 1), ("prefetch_source", 4), ("accessed", 1),
                         ("tag_error", 1), ("data_error", 1), ("prefetch_depth", 2)))


@dataclass(frozen=True, slots=True)
class InvalidMerge:
    targets: int = 0
    offset: int = 0
    alias: int = 0
    vaddr: int = 0
    opcode: int = 0
    param: int = 0
    source_id: int = 0
    keyword: int = 0

    def __post_init__(self):
        _unsigned(self, (("keyword", 1), ("targets", 16), ("offset", 6), ("alias", 2), ("vaddr", 44),
                         ("opcode", 4), ("param", 3), ("source_id", 8)))


@dataclass(frozen=True, slots=True)
class InvalidAllocation:
    """Address values and inactive payload controls for a disabled producer."""

    directory: LineAddress = LineAddress()
    task: LineAddress = LineAddress()
    directory_payload_high: bool = False
    pending_payload_high: bool = False
    task_payload_high: bool = False

    def __post_init__(self):
        if type(self.directory) is not LineAddress or type(self.task) is not LineAddress:
            raise TypeError("InvalidAllocation requires two LineAddress values")
        _unsigned(self, (("directory_payload_high", 1), ("pending_payload_high", 1),
                         ("task_payload_high", 1)))


@dataclass(frozen=True, slots=True)
class QuietCycle:
    """One complete edge with disabled producers and no nested operation.

    Payloads express invalid bus patterns. They never enable a producer, and
    their values carry neither a transaction identity nor a response duty.
    """

    ready: ConsumerReady = ConsumerReady()
    rxrsp: InvalidRXRSP = InvalidRXRSP()
    rxdat: InvalidRXDAT = InvalidRXDAT()
    sinkc: InvalidSinkC = InvalidSinkC()
    replacement: InvalidReplacement = InvalidReplacement()
    merge: InvalidMerge = InvalidMerge()
    nested_address: LineAddress = LineAddress()
    allocation: InvalidAllocation = InvalidAllocation()
    grant_addresses: tuple[LineAddress, ...] = (LineAddress(),) * 16

    def __post_init__(self):
        for name, cls in (
            ("ready", ConsumerReady), ("rxrsp", InvalidRXRSP), ("rxdat", InvalidRXDAT),
            ("sinkc", InvalidSinkC), ("replacement", InvalidReplacement),
            ("merge", InvalidMerge), ("nested_address", LineAddress),
            ("allocation", InvalidAllocation),
        ):
            if type(getattr(self, name)) is not cls:
                raise TypeError(f"QuietCycle.{name} requires {cls.__name__}")
        _unsigned(self.ready, ((name, 1) for name in ConsumerReady._fields))
        if type(self.grant_addresses) is not tuple or len(self.grant_addresses) != 16:
            raise ValueError("QuietCycle.grant_addresses requires a tuple of 16 addresses")
        if any(type(address) is not LineAddress for address in self.grant_addresses):
            raise TypeError("QuietCycle.grant_addresses requires LineAddress values")


@dataclass(frozen=True, slots=True)
class SendObservation:
    channel: str
    valid: bool
    ready: bool
    payload: tuple[tuple[str, int], ...]

    @property
    def accepted(self):
        """Handshake condition in this snapshot. Only the pre-edge sample fires."""
        return self.valid and self.ready


@dataclass(frozen=True, slots=True)
class CycleObservation:
    cycle: int
    reset: bool
    active_slots: tuple[int, ...]
    credit_queries: tuple[int, ...]
    sends: tuple[SendObservation, ...]
    refill_latency: int | None
    nested_index: int | None
    miss: bool
    perf: tuple[int, ...] | None


@dataclass(frozen=True, slots=True)
class ObservedCycle:
    """One checked edge, with separate handshake and next-state samples."""

    pre: CycleObservation
    post: CycleObservation

    @property
    def accepted_sends(self) -> tuple[SendObservation, ...]:
        """Public DUT outputs accepted by their consumers on this edge."""
        return tuple(send for send in self.pre.sends if send.accepted)


@dataclass(frozen=True)
class CleanProbeReplay:
    """One fixed producer history and its selected C response timing."""

    timing: str
    projection: str
    stall_probe: bool = False

    @property
    def probe_wait_edges(self):
        return range(1097, 1100) if self.stall_probe else range(0)

    @property
    def ack_edge(self):
        return {"fast": 1103, "slow": 1116}[self.timing]

    @property
    def length(self):
        return self.ack_edge + 60


@dataclass(frozen=True)
class CleanProbeSample:
    """Logical values from one settled window immediately before rising."""

    active_slots: tuple
    next_slot: int
    active_line: tuple | None
    cmo_wait: tuple | None
    allocation: tuple | None
    data_response: tuple | None
    completion_response: tuple | None
    probe_ack: tuple | None
    probe_enqueue: tuple | None
    probe_send: tuple | None
    txreq: tuple | None
    txrsp: tuple | None
    pipe_task: tuple | None
    refill_latency: int | None


@dataclass(frozen=True)
class CapacityReplay:
    """Select one of the bounded Slice 0 producer histories."""

    concurrent_reads: int
    projection: str
    txreq_wait: str | None = None
    distinct_dbids: bool = False
    txrsp_wait: str | tuple[int, int] | None = None
    read_retry: bool = False
    retry_credit_type: int = 10
    retry_with_new_read: bool = False
    mainpipe_wait: str | None = None
    mainpipe_low_pair: int | None = None
    peer_dbids: tuple[int, int] | None = None
    slot0_dbids: tuple[int, int] | None = None
    dual_read_retry: bool = False
    last_read_dbid: int | None = None
    length: ClassVar[int] = 1552

    @property
    def track_compack(self):
        return bool(self.txrsp_wait or self.read_retry or self.mainpipe_wait
                    or self.slot0_dbids or self.high_txreq_pair
                    or self.mainpipe_low_pair is not None or self.last_read_dbid is not None)

    @property
    def high_txreq_pair(self):
        return self.txreq_wait is not None and self.txreq_wait.startswith("high-same-group")

    @property
    def track_txreq(self):
        return bool(self.txreq_wait or self.track_compack)

    @property
    def track_read_feedback(self):
        return (self.slot0_dbids is not None or self.txrsp_wait == "high-same-group"
                or isinstance(self.txrsp_wait, tuple) or self.high_txreq_pair
                or self.dual_read_retry or self.mainpipe_low_pair is not None
                or self.last_read_dbid is not None)

    def __post_init__(self):
        if self.concurrent_reads not in (14, 15) or self.projection not in ("inner", "outer"):
            raise ValueError("capacity replay requires 14 or 15 reads and the inner or outer projection")
        if self.last_read_dbid is not None and (
            (self.concurrent_reads, self.projection) != (15, "outer")
            or self.txreq_wait or not 0 <= self.last_read_dbid < 1 << 12
        ):
            raise ValueError("last-read DBID requires the original 15-outer timing and a 12-bit ID")
        if self.txreq_wait not in (
            None, "single", "same-group", "cross-group", "high-same-group",
            "high-same-group-9-10", "high-same-group-10-11", "high-same-group-11-12",
            "high-same-group-12-13", "high-same-group-13-14",
        ):
            raise ValueError("unknown TXREQ wait window")
        if self.high_txreq_pair and (self.concurrent_reads, self.projection) != (15, "outer"):
            raise ValueError("high TXREQ pairs require the full 15-outer history")
        adjacent_pair = isinstance(self.txrsp_wait, tuple)
        if adjacent_pair:
            first, second = self.txrsp_wait
            if not (0 <= first < 13 and second == first + 1 and first != 7):
                raise ValueError("TXRSP pair must be adjacent in one half of the 14-read history")
        elif self.txrsp_wait not in (None, "single", "same-group", "cross-group", "high-same-group"):
            raise ValueError("unknown TXRSP wait window")
        if self.txrsp_wait and (
            (self.concurrent_reads, self.projection) != (14, "inner")
            or not self.distinct_dbids or self.txreq_wait
        ):
            raise ValueError("TXRSP wait requires the 14-inner distinct-DBID history")
        if self.peer_dbids is not None:
            if not adjacent_pair and self.txrsp_wait not in ("cross-group", "high-same-group"):
                raise ValueError("peer DBID overrides require a bounded TXRSP pair window")
            if (len(self.peer_dbids) != 2
                    or any(not 0 <= dbid < (1 << 12) for dbid in self.peer_dbids)):
                raise ValueError("peer DBID overrides require two 12-bit identities")
        if self.slot0_dbids is not None:
            if ((self.concurrent_reads, self.projection) != (14, "inner")
                    or not self.distinct_dbids or self.txreq_wait or self.txrsp_wait
                    or self.read_retry or self.mainpipe_wait or self.mainpipe_low_pair is not None):
                raise ValueError("slot 0 DBID overrides require the unretimed 14-inner history")
            if (len(self.slot0_dbids) != 2 or len(set(self.slot0_dbids)) != 2
                    or any(not 0 <= dbid < (1 << 12) for dbid in self.slot0_dbids)):
                raise ValueError("slot 0 reuse requires two distinct 12-bit DBIDs")
        if self.read_retry and (
            (self.concurrent_reads, self.projection) != (14, "inner")
            or not self.distinct_dbids or self.txreq_wait or self.txrsp_wait
        ):
            raise ValueError("read retry requires the 14-inner distinct-DBID history")
        if self.retry_credit_type not in (0, 10, 15) or (
            not self.read_retry and self.retry_credit_type != 10
        ):
            raise ValueError("credit type must match one of the bounded retry histories")
        if self.retry_with_new_read and not self.read_retry:
            raise ValueError("retry competition requires a matched local retry authorization")
        if self.dual_read_retry and (
            not self.read_retry or self.retry_with_new_read or self.retry_credit_type != 10
        ):
            raise ValueError("dual retry requires two independent Home 2 authorizations")
        if self.mainpipe_wait not in (None, "single", "same-group", "cross-group"):
            raise ValueError("unknown MainPipe wait window")
        if self.mainpipe_low_pair is not None and (
            self.mainpipe_low_pair not in (1, 3, 5, 6) or self.mainpipe_wait
        ):
            raise ValueError("unknown low MainPipe pair or conflicting wait window")
        if (self.mainpipe_wait or self.mainpipe_low_pair is not None) and (
            (self.concurrent_reads, self.projection) != (14, "inner")
            or not self.distinct_dbids or self.txreq_wait or self.txrsp_wait or self.read_retry
        ):
            raise ValueError("MainPipe wait requires the 14-inner distinct-DBID control")


@dataclass(frozen=True)
class CapacitySlot:
    """Identity and retirement state of one valid slot."""

    slot: int
    channel: int
    set_index: int
    tag: int
    will_free: bool


@dataclass(frozen=True)
class CapacitySample:
    """Settled low-phase sample at the leaf boundary."""

    slots: tuple[CapacitySlot, ...]
    pipeline: tuple[bool, bool]
    block: tuple[bool, bool]
    next_slot: int | None
    allocation: tuple | None
    data_response: tuple | None
    completion_response: tuple | None
    probe_ack: tuple | None
    probe_enqueue: tuple | None
    probe_send: tuple | None
    txreq: tuple | None
    txrsp: tuple | None
    pipe_task: tuple | None
    snoop_response: tuple | None
    data_status: tuple | None = None
    grant_status: tuple | None = None
    probe_data: int | None = None
    probe_ack_errors: tuple | None = None
    txreq_inputs: tuple[tuple[int, ...], tuple[int, ...]] | None = None
    txrsp_inputs: tuple[tuple[int, ...], tuple[int, ...]] | None = None
    txrsp_trace: int | None = None
    refill_latency: int | None = None
    credit_queries: tuple[tuple[int, int, int], ...] = ()
    credit_grants: tuple[int, ...] = ()
    request_credit: tuple[int, int, int] | None = None
    mainpipe_inputs: tuple[tuple[int, ...], tuple[int, ...]] | None = None
    replacement_feedback: tuple[int, int] | None = None
    grant_buffer: tuple[int, int] | None = None


@dataclass(frozen=True)
class MixedSnoopWindow:
    """Timing for an isolated pair in the fixed burst and its bounded consumer."""

    first_line: int
    source_accepts: tuple[int, int]
    accepts: tuple[int, int]
    release_deadline: int

    @property
    def start(self):
        return self.source_accepts[0]

    def consumer_ready(self, edge):
        first, second = self.accepts
        return not (self.start <= edge < second and edge != first)


_MIXED_SNOOP_WINDOWS = {
    "early": MixedSnoopWindow(0, (1297, 1314), (1315, 1321), 1329),
    "late": MixedSnoopWindow(2, (1332, 1349), (1350, 1356), 1364),
}


@dataclass(frozen=True)
class SourceBBurstReplay:
    """One Slice 0 four-snoop history with optional leaf consumer control."""

    delay: int
    projection: str
    hold_four: bool = False
    mixed_snoops: str | None = None
    length: ClassVar[int] = 1712
    full_hold: ClassVar[range] = range(1227, 1253)
    drain_window: ClassVar[range] = range(1253, 1257)

    @property
    def mixed_window(self):
        return _MIXED_SNOOP_WINDOWS.get(self.mixed_snoops)

    def __post_init__(self):
        if self.delay not in (0, 60) or self.projection not in ("inner", "outer"):
            raise ValueError("SourceB burst requires delay 0 or 60 and an inner or outer projection")
        if self.hold_four and (self.delay, self.projection) != (60, "inner"):
            raise ValueError("full-queue B control requires the delayed inner projection")
        if self.mixed_snoops is not None and (
            self.mixed_window is None or (self.delay, self.projection, self.hold_four) != (60, "inner", False)
        ):
            raise ValueError("mixed MainPipe wait requires an early or late pair in burst60 inner")


@dataclass(frozen=True)
class SourceBBurstSample:
    """The shared leaf channels and extra fields used in the burst review."""

    channels: CapacitySample
    allocation_details: tuple | None
    snoop_route: int | None
    response_status: tuple | None
    b_ready: bool
    enqueue_ready: bool | None = None
    mainpipe_ready: bool | None = None
    enqueue_contenders: tuple | None = None
    queue_depth: int | None = None


@dataclass(frozen=True)
class PendingProbeReplay:
    """Replay one of the two complete Slice 0 producer histories from order 363."""

    held: bool
    length: ClassVar[int] = 1552
