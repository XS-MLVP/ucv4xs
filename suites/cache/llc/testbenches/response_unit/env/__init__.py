"""Transaction environment for the ResponseUnit DUT.

The environment binds the real Picker ports through validated ``Bundle``
objects, drives every input from a single owner, captures one immutable
same-cycle snapshot per rising edge through a Toffee ``SamplingMonitor`` and
compares expected values through ``ut_check`` (Toffee ``Scoreboard``).

It owns exactly one ``Execution`` bound to ``XCommClockBackend(dut.GetXClock())``
for the whole test case.  Nothing in this module calls ``Step``/``RefreshComb``
and ``finish`` never injects a reset or extra response to clear obligations.

Timing contract
---------------
Inputs are driven ``AsRiseWrite`` for the next rising edge.  The monitor snapshots
the outputs *before* that edge's register updates become visible, which is the
value the DUT presented during the cycle that just ended.  A handshake on the
edge therefore pairs the snapshot's ``valid`` with the ``ready`` driven for the
edge, and the effect of an input driven in ``step(k)`` appears in the snapshot
returned by ``step(k + 1)``.
"""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass
from types import MappingProxyType
from typing import Any, Iterable

from .backend import ResponseUnitClockBackend
from toffee import (
    Agent,
    Execution,
    FallingEdge,
    RisingEdge,
    Scoreboard,
)

from .bundle import (
    INPUT_SCHEMAS,
    OUTPUT_SCHEMAS,
    PortBinder,
    PortBindingError,
    spec_widths,
    width_check_bundles,
)
from .driver import ResponseUnitDriver
from .monitor import ResponseUnitMonitor
from .transactions import (
    AllocS4,
    AllocS6,
    Bypass0,
    Bypass1,
    CycleInputs,
    OutputSnapshot,
    ReadyLevels,
    RespInfoOut,
    RespInfoSnapshot,
    RnRxdat,
    RnRxrsp,
    SnRxdat,
    SnRxrsp,
    Task,
    TxdatOut,
    TxrspOut,
    UrgentOut,
)

from .api import (
    Acceptance,
    Completion,
    CompletionTimeout,
    ExpectedRespInfo,
    ExpectedResponse,
    IllegalValueError,
    MissingFieldError,
    OfferReceipt,
    RESPONSE_FIELDS,
    Request,
    ResponseRecord,
    ResponseTimeout,
    TransactionValidationError,
    UnknownFieldError,
    classify_acceptance,
    expected_respinfo_after_alloc,
    expected_txdat,
    expected_txrsp,
    minimal_read_requests,
    minimal_response_request,
    txrsp_chi_opcode,
    validate_request_fields,
)

__all__ = [
    "Acceptance",
    "AllocS4",
    "AllocS6",
    "ArbiterState",
    "Bypass0",
    "Bypass1",
    "Completion",
    "CompletionTimeout",
    "CycleInputs",
    "CycleResult",
    "ExpectedRespInfo",
    "ExpectedResponse",
    "IllegalValueError",
    "MissingFieldError",
    "OfferReceipt",
    "OutputSnapshot",
    "OutstandingObligationError",
    "PortBinder",
    "PortBindingError",
    "READ_OPCODES",
    "Request",
    "ResponseRecord",
    "ResponseTimeout",
    "ResponseUnitEnv",
    "ResponseUnitModel",
    "ReadyLevels",
    "RespInfoOut",
    "RnRxdat",
    "RnRxrsp",
    "SLOT_COUNT",
    "SnRxdat",
    "SnRxrsp",
    "SlotState",
    "Task",
    "TransactionValidationError",
    "TxdatOut",
    "TxrspOut",
    "UnknownFieldError",
    "UrgentOut",
    "expected_respinfo_after_alloc",
    "expected_txdat",
    "expected_txrsp",
    "mask_invalid_payload",
    "minimal_read_requests",
    "minimal_response_request",
    "snapshot_differences",
    "snapshot_records",
    "txrsp_chi_opcode",
    "width_check_bundles",
]

_MODEL_EXPORTS = frozenset(
    {
        "ArbiterState",
        "READ_OPCODES",
        "ResponseUnitModel",
        "SLOT_COUNT",
        "SlotState",
        "snapshot_differences",
    }
)


def __getattr__(name: str):
    """Lazily re-export the root-level model without an import cycle."""
    if name in _MODEL_EXPORTS:
        from suites.cache.llc.testbenches.response_unit import model as _model

        value = getattr(_model, name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


class OutstandingObligationError(AssertionError):
    """Raised by ``finish`` when accepted requests are still unsettled."""


@dataclass(frozen=True)
class CycleResult:
    """Result of one rising edge.

    ``outputs`` is the snapshot the DUT presented during the cycle that ended
    at this edge (captured before the edge's register updates become visible).
    ``inputs`` were applied on this edge, so the ``*_fire`` payloads pair
    ``outputs.<ch>.valid`` with ``inputs.ready.<ch>``.
    """

    cycle: int
    inputs: CycleInputs
    outputs: OutputSnapshot
    txrsp_fire: TxrspOut | None = None
    txdat_fire: TxdatOut | None = None
    urgent_fire: UrgentOut | None = None

    def fires(self) -> dict[str, Any]:
        fires: dict[str, Any] = {}
        if self.txrsp_fire is not None:
            fires["txrsp"] = self.txrsp_fire
        if self.txdat_fire is not None:
            fires["txdat"] = self.txdat_fire
        if self.urgent_fire is not None:
            fires["urgentRead"] = self.urgent_fire
        return fires


def snapshot_records(snapshot: OutputSnapshot) -> dict[str, Any]:
    """Convert an ``OutputSnapshot`` into plain comparison records."""
    return {
        "txrsp": asdict(snapshot.txrsp),
        "txdat": asdict(snapshot.txdat),
        "urgentRead": asdict(snapshot.urgentRead),
        "respinfo": [asdict(slot) for slot in snapshot.respinfo.slots],
    }


def mask_invalid_payload(records: dict[str, Any]) -> dict[str, Any]:
    """Blank payload fields of invalid response channels and respInfo slots.

    Only ``valid`` is contractual when a channel or slot is invalid; the
    remaining payload is don't-care (design spec P-04/P-10/P-11 and freed slots
    retain their previous register contents).  ``valid`` itself is always
    compared, so a missing or spurious response still fails.
    """
    blanked = copy.deepcopy(records)
    for channel in ("txrsp", "txdat", "urgentRead"):
        entry = blanked[channel]
        if not entry.get("valid", 0):
            for key in entry:
                if key != "valid":
                    entry[key] = 0
    for slot in blanked["respinfo"]:
        if not slot.get("valid", 0):
            for key in slot:
                if key != "valid":
                    slot[key] = 0
    return blanked


def _zero_snapshot(cycle: int = -1) -> OutputSnapshot:
    return OutputSnapshot(
        cycle=cycle,
        txrsp=TxrspOut(),
        txdat=TxdatOut(),
        urgentRead=UrgentOut(),
        respinfo=RespInfoSnapshot(
            slots=tuple(RespInfoOut() for _ in range(16)),
            slot_widths=tuple({} for _ in range(16)),
        ),
        widths={},
    )


class ResponseUnitEnv:
    """One owning environment per real ResponseUnit test case."""

    def __init__(
        self,
        dut: Any,
        *,
        ut_check: Any = None,
        coverage: Any = None,
    ):
        self.dut = dut
        self.check = ut_check
        self.coverage = coverage
        self.binder = PortBinder(dut)
        self.driver = ResponseUnitDriver(dut, self.binder)
        self.monitor = ResponseUnitMonitor(dut, self.binder)
        self.clock = dut.clock
        self.scoreboard = Scoreboard("response_unit")
        self.backend: Any = None
        self.execution: Any = None
        self._started = False
        self._closed = False
        self._clock_initialized = False
        self._last_snapshot: OutputSnapshot = _zero_snapshot()
        self._last_result: CycleResult | None = None
        self.history: list[CycleResult] = []
        self._fire_log: list[tuple[int, str, Any]] = []
        self._obligations: dict[Any, str] = {}
        self.completed_obligations: list[tuple[Any, str]] = []
        self.cancelled_obligations: list[tuple[Any, str, str]] = []

    # -- lifecycle ----------------------------------------------------------

    async def start(self) -> None:
        """Enter the single Execution that owns timing for this env."""
        if self._started:
            return
        if not self._clock_initialized:
            self.dut.InitClock("clock")
            self._clock_initialized = True
        self.backend = ResponseUnitClockBackend(self.dut.GetXClock())
        try:
            self.execution = Execution(
                self.backend, agents=[Agent("response_unit", monitors={"sample": self.monitor.sampling})]
            )
            await self.execution.__aenter__()
        except Exception:
            self.execution = None
            self.backend.close()
            self.backend = None
            raise
        self._started = True
        self.driver.drive(CycleInputs())
        self.driver.drive_reset(0)
        self._last_snapshot = self.monitor.sample_now()

    async def close(self) -> None:
        """Close components/Execution first, then the backend."""
        if self._closed:
            return
        self._closed = True
        try:
            if self.execution is not None:
                await self.execution.__aexit__(None, None, None)
        finally:
            self.execution = None
            if self.backend is not None:
                self.backend.close()
                self.backend = None
            self._started = False

    async def __aenter__(self) -> "ResponseUnitEnv":
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    async def _ensure_started(self) -> None:
        if not self._started:
            await self.start()

    # -- timing -------------------------------------------------------------

    async def reset(self, cycles: int = 2) -> OutputSnapshot:
        """Assert reset for ``cycles`` rising edges, then release and settle.

        Reset never waives tracked obligations: settle or explicitly cancel
        them first so a bounded ``finish`` cannot be satisfied by a silent
        reset.  The call records the in-flight cancellation basis when the
        caller explicitly cancels obligations beforehand.
        """
        if self._obligations:
            raise OutstandingObligationError(
                "reset() would discard unsettled obligations: "
                f"{sorted(map(str, self._obligations))}; settle them or call "
                "cancel_obligations() first"
            )
        await self._ensure_started()
        await FallingEdge(self.clock)
        self.driver.drive(CycleInputs())
        self.driver.drive_reset(1)
        for _ in range(max(1, cycles)):
            await RisingEdge(self.clock)
        await FallingEdge(self.clock)
        self.driver.drive_reset(0)
        await RisingEdge(self.clock)
        snapshot = self._current_output_snapshot()
        self._last_snapshot = snapshot
        self._last_result = None
        return snapshot

    def _current_output_snapshot(self) -> OutputSnapshot:
        latest = self.monitor.latest
        if latest is not None:
            return latest
        return self.monitor.sample_now()

    async def step(self, inputs: CycleInputs | None = None) -> CycleResult:
        """Drive one cycle of inputs and advance exactly one rising edge.

        The returned ``outputs`` is the state the DUT presented during the
        cycle that just ended (pre-edge), while ``inputs`` are applied on the
        edge itself.  Register effects of ``inputs`` become visible in the
        ``outputs`` of the following ``step``.
        """
        await self._ensure_started()
        inputs = inputs or CycleInputs()
        await FallingEdge(self.clock)
        self.driver.drive(inputs)
        await RisingEdge(self.clock)
        outputs = self._current_output_snapshot()

        txrsp_fire = (
            outputs.txrsp
            if outputs.txrsp.valid and inputs.ready.txrsp
            else None
        )
        txdat_fire = (
            outputs.txdat
            if outputs.txdat.valid and inputs.ready.txdat
            else None
        )
        urgent_fire = (
            outputs.urgentRead
            if outputs.urgentRead.valid and inputs.ready.urgentRead
            else None
        )
        result = CycleResult(
            cycle=outputs.cycle,
            inputs=inputs,
            outputs=outputs,
            txrsp_fire=txrsp_fire,
            txdat_fire=txdat_fire,
            urgent_fire=urgent_fire,
        )
        self._last_snapshot = outputs
        self._last_result = result
        self.history.append(result)
        if txrsp_fire is not None:
            self._fire_log.append((result.cycle, "txrsp", txrsp_fire))
        if txdat_fire is not None:
            self._fire_log.append((result.cycle, "txdat", txdat_fire))
        if urgent_fire is not None:
            self._fire_log.append((result.cycle, "urgentRead", urgent_fire))
        return result

    async def run(self, sequence: Iterable[CycleInputs]) -> list[CycleResult]:
        """Advance one edge per supplied cycle without injecting other cycles."""
        return [await self.step(cycle_inputs) for cycle_inputs in sequence]

    async def idle(
        self, cycles: int = 1, ready: ReadyLevels | None = None
    ) -> list[CycleResult]:
        """Advance ``cycles`` idle cycles, optionally holding ready levels."""
        ready = ready or ReadyLevels()
        return [await self.step(CycleInputs(ready=ready)) for _ in range(cycles)]

    async def observe(self) -> OutputSnapshot:
        """Sample the current combinational outputs without advancing time."""
        await self._ensure_started()
        return self.monitor.sample_now()

    async def send(self, inputs: CycleInputs) -> CycleResult:
        return await self.step(inputs)

    # -- observation log ----------------------------------------------------

    def fires(
        self, channel: str | None = None
    ) -> list[tuple[int, str, Any]]:
        """Recorded handshakes as ``(cycle, channel, payload)``.

        ``channel`` selects one of ``txrsp``, ``txdat`` or ``urgentRead``;
        ``None`` returns every recorded handshake in edge order.
        """
        if channel is None:
            return list(self._fire_log)
        return [entry for entry in self._fire_log if entry[1] == channel]

    # -- comparison ---------------------------------------------------------

    def compare(self, matrix_id: str, *, expected: Any, actual: Any) -> None:
        """Compare through the supplied ``ut_check`` or a local Scoreboard."""
        if self.check is not None:
            self.check(matrix_id, expected=expected, actual=actual)
        else:
            self.scoreboard.check(expected=expected, actual=actual)

    def _mask_to_readable(self, records: dict[str, Any]) -> dict[str, Any]:
        """Mask record values to the readable width of the current binding.

        The readable width comes from the binding metadata, never from a
        constant, so a field restored to specification width is compared at
        full width automatically.  Only fields narrower than their spec width
        are masked; width gaps are reported separately by ``width_gaps()``.
        """
        masked = copy.deepcopy(records)
        for key, entry in self.binder.width_review.items():
            actual_width = entry["actual_width"]
            if actual_width >= entry["spec_width"]:
                continue
            channel, field_name = key.split(".", 1)
            mask = (1 << actual_width) - 1 if actual_width > 0 else 0
            if channel.startswith("respinfo_"):
                index = int(channel.split("_", 1)[1])
                slot = masked["respinfo"][index]
                if field_name in slot:
                    slot[field_name] &= mask
            elif channel in masked and field_name in masked[channel]:
                masked[channel][field_name] &= mask
        return masked

    def compare_snapshot(
        self,
        matrix_id: str,
        *,
        expected: OutputSnapshot,
        actual: OutputSnapshot,
    ) -> None:
        """Compare every decoded output field of two snapshots.

        Width gaps are reported separately by ``width_gaps()`` and never block
        the comparison: a narrower field compares its readable bits, while a
        field restored to specification width is compared in full.  Payload
        fields of invalid channels/slots are don't-care and are blanked on both
        sides; ``valid`` and the identity/payload of every valid response are
        always compared.
        """
        expected_records = mask_invalid_payload(
            self._mask_to_readable(snapshot_records(expected))
        )
        actual_records = mask_invalid_payload(
            self._mask_to_readable(snapshot_records(actual))
        )
        self.compare(matrix_id, expected=expected_records, actual=actual_records)

    def wide(self, expected_snapshot: OutputSnapshot, actual_snapshot: OutputSnapshot):
        """Return expected/actual record pairs for direct inspection."""
        return (
            mask_invalid_payload(
                self._mask_to_readable(snapshot_records(expected_snapshot))
            ),
            mask_invalid_payload(
                self._mask_to_readable(snapshot_records(actual_snapshot))
            ),
        )

    def width_gaps(self) -> list[dict[str, Any]]:
        """List spec/actual width mismatches discovered at binding time."""
        return self.binder.width_mismatches()

    def width_report(self) -> dict[str, dict[str, Any]]:
        return dict(self.binder.width_review)

    # -- obligations / completion ------------------------------------------

    def add_obligation(self, key: Any, description: str = "") -> None:
        """Record a response obligation for an accepted request."""
        if key in self._obligations:
            raise ValueError(f"duplicate obligation key: {key!r}")
        self._obligations[key] = description or str(key)

    def satisfy(self, key: Any) -> None:
        """Mark one previously recorded obligation as compared/settled."""
        if key not in self._obligations:
            raise KeyError(f"unknown obligation key: {key!r}")
        description = self._obligations.pop(key)
        self.completed_obligations.append((key, description))

    def cancel_obligations(self, reason: str = "") -> dict[Any, str]:
        """Explicitly drop tracked obligations (e.g. a documented reset)."""
        dropped = dict(self._obligations)
        for key, description in dropped.items():
            self.cancelled_obligations.append((key, description, reason))
        self._obligations.clear()
        return dropped

    @property
    def outstanding(self) -> dict[Any, str]:
        return dict(self._obligations)

    async def finish(
        self,
        *,
        timeout_cycles: int = 0,
        observe_cycles: int = 0,
        ready: ReadyLevels | None = None,
    ) -> OutputSnapshot:
        """Settle all obligations within a bounded window, then observe."""
        ready = ready or ReadyLevels()
        for _ in range(max(0, timeout_cycles)):
            if not self._obligations:
                break
            await self.step(CycleInputs(ready=ready))
        if self._obligations:
            raise OutstandingObligationError(
                "unsettled obligations after bounded finish: "
                f"{sorted(map(str, self._obligations))}"
            )
        for _ in range(max(0, observe_cycles)):
            await self.step(CycleInputs(ready=ready))
        return self._last_snapshot

    # -- public transaction API -------------------------------------------

    def request(self, kind: str, **fields: Any) -> Request:
        """Construct and strictly validate one transaction request."""
        return Request.build(kind, **fields)

    async def offer(self, request: Request) -> OfferReceipt:
        """Drive one validated request for the next rising edge.

        ``OfferReceipt`` records that the inputs were driven; it is *not*
        acceptance.  The effect of the request appears in the next snapshot.
        """
        if not isinstance(request, Request):
            raise IllegalValueError(
                "offer() requires a Request built with env.request(); "
                f"got {type(request).__name__}"
            )
        await self._ensure_started()
        result = await self.step(request.to_cycle_inputs())
        return OfferReceipt(
            request=request,
            cycle=result.cycle,
            inputs=result.inputs,
            snapshot=result.outputs,
        )

    async def await_accept(
        self, receipt: OfferReceipt, *, timeout_cycles: int = 0
    ) -> Acceptance:
        """Observe whether the DUT consumed an offered request.

        The effect of an offer is visible in the next snapshot, so at least one
        idle cycle (ready held low, so no response is consumed) is always
        observed.  ``timeout_cycles`` allows additional bounded idle cycles.
        """
        if not isinstance(receipt, OfferReceipt):
            raise IllegalValueError(
                "await_accept() requires an OfferReceipt from offer(); "
                f"got {type(receipt).__name__}"
            )
        if timeout_cycles < 0:
            raise IllegalValueError("timeout_cycles must be >= 0")
        last: CycleResult | None = None
        for _ in range(1 + timeout_cycles):
            last = await self.step(CycleInputs())
            accepted, slot, observable, reason = classify_acceptance(
                receipt.request, receipt.snapshot, last.outputs
            )
            if accepted:
                return Acceptance(
                    request=receipt.request,
                    accepted=True,
                    slot=slot,
                    cycle=last.cycle,
                    snapshot=last.outputs,
                    precondition_observable=observable,
                    reason=reason,
                )
        assert last is not None
        accepted, slot, observable, reason = classify_acceptance(
            receipt.request, receipt.snapshot, last.outputs
        )
        return Acceptance(
            request=receipt.request,
            accepted=accepted,
            slot=slot,
            cycle=last.cycle,
            snapshot=last.outputs,
            precondition_observable=observable,
            reason=reason,
        )

    async def await_response(
        self,
        channel: str,
        *,
        timeout_cycles: int = 8,
        ready: ReadyLevels | int | None = None,
        obligation: Any = None,
    ) -> ResponseRecord:
        """Return the first ready/valid handshake on ``channel``.

        ``ready`` defaults to ready=1 on ``channel`` only (all other ready
        levels stay 0), so the call cannot handshake another channel.  The
        first valid response is returned regardless of its value; if no
        handshake is observed within ``timeout_cycles`` a bounded
        ``ResponseTimeout`` is raised.  When ``obligation`` is given it is
        settled only after the response was actually observed.
        """
        if channel not in RESPONSE_FIELDS:
            raise IllegalValueError(
                f"unknown response channel {channel!r}; expected one of "
                f"{tuple(RESPONSE_FIELDS)}"
            )
        if timeout_cycles < 1:
            raise IllegalValueError("timeout_cycles must be >= 1")
        if ready is None:
            ready_levels = ReadyLevels(**{channel: 1})
        elif isinstance(ready, ReadyLevels):
            ready_levels = ready
        elif type(ready) is int:
            ready_levels = ReadyLevels(**{channel: ready})
        else:
            raise IllegalValueError(
                "ready must be None, int 0/1 or ReadyLevels, "
                f"got {type(ready).__name__}"
            )
        spec_widths = self.spec_widths()
        for _ in range(timeout_cycles):
            result = await self.step(CycleInputs(ready=ready_levels))
            fire = result.fires().get(channel)
            if fire is None:
                continue
            sampled = {
                name: result.outputs.widths[f"{channel}.{name}"]
                for name in RESPONSE_FIELDS[channel]
            }
            spec = {
                name: spec_widths[f"{channel}.{name}"]
                for name in RESPONSE_FIELDS[channel]
            }
            gaps = tuple(
                (f"{channel}.{name}", spec[name], sampled[name])
                for name in RESPONSE_FIELDS[channel]
                if sampled[name] != spec[name]
            )
            if obligation is not None:
                self.satisfy(obligation)
            return ResponseRecord(
                channel=channel,
                cycle=result.cycle,
                payload=fire,
                snapshot=result.outputs,
                sampled_widths=MappingProxyType(sampled),
                spec_widths=MappingProxyType(spec),
                width_gaps=gaps,
            )
        raise ResponseTimeout(
            f"no {channel} handshake within {timeout_cycles} cycles "
            f"(ready={ready_levels})"
        )

    async def await_completion(
        self,
        slots: Iterable[int],
        *,
        timeout_cycles: int = 8,
    ) -> Completion:
        """Observe accepted slots released within a bounded window.

        Every target slot must have been observed valid earlier in this case,
        so an always-invalid slot cannot masquerade as released.  A slot is
        complete when ``respInfo valid == 0`` is observed for two consecutive
        snapshots: the first is the combinational ``will_free`` suppression,
        the second confirms the cleared register (FC-ALLOC-FREE).
        """
        slot_list = tuple(int(slot) for slot in slots)
        if not slot_list:
            raise IllegalValueError("await_completion() requires at least one slot")
        if len(set(slot_list)) != len(slot_list):
            raise IllegalValueError(f"duplicate slots in {slot_list!r}")
        for slot in slot_list:
            if not 0 <= slot < 16:
                raise IllegalValueError(f"slot {slot} outside 0..15")
        if timeout_cycles < 1:
            raise IllegalValueError("timeout_cycles must be >= 1")
        for slot in slot_list:
            observed_valid = any(
                snap.respinfo.slot(slot).valid for snap in self.monitor.history
            )
            if not observed_valid:
                raise IllegalValueError(
                    f"slot {slot} has never been observed valid; "
                    "cannot check its release"
                )
        consecutive = {slot: 0 for slot in slot_list}
        last: OutputSnapshot = self._last_snapshot
        for _ in range(timeout_cycles):
            result = await self.step(CycleInputs())
            last = result.outputs
            for slot in slot_list:
                if last.respinfo.slot(slot).valid == 0:
                    consecutive[slot] += 1
                else:
                    consecutive[slot] = 0
            if all(count >= 2 for count in consecutive.values()):
                return Completion(
                    completed=True,
                    cycle=last.cycle,
                    snapshot=last,
                    slots=slot_list,
                    outstanding=tuple(str(key) for key in self._obligations),
                    reason=(
                        "slot(s) "
                        + ", ".join(str(slot) for slot in slot_list)
                        + " observed invalid for two consecutive snapshots "
                        "after being valid"
                    ),
                )
        pending = [slot for slot, count in consecutive.items() if count < 2]
        raise CompletionTimeout(
            f"slot(s) {pending} not observed released within {timeout_cycles} "
            f"cycles; last respInfo valid mask=0x{last.respinfo.valid_mask:x}"
        )

    def check_response(
        self,
        matrix_id: str,
        *,
        expected: ExpectedResponse,
        record: ResponseRecord,
    ) -> None:
        """Compare an independent spec-precision expectation to a response record.

        The expected object is never masked in place: only the comparison copy
        is limited to the readable width of this build.  A narrower sampled
        port is reported by ``ResponseRecord.width_gaps`` rather than hidden.
        """
        if not isinstance(expected, ExpectedResponse):
            raise IllegalValueError("expected must be an ExpectedResponse")
        if not isinstance(record, ResponseRecord):
            raise IllegalValueError(
                "record must be a ResponseRecord from await_response()"
            )
        if expected.channel != record.channel:
            raise IllegalValueError(
                f"expected channel {expected.channel!r} != "
                f"record channel {record.channel!r}"
            )
        exp_fields: dict[str, int] = {}
        act_fields: dict[str, int] = {}
        for name, exp_value in expected.fields.items():
            actual_value = getattr(record.payload, name)
            readable = min(record.sampled_widths[name], record.spec_widths[name])
            mask = (1 << readable) - 1 if readable > 0 else 0
            exp_fields[name] = exp_value & mask
            act_fields[name] = actual_value & mask
        self.compare(matrix_id, expected=exp_fields, actual=act_fields)

    def check_respinfo_slot(
        self,
        matrix_id: str,
        *,
        expected: ExpectedRespInfo,
        snapshot: OutputSnapshot,
        slot: int,
    ) -> None:
        """Compare one slot's respInfo fields to a spec-precision expectation."""
        if not isinstance(expected, ExpectedRespInfo):
            raise IllegalValueError("expected must be an ExpectedRespInfo")
        if not 0 <= slot < 16:
            raise IllegalValueError(f"slot {slot} outside 0..15")
        actual_slot = snapshot.respinfo.slot(slot)
        spec_widths = self.spec_widths()
        exp_fields: dict[str, int] = {}
        act_fields: dict[str, int] = {}
        for name, exp_value in expected.as_dict().items():
            actual_value = getattr(actual_slot, name)
            sampled = snapshot.widths[f"respinfo_{slot}.{name}"]
            spec = spec_widths[f"respinfo_{slot}.{name}"]
            readable = min(sampled, spec)
            mask = (1 << readable) - 1 if readable > 0 else 0
            exp_fields[name] = exp_value & mask
            act_fields[name] = actual_value & mask
        self.compare(matrix_id, expected=exp_fields, actual=act_fields)

    # -- misc ---------------------------------------------------------------

    @staticmethod
    def spec_widths() -> dict[str, int]:
        return {
            **spec_widths(INPUT_SCHEMAS),
            **spec_widths(OUTPUT_SCHEMAS),
        }
