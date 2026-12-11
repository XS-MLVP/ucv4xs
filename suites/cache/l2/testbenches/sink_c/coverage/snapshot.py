"""Stable SinkC pin images shared by the monitor, checker and coverage."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType


def _widths(fields: str) -> dict[str, int]:
    return {name: int(width) for name, width in (item.split(":") for item in fields.split())}


TASK_FIELDS = MappingProxyType({
    **_widths("""
        channel:3 set:10 tag:30 off:6 opcode:4 param:3 size:3 sourceId:8
        bufIdx:2 denied:1 corrupt:1 wayMask:8 txChannel:3 alias:2 vaddr:44
        isKeyword:1 needProbeAckData:1 mshrTask:1 mshrId:8 aliasTask:1
        useProbeData:1 mshrRetry:1 readProbeDataDown:1 fromL2pft:1 needHint:1
        cdpPfDepth:2 dirty:1 way:3 metaWen:1 tagWen:1 dsWen:1 replTask:1
        cmoTask:1 cmoAll:1 reqSource:5 mergeA:1 aMergeTask_off:6 aMergeTask_alias:2
        aMergeTask_vaddr:44 aMergeTask_isKeyword:1 aMergeTask_opcode:3 aMergeTask_param:3
        aMergeTask_sourceId:8 snpHitRelease:1 snpHitReleaseToInval:1
        snpHitReleaseToClean:1 snpHitReleaseWithData:1 snpHitReleaseIdx:8
        tgtID:11 srcID:11 txnID:12 homeNID:11 dbID:12 fwdNID:11 fwdTxnID:12
        chiOpcode:7 resp:3 fwdState:3 pCrdType:4 retToSrc:1 likelyshared:1 expCompAck:1
        allowRetry:1 memAttr_allocate:1 memAttr_cacheable:1 memAttr_device:1
        memAttr_ewa:1 traceTag:1
    """),
    **{f"{prefix}_{name}": width
       for prefix in ("meta", "aMergeTask_meta", "snpHitReleaseMeta")
       for name, width in _widths("dirty:1 state:2 clients:1 alias:2 prefetch:1 prefetchSrc:4 "
                                  "accessed:1 tagErr:1 dataErr:1 cdpPfDepth:2").items()},
})
C_FIELDS = MappingProxyType(_widths("opcode:3 param:3 size:3 source:8 address:48 data:256 corrupt:1"))
MSHR_FIELDS = MappingProxyType(_widths("valid:1 bits_blockRefill:1 bits_set:10 bits_reqTag:30"))
PIN_WIDTHS = MappingProxyType({
    **_widths("""
        clock:1 reset:1 io_c_valid:1 io_c_ready:1 io_task_valid:1 io_task_ready:1
        io_resp_valid:1 io_resp_set:10 io_resp_tag:30 io_resp_respInfo_opcode:3
        io_resp_respInfo_param:3 io_resp_respInfo_last:1 io_resp_respInfo_denied:1
        io_resp_respInfo_corrupt:1 io_releaseBufWrite_valid:1
        io_releaseBufWrite_bits_data_data:512 io_bufResp_data_0:256 io_bufResp_data_1:256
        io_refillBufWrite_valid:1 io_refillBufWrite_bits_id:8 io_refillBufWrite_bits_data_data:512
    """),
    **{f"io_c_bits_{name}": width for name, width in C_FIELDS.items()},
    **{f"io_task_bits_{name}": width for name, width in TASK_FIELDS.items()},
    **{f"io_msInfo_{lane}_{name}": width for lane in range(16) for name, width in MSHR_FIELDS.items()},
})


@dataclass(frozen=True, slots=True)
class Pins:
    """Copy and validate one complete pin image. Missing fields are errors."""

    values: Mapping[str, int]

    def __post_init__(self) -> None:
        values = dict(self.values)
        if values.keys() != PIN_WIDTHS.keys():
            raise ValueError(f"pin set mismatch: missing {PIN_WIDTHS.keys() - values.keys()}, "
                             f"extra {values.keys() - PIN_WIDTHS.keys()}")
        for name, width in PIN_WIDTHS.items():
            value = values[name]
            if not isinstance(value, int) or not 0 <= value < 1 << width:
                raise ValueError(f"{name}: expected unsigned {width}-bit value, got {value!r}")
        object.__setattr__(self, "values", MappingProxyType(values))

    @classmethod
    def capture(cls, read_pin: Callable[[str], int]) -> "Pins":
        """Read every pin once in the monitor-owned stable phase; never step."""
        return cls({name: read_pin(name) for name in PIN_WIDTHS})

    def __getitem__(self, name: str) -> int:
        return self.values[name]

    def c(self, field: str) -> int:
        return self[f"io_c_bits_{field}"]

    def task(self, field: str) -> int:
        return self[f"io_task_bits_{field}"]

    @property
    def c_ready(self) -> int:
        return self["io_c_ready"]

    @property
    def task_valid(self) -> int:
        return self["io_task_valid"]

    @property
    def task_ready(self) -> int:
        return self["io_task_ready"]

    @property
    def refill_write(self) -> tuple[int, int] | None:
        if not self["io_refillBufWrite_valid"]:
            return None
        return self["io_refillBufWrite_bits_id"], self["io_refillBufWrite_bits_data_data"]

    @property
    def accepts_c(self) -> bool:
        return bool(self["io_c_valid"] and self["io_c_ready"])

    @property
    def accepts_task(self) -> bool:
        return bool(self["io_task_valid"] and self["io_task_ready"])

    @property
    def read_halves(self) -> tuple[int, int]:
        return self["io_bufResp_data_0"], self["io_bufResp_data_1"]

    def mshr(self, lane: int) -> tuple[int, int, int, int]:
        return tuple(self[f"io_msInfo_{lane}_{field}"] for field in MSHR_FIELDS)


@dataclass(frozen=True, slots=True)
class Slot2Observation:
    """Physical halves, validity, descriptor and pending clear of the reuse slot."""

    data: tuple[int, int]
    valid: tuple[bool, bool]
    descriptor_valid: bool
    clear_slot: int | None


@dataclass(frozen=True, slots=True)
class Edge:
    """Snapshots immediately before and after one rising edge, after settling."""

    cycle: int
    pre: Pins
    post: Pins
    post_mshr_change: Pins | None = None
    slot2_pre: Slot2Observation | None = None
    slot2_post: Slot2Observation | None = None


@dataclass(frozen=True, slots=True)
class Window:
    """One contiguous strip of monitor history, centered on a planned event.

    The monitor supplies indexes for related events from its input/acceptance
    ledger. `prior`/`follow` are relative to `edges`, as is `focus`. An async
    image is taken after reset assertion and before the next edge after focus.
    `history` identifies a stimulus variant, never the outcome or a bin hit.
    `occupancy` is independently reconstructed for ingress boundaries.
    """

    edges: tuple[Edge, ...]
    focus: int = 0
    prior: int | None = None
    follow: int | None = None
    async_reset: Pins | None = None
    history: str = ""
    occupancy: int | None = None
    c_pair: tuple[int, int] | None = None
    other_c_pair: tuple[int, int] | None = None
    expected_slot: int | None = None

    def __post_init__(self) -> None:
        edges = tuple(self.edges)
        object.__setattr__(self, "edges", edges)
        if not 0 <= self.focus < len(edges):
            raise ValueError("focus is outside the observed window")
        if any(right.cycle != left.cycle + 1 for left, right in zip(edges, edges[1:])):
            raise ValueError("expected consecutive rising edges")
        if self.prior is not None and not 0 <= self.prior < self.focus:
            raise ValueError("prior must precede focus")
        if self.follow is not None and not self.focus < self.follow < len(edges):
            raise ValueError("follow must be after focus")
        if self.occupancy is not None and not 0 <= self.occupancy <= 4:
            raise ValueError("occupancy must be 0 through 4")
        if self.expected_slot is not None and not 0 <= self.expected_slot < 4:
            raise ValueError("expected slot must be 0 through 3")
        for pair in (self.c_pair, self.other_c_pair):
            if pair is not None and not 0 <= pair[0] < pair[1] < len(edges):
                raise ValueError("C pair must refer to two ordered edges")

    @property
    def paired_beats(self) -> tuple[Edge, Edge] | None:
        return self._beats_at(self.c_pair)

    @property
    def other_paired_beats(self) -> tuple[Edge, Edge] | None:
        return self._beats_at(self.other_c_pair)

    def _beats_at(self, pair: tuple[int, int] | None) -> tuple[Edge, Edge] | None:
        if pair is None:
            return None
        first, last = pair
        return self.edges[first], self.edges[last]

    @property
    def event(self) -> Edge:
        return self.edges[self.focus]

    def offset(self, cycles: int) -> Edge | None:
        index = self.focus + cycles
        return self.edges[index] if 0 <= index < len(self.edges) else None

    @property
    def earlier(self) -> Edge | None:
        return None if self.prior is None else self.edges[self.prior]

    @property
    def later(self) -> Edge | None:
        return None if self.follow is None else self.edges[self.follow]
