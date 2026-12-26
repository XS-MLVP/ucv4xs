"""InstrUncacheBuffer transaction environment.

Declared workspace environment entry point (`env/__init__.py`).  It binds the
real native DUT through `env.bundle`, owns one Toffee `Execution` with an
`XCommClockBackend(dut.GetXClock())`, and exposes reset and transaction APIs
to tests.  Tests never write or poll physical pins directly.

Clock and sampling contract:
* the real clock pin is `clock`; every state update happens on its rising edge;
* the single `CycleMonitor` samples all related channels at
  `DriveStable(clock)` (the stable values just before the committing rising
  edge);
* drivers wait for the `ReadyValid.fire` event at that same phase and then for
  the committing `RisingEdge` before changing the driven payload;
* input pins are configured with `AsImmWrite()` so writes made at a stable
  phase are visible at the next rising edge.

Only this environment advances simulation (via Toffee triggers inside the one
Execution).  `reset()` drives the claimed async reset input; `finish()`
drains and checks conservation without resetting or inventing responses.

Transaction API phase contract:
* `emit_a` / `emit_d` validate the fields, register an *offered* identity
  synchronously and return a task that resolves with uid/did only after the real
  input handshake accepts the request;
* `offer_a` / `offer_d` are the blocking convenience form (`await emit_*`) and
  return only after acceptance, never before;
* `receive_a` / `receive_d` return *completed* deliveries matched to accepted
  identities (response phase), not raw pins;
* `counts()` exposes offered / accepted / completed / cancelled / outstanding
  and `finish()` checks conservation; it never resets, injects responses or
  changes downstream ready to manufacture completion.
"""

import asyncio

from toffee import ClockCycles, Execution, XCommClockBackend

import coverage as cov
from checker import InstrUncacheChecker
from transactions import ARequest, DRequest

from .bundle import (
    BUNDLE_SPECS,
    PORT_SPECS,
    BundleBindingError,
    BundleField,
    ChannelBundle,
    ChannelSpec,
    ClaimRecord,
    DutPorts,
    PortClaims,
    PortOwnershipError,
    PortSpec,
    actual_dut_ports,
    bind_ports,
    check_port_contract,
    signal_direction,
    validate_channel_specs,
)
from .driver import AInputDriver, AReadyDriver, DInputDriver, ResetDriver
from .monitor import CycleMonitor, CycleSnapshot

__all__ = [
    "BUNDLE_SPECS",
    "PORT_SPECS",
    "BundleBindingError",
    "BundleField",
    "ChannelBundle",
    "ChannelSpec",
    "ClaimRecord",
    "CycleMonitor",
    "CycleSnapshot",
    "DutPorts",
    "InstrUncacheEnv",
    "PortClaims",
    "PortOwnershipError",
    "PortSpec",
    "actual_dut_ports",
    "bind_ports",
    "check_port_contract",
    "signal_direction",
    "validate_channel_specs",
]


class InstrUncacheEnv:
    """Transaction-level environment over one real native DUT instance."""

    def __init__(self, dut):
        self.dut = dut
        self.ports = bind_ports(dut)
        self._claim_ports()

        # Deterministic drive timing: immediate writes at the current stable
        # phase, sampled by the DUT on the next rising edge.
        for port_name, spec in PORT_SPECS.items():
            if spec.direction == "in" and port_name != "clock":
                getattr(dut, port_name).AsImmWrite()

        self.monitor_groups = cov.instantiate_monitor_groups()
        self.checker = InstrUncacheChecker(self.monitor_groups)
        self.monitor = CycleMonitor(
            self.ports.clock, self.ports, self.checker
        )
        self.a_input_driver = AInputDriver(self.ports.clock, self.ports.a_in)
        self.d_input_driver = DInputDriver(self.ports.clock, self.ports.d_in)
        self.a_ready_driver = AReadyDriver(
            self.ports.clock, self.ports.a_out.bundle.ready
        )
        self.reset_driver = ResetDriver(self.ports.clock, self.ports.reset)

        self.backend = XCommClockBackend(dut.GetXClock())
        pins = self._coverage_pins()
        # Coverage sampling phase must reference the Execution backend's own
        # XClock object (not the XData clock pin) for the collector identity check.
        self.signal_coverage_groups = cov.bind_signal_groups(
            self.backend.clock, pins
        )
        self.execution = Execution(
            self.backend,
            drivers=[
                self.a_input_driver,
                self.d_input_driver,
                self.a_ready_driver,
                self.reset_driver,
            ],
            monitors=[self.monitor],
            coverage=self.signal_coverage_groups,
        )

        self._a_offer_lock = asyncio.Lock()
        self._d_offer_lock = asyncio.Lock()
        self._pending_offer_tasks: dict[asyncio.Task, tuple[str, int]] = {}
        self._next_a_uid = 0
        self._next_d_did = 0
        self._entered = False

    # ------------------------------------------------------------------
    # Ownership and coverage wiring
    # ------------------------------------------------------------------

    def _claim_ports(self) -> None:
        claims = self.ports.claims
        self.ports.claim_clock("execution")
        self.ports.claim_reset("reset-driver")
        self.ports.a_in.claim_drive("a-in-driver", claims)
        self.ports.a_in.claim_observe("a-in-monitor", claims)
        self.ports.a_out.claim_drive("a-out-ready-driver", claims)
        self.ports.a_out.claim_observe("a-out-monitor", claims)
        self.ports.d_in.claim_drive("d-in-driver", claims)
        self.ports.d_in.claim_observe("d-in-monitor", claims)
        self.ports.d_out.claim_observe("d-out-monitor", claims)
        self.ports.assert_fully_owned()

    def _coverage_pins(self) -> dict[str, object]:
        pins: dict[str, object] = {}
        for channel in self.ports.channels.values():
            leaves = channel.leaves()
            for field in channel.spec.fields:
                pins[field.port] = leaves[field.field]
        return pins

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def __aenter__(self):
        if self._entered:
            raise RuntimeError("InstrUncacheEnv cannot be entered twice")
        await self.execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        self._entered = False
        primary_error = None
        try:
            await self.execution.__aexit__(exc_type, exc, traceback)
        except BaseException as error:
            primary_error = error
        try:
            self.backend.close()
        except BaseException as error:
            if primary_error is None:
                primary_error = error
        if primary_error is not None:
            raise primary_error

    # ------------------------------------------------------------------
    # Reset and level control
    # ------------------------------------------------------------------

    async def _cancel_pending_offers(self) -> None:
        current = asyncio.current_task()
        pending = [
            (task, target)
            for task, target in self._pending_offer_tasks.items()
            if task is not current and not task.done()
        ]
        for task, _ in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*(task for task, _ in pending), return_exceptions=True)
        # Settle the independent ledger even if a task was cancelled before its
        # coroutine started and therefore could not clean up itself.
        for _, (channel, identity) in pending:
            if channel == "a":
                self.checker.cancel_offered_a(identity, reason="reset")
            else:
                self.checker.cancel_offered_d(identity, reason="reset")

    async def reset(self, cycles: int = 2) -> None:
        """Drive the async active-high reset for `cycles` rising edges."""

        if type(cycles) is not int or cycles < 1:
            raise ValueError(f"reset cycles must be a positive int, got {cycles!r}")
        self._require_entered()
        self.checker.raise_if_error()
        await self._cancel_pending_offers()
        self.reset_driver.set(1)
        try:
            await ClockCycles(self.ports.clock, cycles)
        finally:
            self.reset_driver.set(0)
        # Let the monitor observe one reset-released DriveStable snapshot.
        await ClockCycles(self.ports.clock, 1)
        self.checker.raise_if_error()

    def set_a_ready(self, value: int) -> int:
        """Drive the downstream A consumer ready input."""

        self._require_entered()
        self.checker.raise_if_error()
        return self.a_ready_driver.set(value)

    async def backpressure(self, cycles: int = 1) -> None:
        """Hold auto_out_a_ready=0 for `cycles` cycles, then restore ready."""

        if type(cycles) is not int or cycles < 1:
            raise ValueError(f"backpressure cycles must be a positive int, got {cycles!r}")
        self.set_a_ready(0)
        try:
            await ClockCycles(self.ports.clock, cycles)
        finally:
            self.set_a_ready(1)
        self.checker.raise_if_error()

    async def wait_cycles(self, cycles: int) -> None:
        if type(cycles) is not int or cycles < 0:
            raise ValueError(f"wait cycles must be a non-negative int, got {cycles!r}")
        self._require_entered()
        self.checker.raise_if_error()
        if cycles:
            await ClockCycles(self.ports.clock, cycles)
        self.checker.raise_if_error()

    # ------------------------------------------------------------------
    # Transaction API
    # ------------------------------------------------------------------

    def _build_a_request(
        self,
        address: int,
        *,
        user_memPageType_NC: int,
        user_memBackType_MM: int,
        uid: int | None,
    ) -> ARequest:
        self._require_entered()
        self.checker.raise_if_error()
        if uid is None:
            candidate = self._next_a_uid
        else:
            if type(uid) is not int or uid < 0:
                raise ValueError(f"A uid must be a non-negative int, got {uid!r}")
            candidate = uid
        request = ARequest(
            uid=candidate,
            address=address,
            user_memPageType_NC=user_memPageType_NC,
            user_memBackType_MM=user_memBackType_MM,
        )
        self._next_a_uid = max(self._next_a_uid, candidate + 1)
        return request

    def emit_a(
        self,
        address: int,
        *,
        user_memPageType_NC: int = 0,
        user_memBackType_MM: int = 0,
        uid: int | None = None,
    ) -> asyncio.Task:
        """Register one offered A identity and schedule its emission.

        The returned task resolves with uid only after auto_in_a accepts the
        request; ``offer_a`` is the blocking form of this API.
        """

        request = self._build_a_request(
            address,
            user_memPageType_NC=user_memPageType_NC,
            user_memBackType_MM=user_memBackType_MM,
            uid=uid,
        )
        self.checker.register_offered_a(request)

        async def drive() -> int:
            try:
                async with self._a_offer_lock:
                    await self.a_input_driver.send(request)
                self.checker.raise_if_error()
                return request.uid
            except BaseException:
                self.checker.cancel_offered_a(request.uid)
                raise

        try:
            task = asyncio.create_task(drive())
        except BaseException:
            self.checker.cancel_offered_a(request.uid)
            raise
        self._pending_offer_tasks[task] = ("a", request.uid)
        task.add_done_callback(self._finish_offer_task)
        return task

    def _finish_offer_task(self, task: asyncio.Task) -> None:
        target = self._pending_offer_tasks.pop(task, None)
        if target is None:
            return
        channel, identity = target
        cancelled = task.cancelled()
        error = None if cancelled else task.exception()
        if cancelled or error is not None:
            if channel == "a":
                self.checker.cancel_offered_a(identity)
            else:
                self.checker.cancel_offered_d(identity)

    async def offer_a(
        self,
        address: int,
        *,
        user_memPageType_NC: int = 0,
        user_memBackType_MM: int = 0,
        uid: int | None = None,
    ) -> int:
        """Emit one A request and wait until auto_in_a accepts it."""

        return await self.emit_a(
            address,
            user_memPageType_NC=user_memPageType_NC,
            user_memBackType_MM=user_memBackType_MM,
            uid=uid,
        )

    def _build_d_request(
        self,
        *,
        source: int,
        denied: int,
        data: int,
        corrupt: int,
        opcode: int,
        param: int,
        size: int,
        sink: int,
        did: int | None,
    ) -> DRequest:
        self._require_entered()
        self.checker.raise_if_error()
        if did is None:
            candidate = self._next_d_did
        else:
            if type(did) is not int or did < 0:
                raise ValueError(f"D did must be a non-negative int, got {did!r}")
            candidate = did
        request = DRequest(
            did=candidate,
            source=source,
            denied=denied,
            data=data,
            corrupt=corrupt,
            opcode=opcode,
            param=param,
            size=size,
            sink=sink,
        )
        self._next_d_did = max(self._next_d_did, candidate + 1)
        return request

    def emit_d(
        self,
        *,
        source: int = 0,
        denied: int = 0,
        data: int = 0,
        corrupt: int = 0,
        opcode: int = 0,
        param: int = 0,
        size: int = 0,
        sink: int = 0,
        did: int | None = None,
    ) -> asyncio.Task:
        """Register one offered D identity and schedule its emission.

        The returned task resolves with did only after auto_out_d accepts the
        response; ``offer_d`` is the blocking form of this API.
        """

        request = self._build_d_request(
            source=source,
            denied=denied,
            data=data,
            corrupt=corrupt,
            opcode=opcode,
            param=param,
            size=size,
            sink=sink,
            did=did,
        )
        self.checker.register_offered_d(request)

        async def drive() -> int:
            try:
                async with self._d_offer_lock:
                    await self.d_input_driver.send(request)
                self.checker.raise_if_error()
                return request.did
            except BaseException:
                self.checker.cancel_offered_d(request.did)
                raise

        try:
            task = asyncio.create_task(drive())
        except BaseException:
            self.checker.cancel_offered_d(request.did)
            raise
        self._pending_offer_tasks[task] = ("d", request.did)
        task.add_done_callback(self._finish_offer_task)
        return task

    async def offer_d(
        self,
        *,
        source: int = 0,
        denied: int = 0,
        data: int = 0,
        corrupt: int = 0,
        opcode: int = 0,
        param: int = 0,
        size: int = 0,
        sink: int = 0,
        did: int | None = None,
    ) -> int:
        """Emit one D response and wait until auto_out_d accepts it."""

        return await self.emit_d(
            source=source,
            denied=denied,
            data=data,
            corrupt=corrupt,
            opcode=opcode,
            param=param,
            size=size,
            sink=sink,
            did=did,
        )

    async def receive_a(self, timeout_cycles: int = 20):
        """Return the next completed A delivery within a cycle budget."""

        self._require_entered()
        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise ValueError(
                f"timeout_cycles must be a positive int, got {timeout_cycles!r}"
            )
        self.checker.raise_if_error()
        for _ in range(timeout_cycles):
            if self.checker.a_delivery_queue:
                return self.checker.a_delivery_queue.popleft()
            await ClockCycles(self.ports.clock, 1)
            self.checker.raise_if_error()
        if self.checker.a_delivery_queue:
            return self.checker.a_delivery_queue.popleft()
        raise AssertionError(
            f"timeout after {timeout_cycles} cycles waiting for A delivery; "
            f"counts={self.checker.counts()['a']}"
        )

    async def receive_d(self, timeout_cycles: int = 20):
        """Return the next completed D delivery within a cycle budget."""

        self._require_entered()
        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise ValueError(
                f"timeout_cycles must be a positive int, got {timeout_cycles!r}"
            )
        self.checker.raise_if_error()
        for _ in range(timeout_cycles):
            if self.checker.d_delivery_queue:
                return self.checker.d_delivery_queue.popleft()
            await ClockCycles(self.ports.clock, 1)
            self.checker.raise_if_error()
        if self.checker.d_delivery_queue:
            return self.checker.d_delivery_queue.popleft()
        raise AssertionError(
            f"timeout after {timeout_cycles} cycles waiting for D delivery; "
            f"counts={self.checker.counts()['d']}"
        )

    async def finish(self, timeout_cycles: int = 40, observe_cycles: int = 2):
        """Drain accepted obligations under current controls and check conservation.

        It never resets, injects responses or changes downstream ready; if the
        obligations do not settle in the cycle budget it fails.
        """

        self._require_entered()
        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise ValueError(
                f"timeout_cycles must be a positive int, got {timeout_cycles!r}"
            )
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError(
                f"observe_cycles must be a non-negative int, got {observe_cycles!r}"
            )
        self.checker.raise_if_error()
        drained = False
        for _ in range(timeout_cycles):
            counts = self.checker.counts()
            if counts["a"]["outstanding"] == 0 and counts["d"]["outstanding"] == 0:
                drained = True
                break
            await ClockCycles(self.ports.clock, 1)
            self.checker.raise_if_error()
        if not drained:
            counts = self.checker.counts()
            drained = (
                counts["a"]["outstanding"] == 0
                and counts["d"]["outstanding"] == 0
            )
        if not drained:
            raise AssertionError(
                f"finish timeout after {timeout_cycles} cycles; "
                f"counts={self.checker.counts()}"
            )
        for _ in range(observe_cycles):
            await ClockCycles(self.ports.clock, 1)
            self.checker.raise_if_error()
        self.checker.assert_conservation()
        return self.checker.summary()

    # ------------------------------------------------------------------
    # Introspection helpers
    # ------------------------------------------------------------------

    def counts(self):
        return self.checker.counts()

    def summary(self):
        return self.checker.summary()

    def sample_channel_indep(self, mode: str) -> None:
        self._require_entered()
        self.checker.sample_channel_indep(mode)

    def _require_entered(self) -> None:
        if not self._entered:
            raise RuntimeError("InstrUncacheEnv is not entered")
