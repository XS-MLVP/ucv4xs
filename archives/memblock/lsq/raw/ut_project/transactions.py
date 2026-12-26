"""Immutable input transactions for the LoadQueueRAW unit test.

The dataclasses encode the exported payload fields and their widths.  They
reject out-of-range values at construction so tests cannot silently drive
truncated or negative fields.  `to_bundle_mapping()` returns the exact shape
expected by the per-channel input bundles in `env.bundle`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


def _check_bits(name: str, value: int, width: int) -> int:
    if type(value) is not int:
        raise TypeError(f"{name} must be int, got {type(value).__name__}")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value} out of range for {width}-bit field")
    return value


def _check_flag(name: str, value: int) -> int:
    if type(value) is not int or value not in (0, 1):
        raise ValueError(f"{name} must be 0 or 1, got {value!r}")
    return value


@dataclass(frozen=True)
class RobIdx:
    flag: int
    value: int
    isFormer: int

    def __post_init__(self) -> None:
        _check_flag("robIdx.flag", self.flag)
        _check_bits("robIdx.value", self.value, 8)
        _check_flag("robIdx.isFormer", self.isFormer)

    def to_mapping(self) -> dict[str, int]:
        return {"flag": self.flag, "value": self.value, "isFormer": self.isFormer}


@dataclass(frozen=True)
class FtqPtr:
    flag: int
    value: int

    def __post_init__(self) -> None:
        _check_flag("ftqPtr.flag", self.flag)
        _check_bits("ftqPtr.value", self.value, 6)

    def to_mapping(self) -> dict[str, int]:
        return {"flag": self.flag, "value": self.value}


@dataclass(frozen=True)
class SqPtr:
    first_flag: int
    second_flag: int
    value: int

    def __post_init__(self) -> None:
        _check_flag("sqPtr.first_flag", self.first_flag)
        _check_flag("sqPtr.second_flag", self.second_flag)
        _check_bits("sqPtr.value", self.value, 6)

    def to_mapping(self) -> dict[str, int]:
        return {
            "first_flag": self.first_flag,
            "second_flag": self.second_flag,
            "value": self.value,
        }


@dataclass(frozen=True)
class QueryRequest:
    rob_idx: RobIdx
    paddr: int
    sq_idx: SqPtr
    data_valid: int
    mask: int
    is_rvc: int
    ftq_ptr: FtqPtr
    ftq_offset: int
    revoke_last_cycle: int = 0
    revoke_last_last_cycle: int = 0

    def __post_init__(self) -> None:
        _check_bits("query.paddr", self.paddr, 48)
        _check_flag("query.data_valid", self.data_valid)
        _check_bits("query.mask", self.mask, 16)
        _check_flag("query.is_rvc", self.is_rvc)
        _check_bits("query.ftq_offset", self.ftq_offset, 5)
        _check_flag("query.revoke_last_cycle", self.revoke_last_cycle)
        _check_flag("query.revoke_last_last_cycle", self.revoke_last_last_cycle)

    def to_bundle_mapping(self) -> dict[str, Any]:
        return {
            "req_valid": 0,  # handshake driver owns the valid assertion
            "req_bits": {
                "robIdx": self.rob_idx.to_mapping(),
                "paddr": self.paddr,
                "sqIdx": self.sq_idx.to_mapping(),
                "dataValid": self.data_valid,
                "mask": self.mask,
                "isRVC": self.is_rvc,
                "ftqPtr": self.ftq_ptr.to_mapping(),
                "ftqOffset": self.ftq_offset,
            },
            "revokeLastCycle": self.revoke_last_cycle,
            "revokeLastLastCycle": self.revoke_last_last_cycle,
        }


@dataclass(frozen=True)
class StoreRequest:
    rob_idx: RobIdx
    ftq_ptr: FtqPtr
    ftq_offset: int
    is_rvc: int
    tlb_miss: int
    paddr: int
    mask: int
    wlineflag: int

    def __post_init__(self) -> None:
        _check_bits("store.ftq_offset", self.ftq_offset, 5)
        _check_flag("store.is_rvc", self.is_rvc)
        _check_flag("store.tlb_miss", self.tlb_miss)
        _check_bits("store.paddr", self.paddr, 48)
        _check_bits("store.mask", self.mask, 16)
        _check_flag("store.wlineflag", self.wlineflag)

    def to_bundle_mapping(self) -> dict[str, Any]:
        return {
            "valid": 1,
            "bits": {
                "uop": {
                    "robIdx": self.rob_idx.to_mapping(),
                    "ftqPtr": self.ftq_ptr.to_mapping(),
                    "ftqOffset": self.ftq_offset,
                    "isRVC": self.is_rvc,
                },
                "tlbMiss": self.tlb_miss,
                "paddr": self.paddr,
                "mask": self.mask,
                "wlineflag": self.wlineflag,
            },
        }


@dataclass(frozen=True)
class RedirectRequest:
    level: int
    rob_idx: RobIdx

    def __post_init__(self) -> None:
        _check_flag("redirect.level", self.level)

    def to_bundle_mapping(self) -> dict[str, Any]:
        return {
            "valid": 1,
            "bits": {"level": self.level, "robIdx": self.rob_idx.to_mapping()},
        }


@dataclass(frozen=True)
class ResetResult:
    """Result of a reset pulse plus warmup observation."""

    reset_cycles: int
    warmup_cycles: int
    deassert_tick: int
    tick: int


@dataclass(frozen=True)
class QueryOfferResult:
    """Distinguish offering a query from its handshake acceptance.

    `offered_tick` is the environment tick when the driver started offering the
    payload; `accepted_tick` is the rising edge at which the captured snapshot
    showed `req_valid == 1` and `req_ready == 1`.  The two ticks are different
    events and must not be conflated.
    """

    lane: int
    request: QueryRequest
    offered: bool
    offered_tick: int
    accepted: bool
    accepted_tick: int | None
    wait_cycles: int | None
    acceptance_snapshot_tick: int | None


@dataclass(frozen=True)
class QueryRevokePulse:
    """A legal single-cycle revoke sideband pulse for one query lane.

    The pulse is a distinct input transaction from a new query offer: it drives
    `req_valid=0` and only asserts the lane's 1-cycle / 2-cycle history revoke
    bits.  Producers may only target a real accept in the matching history
    window; the test is responsible for building that legal history first.
    """

    revoke_last_cycle: int = 0
    revoke_last_last_cycle: int = 0

    def __post_init__(self) -> None:
        _check_flag("revoke.revoke_last_cycle", self.revoke_last_cycle)
        _check_flag("revoke.revoke_last_last_cycle", self.revoke_last_last_cycle)
        if not (self.revoke_last_cycle or self.revoke_last_last_cycle):
            raise ValueError("a revoke pulse must assert at least one revoke bit")


@dataclass(frozen=True)
class RevokeEmissionResult:
    """One captured rising edge carrying a query-lane revoke pulse."""

    lane: int
    request: QueryRevokePulse
    emitted_tick: int


@dataclass(frozen=True)
class StoreEmissionResult:
    """One Valid-only store event sampled on a rising edge."""

    port: int
    request: StoreRequest
    emitted_tick: int


@dataclass(frozen=True)
class RedirectEmissionResult:
    """One Valid-only redirect event sampled on a rising edge."""

    request: RedirectRequest
    emitted_tick: int


@dataclass(frozen=True)
class SqPtrUpdateResult:
    """Persistent stAddrReadySqPtr value applied before a rising edge."""

    value: SqPtr
    emitted_tick: int


@dataclass(frozen=True)
class CompletionStatus:
    """Result of finish(): bounded tail observation plus obligation ledger."""

    tick: int
    timeout_cycles: int
    observe_cycles: int
    history: int
    cycles: int
    observed_rollbacks: int
    checked_rollbacks: int
    observed_mdp_train: int
    checked_mdp_train: int
    scoreboard: Any
    settled: bool = True


def minimal_sq_ptr() -> SqPtr:
    """Pointer value for an empty SQ in the minimal API transaction."""

    return SqPtr(0, 0, 0)


def minimal_query(
    *,
    rob_idx: RobIdx = RobIdx(0, 5, 0),
    paddr: int = 0x1000,
    sq_idx: SqPtr = SqPtr(0, 0, 3),
    data_valid: int = 1,
    mask: int = 0x000F,
    is_rvc: int = 0,
    ftq_ptr: FtqPtr = FtqPtr(0, 1),
    ftq_offset: int = 2,
    revoke_last_cycle: int = 0,
    revoke_last_last_cycle: int = 0,
) -> QueryRequest:
    """Candidate minimal legal query for basic API tests.

    The fields satisfy the inferred legal domain in
    docs/spec/verification/LoadQueueRAW.md: sqIdx after the empty SQ pointer,
    dataValid=1, non-zero partial address and mask.  No independent producer
    contract was supplied, so this is an inferred candidate, not a confirmed
    upstream encoding.
    """

    return QueryRequest(
        rob_idx=rob_idx,
        paddr=paddr,
        sq_idx=sq_idx,
        data_valid=data_valid,
        mask=mask,
        is_rvc=is_rvc,
        ftq_ptr=ftq_ptr,
        ftq_offset=ftq_offset,
        revoke_last_cycle=revoke_last_cycle,
        revoke_last_last_cycle=revoke_last_last_cycle,
    )


def minimal_store(
    *,
    rob_idx: RobIdx = RobIdx(0, 1, 0),
    ftq_ptr: FtqPtr = FtqPtr(0, 2),
    ftq_offset: int = 3,
    is_rvc: int = 1,
    tlb_miss: int = 0,
    paddr: int = 0x1000,
    mask: int = 0x000F,
    wlineflag: int = 0,
) -> StoreRequest:
    """Candidate minimal legal store paired with `minimal_query`.

    The store uses an older ROB index than the minimal query, the same 16B
    word, an overlapping mask and tlbMiss=0.  This is an inferred candidate
    matching scenario S-ALLOC-BASIC, not a confirmed producer encoding.
    """

    return StoreRequest(
        rob_idx=rob_idx,
        ftq_ptr=ftq_ptr,
        ftq_offset=ftq_offset,
        is_rvc=is_rvc,
        tlb_miss=tlb_miss,
        paddr=paddr,
        mask=mask,
        wlineflag=wlineflag,
    )


def idle_mapping(schema: Any) -> Any:
    """Return a zero mapping matching a bundle schema shape (no missing keys)."""

    if isinstance(schema, dict):
        return {name: idle_mapping(child) for name, child in schema.items()}
    return 0
