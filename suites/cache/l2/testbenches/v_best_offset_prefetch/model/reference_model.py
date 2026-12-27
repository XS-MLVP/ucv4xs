"""Independent behavioral oracle for ``v_best_offset_prefetch``.

The module contains two kinds of reference logic:

* pure address, issue-gating, recent-table, student-ranking, TLB-filter, and
  output-payload rules derived from the frozen design specification; and
* small state models for the delay queue, recent-request table, teacher phase,
  and request-buffer output obligations.

Expected values are computed only from specification inputs and externally
established identities.  Actual DUT outputs are passed only to ``consume_*``
or ``observe_*`` comparison methods and are never used to construct expected
values.

All rules are characterization for the fixed node009 RTL configuration.  The
project has no independent design document, so every rule remains inferred or
open; this module does not upgrade RTL-derived behavior to confirmed intent.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping, Sequence


# Fixed top-level widths and architectural constants from the staged contract.
LINE_BITS = 6
LINE_BYTES = 1 << LINE_BITS
OFFSET_WIDTH = 10
VADDR_WIDTH = 50
PADDR_WIDTH = 48
TRAIN_VADDR_WIDTH = 44
TRAIN_TAG_WIDTH = 32
TRAIN_SET_WIDTH = 10
TRAIN_SOURCE_WIDTH = 8
OUTPUT_VADDR_WIDTH = 44
OUTPUT_TAG_WIDTH = 32
OUTPUT_SET_WIDTH = 10
OUTPUT_SOURCE_WIDTH = 8
OUTPUT_DEPTH_WIDTH = 2
RECENT_ENTRIES = 256
RECENT_SET_WIDTH = 8
RECENT_TAG_WIDTH = 12
RECENT_ADDRESS_BITS = 26
DELAY_ENTRIES = 16
DELAY_DEFAULT_LATENCY = 300
RESET_SCAN_CYCLES = 256
TEACHER_CANDIDATE_COUNT = 72
TEACHER_MAX_ROUNDS = 50
TEACHER_SCORE_MAX = 31
TEACHER_ISSUE_MIN_SCORE = 2
REQUEST_BUFFER_ENTRIES = 16
TLB_REPLAY_DELAY = 10
RESERVED_OUTPUT_DEPTH = 0

# Packed-constant order: ptr=0 is 10'h38B and ptr=71 is 10'hFA.
TEACHER_OFFSETS: tuple[int, ...] = (
    0x38B, 0x36D, 0x3A5, 0x075, 0x093, 0x05B, 0x300, 0x306,
    0x30D, 0x310, 0x31F, 0x328, 0x338, 0x340, 0x34C, 0x35E,
    0x360, 0x36A, 0x370, 0x379, 0x380, 0x383, 0x388, 0x394,
    0x39C, 0x3A0, 0x3A6, 0x3AF, 0x3B0, 0x3B5, 0x3B8, 0x3C0,
    0x3C4, 0x3CA, 0x3CE, 0x3D0, 0x3D3, 0x3D8, 0x3DC, 0x020,
    0x024, 0x028, 0x02D, 0x030, 0x032, 0x036, 0x03C, 0x040,
    0x048, 0x04B, 0x050, 0x051, 0x05A, 0x060, 0x064, 0x06C,
    0x078, 0x07D, 0x080, 0x087, 0x090, 0x096, 0x0A0, 0x0A2,
    0x0B4, 0x0C0, 0x0C8, 0x0D8, 0x0E1, 0x0F0, 0x0F3, 0x0FA,
)

OUTPUT_PAYLOAD_NAMES: tuple[str, ...] = (
    "io_req_bits_tag",
    "io_req_bits_set",
    "io_req_bits_vaddr",
    "io_req_bits_needT",
    "io_req_bits_source",
    "io_req_bits_cdpPfDepth",
)


class ReferenceModelError(ValueError):
    """Raised when an input is outside the fixed specification domain."""


class ReferenceMismatch(AssertionError):
    """Raised when an observed result contradicts the independent oracle."""

    def __init__(self, label: str, expected: Any, actual: Any):
        self.label = label
        self.expected = expected
        self.actual = actual
        super().__init__(f"{label}: expected {expected!r}, got {actual!r}")


def _require_bits(name: str, value: Any, width: int) -> int:
    if type(value) is not int:
        raise ReferenceModelError(
            f"{name} requires an int, got {type(value).__name__}"
        )
    if not 0 <= value < (1 << width):
        raise ReferenceModelError(f"{name}={value!r} does not fit {width} bits")
    return value


def _require_flag(name: str, value: Any) -> int:
    return _require_bits(name, value, 1)


def _require_range(name: str, value: Any, low: int, high: int) -> int:
    if type(value) is not int:
        raise ReferenceModelError(
            f"{name} requires an int, got {type(value).__name__}"
        )
    if not low <= value <= high:
        raise ReferenceModelError(
            f"{name}={value!r} is outside the inclusive range [{low}, {high}]"
        )
    return value


def mask_for(width: int) -> int:
    """Return the all-ones bit mask for a positive bit width."""

    if type(width) is not int or width <= 0:
        raise ReferenceModelError("width must be a positive int")
    return (1 << width) - 1


def wrap_bits(value: int, width: int) -> int:
    """Wrap a Python integer to an unsigned fixed-width value."""

    return value & mask_for(width)


def sign_extend(value: int, width: int) -> int:
    """Interpret an unsigned fixed-width value as a two's-complement integer."""

    unsigned = _require_bits("value", value, width)
    sign_bit = 1 << (width - 1)
    return unsigned - (1 << width) if unsigned & sign_bit else unsigned


@dataclass(frozen=True)
class TrainingIdentity:
    """Architecture-level identity of one accepted training transaction."""

    tag: int
    set_index: int
    need_t: int
    source: int
    vaddr: int


def normalize_training_request(request: Any) -> TrainingIdentity:
    """Normalize an env dataclass or exact mapping to a validated identity."""

    if isinstance(request, Mapping):
        expected_keys = {"tag", "set_index", "need_t", "source", "vaddr"}
        supplied = set(request)
        if supplied != expected_keys:
            raise ReferenceModelError(
                "training request mapping must contain exactly "
                f"{sorted(expected_keys)}; got {sorted(supplied)}"
            )
        tag = request["tag"]
        set_index = request["set_index"]
        need_t = request["need_t"]
        source = request["source"]
        vaddr = request["vaddr"]
    else:
        try:
            tag = request.tag
            set_index = request.set_index
            need_t = request.need_t
            source = request.source
            vaddr = request.vaddr
        except AttributeError as exc:
            raise ReferenceModelError(
                "training request must expose tag, set_index, need_t, source, vaddr"
            ) from exc
    return TrainingIdentity(
        tag=_require_bits("tag", tag, TRAIN_TAG_WIDTH),
        set_index=_require_bits("set_index", set_index, TRAIN_SET_WIDTH),
        need_t=_require_flag("need_t", need_t),
        source=_require_bits("source", source, TRAIN_SOURCE_WIDTH),
        vaddr=_require_bits("vaddr", vaddr, TRAIN_VADDR_WIDTH),
    )


@dataclass(frozen=True)
class CandidatePrediction:
    """Expected candidate address and output payload for one training event."""

    base_vaddr: int
    base_paddr: int
    issue_offset: int
    signed_offset: int
    vaddr: int
    paddr: int
    same_page: bool
    need_t: int
    source: int
    output_payload: Mapping[str, int]

    @property
    def buffer_key(self) -> tuple[int, int, int]:
        """Identity key used by the 16-entry request buffer."""

        return (
            self.vaddr >> LINE_BITS,
            self.need_t,
            self.source,
        )

    @property
    def page_key(self) -> int:
        """4 KiB page identity in the 50-bit internal address space."""

        return self.vaddr >> 12


def predict_output_payload(
    candidate_vaddr: int,
    candidate_paddr: int,
    *,
    need_t: int,
    source: int,
) -> Mapping[str, int]:
    """Project an internal candidate into the exported output payload fields."""

    candidate_vaddr = _require_bits("candidate_vaddr", candidate_vaddr, VADDR_WIDTH)
    candidate_paddr = _require_bits("candidate_paddr", candidate_paddr, PADDR_WIDTH)
    need_t = _require_flag("need_t", need_t)
    source = _require_bits("source", source, TRAIN_SOURCE_WIDTH)
    payload = {
        "io_req_bits_tag": (candidate_paddr >> 16) & mask_for(OUTPUT_TAG_WIDTH),
        "io_req_bits_set": (candidate_paddr >> LINE_BITS)
        & mask_for(OUTPUT_SET_WIDTH),
        "io_req_bits_vaddr": candidate_vaddr >> LINE_BITS,
        "io_req_bits_needT": need_t,
        "io_req_bits_source": source,
        "io_req_bits_cdpPfDepth": RESERVED_OUTPUT_DEPTH,
    }
    return MappingProxyType(payload)


def predict_candidate(
    train_tag: int,
    train_set: int,
    train_vaddr: int,
    issue_offset: int,
    *,
    need_t: int,
    source: int,
) -> CandidatePrediction:
    """Compute the prefetch candidate from one accepted training transaction."""

    train_tag = _require_bits("train_tag", train_tag, TRAIN_TAG_WIDTH)
    train_set = _require_bits("train_set", train_set, TRAIN_SET_WIDTH)
    train_vaddr = _require_bits(
        "train_vaddr", train_vaddr, TRAIN_VADDR_WIDTH
    )
    issue_offset = _require_bits("issue_offset", issue_offset, OFFSET_WIDTH)
    need_t = _require_flag("need_t", need_t)
    source = _require_bits("source", source, TRAIN_SOURCE_WIDTH)

    base_vaddr = wrap_bits(train_vaddr << LINE_BITS, VADDR_WIDTH)
    base_paddr = wrap_bits(
        (train_tag << (TRAIN_SET_WIDTH + LINE_BITS))
        | (train_set << LINE_BITS),
        PADDR_WIDTH,
    )
    signed_offset = sign_extend(issue_offset, OFFSET_WIDTH)
    delta = signed_offset * LINE_BYTES
    candidate_vaddr = wrap_bits(base_vaddr + delta, VADDR_WIDTH)
    candidate_paddr = wrap_bits(base_paddr + delta, PADDR_WIDTH)
    same_page = (candidate_vaddr >> 12) == (base_vaddr >> 12)
    payload = predict_output_payload(
        candidate_vaddr,
        candidate_paddr,
        need_t=need_t,
        source=source,
    )
    return CandidatePrediction(
        base_vaddr=base_vaddr,
        base_paddr=base_paddr,
        issue_offset=issue_offset,
        signed_offset=signed_offset,
        vaddr=candidate_vaddr,
        paddr=candidate_paddr,
        same_page=same_page,
        need_t=need_t,
        source=source,
        output_payload=payload,
    )


def predict_candidate_for_request(
    request: Any,
    issue_offset: int,
) -> CandidatePrediction:
    """Convenience wrapper accepting an env training request object or mapping."""

    identity = normalize_training_request(request)
    return predict_candidate(
        identity.tag,
        identity.set_index,
        identity.vaddr,
        issue_offset,
        need_t=identity.need_t,
        source=identity.source,
    )


@dataclass(frozen=True)
class IssueDecision:
    """Independent issue-gate result and every failed condition."""

    allowed: bool
    blocked_by: tuple[str, ...]

    @property
    def reason(self) -> str | None:
        return None if self.allowed else self.blocked_by[0]


def evaluate_issue_gate(
    *,
    train_fire: int,
    enable: int,
    selected_enable: int,
    teacher_disabled: int,
    issue_gate_conf: int,
    feedback_degree: int,
) -> IssueDecision:
    """Evaluate the documented candidate admission conditions."""

    train_fire = _require_flag("train_fire", train_fire)
    enable = _require_flag("enable", enable)
    selected_enable = _require_flag("selected_enable", selected_enable)
    teacher_disabled = _require_flag("teacher_disabled", teacher_disabled)
    issue_gate_conf = _require_bits("issue_gate_conf", issue_gate_conf, 4)
    feedback_degree = _require_bits("feedback_degree", feedback_degree, 2)

    reasons: list[str] = []
    if not train_fire:
        reasons.append("no_training_handshake")
    if not enable:
        reasons.append("io_enable_zero")
    if not selected_enable and teacher_disabled:
        reasons.append("teacher_disabled_without_student")
    if ((issue_gate_conf >> 1) & 0x7) == 0x7:
        reasons.append("issue_gate_backoff")
    if feedback_degree == 0:
        reasons.append("feedback_degree_zero")
    return IssueDecision(not reasons, tuple(reasons))


def next_issue_gate_conf(
    current: int,
    *,
    previous_teacher_disabled: int,
) -> int:
    """Advance the four-bit backoff counter at a teacher phase boundary."""

    current = _require_bits("current", current, 4)
    previous_teacher_disabled = _require_flag(
        "previous_teacher_disabled", previous_teacher_disabled
    )
    if previous_teacher_disabled:
        return 15 if current > 12 else current + 2
    return 0 if current == 0 else current - 1


@dataclass(frozen=True)
class RecentKey:
    """Reduced recent-request identity: eight-bit set and twelve-bit tag."""

    set_index: int
    tag: int


def recent_key_from_26bit(address: int) -> RecentKey:
    """Fold a 26-bit internal address into the recent-request table key."""

    address = _require_bits("address", address, RECENT_ADDRESS_BITS)
    set_index = ((address >> LINE_BITS) & 0xFF) ^ (
        (address >> 14) & 0xFF
    )
    tag = (address >> 14) & 0xFFF
    return RecentKey(set_index=set_index, tag=tag)


def recent_write_key(address: int) -> RecentKey:
    """Compute the key written for a delayed 50-bit internal address."""

    address = _require_bits("address", address, VADDR_WIDTH)
    return recent_key_from_26bit(address & mask_for(RECENT_ADDRESS_BITS))


def recent_probe_key(base_address: int, test_offset: int) -> RecentKey:
    """Compute the teacher probe key using the specified subtraction rule."""

    base_address = _require_bits("base_address", base_address, VADDR_WIDTH)
    test_offset = _require_bits("test_offset", test_offset, OFFSET_WIDTH)
    probe = wrap_bits(
        (base_address & mask_for(RECENT_ADDRESS_BITS))
        - sign_extend(test_offset, OFFSET_WIDTH) * LINE_BYTES,
        RECENT_ADDRESS_BITS,
    )
    return recent_key_from_26bit(probe)


@dataclass(frozen=True)
class StudentFilterCoordinate:
    """One bit in one of the four 64x64 student filter tables."""

    set_index: int
    bit_index: int


def student_filter_coordinate(address: int) -> StudentFilterCoordinate:
    """Compute the documented XOR-folded 64x64 filter coordinate."""

    address = _require_bits("address", address, VADDR_WIDTH)
    folded = (address >> 12) & 0x7
    for shift in range(15, 48, 3):
        folded ^= (address >> shift) & 0x7
    high_pair = (folded & 0x3) ^ ((address >> 48) & 0x3)
    set_index = (((folded >> 2) & 0x1) << 5) | (high_pair << 3) | (
        (address >> 12) & 0x7
    )
    bit_index = (address >> LINE_BITS) & 0x3F
    return StudentFilterCoordinate(set_index=set_index, bit_index=bit_index)


def student_prediction_address(base_address: int, offset: int) -> int:
    """Compute ``base + signed(offset) * 64`` for one student pool entry."""

    base_address = _require_bits("base_address", base_address, VADDR_WIDTH)
    offset = _require_bits("offset", offset, OFFSET_WIDTH)
    return wrap_bits(
        base_address + sign_extend(offset, OFFSET_WIDTH) * LINE_BYTES,
        VADDR_WIDTH,
    )


@dataclass(frozen=True)
class StudentPoolEntry:
    """Externally supplied pool state used to check ranking invariants."""

    slot: int
    valid: int
    offset: int
    confidence: int
    current_coverage: int
    previous_coverage: int

    def __post_init__(self) -> None:
        _require_range("slot", self.slot, 0, 3)
        _require_flag("valid", self.valid)
        _require_bits("offset", self.offset, OFFSET_WIDTH)
        _require_bits("confidence", self.confidence, 2)
        _require_bits("current_coverage", self.current_coverage, 64)
        _require_bits("previous_coverage", self.previous_coverage, 64)

    @property
    def signed_offset(self) -> int:
        return sign_extend(self.offset, OFFSET_WIDTH)


def select_student_entry(
    entries: Sequence[StudentPoolEntry],
) -> StudentPoolEntry | None:
    """Apply high coverage, high confidence, small |offset|, small signed offset."""

    valid = [entry for entry in entries if entry.valid]
    if not valid:
        return None
    return max(
        valid,
        key=lambda entry: (
            entry.current_coverage,
            sign_extend(entry.confidence, 2),
            -abs(entry.signed_offset),
            -entry.signed_offset,
            entry.slot,
        ),
    )


def select_victim_slot(entries: Sequence[StudentPoolEntry]) -> int:
    """Select the victim using low confidence/previous coverage and larger |offset|."""

    if len(entries) != 4 or {entry.slot for entry in entries} != {0, 1, 2, 3}:
        raise ReferenceModelError(
            "victim selection requires exactly one entry for each slot 0..3"
        )
    invalid = sorted(entry.slot for entry in entries if not entry.valid)
    if invalid:
        return invalid[0]
    victim = min(
        entries,
        key=lambda entry: (
            sign_extend(entry.confidence, 2),
            entry.previous_coverage,
            -abs(entry.signed_offset),
            entry.signed_offset,
            -entry.slot,
        ),
    )
    return victim.slot


class TlbDisposition(str, Enum):
    KEEP = "keep"
    REPLAY = "replay"
    DROP = "drop"


@dataclass(frozen=True)
class TlbResponse:
    """Validated fields relevant to the request-buffer TLB/PMP filter."""

    paddr: int
    pbmt: int
    miss: int
    gpf_ld: int
    pf_ld: int
    af_ld: int
    pmp_ld: int
    pmp_mmio: int


def normalize_tlb_response(response: Any) -> TlbResponse:
    """Normalize an env response object or exact mapping."""

    if isinstance(response, Mapping):
        expected_keys = {
            "paddr",
            "pbmt",
            "miss",
            "gpf_ld",
            "pf_ld",
            "af_ld",
            "pmp_ld",
            "pmp_mmio",
        }
        supplied = set(response)
        if supplied != expected_keys:
            raise ReferenceModelError(
                "TLB response mapping must contain exactly "
                f"{sorted(expected_keys)}; got {sorted(supplied)}"
            )
        values = dict(response)
    else:
        try:
            values = {
                "paddr": response.paddr,
                "pbmt": response.pbmt,
                "miss": response.miss,
                "gpf_ld": response.gpf_ld,
                "pf_ld": response.pf_ld,
                "af_ld": response.af_ld,
                "pmp_ld": response.pmp_ld,
                "pmp_mmio": response.pmp_mmio,
            }
        except AttributeError as exc:
            raise ReferenceModelError(
                "TLB response must expose all response fields"
            ) from exc
    return TlbResponse(
        paddr=_require_bits("paddr", values["paddr"], PADDR_WIDTH),
        pbmt=_require_bits("pbmt", values["pbmt"], 2),
        miss=_require_flag("miss", values["miss"]),
        gpf_ld=_require_flag("gpf_ld", values["gpf_ld"]),
        pf_ld=_require_flag("pf_ld", values["pf_ld"]),
        af_ld=_require_flag("af_ld", values["af_ld"]),
        pmp_ld=_require_flag("pmp_ld", values["pmp_ld"]),
        pmp_mmio=_require_flag("pmp_mmio", values["pmp_mmio"]),
    )


@dataclass(frozen=True)
class TlbDecision:
    disposition: TlbDisposition
    paddr: int | None
    miss_count_after: int
    reason: str


def classify_tlb_response(
    response: Any,
    *,
    prior_misses: int = 0,
) -> TlbDecision:
    """Apply miss replay and non-miss filtering as separate protocol rules."""

    response = normalize_tlb_response(response)
    prior_misses = _require_range("prior_misses", prior_misses, 0, 2)
    if response.miss:
        if prior_misses == 0:
            return TlbDecision(
                disposition=TlbDisposition.REPLAY,
                paddr=None,
                miss_count_after=1,
                reason="first_miss_schedules_single_replay",
            )
        return TlbDecision(
            disposition=TlbDisposition.DROP,
            paddr=None,
            miss_count_after=2,
            reason="second_miss_drops_slot",
        )

    if response.gpf_ld:
        reason = "gpf_ld_filter"
    elif response.pf_ld:
        reason = "pf_ld_filter"
    elif response.af_ld:
        reason = "af_ld_filter"
    elif response.pmp_ld:
        reason = "pmp_ld_filter"
    elif response.pmp_mmio:
        reason = "pmp_mmio_filter"
    elif response.pbmt in (1, 2):
        reason = "pbmt_filter"
    else:
        return TlbDecision(
            disposition=TlbDisposition.KEEP,
            paddr=response.paddr,
            miss_count_after=prior_misses,
            reason="accepted_physical_address",
        )
    return TlbDecision(
        disposition=TlbDisposition.DROP,
        paddr=None,
        miss_count_after=prior_misses,
        reason=reason,
    )


@dataclass(frozen=True)
class DelayStepResult:
    """One edge result of the sixteen-entry delayed-feedback FIFO."""

    consumed_address: int | None
    enqueued: bool
    dropped_full: bool
    output_valid_before_edge: bool


@dataclass
class _DelaySlot:
    address: int
    remaining: int


class DelayFeedbackQueue:
    """Cycle model of the inferred 16-entry countdown FIFO."""

    def __init__(self, capacity: int = DELAY_ENTRIES) -> None:
        if capacity <= 0:
            raise ReferenceModelError("delay queue capacity must be positive")
        self.capacity = capacity
        self._slots: deque[_DelaySlot] = deque()

    def reset(self) -> None:
        self._slots.clear()

    @staticmethod
    def effective_latency(configured: int) -> int:
        configured = _require_bits(
            "configured_delay_latency", configured, OFFSET_WIDTH
        )
        return configured if configured != 0 else DELAY_DEFAULT_LATENCY

    @property
    def depth(self) -> int:
        return len(self._slots)

    @property
    def full(self) -> bool:
        return len(self._slots) == self.capacity

    @property
    def output_valid(self) -> bool:
        return bool(self._slots and self._slots[0].remaining == 0)

    @property
    def head_remaining(self) -> int | None:
        return self._slots[0].remaining if self._slots else None

    @property
    def output_address(self) -> int | None:
        if not self.output_valid:
            return None
        return wrap_bits(self._slots[0].address << LINE_BITS, VADDR_WIDTH)

    def step(
        self,
        *,
        enqueue_address: int | None = None,
        configured_latency: int = 0,
        output_ready: int = 0,
    ) -> DelayStepResult:
        """Advance one rising edge and return the edge-local obligations."""

        output_ready = _require_flag("output_ready", output_ready)
        if enqueue_address is not None:
            enqueue_address = _require_bits(
                "enqueue_address", enqueue_address, TRAIN_VADDR_WIDTH
            )
        latency = self.effective_latency(configured_latency)
        pre_output_valid = self.output_valid
        consumed = self.output_address if pre_output_valid and output_ready else None
        dropped_full = enqueue_address is not None and self.full

        for slot in self._slots:
            if slot.remaining > 0:
                slot.remaining -= 1
        if consumed is not None:
            self._slots.popleft()
        enqueued = False
        if enqueue_address is not None and not dropped_full:
            self._slots.append(_DelaySlot(enqueue_address, latency))
            enqueued = True
        return DelayStepResult(
            consumed_address=consumed,
            enqueued=enqueued,
            dropped_full=dropped_full,
            output_valid_before_edge=pre_output_valid,
        )

    def enqueue(self, address: int, configured_latency: int) -> bool:
        """Insert without ticking; intended when the caller owns cycle advancement."""

        address = _require_bits("address", address, TRAIN_VADDR_WIDTH)
        latency = self.effective_latency(configured_latency)
        if self.full:
            return False
        self._slots.append(_DelaySlot(address, latency))
        return True


@dataclass(frozen=True)
class RecentRead:
    base_address: int
    test_offset: int
    ptr: int


@dataclass(frozen=True)
class RecentResponse:
    ptr: int
    hit: bool
    key: RecentKey


class RecentRequestTableModel:
    """Storage, reset scan, and two-edge read pipeline model for the RRT."""

    def __init__(self) -> None:
        self._entries: list[int | None] = [None] * RECENT_ENTRIES
        self._s1: tuple[RecentRead, RecentKey] | None = None
        self._s2: RecentResponse | None = None
        self.scan_address = 0
        self.scan_active = True
        self.scan_hold_skips = 0

    def reset(self, *, preserve_storage: bool = False) -> None:
        if not preserve_storage:
            self._entries = [None] * RECENT_ENTRIES
        self._s1 = None
        self._s2 = None
        self.scan_address = 0
        self.scan_active = True
        self.scan_hold_skips = 0

    def preload_tag(self, set_index: int, tag: int) -> None:
        """Inject a stale entry for reset-scan characterization tests."""

        set_index = _require_bits("set_index", set_index, RECENT_SET_WIDTH)
        tag = _require_bits("tag", tag, RECENT_TAG_WIDTH)
        self._entries[set_index] = tag

    def step_reset_scan(self, *, ram_hold: int = 0) -> None:
        ram_hold = _require_flag("ram_hold", ram_hold)
        if not self.scan_active:
            return
        if ram_hold:
            self.scan_hold_skips += 1
        else:
            self._entries[self.scan_address] = None
        self.scan_address = (self.scan_address + 1) & 0xFF
        if self.scan_address == 0:
            self.scan_active = False

    def write_address(self, internal_address: int) -> RecentKey:
        if self.scan_active:
            raise ReferenceModelError("recent table is still in reset scan")
        key = recent_write_key(internal_address)
        self._entries[key.set_index] = key.tag
        return key

    def lookup_now(self, base_address: int, test_offset: int) -> bool:
        if self.scan_active:
            raise ReferenceModelError("recent table is still in reset scan")
        key = recent_probe_key(base_address, test_offset)
        return self._entries[key.set_index] == key.tag

    def step_read_pipeline(
        self,
        *,
        read: RecentRead | None = None,
    ) -> RecentResponse | None:
        """Advance the two-edge read pipeline; return the newly visible response."""

        if read is not None:
            _require_bits("base_address", read.base_address, VADDR_WIDTH)
            _require_bits("test_offset", read.test_offset, OFFSET_WIDTH)
            _require_range("ptr", read.ptr, 0, TEACHER_CANDIDATE_COUNT - 1)
            if self.scan_active:
                raise ReferenceModelError("recent table is still in reset scan")
            key = recent_probe_key(read.base_address, read.test_offset)
            current = (read, key)
        else:
            current = None
        self._s2 = (
            RecentResponse(
                ptr=self._s1[0].ptr,
                hit=self._entries[self._s1[1].set_index]
                == self._s1[1].tag,
                key=self._s1[1],
            )
            if self._s1 is not None
            else None
        )
        self._s1 = current
        return self._s2


@dataclass(frozen=True)
class TeacherResponse:
    ptr: int
    hit: int

    def __post_init__(self) -> None:
        _require_range("ptr", self.ptr, 0, TEACHER_CANDIDATE_COUNT - 1)
        _require_flag("hit", self.hit)


@dataclass(frozen=True)
class TeacherStepResult:
    state: int
    ptr: int
    round: int
    best_offset: int
    best_score: int
    prefetch_offset: int
    prefetch_disable: int
    phase_end_pulse: int
    phase_best_offset: int
    phase_issue_enable: int


class TeacherPhaseModel:
    """Event model of score saturation, strict-best selection, and phase end."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.state = 0
        self.ptr = 0
        self.round = 0
        self.scores = [0] * TEACHER_CANDIDATE_COUNT
        self.best_offset = 2
        self.best_score = 0
        self.prefetch_offset = 2
        self.prefetch_disable = 0
        self.phase_end_pulse = 0
        self.phase_best_offset = 2
        self.phase_issue_enable = 0

    @property
    def current_test_offset(self) -> int:
        return TEACHER_OFFSETS[self.ptr]

    def step(
        self,
        *,
        training_accepted: int = 0,
        response: TeacherResponse | None = None,
    ) -> TeacherStepResult:
        """Advance one rising edge using accepted-training and response events."""

        training_accepted = _require_flag("training_accepted", training_accepted)
        old_state = self.state
        old_ptr = self.ptr
        old_round = self.round
        old_best_offset = self.best_offset
        old_best_score = self.best_score

        new_score: int | None = None
        if response is not None and response.hit:
            current_score = self.scores[response.ptr]
            new_score = (
                current_score
                if current_score == TEACHER_SCORE_MAX
                else current_score + 1
            )
        renew = bool(
            response is not None
            and response.hit
            and new_score is not None
            and new_score > old_best_score
        )
        round_over = old_round > (TEACHER_MAX_ROUNDS - 1)
        phase_end_commit = bool(
            old_state
            and (
                (
                    response is not None
                    and response.hit
                    and new_score == TEACHER_SCORE_MAX
                )
                or round_over
            )
        )

        if not old_state:
            self.prefetch_offset = old_best_offset
            self.prefetch_disable = int(
                old_best_score < TEACHER_ISSUE_MIN_SCORE
            )

        if old_state and response is not None and response.hit:
            assert new_score is not None
            self.scores[response.ptr] = new_score
        elif not old_state:
            self.scores = [0] * TEACHER_CANDIDATE_COUNT

        if old_state and training_accepted:
            if old_ptr == TEACHER_CANDIDATE_COUNT - 1:
                self.ptr = 0
                self.round = (old_round + 1) & 0x3F
            else:
                self.ptr = old_ptr + 1
        elif not old_state:
            self.ptr = 0
            self.round = 0

        if old_state and response is not None and response.hit and renew:
            assert new_score is not None
            self.best_offset = TEACHER_OFFSETS[response.ptr]
            self.best_score = new_score
        elif not old_state:
            self.best_score = 0

        if phase_end_commit:
            committed_offset = (
                TEACHER_OFFSETS[response.ptr]
                if renew and response is not None
                else old_best_offset
            )
            committed_score = (
                new_score
                if renew and new_score is not None
                else old_best_score
            )
            self.phase_best_offset = committed_offset
            self.phase_issue_enable = int(
                committed_score >= TEACHER_ISSUE_MIN_SCORE
            )

        if not old_state:
            next_state = 1
        elif response is not None and response.hit:
            next_state = int(
                not (
                    new_score == TEACHER_SCORE_MAX
                    or round_over
                )
            )
        else:
            next_state = int(not round_over)
        self.state = next_state
        self.phase_end_pulse = int(phase_end_commit)
        return self.snapshot()

    def snapshot(self) -> TeacherStepResult:
        return TeacherStepResult(
            state=self.state,
            ptr=self.ptr,
            round=self.round,
            best_offset=self.best_offset,
            best_score=self.best_score,
            prefetch_offset=self.prefetch_offset,
            prefetch_disable=self.prefetch_disable,
            phase_end_pulse=self.phase_end_pulse,
            phase_best_offset=self.phase_best_offset,
            phase_issue_enable=self.phase_issue_enable,
        )


class CandidatePath(str, Enum):
    SAME_PAGE = "same_page"
    TLB = "tlb"


class CandidateState(str, Enum):
    WAITING_TLB = "waiting_tlb"
    WAITING_REPLAY = "waiting_replay"
    READY_OUTPUT = "ready_output"


@dataclass
class _CandidateRecord:
    uid: int
    admission_cycle: int
    available_cycle: int
    candidate: CandidatePrediction
    path: CandidatePath
    state: CandidateState
    misses: int = 0
    replay_due_cycle: int | None = None
    resolved_paddr: int | None = None
    output_payload: Mapping[str, int] | None = None


@dataclass(frozen=True)
class AdmissionResult:
    admitted: bool
    uid: int | None
    reason: str
    path: CandidatePath | None = None


@dataclass(frozen=True)
class ConsumedTlbRequest:
    uid: int
    vaddr: int


@dataclass(frozen=True)
class ConsumedOutput:
    uid: int
    payload: Mapping[str, int]
    path: CandidatePath


class RequestBufferObligations:
    """Identity ledger for the inferred request buffer without assuming arbitration order."""

    def __init__(self, capacity: int = REQUEST_BUFFER_ENTRIES) -> None:
        if capacity <= 0:
            raise ReferenceModelError("request buffer capacity must be positive")
        self.capacity = capacity
        self._records: dict[int, _CandidateRecord] = {}
        self._expected_tlb: list[tuple[int, int]] = []
        self._replay_due: list[tuple[int, int]] = []
        self._last_candidate_cycle: int | None = None
        self._last_candidate_page: int | None = None
        self._next_uid = 0

    def reset(self) -> None:
        self._records.clear()
        self._expected_tlb.clear()
        self._replay_due.clear()
        self._last_candidate_cycle = None
        self._last_candidate_page = None
        self._next_uid = 0

    def _same_page_as_previous_cycle(
        self,
        candidate: CandidatePrediction,
        cycle: int,
    ) -> bool:
        return (
            self._last_candidate_cycle is not None
            and self._last_candidate_cycle + 1 == cycle
            and self._last_candidate_page == candidate.page_key
        )

    def admit(
        self,
        candidate: CandidatePrediction,
        *,
        cycle: int,
    ) -> AdmissionResult:
        """Admit a candidate at its buffer input cycle or return a silent drop."""

        cycle = _require_range("cycle", cycle, 0, 1 << 63)
        same_page_previous = self._same_page_as_previous_cycle(
            candidate, cycle
        )
        self._last_candidate_cycle = cycle
        self._last_candidate_page = candidate.page_key

        if same_page_previous:
            return AdmissionResult(False, None, "same_page_as_previous_cycle")
        if any(
            record.candidate.buffer_key == candidate.buffer_key
            for record in self._records.values()
        ):
            return AdmissionResult(False, None, "duplicate_active_identity")
        if len(self._records) >= self.capacity:
            return AdmissionResult(False, None, "buffer_full")

        uid = self._next_uid
        self._next_uid += 1
        if candidate.same_page:
            path = CandidatePath.SAME_PAGE
            state = CandidateState.READY_OUTPUT
            resolved_paddr: int | None = candidate.paddr
            payload: Mapping[str, int] | None = candidate.output_payload
            available_cycle = cycle + 2
        else:
            path = CandidatePath.TLB
            state = CandidateState.WAITING_TLB
            resolved_paddr = None
            payload = None
            available_cycle = cycle + 2
            self._expected_tlb.append((uid, candidate.vaddr))
        self._records[uid] = _CandidateRecord(
            uid=uid,
            admission_cycle=cycle,
            available_cycle=available_cycle,
            candidate=candidate,
            path=path,
            state=state,
            resolved_paddr=resolved_paddr,
            output_payload=payload,
        )
        return AdmissionResult(True, uid, "admitted", path)

    def tick(self, cycle: int) -> None:
        """Release replay requests whose independent ten-cycle interval elapsed."""

        cycle = _require_range("cycle", cycle, 0, 1 << 63)
        pending: list[tuple[int, int]] = []
        for due_cycle, uid in self._replay_due:
            if due_cycle <= cycle and uid in self._records:
                record = self._records[uid]
                record.state = CandidateState.WAITING_TLB
                record.replay_due_cycle = None
                self._expected_tlb.append((uid, record.candidate.vaddr))
            elif uid in self._records:
                pending.append((due_cycle, uid))
        self._replay_due = pending

    def expected_tlb_requests(self, cycle: int) -> list[int]:
        self.tick(cycle)
        return [vaddr for _, vaddr in self._expected_tlb]

    def consume_tlb_request(
        self,
        actual_vaddr: int,
        *,
        cycle: int,
    ) -> ConsumedTlbRequest:
        actual_vaddr = _require_bits("actual_vaddr", actual_vaddr, VADDR_WIDTH)
        self.tick(cycle)
        for index, (uid, expected_vaddr) in enumerate(self._expected_tlb):
            if expected_vaddr == actual_vaddr:
                del self._expected_tlb[index]
                return ConsumedTlbRequest(uid=uid, vaddr=actual_vaddr)
        raise ReferenceMismatch(
            "TLB request identity",
            [vaddr for _, vaddr in self._expected_tlb],
            actual_vaddr,
        )

    def resolve_tlb_response(
        self,
        uid: int,
        response: Any,
        *,
        cycle: int,
    ) -> TlbDecision:
        cycle = _require_range("cycle", cycle, 0, 1 << 63)
        if uid not in self._records:
            raise ReferenceModelError(f"unknown request-buffer uid {uid}")
        record = self._records[uid]
        if record.state != CandidateState.WAITING_TLB:
            raise ReferenceModelError(
                f"uid {uid} is {record.state.value}, not waiting for TLB"
            )
        decision = classify_tlb_response(response, prior_misses=record.misses)
        if decision.disposition is TlbDisposition.REPLAY:
            record.misses = decision.miss_count_after
            record.state = CandidateState.WAITING_REPLAY
            record.replay_due_cycle = cycle + TLB_REPLAY_DELAY
            self._replay_due.append((record.replay_due_cycle, uid))
        elif decision.disposition is TlbDisposition.KEEP:
            assert decision.paddr is not None
            record.resolved_paddr = decision.paddr
            record.output_payload = predict_output_payload(
                record.candidate.vaddr,
                decision.paddr,
                need_t=record.candidate.need_t,
                source=record.candidate.source,
            )
            record.available_cycle = cycle + 1
            record.state = CandidateState.READY_OUTPUT
        else:
            del self._records[uid]
        return decision

    def expected_outputs(self, cycle: int) -> list[Mapping[str, int]]:
        self.tick(cycle)
        return [
            dict(record.output_payload)
            for record in sorted(self._records.values(), key=lambda item: item.uid)
            if record.state is CandidateState.READY_OUTPUT
            and record.available_cycle <= cycle
            and record.output_payload is not None
        ]

    def consume_output(
        self,
        actual_payload: Mapping[str, int],
        *,
        cycle: int,
    ) -> ConsumedOutput:
        """Match one real output handshake against any ready identity.

        The current design has no confirmed arbitration-order contract, so this
        checks exact identity and multiplicity without imposing FIFO order.
        """

        cycle = _require_range("cycle", cycle, 0, 1 << 63)
        self.tick(cycle)
        if not isinstance(actual_payload, Mapping):
            raise ReferenceModelError("actual output payload must be a mapping")
        supplied = set(actual_payload)
        if supplied != set(OUTPUT_PAYLOAD_NAMES):
            raise ReferenceMismatch(
                "output payload key set",
                sorted(OUTPUT_PAYLOAD_NAMES),
                sorted(supplied),
            )
        normalized = {
            name: _require_bits(name, actual_payload[name], width)
            for name, width in (
                ("io_req_bits_tag", OUTPUT_TAG_WIDTH),
                ("io_req_bits_set", OUTPUT_SET_WIDTH),
                ("io_req_bits_vaddr", OUTPUT_VADDR_WIDTH),
                ("io_req_bits_needT", 1),
                ("io_req_bits_source", OUTPUT_SOURCE_WIDTH),
                ("io_req_bits_cdpPfDepth", OUTPUT_DEPTH_WIDTH),
            )
        }
        ready_records = [
            record
            for record in sorted(self._records.values(), key=lambda item: item.uid)
            if record.state is CandidateState.READY_OUTPUT
            and record.available_cycle <= cycle
            and record.output_payload is not None
        ]
        for record in ready_records:
            assert record.output_payload is not None
            if dict(record.output_payload) == normalized:
                del self._records[record.uid]
                return ConsumedOutput(
                    uid=record.uid,
                    payload=MappingProxyType(normalized),
                    path=record.path,
                )
        raise ReferenceMismatch(
            "output payload identity",
            [dict(record.output_payload or {}) for record in ready_records],
            normalized,
        )

    def outstanding(self, cycle: int) -> list[dict[str, Any]]:
        self.tick(cycle)
        return [
            {
                "uid": record.uid,
                "state": record.state.value,
                "path": record.path.value,
                "payload": (
                    dict(record.output_payload)
                    if record.output_payload is not None
                    else None
                ),
                "vaddr": record.candidate.vaddr,
            }
            for record in sorted(self._records.values(), key=lambda item: item.uid)
        ]


@dataclass(frozen=True)
class TrainingObservation:
    accepted: bool
    candidate: CandidatePrediction | None
    issue: IssueDecision | None
    admission: AdmissionResult | None


@dataclass(frozen=True)
class OracleSummary:
    epoch: int
    cycle: int
    accepted_trainings: int
    observed_acceptances: int
    outstanding_candidates: int
    outstanding_tlb_requests: int
    delay_entries: int
    teacher_state: int


class IndependentPrefetchOracle:
    """Integrated event oracle using only specification inputs for expectations."""

    def __init__(self) -> None:
        self.epoch = 0
        self.cycle = 0
        self._accepted: list[tuple[int, TrainingIdentity]] = []
        self._observed_acceptances: list[tuple[int, int, TrainingIdentity]] = []
        self._observations: list[tuple[int, TrainingObservation]] = []
        self.delay = DelayFeedbackQueue()
        self.recent = RecentRequestTableModel()
        self.teacher = TeacherPhaseModel()
        self.buffer = RequestBufferObligations()

    def reset(self, *, epoch: int = 0) -> None:
        self.epoch = _require_range("epoch", epoch, 0, 1 << 31)
        self.cycle = 0
        self._accepted.clear()
        self._observed_acceptances.clear()
        self._observations.clear()
        self.delay.reset()
        self.recent.reset()
        self.teacher.reset()
        self.buffer.reset()

    def record_observed_acceptance(
        self,
        request: Any,
        *,
        epoch: int,
        cycle: int,
    ) -> TrainingIdentity:
        """Record a real handshake for count reconciliation without inventing outputs."""

        identity = normalize_training_request(request)
        epoch = _require_range("epoch", epoch, 0, 1 << 31)
        cycle = _require_range("cycle", cycle, 0, 1 << 63)
        self._observed_acceptances.append((epoch, cycle, identity))
        return identity

    def observe_training_edge(
        self,
        request: Any,
        *,
        ready: int,
        cycle: int,
        issue_offset: int,
        selected_enable: int = 0,
        teacher_disabled: int = 0,
        enable: int = 1,
        feedback_degree: int = 2,
        issue_gate_conf: int = 0,
        delay_latency: int = 10,
    ) -> TrainingObservation:
        """Compute all candidate obligations for one training offer edge."""

        identity = normalize_training_request(request)
        ready = _require_flag("ready", ready)
        cycle = _require_range("cycle", cycle, 0, 1 << 63)
        self.cycle = max(self.cycle, cycle)
        if not ready:
            observation = TrainingObservation(False, None, None, None)
            self._observations.append((cycle, observation))
            return observation

        candidate = predict_candidate(
            identity.tag,
            identity.set_index,
            identity.vaddr,
            issue_offset,
            need_t=identity.need_t,
            source=identity.source,
        )
        issue = evaluate_issue_gate(
            train_fire=1,
            enable=enable,
            selected_enable=selected_enable,
            teacher_disabled=teacher_disabled,
            issue_gate_conf=issue_gate_conf,
            feedback_degree=feedback_degree,
        )
        self._accepted.append((cycle, identity))
        self.delay.enqueue(identity.vaddr, delay_latency)
        admission = None
        if issue.allowed:
            admission = self.buffer.admit(candidate, cycle=cycle + 1)
        observation = TrainingObservation(True, candidate, issue, admission)
        self._observations.append((cycle, observation))
        return observation

    def advance_delay_cycle(
        self,
        *,
        output_ready: int = 0,
    ) -> DelayStepResult:
        """Advance only the delay FIFO by one edge."""

        result = self.delay.step(output_ready=output_ready)
        self.cycle += 1
        return result

    def observe_tlb_request(
        self,
        actual_vaddr: int,
        *,
        cycle: int,
    ) -> ConsumedTlbRequest:
        self.cycle = max(self.cycle, cycle)
        return self.buffer.consume_tlb_request(actual_vaddr, cycle=cycle)

    def resolve_tlb_response(
        self,
        uid: int,
        response: Any,
        *,
        cycle: int,
    ) -> TlbDecision:
        self.cycle = max(self.cycle, cycle)
        return self.buffer.resolve_tlb_response(uid, response, cycle=cycle)

    def observe_output(
        self,
        actual_payload: Mapping[str, int],
        *,
        cycle: int,
    ) -> ConsumedOutput:
        self.cycle = max(self.cycle, cycle)
        return self.buffer.consume_output(actual_payload, cycle=cycle)

    def summary(self, *, cycle: int | None = None) -> OracleSummary:
        observed_cycle = self.cycle if cycle is None else cycle
        observed_cycle = _require_range(
            "cycle", observed_cycle, 0, 1 << 63
        )
        outstanding = self.buffer.outstanding(observed_cycle)
        return OracleSummary(
            epoch=self.epoch,
            cycle=observed_cycle,
            accepted_trainings=len(self._accepted),
            observed_acceptances=len(self._observed_acceptances),
            outstanding_candidates=len(outstanding),
            outstanding_tlb_requests=len(
                self.buffer.expected_tlb_requests(observed_cycle)
            ),
            delay_entries=self.delay.depth,
            teacher_state=self.teacher.state,
        )


@dataclass(frozen=True)
class KnownModelSample:
    """Fixed positive/negative sample reserved for the later model self-test stage."""

    sample_id: str
    subject: str
    inputs: Mapping[str, Any]
    expected: Any
    wrong_rule: str
    wrong_result: Any


def _sample(
    sample_id: str,
    subject: str,
    inputs: Mapping[str, Any],
    expected: Any,
    wrong_rule: str,
    wrong_result: Any,
) -> KnownModelSample:
    return KnownModelSample(
        sample_id=sample_id,
        subject=subject,
        inputs=MappingProxyType(dict(inputs)),
        expected=expected,
        wrong_rule=wrong_rule,
        wrong_result=wrong_result,
    )


def known_model_samples() -> tuple[KnownModelSample, ...]:
    """Return discriminating samples for the subsequent model self-check stage."""

    return (
        _sample(
            "MODEL-ADDR-POSITIVE",
            "candidate",
            {
                "tag": 0x12345678,
                "set_index": 0x155,
                "need_t": 1,
                "source": 0xA5,
                "vaddr": 0x123456,
                "issue_offset": 2,
            },
            {
                "vaddr": 0x48D1600,
                "paddr": 0x1234567855C0,
                "same_page": True,
                "payload": {
                    "io_req_bits_tag": 0x12345678,
                    "io_req_bits_set": 0x157,
                    "io_req_bits_vaddr": 0x123458,
                    "io_req_bits_needT": 1,
                    "io_req_bits_source": 0xA5,
                    "io_req_bits_cdpPfDepth": 0,
                },
            },
            "unsigned positive offset",
            {"vaddr": 0x48D1580, "paddr": 0x123456785540},
        ),
        _sample(
            "MODEL-ADDR-NEGATIVE-WRAP",
            "candidate",
            {
                "tag": 0x12345678,
                "set_index": 0,
                "need_t": 0,
                "source": 0,
                "vaddr": 0x123400,
                "issue_offset": 0x3FF,
            },
            {
                "vaddr": 0x48CFFC0,
                "paddr": 0x12345677FFC0,
                "same_page": False,
                "payload_vaddr": 0x1233FF,
                "payload_tag": 0x12345677,
                "payload_set": 0x3FF,
            },
            "zero-extend offset",
            {"vaddr": 0x48DFFC0, "paddr": 0x12345678FFC0},
        ),
        _sample(
            "MODEL-ADDR-CROSS-PAGE",
            "candidate",
            {
                "tag": 1,
                "set_index": 0x3FF,
                "need_t": 1,
                "source": 1,
                "vaddr": 0x12343F,
                "issue_offset": 2,
            },
            {
                "vaddr": 0x48D1040,
                "paddr": 0x20040,
                "same_page": False,
                "payload_tag": 2,
                "payload_set": 1,
                "payload_vaddr": 0x123441,
            },
            "ignore 4 KiB page crossing",
            {"same_page": True},
        ),
        _sample(
            "MODEL-ISSUE-GATE",
            "issue_gate",
            {
                "conf_13": {"enable": 1, "selected_enable": 0, "teacher_disabled": 0, "feedback_degree": 2},
                "conf_14": {"enable": 1, "selected_enable": 0, "teacher_disabled": 0, "feedback_degree": 2},
                "degree_zero": {"enable": 1, "selected_enable": 1, "teacher_disabled": 1, "feedback_degree": 0},
            },
            {
                "conf_13": True,
                "conf_14": False,
                "degree_zero": False,
            },
            "block only 15 or ignore feedback degree",
            {"conf_13": False, "conf_14": True, "degree_zero": True},
        ),
        _sample(
            "MODEL-DELAY-ZERO",
            "delay_queue",
            {"configured_latency": 0, "address": 0x12345},
            {"effective_latency": 300, "capacity": 16},
            "treat zero as immediate",
            {"effective_latency": 0},
        ),
        _sample(
            "MODEL-RECENT-KEY",
            "recent_table",
            {"address": 0x48D0000},
            {"set_index": 0x34, "tag": 0x234},
            "use raw low 8 address bits as set",
            {"set_index": 0x00, "tag": 0x234},
        ),
        _sample(
            "MODEL-RECENT-DIRECTION",
            "recent_table",
            {
                "written_address": 0x48D0000,
                "query_base": 0x48D0040,
                "test_offset": 1,
            },
            {"hit": True, "probe_key": {"set_index": 0x34, "tag": 0x234}},
            "query with base plus offset",
            {"hit": False},
        ),
        _sample(
            "MODEL-TEACHER-STRICT-TIE",
            "teacher_phase",
            {"hit_ptrs": (0, 1)},
            {"best_offset": TEACHER_OFFSETS[0], "best_score": 1},
            "replace on equal score",
            {"best_offset": TEACHER_OFFSETS[1], "best_score": 1},
        ),
        _sample(
            "MODEL-TEACHER-SATURATION",
            "teacher_phase",
            {"hit_ptr": 0, "hit_count": 31},
            {
                "phase_end_pulse": 1,
                "phase_best_offset": TEACHER_OFFSETS[0],
                "phase_issue_enable": 1,
                "state_after": 0,
            },
            "never terminate at score 31",
            {"phase_end_pulse": 0, "state_after": 1},
        ),
        _sample(
            "MODEL-STUDENT-FILTER-COLLISION",
            "student_filter",
            {"address_a": 0x9000, "address_b": 0x41000},
            {
                "coordinate_a": {"set_index": 1, "bit_index": 0},
                "coordinate_b": {"set_index": 1, "bit_index": 0},
            },
            "use raw address bits instead of XOR-folding high chunks",
            {
                "coordinate_a": {"set_index": 9, "bit_index": 0},
                "coordinate_b": {"set_index": 1, "bit_index": 0},
            },
        ),
        _sample(
            "MODEL-STUDENT-RANK-TIE",
            "student_ranking",
            {
                "slot0": {"offset": 0x3FC, "coverage": 2, "confidence": 1},
                "slot1": {"offset": 0x3FC, "coverage": 2, "confidence": 1},
                "slot3": {"offset": 4, "coverage": 1, "confidence": 3},
            },
            {"selected_slot": 1},
            "prefer lower slot on exact tie",
            {"selected_slot": 0},
        ),
        _sample(
            "MODEL-STUDENT-VICTIM-TIE",
            "student_victim",
            {
                "slot0": {"offset": 0x3FC, "confidence": 1, "previous_coverage": 0},
                "slot1": {"offset": 0x3FC, "confidence": 1, "previous_coverage": 0},
                "slot2": {"offset": 4, "confidence": 1, "previous_coverage": 0},
                "slot3": {"offset": 8, "confidence": 2, "previous_coverage": 0},
            },
            {"victim_slot": 3},
            "treat two-bit confidence as unsigned",
            {"victim_slot": 0},
        ),
        _sample(
            "MODEL-TLB-FILTER",
            "tlb_filter",
            {
                "pbmt_1": {"paddr": 0x12340, "pbmt": 1, "miss": 0},
                "pbmt_3": {"paddr": 0x12340, "pbmt": 3, "miss": 0},
                "first_miss": {"paddr": 0, "pbmt": 0, "miss": 1},
                "second_miss": {"paddr": 0, "pbmt": 0, "miss": 1},
            },
            {
                "pbmt_1": "drop",
                "pbmt_3": "keep",
                "first_miss": "replay",
                "second_miss": "drop",
            },
            "filter PBMT=3 or replay every miss",
            {
                "pbmt_1": "keep",
                "pbmt_3": "drop",
                "first_miss": "replay",
                "second_miss": "replay",
            },
        ),
        _sample(
            "MODEL-OUTPUT-DEPTH",
            "output_payload",
            {"feedback_degree_values": (0, 1, 2, 3)},
            {"cdpPfDepth_for_nonzero_candidates": 0},
            "copy feedback degree into cdpPfDepth",
            {"cdpPfDepth_for_nonzero_candidates": 3},
        ),
    )


__all__ = [
    "AdmissionResult",
    "CandidatePath",
    "CandidatePrediction",
    "CandidateState",
    "ConsumedOutput",
    "ConsumedTlbRequest",
    "DELAY_DEFAULT_LATENCY",
    "DELAY_ENTRIES",
    "DelayFeedbackQueue",
    "DelayStepResult",
    "IndependentPrefetchOracle",
    "IssueDecision",
    "KnownModelSample",
    "LINE_BYTES",
    "OFFSET_WIDTH",
    "OracleSummary",
    "OUTPUT_PAYLOAD_NAMES",
    "PADDR_WIDTH",
    "RECENT_ADDRESS_BITS",
    "RECENT_ENTRIES",
    "RECENT_TAG_WIDTH",
    "RESET_SCAN_CYCLES",
    "RecentKey",
    "RecentRead",
    "RecentRequestTableModel",
    "RecentResponse",
    "ReferenceMismatch",
    "ReferenceModelError",
    "RequestBufferObligations",
    "StudentFilterCoordinate",
    "StudentPoolEntry",
    "TEACHER_CANDIDATE_COUNT",
    "TEACHER_MAX_ROUNDS",
    "TEACHER_OFFSETS",
    "TEACHER_SCORE_MAX",
    "TLB_REPLAY_DELAY",
    "TeacherPhaseModel",
    "TeacherResponse",
    "TeacherStepResult",
    "TlbDecision",
    "TlbDisposition",
    "TlbResponse",
    "TrainingIdentity",
    "TrainingObservation",
    "VADDR_WIDTH",
    "classify_tlb_response",
    "evaluate_issue_gate",
    "known_model_samples",
    "mask_for",
    "next_issue_gate_conf",
    "normalize_tlb_response",
    "normalize_training_request",
    "predict_candidate",
    "predict_candidate_for_request",
    "predict_output_payload",
    "recent_key_from_26bit",
    "recent_probe_key",
    "recent_write_key",
    "select_student_entry",
    "select_victim_slot",
    "sign_extend",
    "student_filter_coordinate",
    "student_prediction_address",
    "wrap_bits",
]
