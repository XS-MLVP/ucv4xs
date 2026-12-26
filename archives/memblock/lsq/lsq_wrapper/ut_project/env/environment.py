"""Clocked verification environment for the LsqWrapper DUT.

Architecture and responsibility split:

* :class:`ut_project.env.bundle.LsqWrapperPorts` owns all native pins and is
  the only code allowed to read/write them.
* :class:`LsqWrapperInputDriver` is the single writer of the 610 driver-owned
  input fields (the ``clock`` pin is owned by the Execution clock backend).
  It is registered as an async context manager with ``Execution``.
* ``pre_monitor`` and ``post_monitor`` are Toffee ``SamplingMonitor``
  instances registered with the same Execution.  They capture immutable
  full-output snapshots at the pre-edge drive-stable phase and at the stable
  post-rising-edge phase respectively, so every cycle records both the
  handshake/reference view and the registered-state update view.
* :class:`LsqWrapperChecker` delegates value comparison to ``ut_check`` and
  samples coverage only from actual observations.

The environment fixture creates exactly one ``XCommClockBackend`` and one
``Execution`` per test and releases them before the native DUT is finished.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from toffee import (
    DriveStable,
    Execution,
    RisingEdge,
    SamplingMonitor,
    XCommClockBackend,
)

from .bundle import LsqWrapperPorts
from .checker import LsqWrapperChecker
from ..transactions import LsqWrapperTransactions


def _snapshot_int(snapshot: Any, field: str) -> int:
    try:
        value = snapshot[field]
    except (KeyError, IndexError, TypeError) as exc:
        raise KeyError(f"output snapshot is missing field {field!r}") from exc
    if hasattr(value, "as_int"):
        return value.as_int()
    return int(value)


@dataclass(frozen=True)
class CycleRecord:
    """One clocked cycle with immutable pre-edge and post-edge snapshots."""

    index: int
    inputs: Mapping[str, int]
    pre: Any
    post: Any
    pre_tick: int | None
    post_tick: int | None

    def pre_int(self, field: str) -> int:
        return _snapshot_int(self.pre, field)

    def post_int(self, field: str) -> int:
        return _snapshot_int(self.post, field)


class LsqWrapperInputDriver:
    """Own and drive the input bundle; the clock pin is backend-owned."""

    def __init__(self, ports: LsqWrapperPorts, *, name: str = "lsq-input-driver") -> None:
        self.ports = ports
        self.name = name
        self._active = False
        self.writes = 0

    async def __aenter__(self) -> "LsqWrapperInputDriver":
        if self._active:
            raise RuntimeError(f"{self.name} is already active")
        self._active = True
        self.ports.drive_inputs({field: 0 for field in self.ports.drive_fields})
        self.writes += 1
        return self

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        if self._active:
            self.ports.drive_inputs({field: 0 for field in self.ports.drive_fields})
            self.writes += 1
            self._active = False
        return False

    def use(self, values: Mapping[str, int]) -> None:
        if not self._active:
            raise RuntimeError(f"{self.name} must be used inside its Execution context")
        self.ports.drive_inputs(values)
        self.writes += 1

    def clear(self) -> None:
        self.use({field: 0 for field in self.ports.drive_fields})

    def clear_subset(self, fields: Mapping[str, Any]) -> None:
        self.use({field: 0 for field in fields})

    def snapshot(self) -> dict[str, int]:
        """Return the currently driven nonzero input fields."""
        return {
            field: self.ports.input_value(field)
            for field in self.ports.drive_fields
            if self.ports.input_value(field) != 0
        }

    def value(self, field: str) -> int:
        return self.ports.input_value(field)


class LsqWrapperEnv:
    """Per-test transaction environment over the real native DUT."""

    def __init__(
        self,
        dut,
        ports: LsqWrapperPorts,
        ut_check,
        *,
        coverage=None,
        capacity: int = 2048,
    ) -> None:
        self.dut = dut
        self.ports = ports
        self.checker = LsqWrapperChecker(ut_check, coverage)
        self.driver = LsqWrapperInputDriver(ports)

        self.pre_monitor = SamplingMonitor(
            DriveStable(dut.clock),
            capture=lambda event: ports.sample_outputs(),
            delivery="lossless",
            capacity=capacity,
        )
        self.post_monitor = SamplingMonitor(
            RisingEdge(dut.clock),
            capture=lambda event: ports.sample_outputs(),
            delivery="lossless",
            capacity=capacity,
        )

        self._execution: Execution | None = None
        self._cycle_count = 0
        self._widths_checked = False
        self.history: deque[CycleRecord] = deque(maxlen=capacity)
        self.transactions = LsqWrapperTransactions(self)

    @property
    def tx(self) -> LsqWrapperTransactions:
        """Public transaction API attached to this environment."""
        return self.transactions

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def attach_execution(self, execution: Execution) -> None:
        if self._execution is not None:
            raise RuntimeError("Execution is already attached to this environment")
        self._execution = execution

    def _require_execution(self) -> Execution:
        if self._execution is None:
            raise RuntimeError(
                "LsqWrapperEnv must be attached to an active Execution "
                "before advancing time"
            )
        return self._execution

    def validate_snapshot_widths(self, snapshot: Any) -> None:
        """Verify every sampled output width matches the bound XData width."""
        for field, width in self.ports.output_widths.items():
            value = snapshot[field]
            actual_width = getattr(value, "width", None)
            if actual_width is None:
                raise AssertionError(
                    f"sampled output {field!r} has no width metadata"
                )
            if actual_width != width:
                raise AssertionError(
                    f"sampled output {field!r} width {actual_width} does not match "
                    f"bound pin width {width}"
                )

    # ------------------------------------------------------------------
    # Clocked stepping / sampling
    # ------------------------------------------------------------------

    async def step(self, values: Mapping[str, int] | None = None) -> CycleRecord:
        """Drive optional input updates, then advance exactly one rising edge.

        At the pre-edge drive-stable phase and the post-edge stable phase the
        registered SamplingMonitors capture full immutable output snapshots.
        Returns the resulting CycleRecord with both phases.
        """
        self._require_execution()
        if values is not None:
            self.driver.use(values)
        await DriveStable(self.dut.clock)
        pre_transfer = await self.pre_monitor.recv()
        await RisingEdge(self.dut.clock)
        post_transfer = await self.post_monitor.recv()

        if not self._widths_checked:
            self.validate_snapshot_widths(post_transfer.value)
            self._widths_checked = True

        record = CycleRecord(
            index=self._cycle_count,
            inputs=self.driver.snapshot(),
            pre=pre_transfer.value,
            post=post_transfer.value,
            pre_tick=getattr(pre_transfer.event, "tick", None),
            post_tick=getattr(post_transfer.event, "tick", None),
        )
        self._cycle_count += 1
        self.history.append(record)
        return record

    async def steps(
        self,
        count: int = 1,
        values: Mapping[str, int] | None = None,
    ) -> list[CycleRecord]:
        if count < 0:
            raise ValueError("count must be >= 0")
        records: list[CycleRecord] = []
        for index in range(count):
            records.append(await self.step(values if index == 0 else None))
        return records

    async def reset(self, *, assert_cycles: int = 2, release_cycles: int = 1) -> list[CycleRecord]:
        """Apply an idle high-active reset, release it, and settle."""
        if assert_cycles < 1:
            raise ValueError("reset must be asserted for at least one posedge")
        self.driver.clear()
        self.driver.use({"reset": 1})
        records = await self.steps(assert_cycles)
        self.driver.use({"reset": 0})
        records.extend(await self.steps(release_cycles))
        return records

    async def pulse(self, values: Mapping[str, int], *, settle_cycles: int = 1) -> list[CycleRecord]:
        """Drive a single-cycle Valid-only event, then clear its fields."""
        if not values:
            raise ValueError("pulse requires at least one input field")
        self.driver.use(values)
        records = [await self.step()]
        self.driver.clear_subset(values)
        if settle_cycles:
            records.extend(await self.steps(settle_cycles))
        return records

    async def wait_for(
        self,
        condition: Callable[[CycleRecord], bool],
        *,
        timeout_cycles: int,
        values: Mapping[str, int] | None = None,
    ) -> CycleRecord:
        """Step until ``condition(record)`` holds, or raise on budget expiry."""
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be >= 1")
        if values is not None:
            self.driver.use(values)
        last: CycleRecord | None = None
        for _ in range(timeout_cycles):
            last = await self.step()
            if condition(last):
                return last
        raise TimeoutError(
            f"condition not observed within {timeout_cycles} cycles; "
            f"last cycle={getattr(last, 'index', None)}"
        )

    async def handshake_in(
        self,
        values: Mapping[str, int],
        *,
        ready_field: str,
        timeout_cycles: int = 20,
    ) -> CycleRecord:
        """Offer a request on a DUT input handshake channel until accepted.

        Acceptance is ``pre_int(ready_field) == 1`` for the edge represented
        by the returned record (i.e. valid and ready coincide on that posedge).
        The offered fields are cleared after acceptance, without advancing an
        extra cycle, so the caller controls the next edge.
        """
        if "valid" not in values and not any(k.endswith("_valid") for k in values):
            raise ValueError("handshake_in requires a valid field in values")
        self.driver.use(values)
        last: CycleRecord | None = None
        for _ in range(timeout_cycles):
            last = await self.step()
            if last.pre_int(ready_field) == 1:
                self.driver.clear_subset(values)
                return last
        raise TimeoutError(
            f"input handshake on ready_field {ready_field!r} not accepted within "
            f"{timeout_cycles} cycles; last cycle={getattr(last, 'index', None)}"
        )

    async def accept_output(
        self,
        *,
        valid_field: str,
        ready_field: str,
        timeout_cycles: int = 20,
    ) -> CycleRecord:
        """Hold ready=1 and wait for one DUT output handshake.

        On the returned record, ``pre_int(valid_field) == 1`` and the pre
        snapshot holds the payload that transferred at that posedge.  Ready is
        returned to 0 after acceptance.
        """
        self.driver.use({ready_field: 1})
        last: CycleRecord | None = None
        for _ in range(timeout_cycles):
            last = await self.step()
            if last.pre_int(valid_field) == 1:
                self.driver.use({ready_field: 0})
                return last
        self.driver.use({ready_field: 0})
        raise TimeoutError(
            f"DUT output handshake on valid_field {valid_field!r} not observed "
            f"within {timeout_cycles} cycles; last cycle={getattr(last, 'index', None)}"
        )

    def last_record(self) -> CycleRecord:
        if not self.history:
            raise RuntimeError("no cycle has been recorded yet")
        return self.history[-1]

    def output_widths_snapshot(self) -> dict[str, int]:
        """Return widths observed from the currently bound XData objects."""
        return dict(self.ports.output_widths)

    def input_widths_snapshot(self) -> dict[str, int]:
        """Return widths observed from the currently bound XData objects."""
        return dict(self.ports.input_widths)


def create_backend_and_components(dut, env: LsqWrapperEnv):
    """Create the single Execution backend and component lists for a test."""
    dut.InitClock("clock")
    backend = XCommClockBackend(dut.GetXClock())
    return backend, [env.driver], [env.pre_monitor, env.post_monitor]
