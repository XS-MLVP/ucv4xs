"""Immutable transaction records for the UnalignQueue verification environment.

The environment defines its own transaction boundary on top of the physical
DUT ports mapped in `env/bundle.py`.  Expected values in this module come from
the input history and the public design contract in
`docs/spec/design/UnalignQueue.md` / `docs/spec/verification/UnalignQueue.md`;
they are never copied from live DUT internals or from the RTL implementation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

SQ_VALUE_MASK = 0x3F
PADDR_BITS = 48
PAGE_OFFSET_BITS = 12
PAGE_MASK = (1 << (PADDR_BITS - PAGE_OFFSET_BITS)) - 1
PADDR_MASK = (1 << PADDR_BITS) - 1


def _require_int(name: str, value) -> int:
    """Reject bool/float/str instead of silently coercing or truncating."""

    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(
            f"{name} must be an int, got {type(value).__name__}: {value!r}"
        )
    return value


class IllegalStimulusError(AssertionError):
    """Stimulus outside the documented legal input domain."""


class EnvTimeoutError(AssertionError):
    """A bounded contract wait expired (never silently cleared by finish)."""


@dataclass(frozen=True, slots=True, order=True)
class SqPtr:
    """Full program-order SQ pointer identity (first_flag, second_flag, value).

    All three fields are required and validated at construction; missing fields
    raise TypeError and no field is silently defaulted to zero.
    """

    first_flag: int
    second_flag: int
    value: int

    def __post_init__(self) -> None:
        first_flag = _require_int("first_flag", self.first_flag)
        second_flag = _require_int("second_flag", self.second_flag)
        value = _require_int("value", self.value)
        if first_flag not in (0, 1):
            raise ValueError(f"first_flag must be 0/1, got {self.first_flag!r}")
        if second_flag not in (0, 1):
            raise ValueError(f"second_flag must be 0/1, got {self.second_flag!r}")
        if not 0 <= value <= SQ_VALUE_MASK:
            raise ValueError(f"value must fit 6 bits, got {self.value!r}")

    @property
    def code(self) -> int:
        """8-bit identity code in the four-quarter SQ ring."""

        return (int(self.first_flag) << 7) | (int(self.second_flag) << 6) | int(self.value)

    def is_not_before(self, cutoff: "SqPtr") -> bool:
        """Whether this pointer is at/after cutoff in the half-ring age domain.

        The design contract (`docs/spec/design/UnalignQueue.md` section 4)
        defines `SqPtr.needFlush` with `isNotBefore`: equal cutoff also cancels.
        Independent formulation: distance forward from cutoff modulo 256 is
        inside the unambiguous half ring [0, 128).
        """

        return ((self.code - cutoff.code) & 0xFF) < 128

    def next(self) -> "SqPtr":
        code = (self.code + 1) & 0xFF
        return SqPtr((code >> 7) & 1, (code >> 6) & 1, code & SQ_VALUE_MASK)

    def as_dict(self) -> dict[str, int]:
        return {
            "first_flag": int(self.first_flag),
            "second_flag": int(self.second_flag),
            "value": int(self.value),
        }


ZERO_SQ = SqPtr(0, 0, 0)


def page_of(paddr: int) -> int:
    """Return the stored 36-bit page number paddr[47:12] of an input address."""

    return (int(paddr) >> PAGE_OFFSET_BITS) & PAGE_MASK


def output_paddr(paddr: int) -> int:
    """Return the contracted valid output paddr: {input[47:12], 12'b0}."""

    return page_of(paddr) << PAGE_OFFSET_BITS


@dataclass(frozen=True, slots=True)
class LaneSample:
    """One fromStaS1 lane's driven fields plus the producer's logical UID."""

    valid: int = 0
    sq: SqPtr = ZERO_SQ
    paddr: int = 0
    uid: Optional[int] = None

    def __post_init__(self) -> None:
        valid = _require_int("lane valid", self.valid)
        if valid not in (0, 1):
            raise ValueError(f"lane valid must be 0/1, got {self.valid!r}")
        if not isinstance(self.sq, SqPtr):
            raise TypeError(
                f"lane sq must be SqPtr, got {type(self.sq).__name__}"
            )
        paddr = _require_int("lane paddr", self.paddr)
        if not 0 <= paddr <= PADDR_MASK:
            raise ValueError(f"lane paddr must fit 48 bits, got {self.paddr!r}")
        if self.uid is not None:
            uid = _require_int("lane uid", self.uid)
            if uid < 0:
                raise ValueError(f"lane uid must be non-negative, got {self.uid!r}")
        if valid == 1 and self.uid is None:
            raise ValueError("an enabled lane requires a producer UID")
        if valid == 0 and self.uid is not None:
            raise ValueError("a disabled lane must not carry a producer UID")


IDLE_LANE = LaneSample()


@dataclass(frozen=True, slots=True)
class InputState:
    """Contract-level input state driven atomically for one or more cycles."""

    reset: int = 0
    redirect_valid: int = 0
    redirect_sq: SqPtr = ZERO_SQ
    lane0: LaneSample = IDLE_LANE
    lane1: LaneSample = IDLE_LANE
    addr_ready_ptr: SqPtr = ZERO_SQ
    deq_ready: int = 0

    def __post_init__(self) -> None:
        if _require_int("reset", self.reset) not in (0, 1):
            raise ValueError("reset must be 0/1")
        if _require_int("redirect_valid", self.redirect_valid) not in (0, 1):
            raise ValueError("redirect_valid must be 0/1")
        if _require_int("deq_ready", self.deq_ready) not in (0, 1):
            raise ValueError("deq_ready must be 0/1")
        if not isinstance(self.redirect_sq, SqPtr):
            raise TypeError(
                f"redirect_sq must be SqPtr, got {type(self.redirect_sq).__name__}"
            )
        if not isinstance(self.addr_ready_ptr, SqPtr):
            raise TypeError(
                "addr_ready_ptr must be SqPtr, "
                f"got {type(self.addr_ready_ptr).__name__}"
            )
        if not isinstance(self.lane0, LaneSample):
            raise TypeError(
                f"lane0 must be LaneSample, got {type(self.lane0).__name__}"
            )
        if not isinstance(self.lane1, LaneSample):
            raise TypeError(
                f"lane1 must be LaneSample, got {type(self.lane1).__name__}"
            )

    def with_lane(self, index: int, lane: LaneSample) -> "InputState":
        if not isinstance(lane, LaneSample):
            raise TypeError(
                f"lane must be LaneSample, got {type(lane).__name__}"
            )
        index = _require_int("lane index", index)
        if index == 0:
            return InputState(
                reset=self.reset,
                redirect_valid=self.redirect_valid,
                redirect_sq=self.redirect_sq,
                lane0=lane,
                lane1=self.lane1,
                addr_ready_ptr=self.addr_ready_ptr,
                deq_ready=self.deq_ready,
            )
        if index == 1:
            return InputState(
                reset=self.reset,
                redirect_valid=self.redirect_valid,
                redirect_sq=self.redirect_sq,
                lane0=self.lane0,
                lane1=lane,
                addr_ready_ptr=self.addr_ready_ptr,
                deq_ready=self.deq_ready,
            )
        raise ValueError(f"lane index must be 0 or 1, got {index!r}")


@dataclass(frozen=True, slots=True)
class CycleSnapshot:
    """One immutable pre-rising-edge (DriveStable) snapshot of every channel."""

    tick: int
    reset: int
    redirect_valid: int
    redirect_sq: SqPtr
    lane0: LaneSample
    lane1: LaneSample
    addr_ready_ptr: SqPtr
    deq_ready: int
    fromStaS1_0_ready: int
    fromStaS1_1_ready: int
    toDeqModule_valid: int
    toDeqModule_paddr: int
    toDeqModule_sq: SqPtr
    forwardValid_0: int
    forwardValid_1: int
    forwardEntries_0_paddr: int
    forwardEntries_0_sq: SqPtr
    forwardEntries_1_paddr: int
    forwardEntries_1_sq: SqPtr
    seq: int = 0
    committed_prefix: Optional[int] = None


@dataclass(frozen=True, slots=True)
class ExpectedOutputs:
    """Independent expected outputs derived from input history and public rules."""

    fromStaS1_0_ready: int
    fromStaS1_1_ready: int
    toDeqModule_valid: int
    toDeqModule_paddr: Optional[int]
    toDeqModule_sq: Optional[SqPtr]
    forwardValid_0: int
    forwardValid_1: int
    forwardEntries_0_paddr: Optional[int]
    forwardEntries_0_sq: Optional[SqPtr]
    forwardEntries_1_paddr: Optional[int]
    forwardEntries_1_sq: Optional[SqPtr]


@dataclass(frozen=True, slots=True)
class ActiveEntry:
    """One accepted UID currently held in a physical slot."""

    uid: int
    seq: int
    slot: int
    sq: SqPtr
    page: int
    input_paddr: int
    accepted_cycle: int


@dataclass(frozen=True, slots=True)
class ConsumeRecord:
    """One actual head consumption observed on the contract rising edge.

    This is the first-response record returned by `env.wait_consume()`.
    `observed_paddr` / `observed_sq` are the raw fields sampled from the DUT
    at that first valid&&ready head edge; `paddr` / `sq` are the contracted
    expected values derived from input history.  Tests compare the observed
    fields at the contract edge instead of polling until they match.
    """

    cycle: int
    uid: int
    slot: int
    sq: SqPtr
    paddr: int
    input_paddr: int
    observed_paddr: int
    observed_sq: SqPtr


@dataclass(frozen=True, slots=True)
class AcceptRecord:
    uid: int
    cycle: int
    lane: int
    slot: int
    sq: SqPtr
    page: int
    input_paddr: int
    prev_slot_fate: Optional[str] = None
    prev_slot_page: Optional[int] = None


@dataclass(frozen=True, slots=True)
class CancelRecord:
    uid: int
    cycle: int
    slot: int
    sq: SqPtr


@dataclass(frozen=True, slots=True)
class RedirectRecord:
    cycle: int
    cutoff: SqPtr
    cancel_uids: tuple[int, ...]
    consumed_uids: tuple[int, ...]
    ready0: int
    ready1: int


@dataclass(frozen=True, slots=True)
class ResetRecord:
    cycle: int
    aborted_uids: tuple[int, ...]
    occupancy_before: int


@dataclass(frozen=True, slots=True)
class CycleEvents:
    """Ledger events settled on one rising edge."""

    cycle: int
    occupancy_before: int
    occupancy_after: int
    accepted: tuple[AcceptRecord, ...] = ()
    consumed: tuple[ConsumeRecord, ...] = ()
    cancelled: tuple[CancelRecord, ...] = ()
    reset_aborted: tuple[int, ...] = ()
    redirect: Optional[RedirectRecord] = None
    reset: Optional[ResetRecord] = None
    rejected_lanes: tuple[tuple[int, int], ...] = ()
    snapshot_seq: int = 0


@dataclass(frozen=True, slots=True)
class OfferOutcome:
    uid: int
    lane: int
    accepted: bool
    accepted_cycle: Optional[int]
    sq: SqPtr
    paddr: int


@dataclass(frozen=True, slots=True)
class AttemptOutcome:
    uid: int
    lane: int
    accepted: bool
    accepted_cycle: Optional[int]
    cycles: int


@dataclass(frozen=True, slots=True)
class DualAttemptOutcome:
    lane0: AttemptOutcome
    lane1: AttemptOutcome


@dataclass(frozen=True, slots=True)
class RedirectOutcome:
    cycle: int
    cutoff: SqPtr
    cancel_uids: tuple[int, ...]
    consumed_uids: tuple[int, ...]
    cancel_count: int


@dataclass(frozen=True, slots=True)
class ResetOutcome:
    cycle: int
    aborted_uids: tuple[int, ...]
    occupancy_before: int


@dataclass(frozen=True, slots=True)
class FinishSummary:
    cycles: int
    observe_cycles: int
    accepted: int
    consumed: int
    cancelled: int
    reset_aborted: int
    pending_cancel_uids: tuple[int, ...]
    active_uids: tuple[int, ...]
    total_cycles: int


@dataclass(frozen=True, slots=True)
class OfferRecord:
    """Per-UID ledger view for reporting and completion checks."""

    uid: int
    status: str
    lane: Optional[int]
    sq: Optional[SqPtr]
    page: Optional[int]
    input_paddr: Optional[int]
    slot: Optional[int]
    offered_cycle: Optional[int]
    accepted_cycle: Optional[int]
    settled_cycle: Optional[int]
    cancel_witnessed: bool
