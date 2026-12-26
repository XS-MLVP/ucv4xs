"""VirtualLoadQueue transaction environment assembly and validated API.

One Execution owns the real native DUT backend, all four single-owner input
drivers and the rising-edge snapshot monitor.  A single consumer task drains
the monitor stream: it validates each immutable snapshot, lets the independent
checker observe it, feeds the functional coverage sampler from the same
snapshot, and stores bounded history.  No extra Step/reset or response
injection is performed during finish.

Transaction phases are kept distinct:

* emission   - a request is validated and placed on the driver inputs before
               the rising edge (emit_* records the normalized request);
* acceptance - valid-only inputs are sampled at the rising edge; there is no
               ready/backpressure port, so every valid=1 lane/entry in the
               emitted request is accepted on that edge and valid=0 items
               are not;
* response   - outputs captured at the same rising edge are returned as
               OutputResponse and remain available in bounded history;
* completion - finish settles per-identity obligations and never fabricates
               responses or resets.

dispatch/writeback/redirect/cycle remain thin snapshot-returning wrappers
over emit_* for existing environment self-checks.
"""

from __future__ import annotations

import asyncio
import importlib.util
import pathlib
from collections import deque
from dataclasses import dataclass
from typing import Any, Deque, Dict, Mapping, Optional, Sequence, Tuple

from toffee import ClockCycles, Execution, XCommClockBackend

from env.bundle import PortBundle, bind_dut_ports
from env.driver import (
    ENQ_LANE_FIELDS,
    LDIN_LANE_FIELDS,
    REDIRECT_FIELDS,
    create_drivers,
    normalize_enq_request,
    normalize_ldin_request,
    normalize_redirect_request,
    verify_driver_ownership,
    zero_enq_lanes,
    zero_ldin_lanes,
    zero_redirect,
)
from env.monitor import CycleMonitor, CycleSnapshot
from checker import (
    CheckerError,
    VirtualLoadQueueChecker,
    normalize_output_for_compare,
)

__all__ = [
    "DISPATCH_WIDTH",
    "WRITEBACK_WIDTH",
    "LQ_SLOT_COUNT",
    "MAX_NUM_LS_ELEM",
    "TransactionError",
    "LegalDomainError",
    "OutputResponse",
    "AcceptedRequests",
    "EmittedRequests",
    "CycleOutcome",
    "VirtualLoadQueueEnv",
    "build_dispatch_request",
    "build_writeback_request",
    "build_redirect_request",
    "advance_lq_pointer",
    "reset_baseline_expected_outputs",
    "single_stream_release_expected",
    "minimal_single_stream_dispatch",
    "minimal_completion_writeback",
]

DISPATCH_WIDTH = 8
WRITEBACK_WIDTH = 3
LQ_SLOT_COUNT = 120
MAX_NUM_LS_ELEM = 16


class TransactionError(ValueError):
    """Invalid transaction field or request shape at the API boundary."""


class LegalDomainError(TransactionError):
    """Well-formed request that is outside the documented legal input domain."""


def _require_complete_mapping(role: str, raw: Any, fields: Sequence[str]) -> Dict[str, Any]:
    if not isinstance(raw, Mapping):
        raise TypeError("%s must be a mapping, got %r" % (role, type(raw).__name__))
    keys = set(raw)
    field_set = set(fields)
    unknown = sorted(str(key) for key in keys - field_set)
    if unknown:
        raise KeyError("unknown %s fields: %s" % (role, ", ".join(unknown)))
    missing = [name for name in fields if name not in keys]
    if missing:
        raise KeyError("missing %s fields: %s" % (role, ", ".join(missing)))
    return {name: raw[name] for name in fields}


def _collect_lanes(
    role: str,
    request: Any,
    width: int,
    fields: Sequence[str],
) -> Tuple[Dict[str, Any], ...]:
    """Collect complete lanes; omitted lanes/None entries are idle lanes.

    A present lane must contain exactly the declared field set.  Missing or
    unknown fields are rejected instead of being zero-filled.
    """
    if request is None:
        return tuple({name: 0 for name in fields} for _ in range(width))
    if isinstance(request, Mapping):
        slots: list[Any] = [None] * width
        for key, value in request.items():
            if isinstance(key, bool) or not isinstance(key, int) or not (0 <= key < width):
                raise KeyError(
                    "%s indices must be 0..%d, got %r" % (role, width - 1, key)
                )
            slots[key] = value
    elif isinstance(request, (str, bytes)) or not isinstance(request, Sequence):
        raise TypeError(
            "%s request must be a mapping or a sequence of %d lanes" % (role, width)
        )
    else:
        if len(request) != width:
            raise ValueError(
                "%s cycle requires exactly %d lanes, got %d"
                % (role, width, len(request))
            )
        slots = list(request)
    completed = []
    for index, item in enumerate(slots):
        lane_role = "%s %d" % (role, index)
        if item is None:
            completed.append({name: 0 for name in fields})
        elif isinstance(item, Mapping):
            completed.append(_require_complete_mapping(lane_role, item, fields))
        else:
            raise TypeError(
                "%s must be a mapping or None, got %r" % (lane_role, type(item).__name__)
            )
    return tuple(completed)


def build_dispatch_request(lanes: Any) -> Tuple[Dict[str, int], ...]:
    """Validate one dispatch cycle and return 8 complete lane mappings.

    Legal-domain checks at this stateless boundary: every present lane has the
    complete field set; widths are checked by the driver encoder; valid lanes
    must have num_ls_elem <= 16 and lq_value < 120; one cycle cannot request
    more than 120 streams.  History-dependent constraints (lane lqIdx must
    equal the independent allocation start, active+reserved <= 120, ROB age
    order) belong to the independent ledger/model.
    """
    completed = _collect_lanes("dispatch lane", lanes, DISPATCH_WIDTH, ENQ_LANE_FIELDS)
    normalized = normalize_enq_request(completed)
    total_streams = 0
    for index, lane in enumerate(normalized):
        if not lane["valid"]:
            continue
        if lane["num_ls_elem"] > MAX_NUM_LS_ELEM:
            raise LegalDomainError(
                "dispatch lane %d num_ls_elem=%d exceeds legal maximum %d"
                % (index, lane["num_ls_elem"], MAX_NUM_LS_ELEM)
            )
        if lane["lq_value"] >= LQ_SLOT_COUNT:
            raise LegalDomainError(
                "dispatch lane %d lq_value=%d outside 0..%d"
                % (index, lane["lq_value"], LQ_SLOT_COUNT - 1)
            )
        total_streams += lane["num_ls_elem"]
    if total_streams > LQ_SLOT_COUNT:
        raise LegalDomainError(
            "dispatch cycle requests %d streams, exceeds %d-slot capacity"
            % (total_streams, LQ_SLOT_COUNT)
        )
    return normalized


def build_writeback_request(entries: Any) -> Tuple[Dict[str, int], ...]:
    """Validate one writeback cycle and return 3 complete entry mappings.

    Valid entries must target a physical LQ value in 0..119 and all valid
    entries in the same cycle must target distinct addresses.  Whether the
    target is currently occupied and uncompleted is a history-dependent
    obligation of the independent ledger/model.
    """
    completed = _collect_lanes("writeback entry", entries, WRITEBACK_WIDTH, LDIN_LANE_FIELDS)
    normalized = normalize_ldin_request(completed)
    seen: Dict[int, int] = {}
    for index, entry in enumerate(normalized):
        if not entry["valid"]:
            continue
        value = entry["lq_idx_value"]
        if value >= LQ_SLOT_COUNT:
            raise LegalDomainError(
                "writeback entry %d lq_idx_value=%d outside 0..%d"
                % (index, value, LQ_SLOT_COUNT - 1)
            )
        if value in seen:
            raise LegalDomainError(
                "same-cycle writeback entries %d and %d both target lq_idx_value=%d"
                % (seen[value], index, value)
            )
        seen[value] = index
    return normalized


def build_redirect_request(redirect: Any) -> Dict[str, int]:
    """Validate one redirect cycle; None means an idle redirect channel."""
    if redirect is None:
        return zero_redirect()
    data = _require_complete_mapping("redirect", redirect, REDIRECT_FIELDS)
    return normalize_redirect_request(data)


def advance_lq_pointer(flag: int, value: int, count: int = 1) -> Tuple[int, int]:
    """Independent LQ pointer arithmetic from contract section 2.

    flag=(serial//120)%2 and value=serial%120 for absolute serial numbers;
    advancing by count streams wraps modulo 120 and toggles flag at each wrap.
    """
    if isinstance(flag, bool) or not isinstance(flag, int) or flag not in (0, 1):
        raise ValueError("flag must be 0 or 1, got %r" % (flag,))
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or not (0 <= value < LQ_SLOT_COUNT)
    ):
        raise ValueError("value must be in 0..%d, got %r" % (LQ_SLOT_COUNT - 1, value))
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError("count must be a non-negative int, got %r" % (count,))
    total = value + count
    return ((flag + total // LQ_SLOT_COUNT) % 2, total % LQ_SLOT_COUNT)


def reset_baseline_expected_outputs() -> Dict[str, Any]:
    """Independent post-reset output baseline (design/contract sections 2,5).

    Valid-only payload fields are normalized as don't-care when their valid
    bit is zero; pointer and stall levels must be at their empty-pool value.
    """
    return normalize_output_for_compare(
        {
            "ld_wb_ptr_flag": 0,
            "ld_wb_ptr_value": 0,
            "lq_deq_valid": 0,
            "lq_deq_bits": 0,
            "lq_redirect_valid": 0,
            "lq_redirect_flag": 0,
            "lq_redirect_value": 0,
            "lq_recover_stall": 0,
        }
    )


def single_stream_release_expected(flag: int = 0, value: int = 0) -> Dict[str, int]:
    """Independent property for one legal single-stream completion.

    The basic API contract requires exactly one release event reporting one
    stream, a pointer advanced by one modulo 120, and no redirect/stall.
    Exact N/N+1 latency remains an inferred timing gap; callers bound their
    observation window separately instead of extending a wait to hide errors.
    """
    new_flag, new_value = advance_lq_pointer(flag, value, 1)
    return {
        "release_event_count": 1,
        "released_count": 1,
        "ld_wb_ptr_flag": new_flag,
        "ld_wb_ptr_value": new_value,
        "lq_redirect_valid": 0,
        "lq_recover_stall": 0,
    }


def minimal_single_stream_dispatch(
    *,
    lane: int = 0,
    lq_flag: int = 0,
    lq_value: int = 0,
    rob_flag: int = 0,
    rob_value: int = 0,
    is_former: int = 0,
) -> Tuple[Dict[str, int], ...]:
    """Build the minimal legal single-lane single-stream dispatch request."""
    if isinstance(lane, bool) or not isinstance(lane, int) or not (0 <= lane < DISPATCH_WIDTH):
        raise ValueError("lane must be in 0..%d" % (DISPATCH_WIDTH - 1))
    return build_dispatch_request(
        {
            lane: {
                "valid": 1,
                "rob_flag": rob_flag,
                "rob_value": rob_value,
                "is_former": is_former,
                "lq_flag": lq_flag,
                "lq_value": lq_value,
                "num_ls_elem": 1,
            }
        }
    )


def minimal_completion_writeback(
    *,
    entry: int = 0,
    lq_idx_value: int = 0,
) -> Tuple[Dict[str, int], ...]:
    """Build the minimal legal completion writeback for one stream."""
    if isinstance(entry, bool) or not isinstance(entry, int) or not (0 <= entry < WRITEBACK_WIDTH):
        raise ValueError("entry must be in 0..%d" % (WRITEBACK_WIDTH - 1))
    return build_writeback_request(
        {
            entry: {
                "valid": 1,
                "lq_idx_value": lq_idx_value,
                "update_addr_valid": 1,
                "need_rep": 0,
            }
        }
    )


@dataclass(frozen=True)
class OutputResponse:
    """Output fields observed on one rising edge (valid-gated comparison)."""

    ld_wb_ptr_flag: int
    ld_wb_ptr_value: int
    lq_deq_valid: int
    lq_deq_bits: int
    lq_redirect_valid: int
    lq_redirect_flag: int
    lq_redirect_value: int
    lq_recover_stall: int

    @classmethod
    def from_snapshot(cls, snapshot: CycleSnapshot) -> "OutputResponse":
        values = tuple(int(value) for value in snapshot.out)
        if len(values) != 8:
            raise CheckerError("snapshot out tuple has wrong length")
        return cls(*values)

    def to_mapping(self) -> Dict[str, int]:
        return {
            "ld_wb_ptr_flag": self.ld_wb_ptr_flag,
            "ld_wb_ptr_value": self.ld_wb_ptr_value,
            "lq_deq_valid": self.lq_deq_valid,
            "lq_deq_bits": self.lq_deq_bits,
            "lq_redirect_valid": self.lq_redirect_valid,
            "lq_redirect_flag": self.lq_redirect_flag,
            "lq_redirect_value": self.lq_redirect_value,
            "lq_recover_stall": self.lq_recover_stall,
        }


@dataclass(frozen=True)
class EmittedRequests:
    """Normalized requests placed on the inputs before the rising edge."""

    reset: Optional[int] = None
    dispatch: Optional[Tuple[Dict[str, int], ...]] = None
    writeback: Optional[Tuple[Dict[str, int], ...]] = None
    redirect: Optional[Dict[str, int]] = None

    @property
    def has_request(self) -> bool:
        return any(
            item is not None
            for item in (self.reset, self.dispatch, self.writeback, self.redirect)
        )


@dataclass(frozen=True)
class AcceptedRequests:
    """Requests accepted at the rising edge (valid-only, no ready port)."""

    tick: int
    reset: bool
    dispatch_lanes: Tuple[int, ...]
    dispatch_streams: int
    writeback_entries: Tuple[int, ...]
    redirect: bool


@dataclass(frozen=True)
class CycleOutcome:
    """One rising-edge outcome with emission, acceptance and response phases."""

    tick: int
    emitted: EmittedRequests
    accepted: AcceptedRequests
    response: OutputResponse
    snapshot: CycleSnapshot


def _outcome_from(
    emitted: EmittedRequests, snapshot: CycleSnapshot
) -> CycleOutcome:
    dispatch_lanes = tuple(
        index for index, lane in enumerate(snapshot.enq) if lane[0]
    )
    dispatch_streams = sum(
        int(lane[6]) for lane in snapshot.enq if lane[0]
    )
    accepted = AcceptedRequests(
        tick=snapshot.tick,
        reset=bool(snapshot.reset),
        dispatch_lanes=dispatch_lanes,
        dispatch_streams=dispatch_streams,
        writeback_entries=tuple(
            index for index, entry in enumerate(snapshot.ldin) if entry[0]
        ),
        redirect=bool(snapshot.redirect[0]),
    )
    return CycleOutcome(
        tick=snapshot.tick,
        emitted=emitted,
        accepted=accepted,
        response=OutputResponse.from_snapshot(snapshot),
        snapshot=snapshot,
    )


_COVERAGE_CLASS = None


def _coverage_class():
    global _COVERAGE_CLASS
    if _COVERAGE_CLASS is not None:
        return _COVERAGE_CLASS
    try:
        from coverage import VirtualLoadQueueCoverage  # type: ignore

        _COVERAGE_CLASS = VirtualLoadQueueCoverage
        return _COVERAGE_CLASS
    except Exception:
        pass
    path = pathlib.Path(__file__).resolve().parents[1] / "coverage.py"
    spec = importlib.util.spec_from_file_location("vlq_functional_coverage", path)
    if spec is None or spec.loader is None:
        raise ImportError("cannot load functional coverage module from %s" % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _COVERAGE_CLASS = module.VirtualLoadQueueCoverage
    return _COVERAGE_CLASS


class VirtualLoadQueueEnv:
    """Real-DUT transaction environment with one Execution and one monitor consumer."""

    def __init__(
        self,
        dut,
        *,
        monitor_capacity: int = 1024,
        history_size: int = 4096,
    ) -> None:
        self.dut = dut
        self.ports: PortBundle = bind_dut_ports(dut)
        self.clock = self.ports.bundle.clock
        self.backend = XCommClockBackend(dut.GetXClock())
        self.monitor = CycleMonitor(
            self.clock, self.ports, capacity=monitor_capacity
        )
        self.drivers = create_drivers(self.clock, self.ports)
        verify_driver_ownership(self.drivers, self.ports, dut)
        self.execution = Execution(
            self.backend,
            drivers=list(self.drivers.all()),
            monitors=[self.monitor],
        )
        self.checker = VirtualLoadQueueChecker()
        coverage_cls = _coverage_class()
        self.coverage = coverage_cls(capture=True)
        self.history: Deque[CycleSnapshot] = deque(maxlen=history_size)
        self.last_snapshot: Optional[CycleSnapshot] = None
        self.last_outcome: Optional[CycleOutcome] = None
        self.processed_count = 0
        self._consumer_task: Optional[asyncio.Task] = None
        self._consumer_error: Optional[BaseException] = None
        self._started = False

    @property
    def snapshots(self) -> Tuple[CycleSnapshot, ...]:
        return tuple(self.history)

    async def start(self) -> "VirtualLoadQueueEnv":
        if self._started:
            return self
        await self.execution.__aenter__()
        self._started = True
        self._consumer_task = asyncio.create_task(
            self._consume_loop(), name="vlq-monitor-consumer"
        )
        await asyncio.sleep(0)
        return self

    async def __aenter__(self) -> "VirtualLoadQueueEnv":
        return await self.start()

    async def close(self) -> None:
        if self._consumer_task is not None:
            self._consumer_task.cancel()
            try:
                await self._consumer_task
            except asyncio.CancelledError:
                pass
            except BaseException as error:  # pragma: no cover - defensive
                if self._consumer_error is None:
                    self._consumer_error = error
            self._consumer_task = None
        try:
            if self._started:
                await self.execution.__aexit__(None, None, None)
        finally:
            self._started = False
            self.backend.close()

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.close()

    async def _consume_loop(self) -> None:
        try:
            while True:
                transfer = await self.monitor.recv()
                snapshot = transfer.value
                if not isinstance(snapshot, CycleSnapshot):
                    raise CheckerError(
                        "monitor delivered unexpected snapshot type %r"
                        % (type(snapshot).__name__,)
                    )
                classifications = self.checker.observe(snapshot)
                coverage_snapshot = snapshot.to_coverage_snapshot(classifications)
                self.coverage.sample_snapshot(coverage_snapshot)
                self.history.append(snapshot)
                self.last_snapshot = snapshot
                self.processed_count += 1
        except asyncio.CancelledError:
            raise
        except BaseException as error:
            self._consumer_error = error

    async def _sync_monitor(self) -> None:
        target = self.monitor.captured_count
        for _ in range(100000):
            if self._consumer_error is not None:
                raise self._consumer_error
            if self.processed_count >= target:
                return
            await asyncio.sleep(0)
        raise CheckerError(
            "monitor consumer did not process %d captured snapshot(s)"
            % target
        )

    def _finish_outcome(self, emitted: EmittedRequests) -> CycleOutcome:
        if self.last_snapshot is None:
            raise CheckerError("no rising-edge snapshot is available")
        outcome = _outcome_from(emitted, self.last_snapshot)
        self.last_outcome = outcome
        return outcome

    async def reset(self, cycles: int = 6, settle_cycles: int = 1):
        """Apply active-high reset with idle inputs, then settle idle cycles.

        Reset holds all valid inputs at 0 (drivers are idle); the minimum six
        cycles plus settle cycles is an inferred contract boundary.
        """
        if cycles < 6:
            raise ValueError("reset must be held for at least 6 cycles (inferred contract)")
        if settle_cycles < 0:
            raise ValueError("settle_cycles must be non-negative")
        for _ in range(cycles):
            await self.drivers.reset.send(1)
        if settle_cycles:
            await ClockCycles(self.clock, settle_cycles)
        await self._sync_monitor()
        return self.last_snapshot

    async def emit_dispatch(self, lanes) -> CycleOutcome:
        """Emit a validated dispatch cycle and return its edge outcome."""
        request = build_dispatch_request(lanes)
        emitted = EmittedRequests(dispatch=request)
        await self.drivers.dispatch.send(request)
        await self._sync_monitor()
        return self._finish_outcome(emitted)

    async def emit_writeback(self, entries) -> CycleOutcome:
        """Emit a validated writeback cycle and return its edge outcome."""
        request = build_writeback_request(entries)
        emitted = EmittedRequests(writeback=request)
        await self.drivers.writeback.send(request)
        await self._sync_monitor()
        return self._finish_outcome(emitted)

    async def emit_redirect(self, redirect=None) -> CycleOutcome:
        """Emit a validated redirect cycle and return its edge outcome."""
        request = build_redirect_request(redirect)
        emitted = EmittedRequests(redirect=request)
        await self.drivers.redirect.send(request)
        await self._sync_monitor()
        return self._finish_outcome(emitted)

    async def emit_cycle(
        self,
        *,
        dispatch=None,
        writeback=None,
        redirect=None,
    ) -> CycleOutcome:
        """Emit any validated combination of channels on one rising edge."""
        dispatch_req = (
            build_dispatch_request(dispatch) if dispatch is not None else None
        )
        writeback_req = (
            build_writeback_request(writeback) if writeback is not None else None
        )
        redirect_req = (
            build_redirect_request(redirect) if redirect is not None else None
        )
        emitted = EmittedRequests(
            dispatch=dispatch_req,
            writeback=writeback_req,
            redirect=redirect_req,
        )
        sends = []
        if dispatch_req is not None:
            sends.append(self.drivers.dispatch.send(dispatch_req))
        if writeback_req is not None:
            sends.append(self.drivers.writeback.send(writeback_req))
        if redirect_req is not None:
            sends.append(self.drivers.redirect.send(redirect_req))
        if sends:
            await asyncio.gather(*sends)
        else:
            await ClockCycles(self.clock, 1)
        await self._sync_monitor()
        return self._finish_outcome(emitted)

    async def emit_idle(self) -> CycleOutcome:
        """Advance one idle rising edge and return its outcome."""
        await ClockCycles(self.clock, 1)
        await self._sync_monitor()
        return self._finish_outcome(EmittedRequests())

    async def observe(self, cycles: int = 1) -> Tuple[CycleOutcome, ...]:
        """Advance idle cycles and return per-edge outcomes for response windows."""
        if cycles <= 0:
            raise ValueError("observe cycles must be positive")
        outcomes = []
        for _ in range(cycles):
            outcomes.append(await self.emit_idle())
        return tuple(outcomes)

    async def dispatch(self, lanes):
        """Drive one dispatch cycle and return the rising-edge snapshot."""
        return (await self.emit_dispatch(lanes)).snapshot

    async def writeback(self, entries):
        """Drive one writeback cycle and return the rising-edge snapshot."""
        return (await self.emit_writeback(entries)).snapshot

    async def redirect(
        self,
        *,
        level: int = 0,
        rob_flag: int = 0,
        rob_value: int = 0,
        is_former: int = 0,
        valid: int = 1,
    ):
        """Drive one redirect cycle and return the rising-edge snapshot."""
        request = build_redirect_request(
            {
                "valid": valid,
                "level": level,
                "rob_flag": rob_flag,
                "rob_value": rob_value,
                "is_former": is_former,
            }
        )
        outcome = await self.emit_redirect(request)
        return outcome.snapshot

    async def cycle(
        self,
        *,
        dispatch=None,
        writeback=None,
        redirect=None,
    ):
        """Drive any combination of channels on the same rising edge."""
        outcome = await self.emit_cycle(
            dispatch=dispatch, writeback=writeback, redirect=redirect
        )
        return outcome.snapshot

    async def idle(self, cycles: int = 1):
        """Advance idle clock cycles (all drivers already idle)."""
        if cycles <= 0:
            raise ValueError("idle cycles must be positive")
        await ClockCycles(self.clock, cycles)
        await self._sync_monitor()
        return self.last_snapshot

    async def finish(self, timeout_cycles: int = 0, observe_cycles: int = 0):
        """Drain observations and settle obligations without fabricating work."""
        if timeout_cycles < 0:
            raise ValueError("timeout_cycles must be non-negative")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        if observe_cycles:
            await self.idle(observe_cycles)
        await self._sync_monitor()
        return self.checker.finish(timeout_cycles=timeout_cycles)
