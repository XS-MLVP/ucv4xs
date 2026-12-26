"""LoadUnitS1 transaction environment fixture layer.

Wires the Bundle port map, the single-owner input driver, the rising-edge
snapshot monitor, the independent checker and the Toffee Execution/backend.
The environment never calls dut.Step directly: Execution owns the only timing
advance.  finish() only checks obligations and never resets or injects
responses to clear outstanding work.
"""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from toffee import ClockCycles, Execution, RisingEdge, XCommClockBackend

from checker import CheckerStatus, CycleExpectation, LoadUnitS1Checker
from env.bundle import LoadUnitS1Bundles
from env.driver import LoadUnitS1InputDriver
from env.monitor import (
    LoadUnitS1EdgeMonitor,
    PortSnapshot,
    snapshot_from_bundles,
)
from model import (
    advance_redirect,
    clear_redirect_valid,
    expected_idle_cycle,
    expected_minimal_noquery,
    initial_redirect_state,
    is_minimal_noquery,
    kill_for,
)
from transactions import (
    CycleOutcome,
    CycleRequest,
    ExpectationRequiredError,
    IllegalInputError,
    PipeOutResponse,
    RedirectRequest,
    TransactionError,
)


def _load_coverage_module():
    path = Path(__file__).resolve().parent.parent / "coverage.py"
    name = "loadunits1_coverage"
    existing = sys.modules.get(name)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load coverage module from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


class LoadUnitS1Env:
    """Environment owned by one test case; created and closed by the env fixture."""

    DRIVER_OWNER = "loadunits1.input_driver"
    MONITOR_OWNER = "loadunits1.edge_monitor"
    CLOCK_OWNER = "xcomm.clock"

    def __init__(self, dut: Any, *, enable_coverage: bool = True) -> None:
        self.dut = dut
        self.enable_coverage = enable_coverage
        xclock = dut.GetXClock()
        if not xclock.HasClockPin(dut.clock):
            dut.InitClock("clock")
        self.bundles = LoadUnitS1Bundles(dut)
        self.bundles.claim_ports(self.CLOCK_OWNER, ("clock",))
        for channel in self.bundles.channels:
            if channel == "clock":
                continue
            if self.bundles.direction(channel) == "in":
                self.bundles.claim_channel(channel, self.DRIVER_OWNER)
            else:
                self.bundles.claim_channel(channel, self.MONITOR_OWNER)
        self._clock = dut.clock
        self._backend: XCommClockBackend | None = None
        self._driver: LoadUnitS1InputDriver | None = None
        self._monitor: LoadUnitS1EdgeMonitor | None = None
        self._execution: Execution | None = None
        self._checker = LoadUnitS1Checker()
        self._coverage_module: Any = None
        self._coverage_groups: dict[str, Any] = {}
        self._bp_group: Any = None
        self._last_coverage: dict[str, Any] | None = None
        self._reset_events: list[dict[str, Any]] = []
        self._redirect_state = initial_redirect_state()
        self._next_uid = 0
        self._started = False
        self._closed = False

    @property
    def checker(self) -> LoadUnitS1Checker:
        return self._checker

    @property
    def driver(self) -> LoadUnitS1InputDriver:
        if self._driver is None:
            raise RuntimeError("environment is not started")
        return self._driver

    @property
    def monitor(self) -> LoadUnitS1EdgeMonitor:
        if self._monitor is None:
            raise RuntimeError("environment is not started")
        return self._monitor

    @property
    def backend(self) -> XCommClockBackend:
        if self._backend is None:
            raise RuntimeError("environment is not started")
        return self._backend

    @property
    def execution(self) -> Execution:
        if self._execution is None:
            raise RuntimeError("environment is not started")
        return self._execution

    async def __aenter__(self) -> "LoadUnitS1Env":
        return await self.start()

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: Any,
    ) -> None:
        await self.close(exc_type, exc, tb)

    async def start(self) -> "LoadUnitS1Env":
        if self._started:
            raise RuntimeError("environment is already started")
        if self._closed:
            raise RuntimeError("environment is closed")
        self._backend = XCommClockBackend(self.dut.GetXClock())
        self._driver = LoadUnitS1InputDriver(self.dut, self.bundles)
        self._monitor = LoadUnitS1EdgeMonitor(self._clock, self.bundles)
        coverage_groups: list[Any] = []
        if self.enable_coverage:
            cov = _load_coverage_module()
            self._coverage_module = cov
            self._coverage_groups = cov.instantiate_snapshot_groups()
            self._bp_group = cov.G_BP.instantiate("LoadUnitS1.G-BP")
            # Coverage sampling clock must be the Execution backend's clock
            # object; dut.clock is a different proxy and is rejected by the
            # Toffee coverage collector.
            self._bp_group.bind(
                trigger=RisingEdge(self._backend.clock),
                fields={
                    "trigger_action": self.dut.io_pipeOut_bits_uop_trigger,
                    "bp_bit": self.dut.io_pipeOut_bits_uop_exceptionVec_3,
                    "raise_bp_exp": self.dut.io_csrTrigger_triggerCanRaiseBpExp,
                },
                strategy="auto",
            )
            coverage_groups.append(self._bp_group)
        self._execution = Execution(
            self._backend,
            drivers=[self._driver],
            monitors=[self._monitor],
            coverage=coverage_groups,
        )
        await self._execution.__aenter__()
        self._started = True
        return self

    async def close(
        self,
        exc_type: type[BaseException] | None = None,
        exc: BaseException | None = None,
        tb: Any = None,
    ) -> None:
        if self._closed:
            return
        errors: list[BaseException] = []
        try:
            if self._execution is not None:
                await self._execution.__aexit__(exc_type, exc, tb)
        except BaseException as error:
            errors.append(error)
        finally:
            if self._backend is not None:
                try:
                    self._backend.close()
                except BaseException as error:
                    errors.append(error)
            self._closed = True
            self._started = False
        if errors:
            raise errors[0]

    def idle_inputs(self) -> dict[str, int]:
        """Explicit all-zero idle levels for every non-clock input port."""

        values: dict[str, int] = {}
        for channel in self.bundles.channels:
            if channel == "clock" or self.bundles.direction(channel) != "in":
                continue
            for port in self.bundles.ports(channel):
                values[port] = 0
        return values

    def sample_now(self, *, kind: str = "COMB_STABLE") -> PortSnapshot:
        """Synchronous snapshot at the current stable phase (no time advance)."""

        if not self._started or self._closed:
            raise RuntimeError("environment is not active")
        assert self._backend is not None
        return snapshot_from_bundles(
            self.bundles,
            tick=int(self._backend.tick),
            phase=getattr(self._backend.phase, "name", str(self._backend.phase)),
            kind=kind,
        )

    async def _receive_edge(self) -> PortSnapshot:
        transfer = await self.monitor.recv()
        snapshot = transfer.value
        if self.enable_coverage and self._coverage_groups:
            self._last_coverage = self._coverage_module.sample_all_snapshots(
                self._coverage_groups, snapshot
            )
        return snapshot

    async def step(self, inputs: Mapping[str, int]) -> PortSnapshot:
        """Drive one complete cycle input map, advance one edge, return snapshot."""

        if not self._started or self._closed:
            raise RuntimeError("environment is not active")
        await self.driver.send(inputs)
        snapshot = await self._receive_edge()
        if int(inputs.get("reset", 0)):
            self._redirect_state = clear_redirect_valid(self._redirect_state)
        else:
            self._redirect_state = advance_redirect(
                self._redirect_state, self._redirect_from_inputs(inputs)
            )
        return snapshot

    @staticmethod
    def _redirect_from_inputs(inputs: Mapping[str, int]) -> RedirectRequest:
        return RedirectRequest(
            {
                "valid": int(inputs["io_redirect_valid"]),
                "level": int(inputs["io_redirect_bits_level"]),
                "robIdx_flag": int(inputs["io_redirect_bits_robIdx_flag"]),
                "robIdx_value": int(inputs["io_redirect_bits_robIdx_value"]),
                "robIdx_isFormer": int(
                    inputs["io_redirect_bits_robIdx_isFormer"]
                ),
            }
        )

    async def reset(
        self,
        *,
        hold_cycles: int = 1,
        inputs: Mapping[str, int] | None = None,
    ) -> dict[str, Any]:
        """Assert asynchronous reset, hold for clock edges, then release.

        Returns immutable snapshots at assertion, each held edge, and release.
        No expected values are fabricated here; callers may inspect or check the
        returned snapshots against their own model.
        """

        if not self._started or self._closed:
            raise RuntimeError("environment is not active")
        if hold_cycles < 1:
            raise ValueError("hold_cycles must be positive")
        base = dict(inputs) if inputs is not None else self.idle_inputs()
        base["reset"] = 1
        await self.driver.drive_inputs(base)
        self._redirect_state = clear_redirect_valid(self._redirect_state)
        asserted = self.sample_now(kind="RESET_ASSERTED")
        edges: list[PortSnapshot] = []
        for _ in range(hold_cycles):
            await ClockCycles(self._clock, 1)
            edges.append(await self._receive_edge())
        base["reset"] = 0
        await self.driver.drive_inputs(base)
        released = self.sample_now(kind="RESET_RELEASED")
        record = {
            "asserted": asserted,
            "edges": tuple(edges),
            "released": released,
        }
        self._reset_events.append(record)
        return record

    def _cycle_port_map(self, request: CycleRequest) -> dict[str, int]:
        if not isinstance(request, CycleRequest):
            raise TypeError("request must be a CycleRequest")
        ports = request.to_port_map()
        ports["reset"] = 0
        expected_ports = set(self.idle_inputs())
        if set(ports) != expected_ports:
            missing = sorted(expected_ports - set(ports))
            extra = sorted(set(ports) - expected_ports)
            raise TransactionError(
                f"cycle port map mismatch: missing={missing}, extra={extra}"
            )
        return ports

    def _prepare_cycle_expectation(
        self,
        request: CycleRequest,
        kill: int,
        expected: Mapping[str, int] | None,
    ) -> tuple[bool, bool, bool, bool, dict[str, int]]:
        offered = bool(request.pipe_in.valid)
        cancelled = bool(offered and kill)
        accepted = bool(offered and not cancelled)
        completed = accepted
        if expected is None:
            if not offered:
                expected = expected_idle_cycle()
            elif is_minimal_noquery(request) and kill == 0:
                expected = expected_minimal_noquery(request)
            else:
                raise ExpectationRequiredError(
                    "transaction is outside the minimal noQuery oracle scope; "
                    "supply an explicit independent expected mapping"
                )
        expected_ports = {
            str(name): int(value) for name, value in expected.items()
        }
        declared_valid = expected_ports.get("io_pipeOut_valid")
        if declared_valid is not None:
            if bool(declared_valid) != completed:
                raise TransactionError(
                    "conflicting expectation: io_pipeOut_valid="
                    f"{declared_valid} disagrees with lifecycle "
                    f"completion={completed}"
                )
        else:
            expected_ports["io_pipeOut_valid"] = int(completed)
        return offered, cancelled, accepted, completed, expected_ports

    async def cycle(
        self,
        request: CycleRequest,
        *,
        expected: Mapping[str, int] | None = None,
    ) -> CycleOutcome:
        """Drive one legal cycle transaction and compare against expected.

        Separates request emission (offered), DUT acceptance (accepted),
        cancellation (cancelled), response (PipeOutResponse) and completion.
        Tests call this method instead of driving physical pins.
        """
        if not self._started or self._closed:
            raise RuntimeError("environment is not active")
        if not isinstance(request, CycleRequest):
            raise TypeError("request must be a CycleRequest")
        request.validate_stateless()
        # Phase separation (S1-KILL/S1-REG): registered pipeOutValid is written
        # by the edge using the edge-pre redirect pipeline state
        # (kill_pre), while combinational kill/paddr/meta/tail outputs in the
        # post-edge snapshot use the updated redirect registers (kill_post).
        pre_state = self._redirect_state
        post_state = advance_redirect(pre_state, request.redirect)
        kill_pre = kill_for(request.pipe_in, request.redirect, pre_state)
        if (
            request.pipe_in.valid
            and request.pipe_in.uncacheReplay
            and not kill_pre
            and not request.uncache_bypass.valid
        ):
            raise IllegalInputError(
                "illegal input domain: pipeIn.valid=1 & uncacheReplay=1 & "
                "~kill requires uncacheBypassResp.valid=1 "
                "(source assertion, inferred)"
            )
        offered, cancelled, accepted, completed, expected_ports = (
            self._prepare_cycle_expectation(request, kill_pre, expected)
        )
        uid = self._next_uid
        self._next_uid += 1
        snapshot = await self.step(self._cycle_port_map(request))
        response = PipeOutResponse.from_snapshot(snapshot)
        expectation = CycleExpectation(
            uid=uid,
            ports=expected_ports,
            offered=offered,
            cancelled=cancelled,
            completed=completed,
        )
        self.check_cycle(expectation, snapshot)
        return CycleOutcome(
            uid=uid,
            request=request,
            snapshot=snapshot,
            expectation=expectation,
            offered=offered,
            accepted=accepted,
            cancelled=cancelled,
            completed=completed,
            response=response,
        )

    async def offer(
        self,
        request: CycleRequest,
        *,
        expected: Mapping[str, int] | None = None,
    ) -> CycleOutcome:
        """Emit a pipeIn request (requires valid=1) and return its outcome."""
        if not isinstance(request, CycleRequest):
            raise TypeError("request must be a CycleRequest")
        if not request.pipe_in.valid:
            raise TransactionError(
                "conflicting request: offer() requires pipeIn.valid=1; "
                "use cycle() or drain() for an empty cycle"
            )
        return await self.cycle(request, expected=expected)

    async def drain(self) -> CycleOutcome:
        """Emit an explicit idle cycle and compare its control outputs."""
        return await self.cycle(
            CycleRequest.idle(), expected=expected_idle_cycle()
        )

    def check_cycle(self, expected: CycleExpectation, snapshot: PortSnapshot) -> None:
        self._checker.check_cycle(expected, snapshot)

    async def finish(
        self,
        *,
        timeout_cycles: int | None = None,
        observe_cycles: int = 0,
    ) -> CheckerStatus:
        """Check completion obligations; never advances, resets, or injects data."""

        if observe_cycles:
            raise ValueError(
                "LoadUnitS1Env.finish never advances cycles; "
                "drain explicitly with step() before finish"
            )
        if timeout_cycles is not None and timeout_cycles < 0:
            raise ValueError("timeout_cycles must be non-negative")
        return self._checker.finish()
