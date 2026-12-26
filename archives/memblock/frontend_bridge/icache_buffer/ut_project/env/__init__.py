"""Toffee verification environment for the real ICacheBuffer DUT.

Responsibilities:
* bind the 33 real top-level ports through a Toffee `Bundle` with explicit
  width/direction checks and unique driver ownership;
* expose reset and transaction-level A/D APIs without tests touching raw pins;
* sample one immutable all-channel snapshot per rising clock edge through a
  Toffee `SamplingMonitor`, and consume that single stream in one place to
  update the independent input-history checker, compare through a Toffee
  `Scoreboard`, and sample transaction coverage;
* own one `Execution` with `XCommClockBackend(dut.GetXClock())` and the
  bound pin coverage groups; release components/Execution, then backend, then
  let the root fixture release the DUT.

Sampling semantics follow the signed verification specification:
A accept = `auto_in_a_valid && auto_in_a_ready` at a rising edge;
A delivery = `auto_out_a_valid && auto_out_a_ready` at a rising edge;
D accept = `auto_out_d_valid && auto_out_d_ready` at a rising edge;
D output = every `auto_in_d_valid` rising-edge beat (in.d has no ready).
All channels are captured from one immutable `DriveStable` snapshot per rising
edge, i.e. the pre-edge values the DUT samples at `posedge clock`; all
same-edge A/D fires are evaluated before any ledger update.  In-flight reset
remains open (R-RESET) and is rejected rather than silently treated as a
correctness oracle.

The transaction API separates the phases of a transfer:
emission (`submit_a`/`submit_d` or driver drive), acceptance (the observed
valid&&ready edge awaited by `offer_a`/`offer_d`), response completion
(`receive_a`/`receive_d`), completion obligations (`finish`) and resource
cleanup (`__aexit__`).  Tests use these methods and never touch raw pins or
step the clock directly.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from toffee import (
    AsyncDriver,
    Bundle,
    ClockCycles,
    DriveStable,
    Execution,
    FallingEdge,
    Field,
    MonitorClosedError,
    SamplingMonitor,
    Scoreboard,
    SignalDriver,
    SimTimeout,
    XCommClockBackend,
    XEvent,
    drive_ready_valid,
)

import coverage as coverage_model
from checker import CheckerError, ICacheBufferChecker
from transactions import (
    ARequest,
    ADelivery,
    DDelivery,
    DResponse,
)


@dataclass(frozen=True, slots=True)
class PortSpec:
    """One real top-level port: logical Bundle path, RTL name, width, direction."""

    path: tuple[str, ...]
    port: str
    width: int
    direction: str


def _spec(path: str, port: str, width: int, direction: str) -> PortSpec:
    return PortSpec(tuple(path.split(".")), port, width, direction)


# The complete real ICacheBuffer port list (ICacheBuffer.sv / design spec).
PORT_SPECS: tuple[PortSpec, ...] = (
    _spec("clock", "clock", 1, "input"),
    _spec("reset", "reset", 1, "input"),
    _spec("in_a.ready", "auto_in_a_ready", 1, "output"),
    _spec("in_a.valid", "auto_in_a_valid", 1, "input"),
    _spec("in_a.bits.source", "auto_in_a_bits_source", 4, "input"),
    _spec("in_a.bits.address", "auto_in_a_bits_address", 48, "input"),
    _spec("in_a.bits.user_alias", "auto_in_a_bits_user_alias", 2, "input"),
    _spec("in_d.valid", "auto_in_d_valid", 1, "output"),
    _spec("in_d.bits.opcode", "auto_in_d_bits_opcode", 4, "output"),
    _spec("in_d.bits.source", "auto_in_d_bits_source", 4, "output"),
    _spec("in_d.bits.denied", "auto_in_d_bits_denied", 1, "output"),
    _spec("in_d.bits.data", "auto_in_d_bits_data", 256, "output"),
    _spec("in_d.bits.corrupt", "auto_in_d_bits_corrupt", 1, "output"),
    _spec("out_a.ready", "auto_out_a_ready", 1, "input"),
    _spec("out_a.valid", "auto_out_a_valid", 1, "output"),
    _spec("out_a.bits.opcode", "auto_out_a_bits_opcode", 4, "output"),
    _spec("out_a.bits.param", "auto_out_a_bits_param", 3, "output"),
    _spec("out_a.bits.size", "auto_out_a_bits_size", 3, "output"),
    _spec("out_a.bits.source", "auto_out_a_bits_source", 4, "output"),
    _spec("out_a.bits.address", "auto_out_a_bits_address", 48, "output"),
    _spec("out_a.bits.user_alias", "auto_out_a_bits_user_alias", 2, "output"),
    _spec("out_a.bits.user_reqSource", "auto_out_a_bits_user_reqSource", 5, "output"),
    _spec("out_a.bits.corrupt", "auto_out_a_bits_corrupt", 1, "output"),
    _spec("out_d.ready", "auto_out_d_ready", 1, "output"),
    _spec("out_d.valid", "auto_out_d_valid", 1, "input"),
    _spec("out_d.bits.opcode", "auto_out_d_bits_opcode", 4, "input"),
    _spec("out_d.bits.param", "auto_out_d_bits_param", 2, "input"),
    _spec("out_d.bits.size", "auto_out_d_bits_size", 3, "input"),
    _spec("out_d.bits.source", "auto_out_d_bits_source", 4, "input"),
    _spec("out_d.bits.sink", "auto_out_d_bits_sink", 10, "input"),
    _spec("out_d.bits.denied", "auto_out_d_bits_denied", 1, "input"),
    _spec("out_d.bits.data", "auto_out_d_bits_data", 256, "input"),
    _spec("out_d.bits.corrupt", "auto_out_d_bits_corrupt", 1, "input"),
)

EXPECTED_PORT_NAMES = frozenset(spec.port for spec in PORT_SPECS)


def _signal_width(signal: Any) -> int:
    width_getter = getattr(signal, "W", None)
    if callable(width_getter):
        width = int(width_getter())
        return 1 if width == 0 else width
    width = getattr(signal, "width", None)
    if width is not None:
        return int(width)
    raise ValueError(f"cannot determine signal width for {signal!r}")


def _read_int(signal: Any) -> int:
    unsigned = getattr(signal, "U", None)
    value = unsigned() if callable(unsigned) else getattr(signal, "value", signal)
    if hasattr(value, "as_int"):
        value = value.as_int()
    return int(value)


def _insert_schema(schema: dict, path: tuple[str, ...], leaf: Field) -> None:
    node = schema
    for part in path[:-1]:
        child = node.setdefault(part, {})
        if not isinstance(child, dict):
            raise ValueError(f"schema path conflict at {part!r}")
        node = child
    if path[-1] in node:
        raise ValueError(f"duplicate Bundle field path: {'.'.join(path)}")
    node[path[-1]] = leaf


def _build_schema(specs: tuple[PortSpec, ...]) -> dict:
    schema: dict = {}
    for spec in specs:
        _insert_schema(schema, spec.path, Field(spec.port, spec.width))
    return schema


def _validate_port_specs(specs: tuple[PortSpec, ...]) -> None:
    paths: set[tuple[str, ...]] = set()
    ports: set[str] = set()
    for spec in specs:
        if spec.path in paths:
            raise ValueError(f"duplicate logical Bundle path: {'.'.join(spec.path)}")
        paths.add(spec.path)
        if spec.port in ports:
            raise ValueError(f"duplicate DUT port mapping: {spec.port}")
        ports.add(spec.port)
        if spec.width <= 0:
            raise ValueError(f"port {spec.port} has nonpositive width {spec.width}")
        if spec.direction not in {"input", "output"}:
            raise ValueError(f"port {spec.port} has invalid direction {spec.direction!r}")
    missing = sorted(EXPECTED_PORT_NAMES - ports)
    extra = sorted(ports - EXPECTED_PORT_NAMES)
    if missing:
        raise ValueError(f"missing DUT port(s) from Bundle schema: {missing}")
    if extra:
        raise ValueError(f"unexpected DUT port(s) in Bundle schema: {extra}")


def _bundle_leaf(bundle: Bundle, path: tuple[str, ...]) -> Any:
    node: Any = bundle
    for part in path:
        node = node[part]
    return node


def build_port_bundle(
    dut: Any,
    specs: tuple[PortSpec, ...] = PORT_SPECS,
    *,
    path: str = "ports",
) -> tuple[Bundle, dict]:
    """Bind the actual DUT ports through a Toffee Bundle and verify the contract.

    Missing ports, duplicate mappings, width mismatches and direction mismatches
    raise ValueError; nothing is filled with a default zero.
    """
    _validate_port_specs(tuple(specs))
    schema = _build_schema(tuple(specs))
    bundle = Bundle.bind(dut, schema, path=path)
    expected_paths = {f"{path}.{'.'.join(spec.path)}" for spec in specs}
    actual_paths = {leaf_path for leaf_path, _ in bundle.leaves()}
    if actual_paths != expected_paths:
        raise ValueError(
            "Bundle leaf set does not match the port contract: "
            f"missing={sorted(expected_paths - actual_paths)} "
            f"extra={sorted(actual_paths - expected_paths)}"
        )
    for spec in specs:
        if not hasattr(dut, spec.port):
            raise ValueError(f"missing real DUT port {spec.port}")
        signal = _bundle_leaf(bundle, spec.path)
        width = _signal_width(signal)
        if width != spec.width:
            raise ValueError(
                f"width mismatch for {spec.port}: expected={spec.width} actual={width}"
            )
        direction_getter = getattr(signal, "IsOutIO", None)
        if not callable(direction_getter):
            raise ValueError(f"cannot verify direction of {spec.port}")
        actual_output = bool(direction_getter())
        expected_output = spec.direction == "output"
        if actual_output != expected_output:
            raise ValueError(
                f"direction mismatch for {spec.port}: expected={spec.direction} "
                f"actual={'output' if actual_output else 'input'}"
            )
    return bundle, schema


def validate_driver_ownership(drivers: list[Any] | tuple[Any, ...], dut: Any) -> dict[str, str]:
    """Require each driven non-clock input port to have exactly one driver."""
    port_by_id = {id(getattr(dut, spec.port)): spec.port for spec in PORT_SPECS}
    expected = {
        spec.port
        for spec in PORT_SPECS
        if spec.direction == "input" and spec.port != "clock"
    }
    owners: dict[str, str] = {}
    for driver in drivers:
        signals = tuple(getattr(driver, "_driven_signals", ()))
        if not signals:
            raise ValueError(f"driver {getattr(driver, 'name', driver)!r} drives no signals")
        for signal in signals:
            port = port_by_id.get(id(signal))
            if port is None:
                raise ValueError(
                    f"driver {getattr(driver, 'name', driver)!r} owns a signal that is "
                    "not a real DUT port"
                )
            if port in owners:
                raise ValueError(
                    f"duplicate driver ownership for port {port}: "
                    f"{owners[port]} and {getattr(driver, 'name', driver)}"
                )
            if port not in expected:
                raise ValueError(
                    f"driver {getattr(driver, 'name', driver)!r} claims non-driven, "
                    f"clock or output port {port}"
                )
            owners[port] = getattr(driver, "name", repr(driver))
    missing = sorted(expected - set(owners))
    if missing:
        raise ValueError(f"input port(s) without a driver: {missing}")
    return owners


class ARequestDriver(AsyncDriver[ARequest, XEvent]):
    """Emit one A request and await its observed auto_in_a handshake.

    Uses Toffee's ready/valid drive protocol: payload and valid are driven in a
    falling-stable phase, rise-written pins are committed before the DriveStable
    arbitration sample, and valid is withdrawn immediately after the accepting
    rising edge.  `send()` queues the emission and returns an XTransfer whose
    awaited value is the acceptance event; the driver keeps valid/bits stable
    across non-accepting edges until the handshake.
    """

    def __init__(
        self,
        bundle: Bundle,
        *,
        clock: Any,
        ready_signal: Any,
        observed_accepts: Any = None,
        wait_accept: Any = None,
        on_emit: Any = None,
        refresh_comb: Any = None,
        max_wait_cycles: int = 256,
        capacity: int = 64,
        name: str = "a_request",
    ) -> None:
        if ready_signal is None:
            raise ValueError("ARequestDriver requires a ready signal")
        self.bundle = bundle
        self.ready_signal = ready_signal
        self.clock = clock
        self.observed_accepts = observed_accepts
        self.wait_accept = wait_accept
        self.on_emit = on_emit
        self.refresh_comb = refresh_comb
        self.max_wait_cycles = int(max_wait_cycles)
        if self.max_wait_cycles <= 0:
            raise ValueError("max_wait_cycles must be positive")
        super().__init__(
            [signal for _, signal in bundle.leaves()],
            name=name,
            capacity=capacity,
            max_active=1,
        )

    async def __aenter__(self) -> "ARequestDriver":
        await super().__aenter__()
        self.drive_idle()
        return self

    def drive_idle(self) -> None:
        self.bundle.drive(
            {
                "valid": 0,
                "bits": {"source": 0, "address": 0, "user_alias": 0},
            }
        )
        if self.refresh_comb is not None:
            self.refresh_comb()

    async def _await_bounded(self, coro, request: ARequest) -> XEvent:
        drive_task = asyncio.ensure_future(coro)

        async def _timeout() -> XEvent:
            return await SimTimeout(self.max_wait_cycles, self.clock)

        timeout_task = asyncio.ensure_future(_timeout())
        try:
            done, _ = await asyncio.wait(
                {drive_task, timeout_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            if drive_task in done:
                return drive_task.result()
            raise TimeoutError(
                f"A request was not accepted within {self.max_wait_cycles} cycles: "
                f"{request.as_dict()}"
            )
        finally:
            for task in (drive_task, timeout_task):
                if not task.done():
                    task.cancel()
            await asyncio.gather(drive_task, timeout_task, return_exceptions=True)

    async def _drive_one(self, request: ARequest) -> XEvent:
        if not isinstance(request, ARequest):
            raise TypeError(f"expected ARequest, got {type(request).__name__}")
        before_accepts = (
            self.observed_accepts() if self.observed_accepts is not None else None
        )

        def drive() -> None:
            self.bundle.drive({"valid": 1, "bits": request.as_dict()})
            if self.on_emit is not None:
                self.on_emit(request)

        event = await self._await_bounded(
            drive_ready_valid(
                self.clock,
                self.bundle["valid"],
                self.ready_signal,
                drive,
                bits=self.bundle["bits"],
            ),
            request,
        )
        if before_accepts is not None and self.wait_accept is not None:
            await self.wait_accept(before_accepts)
        return event


class DResponseDriver(AsyncDriver[DResponse, XEvent]):
    """Emit one D response and await its observed auto_out_d handshake.

    Uses the same ready/valid drive protocol as the A driver.  in.d has no
    ready: response completion is observed separately through `receive_d` per
    valid beat.
    """

    def __init__(
        self,
        bundle: Bundle,
        *,
        clock: Any,
        ready_signal: Any,
        observed_accepts: Any = None,
        wait_accept: Any = None,
        on_emit: Any = None,
        refresh_comb: Any = None,
        max_wait_cycles: int = 256,
        capacity: int = 64,
        name: str = "d_response",
    ) -> None:
        if ready_signal is None:
            raise ValueError("DResponseDriver requires a ready signal")
        self.bundle = bundle
        self.ready_signal = ready_signal
        self.clock = clock
        self.observed_accepts = observed_accepts
        self.wait_accept = wait_accept
        self.on_emit = on_emit
        self.refresh_comb = refresh_comb
        self.max_wait_cycles = int(max_wait_cycles)
        if self.max_wait_cycles <= 0:
            raise ValueError("max_wait_cycles must be positive")
        super().__init__(
            [signal for _, signal in bundle.leaves()],
            name=name,
            capacity=capacity,
            max_active=1,
        )

    async def __aenter__(self) -> "DResponseDriver":
        await super().__aenter__()
        self.drive_idle()
        return self

    def drive_idle(self) -> None:
        self.bundle.drive(
            {
                "valid": 0,
                "bits": {
                    "opcode": 0,
                    "param": 0,
                    "size": 0,
                    "source": 0,
                    "sink": 0,
                    "denied": 0,
                    "data": 0,
                    "corrupt": 0,
                },
            }
        )
        if self.refresh_comb is not None:
            self.refresh_comb()

    async def _await_bounded(self, coro, response: DResponse) -> XEvent:
        drive_task = asyncio.ensure_future(coro)

        async def _timeout() -> XEvent:
            return await SimTimeout(self.max_wait_cycles, self.clock)

        timeout_task = asyncio.ensure_future(_timeout())
        try:
            done, _ = await asyncio.wait(
                {drive_task, timeout_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            if drive_task in done:
                return drive_task.result()
            raise TimeoutError(
                f"D response was not accepted within {self.max_wait_cycles} cycles: "
                f"{response.as_dict()}"
            )
        finally:
            for task in (drive_task, timeout_task):
                if not task.done():
                    task.cancel()
            await asyncio.gather(drive_task, timeout_task, return_exceptions=True)

    async def _drive_one(self, response: DResponse) -> XEvent:
        if not isinstance(response, DResponse):
            raise TypeError(f"expected DResponse, got {type(response).__name__}")
        before_accepts = (
            self.observed_accepts() if self.observed_accepts is not None else None
        )

        def drive() -> None:
            self.bundle.drive({"valid": 1, "bits": response.as_dict()})
            if self.on_emit is not None:
                self.on_emit(response)

        event = await self._await_bounded(
            drive_ready_valid(
                self.clock,
                self.bundle["valid"],
                self.ready_signal,
                drive,
                bits=self.bundle["bits"],
            ),
            response,
        )
        if before_accepts is not None and self.wait_accept is not None:
            await self.wait_accept(before_accepts)
        return event


class _LevelDriver(SignalDriver[int]):
    """Own one single-bit level input and expose a validated immediate write.

    Picker-generated inputs are Rise-written pins: a plain Set stages the value
    for a later edge.  Level controls must take effect for the next rising edge,
    so they are written immediately with ImmSet and propagated with RefreshComb.
    """

    def __init__(
        self,
        bundle: Bundle,
        *,
        field_name: str,
        initial: int,
        name: str,
        clock: Any = None,
        refresh_comb: Any = None,
    ) -> None:
        self.bundle = bundle
        self.field_name = field_name
        self.initial = int(initial)
        if self.initial not in (0, 1):
            raise ValueError("initial level must be 0 or 1")
        self.refresh_comb = refresh_comb
        self.clock = clock
        leaves = [signal for _, signal in bundle.leaves()]
        if len(leaves) != 1:
            raise ValueError(f"{name} level driver requires exactly one signal leaf")
        self._signal = leaves[0]
        super().__init__(leaves, name=name)

    async def __aenter__(self) -> "_LevelDriver":
        await super().__aenter__()
        self.drive(self.initial)
        return self

    def drive(self, level: int) -> None:
        if isinstance(level, bool) or level not in (0, 1):
            raise ValueError(f"{self.name} level must be 0 or 1, got {level!r}")
        imm = getattr(self._signal, "ImmSet", None)
        if callable(imm):
            imm(int(level))
        else:
            self.bundle.drive({self.field_name: int(level)})
        if self.refresh_comb is not None:
            self.refresh_comb()

    async def drive_level(self, level: int) -> None:
        """Change a level input in a falling-stable phase.

        Writing between the DriveStable sample and the rising edge would let the
        DUT sample a different value than the handshake snapshot; waiting for
        FallingEdge keeps the snapshot and the DUT sample consistent.
        """
        if isinstance(level, bool) or level not in (0, 1):
            raise ValueError(f"{self.name} level must be 0 or 1, got {level!r}")
        await FallingEdge(self.clock)
        self.drive(level)

    def send(self, level: int) -> None:
        self.drive(level)


class AReadyDriver(_LevelDriver):
    def __init__(
        self,
        bundle: Bundle,
        *,
        clock: Any = None,
        initial: int = 1,
        refresh_comb: Any = None,
    ) -> None:
        super().__init__(
            bundle,
            field_name="ready",
            initial=initial,
            name="a_ready",
            refresh_comb=refresh_comb,
            clock=clock,
        )


class ResetDriver(_LevelDriver):
    def __init__(
        self,
        bundle: Bundle,
        *,
        clock: Any = None,
        initial: int = 0,
        refresh_comb: Any = None,
    ) -> None:
        super().__init__(
            bundle,
            field_name="reset",
            initial=initial,
            name="reset",
            refresh_comb=refresh_comb,
            clock=clock,
        )


class ICacheBufferEnv:
    """Reset/transaction API, single snapshot consumer, checker and coverage."""

    def __init__(
        self,
        dut: Any,
        *,
        capture: bool = True,
        driver_timeout_cycles: int = 256,
        monitor_capacity: int = 256,
    ) -> None:
        self.dut = dut
        self.capture = bool(capture)
        self.driver_timeout_cycles = int(driver_timeout_cycles)
        if self.driver_timeout_cycles <= 0:
            raise ValueError("driver_timeout_cycles must be positive")
        self.monitor_capacity = int(monitor_capacity)
        if self.monitor_capacity <= 0:
            raise ValueError("monitor_capacity must be positive")

        self.clock: Any = getattr(dut, "clock")
        self._entered = False
        self._full_bundle: Bundle | None = None
        self._port_schema: dict | None = None
        self._a_drive_bundle: Bundle | None = None
        self._d_drive_bundle: Bundle | None = None
        self._a_ready_bundle: Bundle | None = None
        self._reset_bundle: Bundle | None = None
        self._a_driver: ARequestDriver | None = None
        self._d_driver: DResponseDriver | None = None
        self._a_ready_driver: AReadyDriver | None = None
        self._reset_driver: ResetDriver | None = None
        self._drivers: tuple[Any, ...] = ()
        self._monitor: SamplingMonitor | None = None
        self._execution: Execution | None = None
        self._backend: XCommClockBackend | None = None
        self._consumer_task: asyncio.Task[None] | None = None
        self._pin_groups: dict = {}
        self._transaction_groups: dict = {}
        self._a_transaction_groups: tuple = ()
        self._d_transaction_groups: tuple = ()
        self._scoreboard = Scoreboard("icachebuffer")
        self._checker = ICacheBufferChecker(self._scoreboard)
        self._condition = asyncio.Condition()
        self._cycle = 0
        self._last_tick: int | None = None
        self._last_event_id: int | None = None
        self._last_snapshot: dict | None = None
        self._sampling_active = False
        self._error: BaseException | None = None
        self._a_deliveries: deque[ADelivery] = deque()
        self._d_outputs: deque[DDelivery] = deque()
        self._prev_d_out_valid = 0
        self._a_ready_low_seen = False
        self._a_in_ready_low_seen = False
        self._d_out_ready_low_seen = False
        self._a_emitted = 0
        self._d_emitted = 0
        self._last_a_emitted: ARequest | None = None
        self._last_d_emitted: DResponse | None = None
        self._closed = False

    # ------------------------------------------------------------------
    # Read-only inspection
    # ------------------------------------------------------------------
    @property
    def checker(self) -> ICacheBufferChecker:
        return self._checker

    @property
    def scoreboard(self) -> Scoreboard:
        return self._scoreboard

    @property
    def cycle(self) -> int:
        return self._cycle

    @property
    def last_snapshot(self) -> dict | None:
        return self._last_snapshot

    @property
    def first_error(self) -> BaseException | None:
        return self._error

    @property
    def transaction_groups(self) -> dict:
        return self._transaction_groups

    @property
    def pin_groups(self) -> dict:
        return self._pin_groups

    @property
    def monitor(self) -> SamplingMonitor | None:
        return self._monitor

    @property
    def execution(self) -> Execution | None:
        return self._execution

    @property
    def a_ready_low_seen(self) -> bool:
        return self._a_ready_low_seen

    @property
    def a_in_ready_low_seen(self) -> bool:
        return self._a_in_ready_low_seen

    @property
    def d_out_ready_low_seen(self) -> bool:
        return self._d_out_ready_low_seen

    @property
    def closed(self) -> bool:
        return self._closed

    # Phase-distinguishing counters: emission (valid/bits driven) is separate
    # from acceptance (observed valid&&ready edge), which is separate from
    # response completion (delivery/output observed) and finish obligations.
    @property
    def a_emitted(self) -> int:
        return self._a_emitted

    @property
    def d_emitted(self) -> int:
        return self._d_emitted

    @property
    def a_accepted(self) -> int:
        return self._checker.a_accepted

    @property
    def a_delivered(self) -> int:
        return self._checker.a_delivered

    @property
    def d_accepted(self) -> int:
        return self._checker.d_accepted

    @property
    def d_delivered(self) -> int:
        return self._checker.d_delivered

    @property
    def a_outstanding(self) -> int:
        return self._checker.a_outstanding

    @property
    def d_outstanding(self) -> int:
        return self._checker.d_outstanding

    @property
    def outstanding(self) -> int:
        return self._checker.outstanding

    @property
    def last_a_emitted(self) -> ARequest | None:
        return self._last_a_emitted

    @property
    def last_d_emitted(self) -> DResponse | None:
        return self._last_d_emitted

    def counts(self) -> dict[str, int]:
        return self._checker.snapshot_counts()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def __aenter__(self) -> "ICacheBufferEnv":
        if self._entered:
            raise RuntimeError("ICacheBufferEnv cannot be entered twice")
        self._entered = True
        try:
            # The generated DUT needs the real clock pin registered before the
            # Execution backend starts stepping; otherwise clock stays at 0.
            self.dut.InitClock("clock")
            self._full_bundle, self._port_schema = build_port_bundle(self.dut)
            self._build_driver_bundles()
            self._build_drivers()
            validate_driver_ownership(self._drivers, self.dut)

            self._pin_groups = coverage_model.bind_pin_groups(
                self.dut, capture=self.capture
            )
            self._transaction_groups = coverage_model.instantiate_transaction_groups(
                capture=self.capture
            )
            self._a_transaction_groups = tuple(
                self._transaction_groups[key]
                for key in ("a_forward_obs", "a_fields_obs")
            )
            self._d_transaction_groups = tuple(
                self._transaction_groups[key]
                for key in ("d_forward_obs", "d_fields_obs")
            )
            # DriveStable captures the pre-edge values the DUT samples at the
            # rising edge: handshakes must not use post-edge ready/valid.
            self._monitor = SamplingMonitor(
                DriveStable(self.clock),
                capture=lambda event: self._full_bundle.sample(),
                delivery="lossless",
                capacity=self.monitor_capacity,
            )
            self._backend = XCommClockBackend(self.dut.GetXClock())
            self._execution = Execution(
                self._backend,
                drivers=list(self._drivers),
                monitors=[self._monitor],
                coverage=list(self._pin_groups.values()),
            )
            await self._execution.__aenter__()
            self._consumer_task = asyncio.create_task(
                self._consume_loop(), name="icachebuffer-env-consumer"
            )
            # Reset is a precondition for normal scenarios; in-flight reset
            # remains open and is rejected by reset().
            await self.reset()
        except BaseException:
            await self._shutdown(None)
            raise
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        await self._shutdown(exc)

    def _build_driver_bundles(self) -> None:
        assert self._full_bundle is not None
        full = self._full_bundle
        self._a_drive_bundle = Bundle(
            {"valid": full["in_a"]["valid"], "bits": full["in_a"]["bits"]},
            path="a_in",
        )
        self._d_drive_bundle = Bundle(
            {"valid": full["out_d"]["valid"], "bits": full["out_d"]["bits"]},
            path="d_in",
        )
        self._a_ready_bundle = Bundle(
            {"ready": full["out_a"]["ready"]}, path="a_ready"
        )
        self._reset_bundle = Bundle({"reset": full["reset"]}, path="reset")

    def _build_drivers(self) -> None:
        assert self._full_bundle is not None
        full = self._full_bundle
        assert self._a_drive_bundle is not None
        assert self._d_drive_bundle is not None
        assert self._a_ready_bundle is not None
        assert self._reset_bundle is not None
        self._a_driver = ARequestDriver(
            self._a_drive_bundle,
            ready_signal=full["in_a"]["ready"],
            clock=self.clock,
            observed_accepts=lambda: self._checker.a_accepted,
            wait_accept=self._wait_a_accept_observed,
            on_emit=self._record_a_emission,
            refresh_comb=self._refresh_comb,
            max_wait_cycles=self.driver_timeout_cycles,
        )
        self._d_driver = DResponseDriver(
            self._d_drive_bundle,
            ready_signal=full["out_d"]["ready"],
            clock=self.clock,
            observed_accepts=lambda: self._checker.d_accepted,
            wait_accept=self._wait_d_accept_observed,
            on_emit=self._record_d_emission,
            refresh_comb=self._refresh_comb,
            max_wait_cycles=self.driver_timeout_cycles,
        )
        self._a_ready_driver = AReadyDriver(
            self._a_ready_bundle,
            clock=self.clock,
            initial=1,
            refresh_comb=self._refresh_comb,
        )
        self._reset_driver = ResetDriver(
            self._reset_bundle,
            clock=self.clock,
            initial=0,
            refresh_comb=self._refresh_comb,
        )
        self._drivers = (
            self._a_driver,
            self._d_driver,
            self._a_ready_driver,
            self._reset_driver,
        )

    async def _shutdown(self, exc: BaseException | None) -> None:
        self._closed = True
        errors: list[BaseException] = []
        consumer, self._consumer_task = self._consumer_task, None
        if consumer is not None:
            consumer.cancel()
            await asyncio.gather(consumer, return_exceptions=True)
        execution, self._execution = self._execution, None
        if execution is not None:
            try:
                await execution.__aexit__(
                    type(exc) if exc is not None else None,
                    exc,
                    exc.__traceback__ if exc is not None else None,
                )
            except BaseException as error:
                errors.append(error)
        backend, self._backend = self._backend, None
        if backend is not None:
            try:
                backend.close()
            except BaseException as error:
                errors.append(error)
        self._monitor = None
        if errors:
            if exc is not None:
                raise errors[0] from exc
            raise errors[0]

    # ------------------------------------------------------------------
    # Single snapshot consumer and independent comparison path
    # ------------------------------------------------------------------
    async def _notify(self) -> None:
        async with self._condition:
            self._condition.notify_all()

    async def _consume_loop(self) -> None:
        assert self._monitor is not None
        try:
            while True:
                transfer = await self._monitor.recv()
                await self._consume(transfer.value, transfer.event)
        except asyncio.CancelledError:
            raise
        except MonitorClosedError:
            return
        except BaseException as error:
            if self._error is None:
                self._error = error
            await self._notify()

    async def _consume(self, value: Any, event: XEvent) -> None:
        snapshot = None
        try:
            snapshot = value.as_dict()
            self._last_snapshot = snapshot
            if self._sampling_active:
                self._process_snapshot(snapshot)
        except BaseException as error:
            if self._error is None:
                self._error = error
        finally:
            self._cycle += 1
            self._last_tick = event.tick
            self._last_event_id = event.event_id
            await self._notify()

    def _process_snapshot(self, snapshot: dict) -> None:
        in_a = snapshot["in_a"]
        out_a = snapshot["out_a"]
        in_d = snapshot["in_d"]
        out_d = snapshot["out_d"]

        # Capture all same-edge conditions before any ledger update.
        a_accept_fire = bool(in_a["valid"]) and bool(in_a["ready"])
        a_delivery_fire = bool(out_a["valid"]) and bool(out_a["ready"])
        d_accept_fire = bool(out_d["valid"]) and bool(out_d["ready"])
        d_output_fire = bool(in_d["valid"])

        if in_a["valid"] and not in_a["ready"]:
            self._a_in_ready_low_seen = True
        if out_a["valid"] and not out_a["ready"]:
            self._a_ready_low_seen = True
            self._checker.mark_a_head_backpressured()
        if not out_d["ready"]:
            self._d_out_ready_low_seen = True

        # Deliveries/outputs are matched against the pre-edge ledger first so
        # a same-edge accept cannot mask an unexpected output.
        if a_delivery_fire:
            actual_a = ADelivery.from_snapshot(out_a["bits"])
            inflight_before, was_backpressured = self._checker.check_a_delivery(
                actual_a
            )
            self._a_deliveries.append(actual_a)
            coverage_model.sample_a_delivery(
                self._a_transaction_groups,
                opcode=actual_a.opcode,
                param=actual_a.param,
                size=actual_a.size,
                source=actual_a.source,
                address=actual_a.address,
                user_alias=actual_a.user_alias,
                user_reqsource=actual_a.user_reqSource,
                corrupt=actual_a.corrupt,
                was_backpressured=int(was_backpressured),
                inflight_before=inflight_before,
            )

        if d_output_fire:
            actual_d = DDelivery.from_snapshot(in_d["bits"])
            self._checker.check_d_output(actual_d)
            self._d_outputs.append(actual_d)
            coverage_model.sample_d_in(
                self._d_transaction_groups,
                opcode=actual_d.opcode,
                source=actual_d.source,
                denied=actual_d.denied,
                data=actual_d.data,
                corrupt=actual_d.corrupt,
                back_to_back=int(self._prev_d_out_valid),
            )

        if a_accept_fire:
            request = ARequest(
                source=int(in_a["bits"]["source"]),
                address=int(in_a["bits"]["address"]),
                user_alias=int(in_a["bits"]["user_alias"]),
            )
            self._checker.record_a_accept(request)

        if d_accept_fire:
            response = DResponse(
                opcode=int(out_d["bits"]["opcode"]),
                param=int(out_d["bits"]["param"]),
                size=int(out_d["bits"]["size"]),
                source=int(out_d["bits"]["source"]),
                sink=int(out_d["bits"]["sink"]),
                denied=int(out_d["bits"]["denied"]),
                data=int(out_d["bits"]["data"]),
                corrupt=int(out_d["bits"]["corrupt"]),
            )
            self._checker.record_d_accept(response)

        self._prev_d_out_valid = 1 if d_output_fire else 0

    # ------------------------------------------------------------------
    # Waiting helpers (cycle-counted; never wall-clock waits)
    # ------------------------------------------------------------------
    def _timeout(self, timeout_cycles: int | None) -> int:
        value = self.driver_timeout_cycles if timeout_cycles is None else timeout_cycles
        if not isinstance(value, int) or value <= 0:
            raise ValueError("timeout_cycles must be a positive integer")
        return value

    async def _wait_until(self, predicate, *, timeout_cycles: int, what: str) -> None:
        start = self._cycle
        while True:
            if self._error is not None:
                raise self._error
            if predicate():
                return
            if self._cycle - start >= timeout_cycles:
                raise TimeoutError(
                    f"{what} timed out after {timeout_cycles} consumed cycles; "
                    f"cycle={self._cycle} counts={self._checker.snapshot_counts()}"
                )
            async with self._condition:
                if self._error is not None:
                    raise self._error
                if predicate():
                    return
                if self._cycle - start >= timeout_cycles:
                    raise TimeoutError(
                        f"{what} timed out after {timeout_cycles} consumed cycles; "
                        f"cycle={self._cycle} counts={self._checker.snapshot_counts()}"
                    )
                await self._condition.wait()

    def _require_open(self) -> None:
        if self._closed or self._execution is None:
            raise RuntimeError(
                "ICacheBufferEnv is closed; no further transactions or waits are allowed"
            )

    def _raise_if_error(self) -> None:
        if self._error is not None:
            raise self._error

    def _refresh_comb(self) -> None:
        backend = self._backend
        if backend is not None:
            backend.refresh_comb()
        else:
            refresh = getattr(self.dut, "RefreshComb", None)
            if callable(refresh):
                refresh()

    async def _wait_a_accept_observed(self, before: int) -> None:
        await self._wait_until(
            lambda: self._checker.a_accepted > before,
            timeout_cycles=self.driver_timeout_cycles,
            what="observe accepted A request in the snapshot ledger",
        )
        self._raise_if_error()

    async def _wait_d_accept_observed(self, before: int) -> None:
        await self._wait_until(
            lambda: self._checker.d_accepted > before,
            timeout_cycles=self.driver_timeout_cycles,
            what="observe accepted D response in the snapshot ledger",
        )
        self._raise_if_error()

    def _record_a_emission(self, request: ARequest) -> None:
        self._a_emitted += 1
        self._last_a_emitted = request

    def _record_d_emission(self, response: DResponse) -> None:
        self._d_emitted += 1
        self._last_d_emitted = response

    async def _wait_snapshot_count(self, target: int) -> None:
        """Wait until the single consumer has processed `target` snapshots."""
        await self._wait_until(
            lambda: self._cycle >= target,
            timeout_cycles=self.driver_timeout_cycles,
            what=f"consume DriveStable snapshot #{target}",
        )

    async def wait_cycles(self, cycles: int = 1) -> XEvent:
        """Wait for exactly `cycles` future rising edges and consume their snapshots."""
        self._require_open()
        if isinstance(cycles, bool) or not isinstance(cycles, int) or cycles <= 0:
            raise ValueError("cycles must be a positive integer")
        start = self._cycle
        event = await ClockCycles(self.clock, cycles)
        await self._wait_until(
            lambda: self._cycle >= start + cycles,
            timeout_cycles=self.driver_timeout_cycles,
            what=f"consume {cycles} DriveStable snapshot(s)",
        )
        if self._error is not None:
            raise self._error
        return event

    # ------------------------------------------------------------------
    # Reset and stimulus API
    # ------------------------------------------------------------------
    async def reset(self, *, reset_cycles: int = 2, post_cycles: int = 1) -> None:
        """Apply the reset precondition; in-flight reset semantics remain open."""
        self._require_open()
        if self.checker.outstanding:
            raise CheckerError(
                "reset precondition requires no accepted-but-undelivered "
                f"transactions; outstanding={self.checker.snapshot_counts()}. "
                "In-flight reset is open (R-RESET) and is not silently applied."
            )
        pending = []
        if self._a_driver is not None and self._a_driver.has_outstanding:
            pending.append("A")
        if self._d_driver is not None and self._d_driver.has_outstanding:
            pending.append("D")
        if pending:
            raise CheckerError(
                "reset precondition requires no pending unaccepted input "
                f"emission(s); pending channels={pending}. Await or cancel the "
                "emission before reset."
            )
        if (
            isinstance(reset_cycles, bool)
            or isinstance(post_cycles, bool)
            or not isinstance(reset_cycles, int)
            or not isinstance(post_cycles, int)
            or reset_cycles <= 0
            or post_cycles <= 0
        ):
            raise ValueError("reset_cycles and post_cycles must be positive")
        assert self._reset_driver is not None
        await self._reset_driver.drive_level(1)
        await self.wait_cycles(reset_cycles)
        # Enable transaction sampling only after reset has been applied and
        # clocked at least once; pre-reset native outputs are uninitialized.
        self._sampling_active = True
        await self._reset_driver.drive_level(0)
        await self.wait_cycles(post_cycles)

    async def set_a_ready(self, level: int) -> None:
        """Change auto_out_a_ready in a falling-stable phase (0 or 1)."""
        self._require_open()
        assert self._a_ready_driver is not None
        await self._a_ready_driver.drive_level(level)

    async def hold_a_ready(self, level: int, cycles: int) -> None:
        await self.set_a_ready(level)
        await self.wait_cycles(cycles)

    async def backpressure(self, cycles: int = 1) -> None:
        """Hold auto_out_a_ready=0 for `cycles` then restore ready=1."""
        await self.set_a_ready(0)
        await self.wait_cycles(cycles)
        await self.set_a_ready(1)

    def _coerce_a_request(
        self,
        request: ARequest | Mapping[str, int] | None,
        *,
        source: int | None,
        address: int | None,
        user_alias: int | None,
    ) -> ARequest:
        if request is not None:
            if any(value is not None for value in (source, address, user_alias)):
                raise TypeError("pass either an ARequest/mapping or its fields")
            if isinstance(request, ARequest):
                return request
            if isinstance(request, Mapping):
                return ARequest.from_mapping(request)
            raise TypeError(
                f"expected ARequest or mapping, got {type(request).__name__}"
            )
        missing = [
            name
            for name, value in (
                ("source", source),
                ("address", address),
                ("user_alias", user_alias),
            )
            if value is None
        ]
        if missing:
            raise TypeError(
                "ARequest requires source, address and user_alias; "
                f"missing: {', '.join(missing)}"
            )
        return ARequest(source=source, address=address, user_alias=user_alias)

    def submit_a(
        self,
        request: ARequest | Mapping[str, int] | None = None,
        *,
        source: int | None = None,
        address: int | None = None,
        user_alias: int | None = None,
    ):
        """Queue emission of one A request; await the handle for acceptance.

        Calling `submit_a` starts the emission phase without waiting for
        `auto_in_a_ready`.  The returned Toffee XTransfer is awaitable and
        completes with the acceptance XEvent only after the observed
        `valid && ready` edge; response completion is still separate and is
        observed through `receive_a` (or the checker ledger).
        """
        self._require_open()
        req = self._coerce_a_request(
            request, source=source, address=address, user_alias=user_alias
        )
        assert self._a_driver is not None
        return self._a_driver.send(req)

    async def offer_a(
        self,
        request: ARequest | Mapping[str, int] | None = None,
        *,
        source: int | None = None,
        address: int | None = None,
        user_alias: int | None = None,
    ) -> XEvent:
        """Emit one A request and await its acceptance edge (not delivery)."""
        handle = self.submit_a(
            request, source=source, address=address, user_alias=user_alias
        )
        event = await handle
        self._raise_if_error()
        return event

    def _coerce_d_response(
        self,
        response: DResponse | Mapping[str, int] | None,
        values: dict[str, int | None],
    ) -> DResponse:
        if response is not None:
            if any(value is not None for value in values.values()):
                raise TypeError("pass either a DResponse/mapping or its fields")
            if isinstance(response, DResponse):
                return response
            if isinstance(response, Mapping):
                return DResponse.from_mapping(response)
            raise TypeError(
                f"expected DResponse or mapping, got {type(response).__name__}"
            )
        missing = [name for name, value in values.items() if value is None]
        if missing:
            raise TypeError(
                "DResponse requires opcode, param, size, source, sink, denied, "
                f"data and corrupt; missing: {', '.join(missing)}"
            )
        return DResponse(**values)

    def submit_d(
        self,
        response: DResponse | Mapping[str, int] | None = None,
        *,
        opcode: int | None = None,
        param: int | None = None,
        size: int | None = None,
        source: int | None = None,
        sink: int | None = None,
        denied: int | None = None,
        data: int | None = None,
        corrupt: int | None = None,
    ):
        """Queue emission of one D response; await the handle for acceptance.

        Emission drives `auto_out_d_valid` and all response fields; acceptance
        is the observed `auto_out_d_valid && auto_out_d_ready` edge.  The
        `auto_in_d` response beat is a separate completion phase observed
        through `receive_d` without any ready.
        """
        self._require_open()
        resp = self._coerce_d_response(
            response,
            {
                "opcode": opcode,
                "param": param,
                "size": size,
                "source": source,
                "sink": sink,
                "denied": denied,
                "data": data,
                "corrupt": corrupt,
            },
        )
        assert self._d_driver is not None
        return self._d_driver.send(resp)

    async def offer_d(
        self,
        response: DResponse | Mapping[str, int] | None = None,
        *,
        opcode: int | None = None,
        param: int | None = None,
        size: int | None = None,
        source: int | None = None,
        sink: int | None = None,
        denied: int | None = None,
        data: int | None = None,
        corrupt: int | None = None,
    ) -> XEvent:
        """Emit one D response and await its acceptance edge (not in.d beat)."""
        handle = self.submit_d(
            response,
            opcode=opcode,
            param=param,
            size=size,
            source=source,
            sink=sink,
            denied=denied,
            data=data,
            corrupt=corrupt,
        )
        event = await handle
        self._raise_if_error()
        return event

    # ------------------------------------------------------------------
    # Observation and completion
    # ------------------------------------------------------------------
    async def receive_a(self, timeout_cycles: int | None = None) -> ADelivery:
        """Return the next observed auto_out_a delivery in acceptance order."""
        timeout = self._timeout(timeout_cycles)
        await self._wait_until(
            lambda: bool(self._a_deliveries),
            timeout_cycles=timeout,
            what="receive_a waiting for an auto_out_a delivery",
        )
        return self._a_deliveries.popleft()

    async def receive_d(self, timeout_cycles: int | None = None) -> DDelivery:
        """Return the next observed auto_in_d valid beat (no ready)."""
        timeout = self._timeout(timeout_cycles)
        await self._wait_until(
            lambda: bool(self._d_outputs),
            timeout_cycles=timeout,
            what="receive_d waiting for an auto_in_d valid beat",
        )
        return self._d_outputs.popleft()

    async def finish(
        self,
        *,
        timeout_cycles: int | None = None,
        observe_cycles: int = 2,
    ) -> None:
        """Wait for all accepted items, then observe extra idle cycles.

        Finish never fabricates responses, never resets and never accepts on
        behalf of the test.  Pending unaccepted emissions are rejected instead
        of being silently dropped; accepted-but-undelivered items time out as a
        CheckerError.
        """
        self._require_open()
        timeout = self._timeout(timeout_cycles)
        if (
            isinstance(observe_cycles, bool)
            or not isinstance(observe_cycles, int)
            or observe_cycles < 0
        ):
            raise ValueError("observe_cycles must be a non-negative integer")
        try:
            await self._wait_until(
                lambda: self._checker.outstanding == 0,
                timeout_cycles=timeout,
                what="finish waiting for all accepted transactions",
            )
        except TimeoutError as error:
            raise CheckerError(
                "finish timed out with outstanding transactions: "
                f"{self._checker.snapshot_counts()}"
            ) from error
        pending = []
        if self._a_driver is not None and self._a_driver.has_outstanding:
            pending.append("A")
        if self._d_driver is not None and self._d_driver.has_outstanding:
            pending.append("D")
        if pending:
            raise CheckerError(
                "finish called with pending unaccepted input emission(s): "
                f"channels={pending}; await acceptance or cancel the emission"
            )
        if observe_cycles:
            await self.wait_cycles(observe_cycles)
        if self._error is not None:
            raise self._error
        self._checker.assert_balanced()
