"""ExceptionInfoGen ToffeeUT environment.

Responsibilities:
- Bind actual DUT ports through validated Bundle.bind schemas (ports.py).
- Own the single timing Execution/XCommClockBackend and the input driver and
  rising-edge sampling monitor.
- Provide a stable transaction-level API (issue_request/wait_accepted/
  wait_response/finish plus reset/cycle/idle/apply_csr) so tests do not touch
  physical pins or add extra Step calls inside Execution.
- Compare every deterministic cycle output against the independent model in
  model.py, using Toffee Scoreboard/ut_check.
- Expose the formal coverage model from coverage.py for unique-path sampling.

Basis: derive mode.  No independent ExceptionInfoGen behavior contract was
present at startup (documents: {}), so all behavioral expectations remain
inferred/open.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Optional

from toffee import (
    AsyncDriver,
    Bundle,
    CombStable,
    Execution,
    RisingEdge,
    SamplingMonitor,
    XCommClockBackend,
)

from ut_project.checker import ExceptionInfoGenChecker
from ut_project.coverage import FormalCoverageModel, sample_group
from ut_project.model import ExceptionInfoGenModel, need_flush
from ut_project.ports import (
    EXPORTED_EXCEPTION_VEC_BITS,
    OPTIONAL_REQUEST_FIELDS,
    OUTPUT_PORT_NAMES,
    OUTPUT_SPEC_WIDTHS,
    PORT_CONSTANT_FIELDS,
    REQUEST_PORT_COUNT,
    TOP_LEVEL_INPUT_NAMES,
    ExceptionInfoGenPorts,
    build_bindings,
    discover_actual_pins,
    pin_width,
)
from ut_project.transactions import (
    AcceptanceRecord,
    Csr,
    CycleInput,
    ExpectedOutput,
    MASK64,
    OutputSnapshot,
    Redirect,
    Request,
    RequestHandle,
    ResponseRecord,
    RobPtr,
)


@dataclass(frozen=True)
class RawCycleSample:
    """Immutable same-edge capture of all input and output bundles."""

    inputs: Any
    outputs: Any


class ExceptionInfoGenDriver(AsyncDriver):
    """Own all non-clock input pins and drive whole cycles or CSR-only updates."""

    def __init__(self, clock: Any, ports: ExceptionInfoGenPorts):
        self.clock = clock
        self.ports = ports
        self._current_values = self._encode_cycle(CycleInput())
        signals = tuple(ports.actual_pins[name] for name in ports.drive_pin_names)
        # Input pins default to Rise write mode in the Picker wrapper; drive them
        # immediately so values are stable before the sampling rising edge.
        for pin in signals:
            pin.AsImmWrite()
        super().__init__(signals, name="exceptioninfogen-input")

    def _encode_request(self, port: int, request: Optional[Request]) -> dict[str, Any]:
        meta = self.ports.request_meta[port]
        if request is None:
            req = Request(port=port, valid=0)
        else:
            req = request
        bits: dict[str, Any] = {
            "robIdx": {
                "flag": req.robIdx.flag,
                "value": req.robIdx.value,
                "isFormer": req.robIdx.isFormer,
            },
            "exceptionVec": {
                f"b{bit}": (req.exceptionVec >> bit) & 1
                for bit in meta["exceptionVec_bits"]
            },
            "vaddr": req.vaddr,
        }
        for field_name in meta["exported_optional_fields"]:
            bits[field_name] = req.effective_field(field_name)
        return {"valid": req.valid, "bits": bits}

    def _encode_cycle(self, cycle: CycleInput) -> dict[str, Any]:
        by_port = {req.port: req for req in cycle.requests}
        values: dict[str, Any] = {
            "reset": cycle.reset,
            "redirect": {
                "valid": cycle.redirect.valid,
                "level": cycle.redirect.level,
                "robIdx": {
                    "flag": cycle.redirect.robIdx.flag,
                    "value": cycle.redirect.robIdx.value,
                    "isFormer": cycle.redirect.robIdx.isFormer,
                },
            },
            "csr": {
                "satp_mode": cycle.csr.satp_mode,
                "vsatp_mode": cycle.csr.vsatp_mode,
                "hgatp_mode": cycle.csr.hgatp_mode,
                "priv_virt": cycle.csr.priv_virt,
                "priv_dmode": cycle.csr.priv_dmode,
            },
            "req": {
                f"req_{port}": self._encode_request(port, by_port.get(port))
                for port in range(REQUEST_PORT_COUNT)
            },
        }
        return values

    async def _drive_one(self, request: CycleInput):
        values = self._encode_cycle(request)
        self._current_values = values
        self.ports.inputs.drive(values)
        accepted = await RisingEdge(self.clock)
        return accepted

    async def drive_comb(
        self,
        *,
        csr: Optional[Csr] = None,
        redirect: Optional[Redirect] = None,
        reset: Optional[int] = None,
    ):
        """Drive input fields without advancing a clock edge and settle combinational logic."""
        values = copy.deepcopy(self._current_values)
        if csr is not None:
            values["csr"] = {
                "satp_mode": csr.satp_mode,
                "vsatp_mode": csr.vsatp_mode,
                "hgatp_mode": csr.hgatp_mode,
                "priv_virt": csr.priv_virt,
                "priv_dmode": csr.priv_dmode,
            }
        if redirect is not None:
            values["redirect"] = {
                "valid": redirect.valid,
                "level": redirect.level,
                "robIdx": {
                    "flag": redirect.robIdx.flag,
                    "value": redirect.robIdx.value,
                    "isFormer": redirect.robIdx.isFormer,
                },
            }
        if reset is not None:
            values["reset"] = reset
        self._current_values = values
        self.ports.inputs.drive(values)
        return await CombStable()


class ExceptionInfoGenEnv:
    """Public transaction environment for one real ExceptionInfoGen DUT."""

    def __init__(self, dut: Any, *, ut_check=None, coverage_prefix: str = "ExceptionInfoGen"):
        self.dut = dut
        self.ut_check = ut_check
        self.ports = build_bindings(dut)
        # Public binding path: the same validated schema is bound via Bundle.bind.
        self.inputs = Bundle.bind(dut, self.ports.input_schema)
        self.outputs = Bundle.bind(dut, self.ports.output_schema)
        self.ports.inputs = self.inputs
        self.ports.outputs = self.outputs

        self.model = ExceptionInfoGenModel()
        self.checker = ExceptionInfoGenChecker(ut_check)
        self.coverage = FormalCoverageModel(prefix=coverage_prefix)

        self.backend: Optional[XCommClockBackend] = None
        self.execution: Optional[Execution] = None
        self.driver: Optional[ExceptionInfoGenDriver] = None
        self.monitor: Optional[SamplingMonitor] = None

        self._current_csr = Csr()
        self._current_redirect = Redirect()
        self._reset_asserted = False
        self._history: list[OutputSnapshot] = []
        self._expected_history: list[Optional[ExpectedOutput]] = []
        self._next_transaction_id = 0
        self._issued_handles: dict[int, RequestHandle] = {}
        self._pending_inputs: dict[int, tuple[CycleInput, Optional[str], bool]] = {}
        self._acceptance_records: dict[int, AcceptanceRecord] = {}
        self._response_records: dict[int, ResponseRecord] = {}
        self._comparison_count = 0
        self._skipped_unknown_count = 0
        self._entered = False

    async def __aenter__(self) -> "ExceptionInfoGenEnv":
        # Register the real clock pin with the DUT's XClock before arming triggers.
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.driver = ExceptionInfoGenDriver(self.dut.clock, self.ports)
        self.monitor = SamplingMonitor(
            RisingEdge(self.dut.clock),
            capture=lambda event: RawCycleSample(
                inputs=self.ports.inputs.sample(),
                outputs=self.ports.outputs.sample(),
            ),
        )
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        await self.execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            if self.execution is not None:
                await self.execution.__aexit__(exc_type, exc, tb)
        finally:
            if self.backend is not None:
                self.backend.close()
            self._entered = False

    # ------------------------------------------------------------------
    # Sampling / decoding
    # ------------------------------------------------------------------
    def _capture(self, event) -> RawCycleSample:
        return RawCycleSample(
            inputs=self.ports.inputs.sample(),
            outputs=self.ports.outputs.sample(),
        )

    @staticmethod
    def _logic_value_to_int(value: Any) -> int:
        # strict=True: never silently convert X/Z to zero.
        return int(value.as_int())

    def decode_outputs(self, outputs_value: Any, *, tick: Any = None, phase: Any = None) -> OutputSnapshot:
        widths: dict[str, int] = {}
        values: dict[str, int] = {}
        for field in ("vaddr", "gpaddr", "isForVSnonLeafPTE"):
            lv = outputs_value[field]
            widths[field] = int(lv.width)
            values[field] = self._logic_value_to_int(lv)
        return OutputSnapshot(
            vaddr=values["vaddr"],
            gpaddr=values["gpaddr"],
            isForVSnonLeafPTE=values["isForVSnonLeafPTE"],
            widths=widths,
            tick=tick,
            phase=phase,
            raw=outputs_value,
        )

    def _check_snapshot_widths(self, actual: OutputSnapshot) -> None:
        binding = self.ports.actual_output_widths
        for field, expected_width in binding.items():
            if field in actual.widths and actual.widths[field] != expected_width:
                raise RuntimeError(
                    f"output {field} sampled width {actual.widths[field]} != binding width "
                    f"{expected_width}; interface changed during run"
                )

    # ------------------------------------------------------------------
    # Transaction API
    # ------------------------------------------------------------------
    async def _clock_step(self, cycle: CycleInput) -> tuple[OutputSnapshot, Any]:
        if not self._entered:
            raise RuntimeError("ExceptionInfoGenEnv must be used inside its async context")
        await self.driver.send(cycle)
        transfer = await self.monitor.recv()
        sample = transfer.value
        if not isinstance(sample, RawCycleSample):
            raise RuntimeError(f"unexpected monitor capture type {type(sample)!r}")
        actual = self.decode_outputs(
            sample.outputs,
            tick=getattr(transfer.event, "tick", None),
            phase=getattr(transfer.event, "phase", None),
        )
        self._check_snapshot_widths(actual)
        return actual, transfer.event

    async def drive_cycle(
        self,
        cycle_input: CycleInput,
        *,
        matrix_id: Optional[str] = None,
        check: bool = True,
        coverage_snapshot: Optional[dict[str, Any]] = None,
    ) -> OutputSnapshot:
        """Drive one full cycle of inputs, sample the rising edge, update model and compare."""
        actual, _event = await self._clock_step(cycle_input)
        self.model.step(cycle_input)
        expected = self.model.expected_output(cycle_input.csr)
        self._current_csr = cycle_input.csr
        self._current_redirect = cycle_input.redirect
        self._reset_asserted = bool(cycle_input.reset)
        self._history.append(actual)
        self._expected_history.append(expected)

        if cycle_input.reset or expected is None:
            self._skipped_unknown_count += 1
        elif check:
            self.checker.check_output(
                expected,
                actual,
                matrix_id=matrix_id,
                context={"cycle": self.model.cycle_count, "tick": actual.tick},
            )
            self._comparison_count += 1

        if matrix_id is not None and coverage_snapshot is not None:
            group_key = matrix_id
            if group_key in self.coverage.groups:
                self.sample_coverage(group_key, coverage_snapshot)
        return actual

    async def idle(self, cycles: int = 1, *, matrix_id: Optional[str] = None, check: bool = True) -> OutputSnapshot:
        if cycles < 1:
            raise ValueError("cycles must be >= 1")
        last = None
        for _ in range(cycles):
            last = await self.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=self._current_csr, reset=0),
                matrix_id=matrix_id,
                check=check,
            )
        return last

    async def reset(self, cycles: int = 3) -> None:
        """Assert asynchronous reset, hold it across clock edges, then release between edges.

        Holding reset for 3 edges with defined idle inputs flushes the
        un-reset s1/s2/currentExcp registers to a known state while reset keeps
        currentValid cleared; this avoids relying on build-specific initial values.
        """
        if cycles < 1:
            raise ValueError("cycles must be >= 1")
        self._current_csr = Csr()
        self._current_redirect = Redirect()
        # Assert reset asynchronously before the next rising edge.
        await self.driver.drive_comb(reset=1)
        self.model.reset()
        self._reset_asserted = True
        for _ in range(cycles):
            await self.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=Csr(), reset=1),
                check=False,
            )
        # Release reset between edges without advancing the clock.
        await self.driver.drive_comb(reset=0)
        self._reset_asserted = False

    async def apply_csr(
        self,
        csr: Csr,
        *,
        matrix_id: Optional[str] = None,
        check: bool = True,
    ) -> OutputSnapshot:
        """Change CSR inputs combinationally without a clock edge and compare current output."""
        await self.driver.drive_comb(csr=csr)
        self._current_csr = csr
        actual = self.decode_outputs(self.ports.outputs.sample())
        self._check_snapshot_widths(actual)
        expected = self.model.expected_output(csr)
        if expected is not None and check:
            self.checker.check_output(
                expected,
                actual,
                matrix_id=matrix_id,
                context={"cycle": self.model.cycle_count, "combinational": True},
            )
            self._comparison_count += 1
        return actual

    async def apply_redirect_comb(self, redirect: Redirect) -> None:
        """Change redirect inputs combinationally (used by async/reset boundary sequences)."""
        await self.driver.drive_comb(redirect=redirect)
        self._current_redirect = redirect

    async def set_reset_async(self, level: int) -> None:
        """Drive reset between clock edges without advancing time."""
        await self.driver.drive_comb(reset=level)
        self._reset_asserted = bool(level)
        if level:
            self.model.reset()

    # ------------------------------------------------------------------
    # Public four-event transaction API
    # ------------------------------------------------------------------
    # 1) issue_request: request issued (validated, queued; no clock edge yet)
    # 2) wait_accepted: request accepted/rejected at the sampled rising edge
    # 3) wait_response: response returned at fixed T3 edge (sampled widths)
    # 4) finish: completion check of outstanding obligations
    def issue_request(
        self,
        request: Request,
        *,
        csr: Optional[Csr] = None,
        redirect: Optional[Redirect] = None,
        reset: int = 0,
        matrix_id: Optional[str] = None,
        check: bool = True,
    ) -> RequestHandle:
        """Event 1 (request issued): queue one validated request without stepping time.

        The input is validated here (legal ranges, unknown/missing fields and
        port constant constraints).  ``wait_accepted`` drives the queued cycle
        on the next rising edge; ``test`` code never touches physical pins.
        """
        if not isinstance(request, Request):
            raise TypeError("issue_request expects a Request transaction")
        chosen_csr = self._current_csr if csr is None else csr
        if not isinstance(chosen_csr, Csr):
            raise TypeError("csr must be a Csr transaction")
        chosen_redirect = Redirect() if redirect is None else redirect
        if not isinstance(chosen_redirect, Redirect):
            raise TypeError("redirect must be a Redirect transaction")
        cycle = CycleInput(
            requests=(request,),
            redirect=chosen_redirect,
            csr=chosen_csr,
            reset=reset,
        )
        tid = self._next_transaction_id
        self._next_transaction_id += 1
        handle = RequestHandle(
            transaction_id=tid,
            request=request,
            issued_cycle=self.model.cycle_count,
        )
        self._issued_handles[tid] = handle
        self._pending_inputs[tid] = (cycle, matrix_id, check)
        return handle

    async def wait_accepted(self, handle: RequestHandle) -> AcceptanceRecord:
        """Event 2 (request accepted): drive the issued cycle and sample its edge.

        Returns an immutable record distinguishing accepted vs rejected with
        reason (reset, valid=0, flush_filtered, no_exception).  Acceptance does
        not mean the response payload has returned.
        """
        if not isinstance(handle, RequestHandle):
            raise TypeError("wait_accepted expects a RequestHandle from issue_request")
        tid = handle.transaction_id
        if tid in self._acceptance_records:
            return self._acceptance_records[tid]
        if tid not in self._pending_inputs:
            raise ValueError(f"unknown or already consumed transaction id {tid}")
        cycle, matrix_id, check = self._pending_inputs.pop(tid)
        actual = await self.drive_cycle(
            cycle, matrix_id=matrix_id, check=check
        )
        request = handle.request
        has_exception = (request.exceptionVec & 0xFFFFFF) != 0
        flushed = bool(need_flush(request.robIdx, cycle.redirect))
        if cycle.reset:
            accepted = False
            reason = "reset_asserted"
        elif not request.valid:
            accepted = False
            reason = "valid=0"
        elif flushed:
            accepted = False
            reason = "flush_filtered"
        elif not has_exception:
            accepted = False
            reason = "no_exception"
        else:
            accepted = True
            reason = "sampled_admitted"
        record = AcceptanceRecord(
            transaction_id=tid,
            port=request.port,
            accepted=accepted,
            reason=reason,
            edge_cycle=self.model.cycle_count,
            accepted_cycle=self.model.cycle_count if accepted else None,
            tick=actual.tick,
            valid=bool(request.valid),
            has_exception=has_exception,
            flushed=flushed,
        )
        self._acceptance_records[tid] = record
        return record

    async def wait_response(
        self,
        handle: RequestHandle,
        *,
        matrix_id: Optional[str] = None,
        check: bool = True,
        observe_cycles: int = 0,
    ) -> ResponseRecord:
        """Event 3 (response returned): sample the fixed T3 response edge.

        Response values are recorded with the widths actually sampled from the
        DUT binding (``sampled_widths``); the independent expectation keeps
        full specification precision (``expected`` + ``spec_widths``).  The
        DUT has no output valid/ready handshake, so T3 is defined by the fixed
        3-stage pipeline contract (accepted edge + 2 subsequent edges).
        """
        if not isinstance(handle, RequestHandle):
            raise TypeError("wait_response expects a RequestHandle from issue_request")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be >= 0")
        tid = handle.transaction_id
        acceptance = self._acceptance_records.get(tid)
        if acceptance is None:
            raise RuntimeError(
                "wait_accepted must complete before wait_response"
            )
        if not acceptance.accepted or acceptance.accepted_cycle is None:
            raise ValueError(
                f"transaction {tid} was not accepted ({acceptance.reason}); "
                "it has no response obligation"
            )
        if tid in self._response_records:
            return self._response_records[tid]
        response_cycle = acceptance.accepted_cycle + 2
        drove_response = False
        while self.model.cycle_count < response_cycle:
            is_response = self.model.cycle_count + 1 == response_cycle
            await self.drive_cycle(
                CycleInput(
                    requests=(),
                    redirect=Redirect(),
                    csr=self._current_csr,
                    reset=0,
                ),
                matrix_id=matrix_id if is_response else None,
                check=check,
            )
            if is_response:
                drove_response = True
        actual = self._history[response_cycle - 1]
        expected = self._expected_history[response_cycle - 1]
        if not drove_response and matrix_id is not None and check and expected is not None:
            self.checker.check_output(
                expected,
                actual,
                matrix_id=matrix_id,
                context={
                    "cycle": response_cycle,
                    "transaction_id": tid,
                    "deferred_response": True,
                },
            )
            self._comparison_count += 1
        observed: list[OutputSnapshot] = []
        for _ in range(observe_cycles):
            observed.append(
                await self.drive_cycle(
                    CycleInput(
                        requests=(),
                        redirect=Redirect(),
                        csr=self._current_csr,
                        reset=0,
                    ),
                    check=check,
                )
            )
        observed_stable = (
            None
            if not observed
            else all(snap.as_tuple() == actual.as_tuple() for snap in observed)
        )
        record = ResponseRecord(
            transaction_id=tid,
            port=handle.port,
            actual=actual,
            expected=expected,
            sampled_widths=dict(actual.widths),
            spec_widths=dict(OUTPUT_SPEC_WIDTHS),
            accepted_cycle=acceptance.accepted_cycle,
            response_cycle=response_cycle,
            latency_cycles=response_cycle - acceptance.accepted_cycle,
            matrix_id=matrix_id,
            observed=tuple(observed),
            observed_stable=observed_stable,
        )
        self._response_records[tid] = record
        return record

    def expected_output(self, csr: Optional[Csr] = None) -> Optional[ExpectedOutput]:
        return self.model.expected_output(csr or self._current_csr)

    def check_widths(self, *, matrix_id: Optional[str] = None) -> dict[str, tuple[int, int]]:
        """Check output widths against the specification independently from values."""
        mismatches = self.ports.width_mismatches()
        self.checker.check_widths(
            self.ports.actual_output_widths,
            OUTPUT_SPEC_WIDTHS,
            matrix_id=matrix_id,
            context={"binding": self.ports.bind_info()},
        )
        return mismatches

    def bind_info(self) -> dict[str, Any]:
        return self.ports.bind_info()

    def sample_coverage(self, group_key: str, snapshot: dict[str, Any]):
        """Sample one formal coverage group with complete fields from coverage.py."""
        return sample_group(self.coverage.groups, group_key, snapshot)

    async def finish(
        self,
        *,
        timeout_cycles: int = 0,
        observe_cycles: int = 0,
        allow_outstanding: bool = False,
    ) -> dict[str, Any]:
        """Event 4 (completion): verify transaction obligations without extra stimulus.

        Does not advance the clock, inject idle cycles, reset, or fabricate
        responses.  Every issued handle must have an acceptance result and every
        accepted handle must have a sampled response record.
        """
        if observe_cycles != 0:
            raise ValueError(
                "finish does not advance clock or inject idle cycles automatically; "
                "call env.idle(cycles) explicitly for observation"
            )
        pending_issued = sorted(self._pending_inputs)
        pending_accepted = sorted(
            tid
            for tid, acceptance in self._acceptance_records.items()
            if acceptance.accepted and tid not in self._response_records
        )
        outstanding = len(pending_issued) + len(pending_accepted)
        result = {
            "completed": outstanding == 0,
            "outstanding": outstanding,
            "issued": len(self._issued_handles),
            "accepted": sum(
                1
                for acceptance in self._acceptance_records.values()
                if acceptance.accepted
            ),
            "rejected": sum(
                1
                for acceptance in self._acceptance_records.values()
                if not acceptance.accepted
            ),
            "responded": len(self._response_records),
            "pending_issued": tuple(pending_issued),
            "pending_accepted": tuple(pending_accepted),
            "compared": self._comparison_count,
            "skipped_unknown_or_reset": self._skipped_unknown_count,
            "cycles": self.model.cycle_count,
        }
        if outstanding and not allow_outstanding:
            raise RuntimeError(
                f"finish: {outstanding} outstanding transaction(s): "
                f"issued_not_accepted={pending_issued}, "
                f"accepted_without_response={pending_accepted}"
            )
        return result


__all__ = [
    "REQUEST_PORT_COUNT",
    "EXPORTED_EXCEPTION_VEC_BITS",
    "PORT_CONSTANT_FIELDS",
    "OPTIONAL_REQUEST_FIELDS",
    "OUTPUT_SPEC_WIDTHS",
    "OUTPUT_PORT_NAMES",
    "TOP_LEVEL_INPUT_NAMES",
    "ExceptionInfoGenPorts",
    "ExceptionInfoGenDriver",
    "ExceptionInfoGenEnv",
    "RequestHandle",
    "AcceptanceRecord",
    "ResponseRecord",
    "build_bindings",
    "discover_actual_pins",
    "pin_width",
]
