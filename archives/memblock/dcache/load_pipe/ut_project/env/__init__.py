"""LoadPipe UT environment: bundles, Toffee Execution, drivers, monitor, checker.

The environment binds the per-test registered native LoadPipe DUT, builds the
disjoint channel bundles for all 146 exported ports, verifies field presence,
direction, width and single-owner claims before any transaction is driven, and
exposes transaction-level offer APIs to tests. Tests never access physical pin
names or call DUT.Step directly.

Toffee integration:
* one `Execution` owns the only clock advancer (`XCommClockBackend(dut.GetXClock())`);
  every monitored edge is advanced through `ClockCycles(dut.clock, 1)`, never
  through an extra DUT.Step;
* the single LoadPipeDriver and LoadPipeMonitor are handed to that Execution
  (driver implements the async context protocol, monitor start/aclose);
* no finish path resets the DUT, injects responses or issues an unapproved plan
  to clear debt. Explicit env.reset() is only allowed before monitored cycles
  because LP-REQ-009 reset contract is open.

Cycle convention: after edge k the pipeline holds the request accepted at k in
S1, the request accepted at k-1 in S2 and the request accepted at k-2 in S3.
Producer inputs for each stage are applied for the corresponding stage window;
S1 response inputs are held from accept edge through the next edge so the
S1-to-S2 capture is stable. Back-to-back offers therefore require identical S1
response/paddr inputs, rejected explicitly by offer_many.
"""

from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence, Tuple

from toffee import ClockCycles, Execution, XCommClockBackend

from .bundle import (
    BundleMappingError,
    DirectionMismatchError,
    MissingPortError,
    OwnershipError,
    PortOwnership,
    UnmappedPortError,
    UnknownFieldError,
    WidthMismatchError,
    instantiate_bundles,
)
from .driver import DriverError, LoadPipeDriver
from .monitor import CycleSnapshot, LoadPipeMonitor
from checker import LoadPipeChecker
from transactions import (
    BankDataResponse,
    LoadRequest,
    MissControl,
    S1Response,
    S2Response,
    S3Delayed,
    TagMetaResponse,
)


@dataclass(frozen=True)
class CyclePlan:
    """One explicit edge-aligned cycle of transaction-level inputs."""

    req: Optional[LoadRequest]
    tag_read_ready: int
    s1: S1Response
    s2: S2Response
    s3: S3Delayed


@dataclass(frozen=True)
class TransactionOutcome:
    """Lifecycle result for one transaction-level submission.

    A launched request is not accepted until the rising edge where req_valid
    and req_ready are both 1; acceptance is not the response window; completion
    is recorded by the checker after the aligned S3 window and conservation
    check. Launch, acceptance, response and termination therefore stay
    distinct and observable without reading raw DUT pins.
    """

    request: LoadRequest
    launch_cycles: Tuple[CycleSnapshot, ...]
    accept_cycle: Optional[int]
    response_snapshot: Optional[CycleSnapshot]
    completion_snapshot: Optional[CycleSnapshot]
    completed: bool
    cancelled: bool

    @property
    def launched(self) -> bool:
        return bool(self.launch_cycles)

    @property
    def accepted(self) -> bool:
        return self.accept_cycle is not None

    @property
    def terminated(self) -> bool:
        return self.completed or self.cancelled

    @property
    def launch_snapshot(self) -> Optional[CycleSnapshot]:
        return self.launch_cycles[-1] if self.launch_cycles else None

    @property
    def snapshots(self) -> Tuple[CycleSnapshot, ...]:
        items = list(self.launch_cycles)
        if self.response_snapshot is not None:
            items.append(self.response_snapshot)
        if self.completion_snapshot is not None:
            items.append(self.completion_snapshot)
        return tuple(items)


class LoadPipeEnv:
    """Environment bound to the real native LoadPipe DUT and one Execution."""

    def __init__(self, dut):
        self._dut = dut
        self.ownership = PortOwnership()
        self.bundles = instantiate_bundles(dut, ownership=self.ownership)
        self._claim_basic_owners()
        self.driver = LoadPipeDriver(self.bundles, self.ownership)
        self.monitor = LoadPipeMonitor(self.bundles, self.ownership)
        self.checker = LoadPipeChecker(coverage_enabled=True)
        self.cycle = 0
        self.last_snapshot: Optional[CycleSnapshot] = None
        self._execution = None
        self._backend = None
        self._idle_tag_meta_value = TagMetaResponse(
            tag_resp=(0, 0, 0, 0), coh_state=(0, 0, 0, 0)
        )
        self._idle_s1_value = S1Response(
            tag_meta=self._idle_tag_meta_value,
            s1_kill=0,
            banked_data_read_ready=0,
            specmiss=0,
            mshr_full=0,
        )
        self._idle_s2_value = S2Response(
            bank_data=BankDataResponse((0, 0, 0, 0, 0, 0, 0, 0)),
            miss=MissControl(
                miss_req_ready=0,
                miss_resp_id=0,
                miss_resp_handled=0,
                wbq_block_miss_req=0,
                occupy_fail=0,
            ),
            grant_valid=0,
            grant_bits=0,
            bank_conflict_slow=0,
            rr_bank_conflict_slow=0,
            s2_kill=0,
        )
        self._idle_s3_value = S3Delayed(0, 0)
        self.assert_all_claimed()

    async def __aenter__(self):
        if self._execution is not None:
            raise BundleMappingError("LoadPipeEnv Execution already entered")
        self._backend = XCommClockBackend(self._dut.GetXClock())
        self._execution = Execution(
            self._backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        await self._execution.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        execution = self._execution
        backend = self._backend
        self._execution = None
        self._backend = None
        try:
            if execution is not None:
                await execution.__aexit__(exc_type, exc, traceback)
        finally:
            if backend is not None:
                backend.close()
        return False


    @property
    def dut(self):
        raise BundleMappingError(
            "direct DUT access is not exposed by LoadPipeEnv; use transaction "
            "APIs or declared bundle channels"
        )

    def _claim_basic_owners(self):
        clock_reset = self.bundles["clock_reset"]
        clock_reset.claim("native_clock", ("clock",), role="driver")
        clock_reset.claim("env.reset", ("reset",), role="driver")

    def idle_s1(self) -> S1Response:
        return self._idle_s1_value

    def idle_s2(self) -> S2Response:
        return self._idle_s2_value

    def idle_s3(self) -> S3Delayed:
        return self._idle_s3_value

    def port_count(self):
        return sum(len(bundle.fields) for bundle in self.bundles.values())

    def input_ports(self):
        return tuple(
            spec.port
            for bundle in self.bundles.values()
            for spec in bundle.specs()
            if spec.direction == "in"
        )

    def output_ports(self):
        return tuple(
            spec.port
            for bundle in self.bundles.values()
            for spec in bundle.specs()
            if spec.direction == "out"
        )

    def assert_all_claimed(self):
        """Fail if any input has no single driver or any output no observer."""
        missing_in = self.ownership.missing_writers(self.input_ports())
        missing_out = self.ownership.missing_observers(self.output_ports())
        if missing_in or missing_out:
            parts = []
            if missing_in:
                parts.append("unclaimed inputs: " + ", ".join(missing_in))
            if missing_out:
                parts.append("unclaimed outputs: " + ", ".join(missing_out))
            raise OwnershipError("; ".join(parts))
        return True

    async def _advance_cycle(self):
        if self._execution is None:
            raise BundleMappingError(
                "Execution is not active; enter LoadPipeEnv async context first"
            )
        await ClockCycles(self._dut.clock, 1)

    async def reset(self, cycles=2):
        """Drive the native reset input through its claimed bundle field."""
        if self.checker.snapshot_count:
            raise BundleMappingError(
                "reset after monitored transactions is LP-REQ-009/open; "
                "do not use reset to clear outstanding obligations"
            )
        clock_reset = self.bundles["clock_reset"]
        clock_reset.write("reset", 1, owner="env.reset")
        for _ in range(cycles):
            await self._advance_cycle()
        clock_reset.write("reset", 0, owner="env.reset")
        await self._advance_cycle()
        self.cycle = 0

    async def step(self, cycles=1):
        if cycles != 1:
            raise DriverError(
                "step only advances one monitored edge; use run_plan cycles"
            )
        return await self._execute_plan(
            CyclePlan(
                None,
                0,
                self.idle_s1(),
                self.idle_s2(),
                self.idle_s3(),
            )
        )

    async def _execute_plan(self, plan: CyclePlan) -> CycleSnapshot:
        if not isinstance(plan, CyclePlan):
            raise DriverError("plan must be CyclePlan")
        self.driver.apply(
            plan.req, plan.tag_read_ready, plan.s1, plan.s2, plan.s3
        )
        await self._advance_cycle()
        self.cycle += 1
        snapshot = self.monitor.capture(self.cycle, offered=plan.req)
        self.checker.process(snapshot)
        self.last_snapshot = snapshot
        return snapshot

    async def run_plan(self, plans: Iterable[CyclePlan]) -> List[CycleSnapshot]:
        """Execute explicit transaction-level edge plans through one driver."""
        snapshots = []
        for plan in plans:
            snapshots.append(await self._execute_plan(plan))
        return snapshots

    async def submit(
        self,
        req: LoadRequest,
        s1: S1Response,
        s2: S2Response,
        s3: Optional[S3Delayed] = None,
        ready_pattern=(1,),
    ) -> TransactionOutcome:
        """Submit one legal transaction with explicit lifecycle outcomes.

        "ready_pattern" gives tag_read_ready for each launch cycle. While the
        request is not accepted (req_valid && req_ready == 0), the same request
        fields and S1 inputs are re-offered on the next cycle, matching the
        producer hold-until-accepted rule. Response and completion cycles are
        driven only after an observed acceptance edge.
        """
        if not isinstance(req, LoadRequest):
            raise DriverError("req must be LoadRequest")
        if not isinstance(s1, S1Response):
            raise DriverError("s1 must be S1Response")
        if not isinstance(s2, S2Response):
            raise DriverError("s2 must be S2Response")
        if s3 is None:
            s3 = self.idle_s3()
        if not isinstance(s3, S3Delayed):
            raise DriverError("s3 must be S3Delayed or None")
        if isinstance(ready_pattern, bool):
            ready_pattern = int(ready_pattern)
        if isinstance(ready_pattern, int):
            raw_pattern = (ready_pattern,)
        else:
            try:
                raw_pattern = tuple(ready_pattern)
            except TypeError:
                raise DriverError(
                    "ready_pattern must be an int or sequence of int 0/1"
                ) from None
        if not raw_pattern:
            raise DriverError("ready_pattern must contain at least one cycle")
        pattern = []
        for value in raw_pattern:
            if isinstance(value, bool):
                value = int(value)
            if not isinstance(value, int) or value not in (0, 1):
                raise DriverError("ready_pattern entries must be int 0/1")
            pattern.append(value)

        launch_snapshots = []
        accepted_snapshot = None
        for ready in pattern:
            snapshot = await self._execute_plan(
                CyclePlan(req, ready, s1, self.idle_s2(), self.idle_s3())
            )
            launch_snapshots.append(snapshot)
            if snapshot.inp("request", "req_valid") and snapshot.out(
                "s0_read", "req_ready"
            ):
                accepted_snapshot = snapshot
                break
        if accepted_snapshot is None:
            return TransactionOutcome(
                request=req,
                launch_cycles=tuple(launch_snapshots),
                accept_cycle=None,
                response_snapshot=None,
                completion_snapshot=None,
                completed=False,
                cancelled=False,
            )

        response_snapshot = await self._execute_plan(
            CyclePlan(None, 0, s1, s2, self.idle_s3())
        )
        completion_snapshot = await self._execute_plan(
            CyclePlan(None, 0, self.idle_s1(), s2, s3)
        )
        status = self.checker.status(req.uid)
        return TransactionOutcome(
            request=req,
            launch_cycles=tuple(launch_snapshots),
            accept_cycle=accepted_snapshot.cycle,
            response_snapshot=response_snapshot,
            completion_snapshot=completion_snapshot,
            completed=status["completed"],
            cancelled=status["cancelled"],
        )

    async def offer(
        self,
        req: LoadRequest,
        s1: S1Response,
        s2: S2Response,
        s3: Optional[S3Delayed] = None,
        tag_read_ready: int = 1,
    ) -> List[CycleSnapshot]:
        """Compatibility helper: ready=1 submit, returning raw snapshots."""
        if tag_read_ready != 1:
            raise DriverError(
                "offer assumes ready=1; use submit(ready_pattern=...) for "
                "tag_read_ready gating"
            )
        outcome = await self.submit(req, s1, s2, s3, ready_pattern=(1,))
        return list(outcome.snapshots)

    async def offer_many(self, entries: Sequence[tuple]) -> List[CycleSnapshot]:
        """Offer back-to-back accepted requests sharing S1 response inputs.

        Each entry is (req, s1, s2) or (req, s1, s2, s3). Consecutive-cycle
        accepts share the same S1 response and duplicate paddr pins during the
        overlapping pipeline window; mismatches are rejected explicitly.
        """
        items = []
        if not entries:
            raise DriverError("offer_many requires at least one entry")
        for entry in entries:
            if len(entry) == 3:
                req, s1, s2 = entry
                s3 = self.idle_s3()
            elif len(entry) == 4:
                req, s1, s2, s3 = entry
            else:
                raise DriverError(
                    "offer_many entry must be (req, s1, s2[, s3])"
                )
            if not isinstance(req, LoadRequest):
                raise DriverError("offer_many req must be LoadRequest")
            if not isinstance(s1, S1Response):
                raise DriverError("offer_many s1 must be S1Response")
            if not isinstance(s2, S2Response):
                raise DriverError("offer_many s2 must be S2Response")
            if not isinstance(s3, S3Delayed):
                raise DriverError("offer_many s3 must be S3Delayed")
            items.append((req, s1, s2, s3))

        base_s1 = items[0][1]
        base_paddr = (
            items[0][0].paddr_dup_lsu,
            items[0][0].paddr_dup_dcache,
        )
        base_s2_kill = items[0][2].s2_kill
        for idx, (req, s1, s2, s3) in enumerate(items):
            if len(items) > 1 and s1 != base_s1:
                raise DriverError(
                    f"offer_many entry {idx}: consecutive accepts require "
                    "identical S1 response inputs in this cycle convention"
                )
            paddr = (req.paddr_dup_lsu, req.paddr_dup_dcache)
            if len(items) > 1 and paddr != base_paddr:
                raise DriverError(
                    f"offer_many entry {idx}: consecutive accepts require "
                    "identical duplicate paddr inputs"
                )
            if len(items) > 1 and s2.s2_kill != base_s2_kill:
                raise DriverError(
                    f"offer_many entry {idx}: s2_kill must be constant across "
                    "overlapping pipeline accepts"
                )

        n = len(items)
        plans = []
        for k in range(n + 2):
            req_k = items[k][0] if k < n else None
            ready_k = 1 if k < n else 0
            s1_k = base_s1 if k <= n else self.idle_s1()
            if k == 0:
                s2_k = self.idle_s2()
            elif k <= n:
                s2_k = items[k - 1][2]
            else:
                s2_k = items[n - 1][2]
            if 2 <= k <= n + 1:
                s3_k = items[k - 2][3]
            else:
                s3_k = self.idle_s3()
            plans.append(CyclePlan(req_k, ready_k, s1_k, s2_k, s3_k))
        return await self.run_plan(plans)

    async def finish(self, observe_cycles: int = 0, require_requests: bool = True):
        """Check conservation after optional explicit idle observation cycles.

        No reset, response injection or plan generation is performed here.
        """
        if observe_cycles < 0:
            raise DriverError("observe_cycles must be >= 0")
        for _ in range(observe_cycles):
            await self.step(1)
        return self.checker.finish(require_requests=require_requests)

    def ledger(self):
        return self.checker.ledger()

    def close(self):
        """Release environment-owned resources before the DUT fixture finishes."""
        return None
