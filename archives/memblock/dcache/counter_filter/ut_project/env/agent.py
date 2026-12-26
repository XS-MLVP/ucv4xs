"""CounterFilter transaction environment: drivers, snapshot monitor, model and checker.

One `Execution` owns timing advancement through `XCommClockBackend(dut.GetXClock())`.
Channel drivers exclusively claim the `io_ld_in` and `io_query_*_req_*` input
fields; a separate reset driver owns `reset`; the clock pin is owned by the
backend.  A single `SamplingMonitor` triggered on `CombStable()` captures the
complete public-port snapshot after combinational settling.  The environment
consumes each snapshot once, compares all three query ports against the
independent model, then advances one rising edge and updates the model.

Transaction phases are explicit:

* request issue: transaction objects (`EnqBatch`/`QueryBatch`) are driven by
  the channel drivers; tests never touch raw pins;
* acceptance: `io_ld_in` is ValidIO without `ready`, so a valid port is
  accepted only at the rising edge (`enqueue`/`cycle_result` return the
  independent `EdgeResult` acceptance record); a query request is accepted
  combinationally in the same cycle;
* response: `query`/`evaluate` return the same-cycle compared responses for
  all three query ports; `cycle` returns the full compared pre-edge snapshot;
* finish/drain: `drain` advances a bounded number of real idle cycles until
  accepted entries expire; `finish` verifies conservation and accounting and
  never resets, fabricates responses, or advances unrequested cycles.

No method reads DUT internal state for expected values.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from toffee import ClockCycles, CombStable, Execution, Field, RisingEdge, XCommClockBackend

from checker import CheckSummary, CounterFilterChecker
from coverage import QueryObservation, create_coverage
from env.bundle import (
    EXPECTED_PORT_NAMES,
    INPUT_PORT_NAMES,
    PORT_SPECS,
    PORTS_BY_NAME,
    PortOwnership,
    bind_counterfilter_bundle,
    create_default_ownership,
)
from env.driver import EnqueueDriver, QueryDriver, ResetDriver
from env.monitor import create_snapshot_monitor
from model import CounterFilterReferenceModel, EdgeResult, ResetRecord
from transactions import (
    CycleObservation,
    EnqBatch,
    QueryBatch,
    decode_enq_batch,
    decode_query_batch,
    decode_responses,
    decode_snapshot_values,
)

ENQUEUE_FIELDS: tuple[str, ...] = tuple(
    name for name in EXPECTED_PORT_NAMES if name.startswith("io_ld_in_")
)
QUERY_REQUEST_FIELDS: tuple[str, ...] = tuple(
    name
    for name in EXPECTED_PORT_NAMES
    if name.startswith("io_query_") and not name.endswith("_resp")
)
RESET_FIELDS: tuple[str, ...] = ("reset",)


@dataclass(frozen=True, slots=True)
class TransactionResult:
    """One full transaction cycle: compared snapshot plus acceptance record.

    `observation` is the pre-edge combinational snapshot (request fields and
    all three query responses); `accepted` is the independent model's
    rising-edge acceptance record (accepted/dequeued lines and occupancy/pointer
    changes).  The two are kept separate so a caller cannot confuse an offered
    request with a DUT-accepted edge or a same-cycle response.
    """

    observation: CycleObservation
    accepted: EdgeResult


class CounterFilterEnvironment:
    """Transaction-level environment for one CounterFilter native DUT."""

    def __init__(
        self,
        dut: Any,
        *,
        seed: int = 1,
        capture_coverage: bool = True,
        reset_cycles: int = 5,
    ) -> None:
        if reset_cycles < 3:
            raise ValueError(
                "clean reset requires at least 3 idle rising edges to flush the "
                "un-reset last3CycleAlloc pipeline"
            )
        self.dut = dut
        self.seed = seed
        self.reset_cycles = reset_cycles
        self.bundle = bind_counterfilter_bundle(dut)
        self.ownership: PortOwnership = create_default_ownership()
        self._validate_channel_ownership()
        self._configure_input_write_modes()
        self.clock = self.bundle.fields["clock"]
        self._enq_bundle = self._channel_bundle(ENQUEUE_FIELDS, "enqueue_inputs")
        self._query_bundle = self._channel_bundle(
            QUERY_REQUEST_FIELDS, "query_inputs"
        )
        self._reset_bundle = self._channel_bundle(RESET_FIELDS, "reset_input")
        self.enqueue_driver = EnqueueDriver(self._enq_bundle, clock=self.clock)
        self.query_driver = QueryDriver(self._query_bundle)
        self.reset_driver = ResetDriver(self._reset_bundle)
        self.monitor = create_snapshot_monitor(self.bundle)
        self.backend = XCommClockBackend(dut.GetXClock())
        self.execution = Execution(
            self.backend,
            drivers=(self.reset_driver, self.enqueue_driver, self.query_driver),
            monitors=(self.monitor,),
        )
        self.model = CounterFilterReferenceModel()
        self.checker = CounterFilterChecker()
        self.coverage = create_coverage(capture=capture_coverage)
        self.cycle_index = 0
        self._comb_requests = 0
        self._snapshots_consumed = 0
        self._last_enq_lines: set[tuple[int, int]] = set()
        self._entered = False

    # ------------------------------------------------------------------
    # Construction helpers / ownership checks
    # ------------------------------------------------------------------
    def _channel_bundle(self, field_names: Iterable[str], label: str) -> Any:
        schema = {
            name: Field(name, width=PORTS_BY_NAME[name].width)
            for name in field_names
        }
        return self.bundle.view_as(schema, path=f"counterfilter.{label}")

    def _configure_input_write_modes(self) -> None:
        """Make non-clock input writes immediate for exact cycle control.

        Picker's default XData write mode schedules writes on the next rising
        edge, which would delay an enqueue request past the edge being tested.
        Clock ownership stays with XCommClockBackend; all other input leaves
        are configured to immediate writes before Execution starts.
        """

        for spec in PORT_SPECS:
            if spec.direction != "input" or spec.name == "clock":
                continue
            leaf = self.bundle.fields[spec.name]
            leaf.AsImmWrite()
            if not leaf.IsImmWrite():
                raise RuntimeError(
                    f"failed to configure immediate input write for {spec.name}"
                )

    def _validate_channel_ownership(self) -> None:
        expected_claims = {
            "clock_backend": ("clock",),
            "reset_sequencer": RESET_FIELDS,
            "enqueue_driver": ENQUEUE_FIELDS,
            "query_driver": QUERY_REQUEST_FIELDS,
        }
        for owner, ports in expected_claims.items():
            claimed = self.ownership.claims.get(owner)
            if claimed is None or set(claimed) != set(ports):
                raise ValueError(
                    f"driver ownership mismatch for {owner}: "
                    f"expected {tuple(ports)}, got {claimed}"
                )
        if set(self.ownership.claims.get("clock_backend", ())) != {"clock"}:
            raise ValueError("clock must be owned by the Execution backend")
        covered = set().union(*(set(p) for p in expected_claims.values()))
        if covered != set(INPUT_PORT_NAMES):
            raise ValueError(
                "driver ownership does not cover exactly all input ports: "
                f"missing={sorted(set(INPUT_PORT_NAMES) - covered)} "
                f"extra={sorted(covered - set(INPUT_PORT_NAMES))}"
            )

    # ------------------------------------------------------------------
    # Execution lifecycle
    # ------------------------------------------------------------------
    async def __aenter__(self) -> "CounterFilterEnvironment":
        if self._entered:
            raise RuntimeError("environment is already entered")
        await self.execution.__aenter__()
        self._entered = True
        try:
            self.enqueue_driver.idle()
            self.query_driver.idle()
            self.reset_driver.release_reset()
        except BaseException:
            await self.execution.__aexit__(*self._exc_info())
            self._entered = False
            raise
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        if not self._entered:
            return
        self._entered = False
        await self.execution.__aexit__(exc_type, exc, traceback)

    @staticmethod
    def _exc_info():
        import sys

        _, exc, traceback = sys.exc_info()
        return (type(exc), exc, traceback)

    def _require_entered(self) -> None:
        if not self._entered:
            raise RuntimeError("environment requires its async Execution context")

    # ------------------------------------------------------------------
    # Snapshot and comparison helpers
    # ------------------------------------------------------------------
    async def _comb_snapshot(
        self,
        requested_enq: EnqBatch,
        requested_query: QueryBatch,
    ) -> tuple[dict[str, int], EnqBatch, QueryBatch, tuple[int, int, int]]:
        self._require_entered()
        self._comb_requests += 1
        await CombStable()
        try:
            transfer = await asyncio.wait_for(self.monitor.recv(), timeout=10.0)
        except asyncio.TimeoutError as error:
            raise RuntimeError(
                "snapshot monitor did not deliver a CombStable snapshot"
            ) from error
        self._snapshots_consumed += 1
        values = decode_snapshot_values(transfer.value, EXPECTED_PORT_NAMES)
        observed_enq = decode_enq_batch(values)
        observed_query = decode_query_batch(values)
        responses = decode_responses(values)
        return values, observed_enq, observed_query, responses

    def _make_observation(
        self,
        values: Mapping[str, int],
        observed_enq: EnqBatch,
        observed_query: QueryBatch,
        responses: tuple[int, int, int],
    ) -> CycleObservation:
        return CycleObservation(
            cycle_index=self.cycle_index,
            edge_index=self.model.edge_index,
            reset=values["reset"],
            clock=values["clock"],
            enq=observed_enq,
            query=observed_query,
            responses=responses,
            raw_values=tuple(values.items()),
        )

    def _query_phase(self, observation: CycleObservation) -> str:
        if observation.reset == 1 or self.reset_driver.level == 1:
            return "reset_empty"
        if self.model.occupancy == 0 and self.model.total_enqueued_since_reset == 0:
            return "reset_empty"
        valid_lines = [
            request.line
            for request in observation.query.ports
            if request.valid == 1
        ]
        if valid_lines and all(
            not self.model.is_active(line) for line in valid_lines
        ):
            return "expired"
        return "steady"

    def _same_cycle_classes(
        self, observation: CycleObservation
    ) -> dict[int, str]:
        current_enq = set(observation.enq.identities) if observation.enq.count else set()
        previous_enq = self._last_enq_lines
        classes: dict[int, str] = {}
        for port, request in enumerate(observation.query.ports):
            if request.valid == 0:
                classes[port] = "not_enq_query_pair"
                continue
            line = request.line
            if line in current_enq and not self.model.is_active(line):
                classes[port] = "same_cycle_invisible"
            elif line in previous_enq:
                classes[port] = "next_cycle_visible"
            else:
                classes[port] = "not_enq_query_pair"
        return classes

    def _sample_query_coverage(self, observation: CycleObservation) -> None:
        phase = self._query_phase(observation)
        same_cycle = self._same_cycle_classes(observation)
        rows = [
            QueryObservation(
                port=port,
                req_valid=observation.query.ports[port].valid,
                req_idx=observation.query.ports[port].idx,
                req_way=observation.query.ports[port].way,
                resp=observation.responses[port],
            )
            for port in range(3)
        ]
        self.coverage.sample_query_cycle(rows, phase=phase, same_cycle=same_cycle)

    def _sample_lifetime_coverage(self, observation: CycleObservation) -> None:
        for port, request in enumerate(observation.query.ports):
            if request.valid != 1:
                continue
            resp = observation.responses[port]
            for sample in self.model.lifetime_samples(request.line, resp):
                self.coverage.sample_lifetime(
                    age=sample.age,
                    hit=sample.hit,
                    batch_size=sample.batch_size,
                    duplicate_count=sample.duplicate_count,
                    occupancy=sample.occupancy,
                    scenario=sample.scenario,
                    cleared_by_reset=sample.cleared_by_reset,
                    enq_ptr_before=sample.enq_ptr_before,
                    enq_ptr_after=sample.enq_ptr_after,
                )

    def _verify_and_compare(
        self,
        observation: CycleObservation,
        requested_enq: EnqBatch,
        requested_query: QueryBatch,
    ) -> tuple[int, int, int]:
        self.checker.check_observed_inputs(
            observation, requested_enq, requested_query
        )
        expected = self.model.query_expected(observation.query)
        self.checker.check_query_cycle(observation, expected)
        self._sample_query_coverage(observation)
        self._sample_lifetime_coverage(observation)
        return expected

    # ------------------------------------------------------------------
    # Transaction argument validation
    # ------------------------------------------------------------------
    @staticmethod
    def _require_enq(enq: EnqBatch | None) -> EnqBatch:
        if enq is None:
            return EnqBatch.idle()
        if not isinstance(enq, EnqBatch):
            raise TypeError(
                f"enq must be an EnqBatch transaction or None, got {type(enq).__name__}"
            )
        return enq

    @staticmethod
    def _require_query(query: QueryBatch | None) -> QueryBatch:
        if query is None:
            return QueryBatch.idle()
        if not isinstance(query, QueryBatch):
            raise TypeError(
                "query must be a QueryBatch transaction or None, "
                f"got {type(query).__name__}"
            )
        return query

    # ------------------------------------------------------------------
    # Public transaction operations
    # ------------------------------------------------------------------
    async def _evaluate(self, query: QueryBatch) -> CycleObservation:
        idle_enq = EnqBatch.idle()
        self.enqueue_driver.idle()
        self.query_driver.drive_query(query)
        values, observed_enq, observed_query, responses = await self._comb_snapshot(
            idle_enq, query
        )
        observation = self._make_observation(
            values, observed_enq, observed_query, responses
        )
        self._verify_and_compare(observation, idle_enq, query)
        self.cycle_index += 1
        return observation

    async def query(self, request: QueryBatch) -> tuple[int, int, int]:
        """Issue one combinational query request and return the compared responses.

        Request issue and response happen in the same combinational cycle with
        no clock edge; all three ports are compared against the independent
        model before the responses are returned.
        """

        self._require_entered()
        if not isinstance(request, QueryBatch):
            raise TypeError(
                f"request must be a QueryBatch transaction, got {type(request).__name__}"
            )
        observation = await self._evaluate(request)
        return observation.responses

    async def evaluate(self, query: QueryBatch | None = None) -> CycleObservation:
        """Drive query inputs and compare one combinational snapshot without a clock edge."""

        self._require_entered()
        return await self._evaluate(self._require_query(query))

    async def _run_cycle(
        self, enq: EnqBatch, query: QueryBatch
    ) -> tuple[CycleObservation, EdgeResult]:
        # Reject illegal occupancy before touching the DUT.
        self.model.check_legal_enq(enq)
        self.enqueue_driver.drive_batch(enq)
        self.query_driver.drive_query(query)
        values, observed_enq, observed_query, responses = await self._comb_snapshot(
            enq, query
        )
        observation = self._make_observation(
            values, observed_enq, observed_query, responses
        )
        self._verify_and_compare(observation, enq, query)
        await RisingEdge(self.clock)
        edge_result: EdgeResult = self.model.advance(enq)
        self.coverage.sample_enq(
            valid_ports=enq.valid_ports,
            payloads=enq.payloads,
            occupancy_before=edge_result.occupancy_before,
            enq_ptr_before=edge_result.enq_ptr_before,
            enq_ptr_after=edge_result.enq_ptr_after,
        )
        self._last_enq_lines = set(enq.identities)
        self.enqueue_driver.idle()
        self.query_driver.idle()
        self.cycle_index += 1
        return observation, edge_result

    async def cycle(
        self,
        enq: EnqBatch | None = None,
        query: QueryBatch | None = None,
    ) -> CycleObservation:
        """Drive one full cycle: pre-edge query compare, rising edge, model update."""

        self._require_entered()
        enq = self._require_enq(enq)
        query = self._require_query(query)
        observation, _ = await self._run_cycle(enq, query)
        return observation

    async def cycle_result(
        self,
        enq: EnqBatch | None = None,
        query: QueryBatch | None = None,
    ) -> TransactionResult:
        """Run one full cycle and return both response snapshot and acceptance record."""

        self._require_entered()
        enq = self._require_enq(enq)
        query = self._require_query(query)
        observation, edge_result = await self._run_cycle(enq, query)
        return TransactionResult(observation=observation, accepted=edge_result)

    async def enqueue(self, batch: EnqBatch) -> EdgeResult:
        """Offer one legal enqueue batch and return its rising-edge acceptance record.

        The offer is issued through the enqueue driver; acceptance is recorded
        only at the rising edge (no ready handshake).  The same-cycle idle query
        snapshot is still compared on all three ports before the edge.
        """

        self._require_entered()
        if not isinstance(batch, EnqBatch):
            raise TypeError(
                f"batch must be an EnqBatch transaction, got {type(batch).__name__}"
            )
        _, edge_result = await self._run_cycle(batch, QueryBatch.idle())
        return edge_result

    async def idle(
        self, cycles: int = 1, query: QueryBatch | None = None
    ) -> list[CycleObservation]:
        """Advance idle cycles with no enqueue; optionally repeat a query batch."""

        if isinstance(cycles, bool) or not isinstance(cycles, int) or cycles < 0:
            raise ValueError(f"cycles must be a non-negative integer, got {cycles!r}")
        query = self._require_query(query)
        observations: list[CycleObservation] = []
        for _ in range(cycles):
            observations.append(await self.cycle(EnqBatch.idle(), query))
        return observations

    async def drain(
        self,
        *,
        timeout_cycles: int = 8,
        query: QueryBatch | None = None,
    ) -> int:
        """Advance bounded idle cycles until all accepted entries expire.

        Each step is a real compared cycle with idle enqueue inputs (no reset,
        no fabricated response, no new enqueue plan).  Returns the number of
        cycles advanced; raises if obligations remain after timeout_cycles.
        """

        self._require_entered()
        if (
            isinstance(timeout_cycles, bool)
            or not isinstance(timeout_cycles, int)
            or timeout_cycles <= 0
        ):
            raise ValueError("timeout_cycles must be a positive integer")
        query = self._require_query(query)
        advanced = 0
        while self.model.occupancy > 0 and advanced < timeout_cycles:
            await self.cycle(EnqBatch.idle(), query)
            advanced += 1
        if self.model.occupancy > 0:
            raise AssertionError(
                f"outstanding entries remain after drain timeout {timeout_cycles}: "
                f"{self.model.occupancy} ({sorted(self.model.active_lines())})"
            )
        return advanced

    # ------------------------------------------------------------------
    # Reset operations
    # ------------------------------------------------------------------
    async def assert_reset(self) -> ResetRecord:
        """Assert asynchronous reset and compare the immediate combinational state."""

        self._require_entered()
        idle_enq = EnqBatch.idle()
        idle_query = QueryBatch.idle()
        self.enqueue_driver.idle()
        self.query_driver.idle()
        self.reset_driver.assert_reset()
        values, observed_enq, observed_query, responses = await self._comb_snapshot(
            idle_enq, idle_query
        )
        observation = self._make_observation(
            values, observed_enq, observed_query, responses
        )
        record = self.model.reset()
        self.checker.record_reset(record)
        if observation.reset != 1:
            raise AssertionError(
                f"reset pin did not assert asynchronously: observed {observation.reset}"
            )
        self._verify_and_compare(observation, idle_enq, idle_query)
        self._last_enq_lines = set()
        self.cycle_index += 1
        return record

    async def hold_reset(self, cycles: int = 5) -> None:
        """Hold asserted reset across idle rising edges to flush the un-reset pipeline."""

        self._require_entered()
        if self.reset_driver.level != 1:
            raise RuntimeError("hold_reset requires reset to be asserted first")
        if isinstance(cycles, bool) or not isinstance(cycles, int) or cycles < 0:
            raise ValueError(f"cycles must be a non-negative integer, got {cycles!r}")
        if cycles:
            await ClockCycles(self.clock, cycles)

    async def release_reset(self, advance: bool = True) -> None:
        """Release reset; optionally advance one idle rising edge."""

        self._require_entered()
        self.reset_driver.release_reset()
        if advance:
            await RisingEdge(self.clock)

    async def reset(self, cycles: int | None = None) -> ResetRecord:
        """Apply a clean asynchronous reset with at least 3 idle rising edges."""

        self._require_entered()
        cycles = self.reset_cycles if cycles is None else cycles
        if isinstance(cycles, bool) or not isinstance(cycles, int) or cycles < 3:
            raise ValueError(
                f"clean reset needs at least 3 idle rising edges, got {cycles!r}"
            )
        self.enqueue_driver.idle()
        self.query_driver.idle()
        self.reset_driver.assert_reset()
        await ClockCycles(self.clock, cycles)
        record = self.model.reset()
        self.checker.record_reset(record)
        self.reset_driver.release_reset()
        await RisingEdge(self.clock)
        self._last_enq_lines = set()
        return record

    # ------------------------------------------------------------------
    # Completion
    # ------------------------------------------------------------------
    async def finish(
        self,
        *,
        timeout_cycles: int = 20,
        observe_cycles: int = 0,
        require_drained: bool = False,
    ) -> CheckSummary:
        """Verify conservation and snapshot accounting at the end of a transaction.

        `timeout_cycles` is the caller's declared response budget (validated
        positive); `finish` itself never resets, fabricates responses, or
        advances cycles unless `observe_cycles` is explicitly requested.  Use
        `drain()` for an explicit bounded idle drain; `require_drained=True`
        fails when any accepted entry is still outstanding at the check point.
        """

        self._require_entered()
        if isinstance(timeout_cycles, bool) or not isinstance(timeout_cycles, int) or timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be a positive integer")
        if isinstance(observe_cycles, bool) or not isinstance(observe_cycles, int) or observe_cycles < 0:
            raise ValueError("observe_cycles must be a non-negative integer")
        if not isinstance(require_drained, bool):
            raise TypeError(
                f"require_drained must be a bool, got {require_drained!r}"
            )
        if observe_cycles:
            await self.idle(observe_cycles)
        if self._comb_requests != self._snapshots_consumed:
            raise AssertionError(
                f"snapshot accounting mismatch: requested={self._comb_requests}, "
                f"consumed={self._snapshots_consumed}"
            )
        if self.model.edge_index < 0:
            raise AssertionError("model edge index is negative")
        return self.checker.finish(
            self.model,
            expected_observations=self.cycle_index,
            require_drained=require_drained,
        )

    # ------------------------------------------------------------------
    # Inspection helpers
    # ------------------------------------------------------------------
    @property
    def outstanding(self) -> int:
        return self.model.occupancy

    def summary(self) -> dict[str, Any]:
        return {
            "seed": self.seed,
            "cycle_index": self.cycle_index,
            "comb_requests": self._comb_requests,
            "snapshots_consumed": self._snapshots_consumed,
            "model": self.model.summary(),
            "checker_cycles": self.checker.cycles_checked,
            "checker_ports": self.checker.ports_checked,
        }
