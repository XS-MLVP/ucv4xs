"""Stable transaction API for the IssueQueueVialuVidivVfmacVfdiv DUT.

The environment owns exactly one clock owner (``Execution`` over
``XCommClockBackend``), one input driver, one edge monitor, the validated
Toffee Bundle port map and the independent checker.  Tests describe cycles as
transactions; they never poke raw pins or advance the clock themselves.

Transaction phases are kept distinct on purpose:

* **request** - a validated ``{flat_field: value}`` mapping built by one of the
  ``build_*`` helpers (or ``make_entry`` for a complete legal enqueue payload);
* **acceptance** - an enqueue/flush/response only *takes effect* at a rising
  edge; a request issued while ``reset``/``flush`` blocks it is driven but not
  accepted (see :class:`EnqueueOutcome` and ``StepResult.pre``/``post``);
* **issue/completion** - the combinational ``out_deq_0_*`` snapshot is read
  through :class:`IssueEvent`, never inferred from the request;
* **response** - ``respond`` drives the is0/is1 success/fail inputs; success is
  the deletion event, fail only clears the issued mark;
* **finish** - ``finish`` closes the ``Execution``; it does not fabricate
  responses or advance the clock.

Phase contract (verified against the native export): a ``cycle(request)`` call
drives the request for one cycle and returns the stable snapshot captured at the
rising edge that ends it.  That snapshot reflects the DUT state *before* the
edge's sequential update.  ``step(request)`` drives the request and then one
idle cycle, returning the snapshot that reflects the state after the request was
applied; ``step_result`` additionally returns the pre-apply snapshot so a test
can compare occupancy before/after without guessing.

All input values are range-checked against the real pin width and the declared
legal enumeration.  Unknown fields, missing enqueue payload fields, out-of-range
values, illegal channel/source names and duplicate drives raise ``PortMapError``
instead of silently zero-filling or truncating.
"""

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass

from toffee import (
    Execution,
    RisingEdge,
    SamplingMonitor,
    SyncSingleCycleDriver,
    XCommClockBackend,
)

from .bundle import (
    PORT_SCHEMA,
    PortMapError,
    PortOwnership,
    build_validated_ports,
    flat_bus,
    flat_fields,
    flat_schema,
    scan_actual_pins,
)
from .checker import (
    CheckerError,
    IssueEvent,
    IssueQueueChecker,
    Observation,
)

__all__ = [
    "Env",
    "IssueQueueEnv",
    "IssueQueueDriver",
    "IssueQueueMonitor",
    "CheckerError",
    "IssueQueueChecker",
    "IssueEvent",
    "Observation",
    "StepResult",
    "EnqueueOutcome",
    "PORT_SCHEMA",
    "PortMapError",
    "PortOwnership",
    "RESET_CYCLES",
    "IDLE_CYCLES",
    "ENQ_PORTS",
    "WAKEUP_SOURCES",
]

RESET_CYCLES = 1
IDLE_CYCLES = 1

#: Legal enqueue channel indices (the two staging entries).
ENQ_PORTS = (0, 1)

#: Legal wakeup source names and their physical entry-count dimension.
WAKEUP_SOURCES = {
    "gp": 9,
    "fp": 7,
    "v0": 7,
    "vl": 1,
    "vp": 7,
}

# The clock pin is driven by XClock, never by the transaction data driver.
_DRIVE_EXCLUDE = ("clock_reset__clock",)


@dataclass(frozen=True)
class StepResult:
    """A validated request plus the pre- and post-apply edge snapshots.

    ``pre`` is the snapshot at the edge that ends the request cycle (state
    *before* its sequential update); ``post`` is the snapshot one idle cycle
    later (state *after* the request was applied).  This makes request,
    acceptance and the resulting state explicit instead of returning one
    ambiguous snapshot.
    """

    request: Mapping[str, int]
    pre: Observation
    post: Observation

    @property
    def valid_num_delta(self):
        return self.post.valid_num - self.pre.valid_num

    @property
    def issue(self):
        return self.post.issue_event()


@dataclass(frozen=True)
class EnqueueOutcome:
    """Result of one enqueue request, keeping request and acceptance separate."""

    request: Mapping[str, int]
    pre: Observation
    post: Observation

    @property
    def valid_num_before(self):
        return self.pre.valid_num

    @property
    def valid_num_after(self):
        return self.post.valid_num

    @property
    def occupancy_delta(self):
        return self.post.valid_num - self.pre.valid_num

    @property
    def issue(self):
        return self.post.issue_event()


class IssueQueueDriver(SyncSingleCycleDriver):
    """Drive the whole input bundle for one cycle and wait for its edge."""

    def __init__(self, dut, bits, idle):
        super().__init__(dut.clock, bits, idle=idle, name="issuequeue.inputs")


class IssueQueueMonitor(SamplingMonitor):
    """Capture an immutable snapshot of all output pins on every rising edge."""

    def __init__(self, dut, out_bus, *, capacity=16384):
        super().__init__(
            RisingEdge(dut.clock),
            capture=lambda event: out_bus.sample(),
            delivery="lossless",
            capacity=capacity,
        )


class IssueQueueEnv:
    """Own clock/reset, the driver/monitor pair and the independent checker."""

    def __init__(self, dut):
        self.dut = dut
        self._clock_initialized = False
        self.ports, self.port_ownership = build_validated_ports(self.dut)
        self.input_ports = {
            name: bundle
            for name, bundle in self.ports.items()
            if self._direction(name) == "input"
        }
        self.output_ports = {
            name: bundle
            for name, bundle in self.ports.items()
            if self._direction(name) == "output"
        }
        self.drive_schema = flat_schema("input", exclude=_DRIVE_EXCLUDE)
        self.output_schema = flat_schema("output")
        self._enq_field_names = {
            port: self._collect_fields(f"enq{port}__") for port in ENQ_PORTS
        }
        self._idle = {name: 0 for name in self.drive_schema}
        self.checker = IssueQueueChecker()
        self.coverage = None
        self.execution = None
        self.backend = None
        self.driver = None
        self.monitor = None
        self._drive_bus = None
        self._observe_bus = None
        self._started = False
        self._cycle = 0
        self.observations = deque(maxlen=200000)

    @staticmethod
    def _direction(group):
        for name, spec in PORT_SCHEMA:
            if name == group:
                return spec["direction"]
        raise KeyError(group)

    def _collect_fields(self, prefix):
        return {
            name[len(prefix):]
            for name in self.drive_schema
            if name.startswith(prefix)
        }

    def port(self, group):
        try:
            return self.ports[group]
        except KeyError as error:
            raise PortMapError(f"unknown port group {group!r}") from error

    def owner_of(self, source):
        return self.port_ownership.owner_of(source)

    def init_clock(self):
        if not self._clock_initialized:
            self.dut.InitClock("clock")
            self._clock_initialized = True

    async def start(self):
        """Acquire the single clock owner and start driver, monitor, coverage."""
        if self._started:
            return self
        from suites.backend.vec_region.testbenches.iq_vialu_vidiv_vfmac_vfdiv.coverage import TransactionCoverage, build_signal_coverage

        self.init_clock()
        self._drive_bus, self.drive_schema = flat_bus(
            self.dut, "input", path="drive", exclude=_DRIVE_EXCLUDE
        )
        self._observe_bus, self.output_schema = flat_bus(
            self.dut, "output", path="observe"
        )
        self._idle = {name: 0 for name in self.drive_schema}
        self._enq_field_names = {
            port: self._collect_fields(f"enq{port}__") for port in ENQ_PORTS
        }

        self.coverage = TransactionCoverage()
        self.backend = XCommClockBackend(self.dut)
        self.driver = IssueQueueDriver(self.dut, self._drive_bus, self._idle)
        self.monitor = IssueQueueMonitor(self.dut, self._observe_bus)
        # Direct signal groups are clock-bound; transaction groups are sampled
        # explicitly by the monitor/checker on the same snapshot path.
        groups = build_signal_coverage(
            self.backend.clock, self.dut, transaction_coverage=None
        )
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            coverage=groups,
        )
        await self.execution.__aenter__()
        self._started = True
        return self

    async def stop(self):
        """Close the Execution (components first), leaving the DUT to its fixture."""
        if not self._started:
            return
        execution = self.execution
        self._started = False
        self.execution = None
        try:
            if execution is not None:
                await execution.__aexit__(None, None, None)
        finally:
            self.driver = None
            self.monitor = None
            self.backend = None

    async def __aenter__(self):
        return await self.start()

    async def __aexit__(self, exc_type, exc, traceback):
        await self.stop()

    # -- value validation --------------------------------------------------------
    def _check_value(self, key, value):
        """Return ``value`` as an int, rejected if it cannot fit the real pin."""
        if isinstance(value, bool):
            value = int(value)
        if not isinstance(value, int):
            raise PortMapError(
                f"field {key!r} must be an integer, got {type(value).__name__}"
            )
        spec = self.drive_schema.get(key)
        if spec is None:
            raise PortMapError(f"unknown drive field {key!r}")
        width = spec.width
        if width is not None and not (0 <= value < (1 << width)):
            raise PortMapError(
                f"field {key!r} value {value} does not fit its {width}-bit pin"
            )
        return value

    def _merge_requests(self, *parts):
        """Merge request fragments, rejecting a field driven more than once."""
        merged = {}
        for part in parts:
            if not part:
                continue
            if not isinstance(part, Mapping):
                raise PortMapError(
                    f"request fragment must be a mapping, got {type(part).__name__}"
                )
            for key, value in part.items():
                if key in merged:
                    raise PortMapError(
                        f"duplicate drive of field {key!r} in one transaction"
                    )
                merged[key] = self._check_value(key, value)
        return merged

    def _request(self, request):
        """Normalise and validate a whole-cycle request, filling idle pins."""
        values = dict(self._idle)
        if request:
            if not isinstance(request, Mapping):
                raise PortMapError(
                    f"request must be a mapping, got {type(request).__name__}"
                )
            for key, value in request.items():
                if key not in values:
                    raise PortMapError(f"unknown drive field {key!r}")
                values[key] = self._check_value(key, value)
        return values

    # -- raw cycle control -------------------------------------------------------
    async def cycle(self, request=None):
        """Drive one cycle and return the snapshot at its ending edge."""
        if not self._started:
            raise RuntimeError("environment is not started")
        await self.driver.send(self._request(request))
        transfer = await self.monitor.recv()
        observation = Observation(cycle=self._cycle, values=transfer.value)
        self._cycle += 1
        self.observations.append(observation)
        return observation

    async def step(self, request=None):
        """Drive one request cycle plus one idle cycle; return the post-apply edge."""
        await self.cycle(request)
        return await self.cycle(None)

    async def step_result(self, request=None):
        """Like :meth:`step`, but keep both the pre- and post-apply snapshots."""
        normalised = self._request(request)
        pre = await self.cycle(normalised)
        post = await self.cycle(None)
        return StepResult(request=normalised, pre=pre, post=post)

    async def idle(self, cycles=1):
        observation = None
        for _ in range(cycles):
            observation = await self.cycle(None)
        return observation

    async def reset(self):
        """Assert asynchronous reset for one edge and settle one idle cycle."""
        await self.cycle({"clock_reset__reset": 1})
        return await self.cycle(None)

    # -- enqueue -----------------------------------------------------------------
    def make_entry(self, **overrides):
        """Build a complete legal enqueue payload (explicit baseline + overrides).

        The baseline is an explicit mapping for every real packed payload field,
        so no input pin is silently left at an unspecified value.  Unknown keys
        and out-of-range values are rejected here and again when the entry is
        turned into a request.
        """
        entry = {name: 0 for name in self._enq_field_names[0]}
        entry["valid"] = 1
        for name in (
            "srcState_0",
            "srcState_1",
            "srcState_2",
            "srcStateV0",
            "srcStateVl",
        ):
            if name in entry:
                entry[name] = 1
        if "latency" in entry:
            entry["latency"] = 1
        for name, value in overrides.items():
            if name not in entry:
                raise PortMapError(
                    f"unknown enqueue payload field {name!r}"
                )
            entry[name] = self._check_value(f"enq0__{name}", value)
        return entry

    def entry_request(self, port, entry):
        """Validate one entry against the real enq channel and return its request."""
        if port not in ENQ_PORTS:
            raise PortMapError(f"enqueue port must be one of {ENQ_PORTS}, got {port!r}")
        if not isinstance(entry, Mapping):
            raise PortMapError(
                f"enqueue entry must be a mapping, got {type(entry).__name__}"
            )
        payload = dict(entry)
        payload.setdefault("valid", 1)
        allowed = self._enq_field_names[port]
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise PortMapError(
                f"unknown enqueue field(s) {unknown} for enq{port}"
            )
        missing = sorted(allowed - set(payload))
        if missing:
            raise PortMapError(
                f"missing enqueue field(s) {missing} for enq{port}; "
                "provide the complete packed payload"
            )
        request = {}
        prefix = f"enq{port}__"
        for name in allowed:
            request[prefix + name] = self._check_value(
                prefix + name, payload[name]
            )
        return request

    def build_enqueue_request(self, entry0=None, entry1=None):
        """Build a validated enqueue request without driving any pins."""
        if entry0 is None and entry1 is None:
            raise PortMapError("enqueue requires entry0 and/or entry1")
        parts = []
        if entry0 is not None:
            parts.append(self.entry_request(0, entry0))
        if entry1 is not None:
            parts.append(self.entry_request(1, entry1))
        return self._merge_requests(*parts)

    async def enqueue_transaction(self, entry0=None, entry1=None):
        """Submit an enqueue request and return request + occupancy transition."""
        result = await self.step_result(
            self.build_enqueue_request(entry0=entry0, entry1=entry1)
        )
        return EnqueueOutcome(
            request=result.request, pre=result.pre, post=result.post
        )

    async def enqueue(self, entry0=None, entry1=None):
        """Convenience: return only the post-apply observation of an enqueue."""
        outcome = await self.enqueue_transaction(entry0=entry0, entry1=entry1)
        return outcome.post

    # -- flush / response / busy / wakeup ---------------------------------------
    async def flush(
        self,
        level=0,
        robIdx_flag=0,
        robIdx_value=0,
        robIdx_isFormer=0,
        valid=1,
    ):
        if int(level) not in (0, 1):
            raise PortMapError(f"flush level must be 0 or 1, got {level!r}")
        return await self.step(
            {
                "flush__valid": valid,
                "flush__level": level,
                "flush__robIdx_flag": robIdx_flag,
                "flush__robIdx_value": robIdx_value,
                "flush__robIdx_isFormer": robIdx_isFormer,
            }
        )

    def build_response_request(
        self, is0_success=0, is0_fail=0, is1_success=0, is1_fail=0
    ):
        """Build one validated response event request without driving pins."""
        return self._merge_requests(
            {
                "response__is0_success": is0_success,
                "response__is0_fail": is0_fail,
                "response__is1_success": is1_success,
                "response__is1_fail": is1_fail,
            }
        )

    async def respond_transaction(
        self, is0_success=0, is0_fail=0, is1_success=0, is1_fail=0
    ):
        """Drive one response event and keep the pre-apply issue snapshot."""
        return await self.step_result(
            self.build_response_request(
                is0_success=is0_success,
                is0_fail=is0_fail,
                is1_success=is1_success,
                is1_fail=is1_fail,
            )
        )

    async def respond(
        self, is0_success=0, is0_fail=0, is1_success=0, is1_fail=0
    ):
        """Drive one response event; success deletes, fail only clears issued."""
        result = await self.respond_transaction(
            is0_success=is0_success,
            is0_fail=is0_fail,
            is1_success=is1_success,
            is1_fail=is1_fail,
        )
        return result.post

    async def set_busy(
        self,
        vp_read=0,
        v0_read=0,
        vp_normal_block=0,
        vp_nonfixed_block=0,
        v0_normal_block=0,
        v0_nonfixed_block=0,
    ):
        return await self.step(
            {
                "busy_in__vp_read": vp_read,
                "busy_in__v0_read": v0_read,
                "busy_in__vp_normal_block": vp_normal_block,
                "busy_in__vp_nonfixed_block": vp_nonfixed_block,
                "busy_in__v0_normal_block": v0_normal_block,
                "busy_in__v0_nonfixed_block": v0_nonfixed_block,
            }
        )

    def build_wakeup_request(
        self, source, index, pdest, *, delay=0, wen=1, other=None
    ):
        """Build one validated wakeup request for a single source entry."""
        if source not in WAKEUP_SOURCES:
            raise PortMapError(
                f"unknown wakeup source {source!r}; expected {sorted(WAKEUP_SOURCES)}"
            )
        limit = WAKEUP_SOURCES[source]
        if not isinstance(index, int) or not (0 <= index < limit):
            raise PortMapError(
                f"wakeup index {index!r} out of range 0..{limit - 1} for source "
                f"{source!r}"
            )
        prefix = f"wakeup_{source}__wakeup{index}_"
        if prefix + "wen" not in self.drive_schema:
            raise PortMapError(f"wakeup source {source!r} has no entry {index}")
        request = {}
        request[prefix + "wen"] = wen
        request[prefix + "pdest"] = pdest
        if prefix + "delay" in self.drive_schema:
            request[prefix + "delay"] = delay
        elif delay not in (0, None):
            raise PortMapError(
                f"wakeup source {source!r} entry {index} has no delay field"
            )
        return self._merge_requests(request, other or {})

    async def wakeup(self, source, index, pdest, *, delay=0, wen=1, other=None):
        return await self.step(
            self.build_wakeup_request(
                source, index, pdest, delay=delay, wen=wen, other=other
            )
        )

    # -- coverage ----------------------------------------------------------------
    def sample_transaction_coverage(self, group_name, point_values):
        """Sample a transaction point on the monitor's consumption path."""
        if self.coverage is None:
            raise RuntimeError("coverage is not installed for this environment")
        return self.coverage.sample(group_name, point_values)

    def install_coverage(self, backend):  # pragma: no cover - compatibility shim
        """Deprecated: the environment already installs coverage in start()."""
        raise RuntimeError("coverage is installed by IssueQueueEnv.start()")

    async def finish(self):
        """Close the Execution; the DUT is finished by the owning fixture."""
        await self.stop()


Env = IssueQueueEnv
