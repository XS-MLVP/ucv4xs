"""Transaction environment for the real ICacheCtrlBuffer native DUT.

One Execution owns XCommClockBackend and all drivers/monitors.  A single
SamplingMonitor captures one immutable DriveStable snapshot per clock cycle
(values stable before the rising edge); that same snapshot feeds the
independent two-stage FIFO checker and the functional coverage classifier.
Tests use transaction methods and never write raw pins or advance the clock
themselves.  The four transaction stages are explicit and separate:

* submit_a/submit_d: queue a request (launch intent, not acceptance);
* send_a/send_d and await_submit: wait for the input-acceptance edge;
* wait_delivery_a/wait_delivery_d (receive_a/receive_d): consume an output
  response with its independent expected fields from accepted input history;
* finish: settle outstanding obligations and observe quiescence without
  resetting the DUT or manufacturing transactions.
"""

from __future__ import annotations

import asyncio
from collections import deque
import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from toffee import (
    ClockCycles,
    DriveStable,
    Execution,
    RisingEdge,
    SamplingMonitor,
    SimTimeout,
    XCommClockBackend,
)

from checker import CheckerError, ICacheCtrlBufferChecker
from dut.ICacheCtrlBuffer import DUTICacheCtrlBuffer
from transactions import (
    ARequest,
    DResponse,
    compare_visible_fields,
    sample_visible_fields,
)

from .bundle import (
    CHANNEL_ROLES,
    OBSERVATION_LIMITS,
    PORT_SPECS,
    bind_icache_ctrl_buffer_bundle,
    validate_port_contract,
    validate_unique_leaf_ownership,
)
from .driver import LevelDriver, ValidReadyProducerDriver
from .monitor import flatten_bundle_sample

_COVERAGE_MODULE = None


def _coverage_model():
    """Load the project-local coverage model without colliding with installed packages."""

    global _COVERAGE_MODULE
    if _COVERAGE_MODULE is None:
        path = Path(__file__).resolve().parents[1] / "coverage.py"
        spec = importlib.util.spec_from_file_location(
            "icache_ctrl_buffer_coverage", path
        )
        if spec is None or spec.loader is None:
            raise RuntimeError(f"cannot load coverage model: {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(spec.name, None)
            raise
        _COVERAGE_MODULE = module
    return _COVERAGE_MODULE


@dataclass(frozen=True, slots=True)
class Delivery:
    """One response handed over at an output rising-edge handshake.

    ``expected_fields`` is taken from the independent accepted-input history
    (oldest accepted entry first, zero-based acceptance sequence).  It never
    reads DUT outputs or internal state to construct the expected value.
    ``observed_fields`` is copied from the same immutable DriveStable snapshot
    that the checker compares against that expectation.
    """

    channel: str
    sequence: int
    cycle: int
    tick: int
    expected_fields: Any
    observed_fields: Any

    def mismatches(self) -> list[str]:
        return compare_visible_fields(
            self.channel, self.sequence, self.expected_fields, self.observed_fields
        )

    def assert_matches(self) -> None:
        errors = self.mismatches()
        if errors:
            raise AssertionError("; ".join(errors))


def _require_bool(name: str, value: object) -> bool:
    if not isinstance(value, bool):
        raise TypeError(f"{name} must be bool, got {type(value).__name__}")
    return value


def _require_positive_int(name: str, value: object) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


class ICacheCtrlBufferEnv:
    """Own the real native DUT, port Bundle, drivers, monitor and checker."""

    def __init__(self, dut):
        if not isinstance(dut, DUTICacheCtrlBuffer):
            raise TypeError(
                "ICacheCtrlBufferEnv requires a real DUTICacheCtrlBuffer instance"
            )
        self.dut = dut
        self.bundle = bind_icache_ctrl_buffer_bundle(dut)
        self.clock = self.bundle.clock

        self._a_producer = ValidReadyProducerDriver(
            self.clock,
            self.bundle.in_a.valid,
            self.bundle.in_a.ready,
            self.bundle.in_a.bits,
            encode=lambda request: request.input_values(),
            name="a_request_driver",
            capacity=16,
        )
        self._d_producer = ValidReadyProducerDriver(
            self.clock,
            self.bundle.out_d.valid,
            self.bundle.out_d.ready,
            self.bundle.out_d.bits,
            encode=lambda request: request.input_values(),
            name="d_response_driver",
            capacity=16,
        )
        self._a_consumer = LevelDriver(
            self.clock,
            self.bundle.out_a.ready,
            name="a_consumer_ready_driver",
            initial=True,
        )
        self._d_consumer = LevelDriver(
            self.clock,
            self.bundle.in_d.ready,
            name="d_consumer_ready_driver",
            initial=True,
        )
        self._reset_driver = LevelDriver(
            self.clock,
            self.bundle.reset,
            name="reset_driver",
            initial=True,
        )

        self._backend = None
        self._execution = None
        self._monitor = None
        self._checker = None
        self._coverage = None
        self._cycle = 0
        self._error: BaseException | None = None
        self._error_observed = False
        self._error_event: asyncio.Event | None = None
        self._input_history: dict[str, deque] = {"A": deque(), "D": deque()}
        self._deliveries: dict[str, deque] = {"A": deque(), "D": deque()}

    @property
    def port_contract(self):
        """Declared exported-pin widths and DUT-relative directions."""

        return PORT_SPECS

    @property
    def channel_roles(self):
        """Peer/testbench ReadyValid roles for each exported channel."""

        return CHANNEL_ROLES

    @property
    def observation_limits(self):
        """Explicit open observation boundaries (cropped and zero-bound fields)."""

        return OBSERVATION_LIMITS

    @property
    def checker(self) -> ICacheCtrlBufferChecker:
        if self._checker is None:
            raise RuntimeError("environment is not entered")
        return self._checker

    @property
    def coverage(self):
        return self._coverage

    @property
    def cycle_count(self) -> int:
        return self._cycle

    def validate_binding(self):
        """Re-run contract and unique-ownership checks for the bound DUT."""

        signals = validate_port_contract(self.dut)
        validate_unique_leaf_ownership(self.bundle)
        return signals

    async def __aenter__(self):
        if self._execution is not None:
            raise RuntimeError("environment cannot be entered twice")
        self._cycle = 0
        self._error = None
        self._error_observed = False
        self._error_event = asyncio.Event()
        self._input_history = {"A": deque(), "D": deque()}
        self._deliveries = {"A": deque(), "D": deque()}
        coverage_module = _coverage_model()
        self._coverage = coverage_module.ICacheCtrlBufferCoverage(
            instance_prefix="ICacheCtrlBuffer", capture=True
        )
        self._checker = ICacheCtrlBufferChecker(coverage=self._coverage)
        self._monitor = SamplingMonitor(
            DriveStable(self.clock),
            capture=self._capture_snapshot,
            delivery="latest",
            capacity=1,
        )
        self._backend = XCommClockBackend(self.dut.GetXClock())
        self._execution = Execution(
            self._backend,
            drivers=(
                self._a_producer,
                self._d_producer,
                self._a_consumer,
                self._d_consumer,
                self._reset_driver,
            ),
            monitors=(self._monitor,),
            default_sample=RisingEdge(self.clock),
        )
        try:
            await self._execution.__aenter__()
        except BaseException:
            self._execution = None
            backend, self._backend = self._backend, None
            if backend is not None:
                backend.close()
            raise
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        pending_error = None
        if exc is None and self._error is not None and not self._error_observed:
            pending_error = self._error
            self._error = None
            self._error_observed = True
        execution_error = None
        try:
            if self._execution is not None:
                await self._execution.__aexit__(exc_type, exc, traceback)
        except BaseException as error:
            execution_error = error
        finally:
            self._execution = None
        backend_error = None
        try:
            if self._backend is not None:
                self._backend.close()
        except BaseException as error:
            backend_error = error
        finally:
            self._backend = None
        if execution_error is not None:
            raise execution_error
        if pending_error is not None:
            if backend_error is not None:
                raise pending_error from backend_error
            raise pending_error
        if backend_error is not None:
            raise backend_error

    def _capture_snapshot(self, event):
        self._cycle += 1
        sample = self.bundle.sample()
        snapshot = flatten_bundle_sample(
            sample, cycle=self._cycle, tick=event.tick
        )
        if int(snapshot.get("reset", 0)):
            self._input_history["A"].clear()
            self._input_history["D"].clear()
            self._deliveries["A"].clear()
            self._deliveries["D"].clear()
        if self._error is None:
            try:
                handshakes = self._checker.check_cycle(snapshot)
                if not int(snapshot.get("reset", 0)):
                    self._record_handshakes(snapshot, handshakes)
            except BaseException as error:
                self._error = error
                if self._error_event is not None:
                    self._error_event.set()
        return snapshot

    def _record_handshakes(self, snapshot, handshakes):
        a_accepted, a_delivered, d_accepted, d_delivered = handshakes
        if a_delivered:
            self._record_delivery("A", snapshot)
        if d_delivered:
            self._record_delivery("D", snapshot)
        if a_accepted:
            self._input_history["A"].append(ARequest.from_snapshot(snapshot))
        if d_accepted:
            self._input_history["D"].append(DResponse.from_snapshot(snapshot))

    def _record_delivery(self, channel: str, snapshot) -> None:
        history = self._input_history[channel]
        if not history:
            raise CheckerError(
                f"{channel}: delivery observed without an accepted input history entry"
            )
        expected = history.popleft()
        delivered_count = (
            self._checker.delivered_a if channel == "A" else self._checker.delivered_d
        )
        record = Delivery(
            channel=channel,
            sequence=delivered_count - 1,
            cycle=int(snapshot.get("cycle", self._cycle)),
            tick=int(snapshot.get("tick", -1)),
            expected_fields=MappingProxyType(dict(expected.visible_values())),
            observed_fields=MappingProxyType(
                sample_visible_fields(channel, snapshot)
            ),
        )
        self._deliveries[channel].append(record)

    def _raise_if_error(self) -> None:
        error = self._error
        if error is not None:
            self._error = None
            self._error_observed = True
            raise error

    async def _wait(
        self,
        awaitable,
        *,
        timeout_cycles: int | None = None,
        label: str = "operation",
    ):
        async def run_operation():
            return await awaitable

        tasks = set()
        operation_task = asyncio.create_task(run_operation())
        tasks.add(operation_task)
        error_task = None
        if self._error_event is not None:
            error_task = asyncio.create_task(self._error_event.wait())
            tasks.add(error_task)
        timeout_task = None
        if timeout_cycles is not None:
            _require_positive_int("timeout_cycles", timeout_cycles)
            async def wait_timeout():
                return await SimTimeout(int(timeout_cycles), self.clock)

            timeout_task = asyncio.create_task(wait_timeout())
            tasks.add(timeout_task)
        try:
            done, pending = await asyncio.wait(
                tasks, return_when=asyncio.FIRST_COMPLETED
            )
            if error_task is not None and error_task in done and self._error_event.is_set():
                for task in pending:
                    task.cancel()
                await asyncio.gather(*pending, return_exceptions=True)
                self._raise_if_error()
                raise CheckerError(
                    f"{label}: checker stopped without a recorded error"
                )
            if timeout_task is not None and timeout_task in done:
                for task in pending:
                    task.cancel()
                await asyncio.gather(*pending, return_exceptions=True)
                raise TimeoutError(
                    f"{label}: not completed within {timeout_cycles} simulation cycles"
                )
            result = operation_task.result()
            aux = [
                task
                for task in (error_task, timeout_task)
                if task is not None and not task.done()
            ]
            for task in aux:
                task.cancel()
            if aux:
                await asyncio.gather(*aux, return_exceptions=True)
            self._raise_if_error()
            return result
        except BaseException:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            raise

    async def reset(self, cycles: int = 4):
        """Assert asynchronous reset through the clocked environment, then release."""

        _require_positive_int("reset cycles", cycles)
        self._raise_if_error()
        await self._wait(self._reset_driver.set(True), label="reset assert")
        await self._wait(ClockCycles(self.clock, cycles), label="reset hold")
        await self._wait(self._reset_driver.set(False), label="reset release")
        await self._wait(
            ClockCycles(self.clock, 2), label="reset recovery"
        )
        self._raise_if_error()

    async def set_a_out_ready(self, ready: bool):
        """Drive the downstream A consumer ready level."""

        ready = _require_bool("ready", ready)
        self._raise_if_error()
        await self._wait(self._a_consumer.set(ready), label="set A out ready")
        self._raise_if_error()

    async def set_d_in_ready(self, ready: bool):
        """Drive the upstream D consumer ready level."""

        ready = _require_bool("ready", ready)
        self._raise_if_error()
        await self._wait(self._d_consumer.set(ready), label="set D in ready")
        self._raise_if_error()

    async def set_a_consumer_ready(self, ready: bool):
        await self.set_a_out_ready(ready)

    async def set_d_consumer_ready(self, ready: bool):
        await self.set_d_in_ready(ready)

    def submit_a(self, request: ARequest):
        """Queue one legal A request; returns a Toffee transfer handle.

        Submission is queued intent only: it neither proves DUT acceptance nor
        waits for a response.  Await the handle (or call send_a/await_submit)
        to observe the input-acceptance edge, then use wait_delivery_a (or
        receive_a) to consume the delivered response.
        """

        if not isinstance(request, ARequest):
            raise TypeError("submit_a requires an ARequest")
        self._raise_if_error()
        return self._a_producer.send(request)

    def submit_d(self, request: DResponse):
        """Queue one legal D response; returns a Toffee transfer handle.

        Submission is queued intent only; acceptance and delivery are observed
        separately through await_submit/send_d and wait_delivery_d.
        """

        if not isinstance(request, DResponse):
            raise TypeError("submit_d requires a DResponse")
        self._raise_if_error()
        return self._d_producer.send(request)

    async def await_submit(
        self, handle, *, timeout_cycles: int | None = 100, label: str = "submit"
    ):
        self._raise_if_error()
        event = await self._wait(
            handle, timeout_cycles=timeout_cycles, label=label
        )
        return event

    async def send_a(self, request: ARequest, *, timeout_cycles: int | None = 100):
        """Drive one A request and wait for its input-acceptance edge."""

        if not isinstance(request, ARequest):
            raise TypeError("send_a requires an ARequest")
        handle = self.submit_a(request)
        return await self.await_submit(
            handle, timeout_cycles=timeout_cycles, label="send_a"
        )

    async def send_d(self, request: DResponse, *, timeout_cycles: int | None = 100):
        """Drive one D response and wait for its input-acceptance edge."""

        if not isinstance(request, DResponse):
            raise TypeError("send_d requires a DResponse")
        handle = self.submit_d(request)
        return await self.await_submit(
            handle, timeout_cycles=timeout_cycles, label="send_d"
        )

    async def _wait_delivery(
        self, channel: str, *, timeout_cycles: int
    ) -> Delivery:
        _require_positive_int("timeout_cycles", timeout_cycles)
        deadline = self._cycle + timeout_cycles
        while True:
            self._raise_if_error()
            queue = self._deliveries[channel]
            if queue:
                return queue.popleft()
            if self._cycle >= deadline:
                accepted = (
                    self._checker.accepted_a
                    if channel == "A"
                    else self._checker.accepted_d
                )
                delivered = (
                    self._checker.delivered_a
                    if channel == "A"
                    else self._checker.delivered_d
                )
                raise TimeoutError(
                    f"{channel}: no response delivery within {timeout_cycles} "
                    f"simulation cycles (accepted={accepted}, delivered={delivered})"
                )
            remaining = max(1, deadline - self._cycle)
            await self._wait(
                ClockCycles(self.clock, 1),
                timeout_cycles=remaining + 1,
                label=f"{channel} delivery wait",
            )

    async def wait_delivery_a(self, *, timeout_cycles: int = 100) -> Delivery:
        """Consume one A response delivered at an ``auto_out_a`` handshake.

        The returned Delivery carries the independent expected visible fields
        from accepted-input history together with the observed fields sampled
        on that same rising-edge snapshot.
        """

        return await self._wait_delivery("A", timeout_cycles=timeout_cycles)

    async def wait_delivery_d(self, *, timeout_cycles: int = 100) -> Delivery:
        """Consume one D response delivered at an ``auto_in_d`` handshake."""

        return await self._wait_delivery("D", timeout_cycles=timeout_cycles)

    async def receive_a(self, *, timeout_cycles: int = 100) -> Delivery:
        """Alias for wait_delivery_a: observe one delivered A response."""

        return await self.wait_delivery_a(timeout_cycles=timeout_cycles)

    async def receive_d(self, *, timeout_cycles: int = 100) -> Delivery:
        """Alias for wait_delivery_d: observe one delivered D response."""

        return await self.wait_delivery_d(timeout_cycles=timeout_cycles)

    async def wait_cycles(self, cycles: int, *, timeout_cycles: int | None = None):
        _require_positive_int("cycles", cycles)
        self._raise_if_error()
        await self._wait(
            ClockCycles(self.clock, cycles),
            timeout_cycles=timeout_cycles,
            label=f"wait_cycles({cycles})",
        )
        self._raise_if_error()

    async def wait_for_deliveries(
        self,
        *,
        a: int | None = None,
        d: int | None = None,
        timeout_cycles: int = 100,
    ):
        """Wait until both requested delivered counters are reached."""

        if a is None and d is None:
            raise ValueError("wait_for_deliveries requires a or d target")
        for name, target in (("a", a), ("d", d)):
            if target is not None and (
                not isinstance(target, int)
                or isinstance(target, bool)
                or target < 0
            ):
                raise ValueError(f"{name} target must be a nonnegative integer")
        _require_positive_int("timeout_cycles", timeout_cycles)
        deadline = self._cycle + timeout_cycles
        while True:
            self._raise_if_error()
            a_ok = a is None or self._checker.delivered_a >= a
            d_ok = d is None or self._checker.delivered_d >= d
            if a_ok and d_ok:
                return
            if self._cycle >= deadline:
                raise TimeoutError(
                    "wait_for_deliveries not satisfied: "
                    f"a_delivered={self._checker.delivered_a} (target={a}), "
                    f"d_delivered={self._checker.delivered_d} (target={d})"
                )
            remaining = max(1, deadline - self._cycle)
            await self._wait(
                ClockCycles(self.clock, 1),
                timeout_cycles=remaining + 1,
                label="wait_for_deliveries",
            )

    async def finish(self, *, timeout_cycles: int = 40, observe_cycles: int = 4):
        """Require settled input/response obligations and observe quiescence.

        finish never resets the DUT, changes ready levels, or fabricates input
        or output transactions to settle debt.
        """

        _require_positive_int("timeout_cycles", timeout_cycles)
        if (
            not isinstance(observe_cycles, int)
            or isinstance(observe_cycles, bool)
            or observe_cycles < 0
        ):
            raise ValueError("observe_cycles must be a nonnegative integer")
        self._raise_if_error()
        deadline = self._cycle + timeout_cycles
        while True:
            self._raise_if_error()
            producer_pending = (
                self._a_producer.has_outstanding
                or self._d_producer.has_outstanding
            )
            model_pending = (
                self._checker.outstanding_a > 0
                or self._checker.outstanding_d > 0
            )
            if not producer_pending and not model_pending:
                break
            if self._cycle >= deadline:
                raise TimeoutError(
                    "finish: obligations not settled: "
                    f"a_accepted={self._checker.accepted_a} "
                    f"a_delivered={self._checker.delivered_a} "
                    f"d_accepted={self._checker.accepted_d} "
                    f"d_delivered={self._checker.delivered_d} "
                    f"producer_pending={producer_pending}"
                )
            remaining = max(1, deadline - self._cycle)
            await self._wait(
                ClockCycles(self.clock, 1),
                timeout_cycles=remaining + 1,
                label="finish drain",
            )
        self._checker.assert_complete("finish")
        if observe_cycles:
            await self._wait(
                ClockCycles(self.clock, observe_cycles),
                label="finish observation",
            )
            self._raise_if_error()
        self._checker.assert_complete("finish observation")
        self._raise_if_error()


__all__ = [
    "CHANNEL_ROLES",
    "CheckerError",
    "Delivery",
    "ICacheCtrlBufferEnv",
    "DUTICacheCtrlBuffer",
    "OBSERVATION_LIMITS",
    "PORT_SPECS",
]
