"""Per-cycle immutable snapshots and the single cycle capture monitor.

`CycleCaptureMonitor` is a `SamplingMonitor` triggered on `DriveStable(clock)`
that records a complete input/output snapshot synchronously in the capture
callback before the RTL rising edge.  The snapshot is labeled with the tick of
that upcoming rising edge (`event.tick + 1`) and holds the values the DUT
actually samples at that edge: drivers have applied inputs in the
falling-stable phase, combinational outputs such as `io_query_*_req_ready`
and `io_lqFull` have settled for those inputs, and registered outputs still
carry the state produced by the previous edge.  Recording at capture time keeps
every cycle in order without an extra event-loop hop.  The environment's single
consumer drains `consume_new()`.  No other code receives from this monitor, and
capture never reads mutable live state.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toffee import BoundSubscriptionSpec, DriveStable, SamplingMonitor


@dataclass(frozen=True)
class RobIdxValue:
    flag: int
    value: int
    is_former: int


@dataclass(frozen=True)
class FtqPtrValue:
    flag: int
    value: int


@dataclass(frozen=True)
class SqPtrValue:
    first_flag: int
    second_flag: int
    value: int


@dataclass(frozen=True)
class QueryBits:
    rob_idx: RobIdxValue
    paddr: int
    sq_idx: SqPtrValue
    data_valid: int
    mask: int
    is_rvc: int
    ftq_ptr: FtqPtrValue
    ftq_offset: int


@dataclass(frozen=True)
class QueryLaneSnapshot:
    req_valid: int
    req_ready: int
    bits: QueryBits
    revoke_last_cycle: int
    revoke_last_last_cycle: int


@dataclass(frozen=True)
class StoreUop:
    rob_idx: RobIdxValue
    ftq_ptr: FtqPtrValue
    ftq_offset: int
    is_rvc: int


@dataclass(frozen=True)
class StoreBits:
    uop: StoreUop
    tlb_miss: int
    paddr: int
    mask: int
    wlineflag: int


@dataclass(frozen=True)
class StorePortSnapshot:
    valid: int
    bits: StoreBits


@dataclass(frozen=True)
class RedirectSnapshot:
    valid: int
    level: int
    rob_idx: RobIdxValue


@dataclass(frozen=True)
class RollbackBits:
    ftq_idx: FtqPtrValue
    ftq_offset: int
    is_rvc: int
    rob_idx: RobIdxValue
    st_ftq_idx: FtqPtrValue
    st_ftq_offset: int
    st_is_rvc: int


@dataclass(frozen=True)
class RollbackSnapshot:
    tick: int
    valid: int
    bits: RollbackBits


@dataclass(frozen=True)
class MdpTrainBits:
    ftq_idx_value: int
    ftq_offset: int
    is_rvc: int
    st_ftq_idx_value: int
    st_ftq_offset: int
    st_is_rvc: int


@dataclass(frozen=True)
class MdpTrainSnapshot:
    tick: int
    valid: int
    bits: MdpTrainBits


@dataclass(frozen=True)
class PerfSnapshot:
    perf_0: int
    perf_1: int


@dataclass(frozen=True)
class CycleSnapshot:
    tick: int
    phase: str
    kind: str
    reset: int
    query: tuple[QueryLaneSnapshot, QueryLaneSnapshot, QueryLaneSnapshot]
    store_in: tuple[StorePortSnapshot, StorePortSnapshot]
    redirect: RedirectSnapshot
    sq_ptr: SqPtrValue
    rollback: tuple[RollbackSnapshot, RollbackSnapshot]
    mdp_train: MdpTrainSnapshot
    lq_full: int
    perf: PerfSnapshot


def _rob_idx(raw: dict[str, Any]) -> RobIdxValue:
    return RobIdxValue(
        flag=raw["flag"], value=raw["value"], is_former=raw["isFormer"]
    )


def _ftq_ptr(raw: dict[str, Any]) -> FtqPtrValue:
    return FtqPtrValue(flag=raw["flag"], value=raw["value"])


def _sq_ptr(raw: dict[str, Any]) -> SqPtrValue:
    return SqPtrValue(
        first_flag=raw["first_flag"],
        second_flag=raw["second_flag"],
        value=raw["value"],
    )


def _query_lane(bound: Any, lane: int) -> QueryLaneSnapshot:
    req = bound[f"query_{lane}_in"].sample().as_dict()
    out = bound[f"query_{lane}_out"].sample().as_dict()
    bits = req["req_bits"]
    return QueryLaneSnapshot(
        req_valid=req["req_valid"],
        req_ready=out["req_ready"],
        bits=QueryBits(
            rob_idx=_rob_idx(bits["robIdx"]),
            paddr=bits["paddr"],
            sq_idx=_sq_ptr(bits["sqIdx"]),
            data_valid=bits["dataValid"],
            mask=bits["mask"],
            is_rvc=bits["isRVC"],
            ftq_ptr=_ftq_ptr(bits["ftqPtr"]),
            ftq_offset=bits["ftqOffset"],
        ),
        revoke_last_cycle=req["revokeLastCycle"],
        revoke_last_last_cycle=req["revokeLastLastCycle"],
    )


def _store_port(bound: Any, port: int) -> StorePortSnapshot:
    raw = bound[f"storeIn_{port}"].sample().as_dict()
    bits = raw["bits"]
    uop = bits["uop"]
    return StorePortSnapshot(
        valid=raw["valid"],
        bits=StoreBits(
            uop=StoreUop(
                rob_idx=_rob_idx(uop["robIdx"]),
                ftq_ptr=_ftq_ptr(uop["ftqPtr"]),
                ftq_offset=uop["ftqOffset"],
                is_rvc=uop["isRVC"],
            ),
            tlb_miss=bits["tlbMiss"],
            paddr=bits["paddr"],
            mask=bits["mask"],
            wlineflag=bits["wlineflag"],
        ),
    )


def _redirect(bound: Any) -> RedirectSnapshot:
    raw = bound["redirect"].sample().as_dict()
    bits = raw["bits"]
    return RedirectSnapshot(
        valid=raw["valid"],
        level=bits["level"],
        rob_idx=_rob_idx(bits["robIdx"]),
    )


def _rollback(bound: Any, port: int, tick: int) -> RollbackSnapshot:
    raw = bound[f"rollback_{port}"].sample().as_dict()
    bits = raw["bits"]
    return RollbackSnapshot(
        tick=tick,
        valid=raw["valid"],
        bits=RollbackBits(
            ftq_idx=_ftq_ptr(bits["ftqIdx"]),
            ftq_offset=bits["ftqOffset"],
            is_rvc=bits["isRVC"],
            rob_idx=_rob_idx(bits["robIdx"]),
            st_ftq_idx=_ftq_ptr(bits["stFtqIdx"]),
            st_ftq_offset=bits["stFtqOffset"],
            st_is_rvc=bits["stIsRVC"],
        ),
    )


def _mdp_train(bound: Any, tick: int) -> MdpTrainSnapshot:
    raw = bound["mdpTrain"].sample().as_dict()
    bits = raw["bits"]
    return MdpTrainSnapshot(
        tick=tick,
        valid=raw["valid"],
        bits=MdpTrainBits(
            ftq_idx_value=bits["ftqIdx_value"],
            ftq_offset=bits["ftqOffset"],
            is_rvc=bits["isRVC"],
            st_ftq_idx_value=bits["stFtqIdx_value"],
            st_ftq_offset=bits["stFtqOffset"],
            st_is_rvc=bits["stIsRVC"],
        ),
    )


def build_cycle_snapshot(bound: Any, event: Any) -> CycleSnapshot:
    """Synchronously read one immutable pre-edge snapshot of all channels.

    The trigger fires at DRIVE_STABLE (tick T); the upcoming rising edge is at
    tick T+1, so the snapshot is labeled with that rising-edge tick.
    """

    perf_raw = bound["perf"].sample().as_dict()
    reset_raw = bound["reset"].sample().as_dict()
    tick = int(event.tick) + 1
    return CycleSnapshot(
        tick=tick,
        phase=str(getattr(event.phase, "name", event.phase)),
        kind=str(getattr(event.kind, "name", event.kind)),
        reset=reset_raw["reset"],
        query=tuple(_query_lane(bound, lane) for lane in range(3)),
        store_in=tuple(_store_port(bound, port) for port in range(2)),
        redirect=_redirect(bound),
        sq_ptr=_sq_ptr(bound["stAddrReadySqPtr"].sample().as_dict()),
        rollback=tuple(_rollback(bound, port, tick) for port in range(2)),
        mdp_train=_mdp_train(bound, tick),
        lq_full=bound["lqFull"].sample().as_dict()["value"],
        perf=PerfSnapshot(perf_0=perf_raw["perf_0"], perf_1=perf_raw["perf_1"]),
    )


class CycleCaptureMonitor(SamplingMonitor[CycleSnapshot]):
    """SamplingMonitor that records each snapshot synchronously at capture."""

    def __init__(self, bound: Any, clock: Any, *, capacity: int = 4096) -> None:
        super().__init__(
            DriveStable(clock),
            capture=lambda event: build_cycle_snapshot(bound, event),
            delivery="lossless",
            capacity=capacity,
        )
        self._history: list[CycleSnapshot] = []
        self._consumed = 0

    @property
    def history(self) -> tuple[CycleSnapshot, ...]:
        return tuple(self._history)

    def consume_new(self) -> tuple[CycleSnapshot, ...]:
        """Return snapshots captured since the last consume (single consumer)."""

        new = tuple(self._history[self._consumed:])
        self._consumed = len(self._history)
        return new

    def _spec(self, reactor: Any) -> BoundSubscriptionSpec:
        def capture(event: Any) -> None:
            self._history.append(self.capture(event))
            return None

        async def deliver(_: Any) -> None:
            return None

        return BoundSubscriptionSpec(
            trigger=self.trigger,
            capture=capture,
            handler=deliver,
            delivery="lossless",
            capacity=self.capacity,
        )
