"""LoadUnitS3 transaction environment package.

Layers:
* bundle.py    - validated Toffee Bundle over the real exported 383 ports
* driver.py    - single-owner input driver (unique driver per pin)
* monitor.py   - immutable per-phase snapshots via Toffee SamplingMonitor
* semantics.py - independent input-derived expected outputs (inferred/open)
* coverage_adapter.py - formal coverage snapshot derivation after comparison
* transactions.py - stable request/issue/accept/response/complete/finish API,
  field/domain/identity validation and minimal independent criteria
* __init__.py  - LoadUnitS3Env assembly and root fixture surface

The environment owns one Execution with XCommClockBackend(dut.GetXClock());
tests describe transactions through env methods and never drive/poll physical
pins directly.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Any, Mapping

from toffee import Execution, XCommClockBackend

from checker import LoadUnitS3Checker
from coverage import AuxiliaryCoverage, LoadUnitS3Coverage

from .bundle import (
    BundleContractError,
    ClaimConflictError,
    ClockOwnershipError,
    DirectionMismatchError,
    DuplicatePortError,
    ExtraPortError,
    IllegalDriveError,
    LoadUnitS3Bundle,
    MissingFieldError,
    MissingPortError,
    OwnershipError,
    OwnershipRegistry,
    PortSpec,
    UnknownPortError,
    ValueRangeError,
    WidthMismatchError,
    build_channel_schema,
    classify_port,
    parse_rtl_ports,
)
from .coverage_adapter import (
    HistoryState,
    build_all_snapshots,
    build_domain_snapshot,
    build_reg_snapshot,
)
from .driver import LoadUnitS3InputDriver
from .monitor import CycleSnapshot, LoadUnitS3Monitor
from .semantics import UnknownSignalValue, derived_inputs, expected_comb_outputs
from .transactions import (
    AcceptedTransaction,
    ApiTransactionLedger,
    IllegalInputDomainError,
    IndependentExpectation,
    IssuedTransaction,
    LEGAL_DOMAIN_BASIS,
    LoadUnitS3Request,
    MINIMAL_WRITEBACK_PIPE_IN,
    MissingTransactionFieldError,
    OPEN_LEGAL_DOMAIN_RESIDUALS,
    RequestSchema,
    TransactionError,
    TransactionIdentity,
    TransactionProtocolError,
    TransactionResponse,
    UnknownTransactionFieldError,
    minimal_legal_expectation,
    minimal_legal_request,
    validate_legal_domain,
)


class LoadUnitS3Env:
    """Single-Execution environment for the real LoadUnitS3 native DUT."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.bundle = LoadUnitS3Bundle(dut)
        self.ownership = OwnershipRegistry()
        self.ownership.claim("xclock_backend", self.bundle.clock_ports)
        # The clock pin is added to the XClock; XClock/backend is its unique owner.
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(dut.GetXClock())
        self.driver = LoadUnitS3InputDriver(self.bundle, self.ownership)
        self.monitor = LoadUnitS3Monitor(dut, self.bundle)
        self.coverage = LoadUnitS3Coverage()
        self.aux_coverage = AuxiliaryCoverage()
        self.checker = LoadUnitS3Checker(coverage=self.coverage)
        self.history = HistoryState()
        self._execution: Execution | None = None
        self._entered = False
        self.cycle_count = 0
        self.comb_count = 0
        self.schema = RequestSchema(self.bundle)
        self.api_ledger = ApiTransactionLedger()
        self._next_uid = 1
        self._api_records: dict[int, dict[str, Any]] = {}

    async def __aenter__(self) -> "LoadUnitS3Env":
        if self._entered:
            raise RuntimeError("LoadUnitS3Env cannot be entered twice")
        execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=self.monitor.monitors,
        )
        await execution.__aenter__()
        self._execution = execution
        self._entered = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        if not self._entered:
            return
        self._entered = False
        execution, self._execution = self._execution, None
        try:
            await execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._execution = None

    def idle(self, **overrides: int) -> dict[str, int]:
        """Explicit complete idle input mapping with named overrides."""
        values = self.bundle.idle_inputs()
        for name, value in overrides.items():
            if name not in values:
                raise UnknownPortError(f"unknown or non-drivable input override: {name}")
            values[name] = value
        return values

    def _expected_comb(self, inputs: Mapping[str, Any]) -> dict[str, int]:
        expected = expected_comb_outputs(inputs)
        return {
            name: value
            for name, value in expected.items()
            if not name.startswith("io_pipeOut_")
        }

    # ------------------------------------------------------------------
    # Stable transaction API: request -> issue -> accept -> response/complete -> finish
    # ------------------------------------------------------------------
    def request(
        self,
        *,
        inputs: Mapping[str, Any] | None = None,
        base: LoadUnitS3Request | None = None,
        identity: TransactionIdentity | Mapping[str, Any] | None = None,
        check_domain: bool = True,
        **channels: Any,
    ) -> LoadUnitS3Request:
        """Build a complete validated request without touching DUT pins.

        * inputs=... requires every drivable input field; unknown/missing fields,
          output/clock drives and width violations raise.
        * base=request reuses an explicit existing complete request and applies
          channel/scalar overrides; all override keys are validated.
        * otherwise the explicit zero template is the baseline and every override
          key is validated; pipe_in valid=1 requires identity fields explicitly.
        """
        declared = TransactionIdentity.coerce(identity)
        if inputs is not None and (base is not None or channels):
            raise TransactionProtocolError(
                "request(inputs=...) cannot be combined with base or channel overrides"
            )
        if inputs is not None:
            return self.schema.from_port_mapping(
                inputs,
                source="env.request(inputs=...)",
                declared_identity=declared,
                check_domain=check_domain,
            )
        base_values = base.inputs if base is not None else None
        return self.schema.build_from_channels(
            base_values,
            channels,
            source="env.request(base=...)" if base is not None else "env.request",
            declared_identity=declared,
            check_domain=check_domain,
            require_active_identity=(base is None),
        )

    def minimal_legal_request(self, kind: str = "writeback") -> LoadUnitS3Request:
        """Return the canonical minimal legal transaction (writeback|pipe_out)."""
        return minimal_legal_request(self.schema, kind)

    def minimal_legal_expectation(self, kind: str = "writeback") -> IndependentExpectation:
        """Return hand-derived fixed/property criteria independent of DUT outputs."""
        return minimal_legal_expectation(kind)

    def legal_domain_residuals(self) -> tuple[str, ...]:
        """Unconfirmed producer/legal-domain items that this API cannot enforce."""
        return OPEN_LEGAL_DOMAIN_RESIDUALS

    def _validate_request(self, request: LoadUnitS3Request) -> dict[str, int]:
        if not isinstance(request, LoadUnitS3Request):
            raise TransactionProtocolError(
                "env.issue/submit requires a LoadUnitS3Request; build one with env.request(...)"
            )
        complete = self.bundle.validate_inputs_complete(dict(request.inputs))
        validate_legal_domain(complete)
        return complete

    async def issue(
        self,
        request: LoadUnitS3Request,
        *,
        check: bool = True,
        checkpoint: str = "C-API",
    ) -> IssuedTransaction:
        """Validate, drive one complete request and compare the comb snapshot.

        This does not advance the clock and does not manufacture a response.
        """
        complete = self._validate_request(request)
        self.driver.drive(complete, complete=True)
        comb = await self.monitor.next_comb()
        if check:
            self.checker.check(
                checkpoint=checkpoint + ".comb",
                expected=self._expected_comb(comb.inputs),
                actual=comb.outputs,
            )
        self.checker.check_held_pipeout_bits(
            comb, checkpoint=checkpoint + ".comb_pipeout_hold"
        )
        d = derived_inputs(comb.inputs)
        pipe_in_offered = bool(d["pipe_in_valid"])
        uid = self._next_uid
        self._next_uid += 1
        handle = IssuedTransaction(
            uid=uid,
            request=request,
            identity=request.identity() if pipe_in_offered else None,
            comb=comb,
            offered=True,
            pipe_in_offered=pipe_in_offered,
            fast_replay_offered=bool(d["fast_replay_valid"]),
            fast_replay_accepted=bool(d["fast_replay_accepted"]),
        )
        self._api_records[uid] = {
            "state": "issued",
            "issued": handle,
            "accepted": None,
            "response": None,
        }
        self.api_ledger.record_issue(uid)
        return handle

    async def accept(
        self,
        issued: IssuedTransaction,
        *,
        compare_pipeout: bool = True,
        sample_coverage: bool = True,
    ) -> AcceptedTransaction:
        """Advance the owned Execution by one rising edge and accept/capture it.

        The edge snapshot, independent comparison and completion-obligation
        checks run before coverage sampling.  Acceptance is distinct from
        response completion; completed/cancelled/idle flags are recorded.
        """
        if not isinstance(issued, IssuedTransaction):
            raise TransactionProtocolError(
                "env.accept requires an IssuedTransaction returned by env.issue"
            )
        record = self._api_records.get(issued.uid)
        if record is None or record.get("issued") is not issued or record["state"] != "issued":
            raise TransactionProtocolError(
                f"transaction uid {issued.uid} is unknown or was already accepted"
            )
        self.driver.commit_cycle()
        edge = await self.monitor.next_edge()
        d = self.checker.observe_cycle(issued.comb, edge, compare_pipeout=compare_pipeout)
        if sample_coverage:
            self._sample_coverage(issued.comb, edge, d)
        self.history.update(issued.comb, edge)
        self.cycle_count += 1
        self.comb_count += 1

        pipe_in_offered = bool(d["pipe_in_valid"])
        expected_pipe_out_valid = int(d["pipe_out_valid_next"])
        pipe_out_valid = int(edge.outputs["io_pipeOut_valid"])
        completed = bool(pipe_in_offered and expected_pipe_out_valid and pipe_out_valid == 1)
        cancelled = bool(pipe_in_offered and not expected_pipe_out_valid)
        idle_cycle = not pipe_in_offered
        accepted = AcceptedTransaction(
            uid=issued.uid,
            request=issued.request,
            identity=issued.identity,
            comb=issued.comb,
            edge=edge,
            offered=issued.offered,
            pipe_in_offered=pipe_in_offered,
            accepted=True,
            completed=completed,
            cancelled=cancelled,
            idle_cycle=idle_cycle,
            expected_pipe_out_valid=expected_pipe_out_valid,
            pipe_out_valid=pipe_out_valid,
            fast_replay_offered=bool(d["fast_replay_valid"]),
            fast_replay_accepted=bool(d["fast_replay_accepted"]),
            derived=MappingProxyType(dict(d)),
        )
        record["accepted"] = accepted
        record["state"] = "accepted"
        self.api_ledger.record_accept(issued.uid)
        return accepted

    def response(
        self,
        handle: IssuedTransaction | AcceptedTransaction | TransactionResponse,
    ) -> TransactionResponse:
        """Return the typed response for an accepted transaction and close it."""
        if isinstance(handle, TransactionResponse):
            return handle
        if isinstance(handle, IssuedTransaction):
            record = self._api_records.get(handle.uid)
            if record is not None and record["state"] in ("accepted", "resolved"):
                handle = record["accepted"]
            else:
                raise TransactionProtocolError(
                    f"response requested before accept for transaction uid {handle.uid}"
                )
        if not isinstance(handle, AcceptedTransaction):
            raise TransactionProtocolError(
                "env.response requires a handle returned by env.issue/accept"
            )
        record = self._api_records.get(handle.uid)
        if record is None or record.get("accepted") is not handle:
            raise TransactionProtocolError(
                f"unknown accepted transaction uid {handle.uid}"
            )
        cached = record.get("response")
        if cached is not None:
            return cached
        if handle.completed:
            pipe_out = MappingProxyType(
                {
                    name: value
                    for name, value in handle.edge_outputs.items()
                    if name.startswith("io_pipeOut_bits_")
                }
            )
            state = "completed"
        else:
            pipe_out = MappingProxyType({})
            state = "cancelled" if handle.cancelled else "idle"
        result = TransactionResponse(
            uid=handle.uid,
            request=handle.request,
            identity=handle.identity,
            accepted=True,
            offered=handle.offered,
            pipe_in_offered=handle.pipe_in_offered,
            completed=handle.completed,
            cancelled=handle.cancelled,
            idle_cycle=handle.idle_cycle,
            pipe_out_valid=handle.pipe_out_valid,
            pipe_out=pipe_out,
            comb_outputs=handle.comb_outputs,
            edge_outputs=handle.edge_outputs,
            comb=handle.comb,
            edge=handle.edge,
            fast_replay_offered=handle.fast_replay_offered,
            fast_replay_accepted=handle.fast_replay_accepted,
            state=state,
        )
        record["response"] = result
        record["state"] = "resolved"
        self.api_ledger.record_response(
            handle.uid,
            completed=handle.completed,
            cancelled=handle.cancelled,
            idle_cycle=handle.idle_cycle,
        )
        return result

    def complete(
        self,
        handle: IssuedTransaction | AcceptedTransaction | TransactionResponse,
    ) -> TransactionResponse:
        """Resolve an accepted transaction and require a terminal outcome."""
        result = self.response(handle)
        if not (result.completed or result.cancelled or result.idle_cycle):
            raise TransactionProtocolError(
                f"transaction uid {result.uid} has no terminal outcome"
            )
        return result

    async def submit(
        self,
        request: LoadUnitS3Request,
        *,
        check: bool = True,
        checkpoint: str = "C-API",
        compare_pipeout: bool = True,
        sample_coverage: bool = True,
    ) -> TransactionResponse:
        """Complete issue -> accept -> response for one request."""
        issued = await self.issue(request, check=check, checkpoint=checkpoint)
        accepted = await self.accept(
            issued,
            compare_pipeout=compare_pipeout,
            sample_coverage=sample_coverage,
        )
        return self.complete(accepted)

    def check_expectation(
        self,
        result: AcceptedTransaction | TransactionResponse,
        expectation: IndependentExpectation,
        *,
        checkpoint: str = "C-API.min",
    ) -> None:
        """Compare fixed/property criteria through the independent checker."""
        if isinstance(result, TransactionResponse):
            comb_outputs = result.comb_outputs
            edge_outputs = result.edge_outputs
        elif isinstance(result, AcceptedTransaction):
            comb_outputs = result.comb_outputs
            edge_outputs = result.edge_outputs
        else:
            raise TransactionProtocolError(
                "check_expectation requires AcceptedTransaction or TransactionResponse"
            )
        self.checker.check(
            checkpoint=checkpoint + ".comb",
            expected=expectation.comb,
            actual=comb_outputs,
        )
        self.checker.check(
            checkpoint=checkpoint + ".pipeOutValid",
            expected={"io_pipeOut_valid": expectation.pipe_out_valid},
            actual=edge_outputs,
        )
        if expectation.pipe_out_valid == 1 and not expectation.pipe_out:
            raise TransactionProtocolError(
                "expectation declares pipe_out_valid=1 without fixed pipe_out fields"
            )
        if expectation.pipe_out:
            self.checker.check(
                checkpoint=checkpoint + ".pipeOut",
                expected=expectation.pipe_out,
                actual=edge_outputs,
            )

    async def reset(self) -> None:
        """Apply a legal reset pulse and return to idle without extra responses."""
        # Assert reset while idle: async reset must clear pipeOutValid and suppress outputs.
        self.driver.drive(self.idle(reset=1), complete=True)
        comb_reset = await self.monitor.next_comb()
        self.checker.check(
            checkpoint="C-DOMAIN.reset_assert",
            expected={
                "io_pipeOut_valid": 0,
                "io_cancel": 0,
                "io_ldout_toRob_valid": 0,
                "io_vldout_toRob_valid": 0,
                "io_lqWrite_valid": 0,
                "io_fastReplay_valid": 0,
            },
            actual=comb_reset.outputs,
        )
        self.checker.check_held_pipeout_bits(
            comb_reset, checkpoint="C-REG.reset_assert_pipeout_bits"
        )
        self.coverage.sample_domain(
            build_domain_snapshot(comb_reset, self.history)
        )
        self.coverage.sample_reg(
            build_reg_snapshot(comb_reset, self.history)
        )
        self.driver.commit_cycle()
        self.history.update(comb_reset, None)
        self.comb_count += 1

        # Release reset and hold one idle combinational phase.
        self.driver.drive(self.idle(reset=0), complete=True)
        comb_idle = await self.monitor.next_comb()
        self.checker.check(
            checkpoint="C-DOMAIN.reset_release",
            expected={
                "io_pipeOut_valid": 0,
                "io_cancel": 0,
                "io_ldout_toRob_valid": 0,
                "io_vldout_toRob_valid": 0,
                "io_lqWrite_valid": 0,
                "io_fastReplay_valid": 0,
            },
            actual=comb_idle.outputs,
        )
        self.checker.check_held_pipeout_bits(
            comb_idle, checkpoint="C-REG.reset_release_pipeout_bits"
        )
        self.coverage.sample_domain(
            build_domain_snapshot(comb_idle, self.history)
        )
        self.coverage.sample_reg(
            build_reg_snapshot(comb_idle, self.history)
        )
        self.driver.commit_cycle()
        self.history.update(comb_idle, None)
        self.comb_count += 1

        # One idle rising edge settles pipeOutValid=0.
        edge_idle = await self.monitor.next_edge()
        self.checker.check(
            checkpoint="C-DOMAIN.idle_edge",
            expected={"io_pipeOut_valid": 0},
            actual=edge_idle.outputs,
        )
        self.checker.check_held_pipeout_bits(
            edge_idle, checkpoint="C-REG.reset_idle_edge_pipeout_bits"
        )
        self.coverage.sample_domain(
            build_domain_snapshot(edge_idle, self.history)
        )
        self.coverage.sample_reg(
            build_reg_snapshot(edge_idle, self.history)
        )
        self.history.update(comb_idle, edge_idle)
        self.cycle_count += 1

    async def comb_only(
        self,
        values: Mapping[str, Any] | None = None,
        *,
        check_comb: bool = True,
        sample_domain: bool = True,
        checkpoint: str = "C-COMB",
    ) -> CycleSnapshot:
        """Drive complete inputs, evaluate combinational outputs and compare.

        Used for asynchronous reset checks and pre-edge combinational observation.
        Does not advance the clock; pipeOutValid is left to the caller's explicit
        reset/register check.
        """
        if values is None:
            values = self.bundle.idle_inputs()
        self.driver.drive(values, complete=True)
        comb = await self.monitor.next_comb()
        if check_comb:
            expected = self._expected_comb(comb.inputs)
            # pipeOutValid is a registered/asynchronously-reset output; compare it
            # separately at the edge/reset checkpoint rather than as a comb output.
            expected.pop("io_pipeOut_valid", None)
            self.checker.check(
                checkpoint=checkpoint, expected=expected, actual=comb.outputs
            )
        self.checker.check_held_pipeout_bits(
            comb, checkpoint=checkpoint + ".pipeout_hold"
        )
        if sample_domain:
            self.coverage.sample_domain(
                build_domain_snapshot(comb, self.history)
            )
        self.driver.commit_cycle()
        self.history.update(comb, None)
        self.comb_count += 1
        return comb

    async def cycle(
        self,
        values: Mapping[str, Any] | None = None,
        *,
        check_comb: bool = True,
        sample_coverage: bool = True,
        checkpoint: str = "C-CYCLE",
    ) -> tuple[CycleSnapshot, CycleSnapshot]:
        """Run one legal cycle: drive -> comb snapshot/compare -> edge snapshot/compare."""
        if values is None:
            values = self.bundle.idle_inputs()
        self.driver.drive(values, complete=True)
        comb = await self.monitor.next_comb()
        if check_comb:
            self.checker.check(
                checkpoint=checkpoint + ".comb",
                expected=self._expected_comb(comb.inputs),
                actual=comb.outputs,
            )
        self.checker.check_held_pipeout_bits(
            comb, checkpoint=checkpoint + ".comb_pipeout_hold"
        )
        self.driver.commit_cycle()
        edge = await self.monitor.next_edge()
        d = self.checker.observe_cycle(comb, edge, compare_pipeout=check_comb)
        if sample_coverage:
            self._sample_coverage(comb, edge, d)
        self.history.update(comb, edge)
        self.cycle_count += 1
        self.comb_count += 1
        return comb, edge

    def _sample_coverage(
        self,
        comb: CycleSnapshot,
        edge: CycleSnapshot,
        d: Mapping[str, int],
    ) -> None:
        # Coverage sampling happens strictly after the independent comparison.
        if self.history.first_capture_seen or d["pipe_in_valid"]:
            snapshots = build_all_snapshots(edge, self.history)
            for key, snapshot in snapshots.items():
                self.coverage.sample(key, snapshot)
        else:
            self.coverage.sample_domain(
                build_domain_snapshot(edge, self.history)
            )

    async def finish(self) -> dict[str, Any]:
        """Check remaining obligations without resetting or fabricating responses."""
        if self.driver.pending_ports():
            raise RuntimeError(
                "driven inputs were not consumed before finish: "
                + ", ".join(self.driver.pending_ports())
            )
        self.api_ledger.finish()
        status = self.checker.finish()
        status["api"] = self.api_ledger.counters()
        return status


__all__ = [
    "BundleContractError",
    "ClaimConflictError",
    "ClockOwnershipError",
    "DirectionMismatchError",
    "DuplicatePortError",
    "ExtraPortError",
    "IllegalDriveError",
    "LoadUnitS3Bundle",
    "MissingFieldError",
    "MissingPortError",
    "OwnershipError",
    "OwnershipRegistry",
    "PortSpec",
    "UnknownPortError",
    "ValueRangeError",
    "WidthMismatchError",
    "build_channel_schema",
    "classify_port",
    "parse_rtl_ports",
    "CycleSnapshot",
    "LoadUnitS3Monitor",
    "LoadUnitS3InputDriver",
    "HistoryState",
    "build_all_snapshots",
    "build_domain_snapshot",
    "build_reg_snapshot",
    "UnknownSignalValue",
    "derived_inputs",
    "expected_comb_outputs",
    "TransactionError",
    "UnknownTransactionFieldError",
    "MissingTransactionFieldError",
    "IllegalInputDomainError",
    "TransactionProtocolError",
    "LEGAL_DOMAIN_BASIS",
    "OPEN_LEGAL_DOMAIN_RESIDUALS",
    "TransactionIdentity",
    "LoadUnitS3Request",
    "IndependentExpectation",
    "IssuedTransaction",
    "AcceptedTransaction",
    "TransactionResponse",
    "ApiTransactionLedger",
    "RequestSchema",
    "validate_legal_domain",
    "minimal_legal_request",
    "minimal_legal_expectation",
    "MINIMAL_WRITEBACK_PIPE_IN",
    "LoadUnitS3Env",
];
