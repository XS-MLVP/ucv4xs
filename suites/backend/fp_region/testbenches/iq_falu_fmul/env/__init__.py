"""Native DUT binding, port bundles and ownership checks.

The schema below mirrors the real generated wrapper
``dut/IssueQueueFaluFmul/__init__.py``: every exported pin appears once with its
real width.  ``Bundle.bind`` enforces the declared width, so an internal width
that no longer matches the export raises instead of silently padding.  The
ownership check additionally refuses missing pins, direction mismatches,
duplicate claims and claim conflicts between the driven-input and observed-output
bundles.

``clock`` is owned by the ``XClock`` backend; it is deliberately not part of any
driven bundle so the backend remains the single writer of the clock pin.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Iterator, Mapping, Sequence

from toffee import (
    Bundle,
    ClockCycles,
    Execution,
    Field,
    RisingEdge,
    SamplingMonitor,
    SignalDriver,
)

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueFaluFmul = _ucv_load_dut_class('iq_falu_fmul')

from suites.backend.fp_region.testbenches.iq_falu_fmul.transactions import (
    BusyTableRead,
    EnqOffer,
    EnqRequest,
    FlushRequest,
    Response,
    TransactionError,
    WakeupEvent,
    contract_accepts,
)

# The clock pin is driven by the XClock backend that owns the simulation time.
BACKEND_CLOCK = "clock"


class PortMapError(ValueError):
    """Raised when the declared bundle port map disagrees with the real export."""


def _field(name: str, width: int) -> Field:
    return Field(name, width)


def _enq_schema(index: int) -> dict[str, Any]:
    prefix = f"in_enq_{index}_bits_"
    return {
        "valid": _field(f"in_enq_{index}_valid", 1),
        "fuType": _field(prefix + "fuType", 32),
        "opcode": _field(prefix + "opcode", 12),
        "src12Rev": _field(prefix + "src12Rev", 1),
        "srcType": [_field(prefix + f"srcType_{i}", 4) for i in range(3)],
        "uopIdx": _field(prefix + "uopIdx", 3),
        "lastUop": _field(prefix + "lastUop", 1),
        "fpWen": _field(prefix + "fpWen", 1),
        "frm": _field(prefix + "frm", 3),
        "fflagsWen": _field(prefix + "fflagsWen", 1),
        "latency": _field(prefix + "latency", 3),
        "robIdx_flag": _field(prefix + "robIdx_flag", 1),
        "robIdx_value": _field(prefix + "robIdx_value", 8),
        "robIdx_isFormer": _field(prefix + "robIdx_isFormer", 1),
        "chanelIdx": _field(prefix + "chanelIdx", 3),
        "psrc": [_field(prefix + f"psrc_{i}", 8) for i in range(3)],
        "pdest": _field(prefix + "pdest", 8),
        "srcState": [_field(prefix + f"srcState_{i}", 1) for i in range(3)],
        "srcLoadDependency": [
            [_field(prefix + f"srcLoadDependency_{src}_{dep}", 2) for dep in range(3)]
            for src in range(3)
        ],
    }


def _resp_schema(tag: str) -> dict[str, Any]:
    prefix = f"in_resps_{tag}_0_"
    return {
        "fail": _field(prefix + "fail", 1),
        "success": _field(prefix + "success", 1),
        "srcCancel": [_field(prefix + f"srcCancel_{i}", 1) for i in range(3)],
    }


def _wakeup_m4_schema(index: int) -> dict[str, Any]:
    prefix = f"in_wakeup_fpWbM4Vec_{index}_"
    return {
        "wen": _field(prefix + "wen", 1),
        "pdest": _field(prefix + "pdest", 8),
        "isLoad": _field(prefix + "isLoad", 1),
    }


def _wakeup_m2_schema(kind: str, index: int) -> dict[str, Any]:
    prefix = f"in_wakeup_fpWb{kind}Vec_{index}_"
    return {
        "wen": _field(prefix + "wen", 1),
        "pdest": _field(prefix + "pdest", 8),
        "loadDependency": [
            _field(prefix + f"loadDependency_{dep}", 2) for dep in range(3)
        ],
    }


# Driven input pins.  The clock is backend-owned and intentionally absent.
INPUT_SCHEMA: dict[str, Any] = {
    "reset": _field("reset", 1),
    "flush": {
        "valid": _field("in_flush_valid", 1),
        "level": _field("in_flush_bits_level", 1),
        "robIdx_flag": _field("in_flush_bits_robIdx_flag", 1),
        "robIdx_value": _field("in_flush_bits_robIdx_value", 8),
        "robIdx_isFormer": _field("in_flush_bits_robIdx_isFormer", 1),
    },
    "enq": [_enq_schema(0), _enq_schema(1)],
    "resps": {
        "is0": _resp_schema("is0"),
        "is1": _resp_schema("is1"),
        "ex0": _resp_schema("ex0"),
        "ex1": _resp_schema("ex1"),
        "ex0RespFailLat1": [
            _field(f"in_resps_ex0RespFailLat1_{i}", 1) for i in range(4)
        ],
    },
    "busyTable": _field("in_fromWbFuBusyTable_fpWbFuBusyTableRead_0", 12),
    "wakeup": {
        "m4": [_wakeup_m4_schema(i) for i in range(7)],
        "m2": [_wakeup_m2_schema("M2", i) for i in range(7)],
        "m2d1": [_wakeup_m2_schema("M2D1", i) for i in range(7)],
    },
    "ldCancel": [_field(f"in_ldCancel_{i}_ld2Cancel", 1) for i in range(3)],
}


def _deq_schema() -> dict[str, Any]:
    prefix = "out_deq_0_bits_"
    return {
        "valid": _field("out_deq_0_valid", 1),
        "fuType": _field(prefix + "fuType", 32),
        "opcode": _field(prefix + "opcode", 12),
        "robIdx_flag": _field(prefix + "robIdx_flag", 1),
        "robIdx_value": _field(prefix + "robIdx_value", 8),
        "robIdx_isFormer": _field(prefix + "robIdx_isFormer", 1),
        "chanelIdx": _field(prefix + "chanelIdx", 3),
        "uopIdx": _field(prefix + "uopIdx", 3),
        "gpRen": [_field(prefix + f"gpRen_{i}", 1) for i in range(3)],
        "fpRen": [_field(prefix + f"fpRen_{i}", 1) for i in range(3)],
        "vpRen": [_field(prefix + f"vpRen_{i}", 1) for i in range(3)],
        "psrc": [_field(prefix + f"psrc_{i}", 8) for i in range(3)],
        "bypassDelay": [_field(prefix + f"bypassDelay_{i}", 2) for i in range(3)],
        "bypassSource": [
            {"idx": _field(prefix + f"bypassSource_{i}_idx", 4)} for i in range(3)
        ],
        "fmaSrc3Wait": _field(prefix + "fmaSrc3Wait", 2),
        "fmaSrc3LoadM4": _field(prefix + "fmaSrc3LoadM4", 1),
        "fpWen": _field(prefix + "fpWen", 1),
        "pdest": _field(prefix + "pdest", 8),
        "fflagsWen": _field(prefix + "fflagsWen", 1),
        "latency": _field(prefix + "latency", 3),
        "src12Rev": _field(prefix + "src12Rev", 1),
        "frm": _field(prefix + "frm", 3),
        "loadDependency": [
            [_field(prefix + f"loadDependency_{src}_{dep}", 2) for dep in range(3)]
            for src in range(3)
        ],
    }


# Observed output pins.
OUTPUT_SCHEMA: dict[str, Any] = {
    "busyTable": {
        "valid": _field(
            "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid", 1
        ),
        "bits": _field(
            "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_bits", 4
        ),
    },
    "deq": _deq_schema(),
    "canAccept": _field("out_canAccept", 1),
    "validNum": _field("out_validNum", 5),
}


def iter_fields(node: Any, path: str) -> Iterator[tuple[str, Field]]:
    """Yield ``(path, Field)`` for every leaf in a nested port schema."""

    if isinstance(node, Field):
        yield path, node
    elif isinstance(node, Mapping):
        for name, child in node.items():
            yield from iter_fields(child, f"{path}.{name}")
    elif isinstance(node, (list, tuple)):
        for index, child in enumerate(node):
            yield from iter_fields(child, f"{path}[{index}]")
    else:  # pragma: no cover - defensive, schema is static
        raise TypeError(f"{path} is not a port schema node: {node!r}")


def zero_values(node: Any) -> Any:
    """Build the idle value tree (all zeros) matching a schema."""

    if isinstance(node, Field):
        return 0
    if isinstance(node, Mapping):
        return {name: zero_values(child) for name, child in node.items()}
    if isinstance(node, (list, tuple)):
        return [zero_values(child) for child in node]
    raise TypeError(f"not a schema node: {node!r}")


IDLE_INPUTS = zero_values(INPUT_SCHEMA)


def build_input_bundle(dut: DUTIssueQueueFaluFmul) -> Bundle:
    """Bind every exported driven input pin; width mismatches raise here."""

    return Bundle.bind(dut, INPUT_SCHEMA, path="inputs")


def build_output_bundle(dut: DUTIssueQueueFaluFmul) -> Bundle:
    """Bind every exported output pin; width mismatches raise here."""

    return Bundle.bind(dut, OUTPUT_SCHEMA, path="outputs")


def actual_pin_map(dut: DUTIssueQueueFaluFmul) -> dict[str, tuple[int, bool]]:
    """Return ``name -> (width, is_output)`` for the real exported pins."""

    pins: dict[str, tuple[int, bool]] = {}
    for name in dut.xport.GetKeys():
        signal = dut.xport.Get(name)
        width = int(signal.W())
        pins[name] = (1 if width == 0 else width, bool(signal.IsOutIO()))
    return pins


@dataclass(frozen=True)
class PortOwnership:
    """Resolved ownership of the real export."""

    input_names: frozenset[str]
    output_names: frozenset[str]
    clock: str
    input_count: int
    output_count: int


def validate_port_ownership(
    dut: DUTIssueQueueFaluFmul,
    input_bundle: Bundle | None = None,
    output_bundle: Bundle | None = None,
    *,
    input_schema: Mapping[str, Any] = INPUT_SCHEMA,
    output_schema: Mapping[str, Any] = OUTPUT_SCHEMA,
) -> PortOwnership:
    """Cross-check declared bundles against the real exported pins.

    Fails on missing fields, unknown fields, direction mismatches, width
    mismatches, duplicate claims and input/output claim conflicts.  It never
    fills a missing field with a default zero.
    """

    if input_bundle is None:
        input_bundle = Bundle.bind(dut, input_schema, path="inputs")
    if output_bundle is None:
        output_bundle = Bundle.bind(dut, output_schema, path="outputs")

    actual = actual_pin_map(dut)
    input_entries = list(iter_fields(input_schema, "inputs"))
    output_entries = list(iter_fields(output_schema, "outputs"))

    errors: list[str] = []

    input_sources = [field.source for _, field in input_entries]
    output_sources = [field.source for _, field in output_entries]

    claims: dict[str, int] = {}
    for source in (*input_sources, *output_sources):
        claims[source] = claims.get(source, 0) + 1
    duplicates = sorted(source for source, count in claims.items() if count > 1)
    if duplicates:
        errors.append(f"duplicate port claims: {duplicates}")

    for path, field in input_entries:
        if field.source not in actual:
            errors.append(f"{path}: declared input {field.source!r} is not exported")
            continue
        width, is_output = actual[field.source]
        if is_output:
            errors.append(f"{path}: {field.source!r} is an output, not drivable")
        if field.width is not None and field.width != width:
            errors.append(
                f"{path}: {field.source!r} width declared={field.width} actual={width}"
            )

    for path, field in output_entries:
        if field.source not in actual:
            errors.append(f"{path}: declared output {field.source!r} is not exported")
            continue
        width, is_output = actual[field.source]
        if not is_output:
            errors.append(f"{path}: {field.source!r} is an input, not observable output")
        if field.width is not None and field.width != width:
            errors.append(
                f"{path}: {field.source!r} width declared={field.width} actual={width}"
            )

    actual_inputs = {
        name for name, (_, is_output) in actual.items()
        if not is_output and name != BACKEND_CLOCK
    }
    actual_outputs = {
        name for name, (_, is_output) in actual.items() if is_output
    }

    missing_inputs = sorted(actual_inputs - set(input_sources))
    extra_inputs = sorted(set(input_sources) - actual_inputs)
    missing_outputs = sorted(actual_outputs - set(output_sources))
    extra_outputs = sorted(set(output_sources) - actual_outputs)
    if missing_inputs:
        errors.append(f"unclaimed exported inputs (would be silently idle): {missing_inputs}")
    if extra_inputs:
        errors.append(f"declared inputs absent from export: {extra_inputs}")
    if missing_outputs:
        errors.append(f"unobserved exported outputs: {missing_outputs}")
    if extra_outputs:
        errors.append(f"declared outputs absent from export: {extra_outputs}")

    if BACKEND_CLOCK in claims:
        errors.append(f"{BACKEND_CLOCK!r} must stay owned by the XClock backend")

    leaf_count = len(dict(input_bundle.leaves()))
    if leaf_count != len(input_sources):
        errors.append(
            f"input bundle leaves={leaf_count} declared={len(input_sources)}"
        )
    out_leaf_count = len(dict(output_bundle.leaves()))
    if out_leaf_count != len(output_sources):
        errors.append(
            f"output bundle leaves={out_leaf_count} declared={len(output_sources)}"
        )

    if errors:
        raise PortMapError("; ".join(errors))

    return PortOwnership(
        input_names=frozenset(input_sources),
        output_names=frozenset(output_sources),
        clock=BACKEND_CLOCK,
        input_count=len(input_sources),
        output_count=len(output_sources),
    )

# ---------------------------------------------------------------------------
# Values, same-edge snapshot, driver and environment assembly
# ---------------------------------------------------------------------------


def to_plain(node: Any) -> Any:
    """Convert a sampled BundleValue tree into plain Python ints/dicts/lists."""

    if isinstance(node, Mapping):
        return {name: to_plain(child) for name, child in node.items()}
    if isinstance(node, (list, tuple)):
        return [to_plain(child) for child in node]
    as_int = getattr(node, "as_int", None)
    if callable(as_int):
        return int(as_int())
    return int(node)


def _merge_values(base: Mapping, overrides: Mapping, path: str) -> Mapping:
    for key, value in overrides.items():
        if key not in base:
            raise KeyError(f"{path}.{key}: unknown input field")
        current = base[key]
        if isinstance(current, Mapping) or isinstance(value, Mapping):
            base[key] = _merge_values(current, value, f"{path}.{key}")
        elif isinstance(current, list) or isinstance(value, list):
            base[key] = _merge_list(current, value, f"{path}.{key}")
        else:
            base[key] = value
    return base


def _merge_list(base: list, overrides: Any, path: str) -> list:
    if not isinstance(overrides, (list, tuple)):
        raise TypeError(f"{path}: expected a list of overrides")
    if len(overrides) > len(base):
        raise IndexError(f"{path}: {len(overrides)} overrides for {len(base)} slots")
    result = list(base)
    for index, value in enumerate(overrides):
        current = result[index]
        if isinstance(current, Mapping) or isinstance(value, Mapping):
            result[index] = _merge_values(current, value, f"{path}[{index}]")
        elif isinstance(current, list) or isinstance(value, list):
            result[index] = _merge_list(current, value, f"{path}[{index}]")
        else:
            result[index] = value
    return result


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable same-edge snapshot of all driven inputs and observed outputs."""

    inputs: Any
    outputs: Any

    def inputs_plain(self) -> dict:
        return to_plain(self.inputs)

    def outputs_plain(self) -> dict:
        return to_plain(self.outputs)


@dataclass(frozen=True)
class CycleResult:
    """Record of one transaction-level drive plus its same-edge snapshot.

    ``offer`` is the request/accept record for any enqueue offer on this edge;
    it is a contract-level record, never proof that the DUT stored the item.
    ``snapshot`` is the immutable same-edge input/output sample taken at the
    rising edge on which these transactions were presented.
    """

    offer: EnqOffer | None
    flush: FlushRequest | None
    responses: tuple[Response, ...]
    busy_table: BusyTableRead | None
    wakeups: tuple[WakeupEvent, ...]
    snapshot: CycleSnapshot


class CycleMonitor(SamplingMonitor):
    """Capture every input/output channel at one explicit rising edge."""

    def __init__(
        self,
        trigger: Any,
        input_bundle: Bundle,
        output_bundle: Bundle,
        *,
        capacity: int = 256,
    ) -> None:
        self.inputs = input_bundle
        self.outputs = output_bundle
        super().__init__(
            trigger,
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture(self, event: Any) -> CycleSnapshot:
        return CycleSnapshot(
            inputs=self.inputs.sample(),
            outputs=self.outputs.sample(),
        )


class IssueQueueFaluFmulInputs(SignalDriver):
    """Single owner of every driven input pin (the clock stays backend-owned)."""

    def __init__(self, clock: Any, inputs: Bundle) -> None:
        self.clock = clock
        self.inputs = inputs
        self.idle = zero_values(INPUT_SCHEMA)
        super().__init__(
            [signal for _, signal in inputs.leaves()],
            name="IssueQueueFaluFmulInputs",
        )

    def values_for(self, overrides: Mapping | None) -> dict:
        values = zero_values(INPUT_SCHEMA)
        if overrides:
            values = _merge_values(values, overrides, "inputs")
        return values

    async def drive(self, overrides: Mapping | None = None, *, cycles: int = 1):
        """Drive one valid request/level for ``cycles`` edges, then idle."""

        self._claim()
        self.inputs.drive(self.values_for(overrides))
        try:
            await ClockCycles(self.clock, cycles)
        finally:
            self.inputs.drive(self.idle)

    async def idle_cycle(self, *, cycles: int = 1):
        self._claim()
        self.inputs.drive(self.idle)
        await ClockCycles(self.clock, cycles)

    async def send(self, request: Mapping | None) -> None:
        await self.drive(request, cycles=1)


class IssueQueueFaluFmulEnv:
    """Assemble the real DUT with one driver, one monitor and one checker.

    The environment never calls ``Step`` directly: the ``Execution`` and its
    ``XCommClockBackend`` are the single time advancer.  It also never resets or
    fabricates responses during teardown.
    """

    def __init__(self, dut, backend, driver, monitor, coverage_model, checker):
        self.dut = dut
        self.backend = backend
        self.clock = dut.GetXClock()
        self.driver = driver
        self.monitor = monitor
        self.coverage_model = coverage_model
        self.checker = checker
        self.execution = None

    async def __aenter__(self):
        if self.execution is not None:
            raise RuntimeError("environment is already entered")
        execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            coverage=[self.coverage_model.instances["output"]],
        )
        await execution.__aenter__()
        self.execution = execution
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        execution = self.execution
        self.execution = None
        if execution is not None:
            await execution.__aexit__(exc_type, exc, traceback)

    async def reset(self):
        """Apply asynchronous active-high reset, then release it.

        Each ``driver.drive`` captures one snapshot per advanced edge.  The
        monitor queue must be drained in lock-step here, otherwise later
        ``next_snapshot`` calls return stale reset-edge samples instead of the
        edge the test just drove.
        """

        await self.driver.drive({"reset": 1}, cycles=2)
        await self._consume(2)
        await self.driver.drive({"reset": 0}, cycles=1)
        await self._consume(1)

    async def _consume(self, cycles: int) -> list["CycleSnapshot"]:
        """Pop exactly ``cycles`` captured snapshots so reads stay edge-aligned."""

        return [await self.next_snapshot() for _ in range(cycles)]

    async def apply(self, overrides: Mapping | None = None, *, cycles: int = 1):
        await self.driver.drive(overrides, cycles=cycles)
        await self._consume(cycles)

    def _enqueue_overlay(self, requests: Sequence[EnqRequest | None]) -> dict:
        """Translate enqueue offers (index = port) into an input overlay."""

        if len(requests) > 2:
            raise TransactionError(
                f"at most 2 enqueue ports; got {len(requests)}"
            )
        slots: list[dict] = []
        for index, request in enumerate(requests):
            if request is None:
                slots.append({})
            elif isinstance(request, EnqRequest):
                fields = request.to_port_fields()
                fields["valid"] = 1
                slots.append(fields)
            else:
                raise TransactionError(
                    f"enq[{index}] is not an EnqRequest: {request!r}"
                )
        return {"enq": slots}

    async def apply_cycle(
        self,
        *,
        enq: Sequence[EnqRequest | None] = (),
        flush: FlushRequest | None = None,
        responses: Iterable[Response] = (),
        busy_table: BusyTableRead | None = None,
        wakeups: Iterable[WakeupEvent] = (),
    ) -> CycleResult:
        """Present one validated transaction set and return the same-edge snapshot.

        Tests pass transaction objects only; no physical pin is touched here and
        no extra ``Step`` is issued -- ``driver.drive`` advances exactly one edge
        through the single ``Execution``.  The offer record distinguishes the
        requested/accept phases; actual occupancy still needs an independent
        compare.
        """

        overrides: dict = {}
        offer: EnqOffer | None = None
        enq_seq = tuple(enq)
        if enq_seq:
            overrides.update(self._enqueue_overlay(enq_seq))
            offer = contract_accepts(enq_seq, flush)

        if flush is not None:
            if not isinstance(flush, FlushRequest):
                raise TransactionError(f"flush is not a FlushRequest: {flush!r}")
            overrides["flush"] = flush.to_port_fields()

        resp_seq = tuple(responses)
        if resp_seq:
            resp_overlay: dict = {}
            for response in resp_seq:
                if not isinstance(response, Response):
                    raise TransactionError(
                        f"response is not a Response: {response!r}"
                    )
                resp_overlay[response.channel] = response.to_port_fields()
            overrides["resps"] = resp_overlay

        if busy_table is not None:
            if not isinstance(busy_table, BusyTableRead):
                raise TransactionError(
                    f"busy_table is not a BusyTableRead: {busy_table!r}"
                )
            overrides["busyTable"] = busy_table.value

        wake_seq = tuple(wakeups)
        if wake_seq:
            wake_overlay: dict = {}
            for wakeup in wake_seq:
                if not isinstance(wakeup, WakeupEvent):
                    raise TransactionError(
                        f"wakeup is not a WakeupEvent: {wakeup!r}"
                    )
                overlay = wakeup.to_wakeup_override()["wakeup"]
                for kind, slots in overlay.items():
                    target = wake_overlay.setdefault(
                        kind, [{} for _ in range(7)]
                    )
                    for index, slot in enumerate(slots):
                        if slot:
                            target[index] = slot
            overrides["wakeup"] = wake_overlay

        await self.driver.drive(overrides, cycles=1)
        snapshot = await self.next_snapshot()
        self._sample_enq(enq_seq, offer, flush)
        return CycleResult(
            offer=offer,
            flush=flush,
            responses=resp_seq,
            busy_table=busy_table,
            wakeups=wake_seq,
            snapshot=snapshot,
        )

    def _sample_enq(self, enq_seq, offer, flush) -> None:
        """Record the enqueue request/accept classification for this edge.

        Acceptance is the contract rule ``valid & ~flush_valid`` (P-ENQ); the
        observed occupancy is compared separately by the calling test.  The
        deferred overwrite classification is sampled from the dedicated
        observation test, never inferred here.
        """

        if not enq_seq and flush is None:
            return
        req_count = sum(1 for request in enq_seq if request is not None)
        if req_count == 0:
            suppress = 0
        elif offer is not None and offer.suppressed:
            suppress = 2
        else:
            suppress = 1
        accept_count = len(offer.accepted) if offer is not None else 0
        self.coverage_model.sample_enq(req_count, accept_count, suppress, 0)

    async def offer_enq(
        self,
        *requests: EnqRequest | None,
        flush: FlushRequest | None = None,
    ) -> CycleResult:
        """Convenience for a single enqueue-offer edge."""

        return await self.apply_cycle(enq=tuple(requests), flush=flush)

    async def send_response(self, *responses: Response) -> CycleResult:
        """Convenience for a response/completion edge."""

        return await self.apply_cycle(responses=tuple(responses))

    async def send_flush(self, flush: FlushRequest) -> CycleResult:
        """Convenience for a flush edge."""

        return await self.apply_cycle(flush=flush)

    async def observe(self, cycles: int = 1) -> list[CycleSnapshot]:
        """Advance idle edges and return their same-edge snapshots."""

        if cycles < 0:
            raise TransactionError(f"observe cycles must be >= 0, got {cycles}")
        snapshots: list[CycleSnapshot] = []
        for _ in range(cycles):
            await self.driver.idle_cycle()
            snapshots.append(await self.next_snapshot())
        return snapshots

    async def finish(self, *, observe_cycles: int = 1) -> list[CycleSnapshot]:
        """End/teardown phase: observe idle edges only.

        It never fabricates a response, issue or reset to settle outstanding
        obligations; settlement is the caller's independent :class:`FinishReport`
        accounting.
        """

        return await self.observe(observe_cycles)

    async def idle(self, *, cycles: int = 1):
        await self.driver.idle_cycle(cycles=cycles)
        await self._consume(cycles)

    async def next_snapshot(self) -> CycleSnapshot:
        transfer = await self.monitor.recv()
        return transfer.value

    async def collect(self, count: int) -> list[CycleSnapshot]:
        return [await self.next_snapshot() for _ in range(count)]
