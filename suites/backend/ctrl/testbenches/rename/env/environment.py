"""Transaction environment for the Rename Toffee UT (stage 8.6).

What this module is
-------------------
The environment is the only place that advances the real native DUT during a
test body. It binds the declared ports through env.bundle, drives every input
leaf from one Toffee AsyncDriver, captures a same-edge snapshot through one
Toffee SamplingMonitor, and compares the independently derivable egress fields
with a Toffee Scoreboard in direct mode.

Design obligations taken from Guide_Doc/ut-environment.md and the stage task
---------------------------------------------------------------------------
* One stepper only. A single toffee.Execution owns one XCommClockBackend. The
  driver is the only component that awaits ClockCycles; tests never call
  dut.Step() while the environment is open.
* Every input has exactly one driver. The ingress driver claims all declared
  input leaves except clock (which the backend owns). Outputs are observed,
  never driven, by this module.
* Same-edge snapshot. The monitor fires on RisingEdge(clock) and samples the
  ingress input bundle, the ingress ready outputs, the egress outputs and the
  SSIT inputs in the same callback. The snapshot therefore describes one stable
  rising edge, not a mix of two cycles.
* Acceptance is observed, not assumed. A lane is accepted only when the
  sampled io_in_i_valid and io_in_i_ready are both 1. offer() keeps the same
  payload on the pins until that happens and returns the acceptance cycle.
* First valid response. An accepted lane must already show io_out_i_valid == 1
  in the same snapshot. This is checked, not inferred from a later read.
* No finish-time reset or response-debt clearing. Closing the fixture only
  closes the Execution. It never re-resets the DUT, never injects a dummy
  response and never hides an outstanding request.

Expected values and their independent source
--------------------------------------------
The checker's expected values are built from the offered input payload history
(the dictionary the test handed to offer()) plus the documented SSIT mapping
storeSetHit = ssit.valid, loadWaitStrict = ssit.strict & ssit.valid,
ssid = ssit.ssid. They are never read back from the DUT or from the monitor's
input snapshot.

Only unconditional pass-through assignments are compared in this sub-stage
(DIRECT_PASS_THROUGH_FIELDS). Fields that the design computes, gates or
transforms are listed in DEFERRED_EGRESS_FIELDS and are deliberately not
claimed as checked yet: srcType_0 (J/Jr first-uop zeroing), imm
(fuType == 0x200 rewrite), isMove, firstUop/lastUop (compression gating),
write-back counts, psrc*/pdest* (RAT/free-list model), ROB indices, trace/LSQ
indices, snapshot, hasException, lastIsRVC and the auxiliary trace fields.
Those belong to the behavioural-model stage.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Mapping, Optional, Tuple

from toffee import (
    AsyncDriver,
    ClockCycles,
    Execution,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
)

from .bundle import DUTPortBinding, INPUT, bind_dut
from .transaction import (
    IngressSchema,
    LaneSchema,
    RenameAttempt,
    RenameRequest,
    RenameTransactionError,
    build_ingress_schema,
)

__all__ = [
    "DIRECT_PASS_THROUGH_FIELDS",
    "SSIT_EGRESS_FIELDS",
    "DEFERRED_EGRESS_FIELDS",
    "CycleObservation",
    "OfferResult",
    "CheckReport",
    "RenameIngressDriver",
    "EgressChecker",
    "RenameEnvironment",
    "IngressSchema",
    "LaneSchema",
    "RenameRequest",
    "RenameAttempt",
    "RenameTransactionError",
    "build_ingress_schema",
]


#: Unconditional pass-through assignments from io_in_i_bits_* to
#: io_out_i_bits_*, taken from the input interface contract. Each name is the
#: short field name shared by both sides.
DIRECT_PASS_THROUGH_FIELDS: Tuple[str, ...] = (
    "debugSerial",
    "exceptionVec_22",
    "exceptionVec_20",
    "exceptionVec_19",
    "exceptionVec_12",
    "exceptionVec_3",
    "exceptionVec_2",
    "exceptionVec_1",
    "satpFlushFirstFetchFault",
    "isFetchMalAddr",
    "trigger",
    "isRVC",
    "predTaken",
    "crossPageIPFFix",
    "ftqPtr_flag",
    "ftqPtr_value",
    "ftqOffset",
    "commitType",
    "srcType_1",
    "srcType_2",
    "ldest",
    "fuType",
    "fuOpType",
    "src12Rev",
    "rfWen",
    "fpWen",
    "vecWen",
    "v0Wen",
    "vlWen",
    "v0Ren",
    "vlRen",
    "waitForward",
    "blockBackward",
    "flushPipe",
    "selImm",
    "frm",
    "vm",
    "fflagsWen",
    "vxsatWen",
    "uopIdx",
    "isVset",
    "vtype_illegal",
    "vtype_vma",
    "vtype_vta",
    "vtype_vsew",
    "vtype_vlmul",
    "oldVType_illegal",
    "oldVType_vma",
    "oldVType_vta",
    "oldVType_vsew",
    "oldVType_vlmul",
    "latency",
)

#: Egress fields with a documented independent mapping from the SSIT inputs.
SSIT_EGRESS_FIELDS: Tuple[str, ...] = ("storeSetHit", "loadWaitStrict", "ssid")

#: Egress fields that are computed/gated and therefore not claimed in 8.6.
DEFERRED_EGRESS_FIELDS: Tuple[str, ...] = (
    "valid",
    "srcType_0",
    "imm",
    "isMove",
    "firstUop",
    "lastUop",
    "numWB",
    "formerNumWb",
    "latterNumWb",
    "psrc_0",
    "psrc_1",
    "psrc_2",
    "psrcVl",
    "pdest",
    "pdestVl",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "lsqIdxStart_lqIdx_flag",
    "lsqIdxStart_lqIdx_value",
    "lsqIdxStart_sqIdx_first_flag",
    "lsqIdxStart_sqIdx_second_flag",
    "lsqIdxStart_sqIdx_value",
    "lsqIdxEnd_lqIdx_flag",
    "lsqIdxEnd_lqIdx_value",
    "lsqIdxEnd_sqIdx_first_flag",
    "lsqIdxEnd_sqIdx_second_flag",
    "lsqIdxEnd_sqIdx_value",
    "snapshot",
    "hasException",
    "lastIsRVC",
    "dirtyFs",
    "dirtyVs",
    "slotHeadRvcMask",
    "entryPairType",
    "complexSlotHasDest",
    "slotNeedFlush",
    "interruptSafe",
    "traceBlockInPipe_itype",
    "traceBlockInPipe_iretire",
    "traceBlockInPipe_ilastsize",
    "formerTraceIretire",
)


def _plain(node: Any) -> int:
    """Return the integer value of one sampled leaf."""
    value = getattr(node, "value", node)
    return int(value)


def _default_inputs(binding: DUTPortBinding) -> Dict[str, int]:
    """Legal idle values: every input low except egress ready and LSQ accept."""
    defaults: Dict[str, int] = {}
    for name, spec in binding.specs.items():
        if spec.direction != INPUT or name == "clock":
            continue
        defaults[name] = 0
    for name in list(defaults):
        if name == "io_toLsqEnqCtrl_canAccept":
            defaults[name] = 1
        elif name.startswith("io_out_") and name.endswith("_ready"):
            defaults[name] = 1
    return defaults


@dataclass(frozen=True)
class CycleObservation:
    """One immutable rising-edge snapshot of the relevant channels."""

    tick: int
    inputs: Mapping[str, Any]
    in_ready: Mapping[str, Any]
    outputs: Mapping[str, Any]
    ssit: Mapping[str, Any]
    lsq: Mapping[str, Any] = field(default_factory=dict)

    def input_value(self, name: str) -> int:
        return _plain(self.inputs[name])

    def ready_value(self, name: str) -> int:
        return _plain(self.in_ready[name])

    def output_value(self, name: str) -> int:
        return _plain(self.outputs[name])

    def ssit_value(self, name: str) -> int:
        return _plain(self.ssit[name])

    def lsq_value(self, name: str) -> int:
        """Same-edge value of one LSQ request output (combinational in RTL)."""
        return _plain(self.lsq[name])

    def accepted_lanes(self) -> Tuple[int, ...]:
        lanes = []
        for lane in range(8):
            if self.input_value("io_in_%d_valid" % lane) and self.ready_value(
                "io_in_%d_ready" % lane
            ):
                lanes.append(lane)
        return tuple(lanes)


@dataclass(frozen=True)
class OfferResult:
    """The outcome of offering one compressed group until acceptance."""

    observation: CycleObservation
    accepted: bool
    attempts: int
    lanes: Mapping[int, Mapping[str, int]]
    ssit: Mapping[int, Mapping[str, int]]

    @property
    def accepted_lanes(self) -> Tuple[int, ...]:
        return self.observation.accepted_lanes()


@dataclass(frozen=True)
class CheckReport:
    """What the egress checker actually compared and what it deferred."""

    lanes_checked: Tuple[int, ...]
    fields_checked: Tuple[str, ...]
    deferred_fields: Tuple[str, ...]

    @property
    def field_count(self) -> int:
        return len(self.fields_checked)


class RenameIngressDriver(AsyncDriver):
    """Drive every declared input leaf for exactly one rising edge per request.

    A request is a name -> int mapping covering all input leaves except clock.
    The driver applies it, waits one ClockCycles edge, and then restores the
    idle defaults in finally, so an unaccepted offer is held only by re-driving
    the same payload, never by leaking stale bits.
    """

    def __init__(
        self,
        dut: Any,
        binding: DUTPortBinding,
        *,
        clock: Any,
        defaults: Mapping[str, int],
        name: str = "rename_ingress",
        capacity: int = 32,
    ) -> None:
        self.dut = dut
        self.binding = binding
        self.clock = clock
        signals = [
            dut.xport.Get(port)
            for port, spec in binding.specs.items()
            if spec.direction == INPUT and port != "clock"
        ]
        if not signals:
            raise ValueError("ingress driver has no input leaves to own")
        self.defaults = dict(defaults)
        super().__init__(signals, name=name, capacity=capacity, max_active=1)

    def _apply(self, values: Mapping[str, int]) -> None:
        for port, value in values.items():
            spec = self.binding.specs[port]
            self.binding.inputs[spec.channel][port].value = int(value) & (
                (1 << spec.width) - 1
            )

    async def __aenter__(self):
        await super().__aenter__()
        self._apply(self.defaults)
        return self

    def start(self, execution: Any):
        super().start(execution)
        self._apply(self.defaults)
        return self

    async def _drive_one(self, request: Mapping[str, int]):
        self._apply(request)
        try:
            return await ClockCycles(self.clock, 1)
        finally:
            self._apply(self.defaults)


class EgressChecker:
    """Per-field egress comparison built only from the offered stimulus history."""

    def __init__(self, name: str = "rename-egress-passthrough") -> None:
        self.name = name
        self.scoreboard = Scoreboard(name, max_differences=20)
        self.fields = tuple(DIRECT_PASS_THROUGH_FIELDS) + tuple(SSIT_EGRESS_FIELDS)
        self.deferred = tuple(DEFERRED_EGRESS_FIELDS)

    def expected_lane(
        self,
        payload: Mapping[str, int],
        ssit: Mapping[str, int],
    ) -> Dict[str, int]:
        """Independent expected value for one lane's checked egress fields."""
        expected = {field: int(payload[field]) for field in DIRECT_PASS_THROUGH_FIELDS}
        valid = int(ssit.get("valid", 0))
        strict = int(ssit.get("strict", 0))
        expected["storeSetHit"] = valid
        expected["loadWaitStrict"] = strict & valid
        expected["ssid"] = int(ssit.get("ssid", 0))
        return expected

    def actual_lane(self, observation: CycleObservation, lane: int) -> Dict[str, int]:
        return {
            field: observation.output_value("io_out_%d_bits_%s" % (lane, field))
            for field in self.fields
        }

    def check_group(self, group: OfferResult) -> CheckReport:
        """Compare every offered lane; assert identity and no extra response."""
        if not group.accepted:
            raise AssertionError(
                "%s: group was not accepted within %d cycle(s)"
                % (self.name, group.attempts)
            )
        observation = group.observation
        checked_lanes = []
        for lane in range(8):
            in_valid = observation.input_value("io_in_%d_valid" % lane)
            out_valid = observation.output_value("io_out_%d_valid" % lane)
            if lane in group.lanes:
                if in_valid != 1:
                    raise AssertionError(
                        "%s: offered lane %d was not visible on the same edge "
                        "(io_in_%d_valid=%d)" % (self.name, lane, lane, in_valid)
                    )
                if out_valid != 1:
                    raise AssertionError(
                        "%s: accepted lane %d had no first valid response at tick %d"
                        % (self.name, lane, observation.tick)
                    )
                expected = self.expected_lane(group.lanes[lane], group.ssit[lane])
                actual = self.actual_lane(observation, lane)
                self.scoreboard.check(expected=expected, actual=actual)
                checked_lanes.append(lane)
            else:
                if in_valid != 0:
                    raise AssertionError(
                        "%s: lane %d was not offered but sampled io_in_%d_valid=%d"
                        % (self.name, lane, lane, in_valid)
                    )
                if out_valid != 0:
                    raise AssertionError(
                        "%s: lane %d was not offered but produced io_out_%d_valid=%d"
                        % (self.name, lane, lane, out_valid)
                    )
        return CheckReport(
            lanes_checked=tuple(checked_lanes),
            fields_checked=self.fields,
            deferred_fields=self.deferred,
        )


class RenameEnvironment:
    """Lifecycle wrapper around the single Execution, driver and monitor."""

    def __init__(
        self,
        dut: Any,
        *,
        binding: Optional[DUTPortBinding] = None,
        checker: Optional[EgressChecker] = None,
        monitor_capacity: int = 128,
    ) -> None:
        self.dut = dut
        self.binding = binding if binding is not None else bind_dut(dut)
        self.ingress = build_ingress_schema(self.binding.specs)
        self.checker = checker if checker is not None else EgressChecker()
        self.defaults = _default_inputs(self.binding)
        self.driver = RenameIngressDriver(
            dut,
            self.binding,
            clock=dut.clock,
            defaults=self.defaults,
        )
        self.monitor = SamplingMonitor(
            RisingEdge(dut.clock),
            capture=self._capture,
            delivery="lossless",
            capacity=monitor_capacity,
        )
        self.execution: Optional[Execution] = None
        self.observations = 0

    # -- lifecycle -----------------------------------------------------
    async def open(self) -> "RenameEnvironment":
        if self.execution is not None:
            raise RuntimeError("environment is already open")
        execution = Execution(
            XCommClockBackend(self.dut.GetXClock()),
            drivers=(self.driver,),
            monitors=(self.monitor,),
        )
        await execution.__aenter__()
        self.execution = execution
        self.observations = 0
        return self

    async def close(self) -> None:
        execution, self.execution = self.execution, None
        if execution is not None:
            await execution.__aexit__(None, None, None)

    async def __aenter__(self):
        return await self.open()

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.close()

    # -- sampling ------------------------------------------------------
    def _capture(self, event: Any) -> CycleObservation:
        self.observations += 1
        return CycleObservation(
            tick=event.tick,
            inputs=self.binding.inputs["in_uops"].sample(),
            in_ready=self.binding.outputs["in_uops"].sample(),
            outputs=self.binding.outputs["out_uops"].sample(),
            ssit=self.binding.inputs["ssit"].sample(),
            lsq=self.binding.outputs["lsq_enq"].sample(),
        )

    async def step(self, overrides: Optional[Mapping[str, int]] = None) -> CycleObservation:
        """Drive one rising edge and return its same-edge snapshot."""
        if self.execution is None:
            raise RuntimeError("environment is not open")
        request = dict(self.defaults)
        if overrides:
            request.update({str(k): int(v) for k, v in overrides.items()})
        await self.driver.send(request)
        transfer = await self.monitor.recv()
        return transfer.value

    # -- stimulus ------------------------------------------------------
    def _drive_map(
        self,
        lanes: Mapping[int, Mapping[str, int]],
        ssit: Mapping[int, Mapping[str, int]],
        overrides: Optional[Mapping[str, int]],
    ) -> Dict[str, int]:
        drive: Dict[str, int] = dict(overrides or {})
        explicit = overrides or {}
        for lane in range(8):
            valid_vec_port = "io_validVec_%d" % lane
            if lane in lanes:
                drive["io_in_%d_valid" % lane] = 1
                # decode.validVector is a same-cycle, per-lane valid vector that
                # the compression unit consumes as its slot valid.  It must mark
                # the offered (contiguous-from-lane0) slots, otherwise the entry
                # head/tail lane and ROB-advance logic see no live slots even
                # though io_in_i_valid is high.  A caller may still override it
                # explicitly; otherwise it mirrors the offered lane valid.
                if valid_vec_port not in explicit:
                    drive[valid_vec_port] = 1
                for field, value in lanes[lane].items():
                    drive["io_in_%d_bits_%s" % (lane, field)] = int(value)
            else:
                drive["io_in_%d_valid" % lane] = 0
                if valid_vec_port not in explicit:
                    drive[valid_vec_port] = 0
        for lane in range(8):
            lane_ssit = ssit.get(lane, {})
            drive["io_ssit_%d_valid" % lane] = int(lane_ssit.get("valid", 0))
            drive["io_ssit_%d_strict" % lane] = int(lane_ssit.get("strict", 0))
            drive["io_ssit_%d_ssid" % lane] = int(lane_ssit.get("ssid", 0))
        return drive

    async def offer(
        self,
        lanes: Mapping[int, Mapping[str, int]],
        *,
        ssit: Optional[Mapping[int, Mapping[str, int]]] = None,
        overrides: Optional[Mapping[str, int]] = None,
        max_cycles: int = 8,
    ) -> OfferResult:
        """Offer one compressed group, holding it until every lane is accepted."""
        if max_cycles <= 0:
            raise ValueError("max_cycles must be positive")
        if not lanes:
            raise ValueError("offer requires at least one valid lane")
        lanes = {int(lane): dict(payload) for lane, payload in lanes.items()}
        ssit = {int(lane): dict(value) for lane, value in (ssit or {}).items()}
        drive = self._drive_map(lanes, ssit, overrides)
        observation: Optional[CycleObservation] = None
        for attempt in range(1, max_cycles + 1):
            observation = await self.step(drive)
            if all(
                observation.input_value("io_in_%d_valid" % lane) == 1
                and observation.ready_value("io_in_%d_ready" % lane) == 1
                and observation.output_value("io_out_%d_valid" % lane) == 1
                for lane in lanes
            ):
                return OfferResult(observation, True, attempt, lanes, ssit)
        assert observation is not None
        return OfferResult(observation, False, max_cycles, lanes, ssit)

    # -- stable transaction API (stage 9) ------------------------------
    def request(
        self,
        lanes: Mapping[int, Mapping[str, int]],
        *,
        ssit: Optional[Mapping[int, Mapping[str, int]]] = None,
        overrides: Optional[Mapping[str, int]] = None,
    ) -> RenameRequest:
        """Validate a compressed-group request against the ingress legal domain.

        Raises `RenameTransactionError` at call time for an unknown field, a
        missing required field, an out-of-range value, an illegal or
        non-contiguous lane index, or an override that would bypass the schema.
        Nothing is driven here.
        """
        validated = self.ingress.validate_lanes(lanes)
        ordered = tuple(sorted(validated))
        validated_ssit = self.ingress.validate_ssit(ssit, ordered)
        validated_overrides = self.ingress.validate_overrides(overrides)
        return RenameRequest(
            lanes=validated,
            ssit=validated_ssit,
            overrides=validated_overrides,
        )

    async def emit(self, request: RenameRequest) -> RenameAttempt:
        """Present one validated request for exactly one rising edge.

        Returns a `RenameAttempt` whose `emitted` / `accepted` / `responded` /
        `settled` predicates describe four independent states of the same
        snapshot. The call never retries and never extends the wait; a caller
        that wants another edge emits again explicitly.
        """
        if not isinstance(request, RenameRequest):
            raise RenameTransactionError(
                "emit() requires a RenameRequest from request(), got %r"
                % (type(request).__name__,)
            )
        drive = self._drive_map(
            request.lanes, request.ssit, dict(request.overrides)
        )
        observation = await self.step(drive)
        return self._attempt(request, observation)

    def _attempt(
        self, request: RenameRequest, observation: CycleObservation
    ) -> RenameAttempt:
        offered = set(request.lane_indices)
        emitted, accepted, responded, spurious = [], [], [], []
        for lane in range(8):
            in_valid = observation.input_value("io_in_%d_valid" % lane)
            out_valid = observation.output_value("io_out_%d_valid" % lane)
            if lane in offered:
                if in_valid == 1:
                    emitted.append(lane)
                if in_valid == 1 and observation.ready_value("io_in_%d_ready" % lane) == 1:
                    accepted.append(lane)
                if in_valid == 1 and out_valid == 1:
                    responded.append(lane)
            else:
                if out_valid == 1:
                    spurious.append(lane)
        return RenameAttempt(
            request=request,
            observation=observation,
            emitted_lanes=tuple(emitted),
            accepted_lanes=tuple(accepted),
            responded_lanes=tuple(responded),
            spurious_lanes=tuple(spurious),
        )

    def idle_overrides(self) -> Dict[str, int]:
        """A fully idle cycle: every valid/SSIT input low, ready and accept high."""
        return dict(self.defaults)
